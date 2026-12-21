"""B0 benchmark: instance files and an independent plan validator.

Standard library only, so a fresh clone can score plans. An instance holds the
orders, fleet, prices, directed meter and second matrices, service time per
stop, shift limit and a fixed starting plan. A plan is a list of
[vehicle_type, [0, order, ..., 0]] trips. The validator never trusts the code
that produced the plan; it recomputes every load, shift and cost.
"""

import json
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "cases" / "b0"
SPLITS = ("dev", "val", "test")


class Invalid(ValueError):
    """A plan that breaks a hard rule. code names the rule."""

    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code


def load(path):
    return json.loads(Path(path).read_text(encoding="utf8"))


def instances(split):
    if split not in SPLITS:
        raise ValueError(split)
    return [load(p) for p in sorted((CASES / split).glob("*.json"))]


def rule_sha256(path):
    """Hash Python source with LF line endings on every checkout."""
    return sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def digest(instance):
    """Hash of everything that defines the problem, not the starting plan."""
    keys = ("orders", "types", "counts", "meters", "seconds", "service", "shift")
    return sha256(
        json.dumps([instance[k] for k in keys], separators=(",", ":")).encode()
    ).hexdigest()


def check(instance, routes):
    """Score a plan or raise Invalid. Returns totals and one row per trip."""
    orders, types = instance["orders"], instance["types"]
    meters, seconds = instance["meters"], instance["seconds"]
    service, shift = instance["service"], instance["shift"]
    n = len(orders) - 1
    left = list(instance["counts"])
    seen = set()
    trips = []
    for trip in routes:
        if len(trip) != 2:
            raise Invalid("bad_trip", repr(trip)[:80])
        kind, path = trip
        if not isinstance(kind, int) or not 0 <= kind < len(types):
            raise Invalid("bad_vehicle", repr(kind))
        left[kind] -= 1
        if left[kind] < 0:
            raise Invalid("fleet_exceeded", f"type {kind}")
        if (
            not isinstance(path, list)
            or len(path) < 3
            or path[0] != 0
            or path[-1] != 0
            or not all(isinstance(x, int) for x in path)
        ):
            raise Invalid("bad_trip", repr(path)[:80])
        stops = path[1:-1]
        for x in stops:
            if not 1 <= x <= n:
                raise Invalid("unknown_order", str(x))
            if x in seen:
                raise Invalid("duplicate_order", str(x))
            seen.add(x)
        t = types[kind]
        kg = sum(orders[x][0] for x in stops)
        liters = sum(orders[x][1] for x in stops)
        if kg > t["kg"]:
            raise Invalid("overload_kg", f"{kg} > {t['kg']}")
        if liters > t["liters"]:
            raise Invalid("overload_liters", f"{liters} > {t['liters']}")
        m = sum(meters[a][b] for a, b in pairwise(path))
        drive = sum(seconds[a][b] for a, b in pairwise(path))
        busy = drive + service * len(stops)
        if busy > shift:
            raise Invalid("shift_exceeded", f"{busy} > {shift} s")
        trips.append(
            dict(kind=kind, stops=len(stops), kg=kg, liters=liters, meters=m,
                 shift=busy, vnd=t["fixed"] + m * t["rate"])
        )
    missing = n - len(seen)
    if missing:
        first = min(set(range(1, n + 1)) - seen)
        raise Invalid("missing_order", f"{missing} missing, first {first}")
    return dict(
        vnd=sum(t["vnd"] for t in trips),
        meters=sum(t["meters"] for t in trips),
        used=len(trips),
        longest=max(t["shift"] for t in trips),
        trips=trips,
    )


def plan_hash(routes):
    return sha256(json.dumps(routes, separators=(",", ":")).encode()).hexdigest()[:16]
