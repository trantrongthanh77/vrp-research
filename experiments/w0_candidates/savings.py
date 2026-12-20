"""Baseline: Clarke and Wright savings, the frozen B1 warm-start rule, now
also keeping each route within the shift when there is one."""

from _lib import savings_routes


def build(inst):
    return savings_routes(inst)
