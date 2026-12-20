"""Cost-aware savings, then or-opt inside each trip."""

from _lib import or_opt, savings_routes


def build(inst):
    return or_opt(inst, savings_routes(inst, money=True))
