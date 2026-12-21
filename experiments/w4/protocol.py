"""W4 pairs a fresh AI batch with uniform sampling of the same pipelines."""

import json
import random
from itertools import product

from experiments.w3.protocol import ARMS, BUDGETS, COUNT, schedule
from experiments.w4.generate import OPTIONS, OUT, ROOT, RULES, validate

NAME = "W4"
WORKER = "experiments.w4.worker"
DAYS = {"dev": range(33, 37), "val": range(37, 39), "test": range(39, 41)}
SEEDS = {"dev": [51], "val": [52, 53], "test": list(range(54, 59))}
SAMPLE_SEED = 4100
ORDER_SEED = 4101


def space():
    for choices in product(*OPTIONS.values()):
        rule = dict(zip(OPTIONS, choices))
        try:
            validate(rule)
        except ValueError:
            continue
        yield rule


def candidates():
    ai = json.loads(RULES.read_text())["rules"]
    if len(ai) != COUNT or len({validate(v) for v in ai.values()}) != COUNT:
        raise ValueError("Expected 20 distinct W4 pipelines")
    sampled = random.Random(SAMPLE_SEED).sample(list(space()), COUNT)
    return {"ai": ai, "random": {f"rnd{i:02}": r for i, r in enumerate(sampled, 1)}}


def tasks(stage, rules):
    return schedule(DAYS[stage], SEEDS[stage], rules, ORDER_SEED)
