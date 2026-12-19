"""Fixed-work heuristic and independent R0 replays for A/B/C."""

from statistics import median
from time import perf_counter

from ..model import Order, Vehicle, Problem
from ..score import score
from .sample import air, representatives


def plan(matrix):
    """Take the closest unused site to the last site selected, then insert at minimum cost."""
    remaining = set(range(1, len(matrix)))
    routes = []
    while remaining:
        first = min(remaining, key=lambda j: (-matrix[0][j], j))
        remaining.remove(first)
        trip = [0, first, 0]
        last = first
        while remaining and len(trip) < 12:
            j = min(remaining, key=lambda x: (matrix[last][x], x))
            idx = min(range(1, len(trip)), key=lambda i:
                      matrix[trip[i-1]][j] + matrix[j][trip[i]] - matrix[trip[i-1]][trip[i]])
            trip.insert(idx, j)
            remaining.remove(j)
            last = j
        routes.append(trip)
    return routes


def parts(matrix, routes):
    """Distance incident to depot versus internal legs. These are not map-matched trunks."""
    depot = internal = 0
    for path in routes:
        depot += matrix[0][path[1]] + matrix[path[-2]][0]
        internal += sum(matrix[i][j] for i, j in zip(path[1:-1], path[2:-1]))
    return {"depot": depot, "internal": internal, "total": depot + internal}


def difference(a, b):
    return {k: a[k] - b[k] for k in a}


def replay_problem(road):
    # Each tenth site has two separate orders carried together for this experiment.
    jobs = {}
    at = {}
    for i in range(1, len(road)):
        at[i] = []
        for j, kg in enumerate([40, 60] if i % 10 == 0 else [100]):
            key = f"{i}-{j}"
            jobs[key] = Order(str(i), kg, kg)
            at[i].append(key)
    vehicles = {str(v): Vehicle(1000, 1000, True, 100000, 5000)
                for v in range((len(road) - 1 + 9)//10)}
    ids = list(map(str, range(len(road))))
    arcs = {(ids[i], ids[j]): m for i, row in enumerate(road) for j, m in enumerate(row)}
    return Problem("0", jobs, vehicles, arcs), at


def compare(points, table):
    road = table.meters
    if table.missing:
        raise ValueError(f"{table.missing} unreachable cells. No imputation or silent dropping.")
    start = perf_counter()
    reference, at = replay_problem(road)
    setup = perf_counter() - start
    reps = representatives(points)
    arms = {}
    for name in "ABC":
        start = perf_counter()
        if name == "A":
            matrix = [[air(a, b) for b in points] for a in points]
        elif name == "B":
            matrix = [[road[i][j] for j in reps] for i in reps]
        else:
            matrix = road
        ready = perf_counter()
        routes = plan(matrix)
        solved = perf_counter()
        manifest = {str(v): [job for idx in trip[1:-1] for job in at[idx]]
                    for v, trip in enumerate(routes)}
        result = score(reference, manifest)
        if not result.valid:
            raise ValueError(result.errors)
        predicted = parts(matrix, routes)
        actual = parts(road, routes)
        if actual["total"] != result.meters:
            raise ValueError("R0 replay disagrees with the distance breakdown")
        seconds = parts(table.seconds, routes)["total"]
        arms[name] = {
            "routes": routes, "estimated_m": predicted, "replayed_m": actual,
            "prediction_m": difference(predicted, actual), "replayed_vnd": result.total_vnd,
            "replayed_seconds": seconds, "matrix_transform_s": ready - start,
            "solve_s": solved - ready, "replay_s": perf_counter() - solved,
        }
    for arm in arms.values():
        arm["decision_m"] = difference(arm["replayed_m"], arms["C"]["replayed_m"])
        arm["decision_vnd"] = arm["replayed_vnd"] - arms["C"]["replayed_vnd"]
        arm["decision_seconds"] = arm["replayed_seconds"] - arms["C"]["replayed_seconds"]
    return {
        "orders": len(reference.orders), "sites": len(at), "vehicles": len(reference.vehicles),
        "representatives": reps, "zones": len(set(reps)) - 1,
        "r0_setup_s": setup, "arms": arms, "median_outbound_m": median(road[0][1:]),
        "median_nearest_m": median(min(row[1:i] + row[i+1:])
                                   for i, row in enumerate(road[1:], 1)),
    }
