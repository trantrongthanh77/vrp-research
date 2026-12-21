"""Run the staged W2 experiment and reproduce reports from saved scores."""

import argparse
import csv
import json
import statistics
import subprocess
from hashlib import sha256
from pathlib import Path

from experiments import r12_seeds, w0
from experiments.w2.generate import OUT, ROOT, RULES, validate
from experiments.w2.worker import BASE, CONTROLS, DAYS, tasks

IMAGE = "vrp-w2:1"


def docker(workers, image):
    cmd = ["docker", "run", "--rm", "-i", "--network=none", "--read-only",
           "--cap-drop=ALL", "--security-opt=no-new-privileges", "--pids-limit=96",
           "--memory=6g", f"--cpus={workers}", "--tmpfs=/tmp:rw,noexec,nosuid,size=64m"]
    for folder in ("experiments", "vrp", "runs/r10/S5"):
        cmd += ["--mount", f"type=bind,src={ROOT / folder},dst=/bench/{folder},readonly"]
    return cmd + [image]


def verify(rows, stage, rules):
    expected = {task for task, _ in tasks(stage, rules)}
    actual = {(r["family"], r["day"], r["seed"], r["budget"], r["method"], r["shifted"])
              for r in rows}
    if len(rows) != len(expected) or actual != expected or any(r["split"] != stage for r in rows):
        raise ValueError(f"Incomplete or duplicate {stage} results")
    if any(r["status"] == "ok" and not r["final_vnd"] for r in rows):
        raise ValueError(f"Missing score in {stage}")
    if any(r["status"] != "ok" and r["method"] in CONTROLS for r in rows):
        raise ValueError(f"Failed control in {stage}")


def rank(rows, names):
    eligible = [n for n in names if all(r["status"] == "ok" for r in rows if r["method"] == n)]
    return sorted(eligible, key=lambda n: (-statistics.fmean(w0.paired(rows, n, BASE)), n))


def stage_run(stage, rules, workers, image, folder):
    path = folder / f"{stage}.jsonl"
    if not path.exists():
        job = json.dumps(dict(stage=stage, rules=rules, workers=workers))
        pending = path.with_suffix(".partial")
        print(stage, len(tasks(stage, rules)), "runs", flush=True)
        with pending.open("x") as log:
            subprocess.run(docker(workers, image), input=job, text=True, stdout=log,
                           check=True, timeout=120 + 40 * len(tasks(stage, rules)) / workers)
        pending.rename(path)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    verify(rows, stage, rules)
    return rows


def report(rows, folder):
    summary = []
    for stage in DAYS:
        group = [r for r in rows if r["split"] == stage]
        for method in sorted({r["method"] for r in group} - {BASE}):
            gains = w0.paired(group, method, BASE)
            failed = sum(r["status"] != "ok" for r in group if r["method"] == method)
            summary.append(dict(split=stage, method=method, pairs=len(gains), failed=failed,
                                wins=sum(x > 0 for x in gains) if not failed else None,
                                mean_pct=round(statistics.fmean(gains), 4) if not failed else None))
    for name, data, fields in [("W2-runs", rows, w0.FIELDS), ("W2", summary, list(summary[0]))]:
        with (folder / f"{name}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(data)
    test = [r for r in rows if r["split"] == "test"]
    if test:
        winner, = {r["method"] for r in test} - set(CONTROLS)
        selected = [r for r in test if r["method"] == winner]
        if any(r["status"] != "ok" for r in selected):
            return dict(winner=winner, success=False, error="failed test run")
        # Use full precision for the pass/fail decision, including values
        # immediately below the threshold that would display as 0.500%.
        key = lambda r: (r["day"], r["seed"], r["budget"])
        costs = {key(r): r["final_vnd"] for r in test if r["method"] == BASE}
        groups = {}
        for r in selected:
            base = costs[key(r)]
            gain = 100 * (base - r["final_vnd"]) / base
            groups.setdefault(r["seed"], []).append(gain)
        values = [statistics.fmean(groups[k]) for k in sorted(groups)]
        low, high = r12_seeds.bootstrap(values)
        mean = statistics.fmean(values)
        return dict(comparison=winner, pairs=len(selected), seeds=len(values),
                    wins=sum(g > 0 for group in groups.values() for g in group),
                    mean_pct=round(mean, 6), ci_low=round(low, 6), ci_high=round(high, 6),
                    success=mean >= 0.5 and low > 0)
    return dict(success=False, reason="No eligible challenger improved validation")


def load_rules(source):
    data = json.loads(source.read_text())
    rules = data["rules"]
    keys = {validate(r) for r in rules.values()}
    if not 20 <= len(keys) == len(rules) <= 30 or set(rules).intersection(CONTROLS):
        raise ValueError("Need 20–30 unique challengers")
    return rules


def choose(val, top):
    valid = rank(val, top)
    if valid and statistics.fmean(w0.paired(val, valid[0], BASE)) > 0:
        return valid[0]
    return None


def run(source, workers, folder):
    rules = load_rules(source)
    folder.mkdir(parents=True, exist_ok=True)
    image = subprocess.check_output(["docker", "image", "inspect", IMAGE, "--format",
                                     "{{.Id}}"], text=True).strip()
    config = dict(workers=workers, image=image, rules=rules,
                  matrix=sha256((ROOT / "runs/r10/S5/500.npz").read_bytes()).hexdigest())

    def freeze(name, obj):
        path = folder / name
        if path.exists():
            if json.loads(path.read_text()) != obj:
                raise ValueError(f"Changed inputs in {path}")
        else:
            path.write_text(json.dumps(obj, indent=2) + "\n")

    freeze("protocol.json", config)
    dev = stage_run("dev", rules, workers, image, folder)
    top = rank(dev, rules)[:3]
    if not top:
        raise ValueError("All candidates failed development")
    val = stage_run("val", {n: rules[n] for n in top}, workers, image, folder)
    winner = choose(val, top)
    freeze("frozen.json", dict(top=top, winner=winner))
    print("frozen", top, winner, flush=True)
    test = stage_run("test", {winner: rules[winner]}, workers, image, folder) if winner else []
    result = report(dev + val + test, folder)
    freeze("W2-result.json", dict(top=top, winner=winner, result=result))
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules", type=Path, default=RULES)
    parser.add_argument("--workers", type=int, choices=range(1, 13), default=12)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    run(args.rules, args.workers, args.out)
