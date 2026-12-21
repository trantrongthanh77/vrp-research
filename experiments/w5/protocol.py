"""Fixed W5 arms. No selection on these days."""

import random
from typing import NamedTuple

from experiments.w2.generate import ROOT

OUT = ROOT / "runs" / "w5"
DAYS = (41, 42, 43)
SEEDS = (61, 62, 63, 64, 65)
SECONDS = (1, 5, 10, 20)
ORDER_SEED = 5001


class Arm(NamedTuple):
    money: bool = True
    assign: bool = False
    near: int = 0
    opt: str = "off"


# The first eight form a 2 x 2 x 2 factorial with monetary merging fixed.
ARMS = {
    "money": Arm(),
    "money_oropt": Arm(opt="after"),
    "assign": Arm(assign=True),
    "assign_opt": Arm(assign=True, opt="after"),
    "move16": Arm(near=16),
    "move16_opt": Arm(near=16, opt="after"),
    "assign_move16": Arm(assign=True, near=16),
    "ai06": Arm(True, True, 16, "after"),
    "savings": Arm(False),
    "savings_opt": Arm(False, opt="after"),
    "ai06_no_money": Arm(False, True, 16, "after"),
    "rnd15": Arm(True, True, 6, "before"),
    "rnd15_no_money": Arm(False, True, 6, "before"),
    "opt_move6": Arm(near=6, opt="before"),
    "assign_move6": Arm(assign=True, near=6),
    "opt_assign_move16": Arm(True, True, 16, "before"),
}

# Each pair measures the benefit of the first method over the second.
CONTRASTS = {
    "ai06_vs_baseline": ("ai06", "money_oropt"),
    "rnd15_vs_baseline": ("rnd15", "money_oropt"),
    "money_merge": ("money", "savings"),
    "baseline_money": ("money_oropt", "savings_opt"),
    "baseline_or_opt": ("money_oropt", "money"),
    "ai06_money": ("ai06", "ai06_no_money"),
    "ai06_assignment": ("ai06", "move16_opt"),
    "ai06_transfer": ("ai06", "assign_opt"),
    "ai06_or_opt": ("ai06", "assign_move16"),
    "rnd15_money": ("rnd15", "rnd15_no_money"),
    "rnd15_assignment": ("rnd15", "opt_move6"),
    "rnd15_transfer": ("rnd15", "assign_opt"),
    "rnd15_or_opt": ("rnd15", "assign_move6"),
    "opt_last_vs_first": ("ai06", "opt_assign_move16"),
    "neighbors_16_vs_6": ("opt_assign_move16", "rnd15"),
}


def tasks():
    items = [(day, seed, method) for day in DAYS for seed in SEEDS for method in ARMS]
    random.Random(ORDER_SEED).shuffle(items)
    return items
