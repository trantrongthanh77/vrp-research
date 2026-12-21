"""Replay selection and statistical checks without Docker, Ollama or new solves."""

import csv
import json
import tempfile
from pathlib import Path

from experiments import w0
from experiments.w2.__main__ import choose, load_rules, rank, report, verify
from experiments.w2.generate import RULES


def check(folder=w0.DOCS, source=RULES):
    rules = load_rules(source)
    with (folder / "W2-runs.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    stages = {name: [] for name in ("dev", "val", "test")}
    for row in rows:
        for k in ("day", "seed", "budget"):
            row[k] = int(row[k])
        row["shifted"] = row["shifted"] == "True"
        row["final_vnd"] = int(row["final_vnd"]) if row["final_vnd"] else None
        stages[row["split"]].append(row)

    verify(stages["dev"], "dev", rules)
    top = rank(stages["dev"], rules)[:3]
    verify(stages["val"], "val", dict.fromkeys(top))
    winner = choose(stages["val"], top)
    if winner:
        verify(stages["test"], "test", {winner: rules[winner]})
    elif stages["test"]:
        raise ValueError("Test opened without a validation winner")

    with tempfile.TemporaryDirectory() as tmp:
        result = report(rows, Path(tmp))
        if (folder / "W2.csv").read_text() != (Path(tmp) / "W2.csv").read_text():
            raise ValueError("W2 summary does not match the runs")
    observed = dict(top=top, winner=winner, result=result)
    if observed != json.loads((folder / "W2-result.json").read_text()):
        raise ValueError("W2 selection or decision differs")
    return observed


if __name__ == "__main__":
    print(json.dumps(check(), indent=2))
