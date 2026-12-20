"""Savings with route shape factor 1.2: penalize joining far-apart ends."""

from _lib import savings_routes


def build(inst):
    return savings_routes(inst, lam=1.2)
