"""R3. All assignments of six jobs with exact per-truck tours and independent CP bound."""

import json
from functools import lru_cache
from itertools import combinations, permutations, product
from pathlib import Path

# km, one minute per km. Cost in thousands of VND.
KM = [
    [0, 80, 82, 60, 80, 82, 60],
    [80, 0, 4, 21, 20, 22, 22],
    [82, 4, 0, 23, 22, 24, 24],
    [60, 21, 23, 0, 22, 24, 6],
    [80, 20, 22, 22, 0, 4, 21],
    [82, 22, 24, 24, 4, 0, 23],
    [60, 22, 24, 6, 21, 23, 0],
]
JOBS = {
    1: (500, 200, 1),
    2: (150, 900, 3),
    3: (250, 500, 2),
    4: (450, 250, 1),
    5: (150, 850, 3),
    6: (250, 400, 1),
}
VEH = {"S": (600, 1200, 4, 100), "M": (1000, 1800, 6, 105), "L": (1500, 2200, 8, 140)}
NAMES = ["K", "A1", "A2", "A3", "B1", "B2", "B3"]


@lru_cache(None)
def shortest(ids):
    return min(
        (sum(KM[a][b] for a, b in zip((0, *seq), (*seq, 0))), seq)
        for seq in permutations(ids)
    )


def cp_minimum(fleet, jobs):
    from ortools.sat.python import cp_model

    m = cp_model.CpModel()
    active = {v: m.new_bool_var(v) for v in fleet}
    x = {(i, v): m.new_bool_var(f"{i}-{v}") for i in jobs for v in fleet}
    for i in jobs:
        m.add_exactly_one(x[i, v] for v in fleet)
    for v in fleet:
        for k in range(3):
            m.add(sum(jobs[i][k] * x[i, v] for i in jobs) <= VEH[v][k] * active[v])
    m.minimize(sum(active.values()))
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    status = solver.solve(m)
    if status == cp_model.INFEASIBLE:
        return None
    if status != cp_model.OPTIMAL:
        raise RuntimeError("CP bound unproven")
    return int(solver.objective_value)


def assignments(fleet, jobs=JOBS):
    fleet = sorted(fleet)
    # Minimize missed orders lexicographically before comparing money.
    for missed in range(len(jobs) + 1):
        found = False
        for dropped in combinations(jobs, missed):
            keep = [i for i in jobs if i not in dropped]
            for labels in product(fleet, repeat=len(keep)):
                owner = dict(zip(keep, labels))
                routes = {}
                for v in set(labels):
                    ids = tuple(i for i in keep if owner[i] == v)
                    used = [sum(jobs[i][k] for i in ids) for k in range(3)]
                    if any(used[k] > VEH[v][k] for k in range(3)):
                        break
                    km, seq = shortest(ids)
                    routes[v] = dict(
                        stops=[NAMES[i] for i in seq],
                        km=km,
                        load=used,
                        percent=[round(100 * used[k] / VEH[v][k], 1) for k in range(3)],
                    )
                else:
                    found = True
                    zones = sum(
                        max(0, len({owner[i] for i in group if i in keep}) - 1)
                        for group in [(1, 2, 3), (4, 5, 6)]
                    )
                    near = sum(
                        KM[a][b] <= 6 and owner[a] != owner[b]
                        for a, b in combinations(keep, 2)
                    )
                    km = sum(t["km"] for t in routes.values())
                    yield dict(
                        routes=routes,
                        km=km,
                        price=km + sum(VEH[v][3] for v in routes),
                        missed=[NAMES[j] for j in dropped],
                        splits=zones,
                        near=near,
                        longest=max((r["km"] for r in routes.values()), default=0),
                    )
        if found:
            break


def curve(rows):
    by_pair = {}
    for row in sorted(rows, key=lambda x: (x["price"], x["splits"], x["longest"])):
        by_pair.setdefault((row["price"], row["splits"]), row)
    return [
        r
        for (cost, s), r in by_pair.items()
        if not any(c <= cost and n <= s and (c, n) != (cost, s) for c, n in by_pair)
    ]


def study(fleet, jobs=JOBS):
    rows = list(assignments(fleet, jobs))
    price = min(r["price"] for r in rows)
    lower = cp_minimum(fleet, jobs)
    if (lower is None) != bool(rows[0]["missed"]):
        raise ValueError("Independent capacity checks disagree")
    policies = {}
    for pct in (0, 1, 3, 5):
        allowed = [r for r in rows if r["price"] * 100 <= price * (100 + pct)]
        policies[pct] = {
            key: min(allowed, key=lambda r: (r[key], r["price"], r["longest"]))
            for key in ("price", "splits", "near", "longest")
        }
    return dict(
        minimum_trucks=lower,
        full_service=lower is not None,
        assignments=len(rows),
        price=price,
        pareto=curve(rows),
        policies=policies,
    )


if __name__ == "__main__":
    results = {fleet: study(fleet) for fleet in ("SML", "ML", "SL", "SM")}
    results["shift"] = study("SML", {**JOBS, 3: (250, 800, 2), 6: (250, 100, 1)})
    assert study("LMS")["price"] == results["SML"]["price"]
    for label, row in results.items():
        print(
            label,
            row["minimum_trucks"],
            row["assignments"],
            [(p["price"], p["splits"], p["longest"]) for p in row["pareto"]],
        )
    Path("runs").mkdir(exist_ok=True)
    Path("runs/fleet.json").write_text(
        json.dumps(results, indent=2, sort_keys=True), encoding="utf-8"
    )
