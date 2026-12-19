"""Offline tests for E20, the editing contract, and research artifacts."""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

from experiments.r3_fleet import assignments, curve
from experiments.r4_search import construct, search
from experiments.r5_tune import threshold
from experiments.r7_robust import disruption
from vrp.model import Order, Problem, Vehicle
from vrp.r2.__main__ import blind, save, vote
from vrp.r2.bench import ASSETS, ROOT, problem
from vrp.r2.editor import dataset, evaluate, inspect_plan
from vrp.r2.search import greedy, improve, routing
from vrp.score import score


class PlaygroundTests(unittest.TestCase):
    def test_stages_replay(self):
        for case in ["city", "fork", "shift"]:
            p, _, data = dataset(case)
            for name, stages in data["plans"].items():
                with self.subTest(case=case, name=name):
                    self.assertEqual(len(stages), 5)
                    for stage in stages:
                        plan = stage["plan"]
                        value = score(p, plan)
                        self.assertTrue(value.valid)
                        self.assertEqual(
                            (stage["vnd"], stage["meters"]),
                            (value.total_vnd, value.meters),
                        )
                    self.assertEqual(
                        [r["vnd"] for r in improve(p, stages[0]["plan"])],
                        [s["vnd"] for s in stages],
                    )

    def test_editor_rejects_overload_after_shift(self):
        for name in ["fork", "shift"]:
            plan = {"X": ("AL", "AR"), "Y": ("BL", "BR")}
            report = inspect_plan(name, plan, "AR")
            self.assertEqual(len(report["moves"]), 4)
            self.assertTrue(
                all("errors" in m for m in report["moves"] if m["vehicle"] == "Y")
            )
            self.assertEqual(report["meters"], 636000)
            if name == "fork":
                self.assertEqual(report["swaps"][0]["meters"], 620000)
                self.assertEqual(report["swaps"][0]["other"], "BL")
            else:
                self.assertEqual(
                    [s["errors"][0]["excess"] for s in report["swaps"]], [50, 50]
                )

    def test_constructor_and_manual_insert(self):
        p, times, data = dataset("city")
        plan = greedy(p)
        self.assertEqual(score(p, plan).meters, 49675)
        report = inspect_plan("city", plan, "D11")
        valid = [r for r in report["moves"] if "errors" not in r]
        self.assertGreaterEqual(len(valid), 3)
        self.assertEqual([r["vnd"] for r in valid], sorted(r["vnd"] for r in valid))
        for r in valid:
            after = score(p, r["plan"])
            self.assertTrue(after.valid)
            self.assertEqual(after.total_vnd, r["vnd"])
            self.assertEqual(r["plan"][r["vehicle"]][r["index"]], "D11")
        first = plan["X1"][0]
        self.assertEqual(
            report["rows"]["X1"]["arrival"][first], 28800 + times["K", first]
        )

    def test_closed_and_opened_vehicle(self):
        for edge, fixed, initial, expected in [
            (25, 100, {"1": ["a"], "2": ["b"]}, 145),
            (50, 20, {"1": ["a", "b"], "2": []}, 80),
        ]:
            m = {
                (a, b): 0 if a == b else 10 if "K" in (a, b) else edge
                for a in "Kab"
                for b in "Kab"
            }
            p = Problem(
                "K",
                {k: Order(k, 1, 1) for k in "ab"},
                {v: Vehicle(2, 2, True, fixed, 1000) for v in "12"},
                m,
            )
            steps = improve(p, initial)
            self.assertGreater(steps[3]["vnd"], expected)
            self.assertEqual(steps[4]["vnd"], expected)

    def test_every_city_leg_has_geometry(self):
        paths = json.loads((ASSETS / "paths.json").read_text())
        pts = dataset("city")[2]["points"]
        self.assertEqual(len(paths), 342)
        for a in pts:
            for b in pts:
                if a == b:
                    continue
                coords = paths[a + "/" + b]
                self.assertGreaterEqual(len(coords), 2)
                for point, key in [(coords[0], a), (coords[-1], b)]:
                    self.assertLess(
                        max(abs(x - y) for x, y in zip(point, pts[key])), 0.001
                    )

    def test_save_rejects_invalid_and_replays(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            payload = dict(
                case="fork",
                before={"X": ["AL", "AR"], "Y": ["BL", "BR"]},
                plan={"X": ["AL", "BL"], "Y": ["AR", "BR"]},
                method="ward",
                reason="test",
            )
            record = save(payload, path)
            self.assertEqual((record["delta_m"], record["delta_vnd"]), (-16000, -80000))
            self.assertEqual(json.loads(next(path.iterdir()).read_text()), record)
            with self.assertRaises(ValueError):
                save({**payload, "case": "shift"}, path)
            self.assertEqual(len(list(path.iterdir())), 1)

    def test_blind_source_and_single_vote(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            t = blind(path)
            self.assertNotIn("methods", t)
            self.assertEqual(len(t["plans"]), 2)
            for plan in t["plans"]:
                self.assertNotIn("errors", evaluate("city", plan))
            answer = dict(
                id=t["id"], role="simulation", choice="unknown", reason="data"
            )
            with self.assertRaises(ValueError):
                vote({**answer, "role": "bot"}, path)
            self.assertEqual(len(set(vote(answer, path)["methods"])), 2)
            with self.assertRaises(ValueError):
                vote(answer, path)

    @unittest.skipUnless(importlib.util.find_spec("ortools"), "optional OR-Tools")
    def test_routing_and_cp(self):
        from experiments.r3_fleet import JOBS, cp_minimum

        self.assertEqual(cp_minimum("SML", JOBS), 2)
        self.assertIsNone(cp_minimum("SM", JOBS))
        for name, expected in [("fork", 620000), ("shift", 636000)]:
            p = problem(name)
            self.assertEqual(score(p, routing(p)).meters, expected)


class ResearchTests(unittest.TestCase):
    def test_pareto_frontier_and_shortage(self):
        full = list(assignments("SML"))
        self.assertEqual(len(full), 176)
        self.assertEqual(
            [(r["price"], r["splits"]) for r in curve(full)],
            [(558, 2), (575, 1), (579, 0)],
        )
        self.assertTrue(all(len(row["missed"]) == 1 for row in assignments("SM")))
        self.assertEqual(threshold(), [[49, 48], [50, 50], [51, 52]])

    def test_constructor_ablations(self):
        p = problem("city")
        for method in ("cluster", "greedy", "detour"):
            self.assertTrue(score(p, construct(p, method)).valid)
        for omit in ("random", "trip", "border", "worst", "cheap", "regret"):
            result = search(p, steps=8, omit=omit)
            self.assertNotIn(omit, result["counts"])
            self.assertEqual(score(p, result["plan"]).total_vnd, result["cost"])
            self.assertLessEqual(result["cost"], result["milestones"][0][1])

    def test_city_certificate_and_saved_winners(self):
        record = json.loads(
            (ROOT / "docs/experiments/evidence/certificate.json").read_text()
        )
        p, _, case = dataset("city")
        best = score(p, record["plan"])
        self.assertTrue(best.valid)
        self.assertEqual((best.total_vnd, best.meters), (481400, 36280))
        self.assertLess(best.total_vnd, record["four_truck_lower_vnd"])
        self.assertEqual(case["plans"]["pyvrp"][0]["vnd"], best.total_vnd)

    def test_archived_benchmarks(self):
        data = json.loads(
            (ROOT / "docs/experiments/evidence/benchmark.json").read_text()
        )
        for runs in data.values():
            p = problem("city")
            for rec in [
                runs["alns"],
                *(runs["benchmark"]["city"][k] for k in ("greedy", "ortools", "pyvrp")),
            ]:
                self.assertEqual(score(p, rec["plan"]).total_vnd, rec["cost"])
            self.assertEqual(runs["benchmark"]["4"]["pyvrp"]["cost"], 784)
            self.assertEqual(runs["benchmark"]["5"]["pyvrp"]["cost"], 661)

    def test_demand_increase_and_bridge(self):
        peak = disruption("peak")
        self.assertTrue(all(r["vehicles"] == 4 for r in peak["results"].values()))
        bridge = disruption("bridge")["results"]
        self.assertGreater(bridge["local"]["cost"], bridge["global"]["cost"])
        self.assertLess(
            bridge["local"]["median_overtime_s"], bridge["global"]["median_overtime_s"]
        )
