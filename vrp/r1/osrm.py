"""Directed OSRM tables, with ordered block caches for local experiments."""

from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from time import perf_counter
from urllib.request import urlopen
from uuid import uuid4


def metric(value):
    if value is None:
        return None
    if type(value) not in (float, int) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid OSRM measurement: {value!r}")
    return int(value + 0.5)


def coords(points):
    return ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in points)


def fetch(url):
    with urlopen(url, timeout=90) as response:
        return response.read()


def decode(raw, origins, destinations):
    data = json.loads(raw)
    if data.get("code") != "Ok" or data.get("fallback_speed_cells"):
        raise ValueError(f"OSRM error or approximated results: {data.get('code')}")
    snaps = {}
    for key, points in (("sources", origins), ("destinations", destinations)):
        if len(data[key]) != len(points):
            raise ValueError("Wrong waypoint count")
        for point, item in zip(points, data[key]):
            lon, lat = item["location"]
            if not (-180 <= lon <= 180 and -90 <= lat <= 90) or metric(item["distance"]) is None:
                raise ValueError("Bad snap")
            snap = (lon, lat, item["distance"], item.get("name", ""))
            if snaps.setdefault(point, snap) != snap:
                raise ValueError("Inconsistent snap within block")
    tables = []
    for field in ("distances", "durations"):
        rows = data[field]
        if len(rows) != len(origins) or any(len(r) != len(destinations) for r in rows):
            raise ValueError("Wrong table shape")
        tables.append([[metric(v) for v in row] for row in rows])
    for i, src in enumerate(origins):
        for j, dst in enumerate(destinations):
            m, s = tables[0][i][j], tables[1][i][j]
            if (m is None) != (s is None) or (src == dst and (m, s) != (0, 0)):
                raise ValueError("Invalid OSRM distance/duration pair")
    return tables[0], tables[1], snaps


@dataclass
class Table:
    meters: list
    seconds: list
    snaps: list
    requests: int
    hits: int
    cache_bytes: int
    http_s: float = 0.0
    decode_s: float = 0.0
    write_s: float = 0.0
    names: tuple = ()

    @property
    def missing(self):
        return sum(row.count(None) for row in self.meters)


class Client:
    def __init__(self, base, graph, block=125, request=fetch):
        if not 1 <= block <= 150:
            raise ValueError("Block length must be 1..150")
        self.base = base.rstrip("/")
        self.graph = {k: graph[k] for k in ("sha256", "image", "profile", "algorithm")}
        self.block = block
        self.request = request

    def url(self, origins, destinations):
        points = list(dict.fromkeys([*origins, *destinations]))
        # OSRM 5.25 requires at least two URL coordinates, even for the 1x1 tail.
        if len(points) == 1:
            points.append(points[0])
        indices = {p: str(i) for i, p in enumerate(points)}
        src = ";".join(indices[p] for p in origins)
        dst = ";".join(indices[p] for p in destinations)
        return (f"{self.base}/table/v1/driving/{coords(points)}?sources={src}"
                f"&destinations={dst}&annotations=distance,duration&generate_hints=false")

    def table(self, points, cache: Path | None = None, *, refresh=False, targets=None):
        """Build all pairs or an explicit rectangle. Never infer reverse costs."""
        points = [(round(x, 6), round(y, 6)) for x, y in points]
        ends = points if targets is None else [(round(x, 6), round(y, 6)) for x, y in targets]
        if not points or not ends:
            raise ValueError("No coordinates")
        if cache is not None:
            cache.mkdir(parents=True, exist_ok=True)
        distances = [[] for _ in points]
        durations = [[] for _ in points]
        snaps = {}
        calls = hits = size = 0
        http_s = decode_s = write_s = 0.0
        for i in range(0, len(points), self.block):
            for j in range(0, len(ends), self.block):
                rows = points[i:i+self.block]
                cols = ends[j:j+self.block]
                url = self.url(rows, cols)
                key = json.dumps([self.graph, url.removeprefix(self.base)], sort_keys=True).encode()
                path = cache / (hashlib.sha256(key).hexdigest() + ".json") if cache else None
                hit = path and path.exists() and not refresh
                if hit:
                    raw = path.read_bytes()
                    hits += 1
                else:
                    start = perf_counter()
                    raw = self.request(url)
                    http_s += perf_counter() - start
                    calls += 1
                start = perf_counter()
                m, s, local = decode(raw, rows, cols)
                decode_s += perf_counter() - start
                for point, snap in local.items():
                    if snaps.setdefault(point, snap) != snap:
                        raise ValueError(f"Inconsistent snap across blocks at {point}")
                if path:
                    if not hit:
                        start = perf_counter()
                        tmp = path.with_suffix("." + uuid4().hex + ".part")
                        tmp.write_bytes(raw)
                        tmp.replace(path)
                        write_s += perf_counter() - start
                    size += len(raw)
                for offset in range(len(rows)):
                    distances[i+offset].extend(m[offset])
                    durations[i+offset].extend(s[offset])
        return Table(distances, durations, [snaps[p][:3] for p in points], calls, hits, size,
                     http_s, decode_s, write_s, tuple(snaps[p][3] for p in points))

    def route(self, points):
        url = (f"{self.base}/route/v1/driving/{coords(points)}"
               "?geometries=geojson&overview=full&steps=false&generate_hints=false")
        data = json.loads(self.request(url))
        if data.get("code") != "Ok" or not data.get("routes"):
            raise ValueError(f"OSRM route failed: {data.get('code')}")
        if metric(data["routes"][0]["distance"]) is None:
            raise ValueError("Route has no distance")
        return data["routes"][0]
