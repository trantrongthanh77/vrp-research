"""B1 warm-start dry run: do constructed initial plans help PyVRP at equal time?

No language model is called. The constructors in experiments/b1_warm_candidates
were written in one batch by Claude (Opus 5.5) as a stand-in for a model,
before any was scored. Every run gets the same total wall-clock budget, which
includes the constructor's own time. "cold" lets PyVRP build its own start.

Instances: 400 of the 500 R10 stops per day, R11 demand distribution, mixed
fleet sized to 125% of demand, R11 prices, no shift. Families S4 and S5; days
1-3 dev, 4 val, 5 test. Paired PyVRP seeds 1-3, budgets 3 and 10 seconds.

1. Run every method on dev. Rank by the mean paired gain over cold.
2. Run the best three and cold on val; freeze the best if its mean gain on
   val is positive, else freeze cold.
3. Run the frozen method and cold once on the sealed test days.

    python -m experiments.b1_warm         # about 12 minutes on 3 workers; needs runs/r10
    python -m experiments.b1_warm --r11   # frozen rule vs cold on the full R11 instances, 8 minutes
"""

import csv
import json
import random
import statistics
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from hashlib import sha256
from pathlib import Path

import numpy as np
import pyvrp
from pyvrp.stop import MaxRuntime

from experiments import b0_package, r11
from vrp import b0

HERE = Path(__file__).with_name("b1_warm_candidates")
OUT = b0.ROOT / "runs" / "b1-warm"
DOCS = b0.ROOT / "docs" / "experiments"
N = 400
DAYS = {1: "dev", 2: "dev", 3: "dev", 4: "val", 5: "test"}
SEEDS = (1, 2, 3)
BUDGETS = (3, 10)
WORKERS = 3
COLD = "cold"


def methods():
    return [COLD] + sorted(p.stem for p in HERE.glob("*.py") if not p.stem.startswith("_"))


@cache
def instance(family, day):
    p, m, s, _ = r11.load(family)
    if day == 0:  # the full R11 instance: 500 orders, the R11 mixed fleet
        orders, counts = r11.demands(), r11.FLEETS["mixed"]
        return dict(orders=orders, types=r11.TYPES, counts=counts, M=m, points=p.tolist(),
                    nodes=list(range(len(m))),
                    b0=dict(orders=orders, types=r11.TYPES, counts=counts, meters=m.tolist(),
                            seconds=s.tolist(), service=0, shift=10**9))
    rng = random.Random(f"b1w-{family}-{day}")
    nodes = [0] + sorted(rng.sample(range(1, len(m)), N))
    ix = np.ix_(nodes, nodes)
    kg = rng.choices(*b0_package.KG, k=N)
    liters = [round(w * d) for w, d in zip(kg, rng.choices(*b0_package.DENSITY, k=N))]
    orders = [[0, 0]] + [list(o) for o in zip(kg, liters)]
    meters = m[ix]
    inst = dict(orders=orders, types=r11.TYPES, counts=b0_package.fleet(orders[1:]),
                M=meters, points=p[nodes].tolist(), nodes=nodes)
    # The validator and the B0 loop read nested lists; no service time or shift.
    inst["b0"] = dict(orders=orders, types=r11.TYPES, counts=inst["counts"],
                      meters=meters.tolist(), seconds=s[ix].tolist(), service=0, shift=10**9)
    return inst


def problem(inst):
    kinds = [i for i, c in enumerate(inst["counts"]) if c]
    types = inst["types"]
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(0, 0) for _ in inst["orders"]],
        clients=[pyvrp.Client(i, delivery=inst["orders"][i]) for i in range(1, len(inst["orders"]))],
        depots=[pyvrp.Depot(0)],
        vehicle_types=[
            pyvrp.VehicleType(num_available=inst["counts"][i],
                              capacity=[types[i]["kg"], types[i]["liters"]],
                              fixed_cost=types[i]["fixed"], unit_distance_cost=types[i]["rate"])
            for i in kinds
        ],
        distance_matrices=[np.asarray(inst["M"], dtype=np.int64)],
        duration_matrices=[np.zeros_like(inst["M"])],
    )
    return data, kinds


def load_builder(name):
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import importlib

    return importlib.import_module(name).build


def run(task):
    family, day, seed, budget, method = task
    inst = instance(family, day)
    data, kinds = problem(inst)
    row = dict(family=family, day=day, split=DAYS.get(day, "r11"), seed=seed, budget=budget,
               method=method, status="ok", build_s=0.0, start_vnd=None)
    t0 = time.perf_counter()
    initial = None
    if method != COLD:
        try:
            plan = load_builder(method)(inst)
            row["start_vnd"] = b0.check(inst["b0"], plan)["vnd"]
            act = pyvrp.ActivityType.CLIENT
            initial = pyvrp.Solution(data, [
                pyvrp.Route(data, [pyvrp.Activity(act, x - 1) for x in path[1:-1]], kinds.index(k))
                for k, path in plan
            ])
        except Exception as e:  # a failed constructor falls back to a cold start
            row.update(status="build_failed", error=f"{type(e).__name__}: {e}"[:160])
            initial = None
    row["build_s"] = round(time.perf_counter() - t0, 3)
    left = budget - (time.perf_counter() - t0)
    if left <= 0:
        row.update(status="over_budget", final_vnd=None)
        return row
    res = pyvrp.solve(data, stop=MaxRuntime(left), seed=seed, collect_stats=False,
                      initial_solution=initial)
    row["wall_s"] = round(time.perf_counter() - t0, 3)
    if not res.is_feasible():
        row.update(status="infeasible", final_vnd=None)
        return row
    routes = [[kinds[r.vehicle_type()], [0, *[a.idx + 1 for a in r if a.is_client()], 0]]
              for r in res.best.routes()]
    score = b0.check(inst["b0"], routes)  # independent check of the returned plan
    if score["vnd"] != int(res.cost()):
        raise ValueError("PyVRP cost differs from the validator")
    row.update(final_vnd=score["vnd"], used=score["used"])
    return row


