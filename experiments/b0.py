"""B0 search loop, candidate runner and reproduction check.

The loop is R12's route elimination with two changes: receivers must keep the
shift limit, and the order in which insertions are explored comes from a
pluggable rule. A rule is a Python file that defines

    def rank(f: dict) -> float     # lower is explored first

where f describes one feasible insertion (see FEATURES). The rule only guides
the beam. The loop owns feasibility and the objective: it accepts a removal
only when the true cost falls, and every final plan is re-scored by the
independent validator in vrp.b0. Standard library only.

    python -m experiments.b0 check                       # reproduce reference scores
    python -m experiments.b0 score RULE.py --split dev   # run a rule in a subprocess
    python -m experiments.b0 reference                   # rewrite reference.json (maintainers)
"""

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from hashlib import sha256
from itertools import pairwise
from pathlib import Path

from vrp import b0

WIDTH = 12
BASELINE = Path(__file__).with_name("b0_candidates") / "cheapest.py"
ATTEMPTS = b0.ROOT / "runs" / "b0" / "attempts.jsonl"
TIMEOUT = 60  # seconds per instance for one rule
MEMORY = 2 << 30  # bytes, where the OS supports limits
FEATURES = {
    "cost": "₫ added to the receiver: extra meters × its rate",
    "delta_m": "extra meters for the receiver",
    "delta_s": "extra seconds for the receiver, driving plus service",
    "rate": "receiver ₫ per meter",
    "fixed": "receiver fixed cost",
    "kind": "receiver vehicle type index",
    "position": "1-based insertion position in the receiver trip",
    "stops": "receiver stops before the insertion",
    "kg_left": "receiver kg capacity left after the insertion",
    "liters_left": "receiver liter capacity left after the insertion",
    "shift_left": "receiver shift seconds left after the insertion",
    "kg_cap": "receiver kg capacity",
    "liters_cap": "receiver liter capacity",
    "shift_cap": "shift limit in seconds",
    "order_kg": "kg of the order being moved",
    "order_liters": "liters of the order being moved",
    "source_vnd": "cost of the trip being removed",
    "source_stops": "orders on the trip being removed",
}


class RuleError(RuntimeError):
    pass


def _score(rank, f):
    value = rank(f)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise RuleError(f"rank returned {type(value).__name__}")
    if not math.isfinite(value):
        raise RuleError("rank returned a non-finite value")
    return value


def eliminate(instance, start, rank, width=WIDTH):
    """Remove whole trips from the start plan while the true cost falls."""
    orders, types = instance["orders"], instance["types"]
    m, s = instance["meters"], instance["seconds"]
    service, shift = instance["service"], instance["shift"]
    routes = {i: (k, list(p)) for i, (k, p) in enumerate(start, 1)}

    def stat(kind, path):
        t = types[kind]
        meters = sum(m[a][b] for a, b in pairwise(path))
        return dict(
            kg=sum(orders[x][0] for x in path[1:-1]),
            liters=sum(orders[x][1] for x in path[1:-1]),
            busy=sum(s[a][b] for a, b in pairwise(path)) + service * (len(path) - 2),
            vnd=t["fixed"] + meters * t["rate"],
        )

    stats = {i: stat(*r) for i, r in routes.items()}
    calls = 0

    def candidate(i):
        nonlocal calls
        src = stats[i]
        free = {}
        for j, (kind, path) in routes.items():
            if j != i:
                t = types[kind]
                st = stats[j]
                free[j] = (t["kg"] - st["kg"], t["liters"] - st["liters"],
                           shift - st["busy"], path)
        todo = []
        for x in routes[i][1][1:-1]:
            w, v = orders[x]
            targets = [j for j, (a, b, _, _) in free.items() if a >= w and b >= v]
            if not targets:
                return None
            todo.append((len(targets), -max(w * 2, v), x, targets))
        beam = [(0, 0, (), {})]
        for _, _, x, targets in sorted(todo):
            w, v = orders[x]
            options = []
            for score, cost, ids, changes in beam:
                for j in targets:
                    kg, liters, slack, path = changes.get(j, free[j])
                    if kg < w or liters < v:
                        continue
                    kind = routes[j][0]
                    t = types[kind]
                    best = None
                    for k, (a, b) in enumerate(pairwise(path), 1):
                        ds = s[a][x] + s[x][b] - s[a][b] + service
                        if ds > slack:
                            continue
                        dm = m[a][x] + m[x][b] - m[a][b]
                        f = dict(
                            cost=dm * t["rate"], delta_m=dm, delta_s=ds,
                            rate=t["rate"], fixed=t["fixed"], kind=kind, position=k,
                            stops=len(path) - 2, kg_left=kg - w,
                            liters_left=liters - v, shift_left=slack - ds,
                            kg_cap=t["kg"], liters_cap=t["liters"], shift_cap=shift,
                            order_kg=w, order_liters=v, source_vnd=src["vnd"],
                            source_stops=len(routes[i][1]) - 2,
                        )
                        calls += 1
                        key = (_score(rank, f), f["cost"], k)
                        if best is None or key < best[0]:
                            best = (key, ds)
                    if best is None:
                        continue
                    (r, c, k), ds = best
                    options.append(
                        (score + r, cost + c, ids + (j,), changes, kg - w, liters - v,
                         slack - ds, path, k)
                    )
            if not options:
                return None
            beam = []
            for score, cost, ids, changes, kg, liters, slack, path, k in sorted(
                options, key=lambda o: o[:3]
            )[:width]:
                updated = changes.copy()
                updated[ids[-1]] = (kg, liters, slack, path[:k] + [x] + path[k:])
                beam.append((score, cost, ids, updated))
        # The rule chose which plans survive; the objective picks among them.
        _, cost, _, changes = min(beam, key=lambda e: (e[1], e[0], e[2]))
        saving = src["vnd"] - cost
        if saving > 0:
            return saving, {j: (routes[j][0], item[3]) for j, item in changes.items()}
        return None

    steps = []
    while True:
        best = None
        for i in routes:
            option = candidate(i)
            if option and (best is None or option[0] > best[1]):
                best = (i, *option)
        if best is None:
            break
        i, saving, changes = best
        old = sum(st["vnd"] for st in stats.values())
        del routes[i], stats[i]
        for j, r in changes.items():
            routes[j] = r
            stats[j] = stat(*r)
        new = sum(st["vnd"] for st in stats.values())
        if old - new != saving:
            raise RuntimeError("Insertion price differs from replay")
        steps.append(dict(removed=i, saved=saving, receivers=sorted(changes)))
    plan = [[k, p] for _, (k, p) in sorted(routes.items())]
    return dict(routes=plan, steps=steps, calls=calls)


