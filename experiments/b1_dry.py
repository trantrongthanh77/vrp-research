"""B1 dry run: candidate insertion rules through the frozen B0 harness.

No language model is called. The candidates in experiments/b1_candidates were
written in one batch by Claude (Opus 5.5) as a stand-in for a model, before
any of them was scored, and are all kept in the denominator. Protocol:

1. Score every candidate on dev in the isolated runner.
2. Keep the three best on dev (mean saving, then improved cases, then name)
   and the baseline, score them on val, and freeze the best on val. Ties go to
   the baseline, then to the better dev score.
3. Score the frozen rule and the baseline once on the sealed test split.
4. Equal-time solver arm: for every starting plan, give PyVRP the time the
   frozen rule used, as extra iterations from the same seed.
5. Transfer: apply the frozen rule and the baseline to the 40 short-budget
   500-order plans from R12 seeds (2 and 5 seconds, mixed fleet, no shift).

    python -m experiments.b1_dry          # about 1 minute; needs pyvrp for steps 4 and 5
    python -m experiments.b1_dry --width  # beam-width diagnostic for the baseline only
"""

import csv
import json
import statistics
import time
from hashlib import sha256
from pathlib import Path

from experiments import b0 as loop
from vrp import b0

HERE = Path(__file__).with_name("b1_candidates")
OUT = b0.ROOT / "runs" / "b1"
DOCS = b0.ROOT / "docs" / "experiments"
BASE = "cheapest"
NOTE = "B1 dry run: rules written by Claude Opus 5.5 as a stand-in for a model"


def candidates():
    return sorted(p.stem for p in HERE.glob("*.py"))


def score(name, split, final=False):
    if split == "test" and not final:
        raise SystemExit("test split is sealed")
    rows = loop.evaluate(HERE / f"{name}.py", split)
    total = loop.summary(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "attempts.jsonl").open("a", encoding="utf8") as f:
        f.write(json.dumps(dict(
            time=time.strftime("%Y-%m-%dT%H:%M:%S"), rule=name, split=split,
            rule_sha256=sha256((HERE / f"{name}.py").read_bytes()).hexdigest(),
            note=NOTE, summary=total, rows=rows)) + "\n")
    return total, rows


def key(total, name):
    return (-total["mean_saved_pct"], -total["improved"], name)


def rule_seconds(inst, start, rank, repeat=5):
    times = []
    for _ in range(repeat):
        t = time.perf_counter()
        res = loop.eliminate(inst, start, rank)
        times.append(time.perf_counter() - t)
    return statistics.median(times), res


def solver_arm(frozen):
    """Per starting plan: frozen rule vs PyVRP given the same extra time."""
    from experiments import b0_package as pkg

    rank = loop.load_rule(HERE / f"{frozen}.py")
    base = loop.load_rule(HERE / f"{BASE}.py")
    rows = []
    for split in b0.SPLITS:
        for inst in b0.instances(split):
            # Seconds per extra iteration, from 100 to 400 iterations.
            t0 = time.perf_counter()
            pkg.start_plan(inst, "t", 100)
            t1 = time.perf_counter()
            pkg.start_plan(inst, "t", 400)
            per_iter = max(1e-6, (time.perf_counter() - t1 - (t1 - t0)) / 300)
            for st in inst["starts"]:
                start = b0.check(inst, st["routes"])["vnd"]
                secs, res = rule_seconds(inst, st["routes"], rank)
                ours = b0.check(inst, res["routes"])["vnd"]
                cheap = b0.check(inst, loop.eliminate(inst, st["routes"], base)["routes"])["vnd"]
                extra = max(1, round(secs / per_iter))
                more = pkg.start_plan(inst, "more", st["iterations"] + extra)["vnd"]
                ten = pkg.start_plan(inst, "ten", st["iterations"] + 10 * extra)["vnd"]
                rows.append(dict(
                    case=f"{inst['id']}/{st['label']}", split=split, start_vnd=start,
                    rule_ms=round(1000 * secs, 2), extra_iterations=extra,
                    rule_pct=pct(start, ours), baseline_pct=pct(start, cheap),
                    solver_same_time_pct=pct(start, more),
                    solver_10x_time_pct=pct(start, ten),
                ))
    return rows


