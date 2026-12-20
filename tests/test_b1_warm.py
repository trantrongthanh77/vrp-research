import unittest
from importlib.util import find_spec

from vrp import b0


@unittest.skipUnless(
    all(find_spec(lib) for lib in ("numpy", "pyvrp")), "Research dependencies required"
)
class WarmStartTests(unittest.TestCase):
    def test_builders_on_fixture(self):
        import numpy as np

        from experiments import b1_warm

        for inst in b0.instances("dev"):
            case = dict(orders=inst["orders"], types=inst["types"], counts=inst["counts"],
                        M=np.array(inst["meters"]), points=inst["points"],
                        b0=dict(inst, shift=10**9, service=0))
            for name in ("savings", "savings_r12"):
                with self.subTest(case=inst["id"], rule=name):
                    plan = b1_warm.load_builder(name)(case)
                    b0.check(case["b0"], plan)  # raises if the plan breaks a rule

    def test_cold_and_warm_runs_are_checked(self):
        from experiments import b1_warm

        if not (b0.ROOT / "runs" / "r10" / "S4" / "500.npz").exists():
            self.skipTest("runs/r10 not available")
        for method in ("cold", "savings"):
            row = b1_warm.run(("S4", 1, 1, 1, method))
            self.assertEqual(row["status"], "ok")
            self.assertGreater(row["final_vnd"], 0)


if __name__ == "__main__":
    unittest.main()
