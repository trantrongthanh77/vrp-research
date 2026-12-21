"""W5 paired contrasts, including paired changes from the starting cost gap."""

import csv
import json
import math
import statistics
from itertools import product
from pathlib import Path

from experiments import r12_seeds, w0
from experiments.w3.report import write_csv
from experiments.w5.protocol import ARMS, CONTRASTS, DAYS, SECONDS, SEEDS

CLOCKS = ("total", "solver")
POINTS = ["start_vnd"] + [f"{c}_{t}s" for c in CLOCKS for t in SECONDS]
FIELDS = ["day", "seed", "method", "build_s", "wall_s", "iterations", "plan", *POINTS]
# Each switch is made in all four settings of the other two switches.
FACTORIAL = {
    "avg_or_opt": [("money_oropt", "money"), ("assign_opt", "assign"),
                   ("move16_opt", "move16"), ("ai06", "assign_move16")],
    "avg_assignment": [("assign", "money"), ("assign_opt", "money_oropt"),
                       ("assign_move16", "move16"), ("ai06", "move16_opt")],
    "avg_transfer": [("move16", "money"), ("move16_opt", "money_oropt"),
                     ("assign_move16", "assign"), ("ai06", "assign_opt")],
}


def validate(rows):
    expected = set(product(DAYS, SEEDS, ARMS))
    index = {}
    starts = {}
    for r in rows:
        key = (r["day"], r["seed"], r["method"])
        if key not in expected or key in index:
            raise ValueError(f"Unexpected or duplicate run {key}")
        if (not 0 < r["build_s"] <= SECONDS[0] or not math.isfinite(r["wall_s"])
                or r["wall_s"] + 0.000002 < SECONDS[-1] + r["build_s"]
                or r["iterations"] < 1 or not r["plan"]):
            raise ValueError(f"Invalid run metadata {key}")
        start = (r["start_vnd"], r["plan"])
        if starts.setdefault((r["day"], r["method"]), start) != start:
            raise ValueError(f"Starting plan changed across seeds {key}")
        # Build time is at most one second. Thus starts and checkpoints have
        # this chronological order for the fixed 1, 5, 10 and 20 second grid.
        costs = [r["start_vnd"]] + [r[f"{c}_{t}s"] for t in SECONDS for c in CLOCKS]
        if min(costs) <= 0 or costs != sorted(costs, reverse=True):
            raise ValueError(f"Invalid incumbent sequence {key}")
        index[key] = r
    if set(index) != expected:
        raise ValueError(f"Missing {len(expected - set(index))} runs")
    return index


def summarize(rows):
    index = validate(rows)
    table = []
    contrasts = {name: [pair] for name, pair in CONTRASTS.items()} | FACTORIAL
    for name, pairs in contrasts.items():
        def gain(day, seed, point):
            values = []
            for trial, reference in pairs:
                a = index[day, seed, trial][point]
                b = index[day, seed, reference][point]
                values.append(100 * (b - a) / b)
            return statistics.fmean(values)

        # The same starting plan is repeated in all five solver runs.
        starts = {d: gain(d, SEEDS[0], "start_vnd") for d in DAYS}
        identical = sum(all(index[d, SEEDS[0], a]["plan"] == index[d, SEEDS[0], b]["plan"]
                            for a, b in pairs) for d in DAYS)
        counts = dict(contrast=name, same_start_days=identical,
                      start_pct=round(statistics.fmean(starts.values()), 6),
                      start_wins=sum(x > 0 for x in starts.values()))
        for clock in CLOCKS:
            for t in SECONDS:
                point = f"{clock}_{t}s"
                values = {(d, s): gain(d, s, point) for d, s in product(DAYS, SEEDS)}
                means = [statistics.fmean(values[d, s] for d in DAYS) for s in SEEDS]
                lo, hi = r12_seeds.bootstrap(means)
                # Every seed covers every day. A paired drop is the same fixed
                # starting gap minus each resampled checkpoint gap.
                start = statistics.fmean(starts.values())
                avg = statistics.fmean(means)
                table.append(dict(**counts, clock=clock, seconds=t, pairs=len(values),
                                  wins=sum(v > 0 for v in values.values()),
                                  mean_pct=round(avg, 6), ci_low=round(lo, 6),
                                  ci_high=round(hi, 6), drop_pp=round(start - avg, 6),
                                  drop_low=round(start - hi, 6), drop_high=round(start - lo, 6)))
    return table


def methods(rows):
    result = []
    for name in ARMS:
        g = [r for r in rows if r["method"] == name]
        result.append(dict(method=name, build_ms=round(1000 * statistics.fmean(
            r["build_s"] for r in g), 2), **{
                p: round(statistics.fmean(r[p] for r in g)) for p in POINTS
            }))
    return result


def dashboard(table):
    names = {name: f"{a} so với {b}" for name, (a, b) in CONTRASTS.items()}
    names.update(avg_or_opt="Or-opt · trung bình bốn cặp bật và tắt",
                 avg_assignment="Phân xe theo chi phí · trung bình bốn cặp bật và tắt",
                 avg_transfer="Chuyển đơn · trung bình bốn cặp bật và tắt")
    payload = json.dumps(dict(names=names, rows=table), ensure_ascii=False, allow_nan=False)
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    return template.replace("__DATA__", payload)


def publish(rows, folder):
    table = summarize(rows)
    (folder / "W5.html").write_text(dashboard(table), encoding="utf8")
    averages = methods(rows)
    ordered = sorted(rows, key=lambda r: (r["day"], r["seed"], r["method"]))
    write_csv(folder / "W5-runs.csv", ordered, FIELDS)
    write_csv(folder / "W5.csv", table, list(table[0]))
    write_csv(folder / "W5-methods.csv", averages, list(averages[0]))
    return table


def check(folder=w0.DOCS):
    with (folder / "W5-runs.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for key in ("day", "seed", "iterations", *POINTS):
            row[key] = int(row[key])
        for key in ("build_s", "wall_s"):
            row[key] = float(row[key])
    table = summarize(rows)
    if (folder / "W5.html").read_text(encoding="utf8") != dashboard(table):
        raise ValueError("Mismatch in W5.html")
    for file, data in [("W5.csv", table), ("W5-methods.csv", methods(rows))]:
        with (folder / file).open(newline="") as f:
            if list(csv.DictReader(f)) != [{k: str(v) for k, v in r.items()} for r in data]:
                raise ValueError(f"Mismatch in {file}")
    return table
