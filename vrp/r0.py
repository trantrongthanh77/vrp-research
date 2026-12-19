"""Reproducible R0 experiments and road replays for every tied optimum."""

from dataclasses import asdict, replace
from pathlib import Path

from .exact import solve
from .model import Problem, load
from .score import score


CASES = Path(__file__).resolve().parents[1] / "cases"


def scenarios():
    """Yield name, planning problem and matching road problem."""
    fork = load(CASES / "E00.json")
    ward = load(CASES / "E00.json", "ward")
    shifted = {
        **fork.orders,
        "AL": replace(fork.orders["AL"], kg=550),
        "AR": replace(fork.orders["AR"], kg=450),
    }
    yield "E00-road", fork, fork
    yield "E00-ward", ward, fork
    heavy = replace(fork, orders=shifted)
    yield "E00-shift", heavy, heavy
    yield "E00-shift-ward", replace(ward, orders=shifted), heavy

    street = load(CASES / "E01.json")
    yield "E01-open", street, street
    closed = replace(street, vehicles={"X": replace(street.vehicles["X"], closed=True)})
    yield "E01-closed", closed, closed

    river = load(CASES / "E02.json")
    yield "E02-road", river, river
    yield "E02-air", load(CASES / "E02.json", "air"), river

    bulky = load(CASES / "E03.json")
    yield "E03-base", bulky, bulky
    roomy = replace(bulky, vehicles={
        key: replace(truck, max_liters=1600) for key, truck in bulky.vehicles.items()
    })
    yield "E03-roomy", roomy, roomy


def _details(problem, plan):
    result = score(problem, plan)
    if not result.valid:
        raise ValueError(f"Invalid R0 replay: {result.errors}")
    return {
        "meters": result.meters,
        "total_vnd": result.total_vnd,
        "routes": [asdict(route) for route in result.routes],
    }


def run(planning: Problem, road: Problem):
    result = solve(planning)
    return {
        "examined": result.examined,
        "feasible": result.feasible,
        "best_vnd": result.best_vnd,
        "winners": [
            {"plan": plan, "planned": _details(planning, plan), "road": _details(road, plan)}
            for plan in result.plans
        ],
    }
