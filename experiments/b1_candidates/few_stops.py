"""Prefer receivers with fewer stops, so long trips do not keep growing."""


def rank(f):
    return f["cost"] * (1 + f["stops"] / 20)
