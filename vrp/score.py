"""Independent plan checker. An invalid plan never gets a comparable total."""

from collections.abc import Mapping
from dataclasses import dataclass
from itertools import pairwise

from .model import Problem


Plan = Mapping[str, tuple[str, ...] | list[str]]


@dataclass(frozen=True)
class Violation:
    code: str
    vehicle: str | None = None
    orders: tuple[str, ...] = ()
    leg: tuple[str, str] | None = None
    excess: int | None = None


@dataclass(frozen=True)
class Route:
    vehicle: str
    orders: tuple[str, ...]
    stops: tuple[str, ...]
    kg: int
    liters: int
    meters: int
    fixed_vnd: int
    travel_vnd: int

    @property
    def total_vnd(self):
        return self.fixed_vnd + self.travel_vnd


@dataclass(frozen=True)
class Score:
    routes: tuple[Route, ...]
    errors: tuple[Violation, ...]

    @property
    def valid(self):
        return not self.errors

    @property
    def total_vnd(self):
        return sum(r.total_vnd for r in self.routes) if self.valid else None

    @property
    def meters(self):
        return sum(r.meters for r in self.routes) if self.valid else None


def score(problem: Problem, plan: Plan) -> Score:
    """Each vehicle may have one trip. Omitted vehicles and empty trips cost zero."""
    if not isinstance(plan, Mapping):
        raise ValueError("A plan maps vehicle IDs to ordered lists of order IDs")
    seen = set()
    errors = []
    assignments = {}
    for vehicle, sequence in plan.items():
        if not isinstance(vehicle, str) or not isinstance(sequence, (tuple, list)) or any(
            not isinstance(key, str) for key in sequence
        ):
            raise ValueError("Use string IDs and a list or tuple of orders per vehicle")
        ids = tuple(sequence)
        if vehicle not in problem.vehicles:
            errors.append(Violation("unknown_vehicle", vehicle, ids))
            continue
        if not ids:
            continue
        for key in ids:
            if key not in problem.orders:
                errors.append(Violation("unknown_order", vehicle, (key,)))
            elif key in seen:
                errors.append(Violation("duplicate_order", vehicle, (key,)))
            else:
                seen.add(key)
        assignments[vehicle] = ids

    for key in sorted(problem.orders.keys() - seen):
        errors.append(Violation("missing_order", orders=(key,)))
    if errors:
        # A malformed manifest cannot establish actual payload or travel distance.
        return Score((), tuple(errors))

    routes = []
    for vehicle, ids in assignments.items():
        truck = problem.vehicles[vehicle]
        jobs = [problem.orders[key] for key in ids]
        kg = sum(job.kg for job in jobs)
        liters = sum(job.liters for job in jobs)
        if kg > truck.max_kg:
            errors.append(Violation("over_kg", vehicle, ids, excess=kg - truck.max_kg))
        if liters > truck.max_liters:
            errors.append(Violation("over_liters", vehicle, ids, excess=liters - truck.max_liters))

        stops = (problem.depot, *(job.location for job in jobs))
        if truck.closed:
            stops += (problem.depot,)
        length = 0
        reachable = True
        for leg in pairwise(stops):
            distance = problem.meters[leg]
            if distance is None:
                errors.append(Violation("unreachable", vehicle, ids, leg))
                reachable = False
            else:
                length += distance
        if reachable:
            # Round half-up exactly once per used vehicle, after summing meters.
            travel = (length * truck.vnd_per_km + 500) // 1000
            routes.append(Route(vehicle, ids, stops, kg, liters, length, truck.fixed_vnd, travel))

    return Score(tuple(routes), tuple(errors))
