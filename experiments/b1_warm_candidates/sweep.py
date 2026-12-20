"""Sweep: sort orders by angle around the depot and fill the largest free
vehicle in that order, then the next."""

import math

from _common import fits, insert_left, open_order


def build(inst):
    p, orders = inst["points"], inst["orders"]
    x0, y0 = p[0]
    todo = sorted(range(1, len(orders)),
                  key=lambda i: math.atan2(p[i][1] - y0, p[i][0] - x0))
    plan = []
    kinds = iter(open_order(inst))
    kind = next(kinds)
    t, path, kg, liters = inst["types"][kind], [0], 0, 0
    later = []
    for x in todo:
        w, v = orders[x]
        if not fits(inst, kind, w, v):
            later.append(x)  # inserted into a larger trip at the end
            continue
        if kg + w > t["kg"] or liters + v > t["liters"]:
            plan.append([kind, path + [0]])
            kind = next(kinds)  # StopIteration: fleet too small
            t, path, kg, liters = inst["types"][kind], [0], 0, 0
            if not fits(inst, kind, w, v):
                later.append(x)
                continue
        path.append(x)
        kg += w
        liters += v
    if len(path) > 1:
        plan.append([kind, path + [0]])
    return insert_left(inst, plan, later) if later else plan
