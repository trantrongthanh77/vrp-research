"""Check benchmark reporting without needing a running OSRM service."""

import unittest
from importlib.util import find_spec

from experiments.r8_report import record, routes_summary


class ReportingTests(unittest.TestCase):
    def test_checkpoint_converts_vnd_to_whole_fleet_meters(self):
        row = dict(
            size=200,
            config="pci-gls",
            budget=30,
            wall_s=30.003,
            cpu_s=25,
            hash="sample",
            baseline=3900000,
            valid=False,
            routes=None,
            trace=[[1.2, 21000000]],
            checkpoints={"1": None, "5": 21000000, "30": 21000000},
        )
        metrics = record(row, None)
        self.assertIsNone(metrics["m_1s"])
        self.assertEqual(metrics["m_5s"], 3800000)
        self.assertNotIn("total_m", metrics)

    def test_group_order_does_not_drop_repeat_visits(self):
        matrix = {(0, 1): 500, (1, 7): 100, (7, 2): 700, (2, 13): 800, (13, 0): 300}
        summary = routes_summary([[0, 1, 7, 2, 13, 0]], matrix)
        self.assertEqual(summary["max_route_m"], 2400)
        self.assertEqual(summary["mixed_routes"], 1)
        self.assertEqual(
            summary["longest_sequence"], "Mỹ Tho × 2 → Tân An × 1 → Mỹ Tho × 1"
        )

    @unittest.skipUnless(
        all(find_spec(pkg) for pkg in ("numpy", "ortools", "pyvrp")),
        "optional benchmark solvers",
    )
    def test_both_adapters_preserve_direction_units_and_seed(self):
        from time import perf_counter

        import numpy as np

        from experiments.r8_intercity import or_run, py_run
        from experiments.verify_r1 import check
        from vrp.r1.osrm import Table

        # A unique short clockwise cycle with a large reverse cost.
        points = [(i / 100, 0) for i in range(11)]
        meters = np.array(
            [[100 * ((b - a) % 11) for b in range(11)] for a in range(11)]
        )
        seed = [list(range(11)) + [0]]
        table = Table(meters.tolist(), meters.tolist(), [], 0, 0, 0)
        for solver in ("or", "py"):
            trace = []

            def log(cost, t):
                trace.append(cost)

            if solver == "py":
                routes, price, _ = py_run(
                    points, meters, 42, perf_counter(), 0.2, log, seed
                )
            else:
                routes, price, _ = or_run(
                    meters, "pci-gd", perf_counter(), 0.5, log, seed
                )
            self.assertEqual(check(routes, table, 10)[2], 105500)
            self.assertEqual(price, 105500)
            self.assertEqual(min(trace), 105500)
