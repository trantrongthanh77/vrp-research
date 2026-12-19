import unittest
from importlib.util import find_spec


@unittest.skipUnless(
    all(find_spec(lib) for lib in ("pyvrp", "ortools", "numpy", "shapely")),
    "Research dependencies required",
)
class EliminationTests(unittest.TestCase):
    def solve(self, routes, jobs, matrix):
        import numpy as np

        from experiments.r12 import improve

        m = np.array(matrix)
        return improve(routes, [[0, 0]] + jobs, [3, 1, 0], m, m)

    def test_split_preserves_ids_and_original(self):
        routes = [(0, [0, 1, 2, 0]), (0, [0, 3, 0]), (0, [0, 4, 0])]
        jobs = [[100, 100], [100, 100], [400, 1100], [400, 1100]]
        matrix = [[0] * 5 for _ in range(5)]
        result = self.solve(routes, jobs, matrix)
        self.assertEqual(result, self.solve(routes, jobs, matrix))
        self.assertEqual([t["id"] for t in result["trucks"]], [2, 3])
        self.assertEqual(routes[1][1], [0, 3, 0])
        self.assertEqual(result["steps"][0]["saved"], 70000)

    def test_no_partial_moves(self):
        routes = [(0, [0, 1, 0]), (0, [0, 2, 0])]
        for job in ([401, 100], [200, 1101]):
            self.assertFalse(
                self.solve(routes, [[100, 100], job], [[0] * 3] * 3)["steps"]
            )
        self.assertFalse(
            self.solve(
                routes, [[100, 100]] * 2, [[0, 0, 0], [0, 0, 17500], [0, 17500, 0]]
            )["steps"]
        )

    def test_directed_receiver_rate(self):
        result = self.solve(
            [(0, [0, 1, 0]), (1, [0, 2, 0])],
            [[100, 100], [800, 900]],
            [[0, 100, 150], [70, 0, 500], [80, 60, 0]],
        )
        self.assertEqual(result["trucks"][0]["route"], [0, 2, 1, 0])
        self.assertEqual(result["steps"][0]["saved"], 70000 + 4 * 170 - 5 * 50)
