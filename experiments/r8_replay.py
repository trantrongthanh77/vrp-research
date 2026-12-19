"""Audit large benchmark outputs against unaggregated R1 orders and the R0 scorer."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import numpy as np

from experiments.verify_r1 import check, no_network
from vrp.r1.compare import replay_problem
from vrp.r1.osrm import Client, Table
from vrp.score import score

ROOT = Path(__file__).resolve().parents[1]


def validate(row, r1, table, problem, jobs, expected_hash):
    n = r1["sites"]
    if row["hash"] != expected_hash or row["size"] != n:
        raise ValueError("Mismatched inputs")
    if row["baseline"] != r1["arms"]["C"]["replayed_m"]["total"]:
        raise ValueError("Baseline mismatch")
    if row["routes"] is None:
        if row["valid"] or row["trace"]:
            raise ValueError("Missing route with an incumbent")
        return "no solution"
    routes = row["routes"]
    manifest = {
        str(i): [job for site in route[1:-1] for job in jobs[site]]
        for i, route in enumerate(routes)
    }
    result = score(problem, manifest)
    parts, seconds, price = check(routes, table, n)
    if not (
        result.valid
        and len(result.routes) == n // 10
        and all(trip.kg == trip.liters == 1000 for trip in result.routes)
    ):
        raise ValueError("Load, fleet or coverage mismatch")
    if not (
        result.total_vnd == row["price"] == price
        and parts == row["meters"]
        and result.meters == parts["total"]
        and seconds == row["drive_s"]
    ):
        raise ValueError("Replay cost mismatch")
    if row["valid"] != bool(row["trace"] and row["trace"][-1][1] == price):
        raise ValueError("Deadline status mismatch")
    for k, v in row["checkpoints"].items():
        if min((p for t, p in row["trace"] if t <= int(k)), default=None) != v:
            raise ValueError("Broken checkpoint")
    return "ok" if row["valid"] else "late"


def replay(size, paths, archive=None):
    source = ROOT / f"runs/r1/mixed-{size}-42/result.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    points = list(map(tuple, data["points"]))
    if archive is None:
        table = Client("http://offline", data["graph"], request=no_network).table(
            points, ROOT / "cache/r1"
        )
    else:
        with np.load(archive / f"{size}.npz") as f:
            if not np.array_equal(points, f["points"]):
                raise ValueError("Unexpected archived coordinates")
            table = Table(f["meters"].tolist(), f["seconds"].tolist(), [], 0, 0, 0)
    source_check = check(data["arms"]["C"]["routes"], table, size)
    if (
        source_check[0] != data["arms"]["C"]["replayed_m"]
        or source_check[1] != data["arms"]["C"]["replayed_seconds"]
    ):
        raise ValueError("R1 replay mismatch")
    ref = sha256(
        np.asarray(table.meters, dtype=np.int64).tobytes()
        + np.asarray(points).tobytes()
    ).hexdigest()
    problem, jobs = replay_problem(table.meters)
    if len(problem.orders) != data["orders"]:
        raise ValueError("Wrong raw order count")
    for path in paths:
        row = json.loads(path.read_text(encoding="utf-8"))
        status = validate(row, data, table, problem, jobs, ref)
        print(path.parent.name, path.stem, status, len(problem.orders), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=ROOT / "runs/r8")
    parser.add_argument(
        "--archive",
        action="store_true",
        help="Use bundled matrices instead of the R1 cache",
    )
    args = parser.parse_args()
    for size in [200, 500, 1000]:
        paths = sorted(
            path
            for budget in (30, 120)
            for path in (args.folder / f"{budget}s").glob(f"{size}-*.json")
        )
        if not paths:
            raise SystemExit(f"No runs for {size}")
        replay(size, paths, args.folder if args.archive else None)
