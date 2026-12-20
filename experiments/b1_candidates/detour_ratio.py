"""Penalize long detours in time relative to distance, which hurt shift slack."""


def rank(f):
    return f["cost"] + 0.5 * f["rate"] * max(0, f["delta_s"] * 7 - f["delta_m"])
