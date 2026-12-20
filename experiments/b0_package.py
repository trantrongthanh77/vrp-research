"""Build the B0 fixture in cases/b0 from the R10 matrices.

Each instance takes 80 orders from one family on one simulated day. S4 and S5
are submatrices of runs/r10 (OSRM car, directed). E is a Euclidean family
generated here, so B0 has one family without road data. Demands follow the R11
distribution with a seed per family and day. Three starting plans per
instance come from PyVRP with service time and the shift limit, stopped after
1, 10 and 100 iterations so they reproduce. Needs numpy, pyvrp and runs/r10; scoring the fixture
afterwards needs only the standard library.

    python -m experiments.b0_package
"""

import json
import math
import random
from hashlib import sha256

import numpy as np
import pyvrp
from pyvrp.stop import MaxIterations

from experiments import r11
from vrp import b0

N = 80
SERVICE = 600  # seconds per stop
SHIFT = 8 * 3600
# Three starting plans per instance, from weak to strong. Strong plans check
# that a rule does no harm; weak ones leave trips that can be retired.
STARTS = {"weak": 1, "medium": 10, "strong": 100}  # PyVRP iterations
SEED = 1
FAMILIES = ("S4", "S5", "E")
DAYS = {1: "dev", 2: "dev", 3: "dev", 4: "val", 5: "test"}
KG = ([20, 50, 90, 150, 300, 450], [0.22, 0.26, 0.24, 0.17, 0.08, 0.03])
DENSITY = ([0.6, 1.5, 2, 3.5, 5], [0.2, 0.25, 0.3, 0.2, 0.05])
MIX = (18, 24, 12)  # R11 mixed fleet proportions of 0.5, 1 and 2 t vehicles


def euclid(rng):
    pts = [(0.0, 0.0)] + [(rng.uniform(-15e3, 15e3), rng.uniform(-15e3, 15e3)) for _ in range(N)]
    meters = [[round(1.25 * math.dist(a, b)) for b in pts] for a in pts]
    seconds = [[round(x / 7) for x in row] for row in meters]  # about 25 km/h
    return [list(p) for p in pts], meters, seconds, None


def road(name, rng):
    p, m, s, _ = r11.load(name)
    ok = [x for x in range(1, len(m)) if s[0, x] + SERVICE + s[x, 0] <= SHIFT * 0.8]
    nodes = [0] + sorted(rng.sample(ok, N))
    sub = np.ix_(nodes, nodes)
    return p[nodes].tolist(), m[sub].tolist(), s[sub].tolist(), nodes


def fleet(orders):
    kg = sum(o[0] for o in orders)
    liters = sum(o[1] for o in orders)
    k = 0.01
    while True:
        counts = [max(1, math.ceil(c * k)) for c in MIX]
        cap = [sum(c * t[key] for c, t in zip(counts, r11.TYPES)) for key in ("kg", "liters")]
        if cap[0] >= 1.25 * kg and cap[1] >= 1.25 * liters:
            return counts
        k += 0.01


def start_plan(inst, label, iterations):
    types = inst["types"]
    kinds = [i for i, c in enumerate(inst["counts"]) if c]
    data = pyvrp.ProblemData(
        locations=[pyvrp.Location(0, 0) for _ in inst["meters"]],
        clients=[
            pyvrp.Client(i, delivery=inst["orders"][i], service_duration=inst["service"])
            for i in range(1, len(inst["orders"]))
        ],
        depots=[pyvrp.Depot(0)],
        vehicle_types=[
            pyvrp.VehicleType(
                num_available=inst["counts"][i],
                capacity=[types[i]["kg"], types[i]["liters"]],
                fixed_cost=types[i]["fixed"],
                unit_distance_cost=types[i]["rate"],
                shift_duration=inst["shift"],
            )
            for i in kinds
        ],
        distance_matrices=[np.asarray(inst["meters"], dtype=np.int64)],
        duration_matrices=[np.asarray(inst["seconds"], dtype=np.int64)],
    )
    res = pyvrp.solve(data, stop=MaxIterations(iterations), seed=SEED, collect_stats=False)
    if not res.is_feasible():
        raise ValueError(inst["id"])
    routes = [
        [kinds[r.vehicle_type()], [0, *[a.idx + 1 for a in r if a.is_client()], 0]]
        for r in res.best.routes()
    ]
    if b0.check(inst, routes)["vnd"] != int(res.cost()):
        raise ValueError("PyVRP cost differs from the validator")
    return dict(label=label, solver="pyvrp 0.14.1", seed=SEED, iterations=iterations,
                routes=routes, vnd=int(res.cost()))


