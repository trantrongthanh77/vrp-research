import copy
import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from experiments import b0 as loop
from vrp import b0

RULES = Path(loop.__file__).with_name("b0_candidates")


def tiny(shift=10_000):
    """Depot 0, four orders on a line, three 500 kg trucks of one type."""
    pos = [0, 10, 20, 30, 40]
    meters = [[abs(a - b) * 100 for b in pos] for a in pos]
    return dict(
        id="tiny", family="T", orders=[[0, 0], [100, 100], [100, 100], [100, 100], [100, 100]],
        types=[dict(kg=500, liters=1200, fixed=70000, rate=4)], counts=[3],
        meters=meters, seconds=[[x // 10 for x in row] for row in meters],
        service=60, shift=shift,
    )


START = [[0, [0, 1, 2, 0]], [0, [0, 3, 0]], [0, [0, 4, 0]]]


class ValidatorTests(unittest.TestCase):
    def test_cost(self):
        score = b0.check(tiny(), START)
        self.assertEqual(score["used"], 3)
        self.assertEqual(score["meters"], 4000 + 6000 + 8000)
        self.assertEqual(score["vnd"], 3 * 70000 + 4 * 18000)

    def assertRejects(self, routes, code, inst=None):
        with self.assertRaises(b0.Invalid) as ctx:
            b0.check(inst or tiny(), routes)
        self.assertEqual(ctx.exception.code, code)

    def test_rejections(self):
        self.assertRejects([[0, [0, 1, 2, 0]], [0, [0, 2, 3, 4, 0]]], "duplicate_order")
        self.assertRejects([[0, [0, 1, 2, 3, 0]]], "missing_order")
        self.assertRejects([[0, [0, 1, 2, 3, 4, 9, 0]]], "unknown_order")
        self.assertRejects([[0, [0, x, 0]] for x in (1, 2, 3, 4)], "fleet_exceeded")
        self.assertRejects([[0, [1, 2, 3, 4, 0]]], "bad_trip")
        heavy = tiny()
        heavy["orders"][1] = [450, 100]
        self.assertRejects([[0, [0, 1, 2, 0]], [0, [0, 3, 4, 0]]], "overload_kg", heavy)
        self.assertRejects([[0, [0, 1, 2, 3, 4, 0]]], "shift_exceeded", tiny(shift=1000))


class LoopTests(unittest.TestCase):
    def test_removes_trips_and_keeps_shift(self):
        rank = loop.load_rule(RULES / "cheapest.py")
        free = loop.eliminate(tiny(), START, rank)
        self.assertEqual(b0.check(tiny(), free["routes"])["used"], 1)
        # Busy time for all four on one trip: 800 s driving plus 240 s service.
        tight = tiny(shift=1000)
        res = loop.eliminate(tight, START, rank)
        score = b0.check(tight, res["routes"])
        self.assertLessEqual(score["longest"], 1000)
        self.assertEqual(score["used"], 2)

    def test_rule_only_guides(self):
        rank = loop.load_rule(RULES / "shift_reserve.py")
        res = loop.eliminate(tiny(), START, rank)
        start = b0.check(tiny(), START)["vnd"]
        self.assertLess(b0.check(tiny(), res["routes"])["vnd"], start)

    def test_bad_rank_value(self):
        for value in (float("nan"), "1", None, True):
            with self.assertRaises(loop.RuleError):
                loop.eliminate(tiny(), START, lambda f, v=value: v)

    def test_isolated_runner(self):
        ok = loop.run_isolated(RULES / "cheapest.py", tiny(), START)
        self.assertEqual(ok["status"], "ok")
        self.assertEqual(b0.check(tiny(), ok["routes"])["used"], 1)
        self.assertEqual(loop.run_isolated(RULES / "broken.py", tiny(), START)["status"], "rule_error")
        self.assertEqual(
            loop.run_isolated(RULES / "stalls.py", tiny(), START, timeout=2)["status"], "timeout"
        )


@unittest.skipUnless((b0.CASES / "reference.json").exists(), "B0 fixture not built")
class FixtureTests(unittest.TestCase):
    def test_rule_hash_matches_reference_with_both_line_endings(self):
        expected = b0.load(b0.CASES / "reference.json")["rule_sha256"]
        source = loop.BASELINE.read_bytes().replace(b"\r\n", b"\n")
        with tempfile.TemporaryDirectory() as tmp:
            rule = Path(tmp) / "rule.py"
            for newline in (b"\n", b"\r\n"):
                rule.write_bytes(source.replace(b"\n", newline))
                self.assertEqual(b0.rule_sha256(rule), expected)
            rule.write_bytes(source + b"# changed\n")
            self.assertNotEqual(b0.rule_sha256(rule), expected)

    def test_reference_reproduces(self):
        ref = json.loads((b0.CASES / "reference.json").read_text())
        for split in b0.SPLITS:
            for inst in b0.instances(split):
                self.assertEqual(inst["split"], split)
                self.assertEqual(b0.digest(inst), ref["digests"][inst["id"]])
                for st in inst["starts"]:
                    want = ref["cases"][f"{inst['id']}/{st['label']}"]
                    self.assertEqual(b0.check(inst, st["routes"])["vnd"], want["start_vnd"])
                    self.assertEqual(st["vnd"], want["start_vnd"])

    def test_invalid_cases_rejected(self):
        by_id = {i["id"]: i for s in b0.SPLITS for i in b0.instances(s)}
        for case in json.loads((b0.CASES / "invalid.json").read_text()):
            with self.subTest(case["name"]), self.assertRaises(b0.Invalid) as ctx:
                b0.check(by_id[case["instance"]], case["routes"])
            self.assertEqual(ctx.exception.code, case["expect"])

    def test_baseline_dev(self):
        ref = json.loads((b0.CASES / "reference.json").read_text())
        rank = loop.load_rule(loop.BASELINE)
        for inst, st in loop.cases("dev"):
            res = loop.eliminate(inst, st["routes"], rank)
            want = ref["cases"][f"{inst['id']}/{st['label']}"]
            self.assertEqual(b0.check(inst, res["routes"])["vnd"], want["baseline_vnd"])
            self.assertEqual(b0.plan_hash(res["routes"]), want["baseline_plan"])

    @unittest.skipUnless(
        all(find_spec(lib) for lib in ("pyvrp", "ortools", "numpy")),
        "Research dependencies required",
    )
    def test_matches_r12_without_shift(self):
        import numpy as np

        from experiments.r12 import improve

        rank = loop.load_rule(loop.BASELINE)
        for inst, st in loop.cases("dev"):
            free = copy.deepcopy(inst)
            free["shift"] = 10**9
            ours = b0.check(free, loop.eliminate(free, st["routes"], rank)["routes"])
            m, s = np.array(free["meters"]), np.array(free["seconds"])
            theirs = improve([tuple(r) for r in st["routes"]], free["orders"], free["counts"], m, s)
            self.assertEqual(ours["vnd"], theirs["after"]["vnd"])


if __name__ == "__main__":
    unittest.main()
