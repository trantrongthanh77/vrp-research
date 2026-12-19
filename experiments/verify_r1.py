"""Verify saved R1 routes offline, without OSRM or rebuilding a full Problem."""

import json
from pathlib import Path

from vrp.r1.osrm import Client
from vrp.r1.suite import EXPERIMENTS, RUNS


def check(routes, table, n):
    """Independently reconstruct road totals and check complete, ten-site trips."""
    seen = set()
    depot = inside = seconds = 0
    for path in routes:
        if path[0] != 0 or path[-1] != 0 or not 3 <= len(path) <= 12:
            raise ValueError("Invalid depot or load")
        for node in path[1:-1]:
            if node in seen or not 1 <= node <= n:
                raise ValueError(f"Bad stop {node}")
            seen.add(node)
        for a, b in zip(path, path[1:]):
            if a == 0 or b == 0:
                depot += table.meters[a][b]
            else:
                inside += table.meters[a][b]
            seconds += table.seconds[a][b]
    if len(seen) != n:
        raise ValueError("Incomplete assignment")
    total = depot + inside
    return {"depot": depot, "internal": inside, "total": total}, seconds, total*5 + len(routes)*100000


def no_network(url):
    raise RuntimeError("Missing cached OSRM block. Re-run the corresponding scenario.")


def verify(folder):
    data = json.loads((folder / "result.json").read_text(encoding="utf-8"))
    client = Client("http://offline", data["graph"], request=no_network)
    points = list(map(tuple, data["points"]))
    table = client.table(points, Path("cache/r1"))
    if table.missing or table.hits != data["blocks"] or len(points) != data["sites"] + 1:
        raise ValueError(f"Missing or unexpected matrix data at {folder}")
    arms = dict(data["arms"])
    for path in folder.glob("D-*.json"):
        arms[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    for key, arm in arms.items():
        actual, seconds, price = check(arm["routes"], table, data["sites"])
        if (actual != arm["replayed_m"] or price != arm["replayed_vnd"]
                or seconds != arm.get("replayed_seconds", seconds)):
            raise ValueError(f"Replay mismatch for {folder}/{key}")
        for field, value in actual.items():
            if value - arms["C"]["replayed_m"][field] != arm["decision_m"][field]:
                raise ValueError(f"Decision mismatch for {folder}/{key}/{field}")
    print(folder, len(arms), "plans OK,", table.hits, "cached blocks")


if __name__ == "__main__":
    for area, size, seed in EXPERIMENTS:
        verify(RUNS / f"{area}-{size}-{seed}")
