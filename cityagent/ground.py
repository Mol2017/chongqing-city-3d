"""Stage 1, grounding: OSM + elevation -> district.json and one draft spec.json per building.

    python -m cityagent.ground            # deterministic, no LLM

The draft spec fixes L0 (site), L1 (massing zones) and L2 (storeys). Mapped building
parts become `mass` zones at their own heights; the rest of the footprint becomes a
`fill` zone. Heights come from the height tag, else levels, else a default that is
marked `height_source: default` so a reviser agent can correct it.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, map_coordinates
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.ops import polygonize, unary_union

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
LAT0, LON0 = 29.561, 106.579
BBOX = (29.538, 106.548, 29.594, 106.614)   # both rivers and all four banks (was the peninsula core only)
KX = 111320.0 * math.cos(math.radians(LAT0))
KY = 110540.0
TERRAIN_BOUNDS = (-3200.0, -2800.0, 3600.0, 3900.0)   # x0, y0, x1, y1: a margin around the district
CELL = 20.0

# several OSM footprints that are one real complex -> one program
GROUPS = {
    "raffles_city": {
        "name": "Raffles City Chongqing", "name_zh": "重庆来福士",
        "near": (434.0, 748.0, 450.0),
        "members": ["Tower 1", "Tower 2", "Tower 3 South", "Tower 3 North", "Tower 4 North", "Tower 4 South",
                    "Tower 5", "Tower 6", "The Crystal", "Raffles City Chongqing"],
    },
}


def xy(lat, lon):
    return ((lon - LON0) * KX, (lat - LAT0) * KY)


def ring(geom):
    return [xy(p["lat"], p["lon"]) for p in geom]


def num(v):
    if v is None:
        return None
    try:
        return float(str(v).replace("m", "").split(";")[0].strip())
    except ValueError:
        return None


# ----------------------------------------------------------------------------- terrain

def load_terrain(bounds=TERRAIN_BOUNDS):
    z = 13
    tiles = sorted(DATA.glob("terrain/13_*.png"))
    xs = sorted({int(t.stem.split("_")[1]) for t in tiles})
    ys = sorted({int(t.stem.split("_")[2]) for t in tiles})
    mosaic = np.zeros((len(ys) * 256, len(xs) * 256))
    for t in tiles:
        _, X, Y = t.stem.split("_")
        a = np.asarray(Image.open(t).convert("RGB"), dtype=float)
        h = a[:, :, 0] * 256 + a[:, :, 1] + a[:, :, 2] / 256 - 32768
        mosaic[(int(Y) - ys[0]) * 256:(int(Y) - ys[0] + 1) * 256, (int(X) - xs[0]) * 256:(int(X) - xs[0] + 1) * 256] = h
    n = 2 ** z

    def px(lat, lon):
        fx = (lon + 180) / 360 * n
        fy = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n
        return (fx - xs[0]) * 256, (fy - ys[0]) * 256

    gx = np.arange(bounds[0], bounds[2] + 1, CELL)
    gy = np.arange(bounds[1], bounds[3] + 1, CELL)
    X, Y = np.meshgrid(gx, gy)
    col, row = px(Y / KY + LAT0, X / KX + LON0)
    Z = map_coordinates(mosaic, [row, col], order=1, mode="nearest")
    return gx, gy, Z


class Terrain:
    def __init__(self, gx, gy, Z):
        self.gx, self.gy, self.Z = gx, gy, Z

    def at(self, x, y):
        c = (np.asarray(x, float) - self.gx[0]) / CELL
        r = (np.asarray(y, float) - self.gy[0]) / CELL
        return map_coordinates(self.Z, [np.atleast_1d(r), np.atleast_1d(c)], order=1, mode="nearest")

    def under(self, poly):
        b = poly.bounds
        pts = [poly.representative_point().coords[0], poly.centroid.coords[0]] + list(poly.exterior.coords)
        for x in np.arange(b[0], b[2], 8.0):
            for y in np.arange(b[1], b[3], 8.0):
                if poly.contains(Point(x, y)):
                    pts.append((x, y))
        p = np.asarray(pts)
        return self.at(p[:, 0], p[:, 1])


def build_terrain(water_poly, bounds=TERRAIN_BOUNDS):
    gx, gy, Z = load_terrain(bounds)
    raw = Z.copy()
    X, Y = np.meshgrid(gx, gy)
    from shapely import contains_xy
    wet = contains_xy(water_poly, X, Y) if water_poly is not None else np.zeros_like(Z, bool)
    from scipy.ndimage import label
    lab, _ = label(wet)                       # ponds and fountains are not the river: leave their ground alone
    sizes = np.bincount(lab.ravel()); sizes[0] = 0
    wet = np.isin(lab, np.nonzero(sizes >= 400)[0])
    level = float(np.median(raw[wet])) if wet.any() else float(np.percentile(raw, 3))
    if (DATA / "terrain.npz").exists():      # keep the river level stable when the district grows
        level = float(np.load(DATA / "terrain.npz")["water_level"])
    # the DSM includes towers: smooth them out, then pin water and banks
    Z = gaussian_filter(Z, 2.2)
    Z = np.where(wet, level - 6.0, np.maximum(Z, level + 1.5))
    Z = gaussian_filter(Z, 0.8)
    Z = np.where(wet, np.minimum(Z, level - 2.0), np.maximum(Z, level + 0.8))
    return Terrain(gx, gy, Z), level


# ----------------------------------------------------------------------------- OSM

def polygons_of(e):
    """OSM way/relation -> list of shapely polygons in district coordinates."""
    if e["type"] == "way":
        r = ring(e["geometry"])
        if len(r) < 4:
            return []
        p = Polygon(r)
        return [p] if p.is_valid and p.area > 4 else [q for q in _fix(p)]
    outers = [LineString(ring(m["geometry"])) for m in e["members"] if m.get("role") != "inner" and m.get("geometry")]
    inners = [LineString(ring(m["geometry"])) for m in e["members"] if m.get("role") == "inner" and m.get("geometry")]
    op = list(polygonize(unary_union(outers))) if outers else []
    ip = list(polygonize(unary_union(inners))) if inners else []
    if not op and ip:           # mapped with every ring as "inner": treat them as separate blocks
        return [p for p in ip if p.area > 4]
    out = []
    for o in op:
        holes = [i for i in ip if o.contains(i.representative_point())]
        p = o.difference(unary_union(holes)) if holes else o
        out += _fix(p)
    return out


def _fix(p):
    p = p.buffer(0)
    geoms = p.geoms if isinstance(p, MultiPolygon) else [p]
    return [g for g in geoms if g.geom_type == "Polygon" and g.area > 4]


def default_height(osm_id, area, tags):
    """No height on the map: a stable guess from footprint size. Yuzhong is dense
    and tall, so mid-size footprints default to slab/tower blocks."""
    h = int(hashlib.md5(str(osm_id).encode()).hexdigest()[:6], 16) / 0xFFFFFF
    kind = tags.get("building", "yes")
    if kind in ("temple", "shrine", "church", "pavilion", "gatehouse", "roof", "kiosk", "hut", "shed", "garage"):
        return 3.0 + 6.0 * h, 1 + int(h * 2)
    if tags.get("historic") or tags.get("heritage"):
        return 7.0 + 6.0 * h, 2 + int(h * 2)
    if area < 120:
        lv = 2 + int(h * 5)
    elif area < 400:
        lv = 6 + int(h * 9)
    elif area < 1200:
        lv = 9 + int(h * 22)
    elif area < 4000:
        lv = 6 + int(h * 24)
    else:
        lv = 4 + int(h * 5)      # very large plan = podium / mall / station
    return 4.5 + (lv - 1) * 3.1, lv


from .sdk import storeys_for  # noqa: E402


def poly_json(p, ox=0.0, oy=0.0):
    f = lambda cs: [[round(x - ox, 2), round(y - oy, 2)] for x, y in list(cs)[:-1]]
    return {"outer": f(p.exterior.coords), "inners": [f(i.coords) for i in p.interiors]}


def zone_from(name, poly, tags, osm_id, ox, oy, kind, base_hint=0.0):
    h, lv, mh = num(tags.get("height")), num(tags.get("building:levels")), num(tags.get("min_height"))
    base = mh if mh is not None else (num(tags.get("building:min_level")) or 0) * 3.5
    if h is not None:
        top, src = h, "tag:height"
    elif lv is not None:
        # building:levels counts from the ground, including the levels below min_level
        top, src = max(4.5 + max(lv - 1, 0) * 3.3, base + 3.0), "tag:levels"
        lv = max(lv - round(base / 3.5), 1) if base > 0 else lv
    else:
        top, lv = default_height(osm_id, poly.area, tags)
        top += base
        src = "default"
    return {"name": name, "kind": kind, "certain": src != "default", "height_source": src,
            "polygon": poly_json(poly, ox, oy), "base": round(base, 2), "top": round(top, 2),
            "storeys": storeys_for(base, top, lv if src != "tag:height" or lv else None)}


def main():
    els, seen = [], set()
    for name in ("osm_raw.json", "osm_extra.json", "osm_banks.json"):
        if (DATA / name).exists():
            for e in json.loads((DATA / name).read_text())["elements"]:
                if (e["type"], e["id"]) not in seen:
                    seen.add((e["type"], e["id"]))
                    els.append(e)

    # ---- water
    wpolys = []
    for e in els:
        t = e.get("tags", {})
        if t.get("natural") == "water" or t.get("waterway") == "riverbank":
            wpolys += polygons_of(e)
    water = unary_union(wpolys) if wpolys else None
    terrain, level = build_terrain(water)
    np.savez_compressed(DATA / "terrain.npz", gx=terrain.gx, gy=terrain.gy, Z=terrain.Z.astype(np.float32), water_level=level)

    # ---- buildings
    S, W, N, E = BBOX
    (x0, y0), (x1, y1) = xy(S, W), xy(N, E)
    blds, parts = [], []
    for e in els:
        t = e.get("tags", {})
        if "building:part" in t and "building" not in t:
            for p in polygons_of(e):
                parts.append((e, p))
        elif "building" in t and t["building"] not in ("no",):
            ps = polygons_of(e)
            for k, p in enumerate(sorted(ps, key=lambda q: -q.area)):
                c = p.centroid
                if x0 <= c.x <= x1 and y0 <= c.y <= y1:
                    blds.append({"e": e, "poly": p, "id": f"{e['type'][0]}{e['id']}" + (f"_{k}" if k else ""), "tags": t})
    # drop footprints fully covered by a bigger one of the same kind (duplicates)
    by_name = {}
    for b in blds:
        for key in (b["tags"].get("name:en"), b["tags"].get("name")):
            if key:
                by_name.setdefault(key, []).append(b)

    grouped = set()
    specs = []
    out_dir = ROOT / "buildings"
    out_dir.mkdir(exist_ok=True)

    def site(poly_union):
        c = poly_union.centroid
        zs = terrain.under(poly_union.convex_hull)
        return c.x, c.y, float(zs.min()), float(zs.max())

    for gid, g in GROUPS.items():
        members = []
        for m in g["members"]:
            for b in by_name.get(m, []):
                cx, cy, rad = g["near"]
                if id(b) not in grouped and math.hypot(b["poly"].centroid.x - cx, b["poly"].centroid.y - cy) < rad:
                    grouped.add(id(b))
                    members.append((m, b))
        if not members:
            continue
        u = unary_union([b["poly"] for _, b in members])
        ox, oy, zmin, zmax = site(u)
        zones = []
        for m, b in members:
            zn = m.lower().replace(" ", "_").replace("raffles_city_chongqing", "podium")
            zones.append(zone_from(zn, b["poly"], b["tags"], b["id"], ox, oy, "mass"))
        hull = u.convex_hull if isinstance(u, MultiPolygon) else u
        specs.append({"id": gid, "name": g["name"], "name_zh": g.get("name_zh"), "tier": "landmark",
                      "osm": [{"id": b["id"], "tags": b["tags"]} for _, b in members],
                      "site": {"footprint": poly_json(hull, ox, oy), "origin": [round(ox, 2), round(oy, 2)],
                               "ground_z": round(zmin, 2), "terrain_range": [round(zmin, 1), round(zmax, 1)],
                               "member_footprints": {z["name"]: z["polygon"] for z in zones}},
                      "massing": zones})

    for b in blds:
        if id(b) in grouped:
            continue
        p, t = b["poly"], b["tags"]
        ox, oy, zmin, zmax = site(p)
        own = [(e, q) for e, q in parts if p.buffer(1.0).contains(q.representative_point())]
        zones = []
        if own:
            covered = unary_union([q for _, q in own])
            for k, (e, q) in enumerate(sorted(own, key=lambda eq: -eq[1].area)):
                tg = dict(e["tags"])
                zones.append(zone_from(f"part{k + 1}", q, tg, e["id"], ox, oy, "mass"))
            rest = p.difference(covered.buffer(0.3))
            for k, q in enumerate(_fix(rest)):
                if q.area > 25:
                    zones.append(zone_from(f"fill{k + 1}", q, {kk: v for kk, v in t.items() if kk not in ("height",)}, b["id"], ox, oy, "fill"))
        if not zones:
            zones = [zone_from("main", p, t, b["id"], ox, oy, "mass")]
        name = t.get("name:en") or t.get("name")
        specs.append({"id": b["id"], "name": name, "name_zh": t.get("name:zh") or t.get("name"), "tier": "base",
                      "osm": [{"id": b["id"], "tags": t}],
                      "site": {"footprint": poly_json(p, ox, oy), "origin": [round(ox, 2), round(oy, 2)],
                               "ground_z": round(zmin, 2), "terrain_range": [round(zmin, 1), round(zmax, 1)],
                               "area_m2": round(p.area, 1)},
                      "massing": zones})

    for s in specs:
        d = out_dir / s["id"]
        d.mkdir(exist_ok=True)
        f = d / "spec.json"
        if f.exists():      # keep tier / revisions made by agents; only refresh the draft copy
            (d / "spec.draft.json").write_text(json.dumps(s, indent=1, ensure_ascii=False))
        else:
            f.write_text(json.dumps(s, indent=1, ensure_ascii=False))
            (d / "spec.draft.json").write_text(json.dumps(s, indent=1, ensure_ascii=False))

    # ---- linear features for the deterministic road / rail / bridge layer
    ways = []
    for e in els:
        t = e.get("tags", {})
        if e["type"] != "way" or not e.get("geometry"):
            continue
        kind = None
        if "highway" in t:
            kind = "road"
        elif t.get("railway") in ("monorail", "light_rail", "subway", "rail"):
            kind = "rail"
        elif "aerialway" in t:
            kind = "aerialway"
        elif t.get("man_made") == "bridge":
            kind = "bridge_area"
        if kind:
            if kind == "bridge_area":
                t = dict(t); t.setdefault("highway", "")
            coords = ring(e["geometry"])
            if t.get("oneway") == "-1":
                coords = list(reversed(coords))
            ways.append({"id": e["id"], "kind": kind, "class": t.get("highway") or t.get("railway") or t.get("aerialway") or "",
                         "name": t.get("name:en") or t.get("name"), "bridge": t.get("bridge") in ("yes", "viaduct", "cable_stayed", "suspension") or "bridge" in t and t["bridge"] != "no",
                         "tunnel": t.get("tunnel") not in (None, "no"), "layer": int(num(t.get("layer")) or 0),
                         "oneway": t.get("oneway") in ("yes", "1", "true", "-1"),
                         "lanes": num(t.get("lanes")), "pts": [[round(a, 1), round(b_, 1)] for a, b_ in coords]})
    wj = []
    if water is not None:
        tb = TERRAIN_BOUNDS
        clip = Polygon([(tb[0], tb[1]), (tb[2], tb[1]), (tb[2], tb[3]), (tb[0], tb[3])])
        for g in _fix(water.intersection(clip)):
            wj.append(poly_json(g.simplify(3)))
    (DATA / "district.json").write_text(json.dumps({
        "origin": {"lat": LAT0, "lon": LON0}, "bbox": BBOX, "extent": [[x0, y0], [x1, y1]],
        "water_level": round(level, 2), "ways": ways, "water": wj}, ensure_ascii=False))
    idx = [{"id": s["id"], "name": s["name"], "name_zh": s.get("name_zh"), "tier": s["tier"], "origin": s["site"]["origin"],
            "ground_z": s["site"]["ground_z"], "area": round(sum(Polygon(z["polygon"]["outer"]).area for z in s["massing"]), 0),
            "top": max(z["top"] for z in s["massing"]), "levels": max(len(z["storeys"]) for z in s["massing"]),
            "height_source": sorted({z["height_source"] for z in s["massing"]}), "tags": s["osm"][0]["tags"]} for s in specs]
    core = DATA / "index_core.json"       # the first grounding pass (peninsula core) keeps its own index
    if core.exists():
        old = {i["id"] for i in json.loads(core.read_text())}
        (DATA / "index_banks.json").write_text(json.dumps([i for i in idx if i["id"] not in old], indent=0, ensure_ascii=False))
    else:
        (DATA / "index.json").write_text(json.dumps(idx, indent=0, ensure_ascii=False))
    print(f"{len(specs)} specs, {len(ways)} ways, water level {level:.1f} m, terrain {terrain.Z.min():.0f}..{terrain.Z.max():.0f} m")
    return specs


if __name__ == "__main__":
    main()
