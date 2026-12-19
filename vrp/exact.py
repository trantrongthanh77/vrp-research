"""Reference solver for tiny cases. No pruning, symmetry removal or heuristics."""

from dataclasses import dataclass
from itertools import combinations_with_replacement, pairwise, permutations
from math import comb, factorial

from .model import Problem
from .score import Plan, score


@dataclass(frozen=True)
class Result:
    examined: int
    feasible: int
    best_vnd: int | None
    plans: tuple[Plan, ...]


def enumerate_plans(problem: Problem):
    # Concatenating the labeled routes recovers one unique permutation.
    # The partial route lengths give its cuts, repeated for idle vehicles.
    fleet = sorted(problem.vehicles)
    n = len(problem.orders)
    for sequence in permutations(sorted(problem.orders)):
        for cuts in combinations_with_replacement(range(n + 1), len(fleet) - 1):
            yield {
                vehicle: sequence[start:end]
                for vehicle, (start, end) in zip(fleet, pairwise((0, *cuts, n)), strict=True)
            }


def solve(problem: Problem, *, limit: int = 100_000) -> Result:
    """Minimize total VND, preserving every tie including vehicle and sequence swaps."""
    n, k = len(problem.orders), len(problem.vehicles)
    size = factorial(n) * comb(n + k - 1, k - 1)
    if size > limit:
        raise ValueError(f"Exact search needs {size} plans, limit is {limit}")
    best = None
    winners = []
    examined = feasible = 0
    for plan in enumerate_plans(problem):
        examined += 1
        cost = score(problem, plan).total_vnd
        if cost is None:
            continue
        feasible += 1
        if best is None or cost < best:
            best = cost
            winners = [plan]
        elif cost == best:
            winners.append(plan)
    return Result(examined, feasible, best, tuple(winners))
