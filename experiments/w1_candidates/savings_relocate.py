"""Savings, then move single orders between trips when money falls."""

from _shift import relocate, savings_shift


def build(inst):
    return relocate(inst, savings_shift(inst))
