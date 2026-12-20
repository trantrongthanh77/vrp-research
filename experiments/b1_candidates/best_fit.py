"""Prefer receivers that end up nearly full, like best-fit bin packing."""


def rank(f):
    room = min(f["kg_left"] / f["kg_cap"], f["liters_left"] / f["liters_cap"])
    return f["cost"] + 0.05 * f["fixed"] * room
