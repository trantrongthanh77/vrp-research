import unittest
from importlib.util import find_spec


@unittest.skipUnless(
    all(find_spec(lib) for lib in ("pyvrp", "ortools", "numpy", "shapely")),
    "Research dependencies required",
)
class LoadTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        from experiments.r11 import replay

        self.replay = replay
        self.m = np.array([[0, 100, 70], [150, 0, 40], [80, 30, 0]])
        self.jobs = [[0, 0], [100, 120], [300, 900]]
        self.counts = [2, 0, 0]
        self.trips = [(0, [0, 1, 0]), (0, [0, 2, 0])]

    def test_capacity_and_fixed_cost(self):
        rows = self.replay([(0, [0, 1, 2, 0])], self.jobs, self.counts, self.m, self.m)
        self.assertEqual(rows[0]["vnd"], 70000 + 4 * 220)
        self.assertEqual(rows[0]["liters"], 1020)
        for job in ([201, 120], [100, 301]):
            with self.assertRaises(ValueError):
                self.replay(
                    [(0, [0, 1, 2, 0])],
                    [[0, 0], job, self.jobs[2]],
                    self.counts,
                    self.m,
                    self.m,
                )

    def test_duplicate_missing_or_unavailable(self):
        for routes in (
            self.trips[:1],
            self.trips * 2,
            [(0, [0, 1, 1, 2, 0])],
            [(1, [0, 1, 2, 0])],
        ):
            with self.assertRaises(ValueError):
                self.replay(routes, self.jobs, self.counts, self.m, self.m)

    def test_merge(self):
        from experiments.r11_report import combine_single

        trips, change = combine_single(
            self.trips, self.jobs, self.counts, self.m, self.m
        )
        self.assertEqual(len(trips), 1)
        self.assertEqual(change["saving"], 70000 + 4 * (400 - 220))
        self.assertEqual(len(self.trips), 2)
        self.jobs[1] = [100, 301]
        self.assertIsNone(
            combine_single(self.trips, self.jobs, self.counts, self.m, self.m)
        )

    def test_equal_capacity(self):
        from experiments.r11 import FLEETS, TYPES, demands

        for fleet in FLEETS.values():
            self.assertEqual(
                [sum(c * t[k] for c, t in zip(fleet, TYPES)) for k in ("kg", "liters")],
                [57000, 114000],
            )
        self.assertEqual(list(map(sum, zip(*demands()))), [48440, 93663])
