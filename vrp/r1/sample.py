"""Synthetic delivery sites in southern Vietnam. Coordinates are (longitude, latitude)."""

import math
from random import Random


DEPOT = (106.6568, 10.9805)  # Thu Dau Mot
MY_THO = (106.36, 10.36)
HCM = (106.692, 10.782)
MIXED = (MY_THO, (106.411, 10.536), (105.784, 10.034),
         (106.826, 10.948), (107.239, 10.927), HCM)
AREAS = {
    "mixed": (MIXED, 4.0),
    "dense": ((MY_THO,), 1.5),
    "spread": ((MY_THO,), 10.0),
    "urban": ((HCM,), 3.0),
}


def air(a, b):
    x1, y1 = map(math.radians, a)
    x2, y2 = map(math.radians, b)
    h = math.sin((y2-y1)/2)**2 + math.cos(y1)*math.cos(y2)*math.sin((x2-x1)/2)**2
    return int(12742000 * math.asin(min(1, math.sqrt(h))) + 0.5)


def candidates(area, seed):
    rng = Random(seed)
    centers, radius = AREAS[area]
    while True:
        for x, y in centers:
            angle, r = rng.random() * math.tau, math.sqrt(rng.random()) * radius
            yield (round(x + r*math.cos(angle)/(111.32*math.cos(math.radians(y))), 6),
                   round(y + r*math.sin(angle)/111.32, 6))


def excluded(name):
    """Exclude likely non-delivery road segments using their OSM labels."""
    text = " " + name.casefold().strip() + " "
    keywords = (" cầu ", " phà ", " cao tốc ", " ferry ", " bridge ", " hầm ", " nút giao ")
    return any(word in text for word in keywords)


def sample(client, area, n, seed, max_snap=100):
    """Screen batches from each cluster. Keep round-robin balance after rejection."""
    centers, _ = AREAS[area]
    count = len(centers)
    generator = candidates(area, seed)
    bins = [[] for _ in centers]
    used = set()
    examined = rejected = excluded_names = 0
    batch_size = count * min(20 if count > 1 else 100, (n + count - 1)//count + 10)
    for _ in range(100):
        batch = [next(generator) for _ in range(batch_size)]
        inbound = client.table(batch, targets=[DEPOT])
        outbound = client.table([DEPOT], targets=batch)
        if outbound.snaps[0][2] > max_snap:
            raise ValueError(f"Depot too far from road: {outbound.snaps[0]}")
        used.add(outbound.snaps[0][:2])
        for idx, point in enumerate(batch):
            examined += 1
            snap = inbound.snaps[idx]
            if excluded(inbound.names[idx]):
                excluded_names += 1
                rejected += 1
                continue
            if (snap[2] > max_snap or snap[:2] in used
                    or inbound.meters[idx][0] is None or outbound.meters[0][idx] is None):
                rejected += 1
                continue
            used.add(snap[:2])
            bins[idx % count].append(point)
        if all(len(group) >= len(range(i, n, count)) for i, group in enumerate(bins)):
            sites = [bins[i % count][i // count] for i in range(n)]
            return [DEPOT, *sites], {"screened": examined, "rejected": rejected,
                                    "excluded_names": excluded_names}
    raise RuntimeError("Too few reachable sites within snap limit")


def representatives(points):
    """Synthetic 0.02 degree cells. Choose the observed site nearest the cell center."""
    groups = {}
    for i, (x, y) in enumerate(points[1:], 1):
        cell = (math.floor(x*50), math.floor(y*50))
        groups.setdefault(cell, []).append(i)
    reps = [0] * len(points)
    for (ix, iy), members in groups.items():
        center = ((ix+0.5)/50, (iy+0.5)/50)
        chosen = min(members, key=lambda i: (air(center, points[i]), i))
        for i in members:
            reps[i] = chosen
    return reps
