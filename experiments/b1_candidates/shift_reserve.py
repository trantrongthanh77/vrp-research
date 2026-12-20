"""Hand-written check rule: charge extra for using up a receiver's shift slack."""


def rank(f):
    used = 1 - f["shift_left"] / f["shift_cap"]
    return f["cost"] * (1 + used)
