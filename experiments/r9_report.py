"""Replay paired samples and quantify poor grouping without ward boundaries."""

import csv
import json
from pathlib import Path

from experiments.r9 import DEST, METHODS, N, Table, check, sample, sha256


def metrics(routes, table, ids):
    m = table.meters
    parts, _, cost = check(routes, table, N)
    assert len(routes) == N // 10
    excess = []
    for r in routes:
        length = sum(m[a][b] for a, b in zip(r, r[1:]))
        direct = max(m[0][i] + m[i][0] for i in r[1:-1])
        excess.append(length - direct)
    mixed = sum(len({(ids[i] - 1) % 6 for i in r[1:-1]}) > 1 for r in routes)
    return dict(
        total=parts["total"],
        internal=parts["internal"],
        mixed=mixed,
        max_extra=max(excess),
        over50=sum(x > 50000 for x in excess),
        cost=cost,
    )


def report():
    rows = []
    for day in range(101, 106):
        ids, _, m, s = sample(day)
        table = Table(m.tolist(), s.tolist(), [], 0, 0, 0)
        for seed in (42, 43):
            for method in METHODS:
                row = json.loads((DEST / f"{day}-{seed}-{method}.json").read_text())
                assert row["digest"] == sha256(m.tobytes()).hexdigest()
                assert (row["day"], row["seed"], row["method"]) == (day, seed, method)
                initial = (
                    metrics(row["initial"], table, ids)["total"]
                    if row["initial"]
                    else None
                )
                result = metrics(row["routes"], table, ids)
                assert not row["valid"] or (
                    result["cost"] == row["trace"][-1][1] and row["trace"][-1][0] <= 10
                )
                rows.append(
                    dict(
                        day=day,
                        valid=row["valid"],
                        seed=seed,
                        method=method,
                        initial=initial,
                        init_s=round(row["init"], 5),
                        wall_s=round(row["wall"], 5),
                        **result,
                    )
                )
    with Path("docs/experiments/R9.csv").open("w", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    report()
