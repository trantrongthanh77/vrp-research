"""Measure one continuously running PyVRP solve on two clocks."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor, as_completed
from time import perf_counter

import pyvrp
from pyvrp.IteratedLocalSearch import IteratedLocalSearchCallbacks, IteratedLocalSearchParams
from pyvrp.solve import SolveParams

from experiments import w0, w1
from experiments.w0_candidates._lib import or_opt, savings_routes
from experiments.w1_candidates._shift import relocate
from experiments.w4.operators import min_cost
from experiments.w5.protocol import ARMS, SECONDS, tasks
from vrp import b0


def construct(inst, arm):
    plan = savings_routes(inst, money=arm.money)
    if arm.opt == "before":
        plan = or_opt(inst, plan)
    if arm.assign:
        plan = min_cost(inst, plan)
    if arm.near:
        plan = relocate(inst, plan, near=arm.near, passes=1)
    if arm.opt == "after":
        plan = or_opt(inst, plan)
    if arm.assign and (arm.near or arm.opt == "after"):
        plan = min_cost(inst, plan)
    return plan


class Trace(IteratedLocalSearchCallbacks):
    """Record a new incumbent only after the solver has completed its iteration."""

    def __init__(self, initial, cost):
        self.best = initial
        self.history = [(0.0, 0, cost, initial)]
        self.iteration = -1

    def on_best(self, best):
        self.best = best

    def stop(self, cost):
        seconds = perf_counter() - self.origin
        self.iteration += 1
        if cost < self.history[-1][2]:
            self.history.append((seconds, self.iteration, int(cost), self.best))
        return seconds >= SECONDS[-1]

    def at(self, deadline):
        if deadline < 0:
            raise ValueError("Construction took longer than first checkpoint")
        return next(v for v in reversed(self.history) if v[0] <= deadline)


def run(task):
    day, seed, method = task
    inst = w1.instance("S5", day)
    data, kinds = w0.problem(inst)
    start = perf_counter()
    plan = construct(inst, ARMS[method])
    cost = b0.check(inst["b0"], plan)["vnd"]
    initial = pyvrp.Solution(data, [
        pyvrp.Route(data, [pyvrp.Activity(pyvrp.ActivityType.CLIENT, x - 1)
                           for x in path[1:-1]], kinds.index(k))
        for k, path in plan
    ])
    trace = Trace(initial, cost)
    params = SolveParams(ils=IteratedLocalSearchParams(callbacks=trace))
    trace.origin = perf_counter()
    build = trace.origin - start
    result = pyvrp.solve(data, stop=trace.stop, seed=seed, collect_stats=False,
                         params=params, initial_solution=initial)
    wall = perf_counter() - start
    if not result.is_feasible() or result.cost() != trace.history[-1][2]:
        raise ValueError("Trace disagrees with solver")
    row = dict(day=day, seed=seed, method=method, build_s=round(build, 6),
               wall_s=round(wall, 6), iterations=trace.iteration,
               start_vnd=cost, plan=b0.plan_hash(plan))
    checked = set()
    for clock, offset in (("total", build), ("solver", 0)):
        for seconds in SECONDS:
            elapsed, iteration, value, solution = trace.at(seconds - offset)
            if iteration not in checked:
                paths = [[kinds[r.vehicle_type()], [0, *[a.idx + 1 for a in r if a.is_client()], 0]]
                         for r in solution.routes()]
                if b0.check(inst["b0"], paths)["vnd"] != value:
                    raise ValueError("Checkpoint disagrees with independent validator")
                checked.add(iteration)
            row[f"{clock}_{seconds}s"] = value
    return row


if __name__ == "__main__":
    job = json.load(sys.stdin)
    with ProcessPoolExecutor(job["workers"]) as pool:
        jobs = [pool.submit(run, task) for task in tasks()]
        for future in as_completed(jobs):
            print(json.dumps(future.result()), flush=True)
