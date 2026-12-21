"""Composable construction, assignment and improvement operators for W4."""

from itertools import pairwise

import numpy as np
from ortools.graph.python.linear_sum_assignment import SimpleLinearSumAssignment

from experiments.w0_candidates._lib import (assign_types, fits, need, or_opt, ranked_kinds,
                                             savings_routes)
from experiments.w1_candidates._shift import relocate
from experiments.w4.generate import validate


def clusters(m, count):
    """Farthest-first centers using round-trip road distance, excluding depot."""
    d = m[1:, 1:] + m[1:, 1:].T
    centers = [int(np.argmax(m[0, 1:] + m[1:, 0]))]
    nearest = d[centers[0]].copy()
    while len(centers) < min(count, len(d)):
        nearest[centers] = -1
        i = int(np.argmax(nearest))
        centers.append(i)
        nearest = np.minimum(nearest, d[i])
    return np.argmin(d[centers], axis=0)


def priority(inst, saved, mode):
    """Process positive within-cluster savings first; allow cross-cluster repair."""
    m = inst["M"]
    score = saved.copy()
    if mode in ("remote_first", "remote_clusters"):
        radial = m[0, 1:] + m[1:, 0]
        score += 0.5 * np.minimum(radial[:, None], radial)
    if mode in ("cluster6", "cluster12", "remote_clusters"):
        labels = clusters(m, 12 if mode == "cluster12" else 6)
        score += (labels[:, None] == labels) * (score.max() + 1)
    return np.where(saved > 0, score, saved)


def farthest_insert(inst, bands=3):
    """Insert heavy orders first within descending distance bands, using the cheapest feasible gap.

    Reserve the smallest capacity rank required by each partial route. A
    route may grow only if the nested fleet still covers every load rank.
    """
    m, s, orders = inst["M"], inst["S"], inst["orders"]
    kinds = ranked_kinds(inst)
    spare = [sum(inst["counts"][k] for k in kinds[r:]) for r in range(len(kinds))]
    paths, ranks, loads, durations = [], [], [], []
    radial = m[0, :] + m[:, 0]
    width = max(1, float(radial.max()) / bands)
    cap = inst["types"][kinds[-1]]

    def order_key(i):
        kg, vol = orders[i]
        return (-int(radial[i] / width), -max(kg / cap["kg"], vol / cap["liters"]), -int(radial[i]))

    for x in sorted(range(1, len(orders)), key=order_key):
        kg, vol = orders[x]
        best = None
        for i, path in enumerate(paths):
            rank = need(inst, loads[i][0] + kg, loads[i][1] + vol)
            if rank is None or 0 in spare[ranks[i] + 1:rank + 1]:
                continue
            for j, (a, b) in enumerate(pairwise(path), 1):
                t = durations[i] + int(s[a, x] + s[x, b] - s[a, b]) + inst["service"]
                if t > inst["shift"]:
                    continue
                cost = inst["types"][kinds[rank]]["rate"] * int(m[a, x] + m[x, b] - m[a, b])
                if best is None or cost < best[0]:
                    best = cost, i, j, t, rank
        # Avoid consuming most of a shift to link distant regions. A direct
        # singleton is available only if the fleet can cover its rank.
        single = need(inst, kg, vol)
        if (single is not None and best is not None and 0 not in spare[:single + 1]
                and best[0] > 0.4 * radial[x] * inst["types"][kinds[single]]["rate"]):
            best = None
        if best is None:
            rank = single
            t = int(s[0, x] + s[x, 0]) + inst["service"]
            if rank is None or 0 in spare[:rank + 1] or t > inst["shift"]:
                raise ValueError("No feasible vehicle for remote insertion")
            for r in range(rank + 1):
                spare[r] -= 1
            paths.append([0, x, 0])
            ranks.append(rank)
            loads.append([kg, vol])
            durations.append(t)
        else:
            _, i, j, t, rank = best
            for r in range(ranks[i] + 1, rank + 1):
                spare[r] -= 1
            ranks[i] = rank
            paths[i].insert(j, x)
            loads[i][0] += kg
            loads[i][1] += vol
            durations[i] = t
    return assign_types(inst, paths)


def min_cost(inst, plan):
    """Exact assignment of fixed paths to available trucks, including unused slots."""
    slots = [k for k, count in enumerate(inst["counts"]) for _ in range(count)]
    if len(plan) > len(slots):
        raise ValueError("Too many routes")
    solver = SimpleLinearSumAssignment()
    for i, (_, path) in enumerate(plan):
        kg, vol = map(sum, zip(*(inst["orders"][x] for x in path[1:-1])))
        distance = sum(int(inst["M"][a, b]) for a, b in pairwise(path))
        assigned_arc = False
        for j, kind in enumerate(slots):
            if fits(inst, kind, kg, vol):
                t = inst["types"][kind]
                solver.add_arc_with_cost(i, j, t["fixed"] + t["rate"] * distance)
                assigned_arc = True
        if not assigned_arc:
            raise ValueError("No vehicle can serve this route")
    for i in range(len(plan), len(slots)):
        for j in range(len(slots)):
            solver.add_arc_with_cost(i, j, 0)
    if solver.solve() != solver.OPTIMAL:
        raise ValueError("Infeasible fleet assignment")
    return [[slots[solver.right_mate(i)], path] for i, (_, path) in enumerate(plan)]


def build(inst, rule):
    validate(rule)
    start, opt, moves = rule["start"], rule["or_opt"], rule["transfer"]
    if start == "farthest_insert":
        plan = farthest_insert(inst)
    else:
        plan = savings_routes(inst, money=True, priority=lambda i, s: priority(i, s, start))
    if opt in ("before", "both"):
        plan = or_opt(inst, plan)
    if rule["vehicles"] == "min_cost":
        plan = min_cost(inst, plan)
    if moves != "none":
        plan = relocate(inst, plan, near=6 if moves == "near6" else 16,
                        passes=2 if moves == "twice" else 1)
    if opt in ("after", "both"):
        plan = or_opt(inst, plan)
    if rule["vehicles"] == "min_cost" and (moves != "none" or opt in ("after", "both")):
        plan = min_cost(inst, plan)
    return plan
