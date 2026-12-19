"""Extract coarse road and river context for the offline map."""

import json

import osmium as osm
from shapely.geometry import LineString

from experiments.r8_report import OUT, ROOT


def build():
    ways = (
        osm.FileProcessor(str(ROOT / "data/vietnam.osm.pbf"))
        .with_locations()
        .with_filter(osm.filter.EntityFilter(osm.osm.WAY))
        .with_filter(
            osm.filter.TagFilter(
                *[
                    ("highway", v)
                    for v in ("motorway", "trunk", "primary", "secondary")
                ],
                ("waterway", "river"),
            )
        )
    )
    base = [[], [], []]
    for way in ways:
        if len(way.nodes) < 2 or not way.nodes[0].location.valid():
            continue
        p = way.nodes[0]
        if not (105.4 < p.lon < 107.7 and 9.7 < p.lat < 11.4):
            continue
        coords = [(p.lon, p.lat) for p in way.nodes if p.location.valid()]
        if len(coords) < 2:
            continue
        layer = (
            0
            if way.tags.get("waterway")
            else 1
            if way.tags.get("highway") == "secondary"
            else 2
        )
        base[layer].append(
            [
                round(v * 100000)
                for p in LineString(coords)
                .simplify(0.00018, preserve_topology=False)
                .coords
                for v in p
            ]
        )
    (OUT / "base.json").write_text(json.dumps(base, separators=(",", ":")))


if __name__ == "__main__":
    build()
