"""Replay R10 benchmark, cache OSRM paths, generate a self-contained report."""

import csv
import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path

import numpy as np

from experiments.r8_intercity import Table, check
from experiments.r8_map import fetch
from experiments.r10 import HOME, LIMIT, OUT, ROOT, SCENARIOS, N, configs, seed_plan

DOCS = ROOT / "docs/experiments"
SRC = Path(__file__).parent


def metrics(routes, table, nearest):
    lengths, seconds, price = check(routes, table, N)
    if len(routes) != N // 10:
        raise ValueError("Incomplete fleet")
    together = sum(
        int(nearest[x - 1]) in route for route in routes for x in route[1:-1]
    )
    longest = max(sum(table.meters[a][b] for a, b in zip(r, r[1:])) for r in routes)
    return dict(
        total_m=lengths["total"],
        internal_m=lengths["internal"],
        max_m=longest,
        near_pct=round(100 * together / N, 1),
        vnd=price,
        drive_s=seconds,
    )


def read(scenario, edges):
    folder = HOME / scenario
    with np.load(folder / "500.npz") as f:
        m, s, p = f["meters"], f["seconds"], f["points"]
        baseline = int(f["baseline"])
        groups = f["groups"].tolist() if "groups" in f else ["depot"] + ["legacy"] * N
    coords = list(map(tuple, p.tolist()))
    table = Table(m.tolist(), s.tolist(), [], 0, 0, 0)
    digest = sha256(m.tobytes() + p.tobytes()).hexdigest()
    dist = m[1:, 1:].copy()
    np.fill_diagonal(dist, 10**10)
    nearest = dist.argmin(axis=1) + 1
    runs = {"R1": seed_plan(table.meters)}
    rows = []
    for name in ("R1", *configs(scenario)):
        ok = True
        if name != "R1":
            row = json.loads((folder / f"{LIMIT}s/500-{name}.json").read_text())
            if row["hash"] != digest or row["config"] != name or row["budget"] != LIMIT:
                raise ValueError(name)
            ok = row["valid"]
            if ok:
                routes = row["routes"]
                runs[f"{name}/{LIMIT}"] = routes
        else:
            routes = runs["R1"]
        stats = metrics(routes, table, nearest) if ok else {}
        if ok:
            if name == "R1":
                assert stats["total_m"] == baseline
            else:
                assert (
                    stats["vnd"] == row["price"] == row["checkpoints"][str(LIMIT)]
                    and stats["drive_s"] == row["drive_s"]
                )
        rows.append(
            dict(
                scenario=scenario,
                size=N,
                config=name,
                budget=LIMIT if name != "R1" else 0,
                valid=ok,
                baseline=baseline,
                median_nn_m=float(np.median(dist.min(1))),
                **stats,
            )
        )
    legs = {}
    for routes in runs.values():
        for r in routes:
            for a, b in zip(r, r[1:]):
                idx = edges.setdefault((coords[a], coords[b]), len(edges))
                legs[f"{a},{b}"] = [idx, int(m[a, b]), int(s[a, b])]
    return dict(points=coords, groups=groups, runs=runs, legs=legs, rows=rows)


def edge_key(pair):
    return sha256(json.dumps(pair).encode()).hexdigest()


def geometry(pair):
    key = edge_key(pair)
    file = HOME / "paths" / (key + ".json")
    if file.exists():
        return json.loads(file.read_text())
    path = fetch(pair)
    file.write_text(json.dumps(path))
    return path


def build():
    edges = {}
    data = {name: read(name, edges) for name in SCENARIOS}
    rows = [r for name in SCENARIOS for r in data[name]["rows"]]
    with (DOCS / "R10.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(len(edges), "directed legs", flush=True)
    (HOME / "paths").mkdir(exist_ok=True)
    cache = HOME / "geometry.json"
    known = json.loads(cache.read_text()) if cache.exists() else {}
    missing = [pair for pair in edges if edge_key(pair) not in known]
    if missing:
        with ThreadPoolExecutor(6) as pool:
            known.update(zip(map(edge_key, missing), pool.map(geometry, missing)))
        cache.write_text(json.dumps(known, separators=(",", ":")))
    data["paths"] = [known[edge_key(pair)] for pair in edges]

    def source(name):
        return (SRC / name).read_text(encoding="utf-8-sig")

    js = (
        source("r8_explorer.js")
        .replace("/*MAP*/{}", json.dumps(data, separators=(",", ":")))
        .replace("/*BASE*/[]", (OUT / "base.json").read_text())
    )
    html = (
        source("r10_view.html")
        .replace("<!--EXPLORER-->", source("r8_explorer.html"))
        .replace("/*EXPLORER*/", js)
    )
    (DOCS / "R10.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
