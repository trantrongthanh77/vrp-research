"""Run savings with shape factors 1.0, 1.2 and 1.4 and keep the cheapest plan."""

from _lib import savings_routes


def price(inst, plan):
    m = inst["M"]
    return sum(inst["types"][k]["fixed"]
               + inst["types"][k]["rate"] * sum(int(m[a, b]) for a, b in zip(p, p[1:]))
               for k, p in plan)


def build(inst):
    plans = []
    for lam in (1.0, 1.2, 1.4):
        try:
            plans.append(savings_routes(inst, lam=lam))
        except ValueError:
            continue
    if not plans:
        raise ValueError("no savings variant fits the fleet")
    return min(plans, key=lambda p: price(inst, p))
