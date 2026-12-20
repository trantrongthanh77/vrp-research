"""Savings, then the R12-style trip removal from B0 before PyVRP starts."""

from savings import build as savings


def build(inst):
    from experiments.b0 import eliminate

    return eliminate(inst["b0"], savings(inst), lambda f: f["cost"])["routes"]
