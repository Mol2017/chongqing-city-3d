"""Rebuild the offline road graph from adjacent OSM API 0.6 /map XML extracts.

    python -m cityagent.import_roads tile-*.osm

Each tile supplies complete ways and node references. Keep original IDs even at
coincident coordinates, since overpasses and at-grade junctions differ there.
"""

import argparse
import json
import xml.etree.ElementTree as ET

from shapely.geometry import LineString, box

from .ground import DATA, TERRAIN_BOUNDS, xy

WAY_KEYS = {
    "highway",
    "name",
    "name:en",
    "oneway",
    "junction",
    "lanes",
    "width",
    "turn:lanes",
    "turn:lanes:forward",
    "turn:lanes:backward",
    "footway",
    "crossing",
    "crossing:markings",
    "bridge",
    "tunnel",
    "covered",
    "layer",
    "service",
    "access",
    "area",
    "surface",
}
NODE_KEYS = {
    "highway",
    "crossing",
    "crossing:markings",
    "barrier",
    "amenity",
    "entrance",
    "noexit",
    "turning_radius",
}


def tags(element, keys):
    return {
        tag.get("k"): tag.get("v")
        for tag in element.findall("tag")
        if tag.get("k") in keys
    }


def extract(paths):
    nodes, ways, controls = {}, {}, {}
    for path in paths:
        tile = ET.parse(path).getroot()
        for n in tile.findall("node"):
            key = int(n.get("id"))
            nodes[key] = [
                round(v, 2) for v in xy(float(n.get("lat")), float(n.get("lon")))
            ]
            props = tags(n, NODE_KEYS)
            if props:
                controls[key] = props
        for w in tile.findall("way"):
            props = tags(w, WAY_KEYS)
            if "highway" in props:
                ways[int(w.get("id"))] = (
                    props,
                    [int(n.get("ref")) for n in w.findall("nd")],
                )
    extent = box(*TERRAIN_BOUNDS)
    ways = {
        k: v
        for k, v in ways.items()
        if len(v[1]) > 1 and extent.intersects(LineString([nodes[i] for i in v[1]]))
    }
    used = {i for props, refs in ways.values() for i in refs}
    return {
        "source": "© OpenStreetMap contributors, https://www.openstreetmap.org/copyright",
        "extent": TERRAIN_BOUNDS,
        "nodes": [[i, *nodes[i]] for i in sorted(used)],
        "ways": [[i, *ways[i]] for i in sorted(ways)],
        "controls": [[i, controls[i]] for i in sorted(used & controls.keys())],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tiles", nargs="+")
    graph = extract(parser.parse_args().tiles)
    (DATA / "road_network.json").write_text(
        json.dumps(graph, ensure_ascii=False, separators=(",", ":"))
    )
    print(
        len(graph["nodes"]),
        "nodes,",
        len(graph["ways"]),
        "ways,",
        len(graph["controls"]),
        "mapped features",
    )