def load_rule(path):
    spec = importlib.util.spec_from_file_location("b0_rule", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "rank", None)):
        raise RuleError("rule defines no rank(f)")
    return module.rank


def _limits():  # runs in the child before exec, POSIX only
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMORY, MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (TIMEOUT, TIMEOUT + 1))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))


def run_isolated(rule_path, instance, start, timeout=TIMEOUT):
    """Run one rule on one starting plan in a fresh interpreter. Never raises."""
    source = Path(rule_path).read_bytes()
    with tempfile.TemporaryDirectory(prefix="b0-") as tmp:
        rule = Path(tmp) / "rule.py"
        rule.write_bytes(source)
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT") if k in os.environ}
        env["PYTHONHASHSEED"] = "0"
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", str(Path(__file__).with_name("b0_sandbox.py")), str(rule)],
                input=json.dumps(dict(instance=instance, start=start)),
                capture_output=True, text=True,
                timeout=timeout, cwd=tmp, env=env,
                preexec_fn=_limits if os.name == "posix" else None,
            )
        except subprocess.TimeoutExpired:
            return dict(status="timeout", seconds=round(time.perf_counter() - t0, 3))
        seconds = round(time.perf_counter() - t0, 3)
    if proc.returncode:
        tail = (proc.stderr or "").strip().splitlines()[-1:] or [f"exit {proc.returncode}"]
        return dict(status="crash", seconds=seconds, error=tail[0][:200])
    try:
        out = json.loads(proc.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return dict(status="bad_output", seconds=seconds)
    if "error" in out:
        return dict(status="rule_error", seconds=seconds, error=str(out["error"])[:200])
    return dict(status="ok", seconds=seconds, routes=out.get("routes"),
                calls=out.get("calls"), steps=out.get("steps"))


def cases(split):
    """Every (instance, starting plan) pair of a split, in a fixed order."""
    for inst in b0.instances(split):
        for st in inst["starts"]:
            yield inst, st


def evaluate(rule_path, split, timeout=TIMEOUT):
    rows = []
    for inst, st in cases(split):
        start = b0.check(inst, st["routes"])["vnd"]
        res = run_isolated(rule_path, inst, st["routes"], timeout)
        row = dict(id=f"{inst['id']}/{st['label']}", family=inst["family"], start=st["label"],
                   start_vnd=start, status=res["status"], seconds=res["seconds"])
        if res["status"] == "ok":
            try:
                score = b0.check(inst, res["routes"])
            except b0.Invalid as e:
                row.update(status="invalid", error=e.code)
            else:
                if score["vnd"] > start:
                    row.update(status="worse")
                row.update(final_vnd=score["vnd"], used=score["used"],
                           start_used=len(st["routes"]),
                           saved_pct=round(100 * (start - score["vnd"]) / start, 4),
                           calls=res.get("calls"), plan=b0.plan_hash(res["routes"]))
        else:
            row["error"] = res.get("error")
        row.setdefault("saved_pct", 0.0)  # every failure stays in the denominator
        rows.append(row)
    return rows


def summary(rows):
    ok = [r for r in rows if r["status"] == "ok"]
    return dict(
        instances=len(rows),
        ok=len(ok),
        failed=len(rows) - len(ok),
        improved=sum(r.get("saved_pct", 0) > 0 for r in ok),
        mean_saved_pct=round(sum(r["saved_pct"] for r in rows) / len(rows), 4),
        seconds=round(sum(r["seconds"] for r in rows), 2),
    )


def reference():
    """Baseline scores for every starting plan, run in-process from a fresh clone."""
    rank = load_rule(BASELINE)
    out = {"width": WIDTH, "rule_sha256": sha256(BASELINE.read_bytes()).hexdigest(),
           "digests": {}, "cases": {}}
    for split in b0.SPLITS:
        for inst, st in cases(split):
            out["digests"][inst["id"]] = b0.digest(inst)
            res = eliminate(inst, st["routes"], rank)
            score = b0.check(inst, res["routes"])
            out["cases"][f"{inst['id']}/{st['label']}"] = dict(
                split=split, start_vnd=b0.check(inst, st["routes"])["vnd"],
                start_used=len(st["routes"]), baseline_vnd=score["vnd"],
                baseline_used=score["used"], baseline_plan=b0.plan_hash(res["routes"]),
                removed=[s["removed"] for s in res["steps"]],
            )
    return out


def check_reproduction():
    ref = json.loads((b0.CASES / "reference.json").read_text())
    if sha256(BASELINE.read_bytes()).hexdigest() != ref["rule_sha256"]:
        raise SystemExit("baseline rule changed since reference.json")
    now = reference()
    bad = [k for k in ("width", "digests") if now[k] != ref[k]]
    bad += [k for k, v in ref["cases"].items() if now["cases"].get(k) != v]
    bad += [k for k in now["cases"] if k not in ref["cases"]]
    invalid = json.loads((b0.CASES / "invalid.json").read_text())
    by_id = {i["id"]: i for s in b0.SPLITS for i in b0.instances(s)}
    rejected = 0
    for case in invalid:
        try:
            b0.check(by_id[case["instance"]], case["routes"])
        except b0.Invalid as e:
            if e.code == case["expect"]:
                rejected += 1
                continue
            bad.append(f"{case['name']}: got {e.code}")
        else:
            bad.append(f"{case['name']}: accepted")
    print(f"{len(now['cases'])} starting plans, {rejected}/{len(invalid)} invalid plans rejected")
    if bad:
        raise SystemExit("mismatch: " + ", ".join(bad))
    print("reference scores reproduced")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("reference")
    sc = sub.add_parser("score")
    sc.add_argument("rule")
    sc.add_argument("--split", default="dev", choices=b0.SPLITS)
    sc.add_argument("--final", action="store_true",
                    help="required for the test split; record the reason in the report")
    sc.add_argument("--timeout", type=int, default=TIMEOUT)
    sc.add_argument("--note", default="", help="model, prompt id or other provenance")
    args = ap.parse_args()
    if args.cmd == "check":
        check_reproduction()
    elif args.cmd == "reference":
        (b0.CASES / "reference.json").write_text(json.dumps(reference(), indent=1) + "\n")
    else:
        if args.split == "test" and not args.final:
            raise SystemExit("the test split is sealed: pass --final once the rule is frozen")
        rows = evaluate(args.rule, args.split, args.timeout)
        total = summary(rows)
        for r in rows:
            print({k: r.get(k) for k in ("id", "status", "saved_pct", "used", "seconds", "error")})
        print(total)
        ATTEMPTS.parent.mkdir(parents=True, exist_ok=True)
        with ATTEMPTS.open("a", encoding="utf8") as f:
            f.write(json.dumps(dict(
                time=time.strftime("%Y-%m-%dT%H:%M:%S%z"), rule=str(args.rule),
                rule_sha256=sha256(Path(args.rule).read_bytes()).hexdigest(),
                split=args.split, note=args.note, summary=total, rows=rows,
            )) + "\n")


if __name__ == "__main__":
    main()
