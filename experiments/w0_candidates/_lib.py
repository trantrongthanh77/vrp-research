"""Shared pieces for W0 constructors. Not a candidate itself.

An instance gives orders, types, counts, M (directed meters), S (directed
seconds), service seconds per stop and shift seconds (None for no limit).
A builder returns trips as [vehicle_type, [0, order, ..., 0]].
"""

import numpy as np


def fits(inst, kind, kg, liters):
    t = inst["types"][kind]
    return kg <= t["kg"] and liters <= t["liters"]


def ranked_kinds(inst):
    return sorted(range(len(inst["types"])), key=lambda k: inst["types"][k]["kg"])


def need(inst, kg, liters):
    """Rank of the smallest type that holds a load: 0 smallest, None if none."""
    return next((r for r, k in enumerate(ranked_kinds(inst)) if fits(inst, k, kg, liters)), None)


def counts_ok(inst, ranks, total=True):
    avail = [inst["counts"][k] for k in ranked_kinds(inst)]
    for r in range(0 if total else 1, len(avail)):
        if sum(1 for x in ranks if x >= r) > sum(avail[r:]):
            return False
    return True


def assign_types(inst, paths):
    """Smallest vehicle type that holds each path, heaviest path first."""
    orders = inst["orders"]
    left = list(inst["counts"])
    loads = [(sum(orders[x][0] for x in p[1:-1]), sum(orders[x][1] for x in p[1:-1]), p)
             for p in paths]
    plan = []
    for kg, liters, p in sorted(loads, key=lambda r: (-r[0], -r[1])):
        kind = next((k for k in ranked_kinds(inst) if left[k] and fits(inst, k, kg, liters)), None)
        if kind is None:
            raise ValueError("no vehicle left that holds this route")
        left[kind] -= 1
        plan.append([kind, p])
    return plan


def busy(inst, path):
    s = inst["S"]
    return int(sum(s[a, b] for a, b in zip(path, path[1:]))) + inst["service"] * (len(path) - 2)


def savings_routes(inst, lam=1.0, money=False, priority=None):
    """Clarke and Wright on the directed matrix, merging up to the largest
    vehicle, keeping enough large vehicles for the heavy routes and, when there
    is a shift, keeping each route within it. With money=True a merge must also
    lower fixed plus distance cost at the smallest type that holds it."""
    m, s, orders = inst["M"], inst["S"], inst["orders"]
    types, kinds = inst["types"], ranked_kinds(inst)
    n = len(orders) - 1
    cap = max(types, key=lambda t: t["kg"])
    shift = inst.get("shift")
    sav = m[1:, [0]] + m[[0], 1:] - lam * m[1:, 1:]
    if priority is not None:
        sav = priority(inst, sav)
    np.fill_diagonal(sav, -np.inf)
    flat = np.argsort(-sav, axis=None, kind="stable")
    route = {i: [i] for i in range(1, n + 1)}
    of = {i: i for i in range(1, n + 1)}
    load = {i: list(orders[i]) for i in range(1, n + 1)}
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
        if kg > cap["kg"] or liters > cap["liters"]:
            continue
        t_new = time[a] + time[b] - int(s[i, 0]) - int(s[0, j]) + int(s[i, j])
        if shift is not None and t_new > shift:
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


def or_opt(inst, plan, max_len=3, passes=3):
    """Move segments of 1 to 3 stops to a better place in the same trip."""
    m, s, shift = inst["M"], inst["S"], inst.get("shift")
    out = []
    for kind, path in plan:
        p = list(path)
        for _ in range(passes):
            better = False
            for L in range(1, max_len + 1):
                i = 1
                while i + L <= len(p) - 1:
                    seg = p[i:i + L]
                    rest = p[:i] + p[i + L:]
                    old = sum(int(m[a, b]) for a, b in zip(p, p[1:]))
                    best = None
                    for k in range(1, len(rest)):
                        if k == i:
                            continue
                        q = rest[:k] + seg + rest[k:]
                        new = sum(int(m[a, b]) for a, b in zip(q, q[1:]))
                        if new < old and (best is None or new < best[0]):
                            if shift is None or busy(inst, q) <= shift:
                                best = (new, q)
                    if best:
                        p, better = best[1], True
                    i += 1
            if not better:
                break
        out.append([kind, p])
    return out
