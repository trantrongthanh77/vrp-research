import unittest
from importlib.util import find_spec


@unittest.skipUnless(
    all(find_spec(lib) for lib in ("pyvrp", "ortools", "numpy")),
    "Research dependencies required",
)
class HardShiftTests(unittest.TestCase):
    def setUp(self):
        import numpy as np

        from experiments import r13_solve

        self.mod = r13_solve
        # Three nearby stops and one far stop. Legs are 600 s and 1,000 m.
        s = np.full((5, 5), 600, dtype=np.int64)
        s[0, 4] = s[4, 0] = 5000
        np.fill_diagonal(s, 0)
        self.s = s
        self.m = s * 10 // 6
        self.jobs = [[0, 0], [50, 50], [50, 50], [50, 50], [50, 50]]
        self.counts = [3, 0, 0]
        self.service, self.limit = 600, 3000

    def test_far_stop_is_unreachable(self):
        self.assertEqual(self.mod.unreachable(self.s, self.service, self.limit), [4])
        self.assertEqual(self.mod.unreachable(self.s, 0, 10000), [])

    def test_check_rejects_long_shift_and_duplicates(self):
        args = (self.jobs, self.counts, self.m, self.s, self.service, self.limit)
        stats, unserved = self.mod.check([(0, [0, 1, 2, 0]), (0, [0, 3, 0])], *args)
        self.assertEqual([t["shift"] for t in stats], [3000, 1800])
        self.assertEqual(unserved, [4])
        for trips in ([(0, [0, 1, 2, 3, 0])], [(0, [0, 1, 0]), (0, [0, 1, 2, 0])]):
            with self.assertRaises(ValueError):
                self.mod.check(trips, *args)

    def test_solvers_split_routes_and_drop_only_far_stop(self):
        for cfg in ("py42", "pci"):
            with self.subTest(cfg=cfg):
                trips, cost, history, _ = self.mod.solve(
                    self.m, self.s, self.jobs, self.counts, cfg, self.service, self.limit, 1
                )
                stats, unserved = self.mod.check(
                    trips, self.jobs, self.counts, self.m, self.s, self.service, self.limit
                )
                self.assertEqual(unserved, [4])
                self.assertEqual(len(trips), 2)
                self.assertTrue(all(t["shift"] <= self.limit for t in stats))
                self.assertEqual(
                    cost, sum(t["vnd"] for t in stats) + self.mod.PENALTY * len(unserved)
                )
                self.assertEqual(history[-1][1], cost)


if __name__ == "__main__":
    unittest.main()
