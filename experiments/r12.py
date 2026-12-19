"""R12: remove one complete trip per pass, keeping original truck IDs."""

import csv
import itertools
import json
from time import perf_counter

from experiments.r11 import (
    CONFIGS,
    FLEETS,
    LIMIT,
    TYPES,
    demands,
    digest,
    load,
    replay,
)
from experiments.r11 import OUT as BASE

OUT = BASE.parent / "r12"
DOCS = OUT.parents[1] / "docs" / "experiments"
WIDTH = 12


def candidate(i, routes, stats, jobs, mat):
    # State stores only changed receivers. Each tuple is immutable between siblings.
    free = {}
    for j, (kind, path) in routes.items():
        if j != i:
            t = TYPES[kind]
            free[j] = (t["kg"] - stats[j]["kg"], t["liters"] - stats[j]["liters"], path)
    order = []
    for x in routes[i][1][1:-1]:
        w, v = jobs[x]
        targets = [j for j, (a, b, _) in free.items() if a >= w and b >= v]
        if not targets:
            return None
        order.append((len(targets), -max(w * 2, v), x, targets))
    beam = [(0, (), {})]
    for _, _, x, targets in sorted(order):
        w, v = jobs[x]
        options = []
        for cost, ids, changes in beam:
            for j in targets:
                kg, liters, path = changes.get(j, free[j])
                if kg < w or liters < v:
                    continue
                delta, k = min(
                    (mat[a][x] + mat[x][b] - mat[a][b], k)
                    for k, (a, b) in enumerate(itertools.pairwise(path), 1)
                )
                price = cost + delta * TYPES[routes[j][0]]["rate"]
                options.append(
                    (price, ids + (j,), changes, kg - w, liters - v, path, k)
                )
        if not options:
            return None
        beam = []
        for price, ids, changes, kg, liters, path, k in sorted(
            options, key=lambda o: o[:2]
        )[:WIDTH]:
            updated = changes.copy()
            updated[ids[-1]] = (kg, liters, path[:k] + [x] + path[k:])
            beam.append((price, ids, updated))
    extra, _, changes = beam[0]
    saving = stats[i]["vnd"] - extra
    if saving > 0:
        return saving, {j: (routes[j][0], item[2]) for j, item in changes.items()}


def improve(trips, jobs, counts, m, s):
    routes = dict(enumerate(trips, 1))
    mat = m.tolist()

    def check():
        return dict(
            zip(routes, replay(routes.values(), jobs, counts, m, s), strict=True)
        )

    stats = check()

    def truck(j):
        return dict(id=j, **stats[j], route=routes[j][1])

    def total():
        return {
            key: sum(r[key] for r in stats.values())
            for key in ("vnd", "meters", "seconds")
        } | {"used": len(stats)}

    before = total()
    steps = []
    while True:
        best = 0
        for i in routes:
            option = candidate(i, routes, stats, jobs, mat)
            if option and option[0] > best:
                best, changes = option
                source = i
        if not best:
            break
        old = total()
        removed = truck(source)
        receivers = [truck(j) for j in sorted(changes)]
        del routes[source]
        routes.update(changes)
        stats = check()
        new = total()
        if old["vnd"] - new["vnd"] != best:
            raise ValueError("Insertion price differs from replay")
        steps.append(
            {
                "removed": removed,
                "before": receivers,
                "after": [truck(j) for j in sorted(changes)],
                "saved": best,
                "delta_m": new["meters"] - old["meters"],
            }
        )
    return {
        "before": before,
        "after": total(),
        "steps": steps,
        "trucks": [truck(j) for j in routes],
    }


def main():
    OUT.mkdir(exist_ok=True)
    jobs = demands()
    rows = []
    report = []
    points = {}
    for name in ("S4", "S5"):
        p, m, s, _ = load(name)
        points[name] = p.tolist()
        for fleet, counts in FLEETS.items():
            for cfg in CONFIGS:
                key = f"{name}-{fleet}-{cfg}"
                raw = json.loads((BASE / f"{key}.json").read_text())
                if not (
                    raw["valid"]
                    and raw["digest"] == digest(p, m, s, jobs, counts)
                    and (raw["name"], raw["fleet"], raw["config"]) == (name, fleet, cfg)
                    and raw["trace"][-1][0] <= raw["budget"] == LIMIT
                    and raw["trace"][-1][1] == raw["price"]
                ):
                    raise ValueError(key)
                start = perf_counter()
                result = improve(raw["routes"], jobs, counts, m, s)
                elapsed = round(perf_counter() - start, 4)
                a, b = result["before"], result["after"]
                if a["vnd"] != raw["price"]:
                    raise ValueError(key)
                row = {
                    "name": name,
                    "fleet": fleet,
                    "config": cfg,
                    "used": a["used"],
                    "remaining": b["used"],
                    "before_vnd": a["vnd"],
                    "after_vnd": b["vnd"],
                    "saved": a["vnd"] - b["vnd"],
                    "before_m": a["meters"],
                    "after_m": b["meters"],
                    "extra_s": elapsed,
                }
                rows.append(row)
                report.append(dict(**row, steps=result["steps"]))
                (OUT / f"{key}.json").write_text(
                    json.dumps(dict(**result, summary=row, digest=raw["digest"]))
                )
                print(
                    key,
                    row["saved"],
                    [len(z["removed"]["route"]) - 2 for z in result["steps"]],
                    elapsed,
                    flush=True,
                )
    with (DOCS / "R12.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    data = {"points": points, "rows": report, "jobs": jobs, "types": TYPES}
    page = (OUT.parents[1] / "experiments" / "r12_view.html").read_text(encoding="utf8")
    (DOCS / "R12.html").write_text(
        page.replace("__DATA__", json.dumps(data)), encoding="utf8"
    )


if __name__ == "__main__":
    main()
