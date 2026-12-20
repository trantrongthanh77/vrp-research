"""Baseline rule: explore the cheapest insertion first, as R12 does."""


def rank(f):
    return f["cost"]
