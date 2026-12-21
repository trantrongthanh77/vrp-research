"""Offline W2 worker. Interpret only bounded data, never Python from the model."""

import json
import random
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from experiments import w0, w1
from experiments.w0_candidates._lib import or_opt, savings_routes
from experiments.w2.generate import validate

BASE = "money_oropt"
CONTROLS = ["cold", "savings", BASE]
DAYS = {"dev": range(17, 21), "val": range(21, 23), "test": range(23, 25)}
SEEDS = {"dev": [31], "val": [32, 33], "test": list(range(34, 39))}


def priority(inst, saved, rule):
    # Convert distance and duration to typical round trips. Loads are fractions
    # of the largest vehicle. All terms use the original directed matrices.
    m, s = inst["M"], inst["S"]
    out, back = m[0, 1:], m[1:, 0]
    drive = s[1:, [0]] + s[[0], 1:] - s[1:, 1:]
    scale = max(1, np.mean(out + back))
    seconds = max(1, np.mean(s[0, 1:] + s[1:, 0]))
    radial = (out + back) / 2
    kg, liters = np.asarray(inst["orders"][1:]).T
    kg = kg / max(t["kg"] for t in inst["types"])
    liters = liters / max(t["liters"] for t in inst["types"])
    link = m[1:, 1:].astype(float)
    features = {
        "time_saved": lambda: drive / seconds,
        "link_length": lambda: link / scale,
        "link_time": lambda: s[1:, 1:] / seconds,
        "radial_gap": lambda: np.abs(radial[:, None] - radial) / scale,
        "remoteness": lambda: (radial[:, None] + radial) / scale,
        "asymmetry": lambda: (link - link.T) / scale,
        "weight": lambda: kg[:, None] + kg,
        "volume": lambda: liters[:, None] + liters,
        "load_gap": lambda: np.abs(kg[:, None] - kg),
        "shift_slack": lambda: 1 - (s[0, 1:, None] + s[1:, 1:] + s[1:, 0]
                                    + 2 * inst["service"]) / inst["shift"],
    }
    return (saved / scale + rule["a"] * features[rule["first"]]()
            + rule["b"] * features[rule["second"]]())


def build(inst, rule):
    validate(rule)
    plan = savings_routes(inst, money=True, priority=lambda i, s: priority(i, s, rule))
    return or_opt(inst, plan)


def run(item, split=None, constructor=build):
    task, rule = item

    def builder(name):
        if name in CONTROLS:
            return w0.builder(name)
        return lambda inst: constructor(inst, rule)

    row = w0.run(task, lambda family, day, shifted: w1.instance(family, day), builder)
    row["split"] = split or next(k for k, days in DAYS.items() if task[1] in days)
    return row


def tasks(stage, rules):
    items = [(("S5", d, seed, budget, method, True), rules.get(method))
             for d in DAYS[stage] for seed in SEEDS[stage] for budget in (5, 20)
             for method in CONTROLS + list(rules)]
    random.Random(2026).shuffle(items)
    return items


if __name__ == "__main__":
    job = json.load(sys.stdin)
    with ProcessPoolExecutor(job["workers"]) as pool:
        for row in pool.map(run, tasks(job["stage"], job["rules"])):
            print(json.dumps(row), flush=True)
