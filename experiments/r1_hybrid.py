"""D: screen candidates geographically, query exact local tables, then replay on C."""

import argparse
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter

from vrp.r1.compare import difference, parts, plan, replay_problem
from vrp.r1.osrm import Client
from vrp.r1.sample import air
from vrp.r1.setup import SERVER, docker
from vrp.score import score


def local_plan(client, points, width):
    """One fresh local subproblem per route. The caller never provides the full matrix."""
    if not 10 <= width <= 120:
        raise ValueError("Select 10..120 candidates")
    outbound = client.table([points[0]], targets=points[1:])
    if outbound.missing:
        raise ValueError("Unreachable from depot")
    remaining = set(range(1, len(points)))
    cell = [(math.floor(x*50), math.floor(y*50)) for x, y in points]
    routes = []
    queries = outbound.requests
    cells = len(remaining)
    estimated = 0
    while remaining:
        seed = min(remaining, key=lambda i: (-outbound.meters[0][i-1], i))
        x, y = cell[seed]

        def priority(i):
            u, v = cell[i]
            return max(abs(x-u), abs(y-v)), air(points[seed], points[i]), i

        # Preserve global ID tie breaks. The furthest unused stop belongs to the shortlist.
        chosen = [0] + sorted(sorted(remaining, key=priority)[:width])
        local = client.table([points[i] for i in chosen])
        if local.missing:
            raise ValueError("Unreachable local candidate")
        queries += local.requests
        cells += len(chosen)**2
        trip = plan(local.meters)[0]
        estimated += parts(local.meters, [trip])["total"]
        route = [chosen[i] for i in trip]
        routes.append(route)
        remaining.difference_update(route[1:-1])
    return dict(routes=routes, cells=cells, queries=queries, estimated_m=estimated)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", choices=[50, 200, 500, 1000], type=int, default=1000)
    parser.add_argument("--width", type=int, default=50)
    args = parser.parse_args()
    folder = Path("runs/r1") / f"mixed-{args.size}-42"
    base = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    graph = base["graph"]
    container = json.loads(docker("inspect", SERVER))[0]
    if not any(m.get("Name") == graph["volume"] for m in container["Mounts"]):
        raise ValueError("OSRM graph changed")
    port = container["NetworkSettings"]["Ports"]["5000/tcp"][0]["HostPort"]
    client = Client(f"http://127.0.0.1:{port}", graph)
    points = list(map(tuple, base["points"]))
    start = perf_counter()
    result = local_plan(client, points, args.width)
    result["matrix_and_solve_s"] = perf_counter() - start

    # The reference matrix is read only after freezing the routes.
    def cache_only(url):
        raise RuntimeError("Missing reference cache. Run the R1 suite first.")

    client.request = cache_only
    actual = client.table(points, Path("cache/r1"))
    problem, at = replay_problem(actual.meters)
    start = perf_counter()
    manifest = {str(v): [job for i in path[1:-1] for job in at[i]]
                for v, path in enumerate(result["routes"])}
    replay = score(problem, manifest)
    if not replay.valid:
        raise ValueError(replay.errors)
    observed = parts(actual.meters, result["routes"])
    if replay.meters != observed["total"]:
        raise ValueError("Inconsistent R0 replay")
    result.update(replay_s=perf_counter()-start, replayed_m=observed, replayed_vnd=replay.total_vnd,
                  width=args.width, sites=args.size, baseline_hash=base["source_hash"],
                  script_hash=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  decision_m=difference(observed, base["arms"]["C"]["replayed_m"]))
    (folder / f"D-{args.width}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print({k: v for k, v in result.items() if k not in ("routes", "baseline_hash", "script_hash")})


if __name__ == "__main__":
    main()
