"""W1: shift-aware construction rules for S5 under the R13 8-hour shift.

Same harness as W0 (one wall-clock budget including the build, a failed build
falls back to PyVRP's own start, every plan re-checked by the B0 validator),
now with 10 minutes of service per stop and an 8-hour shift on S5. Rules live
in experiments/w1_candidates; savings and money_oropt are loaded from W0.

Instances: 400 S5 stops per day that can each be served alone within 80% of
the shift, R11 demand distribution, mixed fleet at 125% of demand. Days 11-13
dev, 14 val, 15-16 test. PyVRP seeds 21-25. Budgets 5 and 20 seconds.

    python -m experiments.w1 select   # about 35 minutes on 3 workers
    python -m experiments.w1 r11      # frozen rule on full R11 S4 and S5 with the shift
    python -m experiments.w1 ci       # bootstrap intervals from the CSV files
"""

import argparse
import csv
import importlib.util
import json
import random
import statistics
import sys
from functools import cache
from pathlib import Path

import numpy as np

from experiments import b0_package, r11, w0
from vrp import b0

HERE = Path(__file__).with_name("w1_candidates")
OUT = b0.ROOT / "runs" / "w1"
DAYS = {11: "dev", 12: "dev", 13: "dev", 14: "val", 15: "test", 16: "test"}
SEEDS = tuple(range(21, 26))
BUDGETS = (5, 20)
COLD, BASE = w0.COLD, w0.BASE
FROM_W0 = ("savings", "money_oropt")


def candidates():
    own = sorted(p.stem for p in HERE.glob("*.py") if not p.stem.startswith("_"))
    return sorted(FROM_W0) + own


def builder(name):
    if name in FROM_W0:
        return w0.builder(name)
    for d in (w0.HERE, HERE):  # _shift imports W0's _lib
        if str(d) not in sys.path:
            sys.path.append(str(d))
    key = f"w1_candidate_{name}"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, HERE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
    return sys.modules[key].build


@cache
def instance(family, day):
    if day == 0:
        return w0.instance(family, 0, True)
    p, m, s, _ = r11.load(family)
    service, shift = w0.SHIFT["service"], w0.SHIFT["shift"]
    rng = random.Random(f"w1-{family}-{day}")
    ok = [x for x in range(1, len(m)) if s[0, x] + service + s[x, 0] <= 0.8 * shift]
    nodes = [0] + sorted(rng.sample(ok, w0.N))
    kg = rng.choices(*b0_package.KG, k=w0.N)
    liters = [round(w * d) for w, d in zip(kg, rng.choices(*b0_package.DENSITY, k=w0.N))]
    orders = [[0, 0]] + [list(o) for o in zip(kg, liters)]
    counts = b0_package.fleet(orders[1:])
    ix = np.ix_(nodes, nodes)
    M, S = m[ix], s[ix]
    return dict(orders=orders, types=r11.TYPES, counts=counts, M=M, S=S,
                points=p[nodes].tolist(), service=service, shift=shift,
                b0=dict(orders=orders, types=r11.TYPES, counts=counts, meters=M.tolist(),
                        seconds=S.tolist(), service=service, shift=shift))


def run(task):
    row = w0.run(task, lambda f, d, shifted: instance(f, d), builder)
    row["split"] = DAYS.get(task[1], "r11")
    return row


