"""Record the time curve of ALNS for the same city case and seeds as PyVRP."""

import argparse
import json
from pathlib import Path

from vrp.r2.bench import problem

from .r4_search import search

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--seconds", type=float, default=120)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("seconds must be positive")
    result = search(problem("city"), seed=args.seed, seconds=args.seconds)
    folder = Path("runs/r4")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"long-{args.seed}.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    print(result["checkpoints"])
