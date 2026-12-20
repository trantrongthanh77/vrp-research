"""Spend scarce capacity last: weigh cost by how much of the receiver's tightest
remaining resource the order uses up."""


def rank(f):
    use = max(
        f["order_kg"] / max(1, f["kg_left"] + f["order_kg"]),
        f["order_liters"] / max(1, f["liters_left"] + f["order_liters"]),
        f["delta_s"] / max(1, f["shift_left"] + f["delta_s"]),
    )
    return f["cost"] * (1 + use)
