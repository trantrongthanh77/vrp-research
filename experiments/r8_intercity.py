"""Equal-budget benchmark of closed, directed, mixed R1 dispatches. Offline."""

import argparse
import importlib.metadata
import json
from concurrent.futures import ProcessPoolExecutor, as_completed
from hashlib import sha256
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
import pyvrp
from ortools.constraint_solver import pywrapcp
from ortools.constraint_solver import routing_enums_pb2 as enums

from experiments.verify_r1 import check, no_network
from vrp.r1.compare import plan as seed_plan
from vrp.r1.osrm import Client, Table

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/r8"
FIRST = {
    "pci": "PARALLEL_CHEAPEST_INSERTION",
    "path": "PATH_CHEAPEST_ARC",
    "lci": "LOCAL_CHEAPEST_INSERTION",
    "savings": "SAVINGS",
    "christ": "CHRISTOFIDES",
}
SEARCH = {
    "gd": "GREEDY_DESCENT",
    "gls": "GUIDED_LOCAL_SEARCH",
    "sa": "SIMULATED_ANNEALING",
    "tabu": "TABU_SEARCH",
}
CONFIGS = [
    "py42",
    "pci-gls",
    "path-gls",
    "pci-gd",
    "path-gd",
    "py43",
    "lci-gd",
    "savings-gd",
    "christ-gd",
    "pci-sa",
    "pci-tabu",
    "py44",
]
SIZES = (200, 500, 1000)


def prepare(n):
    src = ROOT / f"runs/r1/mixed-{n}-42/result.json"
    data = json.loads(src.read_text(encoding="utf-8"))
    points = list(map(tuple, data["points"]))
    t = Client("http://offline", data["graph"], request=no_network).table(
        points, ROOT / "cache/r1"
    )
    assert data["sites"] == n and len(points) == n + 1 and len(set(points)) == n + 1
    assert not t.missing and n % 10 == 0 and data["orders"] == n * 11 // 10
    arm = data["arms"]["C"]
    lengths, seconds, vnd = check(arm["routes"], t, n)
    assert (
        lengths == arm["replayed_m"]
        and vnd == arm["replayed_vnd"]
        and seconds == arm["replayed_seconds"]
    )
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{n}.npz"
    np.savez(
        path,
        points=points,
        meters=np.array(t.meters, dtype=np.int64),
        seconds=np.array(t.seconds, dtype=np.int64),
        baseline=lengths["total"],
    )
    print("Prepared", n, lengths, flush=True)


def py_run(points, meters, seed, start, limit, record, warm=None):
    n = len(points) - 1
    truck = pyvrp.VehicleType(
        num_available=n // 10,
        capacity=[1000, 1000],
        fixed_cost=100000,
        unit_distance_cost=5,
    )
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(x, y) for x, y in points],
        clients=[pyvrp.Client(i, delivery=[100, 100]) for i in range(1, n + 1)],
        depots=[pyvrp.Depot(0)],
        vehicle_types=[truck],
        distance_matrices=[meters],
        duration_matrices=[np.zeros_like(meters)],
    )

    def stop(best):
        elapsed = perf_counter() - start
        if elapsed >= limit:
            return True
        if best < 10**13:
            record(int(best), elapsed)
        return False

    initial = None
    if warm is not None:
        initial = pyvrp.Solution(data, [[i - 1 for i in route[1:-1]] for route in warm])
        if not initial.is_feasible():
            raise ValueError("Infeasible R1 seed")
    result = pyvrp.solve(
        data, stop=stop, seed=seed, collect_stats=False, initial_solution=initial
    )
    elapsed = perf_counter() - start
    if not result.is_feasible():
        return None, None, elapsed
    routes = [
        [0, *[a.idx + 1 for a in r if a.is_client()], 0] for r in result.best.routes()
    ]
    return routes, int(result.cost()), elapsed


