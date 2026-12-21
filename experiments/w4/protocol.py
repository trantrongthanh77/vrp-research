"""W4 pairs a fresh AI batch with uniform sampling of the same pipelines."""

import json
import random
from functools import partial
from itertools import product
from types import SimpleNamespace

from experiments.w3.protocol import BUDGETS, COUNT, schedule
from experiments.w4.generate import OPTIONS, OUT, RULES, validate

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


def candidates(source=RULES):
    ai = json.loads(source.read_text())["rules"]
    if set(ai) != {f"ai{i:02}" for i in range(1, COUNT + 1)}:
        raise ValueError("Expected AI candidate identifiers ai01 through ai20")
    if len({validate(v) for v in ai.values()}) != COUNT:
        raise ValueError("Expected 20 distinct W4 pipelines")
    sampled = random.Random(SAMPLE_SEED).sample(list(space()), COUNT)
    return {"ai": ai, "random": {f"rnd{i:02}": r for i, r in enumerate(sampled, 1)}}


def tasks(stage, rules):
    return schedule(DAYS[stage], SEEDS[stage], rules, ORDER_SEED)


def with_rules(source):
    """Keep a fresh model batch separate from the published W4 inputs."""
    return SimpleNamespace(NAME=NAME, WORKER=WORKER, DAYS=DAYS, SEEDS=SEEDS,
                           SAMPLE_SEED=SAMPLE_SEED, ORDER_SEED=ORDER_SEED, BUDGETS=BUDGETS,
                           tasks=tasks, candidates=partial(candidates, source))
