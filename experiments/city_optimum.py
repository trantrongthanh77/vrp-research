"""Independent Held–Karp + three-way partition certificate for the 18-stop demo."""

import json
from functools import lru_cache
from pathlib import Path
from time import perf_counter

from vrp.r2.bench import problem
from vrp.score import score


def bits(mask):
    while mask:
        bit = mask & -mask
        yield bit.bit_length() - 1
        mask ^= bit


def certify():
    t = perf_counter()
    p = problem("city")
    ids = list(p.orders)
    n = len(ids)
    fleet = list(p.vehicles)
    truck = p.vehicles[fleet[0]]
    if not (
        n == 18
        and len(fleet) == 4
        and len(set(p.vehicles.values())) == 1
        and truck.closed
        and truck.vnd_per_km % 1000 == 0
        and all(p.orders[k].location == k for k in ids)
    ):
        raise ValueError("Expected the homogeneous closed 18-stop demo")
    jobs = [p.orders[k] for k in ids]
    assert all(j.kg == j.liters > 0 for j in jobs) and truck.max_liters == truck.max_kg
    full = (1 << n) - 1
    load = [0] * (full + 1)
    for m in range(1, full + 1):
        load[m] = load[m & (m - 1)] + jobs[(m & -m).bit_length() - 1].kg
    cap = truck.max_kg
    assert 2 * cap < load[full] <= 3 * cap
    ids.append(p.depot)
    d = [[p.meters[a, b] for b in ids] for a in ids]
    # Every customer must depart once. Four nonempty routes require four distinct first customers.
    lower4 = sum(
        min(dist for j, dist in enumerate(d[i]) if j != i) for i in range(n)
    ) + sum(sorted(d[n][:n])[:4])
    cost4 = truck.fixed_vnd * 4 + lower4 * (truck.vnd_per_km // 1000)

    @lru_cache(None)
    def path(m, end):
        prev = m ^ (1 << end)
        if prev == 0:
            return d[n][end], n
        return min((path(prev, i)[0] + d[i][end], i) for i in bits(prev))

    minimum = load[full] - 2 * cap
    candidates = [m for m in range(1, full + 1) if minimum <= load[m] <= cap]
    length = {m: min(path(m, i)[0] + d[i][n] for i in bits(m)) for m in candidates}
    best = float("inf")
    count = ties = 0
    for a in candidates:
        if not a & 1:
            continue
        rest = full ^ a
        anchor = rest & -rest
        other = rest ^ anchor
        sub = other
        while sub:
            sub = (sub - 1) & other
            b = sub | anchor
            c = other ^ sub
            if load[b] > cap or load[c] > cap:
                continue
            count += 1
            total = length[a] + length[b] + length[c]
            if total < best:
                best = total
                winner = (a, b, c)
                ties = 0
            if total == best:
                ties += 1

    plan = {}
    for vehicle, mask in zip(fleet, winner):
        end = min(bits(mask), key=lambda i: path(mask, i)[0] + d[i][n])
        reverse = []
        while mask:
            reverse.append(ids[end])
            mask, end = mask ^ (1 << end), path(mask, end)[1]
        plan[vehicle] = reverse[::-1]
    check = score(p, plan)
    if not check.valid or check.meters != best or check.total_vnd >= cost4:
        raise ValueError("Cannot certify against all fleet sizes")
    return dict(
        total_kg=load[full],
        lower_kg=minimum,
        possible_subsets=len(candidates),
        states=path.cache_info().currsize,
        partitions=count,
        optimal_partitions=ties,
        plan=plan,
        meters=check.meters,
        total_vnd=check.total_vnd,
        four_truck_lower_m=lower4,
        four_truck_lower_vnd=cost4,
        seconds=perf_counter() - t,
    )


if __name__ == "__main__":
    result = certify()
    print(result)
    Path("runs").mkdir(exist_ok=True)
    Path("runs/certificate.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
