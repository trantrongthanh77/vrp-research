"""Cost-aware savings, or-opt, then relocate between trips."""

from _shift import or_opt, relocate, savings_shift


def build(inst):
    return relocate(inst, or_opt(inst, savings_shift(inst, money=True)))
