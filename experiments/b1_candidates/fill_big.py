"""Hand-written check rule: prefer filling large vehicles that keep spare room."""


def rank(f):
    room = min(f["kg_left"] / f["kg_cap"], f["liters_left"] / f["liters_cap"])
    return f["cost"] - 0.05 * f["fixed"] * room
