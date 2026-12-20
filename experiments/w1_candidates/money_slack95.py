"""Cost-aware savings kept under 95% of the shift, then or-opt."""

from _shift import or_opt, savings_shift


def build(inst):
    return or_opt(inst, savings_shift(inst, cap=0.95, money=True))
