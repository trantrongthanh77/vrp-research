"""R10 geographical stress tests. Run from repository root."""

import json
import math
import random
import shutil
from concurrent.futures import ProcessPoolExecutor

from experiments.r8_intercity import OUT, ROOT, np, run, seed_plan
from vrp.r1.osrm import Client
from vrp.r1.sample import DEPOT, HCM, MIXED, air, excluded

HOME = OUT.parent / "r10"
SCENARIOS = ("S4", "S5", "S1", "S2", "S3", "S6")
CONFIGS = ("py42", "warm-py42", "savings-gd", "warm-pci-gls")
N = 500
LIMIT = 15
QUOTAS = {
    "S4": {"urban": 500},
    "S5": {"urban": 250, "road": 150, "scatter": 100},
    "S2": {"overlap": 500},
    "S3": {"road": 500},
    "S6": {"urban": 450, "far": 50},
}


def configs(scenario):
    return CONFIGS + (
        ("py43", "warm-py43", "py44", "warm-py44") if scenario in ("S4", "S5") else ()
    )


def roads():
    links = []
    for line in json.loads((OUT / "base.json").read_text())[2]:
        pts = list(zip(line[::2], line[1::2]))
        for a, b in zip(pts, pts[1:]):
            if 10605000 < a[0] < 10726000 and 1035000 < a[1] < 1115000:
                links.append((a, b))
    return links, [math.dist(a, b) for a, b in links]


def disk(rng, center, radius):
    t = rng.random() * math.tau
    r = radius * math.sqrt(rng.random())
    return center[0] + r * math.cos(t) / 109.3, center[1] + r * math.sin(t) / 111.32


def generate(client, scenario):
    links, weights = roads()
    rng = random.Random(42)
    used = set()
    selected = []
    for group, count in QUOTAS[scenario].items():
        remaining = count
        for _ in range(80):
            if not remaining:
                break
            batch = []
            for _ in range(min(125, remaining * 2 + 10)):
                if group == "road":
                    a, b = rng.choices(links, weights)[0]
                    f = rng.random()
                    p = disk(
                        rng, tuple((x + f * (y - x)) / 1e5 for x, y in zip(a, b)), 1.2
                    )
                elif group == "overlap":
                    p = disk(
                        rng, rng.choice([HCM, DEPOT, MIXED[3], (106.55, 10.76)]), 21
                    )
                elif group == "urban":
                    p = disk(rng, HCM, 24)
                else:
                    p = (rng.uniform(105.72, 107.35), rng.uniform(10.05, 11.25))
                    if group == "far" and air(HCM, p) < 80000:
                        continue
                batch.append(tuple(round(x, 6) for x in p))
            if not batch:
                continue
            t = client.table(batch, targets=[DEPOT])
            for p, s, name, m in zip(batch, t.snaps, t.names, t.meters):
                if s[2] > 100 or excluded(name) or s[:2] in used or not m[0]:
                    continue
                used.add(s[:2])
                selected.append((p, group))
                remaining -= 1
                if not remaining:
                    break
        if remaining:
            raise RuntimeError(group)
    rng.shuffle(selected)
    return [DEPOT] + [x for x, _ in selected], ["depot"] + [g for _, g in selected]


def prepare(scenario):
    folder = HOME / scenario
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / "500.npz"
    if file.exists():
        return
    if scenario == "S1":
        shutil.copyfile(OUT / "500.npz", file)
        return
    client = Client(
        "http://127.0.0.1:5500", json.loads((ROOT / "data/graph.json").read_text())
    )
    points, groups = generate(client, scenario)
    t = client.table(points, ROOT / "cache/r10")
    assert (
        not t.missing
        and len(set(p[:2] for p in t.snaps)) == N + 1
        and max(s[2] for s in t.snaps) <= 100
    )
    initial = seed_plan(t.meters)
    np.savez(
        file,
        points=points,
        groups=groups,
        meters=np.array(t.meters, dtype=np.int64),
        seconds=np.array(t.seconds, dtype=np.int64),
        baseline=sum(t.meters[a][b] for r in initial for a, b in zip(r, r[1:])),
    )
    print("prepared", scenario, flush=True)


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool:
        jobs = []
        for scenario in SCENARIOS:
            prepare(scenario)
            for config in configs(scenario):
                jobs.append(
                    (scenario, pool.submit(run, N, config, LIMIT, HOME / scenario))
                )
        for name, job in jobs:
            print(name, job.result(), flush=True)
