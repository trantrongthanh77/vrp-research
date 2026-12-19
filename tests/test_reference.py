"""Cross-check tiny exact results by assigning vehicles first and using Decimal."""

from decimal import Decimal, ROUND_HALF_UP
from itertools import permutations, product
import json
from pathlib import Path
from random import Random
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from vrp.exact import solve
from vrp.model import Order, Problem, Vehicle
from vrp.r0 import scenarios


def reference(problem):
    """Directly assign every order, reject overfull loads, then vary trip order."""
    vehicles = sorted(problem.vehicles)
    valid = {}
    for labels in product(vehicles, repeat=len(problem.orders)):
        by_vehicle = {v: [] for v in vehicles}
        for job, vehicle in zip(problem.orders, labels, strict=True):
            by_vehicle[vehicle].append(job)
        if any(
            sum(problem.orders[j].kg for j in trips) > problem.vehicles[v].max_kg
            or sum(problem.orders[j].liters for j in trips) > problem.vehicles[v].max_liters
            for v, trips in by_vehicle.items()
        ):
            continue
        for candidate in product(*(permutations(ids) for ids in by_vehicle.values())):
            amount = 0
            for v, seq in zip(vehicles, candidate, strict=True):
                if not seq:
                    continue
                truck = problem.vehicles[v]
                points = [problem.depot] + [problem.orders[j].location for j in seq]
                if truck.closed:
                    points.append(problem.depot)
                legs = [problem.meters[points[i - 1], points[i]] for i in range(1, len(points))]
                if None in legs:
                    break
                fare = Decimal(sum(legs)) * truck.vnd_per_km / 1000
                amount += truck.fixed_vnd + int(fare.quantize(Decimal(1), rounding=ROUND_HALF_UP))
            else:
                valid[candidate] = amount
    best = min(valid.values(), default=None)
    return len(valid), best, {seq for seq, cost in valid.items() if cost == best}


def generated(seed):
    rng = Random(seed)
    jobs = {str(i): Order(f"P{i % 3}", rng.randrange(4), rng.randrange(4))
            for i in range(rng.randrange(1, 6))}
    fleet = {f"V{i}": Vehicle(rng.randrange(2, 10), rng.randrange(2, 10), rng.choice([True, False]),
                              rng.randrange(3), rng.randrange(5))
             for i in range(rng.randrange(1, 4))}
    nodes = sorted({"K"} | {o.location for o in jobs.values()})
    arcs = {(a, b): 0 if a == b else rng.choice([None, 100, 250, 500, 701, 1250])
            for a, b in product(nodes, repeat=2)}
    return Problem("K", jobs, fleet, arcs)


class ReferenceTests(unittest.TestCase):
    def test_scored_plan_sets_match_independent_reference(self):
        inputs = [(name, p) for name, p, _ in scenarios()]
        inputs.extend((seed, generated(seed)) for seed in range(40))
        for name, problem in inputs:
            with self.subTest(case=name):
                actual = solve(problem)
                plans = {tuple(plan[v] for v in sorted(problem.vehicles)) for plan in actual.plans}
                self.assertEqual(len(plans), len(actual.plans))
                self.assertEqual((actual.feasible, actual.best_vnd, plans), reference(problem))

    def test_report_contains_all_ties(self):
        with TemporaryDirectory() as folder:
            subprocess.run([sys.executable, "-m", "vrp", "--output-dir", folder],
                           cwd=Path(__file__).resolve().parents[1], check=True, capture_output=True)
            report = json.loads((Path(folder) / "r0.json").read_text(encoding="utf-8"))
            self.assertEqual(len(report), 10)
            self.assertEqual(sum(len(row["winners"]) for row in report.values()), 58)
            self.assertEqual(report["E02-air"]["winners"][0]["road"]["meters"], 8400)
