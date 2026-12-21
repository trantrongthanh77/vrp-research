"""Run the shuffled W4 arms and shared controls in one offline container."""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from experiments.w2.worker import run
from experiments.w4.protocol import tasks
from experiments.w4.operators import build


if __name__ == "__main__":
    job = json.load(sys.stdin)
    stage = job["stage"]
    with ProcessPoolExecutor(job["workers"]) as pool:
        for row in pool.map(partial(run, split=stage, constructor=build), tasks(stage, job["rules"])):
            print(json.dumps(row), flush=True)
