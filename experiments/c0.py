"""C0 tools for public VRPTW instances in Solomon format.

The instance files are not in the repository. Download them from the official
source on a machine that can reach it, then record what you have:

    python -m experiments.c0 manifest DIR --source URL   # hashes, counts -> cases/c0/manifest.json
    python -m experiments.c0 solve FILE ... --seconds 10 --seeds 1 2 3

solve runs PyVRP with time windows and writes docs/experiments/C0-baseline.csv.
Every plan is re-checked by vrp.c0 in double precision before it is reported.
PyVRP works in integers, so distances and times are scaled by SCALE; travel
times are rounded up so a plan that PyVRP finds feasible stays feasible in the
exact check. The objective puts vehicles first through a large fixed cost.
"""

import argparse
import csv
import json
import time
from pathlib import Path

from vrp import c0
from vrp.b0 import ROOT

SCALE = 100
DOCS = ROOT / "docs" / "experiments"
MANIFEST = ROOT / "cases" / "c0" / "manifest.json"


def solve(inst, seconds, seed):
    import numpy as np
    import pyvrp
    from pyvrp.stop import MaxRuntime

    nodes = inst["nodes"]
    n = len(nodes)
    d = np.array([[c0.leg(inst, a, b) for b in range(n)] for a in range(n)])
    dist = np.rint(d * SCALE).astype(np.int64)
    dur = np.ceil(d * SCALE - 1e-9).astype(np.int64)
    t = lambda v: int(round(v * SCALE))  # noqa: E731
    big = int(dist.sum()) + 1  # one vehicle costs more than any total distance
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(p["x"], p["y"]) for p in nodes],
        clients=[
            pyvrp.Client(i, delivery=[int(p["demand"])], service_duration=t(p["service"]),
                         tw_early=t(p["ready"]), tw_late=t(p["due"]))
            for i, p in enumerate(nodes) if i
        ],
        depots=[pyvrp.Depot(0, tw_early=t(nodes[0]["ready"]), tw_late=t(nodes[0]["due"]))],
        vehicle_types=[pyvrp.VehicleType(num_available=inst["vehicles"],
                                         capacity=[inst["capacity"]], fixed_cost=big,
                                         tw_early=t(nodes[0]["ready"]),
                                         tw_late=t(nodes[0]["due"]))],
        distance_matrices=[dist],
        duration_matrices=[dur],
    )
    start = time.perf_counter()
    res = pyvrp.solve(data, stop=MaxRuntime(seconds), seed=seed, collect_stats=False)
    wall = time.perf_counter() - start
    if not res.is_feasible():
        return None, wall
    # PyVRP numbers clients from 0 in visit order; the files number them from 1.
    return [[a.idx + 1 for a in r if a.is_client()] for r in res.best.routes()], wall


def manifest(folder, source):
    out = dict(source=source, recorded=time.strftime("%Y-%m-%d"), files={})
    for p in sorted(Path(folder).iterdir()):
        if p.is_file():
            try:
                inst = c0.parse(p.read_text(encoding="utf8", errors="strict"))
            except ValueError as e:
                out["files"][p.name] = dict(error=str(e))
                continue
            out["files"][p.name] = dict(
                name=inst["name"], sha256=inst["sha256"], bytes=p.stat().st_size,
                customers=len(inst["nodes"]) - 1, vehicles=inst["vehicles"],
                capacity=inst["capacity"], horizon=inst["nodes"][0]["due"],
            )
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(out, indent=1) + "\n")
    return out


def baseline(files, seconds, seeds):
    rows = []
    for f in files:
        inst = c0.parse(Path(f).read_text(encoding="utf8"))
        for seed in seeds:
            routes, wall = solve(inst, seconds, seed)
            row = dict(instance=inst["name"], sha256=inst["sha256"][:12], seed=seed,
                       budget_s=seconds, wall_s=round(wall, 2), status="no_solution")
            if routes is not None:
                try:
                    score = c0.check(inst, routes)
                except c0.Invalid as e:
                    row["status"] = f"invalid:{e.code}"
                else:
                    row.update(status="valid", vehicles=score["vehicles"],
                               distance=round(score["distance"], 2))
            rows.append(row)
            print(row, flush=True)
    fields = ["instance", "sha256", "seed", "budget_s", "wall_s", "status", "vehicles", "distance"]
    with (DOCS / "C0-baseline.csv").open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return rows


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest")
    m.add_argument("folder")
    m.add_argument("--source", required=True, help="official download page")
    s = sub.add_parser("solve")
    s.add_argument("files", nargs="+")
    s.add_argument("--seconds", type=float, default=10)
    s.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    args = ap.parse_args()
    if args.cmd == "manifest":
        print(json.dumps(manifest(args.folder, args.source), indent=1))
    else:
        baseline(args.files, args.seconds, args.seeds)


if __name__ == "__main__":
    main()
