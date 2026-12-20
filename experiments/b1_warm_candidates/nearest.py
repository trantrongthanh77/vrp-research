"""Nearest neighbour: fill the largest free vehicle, always driving to the
closest order that still fits, then open the next vehicle."""

from _common import big_only, insert_left, open_order


def build(inst):
    m, orders = inst["M"], inst["orders"]
    left = set(range(1, len(orders)))
    big = big_only(inst)
    plan = []
    for kind in open_order(inst):
        if not left:
            break
        t = inst["types"][kind]
        kg = liters = 0
        path, here = [0], 0
        while True:
            if path == [0] and big & left:  # big-only orders start big vehicles
                options = [x for x in big & left if kg + orders[x][0] <= t["kg"]]
                if options:
                    x = min(options, key=lambda y: m[0][y])
                    path.append(x)
                    left.discard(x)
                    kg, liters, here = orders[x][0], orders[x][1], x
                    continue
            options = [x for x in left
                       if kg + orders[x][0] <= t["kg"] and liters + orders[x][1] <= t["liters"]]
            if not options:
                break
            row = m[here]
            x = min(options, key=lambda y: row[y])
            path.append(x)
            left.discard(x)
            kg += orders[x][0]
            liters += orders[x][1]
            here = x
        if len(path) > 1:
            plan.append([kind, path + [0]])
    return insert_left(inst, plan, left) if left else plan
