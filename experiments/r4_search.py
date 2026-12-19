"""Small ALNS laboratory, intentionally limited to homogeneous closed city fleets."""

import json
import math
from pathlib import Path
from random import Random
from time import perf_counter

from vrp.r2.bench import problem
from vrp.r2.search import cost, greedy, improve, insert
from vrp.score import score

DESTROY = ("random", "worst", "border", "trip")
REPAIR = ("cheap", "regret")


def construct(p, method):
    if method == "greedy":
        return greedy(p)
    remaining = set(p.orders)
    plan = {v: () for v in p.vehicles}
    d = p.meters
    for v in plan:
        if not remaining:
            break
        seed = min(remaining, key=lambda j: (-d[p.depot, j], j))
        trip = (seed,)
        remaining.remove(seed)
        while remaining:
            choices = []
            for j in sorted(remaining):
                for pos in range(len(trip) + 1):
                    seq = insert(trip, pos, j)
                    c = cost(p, v, seq)
                    if c is not None:
                        choices.append(
                            (d[seed, j] if method == "cluster" else 0, c, j, seq)
                        )
            if not choices:
                break
            _, _, j, trip = min(choices)
            remaining.remove(j)
        plan[v] = trip
    if remaining:
        raise ValueError("Incomplete constructor")
    return plan


def destroy(p, plan, mode, k, rng):
    jobs = [(v, j) for v, s in plan.items() for j in s]
    if mode == "trip":
        removed = list(rng.choice([s for s in plan.values() if s]))
    elif mode == "random":
        removed = [j for _, j in rng.sample(jobs, min(k, len(jobs)))]
    else:

        def rank(pair):
            v, j = pair
            seq = plan[v]
            if mode == "worst":
                return cost(p, v, seq) - cost(p, v, tuple(i for i in seq if i != j))
            own = min((p.meters[j, i] for i in seq if i != j), default=0)
            other = min((p.meters[j, i] for u, i in jobs if u != v), default=own)
            return own - other

        removed = [j for v, j in sorted(jobs, key=rank, reverse=True)[:k]]
    return {
        v: tuple(j for j in s if j not in removed) for v, s in plan.items()
    }, removed


def repair(p, partial, removed, mode):
    plan = dict(partial)
    todo = sorted(removed)
    while todo:
        choices = []
        for j in todo:
            options = []
            for v, seq in plan.items():
                before = cost(p, v, seq)
                for i in range(len(seq) + 1):
                    new = insert(seq, i, j)
                    after = cost(p, v, new)
                    if after is not None:
                        options.append((after - before, v, new))
            if not options:
                return None
            options.sort()
            regret = options[1][0] - options[0][0] if len(options) > 1 else math.inf
            choices.append((0 if mode == "cheap" else -regret, options[0], j))
        _, (_, v, plan[v]), j = min(choices)
        todo.remove(j)
    return plan


def search(
    p,
    seed=42,
    steps=150,
    k=4,
    decay=0.2,
    temp=0.02,
    adaptive=True,
    omit=None,
    initial="greedy",
    seconds=None,
):
    start = perf_counter()
    rng = Random(seed)
    current = best = construct(p, initial)
    price = record = score(p, current).total_vnd
    if price is None:
        raise ValueError("Invalid initial solution")
    weights = {op: 1.0 for op in (*DESTROY, *REPAIR) if op != omit}
    counts = {key: 0 for key in weights}
    milestones = [(perf_counter() - start, price)]

    def pick(ops):
        active = [o for o in ops if o in weights]
        op = rng.choices(active, weights=[weights[o] for o in active])[0]
        counts[op] += 1
        return op

    turns = fail = 0
    while perf_counter() - start < seconds if seconds is not None else turns < steps:
        turns += 1
        a, b = pick(DESTROY), pick(REPAIR)
        partial, removed = destroy(p, current, a, k, rng)
        attempt = repair(p, partial, removed, b)
        reward = 0.2
        if attempt is not None:
            value = score(p, attempt).total_vnd
            if value is None:
                raise ValueError("Repair returned an invalid assignment")
            heat = max(1, record * temp * (0.992 ** (turns % 200)))
            if value <= price or rng.random() < math.exp((price - value) / heat):
                reward = 6 if value < record else 3 if value < price else 1
                current, price = attempt, value
                if value < record:
                    best, record = attempt, value
                    milestones.append((perf_counter() - start, record))
        else:
            fail += 1
        if adaptive:
            for op in [a, b]:
                weights[op] = weights[op] * (1 - decay) + decay * reward
    checkpoints = {
        t: min((c for when, c in milestones if when <= t), default=None)
        for t in (1, 10, 30, 120)
        if seconds and t <= seconds
    }
    return dict(
        plan=best,
        cost=record,
        turns=turns,
        failures=fail,
        counts=counts,
        milestones=milestones,
        checkpoints=checkpoints,
        seconds=perf_counter() - start,
    )


def run():
    p = problem("city")
    results = {}
    for method in ["greedy", "cluster", "detour"]:
        stages = improve(p, construct(p, method))
        results[method] = [s["vnd"] for s in stages]
    for variant in ["adaptive", "uniform", *DESTROY, *REPAIR]:
        results[variant] = [
            search(p, seed, adaptive=variant != "uniform", omit=variant)
            for seed in (42, 43, 44)
        ]
        print(variant, [r["cost"] for r in results[variant]], flush=True)
    folder = Path("runs/r4")
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ablation.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    run()
