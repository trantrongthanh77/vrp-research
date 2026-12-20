"""Cost-aware savings ranked by time saved, then relocate between trips."""

from _shift import relocate, savings_shift


def build(inst):
    return relocate(inst, savings_shift(inst, on="seconds", money=True))
