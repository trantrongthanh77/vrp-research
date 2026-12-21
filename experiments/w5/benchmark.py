"""Isolated runner for the fixed W5 design."""

import json
import subprocess
from hashlib import sha256

from experiments.w2.__main__ import IMAGE, docker
from experiments.w3.benchmark import freeze
from experiments.w5.protocol import ARMS, CONTRASTS, DAYS, ORDER_SEED, ROOT, SECONDS, SEEDS, tasks


def run(folder, workers):
    folder.mkdir(parents=True, exist_ok=True)
    image = subprocess.check_output(["docker", "image", "inspect", IMAGE, "--format",
                                     "{{.Id}}"], text=True).strip()
    sources = ["w5/protocol", "w5/worker", "w0", "w1", "w0_candidates/_lib",
               "w1_candidates/_shift", "w4/operators"]
    hashes = {p: sha256((ROOT / "experiments" / f"{p}.py").read_text().encode()).hexdigest()
              for p in sources}
    config = dict(image=image, workers=workers, days=DAYS, seeds=SEEDS, seconds=SECONDS,
                  order_seed=ORDER_SEED, arms={k: a._asdict() for k, a in ARMS.items()},
                  contrasts=CONTRASTS, sources=hashes,
                  matrix=sha256((ROOT / "runs/r10/S5/500.npz").read_bytes()).hexdigest())
    freeze(folder / "protocol.json", json.loads(json.dumps(config)))
    path = folder / "runs.jsonl"
    if not path.exists():
        pending = path.with_suffix(".partial")
        cmd = docker(workers, image)
        cmd[-1:] = ["--entrypoint=python", image, "-m", "experiments.w5.worker"]
        with pending.open("x") as log:
            subprocess.run(cmd, input=json.dumps(dict(workers=workers)), stdout=log,
                           check=True, text=True, timeout=120 + 40 * len(tasks()) / workers)
        pending.rename(path)
    return [json.loads(line) for line in path.read_text().splitlines()]
