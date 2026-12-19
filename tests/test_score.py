import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from vrp.model import Order, Problem, Vehicle, load
from vrp.r0 import CASES
from vrp.score import Violation, score


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.p = load(CASES / "E03.json")

    def invalid(self, plan, problem=None):
        result = score(problem or self.p, plan)
        self.assertFalse(result.valid)
        self.assertIsNone(result.total_vnd)
        self.assertIsNone(result.meters)
        return result.errors

    def test_missing_order(self):
        self.assertEqual(self.invalid({"VAN": ["O1", "O3"]}),
                         (Violation("missing_order", orders=("O2",)),))

    def test_duplicate_within_and_between_vehicles(self):
        for plan in [
            {"VAN": ["O1", "O3"], "TRUCK": ["O2", "O3"]},
            {"VAN": ["O1", "O3", "O3"], "TRUCK": ["O2"]},
        ]:
            with self.subTest(plan=plan):
                errors = self.invalid(plan)
                self.assertEqual([e.code for e in errors], ["duplicate_order"])
                self.assertEqual(errors[0].orders, ("O3",))

    def test_unknown_vehicle_and_order(self):
        errors = self.invalid({"BIKE": ["O2"], "VAN": ["BAD", "O1", "O3"]})
        self.assertIn(Violation("unknown_vehicle", "BIKE", ("O2",)), errors)
        self.assertIn(Violation("unknown_order", "VAN", ("BAD",)), errors)
        self.assertIn(Violation("missing_order", orders=("O2",)), errors)

    def test_volume_binds_even_at_low_weight(self):
        errors = self.invalid({"VAN": ["O1", "O2"], "TRUCK": ["O3"]})
        self.assertEqual(errors, (Violation("over_liters", "VAN", ("O1", "O2"), excess=200),))

    def test_overweight(self):
        p = load(CASES / "E00.json")
        p = replace(p, orders={**p.orders, "AL": replace(p.orders["AL"], kg=550)})
        errors = self.invalid({"X": ["AL", "BL"], "Y": ["AR", "BR"]}, p)
        self.assertEqual(errors, (Violation("over_kg", "X", ("AL", "BL"), excess=50),))

    def test_road_block_is_directed_and_applies_to_return(self):
        p = replace(self.p, meters={**self.p.meters, ("S2", "K"): None})
        errors = self.invalid({"VAN": ["O1", "O3"], "TRUCK": ["O2"]}, p)
        self.assertEqual(errors, (Violation("unreachable", "VAN", ("O1", "O3"), ("S2", "K")),))
        self.assertTrue(score(p, {"VAN": ["O3", "O1"], "TRUCK": ["O2"]}).valid)
        p = replace(p, vehicles={**p.vehicles, "VAN": replace(p.vehicles["VAN"], closed=False)})
        self.assertTrue(score(p, {"VAN": ["O1", "O3"], "TRUCK": ["O2"]}).valid)

    def test_exact_capacity_and_components(self):
        row = score(self.p, {"VAN": ["O1", "O3"], "TRUCK": ["O2"]})
        self.assertTrue(row.valid)
        van, truck = row.routes
        self.assertEqual((van.kg, van.liters, van.meters), (300, 1000, 42000))
        self.assertEqual((van.fixed_vnd, van.travel_vnd, van.total_vnd), (100000, 210000, 310000))
        self.assertEqual((truck.fixed_vnd, truck.travel_vnd, truck.total_vnd), (200000, 160000, 360000))
        self.assertEqual((row.total_vnd, row.meters), (670000, 62000))
        swapped = score(self.p, {"VAN": ["O2"], "TRUCK": ["O1", "O3"]})
        self.assertEqual((swapped.total_vnd, swapped.meters), (736000, 62000))

    def test_idle_vehicle_shared_location_and_no_extra_fee(self):
        van = replace(self.p.vehicles["VAN"], max_liters=1600)
        p = replace(self.p, vehicles={**self.p.vehicles, "VAN": van})
        plan = {"VAN": ["O2", "O1", "O3"]}
        row = score(p, plan)
        self.assertEqual(row, score(p, {**plan, "TRUCK": []}))
        self.assertEqual(len(row.routes), 1)
        self.assertEqual(row.routes[0].stops, ("K", "S1", "S1", "S2", "K"))
        self.assertEqual((row.total_vnd, row.meters), (310000, 42000))

    def test_round_half_up_after_adding_all_legs(self):
        p = Problem("K", {"a": Order("A", 0, 1)}, {"V": Vehicle(1, 1, True, 0, 1)},
                    {("K", "K"): 0, ("K", "A"): 250, ("A", "K"): 250, ("A", "A"): 0})
        self.assertEqual(score(p, {"V": ["a"]}).total_vnd, 1)
        p = replace(p, meters={**p.meters, ("K", "A"): 249})
        self.assertEqual(score(p, {"V": ["a"]}).total_vnd, 0)

    def test_malformed_plan(self):
        for plan in [{"VAN": "O1"}, {"VAN": [False]}, [1, 2]]:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                score(self.p, plan)


class InputTests(unittest.TestCase):
    def test_invalid_scalars(self):
        for value in [-1, False, 1.1, "100", None]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                Order("A", value, 1)
        with self.assertRaises(ValueError):
            Vehicle(10, 10, 1, 0, 0)

    def test_bad_matrix(self):
        p = load(CASES / "E01.json")
        for patch in [{("K", "K"): None}, {("K", "A"): -1}, {("A", "Z"): 10}]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                replace(p, meters={**p.meters, **patch})
        with self.assertRaises(ValueError):
            replace(p, meters={})

    def test_duplicate_keys_locations_and_ragged_rows(self):
        source = (CASES / "E00.json").read_text(encoding="utf-8")
        data = json.loads(source)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "bad.json"
            for raw in [
                '{"orders": {}, "orders": {}}',
                json.dumps({**data, "locations": ["K", "K"]}),
                json.dumps({**data, "meters": {"road": [[0]] * 5}}),
            ]:
                path.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load(path)
