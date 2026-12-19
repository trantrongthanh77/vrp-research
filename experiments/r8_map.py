"""Build portable route explorer data from the archived runs and local OSRM."""

import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen

import numpy as np
from shapely.geometry import LineString

from experiments.r8_report import OUT, SIZES
from vrp.r1.compare import plan


def fetch(pair):
    url = "http://127.0.0.1:5500/route/v1/driving/" + ";".join(
        "%.6f,%.6f" % p for p in pair
    )
    with urlopen(url + "?overview=full&geometries=geojson", timeout=30) as f:
        line = json.load(f)["routes"][0]["geometry"]["coordinates"]
    return [
        round(v * 100000)
        for p in LineString(line).simplify(0.00007, preserve_topology=False).coords
        for v in p
    ]


def build():
    data = {}
    edges = {}
    for n in SIZES:
        with np.load(OUT / f"{n}.npz") as d:
            pts = list(map(tuple, d["points"].tolist()))
            m, s = d["meters"], d["seconds"]
            runs = {"R1": plan(m.tolist())}
            assert sum(
                int(m[a, b]) for r in runs["R1"] for a, b in zip(r, r[1:])
            ) == int(d["baseline"])
        for t in (30, 120):
            for path in sorted((OUT / f"{t}s").glob(f"{n}-*.json")):
                row = json.loads(path.read_text())
                if row["valid"]:
                    runs[f"{row['config']}/{t}"] = row["routes"]
        legs = {}
        for routes in runs.values():
            assert sorted(i for r in routes for i in r[1:-1]) == list(range(1, n + 1))
            for r in routes:
                for a, b in zip(r, r[1:]):
                    idx = edges.setdefault((pts[a], pts[b]), len(edges))
                    legs[f"{a},{b}"] = [idx, int(m[a, b]), int(s[a, b])]
        data[n] = dict(points=pts, runs=runs, legs=legs)
    print(len(edges), flush=True)
    with ThreadPoolExecutor(6) as pool:
        data["paths"] = list(pool.map(fetch, edges))
    (OUT / "map.json").write_text(json.dumps(data, separators=(",", ":")))


if __name__ == "__main__":
    build()
