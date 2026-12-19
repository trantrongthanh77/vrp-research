"""Reproduce the R1 benchmark, isolating Python peak RAM per scenario."""

import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys

from .sample import AREAS


RUNS = Path("runs/r1")
EXPERIMENTS = [("mixed", size, 42) for size in (50, 200, 500, 1000)] + [
    (area, 50, seed) for seed in (42, 43, 44) for area in AREAS if area != "mixed"
]


def summary(data):
    base = {key: data[key] for key in (
        "area", "seed", "sites", "orders", "zones", "blocks", "cache_bytes",
        "sample_s", "matrix_s", "http_s", "decode_s", "write_s", "cached_s",
        "python_peak_bytes", "server_peak_bytes", "missing", "asymmetric_pairs",
        "p95_snap_m", "max_snap_m", "screened", "rejected", "median_outbound_m",
        "median_nearest_m", "r0_setup_s", "compare_s", "audit_s", "source_hash"
    )}
    for name, arm in data["arms"].items():
        row = dict(base, arm=name)
        for key in ("estimated_m", "replayed_m", "prediction_m", "decision_m"):
            for part, value in arm[key].items():
                row[f"{key}_{part}"] = value
        for key in ("replayed_vnd", "decision_vnd", "replayed_seconds", "decision_seconds",
                    "matrix_transform_s", "solve_s", "replay_s"):
            row[key] = arm[key]
        yield {k: round(v, 6) if isinstance(v, float) else v for k, v in row.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--summarize-only", action="store_true", help="Reuse all existing reports")
    args = parser.parse_args()
    rows = []
    for area, size, seed in EXPERIMENTS:
        if not args.summarize_only:
            subprocess.run([sys.executable, "-m", "vrp.r1", "--area", area,
                            "--size", str(size), "--seed", str(seed)], check=True)
        path = RUNS / f"{area}-{size}-{seed}" / "result.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data["area"], data["sites"], data["seed"]) != (area, size, seed):
            raise ValueError(f"Scenario mismatch in {path}")
        rows.extend(summary(data))
    if len({row["source_hash"] for row in rows}) != 1:
        raise ValueError("Inconsistent Python source versions across scenarios")
    with (RUNS / "summary.csv").open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