def execute(tasks):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with ProcessPoolExecutor(WORKERS) as pool:
        for row in pool.map(run, tasks):
            rows.append(row)
            print({k: row.get(k) for k in ("family", "day", "seed", "budget", "method",
                                           "status", "final_vnd", "build_s")}, flush=True)
    with (OUT / "runs.jsonl").open("a", encoding="utf8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return rows


def tasks(days, names):
    return [(f, d, s, b, n) for d in days for f in ("S4", "S5") for s in SEEDS
            for b in BUDGETS for n in names]


def gains(rows, name):
    """Paired gain over cold, percent, per (family, day, seed, budget)."""
    base = {(r["family"], r["day"], r["seed"], r["budget"]): r["final_vnd"]
            for r in rows if r["method"] == COLD}
    out = []
    for r in rows:
        if r["method"] == name:
            cold = base[(r["family"], r["day"], r["seed"], r["budget"])]
            final = r["final_vnd"]
            out.append(dict(r, gain_pct=0.0 if final is None or cold is None
                            else round(100 * (cold - final) / cold, 4)))
    return out


def summary(rows, split):
    table = []
    for name in sorted({r["method"] for r in rows}):
        if name == COLD:
            continue
        for budget in BUDGETS:
            g = [r for r in gains(rows, name) if r["budget"] == budget]
            if not g:
                continue
            v = [r["gain_pct"] for r in g]
            table.append(dict(split=split, method=name, budget=budget, runs=len(g),
                              failed=sum(r["status"] != "ok" for r in g),
                              wins=sum(x > 0 for x in v), losses=sum(x < 0 for x in v),
                              mean_gain_pct=round(statistics.fmean(v), 3),
                              min_gain_pct=min(v), max_gain_pct=max(v),
                              build_s_max=max(r["build_s"] for r in g)))
    return table


def mean_gain(rows, name):
    return statistics.fmean(r["gain_pct"] for r in gains(rows, name))


def transfer():
    """Frozen rule against cold on the full R11 instances, 2 to 20 seconds."""
    frozen = json.loads((OUT / "frozen.json").read_text())["frozen"]
    rows = execute([("S4" if i % 2 == 0 else "S5", 0, seed, budget, name)
                    for budget in (2, 5, 10, 20) for seed in range(42, 52)
                    for i in range(2) for name in (COLD, frozen)])
    global BUDGETS
    BUDGETS = (2, 5, 10, 20)
    table = []
    for fam in ("S4", "S5"):
        table += [dict(r, family=fam) for r in summary([x for x in rows if x["family"] == fam], "r11")]
    with (DOCS / "B1-warm-r11.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=table[0])
        w.writeheader()
        w.writerows(table)
    fields = ["family", "seed", "budget", "method", "status", "build_s", "start_vnd",
              "final_vnd", "used", "wall_s"]
    with (DOCS / "B1-warm-r11-runs.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    for r in table:
        print(r)


def main():
    if "--r11" in sys.argv:
        transfer()
        return
    (OUT / "runs.jsonl").unlink(missing_ok=True)
    names = methods()
    dev = execute(tasks([1, 2, 3], names))
    ranked = sorted((n for n in names if n != COLD), key=lambda n: (-mean_gain(dev, n), n))
    top = ranked[:3]
    val = execute(tasks([4], [COLD, *top]))
    best = max(top, key=lambda n: (mean_gain(val, n), -top.index(n)))
    frozen = best if mean_gain(val, best) > 0 else COLD
    shas = {n: sha256((HERE / f"{n}.py").read_bytes()).hexdigest() for n in names if n != COLD}
    (OUT / "frozen.json").write_text(json.dumps(dict(frozen=frozen, top=top, sha256=shas)))
    print("frozen", frozen, flush=True)
    test = execute(tasks([5], sorted({COLD, frozen}))) if frozen != COLD else []
    table = summary(dev, "dev") + summary(val, "val") + summary(test, "test")
    with (DOCS / "B1-warm.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=table[0])
        w.writeheader()
        w.writerows(table)
    every = dev + val + test
    fields = ["split", "family", "day", "seed", "budget", "method", "status", "build_s",
              "start_vnd", "final_vnd", "used", "wall_s", "error"]
    with (DOCS / "B1-warm-runs.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(every)
    print(json.dumps(dict(frozen=frozen, top=top)))


if __name__ == "__main__":
    main()
