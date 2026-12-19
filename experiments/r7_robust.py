"""R7: replay disruptions with frozen routes versus replanning. No live dispatch data."""

import json
from dataclasses import replace
from itertools import permutations
from pathlib import Path
from random import Random
from statistics import median

from vrp.r2.bench import problem
from vrp.r2.editor import dataset
from vrp.r2.search import cost, greedy, improve
from vrp.score import score

from .r4_search import repair
from .r5_tune import daily, day_table


def churn(before, after):
    # Vehicles are identifiable when their capacities differ. Use a second,
    # label-independent count to distinguish repartitioning from relabeling.
    actual = sum(len(set(before[v]) - set(after[v])) for v in before)
    best = min(
        sum(len(set(before[v]) - set(after[w])) for v, w in zip(before, perm))
        for perm in permutations(before)
    )
    return actual, best


def disruption(case):
    p = problem("city")
    seconds = dict(dataset("city")[1])
    if case == "corridor":
        p = daily("mixed", 42)
        t = day_table("mixed", 42)
        keys = [p.depot, *p.orders]
        seconds = {
            (a, b): t["seconds"][i][j]
            for i, a in enumerate(keys)
            for j, b in enumerate(keys)
        }
    base = improve(p, greedy(p))[-1]["plan"]
    changed = p
    affected = set()
    if case == "peak":
        changed = replace(
            p,
            orders={
                k: replace(job, kg=job.kg * 6 // 5, liters=job.liters * 6 // 5)
                for k, job in p.orders.items()
            },
        )
    elif case == "fleet":
        changed = replace(
            p, vehicles={**p.vehicles, "X2": replace(p.vehicles["X2"], max_kg=650)}
        )
    elif case == "bridge":
        # Synthetic detour for all edges entering/leaving the two district 4 stops.
        affected = {"D05", "D15"}
        arcs = {
            pair: val + 6000 if (pair[0] in affected) != (pair[1] in affected) else val
            for pair, val in p.meters.items()
        }
        changed = replace(p, meters=arcs)
        seconds = {
            edge: val + (900 if arcs[edge] != p.meters[edge] else 0)
            for edge, val in seconds.items()
        }
    elif case == "corridor":
        affected = set(base["0"][:2])
        changed = replace(
            p,
            orders={
                k: replace(job, kg=job.kg + 80) if k in affected else job
                for k, job in p.orders.items()
            },
        )
    elif case != "service":
        raise ValueError(case)
    impacted = [
        v for v, r in base.items() if set(r) & affected or cost(changed, v, r) is None
    ]
    removed = [k for v in impacted for k in base[v]]
    partial = {v: () if v in impacted else r for v, r in base.items()}
    choices = {"local": repair(changed, partial, removed, "regret")}
    # Enumerate fleet permutations for the constructor only to avoid giving
    # priority to the first truck in a heterogeneous input file.
    candidates = []
    for perm in sorted(set(permutations(changed.vehicles)), key=lambda seq: tuple(seq)):
        candidate = replace(changed, vehicles={v: changed.vehicles[v] for v in perm})
        try:
            initial = greedy(candidate)
        except ValueError:
            continue
        candidates.append((score(candidate, initial).total_vnd, initial))
        if len(set(changed.vehicles.values())) == 1:
            break
    choices["global"] = (
        improve(changed, min(candidates, key=lambda pair: pair[0])[1])[-1]["plan"]
        if candidates
        else None
    )
    rows = {}
    for label, plan in choices.items():
        if plan is None:
            rows[label] = {"failed": True}
            continue
        res = score(changed, plan)
        if not res.valid:
            raise ValueError(res.errors)
        delays = []
        for seed in range(30):
            rng = Random(seed)
            service = {
                j: rng.randint(180, 900) if case == "service" else 300 for j in p.orders
            }
            # Time over the nominal planned shift of the original longest route.
            original = score(p, base)
            nominal = dataset("city")[1] if case == "bridge" else seconds
            limit = max(
                sum(nominal[e] for e in zip(r.stops, r.stops[1:])) + 300 * len(r.orders)
                for r in original.routes
            )
            end = max(
                sum(seconds[e] for e in zip(r.stops, r.stops[1:]))
                + sum(service[k] for k in r.orders)
                for r in res.routes
            )
            delays.append(max(0, end - limit))
        actual, minimum = churn(base, plan)
        rows[label] = dict(
            cost=res.total_vnd,
            meters=res.meters,
            vehicles=len(res.routes),
            moved=actual,
            partition_changes=minimum,
            median_overtime_s=median(delays),
            p95_overtime_s=sorted(delays)[28],
            plan=plan,
        )
    return dict(
        affected_routes=impacted,
        initial=base,
        initial_cost=score(p, base).total_vnd,
        results=rows,
    )


if __name__ == "__main__":
    results = {
        k: disruption(k) for k in ("peak", "fleet", "bridge", "service", "corridor")
    }
    for key, study in results.items():
        print(
            key,
            study["initial_cost"],
            [
                {k: v for k, v in row.items() if k != "plan"}
                for row in study["results"].values()
            ],
        )
    Path("runs").mkdir(exist_ok=True)
    Path("runs/robust.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
