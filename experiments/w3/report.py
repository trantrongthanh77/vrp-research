"""Recompute both selections and the paired comparison from individual runs."""

import csv
import json
import statistics
from pathlib import Path
from tempfile import TemporaryDirectory

from experiments import r12_seeds, w0
from experiments.w2.worker import BASE, CONTROLS
from experiments.w3.benchmark import select, shortlist, verify
from experiments.w3 import protocol as w3
from experiments.w3.protocol import ARMS


def comparison(rows, method, reference, interval=False):
    """Align by day/seed/budget before measuring gains. Never score a fallback."""
    def indexed(name):
        data = {}
        for row in rows:
            if row["method"] == name:
                key = (row["day"], row["seed"], row["budget"])
                if key in data:
                    raise ValueError(f"Duplicate {name} run at {key}")
                data[key] = row
        return data

    trial, base = indexed(method), indexed(reference)
    if not trial or trial.keys() != base.keys():
        raise ValueError(f"Unpaired runs for {method} vs {reference}")
    failed = sum(trial[k]["status"] != "ok" or base[k]["status"] != "ok" for k in trial)
    result = dict(method=method, versus=reference, pairs=len(trial), failed=failed,
                  wins=None, mean_pct=None)
    if failed:
        return result
    groups = {}
    for key, r in trial.items():
        cost = base[key]["final_vnd"]
        gain = 100 * (cost - r["final_vnd"]) / cost
        groups.setdefault(key[1], []).append(gain)
    if len({len(v) for v in groups.values()}) != 1:
        raise ValueError("Unbalanced seed groups")
    means = [statistics.fmean(groups[seed]) for seed in sorted(groups)]
    mean = statistics.fmean(means)
    result.update(wins=sum(v > 0 for group in groups.values() for v in group),
                  mean_pct=round(mean, 6))
    if interval:
        lo, hi = r12_seeds.bootstrap(means)
        direction = method if lo > 0 else reference if hi < 0 else None
        result.update(seeds=len(means), ci_low=round(lo, 6), ci_high=round(hi, 6),
                      favored=direction)
        if reference == BASE:
            result["meets_w2_target"] = mean >= 0.5 and lo > 0
    return result


def analyze(rows, protocol=w3):
    groups = protocol.candidates()
    names = groups
    result, summary = {}, []
    for stage in protocol.DAYS:
        part = [r for r in rows if r["split"] == stage]
        selected = select(groups, names)
        verify(part, stage, selected, protocol)
        for method in [*selected, *CONTROLS]:
            if method == BASE:
                continue
            arm = next((k for k in ARMS if method in groups[k]), "control")
            summary.append(dict(split=stage, arm=arm, **comparison(part, method, BASE)))
        if stage == "dev":
            names = result["shortlist"] = shortlist(part, names, 3)
        elif stage == "val":
            names = result["frozen"] = shortlist(part, names, 1)
    if any(r["split"] not in protocol.DAYS for r in rows):
        raise ValueError("Unknown split")
    test = [r for r in rows if r["split"] == "test"]
    ai, rnd = (names[k][0] for k in ARMS)
    result["primary"] = comparison(test, ai, rnd, interval=True)
    result["by_budget"] = {
        str(b): comparison([r for r in test if r["budget"] == b], ai, rnd, interval=True)
        for b in protocol.BUDGETS
    }
    result["against_baseline"] = {
        arm: comparison(test, names[arm][0], BASE, interval=True) for arm in ARMS
    }
    return result, summary


def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def publish(rows, folder, protocol=w3):
    name = protocol.NAME
    result, summary = analyze(rows, protocol)
    write_csv(folder / f"{name}-runs.csv", rows, w0.FIELDS)
    write_csv(folder / f"{name}.csv", summary, list(summary[0]))
    for stem, data in [(f"{name}-rules", protocol.candidates()), (f"{name}-result", result)]:
        (folder / f"{stem}.json").write_text(json.dumps(data, indent=2) + "\n")
    return result


def check(folder=w0.DOCS, protocol=w3):
    name = protocol.NAME
    with (folder / f"{name}-runs.csv").open(newline="", encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for k in ("day", "seed", "budget"):
            row[k] = int(row[k])
        row["shifted"] = row["shifted"] == "True"
        row["final_vnd"] = int(row["final_vnd"]) if row["final_vnd"] else None
    with TemporaryDirectory() as temp:
        result = publish(rows, Path(temp), protocol)
        for filename in (f"{name}-rules.json", f"{name}-result.json", f"{name}.csv"):
            if (folder / filename).read_text() != (Path(temp) / filename).read_text():
                raise ValueError(f"Mismatch in {filename}")
    return result
