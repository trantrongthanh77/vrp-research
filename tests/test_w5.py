import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from experiments.w5.protocol import ARMS, DAYS, SEEDS, tasks


class DesignTests(unittest.TestCase):
    def test_balanced_unique_schedule(self):
        schedule = tasks()
        self.assertEqual(len(schedule), 240)
        self.assertEqual(len(set(ARMS.values())), 16)
        self.assertEqual(tasks(), schedule)
        self.assertEqual(set(schedule), {(d, s, n) for d in DAYS for s in SEEDS for n in ARMS})
        self.assertGreater(min(DAYS), 40)


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "ortools", "pyvrp")),
                     "Research dependencies required")
class W5Tests(unittest.TestCase):
    def test_original_builders_reproduced(self):
        from experiments import w0, w1
        from experiments.w4.operators import build
        from experiments.w4.protocol import candidates
        from experiments.w5.worker import construct

        inst = w1.instance("S5", 33)
        groups = candidates()
        for method in ("savings", "money_oropt"):
            self.assertEqual(construct(inst, ARMS[method]), w0.builder(method)(inst))
        for group, method in [("ai", "ai06"), ("random", "rnd15")]:
            self.assertEqual(construct(inst, ARMS[method]), build(inst, groups[group][method]))

    def test_deadline_excludes_overshoot(self):
        from experiments.w5.worker import Trace

        trace = Trace("initial", 100)
        trace.origin = 0
        with patch("experiments.w5.worker.perf_counter", side_effect=[0.1, 1, 20.01]):
            self.assertFalse(trace.stop(100))
            trace.on_best("first")
            self.assertFalse(trace.stop(90))
            trace.on_best("late")
            self.assertTrue(trace.stop(80))
        self.assertEqual(trace.at(0.9)[3], "initial")
        self.assertEqual(trace.at(1)[3], "first")
        self.assertEqual(trace.at(20)[3], "first")
        with self.assertRaises(ValueError):
            trace.at(-0.1)

    def test_factorial_switches_change_only_one_component(self):
        from experiments.w5.report import FACTORIAL

        for name, field in [("avg_or_opt", "opt"), ("avg_assignment", "assign"),
                            ("avg_transfer", "near")]:
            pairs = FACTORIAL[name]
            self.assertEqual(len({k for pair in pairs for k in pair}), 8)
            for on, off in pairs:
                self.assertNotEqual(ARMS[on], ARMS[off])
                self.assertEqual(ARMS[on]._replace(**{field: getattr(ARMS[off], field)}), ARMS[off])

    @staticmethod
    def rows():
        from experiments.w5.report import POINTS

        rows = []
        for d, s, n in tasks():
            costs = dict.fromkeys(POINTS, 10000)
            if n == "ai06":
                costs["start_vnd"] = 9900
            for point in POINTS[1:]:
                costs[point] = 8800 if n == "ai06" and s == SEEDS[0] else 9000
            rows.append(dict(day=d, seed=s, method=n, plan=n, iterations=100,
                             build_s=0.3, wall_s=20.31, **costs))
        return rows

    def test_corrupt_runs_are_rejected(self):
        from experiments.w5.report import validate

        rows = self.rows()
        for invalid in (rows[1:], rows[:-1] + [rows[0]]):
            with self.assertRaises(ValueError):
                validate(invalid)
        for change in [dict(plan="changed"), dict(start_vnd=12000), dict(total_1s=11000),
                       dict(solver_5s=1), dict(build_s=1.2), dict(wall_s=20)]:
            with self.assertRaises(ValueError):
                validate([dict(rows[0], **change)] + rows[1:])

    def test_paired_drop_and_seed_resampling(self):
        from experiments.w5.report import summarize

        with patch("experiments.w5.report.r12_seeds.bootstrap", return_value=(0.1, 0.9)) as ci:
            r = summarize(self.rows())[0]
        self.assertEqual(r["contrast"], "ai06_vs_baseline")
        self.assertEqual(r["pairs"], 15)
        self.assertEqual(r["start_wins"], 3)
        self.assertEqual(r["same_start_days"], 0)
        self.assertEqual(r["wins"], 3)
        self.assertEqual(r["start_pct"], 1)
        self.assertEqual(r["mean_pct"], 0.444444)
        self.assertEqual(r["drop_pp"], 0.555556)
        self.assertEqual((r["drop_low"], r["drop_high"]), (0.1, 0.9))
        self.assertEqual(len(ci.call_args_list[0].args[0]), 5)

    def test_round_trip_and_tampered_report(self):
        from experiments.w5.report import check, publish

        with tempfile.TemporaryDirectory() as tmp, patch(
                "experiments.w5.report.r12_seeds.bootstrap", return_value=(0, 0)):
            folder = Path(tmp)
            expected = publish(self.rows(), folder)
            self.assertEqual(check(folder), expected)
            (folder / "W5.csv").write_text("bad")
            with self.assertRaises(ValueError):
                check(folder)


if __name__ == "__main__":
    unittest.main()
