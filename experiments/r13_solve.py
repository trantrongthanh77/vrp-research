"""R13 re-solve: the R11 benchmark with service times and hard shift limits.

Same 500 orders, fleets, prices, solver configurations and 20-second budget as
R11, now with a service time per stop and a maximum shift per vehicle. Orders
may be left unserved at a penalty, so every run returns a plan; unserved orders
are reported next to cost. Needs runs/r10/S4/500.npz and runs/r10/S5/500.npz.

    python -m experiments.r13_solve            # 112 runs, about 13 minutes on 3 cores
    python -m experiments.r13_solve --report   # rebuild the CSV from runs/r13
"""

import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np
import pyvrp
from ortools.constraint_solver import pywrapcp as cp
from ortools.constraint_solver import routing_enums_pb2 as enums

from experiments import r11
from experiments.r13 import DOCS, SETTINGS, percentile, timeline

OUT = r11.OUT.parent / "r13"
PENALTY = 5_000_000  # ₫ per unserved order, above the cost of any single R11 trip
NO_LIMIT = 10**9  # seconds; the paired baseline without service time or shift limit
# (0, None) reruns R11 on the same machine so that cost changes are paired.
SOLVE_SETTINGS = [(0, None), *SETTINGS]


def label(minutes, hours):
    return f"{minutes}m-{hours}h" if hours else f"{minutes}m-none"


def seconds(minutes, hours):
    return minutes * 60, hours * 3600 if hours else NO_LIMIT


def digest(p, m, s, jobs, counts, service, limit):
    return sha256(
        r11.digest(p, m, s, jobs, counts).encode()
        + json.dumps([service, limit, PENALTY]).encode()
    ).hexdigest()


def check(trips, jobs, counts, m, s, service, limit):
    """Independent replay: fleet, loads, each order at most once, shift limit."""
    remaining = list(counts)
    seen = set()
    stats = []
    for kind, r in trips:
        if not 0 <= kind < len(r11.TYPES) or remaining[kind] <= 0:
            raise ValueError("Fleet exceeded")
        remaining[kind] -= 1
        if len(r) < 3 or r[0] != 0 or r[-1] != 0 or not all(0 < x < len(jobs) for x in r[1:-1]):
            raise ValueError("Bad trip")
        if seen & set(r[1:-1]) or len(set(r[1:-1])) != len(r) - 2:
            raise ValueError("Duplicate order")
        seen.update(r[1:-1])
        truck = r11.TYPES[kind]
        kg, liters = [sum(jobs[x][k] for x in r) for k in (0, 1)]
        if kg > truck["kg"] or liters > truck["liters"]:
            raise ValueError("Overload")
        t = timeline(r, lambda a, b: int(s[a, b]), service, limit=limit)
        if t["overtime"]:
            raise ValueError("Shift exceeded")
        meters = sum(int(m[a, b]) for a, b in zip(r, r[1:]))
        stats.append(
            dict(
                kind=kind,
                kg=kg,
                liters=liters,
                meters=meters,
                seconds=t["drive"],
                shift=t["shift"],
                vnd=truck["fixed"] + meters * truck["rate"],
            )
        )
    unserved = sorted(set(range(1, len(jobs))) - seen)
    return stats, unserved


def unreachable(s, service, limit):
    """Orders that no vehicle can serve alone within the shift."""
    return [x for x in range(1, len(s)) if s[0, x] + service + s[x, 0] > limit]


def solve_py(m, s, jobs, counts, service, limit, start, budget, observe, seed):
    kinds = [i for i, c in enumerate(counts) if c]
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(0, 0) for _ in range(len(m))],
        clients=[
            pyvrp.Client(
                i, delivery=jobs[i], service_duration=service, prize=PENALTY, required=False
            )
            for i in range(1, len(m))
        ],
        depots=[pyvrp.Depot(0)],
        vehicle_types=[
            pyvrp.VehicleType(
                num_available=counts[i],
                capacity=[t["kg"], t["liters"]],
                fixed_cost=t["fixed"],
                unit_distance_cost=t["rate"],
                shift_duration=limit,
            )
            for i in kinds
            for t in [r11.TYPES[i]]
        ],
        distance_matrices=[np.asarray(m, dtype=np.int64)],
        duration_matrices=[np.asarray(s, dtype=np.int64)],
    )

    def stop(cost):
        observe(cost)
        return perf_counter() - start >= budget

    res = pyvrp.solve(data, stop=stop, seed=seed, collect_stats=False)
    if not res.is_feasible():
        return [], None
    trips = [
        (kinds[r.vehicle_type()], [0, *[a.idx + 1 for a in r if a.is_client()], 0])
        for r in res.best.routes()
    ]
    return trips, int(res.cost())


