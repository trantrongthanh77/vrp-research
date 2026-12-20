"""Cheapest first with a small deterministic jitter, to diversify the beam."""


def rank(f):
    h = (f["position"] * 2654435761 + f["stops"] * 40503 + f["kind"] * 97) % 1000
    return f["cost"] * (1 + h / 10000)
