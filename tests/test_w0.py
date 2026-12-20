import unittest
from importlib.util import find_spec

from vrp import b0


@unittest.skipUnless(all(find_spec(x) for x in ("numpy", "pyvrp")), "Research dependencies required")
class W0Tests(unittest.TestCase):
    def case(self, inst, shift=None):
        import numpy as np

        return dict(orders=inst["orders"], types=inst["types"], counts=inst["counts"],
                    M=np.array(inst["meters"]), S=np.array(inst["seconds"]),
                    points=inst["points"], service=600 if shift else 0, shift=shift,
                    b0=dict(inst, service=600 if shift else 0, shift=shift or 10**9))

    def test_every_candidate_builds_valid_plans(self):
        from experiments import w0

        for inst in b0.instances("dev"):
            for shift in (None, 8 * 3600):
                case = self.case(inst, shift)
                for name in w0.candidates():
                    with self.subTest(case=inst["id"], rule=name, shift=shift):
                        try:
                            plan = w0.builder(name)(case)
                        except ValueError:
                            continue  # a refused build falls back to a cold start
                        b0.check(case["b0"], plan)

    def test_or_opt_never_lengthens(self):
        from experiments import w0

        w0.builder("savings")  # puts the candidate folder on the path
        from _lib import or_opt, savings_routes

        for inst in b0.instances("dev")[:3]:
            case = self.case(inst)
            plan = savings_routes(case)
            m = case["M"]
            dist = lambda p: sum(int(m[a, b]) for _, r in p for a, b in zip(r, r[1:]))  # noqa: E731
            self.assertLessEqual(dist(or_opt(case, plan)), dist(plan))


if __name__ == "__main__":
    unittest.main()
