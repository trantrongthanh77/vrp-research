"""W0: warm-start benchmark with savings as the baseline to beat.

A candidate is a Python file in experiments/w0_candidates with build(inst)
returning trips. Each run gets one wall-clock budget that includes the build;
PyVRP then starts from the built plan. A failed build falls back to PyVRP's own
start for the rest of the budget and stays in the denominator. Every plan
PyVRP returns is re-checked by the B0 validator, cost included.

Changes from the B1 warm-start dry run: fresh days (6-10), fresh PyVRP seeds
(11-13), real stop coordinates in PyVRP, and savings as the baseline.

    python -m experiments.w0 select            # dev, val, one sealed test run; about 15 minutes
    python -m experiments.w0 shifts            # R11 instances with the R13 8-hour shift; about 8 minutes
    python -m experiments.w0 r11               # R11 instances without shifts at 20 seconds; about 7 minutes

Needs runs/r10, numpy and pyvrp.
"""

import argparse
import csv
import importlib
import importlib.util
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

HERE = Path(__file__).with_name("w0_candidates")
OUT = b0.ROOT / "runs" / "w0"
DOCS = b0.ROOT / "docs" / "experiments"
N = 400
DAYS = {6: "dev", 7: "dev", 8: "dev", 9: "val", 10: "test"}
SEEDS = (11, 12, 13)
BUDGETS = (3, 10)
WORKERS = 3
COLD, BASE = "cold", "savings"
SHIFT = dict(service=600, shift=8 * 3600)  # R13: 10 minutes per stop, 8-hour shift


def candidates():
    return sorted(p.stem for p in HERE.glob("*.py") if not p.stem.startswith("_"))


@cache
def instance(family, day, shifted=False):
    p, m, s, _ = r11.load(family)
    service, shift = (SHIFT["service"], SHIFT["shift"]) if shifted else (0, None)
    if day == 0:  # the full R11 instance
        nodes = list(range(len(m)))
        orders, counts = r11.demands(), r11.FLEETS["mixed"]
    else:
        rng = random.Random(f"w0-{family}-{day}")
        nodes = [0] + sorted(rng.sample(range(1, len(m)), N))
        kg = rng.choices(*b0_package.KG, k=N)
        liters = [round(w * d) for w, d in zip(kg, rng.choices(*b0_package.DENSITY, k=N))]
        orders = [[0, 0]] + [list(o) for o in zip(kg, liters)]
        counts = b0_package.fleet(orders[1:])
    ix = np.ix_(nodes, nodes)
    M, S = m[ix], s[ix]
    return dict(
        orders=orders, types=r11.TYPES, counts=counts, M=M, S=S, points=p[nodes].tolist(),
        service=service, shift=shift,
        b0=dict(orders=orders, types=r11.TYPES, counts=counts, meters=M.tolist(),
                seconds=S.tolist(), service=service, shift=shift if shifted else 10**9),
    )


def problem(inst):
    kinds = [i for i, c in enumerate(inst["counts"]) if c]
    types = inst["types"]
    shifted = inst["shift"] is not None
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(x, y) for x, y in inst["points"]],
        clients=[pyvrp.Client(i, delivery=inst["orders"][i], service_duration=inst["service"])
                 for i in range(1, len(inst["orders"]))],
        depots=[pyvrp.Depot(0)],
        vehicle_types=[
            pyvrp.VehicleType(num_available=inst["counts"][i],
                              capacity=[types[i]["kg"], types[i]["liters"]],
                              fixed_cost=types[i]["fixed"], unit_distance_cost=types[i]["rate"],
                              **({"shift_duration": inst["shift"]} if shifted else {}))
            for i in kinds
        ],
        distance_matrices=[np.asarray(inst["M"], dtype=np.int64)],
        duration_matrices=[np.asarray(inst["S"], dtype=np.int64) if shifted
                           else np.zeros_like(inst["M"])],
    )
    return data, kinds


def builder(name):
    """Load a candidate by path under its own module name, so that a candidate
    called savings never shadows another folder's savings.py."""
    if str(HERE) not in sys.path:
        sys.path.append(str(HERE))  # for _lib
    key = f"w0_candidate_{name}"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, HERE / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
    return sys.modules[key].build


def run(task, get_instance=None, get_builder=None):
    """One run. W1 passes its own instance and builder lookups."""
    family, day, seed, budget, method, shifted = task
    inst = (get_instance or instance)(family, day, shifted)
    data, kinds = problem(inst)
    row = dict(family=family, day=day, split=DAYS.get(day, "r11"), seed=seed, budget=budget,
               method=method, shifted=shifted, status="ok", build_s=0.0, start_vnd=None)
    t0 = time.perf_counter()
    initial = None
    if method != COLD:
        try:
            plan = (get_builder or builder)(method)(inst)
            row["start_vnd"] = b0.check(inst["b0"], plan)["vnd"]
            act = pyvrp.ActivityType.CLIENT
            initial = pyvrp.Solution(data, [
                pyvrp.Route(data, [pyvrp.Activity(act, x - 1) for x in path[1:-1]], kinds.index(k))
                for k, path in plan
            ])
        except Exception as e:  # falls back to PyVRP's own start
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
    score = b0.check(inst["b0"], routes)
    if score["vnd"] != int(res.cost()):
        raise ValueError("PyVRP cost differs from the validator")
    row.update(final_vnd=score["vnd"], used=score["used"], longest_h=round(score["longest"] / 3600, 2))
    return row


