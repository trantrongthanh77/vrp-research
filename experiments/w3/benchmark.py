"""W3 staged execution, with one frozen shortlist and one final per arm."""

import json
import subprocess
from hashlib import sha256

from experiments.w2.__main__ import IMAGE, docker, rank
from experiments.w2.worker import CONTROLS
from experiments.w3 import protocol as w3
from experiments.w3.protocol import ARMS, ROOT


def verify(rows, stage, rules, protocol=w3):
    expected = {t for t, _ in protocol.tasks(stage, rules)}
    actual = {(r["family"], r["day"], r["seed"], r["budget"], r["method"], r["shifted"])
              for r in rows}
    if actual != expected or len(rows) != len(expected):
        raise ValueError(f"Missing or repeated {stage} runs")
    for r in rows:
        if r["split"] != stage or (r["status"] == "ok" and not r["final_vnd"]):
            raise ValueError(f"Invalid {stage} record")
        if r["method"] in CONTROLS and r["status"] != "ok":
            raise ValueError(f"Failed control in {stage}")


def shortlist(rows, groups, limit):
    winners = {}
    for arm in ARMS:
        ranked = rank(rows, groups[arm])[:limit]
        if len(ranked) != limit:
            raise ValueError(f"Too few eligible candidates in {arm}")
        winners[arm] = ranked
    return winners


def select(groups, names):
    return {n: groups[arm][n] for arm in ARMS for n in names[arm]}


def freeze(path, value):
    if path.exists():
        if json.loads(path.read_text()) != value:
            raise ValueError(f"Inputs changed since {path}")
    else:
        with path.open("x") as f:
            json.dump(value, f, indent=2)
            f.write("\n")


def execute(folder, stage, rules, workers, image, protocol=w3):
    path = folder / f"{stage}.jsonl"
    if not path.exists():
        pending = path.with_suffix(".partial")
        job = json.dumps(dict(stage=stage, rules=rules, workers=workers))
        count = len(protocol.tasks(stage, rules))
        print(stage, count, flush=True)
        cmd = docker(workers, image)
        cmd[-1:] = ["--entrypoint=python", image, "-m", protocol.WORKER]
        with pending.open("x") as log:
            subprocess.run(cmd, input=job, stdout=log, check=True, text=True,
                           timeout=120 + 40 * count / workers)
        pending.rename(path)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    verify(rows, stage, rules, protocol)
    return rows


def run(folder, workers, protocol=w3):
    folder.mkdir(parents=True, exist_ok=True)
    groups = protocol.candidates()
    image = subprocess.check_output(["docker", "image", "inspect", IMAGE, "--format",
                                     "{{.Id}}"], text=True).strip()
    freeze(folder / "protocol.json", dict(
        image=image, workers=workers, sample_seed=protocol.SAMPLE_SEED, order_seed=protocol.ORDER_SEED,
        days={k: list(v) for k, v in protocol.DAYS.items()}, seeds=protocol.SEEDS, budgets=list(protocol.BUDGETS),
        matrix=sha256((ROOT / "runs/r10/S5/500.npz").read_bytes()).hexdigest(),
        groups=groups))
    dev = execute(folder, "dev", select(groups, groups), workers, image, protocol)
    top = shortlist(dev, groups, 3)
    freeze(folder / "shortlist.json", top)
    print(top, flush=True)
    val = execute(folder, "val", select(groups, top), workers, image, protocol)
    finals = shortlist(val, top, 1)
    freeze(folder / "frozen.json", finals)
    print(finals, flush=True)
    test = execute(folder, "test", select(groups, finals), workers, image, protocol)
    return dev + val + test
