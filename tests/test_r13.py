import unittest

from experiments import r13

# Directed seconds: depot 0, stops 1 and 2.
LEGS = {(0, 1): 600, (1, 2): 300, (2, 0): 900, (0, 2): 700, (2, 1): 400, (1, 0): 500}


def legs(a, b):
    return LEGS[a, b]


class TimelineTests(unittest.TestCase):
    def test_zero_windows_add_service_to_driving(self):
        t = r13.timeline([0, 1, 2, 0], legs, 600)
        self.assertEqual((t["drive"], t["service"], t["wait"]), (1800, 1200, 0))
        self.assertEqual(t["shift"], 3000)
        self.assertEqual(t["arrivals"], [600, 1500])

    def test_early_arrival_waits_for_window(self):
        t = r13.timeline([0, 1, 2, 0], legs, 600, windows={1: (1000, 2000)})
        self.assertEqual(t["wait"], 400)
        self.assertEqual(t["arrivals"], [600, 1900])
        self.assertEqual(t["shift"], 3400)
        self.assertFalse(t["late"])

    def test_service_may_start_at_closing_time(self):
        self.assertFalse(r13.timeline([0, 1, 0], legs, 600, windows={1: (0, 600)})["late"])
        late = r13.timeline([0, 1, 0], legs, 600, windows={1: (0, 599)})["late"]
        self.assertEqual(late, [(1, 1)])

    def test_late_return_to_depot_is_overtime(self):
        t = r13.timeline([0, 1, 2, 0], legs, 600, limit=2999)
        self.assertEqual(t["overtime"], 1)
        self.assertEqual(r13.timeline([0, 1, 2, 0], legs, 600, limit=3000)["overtime"], 0)

    def test_direction_matters(self):
        self.assertNotEqual(
            r13.timeline([0, 1, 2, 0], legs, 0)["drive"],
            r13.timeline([0, 2, 1, 0], legs, 0)["drive"],
        )

    def test_rejects_open_trip(self):
        with self.assertRaises(ValueError):
            r13.timeline([0, 1, 2], legs, 0)


class SummaryTests(unittest.TestCase):
    def truck(self, i, seconds, stops):
        return dict(id=i, seconds=seconds, route=[0, *range(1, stops + 1), 0])

    def test_percentile_matches_linear_rank(self):
        self.assertEqual(r13.percentile([1, 2, 3, 4], 50), 2.5)
        self.assertAlmostEqual(r13.percentile(range(1, 21), 95), 19.05)

    def test_counts_overtime_and_newly_overlong(self):
        before = [self.truck(1, 7 * 3600, 6), self.truck(2, 9 * 3600, 1)]
        after = [self.truck(1, 7 * 3600, 7), self.truck(2, 9 * 3600, 1)]
        row = r13.summarize(after, 10, 8, before)
        self.assertEqual((row["over"], row["newly_over"]), (2, 1))
        self.assertAlmostEqual(row["overtime_h"], round((1 / 6) + (1 + 1 / 6), 2))
        self.assertEqual(r13.summarize(before, 10, 8)["over"], 1)

    def test_replay_rejects_mismatched_receiver(self):
        trucks = [
            dict(id=1, kind=0, kg=1, liters=1, meters=1, seconds=1, vnd=1, route=[0, 1, 0]),
            dict(id=2, kind=0, kg=1, liters=1, meters=1, seconds=1, vnd=1, route=[0, 2, 0]),
        ]
        after = dict(trucks[1], route=[0, 2, 1, 0], seconds=2)
        step = dict(removed=trucks[0], before=[trucks[1]], after=[after])
        self.assertEqual(r13.apply_r12(trucks, [step])[0]["route"], [0, 2, 1, 0])
        bad = dict(step, before=[dict(trucks[1], seconds=5)])
        with self.assertRaises(ValueError):
            r13.apply_r12(trucks, [bad])


class PublishedTests(unittest.TestCase):
    """Replays the published R11 and R12 reports; needs only the repository."""

    @classmethod
    def setUpClass(cls):
        cls.summary, cls.vehicles, cls.moves = r13.compute()

    def test_all_plans_and_settings(self):
        self.assertEqual(len(self.summary), 16 * 2 * len(r13.SETTINGS))
        self.assertEqual(len(self.moves), 39)

    def test_shift_equals_timeline_on_real_legs(self):
        archive = r13.embedded(r13.DOCS / "R11.html", "const archive=")
        plans = r13.r11_plans()
        truck = plans["S5-mixed-py42"][0]
        table = archive["S5"]["legs"]

        def real(a, b):
            return table[f"{a},{b}"][2]

        t = r13.timeline(truck["route"], real, 600)
        self.assertEqual(t["shift"], r13.shift(truck, 10))

    def test_r12_adds_no_overlong_vehicle_with_ten_hour_shifts(self):
        for row in self.summary:
            if row["plan"] == "R12" and row["shift_h"] == 10:
                self.assertEqual(row["newly_over"], 0, row)


if __name__ == "__main__":
    unittest.main()
