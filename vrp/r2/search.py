"""Reference constructors and cumulative, strictly improving E20 neighborhoods."""

from collections import Counter
from itertools import combinations, permutations

from ..score import score


def insert(seq, pos, key):
    return seq[:pos] + (key,) + seq[pos:]


def cost(p, v, seq):
    if not seq:
        return 0
    vehicle = p.vehicles[v]
    jobs = [p.orders[j] for j in seq]
    if (
        sum(j.kg for j in jobs) > vehicle.max_kg
        or sum(j.liters for j in jobs) > vehicle.max_liters
    ):
        return None
    path = [p.depot, *(j.location for j in jobs)]
    if vehicle.closed:
        path.append(p.depot)
    arcs = [p.meters[edge] for edge in zip(path, path[1:])]
    if None in arcs:
        return None
    return vehicle.fixed_vnd + (sum(arcs) * vehicle.vnd_per_km + 500) // 1000


def greedy(p):
    """Globally cheapest incremental insertion, including the cost of opening a route."""
    plan = {v: () for v in p.vehicles}
    waiting = set(p.orders)
    while waiting:
        options = []
        for v, trip in plan.items():
            base = cost(p, v, trip)
            for job in sorted(waiting):
                for i in range(len(trip) + 1):
                    after = cost(p, v, insert(trip, i, job))
                    if after is not None:
                        options.append((after - base, job, v, i))
        if not options:
            raise ValueError(
                "No feasible greedy insertion, not a proof of infeasibility"
            )
        _, job, v, i = min(options)
        plan[v] = insert(plan[v], i, job)
        waiting.remove(job)
    return plan


def routing(p):
    """Homogeneous closed trucks. Exact cost conversion for R2's integral VND/m."""
    from ortools.constraint_solver import pywrapcp
    from ortools.constraint_solver import routing_enums_pb2 as enums

    fleet = list(p.vehicles)
    truck = p.vehicles[fleet[0]]
    if (
        not truck.closed
        or truck.vnd_per_km % 1000
        or None in p.meters.values()
        or any(t != truck for t in p.vehicles.values())
    ):
        raise ValueError(
            "R2 Routing requires complete arcs and identical closed trucks with integer VND/m"
        )
    keys = list(p.orders)
    stops = [p.depot, *(p.orders[k].location for k in keys)]
    manager = pywrapcp.RoutingIndexManager(len(stops), len(fleet), 0)
    model = pywrapcp.RoutingModel(manager)
    arcs = [[p.meters[a, b] * (truck.vnd_per_km // 1000) for b in stops] for a in stops]
    model.SetArcCostEvaluatorOfAllVehicles(model.RegisterTransitMatrix(arcs))
    model.SetFixedCostOfAllVehicles(truck.fixed_vnd)
    for field, limit in (("kg", truck.max_kg), ("liters", truck.max_liters)):
        values = [0] + [getattr(p.orders[k], field) for k in keys]
        callback = model.RegisterUnaryTransitVector(values)
        model.AddDimensionWithVehicleCapacity(
            callback, 0, [limit] * len(fleet), True, field
        )
    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = (
        enums.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    )
    params.local_search_metaheuristic = enums.LocalSearchMetaheuristic.GREEDY_DESCENT
    params.time_limit.seconds = 5
    solution = model.SolveWithParameters(params)
    if not solution:
        raise ValueError("Routing found no plan within budget")
    plan = {}
    for i, vehicle in enumerate(fleet):
        cursor = model.Start(i)
        route = []
        while not model.IsEnd(cursor):
            node = manager.IndexToNode(cursor)
            if node:
                route.append(keys[node - 1])
            cursor = solution.Value(model.NextVar(cursor))
        plan[vehicle] = tuple(route)
    if score(p, plan).total_vnd != solution.ObjectiveValue():
        raise ValueError("Routing cost differs from R0")
    return plan


def candidates(plan, level):
    """A candidate is a patch replacing only the affected vehicles."""
    for v, trip in plan.items():
        for i, job in enumerate(trip):
            rest = trip[:i] + trip[i + 1 :]
            for j in range(len(trip)):
                if i != j:
                    yield "reorder", {v: insert(rest, j, job)}
            for end in range(i + 3, len(trip) + 1):
                yield "reverse", {v: trip[:i] + trip[i:end][::-1] + trip[end:]}
            if level >= 2 and len(trip) > 1:
                for w, other in plan.items():
                    if v == w or not other:
                        continue
                    for j in range(len(other) + 1):
                        yield "move", {v: rest, w: insert(other, j, job)}
    if level >= 3:
        for v, w in combinations(plan, 2):
            a, b = plan[v], plan[w]
            for i, x in enumerate(a):
                for j, y in enumerate(b):
                    yield (
                        "swap",
                        {v: a[:i] + (y,) + a[i + 1 :], w: b[:j] + (x,) + b[j + 1 :]},
                    )
    if level >= 4:
        for v, w in permutations(plan, 2):
            a, b = plan[v], plan[w]
            if not a:
                continue
            if b:
                for i in range(len(b) + 1):
                    yield "close", {v: (), w: b[:i] + a + b[i:]}
            else:
                for i in range(len(a)):
                    for j in range(i + 1, len(a) + 1):
                        if j - i < len(a):
                            yield "open", {v: a[:i] + a[j:], w: a[i:j]}


def improve(p, initial):
    plan = {v: tuple(initial.get(v, ())) for v in p.vehicles}
    if not score(p, initial).valid:
        raise ValueError("Invalid starting plan")
    history = []
    for level in range(5):
        tried, blocked = Counter(), Counter()
        changes = []
        while level:
            current = {v: cost(p, v, trip) for v, trip in plan.items()}
            best = 0
            for op, patch in candidates(plan, level):
                tried[op] += 1
                prices = [cost(p, v, trip) for v, trip in patch.items()]
                if None in prices:
                    blocked[op] += 1
                    continue
                delta = sum(prices) - sum(current[v] for v in patch)
                if delta < best:
                    best, action, update = delta, op, patch
            if best == 0:
                break
            plan = {**plan, **update}
            if score(p, plan).total_vnd != sum(current.values()) + best:
                raise ValueError("Delta mismatch")
            changes.append(dict(action=action, delta_vnd=best, patch=update))
        result = score(p, plan)
        history.append(
            dict(
                level=level,
                plan=plan,
                meters=result.meters,
                vnd=result.total_vnd,
                tried=dict(tried),
                blocked=dict(blocked),
                changes=changes,
            )
        )
    return history