def or_run(meters, config, start, limit, record, warm=None):
    n = len(meters) - 1
    fleet = n // 10
    manager = pywrapcp.RoutingIndexManager(n + 1, fleet, 0)
    model = pywrapcp.RoutingModel(manager)
    model.SetArcCostEvaluatorOfAllVehicles(
        model.RegisterTransitMatrix((meters * 5).tolist())
    )
    model.SetFixedCostOfAllVehicles(100000)
    for field in ("kg", "liters"):
        callback = model.RegisterUnaryTransitVector([0] + [100] * n)
        model.AddDimensionWithVehicleCapacity(callback, 0, [1000] * fleet, True, field)
    params = pywrapcp.DefaultRoutingSearchParameters()
    first, search = config.split("-")
    params.first_solution_strategy = getattr(enums.FirstSolutionStrategy, FIRST[first])
    params.local_search_metaheuristic = getattr(
        enums.LocalSearchMetaheuristic, SEARCH[search]
    )

    def observe():
        now = perf_counter() - start
        if now <= limit:
            record(model.CostVar().Value(), now)

    model.AddAtSolutionCallback(observe)
    params.time_limit.FromMilliseconds(
        max(1, int(1000 * (limit - (perf_counter() - start))))
    )
    if warm is None:
        solution = model.SolveWithParameters(params)
    else:
        model.CloseModelWithParameters(params)
        initial = model.ReadAssignmentFromRoutes([r[1:-1] for r in warm], True)
        if initial is None:
            raise ValueError("Invalid R1 seed")
        params.time_limit.FromMilliseconds(
            max(1, int(1000 * (limit - (perf_counter() - start))))
        )
        solution = model.SolveFromAssignmentWithParameters(initial, params)
    elapsed = perf_counter() - start
    if not solution:
        return None, None, elapsed
    routes = []
    for v in range(fleet):
        cursor = model.Start(v)
        route = [0]
        while not model.IsEnd(cursor):
            cursor = solution.Value(model.NextVar(cursor))
            route.append(manager.IndexToNode(cursor))
        routes.append(route)
    return routes, solution.ObjectiveValue(), elapsed


def run(n, config, limit, out=OUT):
    with np.load(out / f"{n}.npz") as f:
        points, meters, seconds, baseline = (
            f["points"],
            f["meters"],
            f["seconds"],
            int(f["baseline"]),
        )
    trace = []

    def record(price, t):
        if not trace or price < trace[-1][1]:
            trace.append((t, price))

    cpu = process_time()
    start = perf_counter()
    warm = None
    method = config.removeprefix("warm-")
    if method != config:
        warm = seed_plan(meters.tolist())
        seed_m = sum(int(meters[a, b]) for r in warm for a, b in zip(r, r[1:]))
        if seed_m != baseline:
            raise ValueError("Seed plan mismatch")
    if method.startswith("py"):
        routes, price, elapsed = py_run(
            points, meters, int(method[2:]), start, limit, record, warm
        )
    else:
        routes, price, elapsed = or_run(meters, method, start, limit, record, warm)
    cpu = process_time() - cpu
    if price is not None and elapsed <= limit:
        record(price, elapsed)
    row = dict(
        size=n,
        config=config,
        budget=limit,
        wall_s=elapsed,
        cpu_s=cpu,
        trace=trace,
        baseline=baseline,
        hash=sha256(meters.tobytes() + points.tobytes()).hexdigest(),
        ortools=importlib.metadata.version("ortools"),
        pyvrp=importlib.metadata.version("pyvrp"),
        routes=routes,
        valid=False,
    )
    if routes:
        table = Table(meters.tolist(), seconds.tolist(), [], 0, 0, 0)
        lengths, duration, total = check(routes, table, n)
        if total != price or len(routes) != n // 10:
            raise ValueError("Solver and replay disagree")
        row.update(
            meters=lengths,
            drive_s=duration,
            price=total,
            valid=bool(trace and trace[-1][1] == price),
        )
    row["checkpoints"] = {
        str(t): min((cost for ts, cost in trace if ts <= t), default=None)
        for t in sorted(set([1, 5, 10, 30, 60, 120, limit]))
        if t <= limit
    }
    path = out / f"{limit}s"
    path.mkdir(exist_ok=True)
    (path / f"{n}-{config}.json").write_text(
        json.dumps(row, separators=(",", ":")), encoding="utf-8"
    )
    return (
        n,
        config,
        row.get("meters", {}).get("total"),
        row["valid"],
        round(elapsed, 3),
        round(cpu, 3),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--sizes", nargs="+", type=int, default=SIZES, choices=SIZES)
    parser.add_argument("--configs", nargs="+", default=CONFIGS)
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    if args.seconds < 1 or args.jobs < 1:
        parser.error("Use a positive time and job count")
    if args.prepare:
        for n in args.sizes:
            prepare(n)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [
            pool.submit(run, n, c, args.seconds)
            for c in args.configs
            for n in reversed(args.sizes)
        ]
        for task in as_completed(tasks):
            print(task.result(), flush=True)
