import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path
from unittest.mock import patch

from experiments.w2.generate import RULES, validate


class GenerationTests(unittest.TestCase):
    def test_published_rules_come_from_distinct_responses(self):
        data = json.loads(RULES.read_text())
        accepted = {a["accepted"]: json.loads(a["response"])
                    for a in data["attempts"] if "accepted" in a}
        self.assertEqual(accepted, data["rules"])
        self.assertEqual(len(accepted), 20)
        self.assertEqual(len({validate(r) for r in accepted.values()}), len(accepted))

    def test_reject_unknown_fields_and_duplicate_features(self):
        rule = dict(first="weight", a=0.1, second="volume", b=-0.5)
        self.assertEqual(validate(rule), validate(dict(first="volume", a=-0.5, second="weight", b=0.1)))
        for change in (dict(code="ignored"), dict(a=1), dict(second="weight"),
                       dict(second="untrusted"), dict(b=float("nan"))):
            with self.assertRaises(ValueError):
                validate(dict(rule, **change))


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "ortools", "pyvrp")),
                     "Research dependencies required")
class ExperimentTests(unittest.TestCase):
    @staticmethod
    def rows(stage, rules):
        from experiments.w2.worker import tasks

        return [dict(family=f, day=d, seed=s, budget=b, method=n, shifted=shifted,
                     status="ok", split=stage, final_vnd=10000)
                for (f, d, s, b, n, shifted), _ in tasks(stage, rules)]

    def test_split_and_complete_pairs(self):
        from experiments.w2.__main__ import verify
        from experiments.w2.worker import DAYS

        self.assertEqual([d for days in DAYS.values() for d in days], list(range(17, 25)))
        for stage in DAYS:
            rules = {"ai01": {}}
            rows = self.rows(stage, rules)
            verify(rows, stage, rules)
            self.assertEqual({r["budget"] for r in rows}, {5, 20})
            with self.assertRaises(ValueError):
                verify(rows[:-1] + [rows[0]], stage, rules)
            next(r for r in rows if r["method"] == "cold")["status"] = "infeasible"
            with self.assertRaises(ValueError):
                verify(rows, stage, rules)

    def test_no_test_access_on_validation_tie(self):
        from experiments.w2 import __main__ as w2

        stages = []

        def simulate(stage, rules, workers, image, folder):
            stages.append(stage)
            self.assertNotEqual(stage, "test")
            return self.rows(stage, rules)

        with tempfile.TemporaryDirectory() as tmp, patch.object(w2, "stage_run", simulate), \
                patch.object(w2.subprocess, "check_output", return_value="image"), patch("builtins.print"):
            w2.run(RULES, 1, Path(tmp))
            self.assertEqual(stages, ["dev", "val"])
            self.assertIsNone(json.loads((Path(tmp) / "frozen.json").read_text())["winner"])

    def test_failed_candidates_excluded_and_success_requires_threshold(self):
        from experiments.w2.__main__ import rank, report

        rows = self.rows("test", {"ai01": {}})
        candidate = [r for r in rows if r["method"] == "ai01"]
        with tempfile.TemporaryDirectory() as tmp:
            for r in rows:
                r["final_vnd"] = 1000000
            for cost, success in [(995000, True), (995001, False)]:
                for r in candidate:
                    r["final_vnd"] = cost
                result = report(rows, Path(tmp))
                self.assertEqual(result["seeds"], 5)
                self.assertEqual(result["success"], success)
            for r in candidate:
                r["final_vnd"] = 1040000 if r["seed"] == 34 else 980000
            self.assertFalse(report(rows, Path(tmp))["success"])
            candidate[0]["status"] = "build_failed"
            self.assertEqual(rank(rows, ["ai01"]), [])
            self.assertFalse(report(rows, Path(tmp))["success"])

    def test_each_feature_preserves_matrix_shape(self):
        import numpy as np

        from experiments.w2.generate import FEATURES
        from experiments.w2.worker import priority

        inst = dict(M=np.array([[0, 2, 6], [1, 0, 2], [3, 4, 0]]),
                    S=np.array([[0, 1, 3], [5, 0, 7], [9, 2, 0]]),
                    orders=[[0, 0], [100, 80], [30, 40]], service=10, shift=60,
                    types=[dict(kg=500, liters=1200)])
        for feature in FEATURES:
            other = "link_time" if feature == "weight" else "weight"
            rule = dict(first=feature, second=other, a=0.1, b=-0.25)
            scores = priority(inst, np.ones((2, 2)), rule)
            self.assertEqual(scores.shape, (2, 2))
            self.assertTrue(np.isfinite(scores).all())

    def test_winner_frozen_before_test_and_cache_reused(self):
        from experiments.w2 import __main__ as w2
        from experiments.w2.check import check

        def simulate(cmd, input, text, stdout, check, timeout):
            job = json.loads(input)
            stage = job["stage"]
            if stage == "test":
                frozen = json.loads((folder / "frozen.json").read_text())
                self.assertEqual(frozen["winner"], "ai02")
                self.assertEqual(list(job["rules"]), ["ai02"])
            for row in self.rows(stage, job["rules"]):
                if row["method"] == "ai02":
                    row["final_vnd"] = 9800
                stdout.write(json.dumps(row) + "\n")

        with (tempfile.TemporaryDirectory() as tmp,
              patch.object(w2.subprocess, "run", simulate),
              patch.object(w2.subprocess, "check_output", return_value="image"),
              patch("builtins.print")):
            folder = Path(tmp)
            w2.run(RULES, 1, folder)
            self.assertTrue(check(folder)["result"]["success"])
            with patch.object(w2.subprocess, "run", side_effect=AssertionError):
                w2.run(RULES, 1, folder)
            with self.assertRaises(ValueError):
                w2.run(RULES, 2, folder)

    def test_docker_isolation(self):
        from experiments.w2.__main__ import docker

        cmd = docker(2, "image")
        for arg in ("--network=none", "--read-only", "--cap-drop=ALL", "--memory=6g",
                    "--cpus=2", "--pids-limit=96", "--security-opt=no-new-privileges"):
            self.assertIn(arg, cmd)
        self.assertTrue(all(arg.endswith(",readonly") for arg in cmd if arg.startswith("type=bind")))


if __name__ == "__main__":
    unittest.main()
