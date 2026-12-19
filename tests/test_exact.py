from dataclasses import replace
from itertools import product
import unittest

from vrp.exact import enumerate_plans, solve
from vrp.model import Order, Problem, Vehicle, load
from vrp.r0 import CASES, run, scenarios


# Hand calculations in docs/experiments/R0.md. All lengths are meters.
# Row: examined, feasible, ties, planned meters, road meters, planned VND, road VND.
EXPECTED = {
    "E00-road":       (120, 24, 8, 620000, 620000, 3300000, 3300000),
    "E00-ward":       (120, 24, 8, 618000, 636000, 3290000, 3380000),
    "E00-shift":      (120,  8, 8, 636000, 636000, 3380000, 3380000),
    "E00-shift-ward": (120,  8, 8, 618000, 636000, 3290000, 3380000),
    "E01-open":       (6,    6, 1,   1500,   1500,   17502,   17502),
    "E01-closed":     (6,    6, 1,   2300,   2300,   21502,   21502),
    "E02-road":       (120, 24, 8,   6000,   6000,  230000,  230000),
    "E02-air":        (120, 24, 8,   4137,   8400,  220685,  242000),
    "E03-base":       (24,   8, 4,  62000,  62000,  670000,  670000),
    "E03-roomy":      (24,  24, 4,  42000,  42000,  310000,  310000),
}


class ExperimentTests(unittest.TestCase):
    def test_all_scenarios_and_every_replay(self):
        self.assertEqual([name for name, *_ in scenarios()], list(EXPECTED))
        for name, planning, road in scenarios():
            with self.subTest(name=name):
                row = run(planning, road)
                winners = row["winners"]
                total, valid, ties, length, actual, budget, cost = EXPECTED[name]
                self.assertEqual((row["examined"], row["feasible"], row["best_vnd"]),
                                 (total, valid, budget))
                self.assertEqual(len(winners), ties)
                self.assertEqual(len({tuple(w["plan"].items()) for w in winners}), ties)
                for winner in winners:
                    for side, m, vnd in [("planned", length, budget), ("road", actual, cost)]:
                        self.assertEqual(winner[side]["meters"], m)
                        self.assertEqual(winner[side]["total_vnd"], vnd)

    def test_shift_has_one_unlabeled_partition(self):
        for name, p, _ in scenarios():
            if not name.startswith("E00"):
                continue
            expected = {("AL", "BL"), ("AR", "BR")} if name == "E00-road" else {
                ("AL", "AR"), ("BL", "BR")
            }
            for plan in solve(p).plans:
                self.assertEqual({tuple(sorted(seq)) for seq in plan.values()}, expected)

    def test_open_and_closed_have_different_order(self):
        plans = {name: solve(p).plans for name, p, _ in scenarios() if name.startswith("E01")}
        self.assertEqual(plans["E01-open"], ({"X": ("a", "b", "c")},))
        self.assertEqual(plans["E01-closed"], ({"X": ("b", "c", "a")},))

    def test_relabel_wards_and_reverse_input_order(self):
        for name, _, p in scenarios():
            with self.subTest(name=name):
                orders = {key: replace(job, ward="merged") for key, job in reversed(p.orders.items())}
                vehicles = dict(reversed(p.vehicles.items()))
                self.assertEqual(solve(p), solve(replace(p, orders=orders, vehicles=vehicles)))


class ExactTests(unittest.TestCase):
    def test_weak_cuts_are_bijective_including_empty_fleet_slots(self):
        for n, k in product(range(5), range(1, 5)):
            with self.subTest(n=n, k=k):
                p = Problem("K", {str(i): Order("K", 1, 1) for i in range(n)},
                            {str(i): Vehicle(10, 10, True, 0, 0) for i in range(k)},
                            {("K", "K"): 0})
                plans = list(enumerate_plans(p))
                # Independent count: insert job i into any of i+k positions.
                expected = 1
                for i in range(n):
                    expected *= i + k
                self.assertEqual(len(plans), expected)
                self.assertEqual(len({tuple(plan.items()) for plan in plans}), expected)
                for plan in plans:
                    self.assertEqual(plan.keys(), p.vehicles.keys())
                    self.assertCountEqual([o for seq in plan.values() for o in seq], list(p.orders))
                result = solve(p)
                self.assertEqual(result.best_vnd, 0)
                self.assertEqual(len(result.plans), expected)

    def test_exhausted_without_solution(self):
        p = load(CASES / "E01.json")
        p = replace(p, vehicles={"X": replace(p.vehicles["X"], max_kg=299)})
        result = solve(p)
        self.assertEqual((result.examined, result.feasible, result.best_vnd, result.plans),
                         (6, 0, None, ()))

    def test_reject_search_over_limit_before_running(self):
        p = load(CASES / "E00.json")
        with self.assertRaisesRegex(ValueError, "120 plans"):
            solve(p, limit=119)
        self.assertEqual(solve(p, limit=120).examined, 120)
