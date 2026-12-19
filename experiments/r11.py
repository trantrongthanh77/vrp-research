"""R11 paired two-dimensional load and heterogeneous fleet benchmark."""

import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from time import perf_counter

import numpy as np
import pyvrp
from ortools.constraint_solver import pywrapcp as cp
from ortools.constraint_solver import routing_enums_pb2 as enums

from experiments.r10 import HOME

OUT = HOME.parent / "r11"
LIMIT = 20
CONFIGS = ("py42", "pci", "savings", "py43")
FLEETS = {"mixed": [18, 24, 12], "uniform": [0, 57, 0]}
TYPES = [
    dict(kg=500, liters=1200, fixed=70000, rate=4),
    dict(kg=1000, liters=2000, fixed=100000, rate=5),
    dict(kg=2000, liters=3700, fixed=160000, rate=7),
]


def demands():
    rng = np.random.default_rng(110)
    kg = rng.choice(
        [20, 50, 90, 150, 300, 450], 500, p=[0.22, 0.26, 0.24, 0.17, 0.08, 0.03]
    )
    liters = np.rint(
        kg * rng.choice([0.6, 1.5, 2, 3.5, 5], 500, p=[0.2, 0.25, 0.3, 0.2, 0.05])
    ).astype(int)
    return [[0, 0]] + np.column_stack((kg, liters)).tolist()


def load(name):
    with np.load(HOME / name / "500.npz") as f:
        return f["points"], f["meters"], f["seconds"], f["groups"].tolist()


def digest(p, m, s, jobs, counts):
    return sha256(
        p.tobytes()
        + m.tobytes()
        + s.tobytes()
        + json.dumps([jobs, counts, TYPES], sort_keys=True).encode()
    ).hexdigest()


def replay(routes, jobs, counts, m, s):
    remaining = list(counts)
    seen = []
    stats = []
    for kind, r in routes:
        if not 0 <= kind < len(TYPES) or remaining[kind] <= 0:
            raise ValueError("Fleet exceeded")
        remaining[kind] -= 1
        if (
            len(r) < 3
            or r[0] != 0
            or r[-1] != 0
            or not all(0 < x < len(jobs) for x in r[1:-1])
        ):
            raise ValueError("Bad trip")
        truck = TYPES[kind]
        seen.extend(r[1:-1])
        kg, liters = [sum(jobs[x][k] for x in r) for k in (0, 1)]
        if kg > truck["kg"] or liters > truck["liters"]:
            raise ValueError("Overload")
        distance, seconds = [
            sum(int(table[a, b]) for a, b in zip(r, r[1:])) for table in (m, s)
        ]
        stats.append(
            dict(
                kind=kind,
                kg=kg,
                liters=liters,
                meters=distance,
                seconds=seconds,
                vnd=truck["fixed"] + distance * truck["rate"],
            )
        )
    if sorted(seen) != list(range(1, len(jobs))):
        raise ValueError("Duplicate or missing customer")
    return stats


def solve_py(p, m, jobs, counts, start, observe, seed):
    kinds = [i for i, c in enumerate(counts) if c]
    types = [
        pyvrp.VehicleType(
            num_available=counts[i],
            capacity=[t["kg"], t["liters"]],
            fixed_cost=t["fixed"],
            unit_distance_cost=t["rate"],
        )
        for i in kinds
        for t in [TYPES[i]]
    ]
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(x, y) for x, y in p],
        clients=[pyvrp.Client(i, delivery=jobs[i]) for i in range(1, len(p))],
        depots=[pyvrp.Depot(0)],
        vehicle_types=types,
        distance_matrices=[m],
        duration_matrices=[np.zeros_like(m)],
    )

    def stop(cost):
        observe(cost)
        return perf_counter() - start >= LIMIT

    res = pyvrp.solve(data, stop=stop, seed=seed, collect_stats=False)
    if not res.is_feasible():
        return [], None
    return [
        (kinds[r.vehicle_type()], [0, *[a.idx + 1 for a in r if a.is_client()], 0])
        for r in res.best.routes()
    ], int(res.cost())


def solve_or(m, jobs, counts, start, observe, config):
    fleet = [i for i, c in enumerate(counts) for _ in range(c)]
    manager = cp.RoutingIndexManager(len(m), len(fleet), 0)
    model = cp.RoutingModel(manager)
    for i in sorted(set(fleet)):
        t = TYPES[i]
        callback = model.RegisterTransitMatrix((m * t["rate"]).tolist())
        for v, k in enumerate(fleet):
            if k == i:
                model.SetArcCostEvaluatorOfVehicle(callback, v)
                model.SetFixedCostOfVehicle(t["fixed"], v)
    for dim, key in enumerate(("kg", "liters")):
        cb = model.RegisterUnaryTransitVector([j[dim] for j in jobs])
        model.AddDimensionWithVehicleCapacity(
            cb, 0, [TYPES[k][key] for k in fleet], True, key
        )
    params = cp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = getattr(
        enums.FirstSolutionStrategy,
        "SAVINGS" if config == "savings" else "PARALLEL_CHEAPEST_INSERTION",
    )
    params.local_search_metaheuristic = (
        enums.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    )
    model.AddAtSolutionCallback(lambda: observe(model.CostVar().Value()))
    params.time_limit.FromMilliseconds(
        max(1, int((LIMIT - perf_counter() + start) * 1000))
    )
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


def run(task):
    name, fleet, cfg = task
    p, m, s, _ = load(name)
    jobs, counts = demands(), FLEETS[fleet]
    history = []

    def observe(cost):
        elapsed = perf_counter() - start
        if (
            elapsed <= LIMIT
            and cost < 10**13
            and (not history or history[-1][1] > cost)
        ):
            history.append((elapsed, int(cost)))

    start = perf_counter()
    if cfg.startswith("py"):
        trips, cost = solve_py(p, m, jobs, counts, start, observe, int(cfg[2:]))
    else:
        trips, cost = solve_or(m, jobs, counts, start, observe, cfg)
    if cost is not None:
        observe(cost)
    wall = perf_counter() - start
    if trips and sum(t["vnd"] for t in replay(trips, jobs, counts, m, s)) != cost:
        raise ValueError("Cost differs")
    valid = bool(trips and history and history[-1][1] == cost)
    row = dict(
        name=name,
        fleet=fleet,
        config=cfg,
        digest=digest(p, m, s, jobs, counts),
        routes=trips,
        price=cost,
        valid=valid,
        trace=history,
        wall=wall,
        budget=LIMIT,
    )
    (OUT / ("-".join(task) + ".json")).write_text(json.dumps(row))
    return task, valid, len(trips), cost


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        for r in pool.map(
            run, [(n, f, c) for f in FLEETS for c in CONFIGS for n in ("S4", "S5")]
        ):
            print(r, flush=True)
