"""Freeze 15-customer slices of the R1 experiments for offline R5 and R7."""

import json

from vrp.r1.osrm import Client
from vrp.r2.bench import ASSETS, ROOT


def cached_day(area, seed):
    source = json.loads(
        (ROOT / f"runs/r1/{area}-50-{seed}/result.json").read_text(encoding="utf-8")
    )

    def fail(url):
        raise ValueError("R1 cache missing")

    table = Client("http://offline", source["graph"], request=fail).table(
        list(map(tuple, source["points"])), ROOT / "cache/r1"
    )
    return dict(
        meters=[r[:16] for r in table.meters[:16]],
        seconds=[r[:16] for r in table.seconds[:16]],
        positions=source["points"][:16],
        map=source["graph"]["map"],
        attribution="© OpenStreetMap contributors",
    )


if __name__ == "__main__":
    days = {
        f"{area}-{s}": cached_day(area, s)
        for area in ("urban", "dense", "spread")
        for s in (42, 43, 44)
    }
    days["mixed-42"] = cached_day("mixed", 42)
    (ASSETS / "days.json").write_text(
        json.dumps(days, ensure_ascii=False), encoding="utf-8"
    )
