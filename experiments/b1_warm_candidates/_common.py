"""Shared helpers for the warm-start candidates. Not a candidate itself."""


def open_order(inst):
    """Vehicle types to open, largest first, as many as the fleet holds."""
    kinds = sorted(range(len(inst["types"])), key=lambda k: -inst["types"][k]["kg"])
    return [k for k in kinds for _ in range(inst["counts"][k])]


def fits(inst, kind, kg, liters):
    t = inst["types"][kind]
    return kg <= t["kg"] and liters <= t["liters"]


def assign_types(inst, paths):
    """Give each path the smallest vehicle type that holds it, heaviest path first."""
    orders = inst["orders"]
    left = list(inst["counts"])
    loads = [(sum(orders[x][0] for x in p[1:-1]), sum(orders[x][1] for x in p[1:-1]), p)
             for p in paths]
    plan = []
    kinds = sorted(range(len(left)), key=lambda k: inst["types"][k]["kg"])
    for kg, liters, p in sorted(loads, key=lambda r: (-r[0], -r[1])):
        kind = next((k for k in kinds if left[k] and fits(inst, k, kg, liters)), None)
        if kind is None:
            raise ValueError("no vehicle left that holds this route")
        left[kind] -= 1
        plan.append([kind, p])
    return plan


def big_only(inst):
    """Orders that fit only the largest vehicle type."""
    orders, types = inst["orders"], inst["types"]
    top = max(range(len(types)), key=lambda k: types[k]["kg"])
    return {x for x in range(1, len(orders))
            if not any(fits(inst, k, *orders[x]) for k in range(len(types)) if k != top)}


def need(inst, kg, liters):
    """Rank of the smallest type that holds a load: 0 smallest, None if none."""
    kinds = sorted(range(len(inst["types"])), key=lambda k: inst["types"][k]["kg"])
    return next((r for r, k in enumerate(kinds) if fits(inst, k, kg, liters)), None)


def counts_ok(inst, ranks, total=True):
    """Can routes needing these type ranks be given distinct vehicles?

    With total=False only the larger types are checked, which is what a merge
    can break: merging never adds routes, it may raise the type one needs.
    """
    kinds = sorted(range(len(inst["types"])), key=lambda k: inst["types"][k]["kg"])
    avail = [inst["counts"][k] for k in kinds]
    for r in range(0 if total else 1, len(avail)):
        if sum(1 for x in ranks if x >= r) > sum(avail[r:]):
            return False
    return True


def insert_left(inst, plan, left):
    """Cheapest feasible insertion of leftover orders into existing trips, or
    into a new trip on a vehicle that is still free."""
    m, orders, types = inst["M"], inst["orders"], inst["types"]
    for x in sorted(left, key=lambda y: -max(orders[y])):
        best = None
        for i, (kind, path) in enumerate(plan):
            kg = sum(orders[y][0] for y in path[1:-1]) + orders[x][0]
            liters = sum(orders[y][1] for y in path[1:-1]) + orders[x][1]
            if not fits(inst, kind, kg, liters):
                continue
            for k in range(1, len(path)):
                d = (m[path[k - 1], x] + m[x, path[k]] - m[path[k - 1], path[k]]) * types[kind]["rate"]
                if best is None or d < best[0]:
                    best = (d, i, k)
        used = [sum(1 for k, _ in plan if k == j) for j in range(len(types))]
        for j, t in enumerate(types):
            if used[j] < inst["counts"][j] and fits(inst, j, *orders[x]):
                d = t["fixed"] + t["rate"] * (m[0, x] + m[x, 0])
                if best is None or d < best[0]:
                    best = (d, None, j)
        if best is None:
            raise ValueError(f"order {x} fits no trip")
        _, i, k = best
        if i is None:
            plan.append([k, [0, x, 0]])
        else:
            plan[i][1].insert(k, x)
    return plan
