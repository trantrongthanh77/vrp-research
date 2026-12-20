import unittest
from importlib.util import find_spec

from vrp import b0


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "pyvrp")), "Research dependencies required")
class W1Tests(unittest.TestCase):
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