def pct(a, b):
    return round(100 * (a - b) / a, 4)


def transfer(frozen):
    """Apply rules to the 2 and 5 second R12-seeds plans on 500 orders."""
    from experiments import r11, r12_seeds

    rules = {n: loop.load_rule(HERE / f"{n}.py") for n in {frozen, BASE}}
    rows = []
    for name in ("S4", "S5"):
        _, m, s, _ = r11.load(name)
        inst = dict(orders=r11.demands(), types=r11.TYPES, counts=r11.FLEETS["mixed"],
                    meters=m.tolist(), seconds=s.tolist(), service=0, shift=10**9)
        for budget in (2, 5):
            for seed in r12_seeds.SEEDS:
                raw = json.loads((r12_seeds.OUT / (r12_seeds.key(name, "mixed", budget, seed) + ".json")).read_text())
                routes = [[k, p] for k, p in raw["routes"]]
                start = b0.check(inst, routes)["vnd"]
                row = dict(name=name, budget=budget, seed=seed, start_vnd=start)
                for n, rank in sorted(rules.items()):
                    t = time.perf_counter()
                    res = loop.eliminate(inst, routes, rank)
                    row[f"{n}_pct"] = pct(start, b0.check(inst, res["routes"])["vnd"])
                    row[f"{n}_s"] = round(time.perf_counter() - t, 3)
                rows.append(row)
    return rows


def width_sweep():
    """Baseline rule with beam widths 1 to 200 on all 45 starting plans."""
    rank = loop.load_rule(HERE / f"{BASE}.py")
    rows = []
    for width in (1, 4, 12, 48, 200):
        gains, t = [], time.perf_counter()
        for split in b0.SPLITS:
            for inst, st in loop.cases(split):
                a = b0.check(inst, st["routes"])["vnd"]
                b = b0.check(inst, loop.eliminate(inst, st["routes"], rank, width)["routes"])["vnd"]
                gains.append(pct(a, b))
        rows.append(dict(width=width, cases=len(gains), improved=sum(g > 0 for g in gains),
                         mean_saved_pct=round(statistics.fmean(gains), 4),
                         seconds=round(time.perf_counter() - t, 2)))
    return rows


def write(name, rows):
    with (DOCS / name).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


def main():
    import sys

    if "--width" in sys.argv:  # diagnostic only; does not touch the test split
        write("B1-dry-width.csv", width_sweep())
        return
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "attempts.jsonl").unlink(missing_ok=True)
    table = []
    dev = {}
    for name in candidates():
        total, _ = score(name, "dev")
        dev[name] = total
        table.append(dict(rule=name, split="dev", **total))
        print("dev", name, total, flush=True)
    top = sorted(dev, key=lambda n: key(dev[n], n))[:3]
    shortlist = sorted(set(top) | {BASE})
    val = {}
    for name in shortlist:
        total, _ = score(name, "val")
        val[name] = total
        table.append(dict(rule=name, split="val", **total))
        print("val", name, total, flush=True)
    frozen = min(
        shortlist,
        key=lambda n: (-val[n]["mean_saved_pct"], n != BASE, key(dev[n], n)),
    )
    sha = sha256((HERE / f"{frozen}.py").read_bytes()).hexdigest()
    (OUT / "frozen.json").write_text(json.dumps(dict(rule=frozen, sha256=sha, top=top)))
    print("frozen", frozen, flush=True)
    for name in sorted({frozen, BASE}):
        total, _ = score(name, "test", final=True)
        table.append(dict(rule=name, split="test", **total))
        print("test", name, total, flush=True)
    write("B1-dry.csv", table)
    write("B1-dry-solver.csv", solver_arm(frozen))
    write("B1-dry-transfer.csv", transfer(frozen))
    print(json.dumps(dict(frozen=frozen, top=top)))


if __name__ == "__main__":
    main()
