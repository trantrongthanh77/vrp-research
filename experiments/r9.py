"""Paired PyVRP benchmark on resampled OSRM stops, offline."""

import json
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from time import perf_counter

import numpy as np

from experiments.r8_intercity import OUT, Table, check, py_run, seed_plan

DEST = OUT.parent / "r9"
LIMIT = 10
N = 700
METHODS = ("cold", "r1", "insert")


def insertion(m):
    """Farthest first, then choose both stop and slot by directed incremental cost."""
    left = np.arange(1, len(m))
    routes = []
    while len(left):
        k = m[0, left].argmax()
        route = [0, int(left[k]), 0]
        left = np.delete(left, k)
        while len(route) < 12 and len(left):
            a, b = np.array(route[:-1]), np.array(route[1:])
            delta = m[a[:, None], left] + m[left, b[:, None]] - m[a, b][:, None]
            slot, k = divmod(int(delta.argmin()), len(left))
            route.insert(slot + 1, int(left[k]))
            left = np.delete(left, k)
        routes.append(route)
    return routes


def sample(day):
    with np.load(OUT / "1000.npz") as f:
        ids = np.r_[
            0, np.sort(np.random.default_rng(day).choice(1000, N, replace=False) + 1)
        ]
        ix = np.ix_(ids, ids)
        return ids, f["points"][ids], f["meters"][ix], f["seconds"][ix]


def run(task):
    day, seed, method = task
    ids, p, m, s = sample(day)
    history = []

    def record(price, t):
        if not history or price < history[-1][1]:
            history.append((t, price))

    start = perf_counter()
    warm = None
    if method == "insert":
        warm = insertion(m)
    if method == "r1":
        warm = seed_plan(m.tolist())
    init = perf_counter() - start
    routes, cost, wall = py_run(p, m, seed, start, LIMIT, record, warm)
    table = Table(m.tolist(), s.tolist(), [], 0, 0, 0)
    if routes:
        assert len(routes) == N // 10 and check(routes, table, N)[2] == cost
    row = dict(
        day=day,
        seed=seed,
        method=method,
        init=init,
        wall=wall,
        trace=history,
        digest=sha256(m.tobytes()).hexdigest(),
        initial=warm,
        routes=routes,
        valid=bool(routes and history and history[-1][1] == cost),
    )
    (DEST / f"{day}-{seed}-{method}.json").write_text(json.dumps(row))
    return task, row["valid"], cost


if __name__ == "__main__":
    DEST.mkdir(exist_ok=True)
    tasks = [
        (day, seed, method)
        for day in range(101, 106)
        for seed in (42, 43)
        for method in METHODS
    ]
    with ProcessPoolExecutor(3) as pool:
        for result in pool.map(run, tasks):
            print(result, flush=True)