def execute(tasks, log):
    from concurrent.futures import ProcessPoolExecutor

    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with ProcessPoolExecutor(w0.WORKERS) as pool:
        for row in pool.map(run, tasks):
            rows.append(row)
            print({k: row.get(k) for k in ("day", "seed", "budget", "method", "status",
                                           "final_vnd")}, flush=True)
    with (OUT / log).open("a", encoding="utf8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return rows


def tasks(days, names, seeds=SEEDS, families=("S5",), budgets=BUDGETS):
    return [(f, d, s, b, n, True) for d in days for f in families for s in seeds
            for b in budgets for n in names]


def select():
    (OUT / "select.jsonl").unlink(missing_ok=True)
    names = candidates()
    dev = execute(tasks([11, 12, 13], [COLD, *names]), "select.jsonl")
    mean = lambda rows, n: statistics.fmean(w0.paired(rows, n, BASE))  # noqa: E731
    ranked = sorted((n for n in names if n != BASE), key=lambda n: (-mean(dev, n), n))
    top = ranked[:3]
    val = execute(tasks([14], [COLD, BASE, *top]), "select.jsonl")
    best = max(top, key=lambda n: (mean(val, n), -top.index(n)))
    frozen = best if mean(val, best) > 0 else BASE
    files = {n: (w0.HERE if n in FROM_W0 else HERE) / f"{n}.py" for n in names}
    shas = {n: b0.rule_sha256(p) for n, p in files.items()}
    shas["_shift"] = b0.rule_sha256(HERE / "_shift.py")
    shas["_lib"] = b0.rule_sha256(w0.HERE / "_lib.py")
    (OUT / "frozen.json").write_text(json.dumps(dict(frozen=frozen, top=top, sha256=shas)))
    print("frozen", frozen, flush=True)
    test = execute(tasks([15, 16], sorted({COLD, BASE, frozen})), "select.jsonl")
    w0.write("W1.csv", w0.summary(dev, "dev", BUDGETS) + w0.summary(val, "val", BUDGETS)
             + w0.summary(test, "test", BUDGETS))
    w0.write("W1-runs.csv", dev + val + test, w0.FIELDS)
    print(json.dumps(dict(frozen=frozen, top=top)))


def transfer():
    frozen = json.loads((OUT / "frozen.json").read_text())["frozen"]
    names = sorted({COLD, BASE, frozen})
    (OUT / "r11.jsonl").unlink(missing_ok=True)
    rows = execute(tasks([0], names, seeds=range(42, 52), families=("S4", "S5")), "r11.jsonl")
    table = []
    for fam in ("S4", "S5"):
        table += [dict(r, family=fam) for r in
                  w0.summary([x for x in rows if x["family"] == fam], "r11-shift", BUDGETS)]
    w0.write("W1-r11.csv", table)
    w0.write("W1-r11-runs.csv", rows, w0.FIELDS)
    for r in table:
        print(r)


def seed_interval(label, pairs):
    """Resample whole seeds so repeated timings and budgets stay together."""
    groups = {}
    for seed, gain in pairs:
        groups.setdefault(seed, []).append(gain)
    if not groups or len({len(v) for v in groups.values()}) != 1:
        raise ValueError(f"Missing or unbalanced seed groups for {label}")
    values = [statistics.fmean(groups[k]) for k in sorted(groups)]
    rng = random.Random(0)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(10_000))
    return dict(comparison=label, pairs=len(pairs), seeds=len(values),
                wins=sum(gain > 0 for _, gain in pairs),
                mean_pct=round(statistics.fmean(values), 3),
                ci_low=round(means[250], 3), ci_high=round(means[9749], 3))


def intervals():
    """Rebuild the report from the published CSV files alone."""
    def read(name):
        with (w0.DOCS / name).open(newline="", encoding="utf8") as f:
            return list(csv.DictReader(f))

    def pairs(rows, a, b):
        def costs(method):
            result = {}
            for r in rows:
                if r["method"] != method:
                    continue
                key = (r["day"], int(r["seed"]), r["budget"])
                if key in result:
                    raise ValueError(f"Duplicate {method} run for {key}")
                result[key] = int(r["final_vnd"])
            return result

        trial, ref = costs(a), costs(b)
        if not ref or trial.keys() != ref.keys():
            raise ValueError(f"Unpaired runs for {a} vs {b}")
        return [(k[1], 100 * (v - trial[k]) / v) for k, v in ref.items()]

    test = [r for r in read("W1-runs.csv") if r["split"] == "test" and r["family"] == "S5"]
    selected = {r["method"] for r in test} - {BASE, COLD}
    if len(selected) > 1:
        raise ValueError("Multiple challengers in W1 test data")
    comparisons = [(BASE, COLD)]
    transfer_pairs = [(BASE, COLD)]
    if selected:
        frozen = selected.pop()
        comparisons = [(frozen, BASE), (frozen, COLD)] + comparisons
        transfer_pairs.insert(0, (frozen, BASE))
    out = [seed_interval(f"test S5: {a} vs {b}", pairs(test, a, b)) for a, b in comparisons]
    w0_rows = read("W0-shift-runs.csv")
    w1_rows = read("W1-r11-runs.csv")
    for fam in ("S4", "S5"):
        for budget in BUDGETS:
            def subset(rows):
                return [r for r in rows if r["family"] == fam and r["budget"] == str(budget)]

            old, new = subset(w0_rows), subset(w1_rows)
            for a, b in transfer_pairs:
                gains = pairs(new, a, b)
                label = f"R11 {fam} shift {budget} s: {a} vs {b}"
                if any(r["method"] == a for r in old):
                    repeat = pairs(old, a, b)
                    if sorted(k for k, _ in repeat) != sorted(k for k, _ in gains):
                        raise ValueError(f"Different seeds across runs for {label}")
                    gains += repeat
                    label += ", two runs"
                out.append(seed_interval(label, gains))
    w0.write("W1-ci.csv", out)
    for r in out:
        print(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("select", "r11", "ci"))
    cmd = ap.parse_args().cmd
    {"select": select, "r11": transfer, "ci": intervals}[cmd]()


if __name__ == "__main__":
    main()