def solve_or(m, s, jobs, counts, service, limit, start, budget, observe, config):
    fleet = [i for i, c in enumerate(counts) for _ in range(c)]
    manager = cp.RoutingIndexManager(len(m), len(fleet), 0)
    model = cp.RoutingModel(manager)
    m = np.asarray(m, dtype=np.int64)
    for i in sorted(set(fleet)):
        t = r11.TYPES[i]
        cb = model.RegisterTransitMatrix((m * t["rate"]).tolist())
        for v, k in enumerate(fleet):
            if k == i:
                model.SetArcCostEvaluatorOfVehicle(cb, v)
                model.SetFixedCostOfVehicle(t["fixed"], v)
    for dim, key in enumerate(("kg", "liters")):
        cb = model.RegisterUnaryTransitVector([j[dim] for j in jobs])
        model.AddDimensionWithVehicleCapacity(
            cb, 0, [r11.TYPES[k][key] for k in fleet], True, key
        )
    busy = np.asarray(s, dtype=np.int64).copy()
    busy[1:, :] += service  # service at the stop before driving on
    model.AddDimension(model.RegisterTransitMatrix(busy.tolist()), 0, limit, True, "time")
    for node in range(1, len(m)):
        model.AddDisjunction([manager.NodeToIndex(node)], PENALTY)
    params = cp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = getattr(
        enums.FirstSolutionStrategy,
        "SAVINGS" if config == "savings" else "PARALLEL_CHEAPEST_INSERTION",
    )
    params.local_search_metaheuristic = enums.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    model.AddAtSolutionCallback(lambda: observe(model.CostVar().Value()))
    params.time_limit.FromMilliseconds(max(1, int((budget - perf_counter() + start) * 1000)))
    res = model.SolveWithParameters(params)
    if not res:
        return [], None
    trips = []
    for v, k in enumerate(fleet):
        if not model.IsVehicleUsed(res, v):
            continue
        cur = model.Start(v)
        r = [0]
        while not model.IsEnd(cur):
            cur = res.Value(model.NextVar(cur))
            r.append(manager.IndexToNode(cur))
        trips.append((k, r))
    return trips, res.ObjectiveValue()


def solve(m, s, jobs, counts, cfg, service, limit, budget):
    """Solve one instance and return plan, objective and the improvement trace."""
    history = []

    def observe(cost):
        elapsed = perf_counter() - start
        if elapsed <= budget and cost < 10**13 and (not history or history[-1][1] > cost):
            history.append((elapsed, int(cost)))

    start = perf_counter()
    if cfg.startswith("py"):
        trips, cost = solve_py(m, s, jobs, counts, service, limit, start, budget, observe, int(cfg[2:]))
    else:
        trips, cost = solve_or(m, s, jobs, counts, service, limit, start, budget, observe, cfg)
    if cost is not None:
        observe(cost)
    return trips, cost, history, perf_counter() - start


def run(task):
    name, fleet, cfg, minutes, hours, budget, home, out = task
    with np.load(Path(home) / name / "500.npz") as f:
        p, m, s = f["points"], f["meters"], f["seconds"]
    jobs, counts = r11.demands(), r11.FLEETS[fleet]
    service, limit = seconds(minutes, hours)
    trips, cost, history, wall = solve(m, s, jobs, counts, cfg, service, limit, budget)
    valid = False
    if trips:
        stats, unserved = check(trips, jobs, counts, m, s, service, limit)
        if sum(t["vnd"] for t in stats) + PENALTY * len(unserved) != cost:
            raise ValueError("Cost differs")
        valid = bool(history and history[-1][1] == cost)
    row = dict(
        name=name,
        fleet=fleet,
        config=cfg,
        service_min=minutes,
        shift_h=hours,
        digest=digest(p, m, s, jobs, counts, service, limit),
        routes=trips,
        price=cost,
        valid=valid,
        trace=history,
        wall=wall,
        budget=budget,
    )
    key = f"{name}-{fleet}-{cfg}-{label(minutes, hours)}"
    (Path(out) / f"{key}.json").write_text(json.dumps(row))
    return key, valid, len(trips), cost


