"""Run the offline scenarios with python -m vrp."""

import argparse
import json
from pathlib import Path

from .r0 import run, scenarios


def _values(winners, side, key):
    return ",".join(map(str, sorted({w[side][key] for w in winners})))


def main():
    parser = argparse.ArgumentParser(description="Run all R0 scenarios and replay every optimum.")
    parser.add_argument("--output-dir", type=Path, default=Path("runs"), help="Directory for r0.json")
    args = parser.parse_args()
    output = args.output_dir / "r0.json"
    report = {}
    print("Case             Valid/All   Ties    Plan (m)    Road (m)    Plan (VND)    Road (VND)")
    for name, planning, road in scenarios():
        row = run(planning, road)
        report[name] = row
        winners = row["winners"]
        if not winners:
            raise RuntimeError(f"Unexpected infeasible scenario: {name}")

        counts = f"{row['feasible']}/{row['examined']}"
        print(f"{name:16} {counts:>9} {len(winners):6} "
              f"{_values(winners, 'planned', 'meters'):>11} {_values(winners, 'road', 'meters'):>11} "
              f"{row['best_vnd']:13} {_values(winners, 'road', 'total_vnd'):>13}")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Saved {output}")


if __name__ == "__main__":
    main()
