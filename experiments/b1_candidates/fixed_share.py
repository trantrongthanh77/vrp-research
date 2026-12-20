"""Compare the insertion with the fixed cost it helps recover from the removed trip."""


def rank(f):
    share = f["source_vnd"] / max(1, f["source_stops"])
    return f["cost"] - 0.1 * min(f["cost"], share)
