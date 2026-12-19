"""Clip the local OSM extract into an offline reference map for the city demo."""

import json
from pathlib import Path

import osmium as osm
from shapely import box, from_wkb
from shapely.geometry import mapping

WINDOW = box(106.637, 10.741, 106.736, 10.828)


def main():
    layers = {
        name: [] for name in ["water", "green", "canal", "street", "local", "major"]
    }
    factory = osm.geom.WKBFactory()
    source = osm.FileProcessor("data/vietnam.osm.pbf").with_locations(
        "sparse_mem_array"
    )
    source.with_areas(
        osm.filter.KeyFilter("natural", "water", "waterway", "landuse", "leisure")
    )
    source.with_filter(osm.filter.EntityFilter(osm.osm.WAY | osm.osm.AREA))
    source.with_filter(
        osm.filter.KeyFilter(
            "highway", "waterway", "natural", "landuse", "leisure", "water"
        )
    )
    for obj in source:
        tags = obj.tags
        if obj.is_way():
            kind = tags.get("highway")
            if kind in (
                "motorway",
                "trunk",
                "primary",
                "secondary",
                "motorway_link",
                "primary_link",
            ):
                layer = "major"
            elif kind in ("tertiary", "unclassified", "secondary_link", "trunk_link"):
                layer = "local"
            elif kind in ("residential", "living_street", "service"):
                layer = "street"
            elif tags.get("waterway") in ("canal", "river", "stream"):
                layer = "canal"
            else:
                continue
            if not obj.nodes or not obj.nodes[0].location.valid():
                continue
            first = obj.nodes[0]
            if not (106.60 < first.lon < 106.78 and 10.70 < first.lat < 10.88):
                continue
            try:
                geom = from_wkb(factory.create_linestring(obj))
            except RuntimeError:
                continue
        else:
            if (
                tags.get("natural") == "water"
                or tags.get("water")
                or tags.get("waterway") == "riverbank"
            ):
                layer = "water"
            elif tags.get("leisure") in ("park", "garden", "pitch") or tags.get(
                "landuse"
            ) in ("grass", "forest", "cemetery"):
                layer = "green"
            else:
                continue
            try:
                geom = from_wkb(factory.create_multipolygon(obj))
            except RuntimeError:
                continue
        if not WINDOW.intersects(geom):
            continue
        if not geom.is_valid:
            geom = geom.buffer(0)
        cropped = WINDOW.intersection(geom).simplify(0.000055)
        for piece in getattr(cropped, "geoms", [cropped]):
            if piece.geom_type not in ("LineString", "Polygon") or piece.is_empty:
                continue
            coords = mapping(piece)["coordinates"]
            if piece.geom_type == "Polygon":
                coords = coords[0]
            layers[layer].append([[round(x, 5), round(y, 5)] for x, y in coords])
    print({key: len(paths) for key, paths in layers.items()})
    Path("cases/r2/base.json").write_text(
        json.dumps(layers, separators=(",", ":")), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
