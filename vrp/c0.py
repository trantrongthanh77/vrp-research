"""C0: read Solomon-format VRPTW files and check routes independently.

Standard library only. The Solomon format (also used by the Gehring and
Homberger instances) has a VEHICLE block with NUMBER and CAPACITY, then one
CUSTOMER row per node: id, x, y, demand, ready time, due date, service time.
Node 0 is the depot. Travel time equals Euclidean distance.

Scoring follows the common convention: fewer vehicles first, then total
distance. The rounding of distances differs between sources, so it is a
parameter: None keeps full double precision, an integer k rounds each leg to k
decimals. Check the official rules of a benchmark before comparing with its
best-known solutions.
"""

import math
import re
from hashlib import sha256


class Invalid(ValueError):
    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def parse(text):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    name = lines[0]
    try:
        v = next(i for i, ln in enumerate(lines) if ln.upper().startswith("VEHICLE"))
        c = next(i for i, ln in enumerate(lines) if ln.upper().startswith("CUSTOMER"))
    except StopIteration:
        raise ValueError("not a Solomon-format file") from None
    numbers = [ln for ln in lines[v + 1 : c] if re.fullmatch(r"[\d\s.]+", ln)]
    vehicles, capacity = (int(float(x)) for x in numbers[0].split()[:2])
    nodes = []
    for ln in lines[c + 1 :]:
        parts = ln.split()
        if len(parts) != 7 or not re.fullmatch(r"\d+", parts[0]):
            continue  # header rows
        i, x, y, q, ready, due, service = (float(p) for p in parts)
        if int(i) != len(nodes):
            raise ValueError(f"node {int(i)} out of order")
        nodes.append(dict(x=x, y=y, demand=q, ready=ready, due=due, service=service))
    if not nodes or nodes[0]["demand"] != 0:
        raise ValueError("missing depot")
    return dict(name=name, vehicles=vehicles, capacity=capacity, nodes=nodes,
                sha256=sha256(text.encode()).hexdigest())


def leg(inst, a, b, digits=None):
    p, q = inst["nodes"][a], inst["nodes"][b]
    d = math.hypot(p["x"] - q["x"], p["y"] - q["y"])
    return d if digits is None else round(d, digits)


def check(inst, routes, digits=None, eps=1e-9):
    """routes: lists of customer ids, without the depot. Returns score or raises."""
    nodes = inst["nodes"]
    n = len(nodes) - 1
    if len(routes) > inst["vehicles"]:
        raise Invalid("fleet_exceeded", f"{len(routes)} > {inst['vehicles']}")
    seen = set()
    total = 0.0
    for r in routes:
        if not r:
            raise Invalid("empty_route")
        for x in r:
            if not isinstance(x, int) or not 1 <= x <= n:
                raise Invalid("unknown_customer", repr(x))
            if x in seen:
                raise Invalid("duplicate_customer", str(x))
            seen.add(x)
        load = sum(nodes[x]["demand"] for x in r)
        if load > inst["capacity"]:
            raise Invalid("overload", f"{load} > {inst['capacity']}")
        clock = nodes[0]["ready"]
        prev = 0
        for x in r:
            d = leg(inst, prev, x, digits)
            total += d
            clock = max(clock + d, nodes[x]["ready"])
            if clock > nodes[x]["due"] + eps:
                raise Invalid("late", f"customer {x} at {clock:.2f} > {nodes[x]['due']}")
            clock += nodes[x]["service"]
            prev = x
        d = leg(inst, prev, 0, digits)
        total += d
        if clock + d > nodes[0]["due"] + eps:
            raise Invalid("late_return", f"{clock + d:.2f} > {nodes[0]['due']}")
    if len(seen) != n:
        raise Invalid("missing_customer", f"{n - len(seen)} missing")
    return dict(vehicles=len(routes), distance=total)


def better(a, b):
    """True when score a beats score b: fewer vehicles, then shorter distance."""
    return (a["vehicles"], a["distance"]) < (b["vehicles"], b["distance"])
