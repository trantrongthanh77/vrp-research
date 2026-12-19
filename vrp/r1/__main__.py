"""Run an isolated E10/E11 measurement against the local OSRM server."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import sys
from time import perf_counter

from .compare import compare
from .osrm import Client, metric
from .sample import AREAS, air, sample
from .setup import MANIFEST, SERVER, docker


def peak_bytes():
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("faults", wintypes.DWORD),
                        ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]

        counters = Counters()
        counters.size = ctypes.sizeof(counters)
        ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        handle = wintypes.HANDLE(ctypes.windll.kernel32.GetCurrentProcess())
        if not ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.size):
            raise ctypes.WinError()
        return counters.peak
    import resource
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)


def audit(client, points, table, out):
    """Export two witness legs. Floor the detour ratio denominator at 200 m."""
    worst = max(range(len(points)), key=lambda i: table.snaps[i][2])
    candidates = ((a, b) for a in range(len(points)) for b in range(len(points)) if a != b)
    def ratio(pair):
        i, j = pair
        return table.meters[i][j] / max(200, air(points[i], points[j]))

    detour = max(candidates, key=ratio)
    features = []
    for label, (i, j) in [("snap", (0, worst) if worst else (0, 1)), ("detour", detour)]:
        route = client.route([points[i], points[j]])
        props = {"kind": label, "from": i, "to": j, "road_m": table.meters[i][j],
                 "route_m": metric(route["distance"]), "air_m": air(points[i], points[j]),
                 "max_snap_m": max(table.snaps[k][2] for k in (i, j))}
        features.append({"type": "Feature", "geometry": route["geometry"], "properties": props})
    out.write_text(json.dumps({"type": "FeatureCollection", "features": features,
                               "attribution": "© OpenStreetMap contributors"}), encoding="utf-8")
    return [f["properties"] for f in features]


def measure(client, folder, area, size, seed, cache=Path("cache/r1")):
    start = perf_counter()
    points, screen = sample(client, area, size, seed)
    sampled = perf_counter()
    table = client.table(points, cache, refresh=True)
    cold = perf_counter()
    again = client.table(points, cache)
    warm = perf_counter()
    if (again.requests or again.hits != table.requests or again.meters != table.meters
            or again.seconds != table.seconds or again.snaps != table.snaps):
        raise ValueError("Cache replay mismatch")
    del again
    snap = sorted(p[2] for p in table.snaps)
    data = {"area": area, "seed": seed, "points": points, "snaps": table.snaps, "names": table.names,
            "http_s": table.http_s, "decode_s": table.decode_s, "write_s": table.write_s,
            **screen, "sample_s": sampled-start, "matrix_s": cold-sampled, "cached_s": warm-cold,
            "cache_bytes": table.cache_bytes, "blocks": table.requests, "missing": table.missing,
            "max_snap_m": snap[-1], "p95_snap_m": snap[math.ceil(len(snap)*0.95)-1],
            "asymmetric_pairs": sum(m != table.meters[j][i] for i, row in enumerate(table.meters)
                                    for j, m in enumerate(row[:i]))}
    if table.missing or snap[-1] > 100:
        (folder / "rejected.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
        raise ValueError(f"Failed road QC, see {folder}/rejected.json")
    start = perf_counter()
    data.update(compare(points, table))
    data["compare_s"] = perf_counter() - start
    start = perf_counter()
    data["audit"] = audit(client, points, table, folder / "audit.geojson")
    data["audit_s"] = perf_counter() - start
    data["python_peak_bytes"] = peak_bytes()
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--area", choices=AREAS, default="mixed")
    parser.add_argument("--size", type=int, choices=[50, 200, 500, 1000], default=50)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    graph = json.loads(MANIFEST.read_text(encoding="utf-8"))
    container = json.loads(docker("inspect", SERVER))[0]
    if (container["Config"]["Image"] != graph["image"] or
            not any(m.get("Name") == graph["volume"] and m["Destination"] == "/graph"
                    for m in container["Mounts"])):
        raise ValueError("Running server does not match the pinned graph")
    port = container["NetworkSettings"]["Ports"]["5000/tcp"][0]["HostPort"]
    client = Client(f"http://127.0.0.1:{port}", graph)
    folder = Path("runs/r1") / f"{args.area}-{args.size}-{args.seed}"
    folder.mkdir(parents=True, exist_ok=True)
    data = measure(client, folder, args.area, args.size, args.seed)
    sources = sorted(Path("vrp").rglob("*.py"))
    data.update(graph=graph, python=platform.python_version(), platform=platform.platform(),
                server_peak_bytes=int(docker("exec", SERVER, "cat", "/sys/fs/cgroup/memory.peak")),
                source_hash=hashlib.sha256(b"".join(f.read_bytes() for f in sources)).hexdigest(),
                attribution="© OpenStreetMap contributors")
    path = folder / "result.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(path, f"OSRM {data['matrix_s']:.3f}s, cache {data['cached_s']:.3f}s")
    for name, arm in data["arms"].items():
        print(name, "estimated, replayed, decision delta (m):", arm["estimated_m"]["total"],
              arm["replayed_m"]["total"], arm["decision_m"]["total"])


if __name__ == "__main__":
    main()
