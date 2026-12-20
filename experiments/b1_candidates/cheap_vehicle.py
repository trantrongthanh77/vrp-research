"""Prefer cheaper vehicle types when insertion costs are close."""


def rank(f):
    return f["cost"] + 200 * f["delta_m"] ** 0.5 * (f["rate"] - 4)
