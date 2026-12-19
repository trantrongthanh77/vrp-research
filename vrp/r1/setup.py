"""Prepare the pinned Vietnam graph in a project-specific Docker volume."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from time import perf_counter, sleep
from urllib.request import urlopen
import shutil
from uuid import uuid4

DATA = Path("data")
MAP = "vietnam-261218.osm.pbf"
SOURCE = "https://download.geofabrik.de/asia/vietnam/vietnam-261218.osm.pbf"
SHA = "89f923f98ee40a84d6d45655d95431cdb0125db73e79917e6b41956d8cf62b04"
IMAGE = "osrm/osrm-backend@sha256:bdfa60e64ae1376bff6ff5605991be50600132a27469a4a9e77c23afd3a6d555"
VOLUME = "vrp-r1-vn-261218-v525-mld"
SERVER = "vrp-r1-vn"
MANIFEST = DATA / "graph.json"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def download():
    DATA.mkdir(exist_ok=True)
    path = DATA / "vietnam.osm.pbf"
    if not path.exists():
        part = DATA / "download.part"
        with urlopen(SOURCE, timeout=120) as response, part.open("wb") as out:
            shutil.copyfileobj(response, out)
    else:
        part = path
    digest = hashlib.sha256()
    with part.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != SHA:
        raise ValueError(f"Unexpected map SHA256 in {part}. Supply {MAP} at {path}.")
    if part != path:
        part.rename(path)
    return path


def build():
    if MANIFEST.exists():
        raise SystemExit(f"{MANIFEST} already exists. Reuse it with the serve command.")
    source = download()
    volume = VOLUME + "-" + uuid4().hex[:8]
    docker("volume", "create", volume)
    mount = f"{volume}:/graph"
    graph = {"map": MAP, "source": SOURCE, "sha256": SHA, "pbf_bytes": source.stat().st_size,
             "volume": volume, "image": IMAGE, "profile": "car.lua", "algorithm": "mld",
             "threads": 4, "stages": {}}
    print(f"Building {volume}", flush=True)
    docker("run", "--rm", "-v", mount, "-v", f"{source.resolve()}:/input.osm.pbf:ro",
           IMAGE, "cp", "/input.osm.pbf", "/graph/vn.osm.pbf")
    for stage, args in [
        ("extract", ["-p", "/opt/car.lua", "/graph/vn.osm.pbf"]),
        ("partition", ["/graph/vn.osrm"]),
        ("customize", ["/graph/vn.osrm"]),
    ]:
        start = perf_counter()
        log = DATA / f"{stage}.log"
        with log.open("w", encoding="utf-8") as out:
            subprocess.run(["docker", "run", "--rm", "-v", mount, IMAGE, "sh", "-c",
                            'set -e; "$@"; cat /sys/fs/cgroup/memory.peak 2>/dev/null || echo unknown',
                            "stage", "osrm-" + stage, "-t", "4", *args],
                           stdout=out, stderr=subprocess.STDOUT, check=True)
        last = log.read_text(encoding="utf-8", errors="replace").splitlines()[-1]
        graph["stages"][stage] = {"seconds": round(perf_counter() - start, 3),
                                  "cgroup_peak_bytes": int(last) if last.isdigit() else None}
        print(stage, graph["stages"][stage], flush=True)
    graph["volume_bytes"] = int(docker("run", "--rm", "-v", mount, IMAGE, "du", "-sb", "/graph").split()[0])
    MANIFEST.write_text(json.dumps(graph, indent=2), encoding="utf-8")


def serve(port):
    graph = json.loads(MANIFEST.read_text(encoding="utf-8"))
    docker("volume", "inspect", graph["volume"])
    print(docker("run", "-d", "--rm", "--name", SERVER, "-p", f"127.0.0.1:{port}:5000",
                 "-v", graph["volume"] + ":/graph:ro", graph["image"],
                 "osrm-routed", "--algorithm", "mld", "-t", "4", "--max-table-size", "400",
                 "/graph/vn.osrm"))
    for _ in range(60):
        try:
            with urlopen(f"http://127.0.0.1:{port}/nearest/v1/driving/106.6568,10.9805",
                         timeout=3) as response:
                if json.load(response).get("code") == "Ok":
                    print(f"Ready on 127.0.0.1:{port}")
                    return
        except OSError:
            pass
        sleep(1)
    raise RuntimeError(f"Server not ready, check docker logs {SERVER}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["build", "serve"])
    parser.add_argument("--port", type=int, default=5500)
    args = parser.parse_args()
    if args.action == "build":
        build()
    else:
        serve(args.port)
