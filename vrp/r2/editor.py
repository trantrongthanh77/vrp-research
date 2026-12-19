"""Editor operations for the bundled, closed-route E20 scenarios."""

import json
from dataclasses import asdict
from functools import lru_cache

from ..score import score
from .bench import ASSETS, problem


@lru_cache
def dataset(case):
    p = problem(case)
    if case == "city":
        raw = json.loads((ASSETS / "city.json").read_text(encoding="utf-8"))
        ids = raw["locations"]
        names = dict(zip(ids, raw["names"]))
        points = dict(zip(ids, raw["points"]))
        times = {
            (a, b): raw["seconds"][i][j]
            for i, a in enumerate(ids)
            for j, b in enumerate(ids)
        }
    else:
        names = {
            "K": "Kho",
            "AL": "Phường A · trái",
            "AR": "Phường A · phải",
            "BL": "Phường B · trái",
            "BR": "Phường B · phải",
        }
        points = {"K": [0, 0], "AL": [-2, 2], "AR": [2, 2], "BL": [-2, 3], "BR": [2, 3]}
        # Synthetic travel time at a constant 50 km/h.
        times = {key: round(m * 3.6 / 50) for key, m in p.meters.items()}
    plans = json.loads((ASSETS / "plans.json").read_text(encoding="utf-8"))[case]
    extra = json.loads((ASSETS / "extra.json").read_text(encoding="utf-8"))
    if case == "city":
        plans.update(extra["scenarios"])
    return (
        p,
        times,
        dict(
            names=names,
            points=points,
            plans=plans,
            frontier=extra["frontier"],
            orders={k: asdict(o) for k, o in p.orders.items()},
            vehicles={k: asdict(v) for k, v in p.vehicles.items()},
        ),
    )


def evaluate(case, plan):
    p, times, _ = dataset(case)
    result = score(p, plan)
    if not result.valid:
        return {"errors": [asdict(e) for e in result.errors]}
    rows = {}
    for r in result.routes:
        now = 8 * 3600
        arrival = {}
        for a, b, key in zip(r.stops, r.stops[1:], r.orders):
            now += times[a, b]
            arrival[key] = now
            now += 300
        rows[r.vehicle] = dict(
            kg=r.kg,
            liters=r.liters,
            meters=r.meters,
            vnd=r.total_vnd,
            arrival=arrival,
            end=now + times[r.stops[-2], p.depot],
        )
    return dict(meters=result.meters, vnd=result.total_vnd, rows=rows)


def options(case, plan, job):
    """An insertion index refers to the destination after removing the source."""
    p, _, _ = dataset(case)
    if job not in p.orders:
        raise ValueError("Unknown order")
    plan = {v: list(plan.get(v, [])) for v in p.vehicles}
    origin = next(v for v in plan if job in plan[v])
    moves, swaps = [], []
    for v in p.vehicles:
        after = {k: list(plan.get(k, [])) for k in p.vehicles}
        after[origin].remove(job)
        for i in range(len(after[v]) + 1):
            candidate = {**after, v: after[v][:i] + [job] + after[v][i:]}
            if candidate == plan:
                continue
            moves.append(
                dict(vehicle=v, index=i, plan=candidate, **evaluate(case, candidate))
            )
        if v != origin:
            for i, other in enumerate(plan.get(v, [])):
                candidate = {k: list(plan.get(k, [])) for k in p.vehicles}
                candidate[v][i] = job
                candidate[origin][candidate[origin].index(job)] = other
                swaps.append(
                    dict(
                        vehicle=v,
                        index=i,
                        other=other,
                        plan=candidate,
                        **evaluate(case, candidate),
                    )
                )
    for records in (moves, swaps):
        records.sort(key=lambda x: x.get("vnd", float("inf")))
    return dict(moves=moves, swaps=swaps)


def inspect_plan(case, plan, job):
    info = evaluate(case, plan)
    if "errors" not in info:
        info.update(options(case, plan, job))
    return info
