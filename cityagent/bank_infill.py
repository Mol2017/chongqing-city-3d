"""Prepare the optional CBMF riverbank extract; composing the checked-in extract needs no GIS reader.

    python -m cityagent.bank_infill /path/to/Chongqing.gdb

The extract is in the existing city's metre coordinate system. Source IDs and estimated heights
come from Yue Zheng et al., CBMF (2026), doi:10.5281/zenodo.18595960, CC BY 4.0.
"""
import json
import math
import sys
from pathlib import Path

from shapely import STRtree, affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from .ground import BBOX, DATA, KX, KY, LAT0, LON0, ROOT, TERRAIN_BOUNDS, poly_json
from .sdk import storeys_for
from .waterfront import corridor

CACHE = DATA / "bank_infill.json"
SOURCE = "https://doi.org/10.5281/zenodo.18595960"


def _archetype(use, height):
    if use == "Residential":
        return "residential_tower" if height >= 40 else "tenement"
    if use == "Commercial":
        return "office_tower" if height >= 40 else "midrise_commercial"
    return {"Education": "school", "Medical": "hospital", "Industrial": "industrial",
            "Government": "civic", "Public": "civic"}.get(use, "generic")


def specs():
    for row in json.loads(CACHE.read_text())["buildings"]:
        h = row["height"]
        archetype = _archetype(row["use"], h)
        levels = max(1, round(h / (3.1 if row["use"] == "Residential" else 3.8)))
        zone = {"name": "main", "polygon": row["footprint"], "base": 0., "top": h,
                "height_source": "cbmf", "storeys": storeys_for(0., h, levels)}
        yield {"id": row["id"], "tier": "base", "bank": row["bank"], "archetype": archetype,
               "site": {"origin": row["origin"], "ground_z": row["ground_z"], "footprint": row["footprint"]},
               "massing": [zone]}


def prepare(path):
    import numpy as np
    import pyogrio
    from .compose import Ground

    district = json.loads((DATA / "district.json").read_text())
    wet = unary_union([Polygon(p["outer"], p["inners"]) for p in district["water"]])
    land = box(*TERRAIN_BOUNDS).difference(wet)
    seeds = {"江北": Point(-900, 2600), "南岸": Point(1800, -1200)}
    banks = {k: next(poly for poly in land.geoms if poly.contains(seed)) for k, seed in seeds.items()}
    ways = district["ways"]
    routes = [LineString(w["pts"]) for w in ways if corridor(w) in ("北滨一路", "北滨二路", "南滨路")]
    swath = unary_union(routes).buffer(550)
    occupied = []
    for f in (ROOT / "buildings").glob("*/spec.json"):
        s = json.loads(f.read_text())["site"]
        p = s["footprint"]
        occupied.append(affinity.translate(Polygon(p["outer"], p["inners"]), *s["origin"]).buffer(2.5))
    for way in ways:
        if way["kind"] != "road" or way["tunnel"] or way["class"] not in ("trunk", "primary", "secondary", "tertiary", "residential"):
            continue
        width = (way.get("lanes") or 2) * 3.25
        occupied.append(LineString(way["pts"]).buffer(width / 2 + 1.5))
    occupied = STRtree(occupied)

    south, west, north, east = BBOX
    frame = pyogrio.read_dataframe(path, layer="chongqing_result", bbox=(west, south, east, north),
                                  columns=["ID", "Height", "class_pred"])
    if frame.crs.to_epsg() != 4326:
        raise ValueError(f"Expected WGS84 coordinates, got {frame.crs}")
    ground = Ground()
    candidates = []
    for row in frame.itertuples():
        if not math.isfinite(row.Height) or row.Height < 3:
            continue
        geom = affinity.affine_transform(row.geometry, [KX, 0, 0, KY, -LON0*KX, -LAT0*KY])
        parts = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        for n, poly in enumerate(parts):
            if not poly.is_valid or poly.area < 110 or not swath.covers(poly.centroid):
                continue
            poly = poly.simplify(.7, preserve_topology=True)
            bank = next((name for name, b in banks.items() if b.covers(poly)), None)
            if not bank or len(occupied.query(poly, predicate="intersects")):
                continue
            ring = np.array(poly.exterior.coords)
            z = ground.z(ring[:, 0], ring[:, 1])
            if z.min() <= ground.level or np.ptp(z) > row.Height * .85:
                continue
            ox, oy = poly.centroid.coords[0]
            bid = f"cbmf-{int(row.ID)}" + (f"-{n}" if n else "")
            candidates.append((poly, {"id": bid, "bank": bank, "use": row.class_pred, "height": round(row.Height, 2),
                                       "origin": [round(ox, 2), round(oy, 2)], "ground_z": round(float(z.min()), 2),
                                       "footprint": poly_json(poly, ox, oy)}))
    # Keep larger footprints first if the supplemental source has intersecting records.
    candidates.sort(key=lambda item: (-item[0].area, item[1]["id"]))
    tree = STRtree([p for p, _ in candidates])
    accepted = set()
    for i, (poly, _) in enumerate(candidates):
        if not any(j in accepted and poly.intersection(candidates[j][0]).area > 2
                   for j in tree.query(poly)):
            accepted.add(i)
    buildings = sorted((candidates[i][1] for i in accepted), key=lambda b: b["id"])
    result = {"source": SOURCE, "license": "CC BY 4.0", "credit": "Zheng et al. (2026), CBMF",
              "corridor_radius_m": 550, "minimum_footprint_m2": 110, "buildings": buildings}
    CACHE.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    print({name: sum(b["bank"] == name for b in buildings) for name in banks})


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
