import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from importlib.util import find_spec

from vrp import b0


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "pyvrp")), "Research dependencies required")
class W1Tests(unittest.TestCase):
    def test_seed_interval_keeps_repeats_together(self):
        from experiments.w1 import seed_interval

        result = seed_interval("paired", [(1, 3), (2, -2), (1, -3), (2, 2)])
        self.assertEqual((result["pairs"], result["seeds"], result["wins"]), (4, 2, 2))
        self.assertEqual((result["ci_low"], result["ci_high"]), (0, 0))
        with self.assertRaises(ValueError):
            seed_interval("missing repeat", [(1, 3), (2, -2), (1, -3)])

    def test_intervals_from_published_csv_without_frozen_file(self):
        from experiments import w1

        with (w1.w0.DOCS / "W1-ci.csv").open(newline="") as f:
            expected = list(csv.DictReader(f))
        with tempfile.TemporaryDirectory() as tmp, patch.object(w1, "OUT", Path(tmp)),                 patch.object(w1.w0, "write") as write, patch("builtins.print"):
            w1.intervals()
        name, rows = write.call_args.args
        self.assertEqual(name, "W1-ci.csv")
        self.assertEqual([{k: str(v) for k, v in row.items()} for row in rows], expected)

    def test_shift_rules_keep_the_shift(self):
        import numpy as np

        from experiments import w1

        for inst in b0.instances("dev"):
            case = dict(orders=inst["orders"], types=inst["types"], counts=inst["counts"],
                        M=np.array(inst["meters"]), S=np.array(inst["seconds"]),
                        points=inst["points"], service=600, shift=8 * 3600,
                        b0=dict(inst, service=600, shift=8 * 3600))
            for name in w1.candidates():
                with self.subTest(case=inst["id"], rule=name):
                    try:
                        plan = w1.builder(name)(case)
                    except ValueError:
                        continue
                    self.assertLessEqual(b0.check(case["b0"], plan)["longest"], 8 * 3600)

    def test_default_savings_matches_w0(self):
        import numpy as np

        from experiments import w0, w1

        w1.builder("slack90")  # puts both candidate folders on the path
        from _shift import savings_shift

        for inst in b0.instances("dev")[:4]:
            case = dict(orders=inst["orders"], types=inst["types"], counts=inst["counts"],
                        M=np.array(inst["meters"]), S=np.array(inst["seconds"]),
                        service=0, shift=None)
            self.assertEqual(savings_shift(case), w0.builder("savings")(case))


if __name__ == "__main__":
    unittest.main()
