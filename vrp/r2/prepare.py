"""Refresh the small, offline demonstration from R1 points and local OSRM."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..r1.osrm import Client
from ..r1.setup import SERVER, docker

# The first location is a central fictional depot, not the distant R1 depot.
INDICES = [10, 1, 40, 23, 36, 11, 8, 38, 18, 4, 13, 27, 33, 43, 17, 20, 29, 39, 5]
WEIGHTS = [
    150,
    190,
    125,
    180,
    130,
    145,
    110,
    165,
    145,
    200,
    135,
    120,
    140,
    125,
    175,
    135,
    150,
    145,
]
ROOT = Path(__file__).resolve().parents[2]


def main():
    source = json.loads(
        (ROOT / "runs/r1/urban-50-42/result.json").read_text(encoding="utf-8")
    )
    port = docker("port", SERVER, "5000/tcp").split(":")[-1]
    api = Client(f"http://127.0.0.1:{port}", source["graph"])
    points = [tuple(source["snaps"][i][:2]) for i in INDICES]
    table = api.table(points)
    if table.missing:
        raise ValueError("Unreachable demo locations")
    n = len(points)
    folder = ROOT / "cases/r2"
    folder.mkdir(exist_ok=True)
    ids = ["K"] + [f"D{i:02}" for i in range(1, n)]
    data = dict(
        depot="K",
        locations=ids,
        meters={"road": table.meters},
        seconds=table.seconds,
        vehicles={
            f"X{i}": dict(
                max_kg=1000,
                max_liters=1000,
                fixed_vnd=100000,
                vnd_per_km=5000,
                closed=True,
            )
            for i in range(1, 5)
        },
        orders={
            key: dict(kg=kg, liters=kg, location=key)
            for key, kg in zip(ids[1:], WEIGHTS, strict=True)
        },
        points=points,
        names=[source["names"][i] for i in INDICES],
        attribution="© OpenStreetMap contributors",
        map=source["graph"]["map"],
    )

    def route(pair):
        i, j = pair
        result = api.route([points[i], points[j]])
        return ids[i] + "/" + ids[j], result["geometry"]["coordinates"]

    with ThreadPoolExecutor(max_workers=3) as pool:
        lines = dict(
            pool.map(route, [(i, j) for i in range(n) for j in range(n) if i != j])
        )
    (folder / "city.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (folder / "paths.json").write_text(
        json.dumps(lines, separators=(",", ":")), encoding="utf-8"
    )
    print(n, len(lines), sum(WEIGHTS), flush=True)


if __name__ == "__main__":
    main()
