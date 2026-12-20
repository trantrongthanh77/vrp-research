"""R9-style insertion: seed each vehicle with the farthest open order, then add
the order and slot with the lowest directed detour until nothing fits."""

import numpy as np
from _common import big_only, insert_left, open_order


def build(inst):
    m, orders = inst["M"], inst["orders"]
    kg_all = np.array([o[0] for o in orders])
    l_all = np.array([o[1] for o in orders])
    left = np.arange(1, len(orders))
    big = big_only(inst)
    plan = []
    for kind in open_order(inst):
        if not len(left):
            break
        t = inst["types"][kind]
        fit = (kg_all[left] <= t["kg"]) & (l_all[left] <= t["liters"])
        pool = [i for i, x in enumerate(left) if x in big] or list(np.flatnonzero(fit))
        if not pool:
            continue
        k = max(pool, key=lambda i: m[0, left[i]])  # farthest order, big-only first
        route = [0, int(left[k]), 0]
        kg, liters = kg_all[left[k]], l_all[left[k]]
        left = np.delete(left, k)
        while len(left):
            ok = left[(kg + kg_all[left] <= t["kg"]) & (liters + l_all[left] <= t["liters"])]
            if not len(ok):
                break
            a, b = np.array(route[:-1]), np.array(route[1:])
            delta = m[a[:, None], ok] + m[ok, b[:, None]] - m[a, b][:, None]
            slot, j = divmod(int(delta.argmin()), len(ok))
            x = int(ok[j])
            route.insert(slot + 1, x)
            kg += kg_all[x]
            liters += l_all[x]
            left = left[left != x]
        plan.append([kind, route])
    return insert_left(inst, plan, [int(x) for x in left]) if len(left) else plan
