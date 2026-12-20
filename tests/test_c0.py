import unittest
from importlib.util import find_spec

from vrp import c0

# A made-up instance in Solomon layout, not taken from any benchmark.
TINY = """TOY4

VEHICLE
NUMBER     CAPACITY
  2          10

CUSTOMER
CUST NO.  XCOORD.   YCOORD.    DEMAND   READY TIME  DUE DATE   SERVICE   TIME

    0      0         0          0          0        100          0
    1      3         4          4          0         15          2
    2      6         8          4         10         30          2
    3     -3        -4          5          0         15          1
    4     -6        -8          5         20         40          1
"""


class SolomonTests(unittest.TestCase):
    def setUp(self):
        self.inst = c0.parse(TINY)

    def test_parse(self):
        self.assertEqual(self.inst["name"], "TOY4")
        self.assertEqual((self.inst["vehicles"], self.inst["capacity"]), (2, 10))
        self.assertEqual(len(self.inst["nodes"]), 5)
        self.assertEqual(self.inst["nodes"][2]["ready"], 10)

    def test_score(self):
        score = c0.check(self.inst, [[1, 2], [3, 4]])
        self.assertEqual(score["vehicles"], 2)
        self.assertAlmostEqual(score["distance"], 40.0)
        self.assertTrue(c0.better(score, dict(vehicles=2, distance=41)))
        self.assertFalse(c0.better(score, dict(vehicles=1, distance=99)))

    def assertRejects(self, routes, code):
        with self.assertRaises(c0.Invalid) as ctx:
            c0.check(self.inst, routes)
        self.assertEqual(ctx.exception.code, code)

    def test_rejections(self):
        self.assertRejects([[2, 1], [3, 4]], "late")  # 1 reached after its due date
        self.assertRejects([[1, 2, 3], [4]], "overload")
        self.assertRejects([[1, 2], [3]], "missing_customer")
        self.assertRejects([[1, 2], [3, 4, 1]], "duplicate_customer")
        self.assertRejects([[1], [2], [3, 4]], "fleet_exceeded")
        self.assertRejects([[1, 2], [3, 9]], "unknown_customer")

    @unittest.skipUnless(find_spec("pyvrp"), "PyVRP required")
    def test_pyvrp_baseline_is_valid(self):
        from experiments.c0 import solve

        routes, _ = solve(self.inst, 0.5, 1)
        self.assertEqual(c0.check(self.inst, routes)["vehicles"], 2)


if __name__ == "__main__":
    unittest.main()
