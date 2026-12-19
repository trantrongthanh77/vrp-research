"""E40. Single-depot CVRPLIB with integral EUC_2D, and the closed R2 city."""

import argparse
import json
import math
from pathlib import Path
from time import perf_counter

from pyvrp import Model

from vrp.model import Order, Problem, Vehicle
from vrp.r2.bench import ASSETS, problem
from vrp.r2.search import greedy, routing
from vrp.score import score

ROOT = Path(__file__).resolve().parents[1]
TARGETS = {"4": 784, "5": 661, "city": None}
CHECKPOINTS = [1, 10, 30, 120]


def instance(name):
    if name == "city":
        p = problem("city")
        return p, json.loads((ASSETS / "city.json").read_text(encoding="utf-8"))[
            "points"
        ]
    rows = (ROOT / "cases/cvrp" / f"{name}.vrp").read_text().split()
    start = rows.index("NODE_COORD_SECTION") + 1
    end = rows.index("DEMAND_SECTION")
    assert "EUC_2D" in rows and rows[rows.index("CAPACITY") + 2] == "100"
    pts = {rows[i]: (int(rows[i + 1]), int(rows[i + 2])) for i in range(start, end, 3)}
    demand = {
        rows[i]: int(rows[i + 1])
        for i in range(end + 1, rows.index("DEPOT_SECTION"), 2)
    }
    assert rows[rows.index("DEPOT_SECTION") + 1] == "1" and demand.pop("1") == 0
    orders = {i: Order(i, w, 0) for i, w in demand.items()}
    vehicles = {str(v): Vehicle(100, 1, True, 0, 1000) for v in range(5)}
    distance = {
        (i, j): int(math.dist(a, b) + 0.5)
        for i, a in pts.items()
        for j, b in pts.items()
    }
    return Problem("1", orders, vehicles, distance), list(pts.values())


def pyvrp_run(p, coords, seed, limit, target=None):
    start = perf_counter()
    model = Model()
    keys = list(p.orders)
    ids = [p.depot] + [p.orders[k].location for k in keys]
    loc = [model.add_location(*xy) for xy in coords]
    model.add_depot(loc[0])
    for i, k in enumerate(keys, 1):
        job = p.orders[k]
        model.add_client(loc[i], delivery=[job.kg, job.liters], name=k)
    truck = next(iter(p.vehicles.values()))
    model.add_vehicle_type(
        num_available=len(p.vehicles),
        capacity=[truck.max_kg, truck.max_liters],
        fixed_cost=truck.fixed_vnd,
        unit_distance_cost=truck.vnd_per_km // 1000,
    )
    for i, x in enumerate(loc):
        for j, y in enumerate(loc):
            model.add_edge(x, y, distance=p.meters[ids[i], ids[j]])
    checkpoints = {}
    previous = None

    def stop(best):
        nonlocal previous
        elapsed = perf_counter() - start
        for t in CHECKPOINTS:
            if t <= limit and elapsed >= t and t not in checkpoints:
                checkpoints[t] = previous
        previous = int(best) if math.isfinite(best) and best < 10**15 else None
        return elapsed >= limit or (target is not None and best == target)

    result = model.solve(stop=stop, seed=seed, collect_stats=False, display=False)
    seconds = perf_counter() - start
    if not result.is_feasible():
        return dict(seconds=seconds, cost=None, checkpoints=checkpoints)
    plan = {
        v: [keys[a.idx] for a in r if a.is_client()]
        for v, r in zip(p.vehicles, result.best.routes())
    }
    price = score(p, plan).total_vnd
    if price != result.cost():
        raise ValueError("Inconsistent PyVRP replay")
    for t in CHECKPOINTS:
        if seconds <= t <= limit:
            checkpoints[t] = price
    return dict(seconds=seconds, cost=price, checkpoints=checkpoints, plan=plan)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    results = {}
    for name, target in TARGETS.items():
        p, coords = instance(name)
        row = {"target": target}
        for label, construct in [("greedy", greedy), ("ortools", routing)]:
            start = perf_counter()
            try:
                plan = construct(p)
            except ValueError as exc:
                row[label] = dict(
                    cost=None, error=str(exc), seconds=perf_counter() - start
                )
            else:
                elapsed = perf_counter() - start
                row[label] = dict(
                    cost=score(p, plan).total_vnd, seconds=elapsed, plan=plan
                )
        row["pyvrp"] = pyvrp_run(p, coords, args.seed, args.seconds, target)
        results[name] = row
        print(
            name,
            {k: row[k]["cost"] for k in ("greedy", "ortools", "pyvrp")},
            flush=True,
        )
    out = ROOT / "runs/r4"
    out.mkdir(parents=True, exist_ok=True)
    (out / f"benchmark-{args.seed}.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
