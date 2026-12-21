"""Run both W3 search arms or verify the published comparison."""

import argparse
import json
from pathlib import Path

from experiments import w0
from experiments.w3.benchmark import run
from experiments.w3.protocol import OUT
from experiments.w3.report import check, publish


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    solve = sub.add_parser("run")
    solve.add_argument("--workers", type=int, choices=range(1, 13), default=12)
    solve.add_argument("--out", type=Path, default=OUT)
    verify = sub.add_parser("check")
    verify.add_argument("--folder", type=Path, default=w0.DOCS)
    args = parser.parse_args()
    if args.command == "run":
        result = publish(run(args.out, args.workers), args.out)
    else:
        result = check(args.folder)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
