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

from . import dongshuimen_head, quarters
from .ground import BBOX, DATA, KX, KY, LAT0, LON0, ROOT, TERRAIN_BOUNDS, poly_json
from .sdk import storeys_for
from .waterfront import corridor

CACHE = DATA / "bank_infill.json"
SOURCE = "https://doi.org/10.5281/zenodo.18595960"
# Distances are measured from the mapped rivers, independently of the road network.
FRONTAGE_M = 400
NEIGHBOURHOOD_M = 760
SKYLINE_M = 1000


def _archetype(use, height):
    if use == "Residential":
        return "residential_tower" if height >= 40 else "tenement"
    if use == "Commercial":
        return "office_tower" if height >= 40 else "midrise_commercial"
    return {"Education": "school", "Medical": "hospital", "Industrial": "industrial",
            "Government": "civic", "Public": "civic"}.get(use, "generic")


def specs():
    # Preserve the source extract while respecting the newer mapped open-air parking area.
    parking = Polygon(json.loads((DATA / "theatre_grounds.json").read_text())["features"]["parking"]["outer"])
    near_parking = parking.envelope.buffer(50)
    rows = {r["id"]: r for r in json.loads(CACHE.read_text())["buildings"]}
    jiangbei = json.loads((DATA / "jiangbeizui_blocks.json").read_text())
    theatre_blocks = json.loads((DATA / "jiangbei_theatre_buildings.json").read_text())
    for additions in (quarters.extract()["extra_buildings"],
                      json.loads((DATA / "danzishi_blocks.json").read_text())["buildings"],
                      jiangbei["buildings"],
                      theatre_blocks["buildings"],
                      json.loads((DATA / "nanan_confluence_buildings.json").read_text())["buildings"]):
        for extra in additions:
            rows.setdefault(extra["id"], extra)
    for bid in (*jiangbei["replaced_cbmf"], *theatre_blocks["replaced_cbmf"]):
        rows.pop(bid, None)
    for bid, outline in dongshuimen_head.survey()["outlines"].items():
        if bid in rows:
            if outline is None:
                del rows[bid]
            else:
                rows[bid].update(outline)
    for row in rows.values():
        if near_parking.covers(Point(row["origin"])):
            footprint = affinity.translate(Polygon(row["footprint"]["outer"], row["footprint"]["inners"]), *row["origin"])
            if footprint.intersection(parking).area > .7 * footprint.area:
                continue
        h = row["height"]
        use = row.get("mapped_use", row["use"])
        archetype = _archetype(use, h)
        # Production halls have high service bays below their clerestories.
        floor_height = 3.1 if use == "Residential" else 3.8
        if "hall_roof" in row:
            floor_height = 7.5
        levels = max(1, round(h / floor_height))
        zone = {"name": "main", "polygon": row["footprint"], "base": 0., "top": h,
                "height_source": row.get("height_source", "cbmf"), "storeys": storeys_for(0., h, levels)}
        site = {"origin": row["origin"], "ground_z": row["ground_z"], "footprint": row["footprint"]}
        spec = {"id": row["id"], "tier": "base", "bank": row["bank"], "archetype": archetype,
                "site": site, "massing": [zone]}
        if "outline_source" in row:
            spec["outline_source"] = row["outline_source"]
        if "grade" in row:
            site["grade"] = row["grade"]
        if "slope_frontage" in row:
            spec["slope_frontage"] = row["slope_frontage"]
        if "quarter" in row:
            spec["quarter"] = row["quarter"]
            site["footing_depth"] = row["footing_depth"]
            if "hall_roof" in row:
                spec["hall_roof"] = row["hall_roof"]
        yield spec


def prepare(path):
    import numpy as np
    import pyogrio
    from .compose import Ground

    district = json.loads((DATA / "district.json").read_text())
    waters = [Polygon(p["outer"], p["inners"]) for p in district["water"]]
    wet = unary_union(waters)
    river = max(waters, key=lambda p: p.area)
    land = box(*TERRAIN_BOUNDS).difference(wet)
    seeds = {"江北": Point(-900, 2600), "南岸": Point(1800, -1200), "渝中": Point(-600, 0)}
    banks = {k: next(poly for poly in land.geoms if poly.contains(seed)) for k, seed in seeds.items()}
    ways = district["ways"]
    routes = [LineString(w["pts"]) for w in ways if corridor(w) in ("北滨一路", "北滨二路", "南滨路")]
    original_corridors = unary_union(routes).buffer(550)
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
            if not poly.is_valid or poly.area < 65:
                continue
            area, centre = poly.area, poly.centroid
            river_distance = river.distance(centre)
            in_corridor = area >= 110 and original_corridors.covers(centre)
            extended = (river_distance <= FRONTAGE_M or
                        (river_distance <= NEIGHBOURHOOD_M and area >= 160) or
                        (river_distance <= SKYLINE_M and area >= 320 and row.Height >= 48))
            if not in_corridor and not extended:
                continue
            poly = poly.simplify(.7, preserve_topology=True)
            bank = next((name for name, b in banks.items() if b.covers(poly)), None)
            original = in_corridor and bank in ("江北", "南岸")
            if not bank or not (original or extended) or len(occupied.query(poly, predicate="intersects")):
                continue
            ring = np.array(poly.exterior.coords)
            z = ground.z(ring[:, 0], ring[:, 1])
            if z.min() <= ground.level or np.ptp(z) > row.Height * .85:
                continue
            ox, oy = poly.centroid.coords[0]
            bid = f"cbmf-{int(row.ID)}" + (f"-{n}" if n else "")
            candidates.append((poly, original, {"id": bid, "bank": bank, "use": row.class_pred, "height": round(row.Height, 2),
                                       "origin": [round(ox, 2), round(oy, 2)], "ground_z": round(float(z.min()), 2),
                                       "footprint": poly_json(poly, ox, oy)}))
    # Resolve the original corridor set first, so opening up smaller plots and a third
    # bank cannot displace an established building. Within each pass prefer larger outlines.
    candidates.sort(key=lambda item: (not item[1], -item[0].area, item[2]["id"]))
    tree = STRtree([p for p, _, _ in candidates])
    accepted = set()
    for i, (poly, _, _) in enumerate(candidates):
        if not any(j in accepted and poly.intersection(candidates[j][0]).area > 2
                   for j in tree.query(poly)):
            accepted.add(i)
    buildings = sorted((candidates[i][2] for i in accepted), key=lambda b: b["id"])
    result = {"source": SOURCE, "license": "CC BY 4.0", "credit": "Zheng et al. (2026), CBMF",
              "corridor_radius_m": 550, "frontage_radius_m": FRONTAGE_M,
              "neighbourhood_radius_m": NEIGHBOURHOOD_M, "skyline_radius_m": SKYLINE_M,
              "minimum_footprint_m2": 65, "buildings": buildings}
    CACHE.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    print({name: sum(b["bank"] == name for b in buildings) for name in banks})


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
