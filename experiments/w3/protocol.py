"""W3 fixed comparison of the full W2 model batch against uniform sampling."""

import json
import random
from itertools import combinations, product

from experiments.w2.generate import FEATURES, WEIGHTS, RULES, ROOT, validate
from experiments.w2.worker import CONTROLS

NAME = "W3"
WORKER = "experiments.w3.worker"
OUT = ROOT / "runs" / "w3"
ARMS = ("ai", "random")
DAYS = {"dev": range(25, 29), "val": range(29, 31), "test": range(31, 33)}
SEEDS = {"dev": [41], "val": [42, 43], "test": list(range(44, 49))}
BUDGETS = (5, 20)
SAMPLE_SEED = 3000
ORDER_SEED = 3001
COUNT = 20


def candidates():
    ai = json.loads(RULES.read_text())["rules"]
    if len(ai) != COUNT or len({validate(v) for v in ai.values()}) != COUNT:
        raise ValueError("Expected the complete W2 model batch")
    # Canonical feature order counts each formula exactly once. Sampling is
    # independent of the model so chance overlaps across arms are allowed.
    space = [dict(first=x, a=a, second=y, b=b) for x, y in combinations(FEATURES, 2)
             for a, b in product(WEIGHTS, repeat=2)]
    sampled = random.Random(SAMPLE_SEED).sample(space, COUNT)
    return {"ai": ai, "random": {f"rnd{i:02}": r for i, r in enumerate(sampled, 1)}}


def tasks(stage, rules):
    return schedule(DAYS[stage], SEEDS[stage], rules, ORDER_SEED)


def schedule(days, seeds, rules, order_seed):
    items = [(("S5", day, seed, budget, name, True), rules.get(name))
             for day in days for seed in seeds for budget in BUDGETS
             for name in CONTROLS + list(rules)]
    random.Random(order_seed).shuffle(items)
    return items
