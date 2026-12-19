"""E50/E51. CPU-bounded tuning on whole simulated days, with a held-out corridor."""

import json
import time
from pathlib import Path
from random import Random
from statistics import mean

from vrp.model import Order, Problem, Vehicle
from vrp.r2.bench import ASSETS
from vrp.r2.search import greedy
from vrp.score import score

from .r4_search import search


def day_table(area, seed):
    return json.loads((ASSETS / "days.json").read_text(encoding="utf-8"))[
        f"{area}-{seed}"
    ]


def daily(area, seed):
    table = day_table(area, seed)
    keys = ["K"] + [f"D{i:02}" for i in range(1, 16)]
    rng = Random(seed)
    orders = {k: Order(k, rng.randrange(90, 211, 10), 120) for k in keys[1:]}
    vehicles = {str(v): Vehicle(1000, 1000, True, 100000, 5000) for v in range(4)}
    meters = {
        (a, b): table["meters"][i][j]
        for i, a in enumerate(keys)
        for j, b in enumerate(keys)
    }
    return Problem("K", orders, vehicles, meters)


def threshold():
    # One combined route costs 45 + F, two routes 40 + 2F, so equality at 5.
    d = {("K", "K"): 0, ("a", "a"): 0, ("b", "b"): 0}
    for a, b, val in [("K", "a", 10), ("K", "b", 10), ("a", "b", 25)]:
        d[a, b] = d[b, a] = val
    out = []
    for f in (4, 5, 6):
        p = Problem(
            "K",
            {k: Order(k, 1, 1) for k in "ab"},
            {v: Vehicle(2, 2, True, f, 1000) for v in "12"},
            d,
        )
        out.append(
            [
                score(p, x).total_vnd
                for x in ({"1": ["a", "b"]}, {"1": ["a"], "2": ["b"]})
            ]
        )
    assert out == [[49, 48], [50, 50], [51, 52]]
    return out


def losses(days, params, seed):
    rows = {}
    for k, p in days.items():
        base = score(p, greedy(p)).total_vnd
        rows[k] = search(p, seed, steps=35, **params)["cost"] / base
    return rows


def tune(budget=10):
    import optuna

    optuna.logging.set_verbosity(optuna.logging.ERROR)
    train = {str(s): daily("urban", s) for s in (42, 43, 44)}
    result = {
        "train": list(train),
        "budget_cpu_s": budget,
        "threshold": threshold(),
        "strategies": {},
    }
    defaults = dict(k=4, decay=0.2, temp=0.02)
    for method in ("default", "random", "tpe"):
        start = time.process_time()
        rng = Random(17)
        study = optuna.create_study(
            sampler=optuna.samplers.TPESampler(seed=17, n_startup_trials=4)
        )
        history = []
        while True:
            if method == "default":
                params = defaults
            elif method == "random":
                params = dict(
                    k=rng.randint(2, 6),
                    decay=rng.uniform(0.05, 0.5),
                    temp=rng.uniform(0.003, 0.05),
                )
            else:
                trial = study.ask()
                params = dict(
                    k=trial.suggest_int("k", 2, 6),
                    decay=trial.suggest_float("decay", 0.05, 0.5),
                    temp=trial.suggest_float("temp", 0.003, 0.05),
                )
            # Same search seeds and number of moves for all candidate configurations.
            loss = mean(
                x
                for train_seed in (107, 108)
                for x in losses(train, params, train_seed).values()
            )
            if method == "tpe":
                study.tell(trial, loss)
            elapsed = time.process_time() - start
            if elapsed > budget:
                if not history:
                    raise ValueError("CPU budget insufficient for one trial")
                break
            history.append(dict(cpu=elapsed, params=params, loss=loss))
            if method == "default":
                break
        chosen = min(history, key=lambda h: h["loss"])
        result["strategies"][method] = dict(
            selected=chosen, trials=history, elapsed_cpu_including_discard=elapsed
        )
    # No held-out data is read until all configurations are frozen.
    test = {f"{a}-{s}": daily(a, s) for a in ("dense", "spread") for s in (42, 43, 44)}
    for name, data in result["strategies"].items():
        data["test"] = {
            s: losses(test, data["selected"]["params"], s) for s in (111, 112, 113)
        }
        data["mean"] = mean(x for day in data["test"].values() for x in day.values())
        print(name, len(data["trials"]), data["selected"], data["mean"], flush=True)
    return result


if __name__ == "__main__":
    Path("runs/tune.json").write_text(json.dumps(tune(), indent=2), encoding="utf-8")
