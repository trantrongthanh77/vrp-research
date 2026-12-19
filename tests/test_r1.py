"""No map, Docker or network needed. Fake Table responses keep directions distinct."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from urllib.parse import parse_qs, urlsplit

from experiments.r1_hybrid import local_plan
from experiments.verify_r1 import check
from vrp.r1.suite import summary
from vrp.r1.__main__ import measure
from vrp.r1.compare import compare, parts, plan
from vrp.r1.osrm import Client, Table, decode, metric
from vrp.r1.sample import air, candidates, excluded, representatives, sample


GRAPH = dict(sha256="vn", image="osrm", profile="car", algorithm="mld")
POINTS = [(106.0, 10.0), (106.1, 10.0), (106.2, 10.0)]


def response(url):
    parsed = urlsplit(url)
    pts = [tuple(map(float, p.split(","))) for p in parsed.path.split("/")[-1].split(";")]
    args = parse_qs(parsed.query)
    src, dst = [[pts[int(i)] for i in args[key][0].split(";")]
                for key in ("sources", "destinations")]
    def waypoint(p):
        return {"location": list(p), "distance": 3.4}

    def cost(a, b):
        if a == b:
            return 0
        if a == POINTS[0] and b == POINTS[2]:
            return None
        return 100.5 if a < b else 250.1

    matrix = [[cost(a, b) for b in dst] for a in src]
    return json.dumps(dict(code="Ok", distances=matrix, durations=matrix,
                           sources=list(map(waypoint, src)), destinations=list(map(waypoint, dst)))).encode()


class TableTests(unittest.TestCase):
    def test_directed_tail_blocks_nulls_and_warm_cache(self):
        client = Client("http://test", GRAPH, 2, response)
        with TemporaryDirectory() as d:
            cache = Path(d)
            t = client.table(POINTS, cache)
            self.assertEqual(t.requests, 4)
            self.assertEqual(t.missing, 1)
            self.assertEqual(t.meters, [[0, 101, None], [250, 0, 101], [250, 250, 0]])
            self.assertEqual(t.seconds, t.meters)
            self.assertEqual(t.snaps[2], (*POINTS[2], 3.4))
            self.assertEqual(sum(p.stat().st_size for p in cache.iterdir()), t.cache_bytes)
            warm = client.table(POINTS, cache)
            self.assertEqual((warm.requests, warm.hits, warm.meters), (0, 4, t.meters))
            self.assertEqual(client.table(POINTS, cache, refresh=True).requests, 4)
            self.assertEqual(client.table(POINTS[::-1], cache).meters[0], [0, 250, 250])
            for key in GRAPH:
                new = Client("http://test", {**GRAPH, key: "new"}, 2, response)
                self.assertEqual(new.table(POINTS, cache).requests, 4)

    def test_one_point_tail_still_has_two_url_coordinates(self):
        c = Client("http://test", GRAPH, request=response)
        url = c.url(POINTS[:1], POINTS[:1])
        self.assertEqual(len(urlsplit(url).path.split("/")[-1].split(";")), 2)
        self.assertEqual(c.table(POINTS[:1]).meters, [[0]])

    def test_failed_request_not_cached(self):
        with TemporaryDirectory() as d:
            c = Client("http://test", GRAPH, request=lambda url: b'{"code":"NoTable"}')
            with self.assertRaises(ValueError):
                c.table(POINTS, Path(d))
            self.assertFalse(list(Path(d).iterdir()))

    def test_rectangles_and_malformed_data(self):
        c = Client("http://test", GRAPH, request=response)
        self.assertEqual(c.table(POINTS[:1], targets=POINTS).meters, [[0, 101, None]])
        raw = json.loads(response(c.url(POINTS, POINTS)))
        for bad in [{"distances": []}, {"durations": [[0]]*3}, {"sources": []},
                    {"distances": [[1]*3]*3}, {"fallback_speed_cells": [[1, 2]]}]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                decode(json.dumps({**raw, **bad}), POINTS, POINTS)
        raw["sources"][0]["distance"] = 200
        with self.assertRaises(ValueError):
            decode(json.dumps(raw), POINTS, POINTS)

    def test_invalid_metric(self):
        for value in [True, -1, float("inf"), float("nan"), "40"]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                metric(value)

    def test_reject_changed_snap_between_blocks(self):
        def changed(url):
            body = json.loads(response(url))
            if len(body["destinations"]) == 1 and len(body["sources"]) == 2:
                body["sources"][0]["distance"] = 50
            return json.dumps(body).encode()
        with self.assertRaisesRegex(ValueError, "across blocks"):
            Client("http://test", GRAPH, 2, changed).table(POINTS)


class ExperimentTests(unittest.TestCase):
    def test_sampling_reproducible(self):
        c = Client("http://test", GRAPH, request=response)
        for area in ("mixed", "urban", "dense", "spread"):
            a, _ = sample(c, area, 50, 42)
            self.assertEqual(len(set(a)), 51)
            self.assertEqual(a, sample(c, area, 50, 42)[0])
            self.assertNotEqual(a[1], next(candidates(area, 43)))

    def test_named_crossings_are_not_customer_sites(self):
        for name in ("Cầu Cần Thơ", "Đường cao tốc TP.HCM", "Phà An Phú",
                     "Hầm Sông Sài Gòn", "Nút Giao IC3 Nhánh C"):
            self.assertTrue(excluded(name))
        self.assertFalse(excluded("Nguyễn Trãi"))
        self.assertFalse(excluded(""))

    def test_labelling_keeps_depot_separate(self):
        pts = [(106.001, 10.001), (106.002, 10.001), (106.010, 10.010), (106.090, 10.010)]
        self.assertEqual(representatives(pts), [0, 2, 2, 3])
        self.assertEqual(air(pts[0], pts[0]), 0)
        self.assertEqual(air((0, 0), (1, 0)), 111195)

    def test_fixed_work_and_split(self):
        matrix = [[0, 100, 104], [105, 0, 2], [100, 9, 0]]
        trips = plan(matrix)
        self.assertEqual(trips, [[0, 1, 2, 0]])
        self.assertEqual(parts(matrix, trips), {"depot": 200, "internal": 2, "total": 202})

    def test_r0_replays_mixed_with_repeated_locations(self):
        c = Client("http://test", GRAPH, request=response)
        points, _ = sample(c, "mixed", 21, 42)
        data = compare(points, c.table(points))
        self.assertEqual((data["orders"], data["sites"], data["vehicles"]), (23, 21, 3))
        for arm in data["arms"].values():
            self.assertEqual([len(r)-2 for r in arm["routes"]], [10, 10, 1])
            for key in ("prediction_m", "decision_m"):
                self.assertEqual(arm[key]["depot"] + arm[key]["internal"], arm[key]["total"])
        self.assertEqual(data["arms"]["C"]["decision_m"]["total"], 0)
        self.assertEqual(data["arms"]["C"]["prediction_m"]["total"], 0)

    def test_every_arm_replays_on_road(self):
        points = [(106.0, 10.0), (106.001, 10.0), (106.002, 10.0)]
        matrix = [[0, 100, 104], [105, 0, 2], [100, 9, 0]]
        data = compare(points, Table(matrix, matrix, [], 1, 0, 0))
        for row in data["arms"].values():
            self.assertEqual(row["replayed_m"], parts(matrix, row["routes"]))
            self.assertEqual(row["decision_m"]["total"], row["replayed_m"]["total"] - 202)
            self.assertEqual(row["prediction_m"]["total"],
                             row["estimated_m"]["total"] - row["replayed_m"]["total"])

    def test_full_fake_measurement(self):
        def fake(url):
            if "/route/" in url:
                return b'{"code":"Ok","routes":[{"distance":101,"geometry":{"type":"LineString","coordinates":[]}}]}'
            return response(url)
        client = Client("http://test", GRAPH, request=fake)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            result = measure(client, root, "mixed", 50, 42, cache=root / "cache")
            self.assertEqual((result["orders"], result["sites"]), (55, 50))
            self.assertEqual(len(result["audit"]), 2)
            self.assertEqual(len(json.loads((root / "audit.geojson").read_text(encoding="utf-8"))["features"]), 2)
            result.update(server_peak_bytes=100, source_hash="test")
            self.assertEqual([r["arm"] for r in summary(result)], ["A", "B", "C"])

    def test_hybrid_all_candidates_recovers_full_plan(self):
        client = Client("http://test", GRAPH, request=response)
        points, _ = sample(client, "mixed", 50, 42)
        all_pairs = client.table(points).meters
        result = local_plan(client, points, 50)
        self.assertEqual(result["routes"], plan(all_pairs))
        partial = local_plan(client, points, 10)
        self.assertEqual(sorted(i for route in partial["routes"] for i in route[1:-1]),
                         list(range(1, 51)))
        self.assertLess(partial["cells"], len(points)**2)
        self.assertEqual(partial["estimated_m"], parts(all_pairs, partial["routes"])["total"])

    def test_offline_audit_recomputes_cost_and_rejects_tampering(self):
        t = Table([[0, 50, 100], [100, 0, 300], [200, 400, 0]],
                  [[0, 1, 2], [3, 0, 4], [5, 6, 0]], [], 0, 0, 0)
        parts_m, seconds, vnd = check([[0, 1, 2, 0]], t, 2)
        self.assertEqual((parts_m["total"], seconds, vnd), (550, 10, 102750))
        for broken in [[[0, 1, 1, 0]], [[0, 2, 0]], [[0, 1, 2]]]:
            with self.assertRaises(ValueError):
                check(broken, t, 2)

    def test_unreachable_pair_is_not_zero(self):
        with self.assertRaisesRegex(ValueError, "unreachable"):
            compare(POINTS, Table([[0, 1, None]], [], [], 1, 0, 0))
