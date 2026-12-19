"""Local, offline comparison dashboard. No third-party packages needed."""

import argparse
import json
import secrets
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

from .bench import ASSETS, ROOT
from .editor import dataset, evaluate, inspect_plan

WEB = Path(__file__).with_name("web")
FILES = {
    "/": WEB / "index.html",
    "/app.js": WEB / "app.js",
    "/map.js": WEB / "map.js",
    "/style.css": WEB / "style.css",
    "/base.json": ASSETS / "base.json",
    "/paths.json": ASSETS / "paths.json",
}
TYPES = {
    ".html": "text/html",
    ".js": "text/javascript",
    ".css": "text/css",
    ".json": "application/json",
}
EDITS = ROOT / "runs/r2/edits"


TRIALS = ROOT / "runs/r6"
lock = Lock()


def blind(directory):
    alternatives = dataset("city")[2]["plans"]
    left, right = secrets.SystemRandom().sample(
        ["greedy", "routing", "pyvrp", "cluster", "alns", "detour"], 2
    )
    trial = uuid.uuid4().hex
    record = dict(
        id=trial,
        date=datetime.now(timezone.utc).isoformat(),
        case="city",
        methods=[left, right],
        plans=[alternatives[x][0]["plan"] for x in [left, right]],
        choice=None,
    )
    for plan in record["plans"]:
        if "errors" in evaluate("city", plan):
            raise ValueError("Invalid trial")
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{trial}.json").write_text(json.dumps(record), encoding="utf-8")
    return dict(id=trial, plans=record["plans"])


def vote(data, directory):
    trial = uuid.UUID(data["id"]).hex
    dest = directory / f"{trial}.json"
    if not dest.is_file() or data["choice"] not in ["A", "B", "tie", "unknown"]:
        raise ValueError("Invalid trial or choice")
    if data["role"] not in ["builder", "dispatcher", "simulation"] or data[
        "reason"
    ] not in ["data", "rule", "preference", "speed", "cost", "unknown"]:
        raise ValueError("Invalid provenance")
    with lock:
        record = json.loads(dest.read_text(encoding="utf-8"))
        if record["choice"] is not None:
            raise ValueError("Already answered")
        record.update(
            choice=data["choice"],
            role=data["role"],
            reason=data["reason"],
            answered=datetime.now(timezone.utc).isoformat(),
        )
        part = dest.with_suffix(".part")
        part.write_text(json.dumps(record, indent=2), encoding="utf-8")
        part.replace(dest)
    return dict(methods=record["methods"])


def save(data, directory):
    case = data["case"]
    before, after = data["before"], data["plan"]
    if data["method"] not in dataset(case)[2]["plans"]:
        raise ValueError("Unknown method")
    left, right = evaluate(case, before), evaluate(case, after)
    if "errors" in left or "errors" in right:
        raise ValueError("Invalid plan")
    stamp = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    record = dict(
        id=uuid.uuid4().hex,
        date=stamp,
        case=case,
        before=before,
        plan=after,
        reason=str(data.get("reason", ""))[:300],
        method=str(data["method"])[:24],
        left=left,
        right=right,
        delta_vnd=right["vnd"] - left["vnd"],
        delta_m=right["meters"] - left["meters"],
    )
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / (record["id"] + ".json")).open("x", encoding="utf-8") as out:
        json.dump(record, out, ensure_ascii=False, indent=2)
    return record


class Handler(BaseHTTPRequestHandler):
    def send(self, data, status=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in FILES:
            path = FILES[self.path]
            self.send(path.read_bytes(), mime=TYPES[path.suffix])
        elif self.path == "/cases":
            self.send({k: dataset(k)[2] for k in ("city", "fork", "shift")})
        elif self.path == "/history":
            records = []
            for path in EDITS.glob("*.json"):
                try:
                    row = json.loads(path.read_text(encoding="utf-8"))
                    if row["method"] in dataset(row["case"])[2]["plans"] and row.get(
                        "date"
                    ):
                        records.append(row)
                except (ValueError, KeyError, TypeError):
                    self.log_error("Skipped malformed revision %s", path.name)
            self.send(sorted(records, key=lambda r: r["date"], reverse=True))
        else:
            self.send({}, 404)

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not (
                0 < size <= 32768
                and self.headers.get_content_type() == "application/json"
            ):
                return self.send({}, 400)
            if self.headers.get("Origin") not in (
                None,
                f"http://127.0.0.1:{self.server.server_port}",
                f"http://localhost:{self.server.server_port}",
            ):
                return self.send({}, 403)
            data = json.loads(self.rfile.read(size))
            if self.path == "/evaluate":
                self.send(evaluate(data["case"], data["plan"]))
            elif self.path == "/inspect":
                self.send(inspect_plan(data["case"], data["plan"], data["job"]))
            elif self.path == "/blind":
                self.send(blind(TRIALS))
            elif self.path == "/vote":
                self.send(vote(data, TRIALS))
            elif self.path == "/save":
                self.send(save(data, EDITS))
            else:
                self.send({}, 404)
        except (KeyError, ValueError, TypeError, StopIteration) as exc:
            self.send({"error": str(exc)}, 400)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    with ThreadingHTTPServer(
        ("127.0.0.1", parser.parse_args().port), Handler
    ) as server:
        print(f"http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
