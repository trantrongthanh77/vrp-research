"""R13: shift feasibility audit of the published R11 plans and their R12 outputs.

Runs from a fresh clone with the standard library only. It reads the per-vehicle
routes and directed OSRM seconds already published in docs/experiments
(R11-trucks.csv, R11.html, R12.html, R12.csv), so it needs neither runs/ nor a
routing server. Driving time includes the return leg to the depot.
"""

import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "experiments"
SERVICE_MIN = (5, 10, 15)
SHIFT_H = (8, 10)
SETTINGS = [(s, h) for s in SERVICE_MIN for h in SHIFT_H]


def embedded(file, prefix):
    """Decode the JSON object that a report page embeds right after prefix."""
    page = file.read_text(encoding="utf8")
    start = page.index(prefix) + len(prefix)
    return json.JSONDecoder().raw_decode(page[start:])[0]


def percentile(values, q):
    """Linear interpolation between closest ranks, as numpy's default."""
    xs = sorted(values)
    if not xs:
        raise ValueError("No values")
    pos = (len(xs) - 1) * q / 100
    lo, hi = math.floor(pos), math.ceil(pos)
    return xs[lo] + (xs[hi] - xs[lo]) * (pos - lo)


def timeline(route, legs, service, windows=None, start=0, limit=None):
    """Schedule one closed trip and report driving, service, waiting and overtime.

    legs(a, b) returns directed seconds. windows maps a stop to (open, close) in
    seconds from shift start; service may begin at close exactly, but not later.
    The vehicle waits when it arrives before open. Overtime counts only time
    beyond limit at the return to the depot.
    """
    if len(route) < 3 or route[0] != 0 or route[-1] != 0:
        raise ValueError("Bad trip")
    windows = windows or {}
    clock = start
    drive = wait = 0
    late = []
    arrivals = []
    for a, b in zip(route, route[1:]):
        step = legs(a, b)
        if step < 0:
            raise ValueError("Negative leg")
        drive += step
        clock += step
        if b == 0:
            break
        arrivals.append(clock)
        opens, closes = windows.get(b, (-math.inf, math.inf))
        if clock < opens:
            wait += opens - clock
            clock = opens
        elif clock > closes:
            late.append((b, clock - closes))
        clock += service
    stops = len(route) - 2
    shift = clock - start
    return dict(
        drive=drive,
        service=stops * service,
        wait=wait,
        shift=shift,
        end=clock,
        overtime=max(0, shift - limit) if limit is not None else 0,
        late=late,
        arrivals=arrivals,
    )


