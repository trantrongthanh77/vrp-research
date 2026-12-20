"""Clarke and Wright savings on the directed matrix, merging routes up to the
largest vehicle, then the smallest vehicle type that holds each route."""

import numpy as np
from _common import assign_types, counts_ok, need


def build(inst):
    m, orders = inst["M"], inst["orders"]
    n = len(orders) - 1
    cap = max(inst["types"], key=lambda t: t["kg"])
    s = m[1:, [0]] + m[[0], 1:] - m[1:, 1:]  # saving of driving i -> j directly
    np.fill_diagonal(s, -1)
    flat = np.argsort(-s, axis=None)
    route = {i: [i] for i in range(1, n + 1)}  # route id -> customers
    of = {i: i for i in range(1, n + 1)}
    load = {i: list(orders[i]) for i in range(1, n + 1)}
    rank = {i: need(inst, *orders[i]) for i in route}
    for f in flat:
        i, j = divmod(int(f), n)
        i, j = i + 1, j + 1
        if s[i - 1, j - 1] <= 0:
            break
        a, b = of[i], of[j]
        if a == b or route[a][-1] != i or route[b][0] != j:
            continue
        kg, liters = load[a][0] + load[b][0], load[a][1] + load[b][1]
        if kg > cap["kg"] or liters > cap["liters"]:
            continue
        r = need(inst, kg, liters)
        trial = [v for key, v in rank.items() if key not in (a, b)] + [r]
        # Keep merging while the fleet can still cover the routes; check only
        # when the merge raises the needed type, since counts_ok is O(routes).
        if r > max(rank[a], rank[b]) and not counts_ok(inst, trial, total=False):
            continue
        route[a] += route.pop(b)
        load[a] = [kg, liters]
        del load[b]
        rank[a] = r
        del rank[b]
        for x in route[a]:
            of[x] = a
    if not counts_ok(inst, list(rank.values())):
        raise ValueError("savings left more routes than vehicles")
    return assign_types(inst, [[0, *r, 0] for r in route.values()])
