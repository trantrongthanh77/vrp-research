"""Savings that stops filling a route at 90% of the shift, leaving slack."""

from _shift import savings_shift


def build(inst):
    return savings_shift(inst, cap=0.9)