def r11_plans():
    """Vehicles of the 16 ranked R11 runs, keyed by scenario-fleet-config."""
    plans = {}
    with (DOCS / "R11-trucks.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            fleet, cfg = row["config"].split("-")
            if cfg == "merge":  # post-hoc R11 merge, outside the ranked table
                continue
            route = list(map(int, row["sequence"].split()))
            truck = dict(
                id=int(row["vehicle"]),
                kind=int(row["kind"]),
                kg=int(row["kg"]),
                liters=int(row["liters"]),
                meters=int(row["meters"]),
                seconds=int(row["seconds"]),
                vnd=int(row["vnd"]),
                route=route,
            )
            plans.setdefault(f"{row['scenario']}-{fleet}-{cfg}", []).append(truck)
    for trucks in plans.values():
        if [t["id"] for t in trucks] != list(range(1, len(trucks) + 1)):
            raise ValueError("Vehicle IDs out of order")
    return plans


def check_r11(plans, archive):
    """Re-add every R11 leg from the separately embedded R11 leg table."""
    for key, trucks in plans.items():
        legs = archive[key.split("-")[0]]["legs"]
        for t in trucks:
            pairs = list(zip(t["route"], t["route"][1:]))
            meters = sum(legs[f"{a},{b}"][1] for a, b in pairs)
            seconds = sum(legs[f"{a},{b}"][2] for a, b in pairs)
            if (meters, seconds) != (t["meters"], t["seconds"]):
                raise ValueError(f"{key} vehicle {t['id']} differs from legs")


def apply_r12(trucks, steps):
    """Replay published R12 steps on R11 vehicles, checking each receiver state."""
    state = {t["id"]: dict(t) for t in trucks}
    fields = ("kind", "kg", "liters", "meters", "seconds", "vnd", "route")
    for n, step in enumerate(steps, 1):
        gone = step["removed"]
        for item in [gone, *step["before"]]:
            if any(state[item["id"]][k] != item[k] for k in fields):
                raise ValueError(f"Step {n} does not match vehicle {item['id']}")
        del state[gone["id"]]
        for item in step["after"]:
            state[item["id"]] = {k: item[k] for k in ("id", *fields)}
    return [state[i] for i in sorted(state)]


def validate(trucks, jobs, types):
    seen = sorted(x for t in trucks for x in t["route"][1:-1])
    if seen != list(range(1, len(jobs))):
        raise ValueError("Duplicate or missing order")
    for t in trucks:
        cap = types[t["kind"]]
        load = [sum(jobs[x][k] for x in t["route"]) for k in (0, 1)]
        if load != [t["kg"], t["liters"]] or load[0] > cap["kg"] or load[1] > cap["liters"]:
            raise ValueError("Load mismatch or overload")


def shift(t, service_min):
    return t["seconds"] + (len(t["route"]) - 2) * service_min * 60


def summarize(trucks, service_min, hours, reference=None):
    limit = hours * 3600
    shifts = [shift(t, service_min) for t in trucks]
    over = [t for t, s in zip(trucks, shifts) if s > limit]
    row = dict(
        vehicles=len(trucks),
        drive_h=round(sum(t["seconds"] for t in trucks) / 3600, 2),
        service_h=round(sum(shift(t, service_min) - t["seconds"] for t in trucks) / 3600, 2),
        longest_h=round(max(shifts) / 3600, 3),
        p95_h=round(percentile(shifts, 95) / 3600, 3),
        over=len(over),
        over_pct=round(100 * len(over) / len(trucks), 1),
        overtime_h=round(sum(s - limit for s in shifts if s > limit) / 3600, 2),
    )
    if reference is not None:
        before = {t["id"]: shift(t, service_min) for t in reference}
        row["newly_over"] = sum(before[t["id"]] <= limit for t in over)
    return row


def compute():
    """Validate the published inputs and return summary, vehicle and move rows."""
    archive = embedded(DOCS / "R11.html", "const archive=")
    r12 = embedded(DOCS / "R12.html", "const {rows,points,jobs,types}=")
    jobs, types = r12["jobs"], r12["types"]
    with (DOCS / "R12.csv").open() as f:
        published = {f"{r['name']}-{r['fleet']}-{r['config']}": r for r in csv.DictReader(f)}
    plans = r11_plans()
    check_r11(plans, archive)
    summary, vehicles, moves = [], [], []
    for item in r12["rows"]:
        key = f"{item['name']}-{item['fleet']}-{item['config']}"
        before = plans[key]
        after = apply_r12(before, item["steps"])
        csv_row = published[key]
        for trucks, vnd, m in (
            (before, "before_vnd", "before_m"),
            (after, "after_vnd", "after_m"),
        ):
            validate(trucks, jobs, types)
            if (sum(t["vnd"] for t in trucks), sum(t["meters"] for t in trucks)) != (
                int(csv_row[vnd]),
                int(csv_row[m]),
            ):
                raise ValueError(f"{key} totals differ from R12.csv")
        base = dict(scenario=item["name"], fleet=item["fleet"], config=item["config"])
        changed = {r["id"] for s in item["steps"] for r in s["after"]}
        for plan, trucks in (("R11", before), ("R12", after)):
            cost = sum(t["vnd"] for t in trucks)
            for service_min, hours in SETTINGS:
                summary.append(
                    dict(
                        base,
                        plan=plan,
                        service_min=service_min,
                        shift_h=hours,
                        vnd=cost,
                        **summarize(
                            trucks, service_min, hours, before if plan == "R12" else None
                        ),
                    )
                )
            for t in trucks:
                vehicles.append(
                    dict(
                        base,
                        plan=plan,
                        vehicle=t["id"],
                        kind=t["kind"],
                        stops=len(t["route"]) - 2,
                        meters=t["meters"],
                        drive_s=t["seconds"],
                        **{f"shift{s}_s": shift(t, s) for s in SERVICE_MIN},
                        changed=plan == "R12" and t["id"] in changed,
                    )
                )
        for n, step in enumerate(item["steps"], 1):
            old = {r["id"]: r for r in step["before"]}
            for new in step["after"]:
                prev = old[new["id"]]
                row = dict(
                    base,
                    step=n,
                    saved_vnd=step["saved"],
                    removed=step["removed"]["id"],
                    receiver=new["id"],
                    stops_before=len(prev["route"]) - 2,
                    stops_after=len(new["route"]) - 2,
                    drive_before_s=prev["seconds"],
                    drive_after_s=new["seconds"],
                )
                for s, h in SETTINGS:
                    row[f"new_over_{s}m_{h}h"] = int(
                        shift(prev, s) <= h * 3600 < shift(new, s)
                    )
                moves.append(row)
    return summary, vehicles, moves


def build():
    summary, vehicles, moves = compute()
    for name, rows in (("R13.csv", summary), ("R13-trucks.csv", vehicles), ("R13-moves.csv", moves)):
        with (DOCS / name).open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
            w.writeheader()
            w.writerows(rows)
    return summary, vehicles, moves


if __name__ == "__main__":
    s, v, m = build()
    print(len(s), "summary rows,", len(v), "vehicle rows,", len(m), "receiver changes")
