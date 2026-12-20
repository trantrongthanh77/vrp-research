"""Savings that accepts a merge only when fixed plus distance cost falls at the
vehicle type the merged route needs, for the mixed fleet."""

from _lib import savings_routes


def build(inst):
    return savings_routes(inst, money=True)