def build(family, day):
    rng = random.Random(f"b0-{family}-{day}")
    points, meters, seconds, nodes = euclid(rng) if family == "E" else road(family, rng)
    kg = rng.choices(*KG, k=N)
    liters = [round(w * d) for w, d in zip(kg, rng.choices(*DENSITY, k=N))]
    orders = [[0, 0]] + [list(o) for o in zip(kg, liters)]
    inst = dict(
        id=f"{family}-d{day}", family=family, day=day, split=DAYS[day],
        types=r11.TYPES, counts=fleet(orders[1:]), service=SERVICE, shift=SHIFT,
        orders=orders, points=points, meters=meters, seconds=seconds,
        source=dict(
            matrix=None if nodes is None else f"runs/r10/{family}/500.npz",
            nodes=nodes,
            rng=f"random.Random('b0-{family}-{day}')",
        ),
    )
    inst["starts"] = [start_plan(inst, k, v) for k, v in STARTS.items()]
    inst["digest"] = b0.digest(inst)
    return inst


def write(inst):
    folder = b0.CASES / inst["split"]
    folder.mkdir(parents=True, exist_ok=True)
    text = json.dumps(inst, separators=(",", ":"))
    (folder / f"{inst['id']}.json").write_text(text + "\n", encoding="utf8")
    return sha256(text.encode()).hexdigest()[:12]


def shift_breaker(inst):
    """Extend one trip with small orders from others until only the shift fails."""
    types, orders = inst["types"], inst["orders"]
    plan = [[k, list(p)] for k, p in inst["starts"][-1]["routes"]]
    plan.sort(key=lambda r: -types[r[0]]["kg"])
    kind, path = plan[0]
    pool = sorted((x for _, p in plan[1:] for x in p[1:-1]), key=lambda x: orders[x][0])
    for x in pool:
        kg = sum(orders[y][0] for y in path[1:-1]) + orders[x][0]
        liters = sum(orders[y][1] for y in path[1:-1]) + orders[x][1]
        if kg > types[kind]["kg"] or liters > types[kind]["liters"]:
            continue
        path.insert(-1, x)
        for r in plan[1:]:
            if x in r[1]:
                r[1].remove(x)
        try:
            b0.check(inst, [r for r in plan if len(r[1]) > 2])
        except b0.Invalid as e:
            if e.code == "shift_exceeded":
                return [r for r in plan if len(r[1]) > 2]
            raise
    return None


def invalid_cases(insts):
    """Plans the validator must reject, each breaking one rule."""
    out = []

    def add(name, inst, routes, expect):
        out.append(dict(name=name, instance=inst["id"], routes=routes, expect=expect))

    for inst in insts:
        base = [[k, list(p)] for k, p in inst["starts"][-1]["routes"]]
        a = base[0][1]
        add("duplicate", inst, [[base[0][0], a[:-1] + [a[1], 0]]] + base[1:], "duplicate_order")
        add("missing", inst, [[base[0][0], [0] + a[2:]]] + base[1:] if len(a) > 3
            else base[1:], "missing_order")
        add("unknown", inst, [[base[0][0], a[:-1] + [len(inst["orders"]), 0]]] + base[1:],
            "unknown_order")
        heavy = max(range(1, len(inst["orders"])), key=lambda x: inst["orders"][x][0])
        small = [r for r in base if r[0] == 0 and heavy not in r[1]][:1]
        if small:
            moved = [[k, [x for x in p if x != heavy]] for k, p in base]
            moved = [r for r in moved if len(r[1]) > 2]
            i = next(i for i, r in enumerate(moved) if r[1] == small[0][1])
            moved[i] = [0, small[0][1][:-1] + [heavy, 0]]
            try:
                b0.check(inst, moved)
            except b0.Invalid as e:
                add("overload", inst, moved, e.code)
        long = shift_breaker(inst)
        if long:
            add("shift", inst, long, "shift_exceeded")
    codes = {c["expect"] for c in out}
    for need in ("duplicate_order", "missing_order", "unknown_order", "shift_exceeded"):
        if need not in codes:
            raise ValueError(f"no invalid case for {need}")
    if not codes & {"overload_kg", "overload_liters"}:
        raise ValueError("no overload case")
    return out


def main():
    insts = []
    for family in FAMILIES:
        for day in DAYS:
            inst = build(family, day)
            insts.append(inst)
            print(inst["id"], inst["split"], inst["counts"],
                  [(len(s["routes"]), s["vnd"]) for s in inst["starts"]], write(inst))
    cases = invalid_cases(insts)
    (b0.CASES / "invalid.json").write_text(json.dumps(cases) + "\n", encoding="utf8")
    print(len(cases), "invalid plans")


if __name__ == "__main__":
    main()
