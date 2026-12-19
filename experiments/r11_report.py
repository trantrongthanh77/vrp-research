"""Build R11 fleet explorer after independent feasibility and cost replay."""

import csv
import json
from concurrent.futures import ThreadPoolExecutor

from experiments.r10 import OUT as R8
from experiments.r10_report import DOCS, SRC, edge_key, geometry
from experiments.r11 import (
    CONFIGS,
    FLEETS,
    HOME,
    LIMIT,
    OUT,
    TYPES,
    demands,
    digest,
    load,
    replay,
)


def combine_single(trips, jobs, counts, m, s):
    """Best strictly improving single-customer route elimination at fixed order."""
    stats = replay(trips, jobs, counts, m, s)
    options = []
    for i, (_, r) in enumerate(trips):
        if len(r) != 3:
            continue
        x = r[1]
        for j, (kind, target) in enumerate(trips):
            t = TYPES[kind]
            if (
                i == j
                or stats[j]["kg"] + jobs[x][0] > t["kg"]
                or stats[j]["liters"] + jobs[x][1] > t["liters"]
            ):
                continue
            for k, (a, b) in enumerate(zip(target, target[1:]), 1):
                saving = stats[i]["vnd"] - t["rate"] * int(m[a, x] + m[x, b] - m[a, b])
                if saving > 0:
                    options.append((saving, i, j, k, x))
    if not options:
        return None
    saving, i, j, k, x = max(options)
    new = [(kind, r.copy()) for kind, r in trips]
    new[j][1].insert(k, x)
    new.pop(i)
    after = replay(new, jobs, counts, m, s)
    assert sum(t["vnd"] for t in stats) - sum(t["vnd"] for t in after) == saving
    return new, dict(saving=saving, source=i, target=j, point=x, after=j - int(i < j))


def scenario(name, edges, manifest):
    p, m, s, groups = load(name)
    coords = list(map(tuple, p.tolist()))
    jobs = demands()
    runs, loads, legs, rows = {}, {}, {}, []
    for fleet, counts in FLEETS.items():
        for cfg in CONFIGS:
            file = OUT / f"{name}-{fleet}-{cfg}.json"
            row = json.loads(file.read_text())
            assert (row["name"], row["fleet"], row["config"], row["budget"]) == (
                name,
                fleet,
                cfg,
                LIMIT,
            )
            assert row["digest"] == digest(p, m, s, jobs, counts)
            trips = row["routes"]
            valid = bool(
                trips
                and row["trace"]
                and row["trace"][-1][0] <= LIMIT
                and row["trace"][-1][1] == row["price"]
            )
            assert valid == row["valid"]
            info = dict(
                scenario=name,
                config=fleet + "-" + cfg,
                size=500,
                budget=LIMIT,
                valid=valid,
                wall_s=round(row["wall"], 3),
                fleet=fleet,
            )
            rows.append(info)
            if not trips:
                continue
            stats = replay(trips, jobs, counts, m, s)
            assert sum(t["vnd"] for t in stats) == row["price"]
            if not valid:
                continue
            variants = [(info, trips, stats)]
            if fleet == "mixed" and cfg == "py42":
                move = combine_single(trips, jobs, counts, m, s)
                if move:
                    new, change = move
                    extra = dict(
                        info, config="mixed-merge", budget=0, wall_s=None, change=change
                    )
                    rows.append(extra)
                    variants.append((extra, new, replay(new, jobs, counts, m, s)))
            for info, trips, stats in variants:
                key = info["config"] + "/" + str(info["budget"])
                routes = [r for _, r in trips]
                runs[key] = routes
                loads[key] = stats
                sizes = [sum(t["kind"] == k for t in stats) for k in range(3)]
                info.update(
                    vnd=sum(t["vnd"] for t in stats),
                    total_m=sum(t["meters"] for t in stats),
                    used=len(routes),
                    available=sum(counts),
                    small=sizes[0],
                    medium=sizes[1],
                    large=sizes[2],
                )
                for field in ("kg", "liters"):
                    cap = sum(TYPES[t["kind"]][field] for t in stats)
                    info[field + "_pct"] = round(
                        100 * sum(t[field] for t in stats) / cap, 2
                    )
                for idx, ((kind, r), stat) in enumerate(zip(trips, stats), 1):
                    t = TYPES[kind]
                    manifest.append(
                        dict(
                            scenario=name,
                            config=info["config"],
                            vehicle=idx,
                            capacity_kg=t["kg"],
                            capacity_liters=t["liters"],
                            **stat,
                            stops=len(r) - 2,
                            sequence=" ".join(map(str, r)),
                        )
                    )
                    for a, b in zip(r, r[1:]):
                        ref = edges.setdefault((coords[a], coords[b]), len(edges))
                        legs[f"{a},{b}"] = [ref, int(m[a, b]), int(s[a, b])]
    return dict(
        points=coords,
        groups=groups,
        runs=runs,
        loads=loads,
        legs=legs,
        rows=rows,
        jobs=jobs,
        types=TYPES,
    )


def csv_file(name, rows):
    with (DOCS / name).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(dict.fromkeys(k for row in rows for k in row))
        )
        writer.writeheader()
        writer.writerows(rows)


def build():
    edges, manifest = {}, []
    data = {name: scenario(name, edges, manifest) for name in ("S4", "S5")}
    csv_file(
        "R11.csv",
        [row for d in data.values() for row in d["rows"] if "change" not in row],
    )
    csv_file("R11-trucks.csv", manifest)
    csv_file(
        "R11-orders.csv",
        [dict(point=i, kg=k, liters=l) for i, (k, l) in enumerate(demands()) if i],
    )
    cache = OUT / "geometry.json"
    known = json.loads(
        (cache if cache.exists() else HOME / "geometry.json").read_text()
    )
    missing = [p for p in edges if edge_key(p) not in known]
    print(len(edges), len(missing), flush=True)
    with ThreadPoolExecutor(6) as pool:
        known.update(zip(map(edge_key, missing), pool.map(geometry, missing)))
    cache.write_text(
        json.dumps(
            {edge_key(p): known[edge_key(p)] for p in edges}, separators=(",", ":")
        )
    )
    data["paths"] = [known[edge_key(p)] for p in edges]

    def source(file):
        return (SRC / file).read_text(encoding="utf-8-sig")

    js = (
        source("r8_explorer.js")
        .replace("/*MAP*/{}", json.dumps(data, separators=(",", ":")))
        .replace("/*BASE*/[]", (R8 / "base.json").read_text())
    )
    html = (
        source("r11_view.html")
        .replace("<!--EXPLORER-->", source("r8_explorer.html"))
        .replace("/*EXPLORER*/", js)
    )
    (DOCS / "R11.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
