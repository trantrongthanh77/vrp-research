"""Savings ranked by driving time saved instead of meters saved."""

from _shift import savings_shift


def build(inst):
    return savings_shift(inst, on="seconds")
