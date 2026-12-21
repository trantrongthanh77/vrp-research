"""Shift-aware pieces for W1 constructors. Not a candidate itself.

Builds on the W0 helpers in experiments/w0_candidates/_lib.py, which the W1
loader puts on the path.
"""

import numpy as np
from experiments.w0_candidates._lib import assign_types, busy, counts_ok, fits, need, or_opt, ranked_kinds

__all__ = ["savings_shift", "relocate", "or_opt", "busy"]


def savings_shift(inst, on="meters", cap=1.0, money=False):
    """Savings with two shift-aware options.

    on="seconds" ranks merges by time saved instead of meters saved, which
    favours joining stops that are close in driving time on intercity legs.
    cap < 1 keeps each merged route below that share of the shift, leaving
    slack for the solver to move stops between routes.
    """
    m, s, orders = inst["M"], inst["S"], inst["orders"]
    types, kinds = inst["types"], ranked_kinds(inst)
    n = len(orders) - 1
    big = max(types, key=lambda t: t["kg"])
    shift = inst.get("shift")
    limit = None if shift is None else cap * shift
    base = s if on == "seconds" else m
    sav = (base[1:, [0]] + base[[0], 1:] - base[1:, 1:]).astype(float)
    np.fill_diagonal(sav, -np.inf)
    flat = np.argsort(-sav, axis=None, kind="stable")
    route = {i: [i] for i in range(1, n + 1)}
    of = {i: i for i in range(1, n + 1)}
    load = {i: list(orders[i]) for i in route}
    rank = {i: need(inst, *orders[i]) for i in route}
    dist = {i: int(m[0, i] + m[i, 0]) for i in route}
    time = {i: int(s[0, i] + s[i, 0]) + inst["service"] for i in route}

    def cost(r, d):
        t = types[kinds[r]]
        return t["fixed"] + t["rate"] * d

    for f in flat:
        i, j = divmod(int(f), n)
        i, j = i + 1, j + 1
        if sav[i - 1, j - 1] <= 0:
            break
        a, b = of[i], of[j]
        if a == b or route[a][-1] != i or route[b][0] != j:
            continue
        kg, liters = load[a][0] + load[b][0], load[a][1] + load[b][1]
        if kg > big["kg"] or liters > big["liters"]:
            continue
        t_new = time[a] + time[b] - int(s[i, 0]) - int(s[0, j]) + int(s[i, j])
        if limit is not None and t_new > limit:
            continue
        r = need(inst, kg, liters)
        d_new = dist[a] + dist[b] - int(m[i, 0]) - int(m[0, j]) + int(m[i, j])
        if money and cost(r, d_new) >= cost(rank[a], dist[a]) + cost(rank[b], dist[b]):
            continue
        if r > max(rank[a], rank[b]):
            trial = [v for key, v in rank.items() if key not in (a, b)] + [r]
            if not counts_ok(inst, trial, total=False):
                continue
        route[a] += route.pop(b)
        load[a] = [kg, liters]
        rank[a], dist[a], time[a] = r, d_new, t_new
        for key in (load, rank, dist, time):
            del key[b]
        for x in route[a]:
            of[x] = a
    if not counts_ok(inst, list(rank.values())):
        raise ValueError("savings left more routes than vehicles")
    return assign_types(inst, [[0, *r, 0] for r in route.values()])


def relocate(inst, plan, near=8, passes=2):
    """Move single orders to another trip when money falls, keeping loads and
    the shift. Only trips that hold one of the order's nearest stops are tried.
    A trip that loses its last order is dropped, saving its fixed cost."""
    m, orders, types = inst["M"], inst["orders"], inst["types"]
    shift = inst.get("shift")
    trips = [[k, list(p)] for k, p in plan]
    order_nn = np.argsort(m[1:, 1:] + m[1:, 1:].T, axis=1)[:, 1:near + 1] + 1
    for _ in range(passes):
        moved = False
        where = {x: t for t, (_, p) in enumerate(trips) for x in p[1:-1]}
        for x in range(1, len(orders)):
            a = where[x]
            ka, pa = trips[a]
            i = pa.index(x)
            shortened = pa[:i] + pa[i + 1:]
            if shift is not None and len(shortened) > 2 and busy(inst, shortened) > shift:
                continue
            gain = types[ka]["rate"] * (m[pa[i - 1], x] + m[x, pa[i + 1]] - m[pa[i - 1], pa[i + 1]])
            if len(pa) == 3:
                gain += types[ka]["fixed"]
            best = None
            for b in {where[int(y)] for y in order_nn[x - 1]} - {a}:
                kb, pb = trips[b]
                kg = sum(orders[y][0] for y in pb[1:-1]) + orders[x][0]
                liters = sum(orders[y][1] for y in pb[1:-1]) + orders[x][1]
                if not fits(inst, kb, kg, liters):
                    continue
                for k in range(1, len(pb)):
                    add = types[kb]["rate"] * (m[pb[k - 1], x] + m[x, pb[k]] - m[pb[k - 1], pb[k]])
                    if add < gain and (best is None or add < best[0]):
                        q = pb[:k] + [x] + pb[k:]
                        if shift is None or busy(inst, q) <= shift:
                            best = (add, b, q)
            if best:
                _, b, q = best
                trips[b][1] = q
                trips[a][1] = shortened
                where = {y: t for t, (_, p) in enumerate(trips) for y in p[1:-1]}
                moved = True
        trips = [t for t in trips if len(t[1]) > 2]
        if not moved:
            break
    return trips
