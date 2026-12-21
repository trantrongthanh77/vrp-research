import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from experiments.w4.generate import RULES, validate
from vrp import b0


class ModelTests(unittest.TestCase):
    def test_full_batch_can_be_reconstructed_from_responses(self):
        raw = json.loads(RULES.read_text())
        accepted = {a["accepted"]: json.loads(a["response"])
                    for a in raw["attempts"] if "accepted" in a}
        self.assertEqual(raw["rules"], accepted)
        self.assertEqual(len({validate(rule) for rule in accepted.values()}), 20)

    def test_reject_unknown_or_degenerate_operators(self):
        baseline = dict(start="savings", vehicles="load", transfer="none", or_opt="after")
        for override in ({}, {"start": "unsupported"}, {"or_opt": "before"},
                         {"or_opt": "both"}, {"code": "untrusted"}):
            with self.assertRaises(ValueError):
                validate(dict(baseline, **override))


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "ortools", "pyvrp")),
                     "Research dependencies required")
class W4Tests(unittest.TestCase):
    def case(self):
        import numpy as np

        # First order is heavier but much closer. The smaller vehicle has
        # a lower distance cost, so assigning it to order two saves money.
        m = np.array([[0, 2, 100], [2, 0, 101], [100, 99, 0]])
        return dict(M=m, S=m.copy(), orders=[[0, 0], [70, 60], [40, 50]],
                    types=[dict(kg=80, liters=80, rate=1, fixed=10),
                           dict(kg=150, liters=150, rate=3, fixed=20)],
                    counts=[1, 1], service=10, shift=300,
                    meters=m.tolist(), seconds=m.tolist())

    def test_global_assignment_with_and_without_spare_slots(self):
        from experiments.w4.operators import min_cost

        inst = self.case()
        plan = [[0, [0, 1, 0]], [1, [0, 2, 0]]]
        better = min_cost(inst, plan)
        self.assertEqual([r[0] for r in better], [1, 0])
        self.assertLess(b0.check(inst, better)["vnd"], b0.check(inst, plan)["vnd"])
        inst["counts"] = [2, 2]
        self.assertEqual([r[0] for r in min_cost(inst, plan)], [0, 0])
        inst["orders"][2][1] = 100
        self.assertEqual([r[0] for r in min_cost(inst, plan)], [0, 1])

    def test_infeasible_assignment_rejected(self):
        from experiments.w4.operators import min_cost

        inst = self.case()
        inst["orders"][2][1] = 151
        with self.assertRaises(ValueError):
            min_cost(inst, [[0, [0, 1, 0]], [1, [0, 2, 0]]])

    def test_insertion_respects_shift_and_fleet(self):
        from experiments.w4.operators import farthest_insert

        inst = self.case()
        inst["shift"] = 211
        plan = farthest_insert(inst)
        self.assertEqual(b0.check(inst, plan)["used"], 2)
        inst["counts"] = [0, 1]
        with self.assertRaises(ValueError):
            farthest_insert(inst)
        inst["shift"] = 300
        self.assertEqual(b0.check(inst, farthest_insert(inst))["used"], 1)

    def test_geographic_clusters_agree_for_close_stops(self):
        import numpy as np

        from experiments.w4.operators import clusters

        x = np.array([0, 1, 2, 101, 102])
        labels = clusters(abs(x[:, None] - x), 2)
        self.assertEqual(labels[0], labels[1])
        self.assertEqual(labels[2], labels[3])
        self.assertNotEqual(labels[0], labels[2])

    def test_relocation_never_breaks_source_shift(self):
        import numpy as np

        from experiments.w1_candidates._shift import relocate

        # Removing order 1 makes the new depot-to-2 leg too slow.
        m = np.array([[0, 10, 10, 1], [10, 0, 10, 1], [10, 10, 0, 10], [1, 1, 10, 0]])
        s = m.copy()
        s[0, 2] = 1000
        inst = dict(M=m, S=s, meters=m.tolist(), seconds=s.tolist(),
                    orders=[[0, 0], [1, 1], [2, 2], [2, 2]],
                    types=[dict(kg=3, liters=3, fixed=1, rate=1)],
                    counts=[2], service=1, shift=40)
        plan = [[0, [0, 1, 2, 0]], [0, [0, 3, 0]]]
        result = relocate(inst, plan, near=2)
        self.assertEqual(result, plan)
        b0.check(inst, result)

    def test_all_pipelines_on_small_directed_instance(self):
        from experiments.w4.operators import build
        from experiments.w4.protocol import space

        inst = self.case()
        rules = list(space())
        self.assertEqual(len(rules), 167)
        for rule in rules:
            with self.subTest(rule=rule):
                b0.check(inst, build(inst, rule))

    def test_custom_batch_isolated_from_published_rules(self):
        from experiments.w4 import protocol as p

        original = p.candidates()
        data = json.loads(RULES.read_text())
        rules = data["rules"]
        rules["ai01"], rules["ai02"] = rules["ai02"], rules["ai01"]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "other.json"
            path.write_text(json.dumps(data))
            batch = p.with_rules(path)
            actual = batch.candidates()
            self.assertEqual(actual["ai"], rules)
            self.assertEqual(actual["random"], original["random"])
            self.assertEqual(p.candidates(), original)
            rules["cold"] = rules.pop("ai01")
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                batch.candidates()

    def test_equal_budgets_and_replay(self):
        from experiments.w3.benchmark import select
        from experiments.w3.report import check, publish
        from experiments.w4 import protocol as p

        groups = p.candidates()
        self.assertEqual(groups, p.candidates())
        self.assertEqual([d for days in p.DAYS.values() for d in days], list(range(33, 41)))
        rows = []
        for stage, size, total in [("dev", 20, 344), ("val", 3, 72), ("test", 1, 100)]:
            names = {k: list(v)[:size] for k, v in groups.items()}
            tasks = p.tasks(stage, select(groups, names))
            self.assertEqual(len(tasks), total)
            for arm in groups.values():
                self.assertEqual(len(arm), 20)
                self.assertEqual(sum(t[3] for t, _ in tasks if t[4] in arm),
                                 {"dev": 2000, "val": 300, "test": 250}[stage])
            for (f, d, seed, budget, name, shifted), _ in tasks:
                rows.append(dict(family=f, day=d, seed=seed, budget=budget, method=name,
                                 shifted=shifted, status="ok", split=stage, final_vnd=1000))
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            expected = publish(rows, folder, p)
            self.assertEqual(expected["primary"]["pairs"], 20)
            self.assertEqual(check(folder, p), expected)
            (folder / "W4-rules.json").write_text("{}")
            with self.assertRaises(ValueError):
                check(folder, p)


if __name__ == "__main__":
    unittest.main()
