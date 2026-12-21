import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from experiments.w2.generate import RULES, validate


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "ortools", "pyvrp")),
                     "Research dependencies required")
class W3Tests(unittest.TestCase):
    @staticmethod
    def rows(stage, rules):
        from experiments.w3.protocol import tasks

        return [dict(family=f, day=d, seed=s, budget=b, method=n, shifted=shifted,
                     status="ok", split=stage, final_vnd=1000000)
                for (f, d, s, b, n, shifted), _ in tasks(stage, rules)]

    def test_sampling_and_equal_budgets(self):
        from experiments.w3.protocol import DAYS, candidates, tasks

        groups = candidates()
        self.assertEqual(groups, candidates())
        self.assertEqual(groups["ai"], json.loads(RULES.read_text())["rules"])
        self.assertEqual([d for days in DAYS.values() for d in days], list(range(25, 33)))
        for rules in groups.values():
            self.assertEqual(len(rules), 20)
            self.assertEqual(len({validate(r) for r in rules.values()}), 20)
        for stage, count, total, seconds in [("dev", 20, 344, 2000),
                                             ("val", 3, 72, 300), ("test", 1, 100, 250)]:
            rules = {k: v for arm in groups.values() for k, v in list(arm.items())[:count]}
            schedule = tasks(stage, rules)
            self.assertEqual(len(schedule), total)
            self.assertEqual(schedule, tasks(stage, rules))
            for arm in groups.values():
                budget = sum(t[3] for t, _ in schedule if t[4] in arm)
                self.assertEqual(budget, seconds)

    def test_control_failure_missing_or_duplicate_run_rejected(self):
        from experiments.w3.benchmark import verify

        rules = {"ai01": {}, "rnd01": {}}
        rows = self.rows("test", rules)
        verify(rows, "test", rules)
        for invalid in (rows[1:], rows[:-1] + [rows[0]]):
            with self.assertRaises(ValueError):
                verify(invalid, "test", rules)
        next(r for r in rows if r["method"] == "cold")["status"] = "infeasible"
        with self.assertRaises(ValueError):
            verify(rows, "test", rules)

    def test_direct_comparison_signed_and_grouped_by_seed(self):
        from experiments.w3.report import comparison

        rows = self.rows("test", {"ai01": {}, "rnd01": {}})
        for r in rows:
            if r["method"] == "ai01":
                r["final_vnd"] = 990000 if r["budget"] == 5 else 1010000
        equal = comparison(rows, "ai01", "rnd01", interval=True)
        self.assertEqual((equal["seeds"], equal["pairs"], equal["wins"]), (5, 20, 10))
        self.assertEqual((equal["ci_low"], equal["ci_high"], equal["favored"]), (0, 0, None))
        for r in rows:
            if r["method"] == "rnd01":
                r["final_vnd"] = 800000
        result = comparison(rows[::-1], "ai01", "rnd01", interval=True)
        self.assertEqual(result["mean_pct"], -25)
        self.assertEqual(result["favored"], "rnd01")
        next(r for r in rows if r["method"] == "rnd01")["status"] = "build_failed"
        failed = comparison(rows, "ai01", "rnd01", interval=True)
        self.assertIsNone(failed["mean_pct"])
        self.assertEqual(failed["failed"], 1)
        self.assertNotIn("favored", failed)

    def test_lock_both_arms_before_test_replay_and_detect_tampering(self):
        from experiments.w3 import benchmark
        from experiments.w3.report import check, publish

        def simulate(cmd, input, text, stdout, check, timeout):
            job = json.loads(input)
            stage = job["stage"]
            self.assertIn("--network=none", cmd)
            self.assertIn("experiments.w3.worker", cmd)
            if stage == "test":
                self.assertEqual(json.loads((folder / "frozen.json").read_text()),
                                 {"ai": ["ai02"], "random": ["rnd03"]})
            for row in self.rows(stage, job["rules"]):
                if row["method"] == "ai01" and stage == "dev":
                    row.update(status="build_failed", final_vnd=100)
                if row["method"] == "rnd03":
                    row["final_vnd"] = 999000
                if row["method"] == "ai02" and stage == "test":
                    row["final_vnd"] = 990000
                stdout.write(json.dumps(row) + "\n")

        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(benchmark.subprocess, "run", simulate),
              patch.object(benchmark.subprocess, "check_output", return_value="image"),
              patch("builtins.print")):
            folder = Path(tmp)
            rows = benchmark.run(folder, 2)
            result = publish(rows, folder)
            self.assertEqual(result["primary"]["favored"], "ai02")
            self.assertTrue(result["against_baseline"]["ai"]["meets_w2_target"])
            self.assertEqual(check(folder), result)
            with patch.object(benchmark.subprocess, "run", side_effect=AssertionError):
                self.assertEqual(benchmark.run(folder, 2), rows)
                with self.assertRaises(ValueError):
                    benchmark.run(folder, 3)
            (folder / "W3-result.json").write_text("{}")
            with self.assertRaises(ValueError):
                check(folder)


if __name__ == "__main__":
    unittest.main()
