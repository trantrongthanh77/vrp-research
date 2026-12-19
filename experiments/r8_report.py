"""Regenerate the portable R8 benchmark tables and anonymised route summaries."""

import csv
import json
from hashlib import sha256
from itertools import groupby
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/r8"
DOCS = ROOT / "docs/experiments"
SIZES = (200, 500, 1000)
BASES = (
    "pci-gd",
    "path-gd",
    "lci-gd",
    "savings-gd",
    "christ-gd",
    "pci-gls",
    "path-gls",
    "pci-sa",
    "pci-tabu",
)
PY = ("py42", "py43", "py44")
WARM = ("warm-pci-gls", "warm-py42", "warm-py43", "warm-py44")


def routes_summary(routes, table):
    lengths = [sum(int(table[a, b]) for a, b in zip(r, r[1:])) for r in routes]
    mixed = sum(len({(stop - 1) % 6 for stop in r[1:-1]}) > 1 for r in routes)
    areas = ("Mỹ Tho", "Tân An", "Cần Thơ", "Biên Hòa", "Long Khánh", "TP.HCM")
    longest = routes[lengths.index(max(lengths))]
    groups = groupby((i - 1) % 6 for i in longest[1:-1])
    seq = " → ".join(f"{areas[g]} × {len(list(stops))}" for g, stops in groups)
    return dict(max_route_m=max(lengths), mixed_routes=mixed, longest_sequence=seq)


def record(row, matrix):
    n = row["size"]
    fee = 100000 * (n // 10)
    expected = sorted(int(k) for k in row["checkpoints"])
    prices = {
        f"m_{t}s": (v - fee) // 5 if v is not None else None
        for t in expected
        for v in [row["checkpoints"][str(t)]]
    }
    out = {
        k: row[k]
        for k in [
            "size",
            "config",
            "budget",
            "baseline",
            "valid",
            "wall_s",
            "cpu_s",
            "hash",
        ]
    }
    out.update(
        time_first_s=row["trace"][0][0] if row["trace"] else None,
        time_best_s=row["trace"][-1][0] if row["trace"] else None,
    )
    if row["routes"]:
        out.update(replay_returned_m=row["meters"]["total"])
    if row["valid"]:
        m = row["meters"]
        out.update(
            total_m=m["total"],
            depot_m=m["depot"],
            internal_m=m["internal"],
            vnd=row["price"],
            drive_s=row["drive_s"],
            **routes_summary(row["routes"], matrix),
        )
        if prices[f"m_{row['budget']}s"] != m["total"]:
            raise ValueError("Reported best differs from final route")
    out.update(prices)
    return {k: round(v, 5) if isinstance(v, float) else v for k, v in out.items()}


def read_runs():
    import numpy as np

    results = []
    for n in SIZES:
        files = list((OUT / "30s").glob(f"{n}-*.json"))
        files += list((OUT / "120s").glob(f"{n}-*.json"))
        with np.load(OUT / f"{n}.npz") as data:
            meters, points = data["meters"], data["points"]
        digest = sha256(meters.tobytes() + points.tobytes()).hexdigest()
        for path in sorted(files):
            row = json.loads(path.read_text(encoding="utf-8"))
            if row["hash"] != digest:
                raise ValueError("Mixed generations")
            results.append(record(row, meters))
    return results


def main():
    rows = read_runs()
    seen = {(r["size"], r["config"]) for r in rows if r["budget"] == 30}
    if not all((n, c) in seen for n in SIZES for c in BASES + PY + WARM):
        raise SystemExit("Still missing 30 second results")
    with (DOCS / "R8.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        fields = list(dict.fromkeys(k for row in rows for k in row))
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for n in SIZES:
        selected = [
            r for r in rows if r["size"] == n and r["budget"] == 30 and r["valid"]
        ]
        for group in (BASES, PY, WARM[:1], WARM[1:]):
            subset = sorted(
                (r for r in selected if r["config"] in group),
                key=lambda r: r["total_m"],
            )
            print(
                n,
                group[0],
                [(r["config"], r["total_m"]) for r in subset],
                "median",
                median(r["total_m"] for r in subset) if subset else None,
            )
    html = Path(__file__).with_name("r8_view.html").read_text(encoding="utf-8")
    explorer = Path(__file__).with_name("r8_explorer.html")
    js = explorer.with_suffix(".js").read_text(encoding="utf-8-sig")
    for layer in ("map", "base"):
        js = js.replace(
            "/*" + layer.upper() + "*/" + ("{}" if layer == "map" else "[]"),
            (OUT / f"{layer}.json").read_text(),
        )
    html = html.replace(
        "<!--EXPLORER-->", explorer.read_text(encoding="utf-8-sig")
    ).replace("/*EXPLORER*/", js)
    (DOCS / "R8.html").write_text(
        html.replace("/*DATA*/[]", json.dumps(rows)), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
