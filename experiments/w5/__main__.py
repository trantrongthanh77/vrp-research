"""Run W5 in Docker or reproduce its paired estimates from CSV."""

import argparse
from pathlib import Path

from experiments import w0
from experiments.w5.benchmark import run
from experiments.w5.protocol import OUT
from experiments.w5.report import check, publish


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    solve = sub.add_parser("run")
    solve.add_argument("--out", type=Path, default=OUT)
    solve.add_argument("--workers", type=int, choices=range(1, 13), default=12)
    replay = sub.add_parser("check")
    replay.add_argument("--folder", type=Path, default=w0.DOCS)
    args = parser.parse_args()
    if args.command == "run":
        table = publish(run(args.out, args.workers), args.out)
    else:
        table = check(args.folder)
    for row in table:
        if row["contrast"].endswith("_vs_baseline") and row["seconds"] == 20:
            print(row)


if __name__ == "__main__":
    main()
