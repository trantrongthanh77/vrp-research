"""Build the E20 evidence used by the offline UI."""

import json
from dataclasses import replace
from pathlib import Path

from ..exact import solve
from ..model import load
from .search import greedy, improve, routing

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "cases/r2"


def problem(case):
    if case == "city":
        return load(ASSETS / "city.json")
    p = load(ROOT / "cases/E00.json")
    if case == "shift":
        return replace(
            p,
            orders={
                **p.orders,
                "AL": replace(p.orders["AL"], kg=550),
                "AR": replace(p.orders["AR"], kg=450),
            },
        )
    if case != "fork":
        raise ValueError("Unknown case")
    return p


def run():
    results = {}
    for case in ("city", "fork", "shift"):
        p = problem(case)
        baselines = {"greedy": greedy(p), "routing": routing(p)}
        if case != "city":
            baselines["ward"] = {"X": ("AL", "AR"), "Y": ("BL", "BR")}
            optimum = solve(p).best_vnd
        for method, plan in baselines.items():
            stages = improve(p, plan)
            if case != "city" and stages[-1]["vnd"] != optimum:
                raise ValueError("E00 mismatch")
            print(
                case, method, [s["meters"] for s in stages], [s["vnd"] for s in stages]
            )
            results.setdefault(case, {})[method] = stages
    return results


if __name__ == "__main__":
    (ASSETS / "plans.json").write_text(json.dumps(run(), indent=2), encoding="utf-8")
