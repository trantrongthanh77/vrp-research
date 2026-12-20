"""R9-style insertion, then the R12-style trip removal from B0."""

from insertion import build as insertion


def build(inst):
    from experiments.b0 import eliminate

    return eliminate(inst["b0"], insertion(inst), lambda f: f["cost"])["routes"]