def baseline():
    with (DOCS / "R11.csv").open(encoding="utf-8-sig") as f:
        return {(r["scenario"], r["config"]): int(r["vnd"]) for r in csv.DictReader(f)}


def report(home=r11.HOME, out=OUT, target=DOCS / "R13-solve.csv"):
    """Re-check every saved run and write R13-solve.csv."""
    rows, base, jobs, local = [], baseline(), r11.demands(), {}
    for name in ("S4", "S5"):
        with np.load(Path(home) / name / "500.npz") as f:
            p, m, s = f["points"], f["meters"], f["seconds"]
        for fleet, counts in r11.FLEETS.items():
            for cfg in r11.CONFIGS:
                for minutes, hours in SOLVE_SETTINGS:
                    service, limit = seconds(minutes, hours)
                    file = Path(out) / f"{name}-{fleet}-{cfg}-{label(minutes, hours)}.json"
                    row = dict(
                        scenario=name, fleet=fleet, config=cfg, service_min=minutes, shift_h=hours or "none"
                    )
                    if not file.exists():
                        rows.append(dict(row, status="missing"))
                        continue
                    raw = json.loads(file.read_text())
                    if raw["digest"] != digest(p, m, s, jobs, counts, service, limit):
                        raise ValueError(f"{file.name} was solved on other inputs")
                    if not raw["routes"]:
                        rows.append(dict(row, status="no solution", wall_s=round(raw["wall"], 3)))
                        continue
                    stats, unserved = check(raw["routes"], jobs, counts, m, s, service, limit)
                    vnd = sum(t["vnd"] for t in stats)
                    if vnd + PENALTY * len(unserved) != raw["price"]:
                        raise ValueError(f"{file.name} cost differs")
                    ref = base[(name, f"{fleet}-{cfg}")]
                    if hours is None:
                        local[(name, fleet, cfg)] = vnd
                    paired = local.get((name, fleet, cfg))
                    shifts = [t["shift"] for t in stats]
                    rows.append(
                        dict(
                            row,
                            status="valid" if raw["valid"] else "late trace",
                            wall_s=round(raw["wall"], 3),
                            vnd=vnd,
                            r11_vnd=ref,
                            increase_pct=round(100 * (vnd - ref) / ref, 2),
                            baseline_vnd=paired,
                            paired_pct=round(100 * (vnd - paired) / paired, 2) if paired else None,
                            used=len(stats),
                            unserved=len(unserved),
                            unreachable=len(unreachable(s, service, limit)),
                            unserved_kg=sum(jobs[x][0] for x in unserved),
                            total_m=sum(t["meters"] for t in stats),
                            longest_h=round(max(shifts) / 3600, 3),
                            p95_h=round(percentile(shifts, 95) / 3600, 3),
                        )
                    )
    with Path(target).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=float, default=r11.LIMIT)
    parser.add_argument("--home", default=str(r11.HOME), help="folder with S4/500.npz and S5/500.npz")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--csv", default=str(DOCS / "R13-solve.csv"))
    parser.add_argument("--report", action="store_true", help="only rebuild the CSV")
    parser.add_argument("--skip-existing", action="store_true", help="keep runs already in --out")
    args = parser.parse_args()
    Path(args.out).mkdir(parents=True, exist_ok=True)
    if not args.report:
        tasks = [
            (n, f, c, svc, h, args.seconds, args.home, args.out)
            for svc, h in SOLVE_SETTINGS
            for f in r11.FLEETS
            for c in r11.CONFIGS
            for n in ("S4", "S5")
        ]
        if args.skip_existing:
            tasks = [
                t for t in tasks
                if not (Path(args.out) / f"{t[0]}-{t[1]}-{t[2]}-{label(t[3], t[4])}.json").exists()
            ]
        with ProcessPoolExecutor(args.workers) as pool:
            for r in pool.map(run, tasks):
                print(r, flush=True)
    rows = report(args.home, args.out, args.csv)
    print(len(rows), "rows,", sum(r.get("status") == "valid" for r in rows), "valid")


if __name__ == "__main__":
    main()
