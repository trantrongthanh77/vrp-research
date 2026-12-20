"""Savings with route shape factor 1.4."""

from _lib import savings_routes


def build(inst):
    return savings_routes(inst, lam=1.4)