def execute(tasks, log):
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    with ProcessPoolExecutor(WORKERS) as pool:
        for row in pool.map(run, tasks):
            rows.append(row)
            print({k: row.get(k) for k in ("family", "day", "seed", "budget", "method",
                                           "status", "final_vnd")}, flush=True)
    with (OUT / log).open("a", encoding="utf8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    return rows


def paired(rows, name, ref):
    """Percent saved by name against ref, per (family, day, seed, budget)."""
    key = lambda r: (r["family"], r["day"], r["seed"], r["budget"])  # noqa: E731
    base = {key(r): r["final_vnd"] for r in rows if r["method"] == ref}
    out = []
    for r in rows:
        if r["method"] == name:
            a, b = base[key(r)], r["final_vnd"]
            out.append(0.0 if a is None or b is None else round(100 * (a - b) / a, 4))
    return out


def summary(rows, split, budgets):
    table = []
    for name in sorted({r["method"] for r in rows} - {COLD}):
        for budget in budgets:
            sub = [r for r in rows if r["budget"] == budget]
            g = [r for r in sub if r["method"] == name]
            if not g:
                continue
            for ref in (COLD, BASE):
                if name == ref or not any(r["method"] == ref for r in sub):
                    continue
                v = paired(sub, name, ref)
                table.append(dict(split=split, method=name, versus=ref, budget=budget, runs=len(v),
                                  failed=sum(r["status"] != "ok" for r in g),
                                  wins=sum(x > 0 for x in v), losses=sum(x < 0 for x in v),
                                  mean_pct=round(statistics.fmean(v), 3),
                                  min_pct=min(v), max_pct=max(v),
                                  build_s_max=max(r["build_s"] for r in g)))
    return table


def tasks(days, names, seeds=SEEDS, budgets=BUDGETS, families=("S4", "S5"), shifted=False):
    return [(f, d, s, b, n, shifted) for d in days for f in families for s in seeds
            for b in budgets for n in names]


def write(name, rows, fields=None):
    with (DOCS / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields or list(rows[0]), extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


FIELDS = ["split", "family", "day", "seed", "budget", "method", "shifted", "status", "build_s",
          "start_vnd", "final_vnd", "used", "longest_h", "wall_s", "error"]


def select():
    (OUT / "select.jsonl").unlink(missing_ok=True)
    names = candidates()
    dev = execute(tasks([6, 7, 8], [COLD, *names]), "select.jsonl")
    mean = lambda rows, n: statistics.fmean(paired(rows, n, BASE))  # noqa: E731
    ranked = sorted((n for n in names if n != BASE), key=lambda n: (-mean(dev, n), n))
    top = ranked[:3]
    val = execute(tasks([9], [COLD, BASE, *top]), "select.jsonl")
    best = max(top, key=lambda n: (mean(val, n), -top.index(n)))
    frozen = best if mean(val, best) > 0 else BASE
    shas = {n: sha256((HERE / f"{n}.py").read_bytes()).hexdigest() for n in names}
    lib = sha256((HERE / "_lib.py").read_bytes()).hexdigest()
    (OUT / "frozen.json").write_text(json.dumps(dict(frozen=frozen, top=top, sha256=shas, lib=lib)))
    print("frozen", frozen, flush=True)
    test = execute(tasks([10], sorted({COLD, BASE, frozen})), "select.jsonl")
    write("W0.csv", summary(dev, "dev", BUDGETS) + summary(val, "val", BUDGETS)
          + summary(test, "test", BUDGETS))
    write("W0-runs.csv", dev + val + test, FIELDS)
    print(json.dumps(dict(frozen=frozen, top=top)))


def transfer(shifted):
    """Cold, savings and the frozen rule on the full R11 instances, seeds 42-51.

    shifted=True adds the R13 service time and 8-hour shift (5 and 20 seconds);
    otherwise the R11 setting at its 20-second budget.
    """
    frozen = json.loads((OUT / "frozen.json").read_text())["frozen"]
    names = sorted({COLD, BASE, frozen})
    tag, budgets = ("shift", (5, 20)) if shifted else ("r11", (20,))
    (OUT / f"{tag}.jsonl").unlink(missing_ok=True)
    rows = execute(tasks([0], names, seeds=range(42, 52), budgets=budgets, shifted=shifted),
                   f"{tag}.jsonl")
    table = []
    for fam in ("S4", "S5"):
        table += [dict(r, family=fam) for r in
                  summary([x for x in rows if x["family"] == fam], f"r11-{tag}", budgets)]
    write(f"W0-{tag}.csv", table)
    write(f"W0-{tag}-runs.csv", rows, FIELDS)
    for r in table:
        print(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=("select", "shifts", "r11"))
    args = ap.parse_args()
    if args.cmd == "select":
        select()
    else:
        transfer(args.cmd == "shifts")


if __name__ == "__main__":
    main()
