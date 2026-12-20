"""R12 seed check: is the route-elimination gain larger than run-to-run noise?

Reruns the R11 PyVRP setup with ten seeds per scenario and fleet, applies the
unchanged R12 step to every plan, and compares the paired saving with the
spread between seeds. Extra arms on the mixed fleet give the solver 2, 5, 10
and 40 seconds: shorter budgets stand in for a slower machine, and 40 seconds
asks whether doubling solver time alone matches R12. Needs
runs/r10/S4/500.npz and runs/r10/S5/500.npz, pyvrp and numpy.

    python -m experiments.r12_seeds            # 120 runs, about 12 minutes on 3 workers
    python -m experiments.r12_seeds --report   # rebuild CSV and summary from runs/r12-seeds
"""

import argparse
import csv
import json
import random
import statistics
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter

from experiments import r11, r12

OUT = r11.OUT.parent / "r12-seeds"
DOCS = r12.DOCS
SEEDS = tuple(range(42, 52))
ARMS = [(name, fleet, 20) for name in ("S4", "S5") for fleet in r11.FLEETS]
ARMS += [(name, "mixed", b) for b in (2, 5, 10, 40) for name in ("S4", "S5")]
WORKERS = 3


def key(name, fleet, budget, seed):
    return f"{name}-{fleet}-{budget}s-py{seed}"


def run(task):
    name, fleet, budget, seed = task
    p, m, s, _ = r11.load(name)
    jobs, counts = r11.demands(), r11.FLEETS[fleet]
    history = []
    start = perf_counter()

    def observe(cost):
        if cost < 10**13 and (not history or history[-1][1] > cost):
            history.append((perf_counter() - start, int(cost)))

    old = r11.LIMIT
    r11.LIMIT = budget  # solve_py reads the module budget
    try:
        trips, cost = r11.solve_py(p, m, jobs, counts, start, observe, seed)
    finally:
        r11.LIMIT = old
    wall = perf_counter() - start
    if not trips:
        row = dict(name=name, fleet=fleet, budget=budget, seed=seed, valid=False)
    else:
        if sum(t["vnd"] for t in r11.replay(trips, jobs, counts, m, s)) != cost:
            raise ValueError("Cost differs")
        t0 = perf_counter()
        result = r12.improve(trips, jobs, counts, m, s)
        extra = perf_counter() - t0
        # improve() replays the final fleet through r11.replay, which checks
        # coverage, duplicates, fleet size and both loads independently.
        a, b = result["before"], result["after"]
        row = dict(
            name=name,
            fleet=fleet,
            budget=budget,
            seed=seed,
            valid=True,
            wall_s=round(wall, 2),
            used=a["used"],
            remaining=b["used"],
            before_vnd=a["vnd"],
            after_vnd=b["vnd"],
            saved=a["vnd"] - b["vnd"],
            saved_pct=round(100 * (a["vnd"] - b["vnd"]) / a["vnd"], 3),
            steps=len(result["steps"]),
            extra_s=round(extra, 4),
            digest=r11.digest(p, m, s, jobs, counts),
            routes=trips,
        )
    (OUT / (key(*task) + ".json")).write_text(json.dumps(row))
    return row


def bootstrap(values, rounds=10_000, seed=0):
    """95% percentile interval of the mean, with a fixed resampling seed."""
    rng = random.Random(seed)
    means = sorted(
        statistics.fmean(rng.choices(values, k=len(values))) for _ in range(rounds)
    )
    return means[int(0.025 * rounds)], means[int(0.975 * rounds) - 1]


def best_of_two(costs):
    """Expected best cost when two seeds are run and the cheaper is kept."""
    pairs = [min(a, b) for i, a in enumerate(costs) for b in costs[i + 1 :]]
    return statistics.fmean(pairs)


def summarize(rows):
    out = []
    for name, fleet, budget in ARMS:
        group = [
            r
            for r in rows
            if (r["name"], r["fleet"], r["budget"]) == (name, fleet, budget)
        ]
        ok = [r for r in group if r["valid"]]
        if not ok:
            continue
        before = [r["before_vnd"] for r in ok]
        after = [r["after_vnd"] for r in ok]
        gain = [r["saved_pct"] for r in ok]
        mean = statistics.fmean(before)
        lo, hi = bootstrap(gain)
        out.append(
            dict(
                name=name,
                fleet=fleet,
                budget=budget,
                runs=len(group),
                valid=len(ok),
                improved=sum(r["saved"] > 0 for r in ok),
                before_mean=round(mean),
                before_sd_pct=round(100 * statistics.stdev(before) / mean, 3),
                before_range_pct=round(100 * (max(before) - min(before)) / mean, 3),
                after_mean=round(statistics.fmean(after)),
                gain_mean_pct=round(statistics.fmean(gain), 3),
                gain_median_pct=round(statistics.median(gain), 3),
                gain_ci_low=round(lo, 3),
                gain_ci_high=round(hi, 3),
                gain_min_pct=min(gain),
                gain_max_pct=max(gain),
                best_of_two_pct=round(100 * (mean - best_of_two(before)) / mean, 3),
                extra_s_max=max(r["extra_s"] for r in ok),
            )
        )
    return out


def time_check(rows):
    """Per seed and scenario: 20 s + R12 against 40 s of solver time alone."""
    by = {(r["name"], r["fleet"], r["budget"], r["seed"]): r for r in rows if r["valid"]}
    out = []
    for name in ("S4", "S5"):
        for seed in SEEDS:
            a, b = by.get((name, "mixed", 20, seed)), by.get((name, "mixed", 40, seed))
            if a and b:
                out.append(
                    dict(
                        name=name,
                        seed=seed,
                        r12_20s=a["after_vnd"],
                        solver_40s=b["before_vnd"],
                        r12_40s=b["after_vnd"],
                        diff_pct=round(
                            100 * (b["before_vnd"] - a["after_vnd"]) / b["before_vnd"], 3
                        ),
                    )
                )
    return out


def write(rows):
    fields = [k for k in rows[0] if k not in ("routes", "digest")]
    rows = sorted(rows, key=lambda r: (r["name"], r["fleet"], r["budget"], r["seed"]))
    with (DOCS / "R12-seeds.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    summary = summarize(rows)
    with (DOCS / "R12-seeds-summary.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=summary[0])
        w.writeheader()
        w.writerows(summary)
    paired = time_check(rows)
    if paired:
        with (DOCS / "R12-seeds-time.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=paired[0])
            w.writeheader()
            w.writerows(paired)
    for s in summary:
        print(s)
    return summary, paired


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tasks = [(n, f, b, s) for n, f, b in ARMS for s in SEEDS]
    if not args.report:
        todo = [t for t in tasks if not (OUT / (key(*t) + ".json")).exists()]
        with ProcessPoolExecutor(WORKERS) as pool:
            for row in pool.map(run, todo):
                print(
                    {k: row.get(k) for k in ("name", "fleet", "budget", "seed", "saved_pct")},
                    flush=True,
                )
    rows = [json.loads((OUT / (key(*t) + ".json")).read_text()) for t in tasks]
    write(rows)


if __name__ == "__main__":
    main()
