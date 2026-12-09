"""Hillside building aprons, mapped stairways and planting in the waterfront blocks."""

from functools import lru_cache

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from . import jiangbei, quarters, sdk, waterfront

WAREHOUSE_YARD = box(1158, 791, 1239, 893)


@lru_cache(maxsize=1)
def planted_land():
    source = quarters.extract()
    wooded = source.get("hillside_cover", {}).get("wood", [])
    gardens = unary_union(
        [Polygon(p["outer"], p.get("inners", [])).buffer(0) for p in [*source["gardens"], *wooded]]
    )
    housing = unary_union([p for p, style, _ in quarters.areas() if style == "housing"])
    return gardens, housing


@lru_cache(maxsize=1)
def nanshan_grove():
    patches = quarters.extract().get("nanshan_grove", {}).get("wood", [])
    return unary_union([Polygon(p["outer"], p["inners"]) for p in patches])


@lru_cache(maxsize=1)
def bare_hillside():
    cover = quarters.extract().get("hillside_cover", {})
    return unary_union([Polygon(p["outer"], p["inners"]) for p in cover.get("bare", [])])


def tint(x, y, color):
    # Use actual park outlines and the open courts between mapped housing blocks.
    gardens, housing = planted_land()
    green = (shapely.contains_xy(gardens, x, y) | shapely.contains_xy(jiangbei.park_outlines(), x, y)
             | shapely.contains_xy(nanshan_grove(), x, y))
    courts = shapely.contains_xy(housing, x, y)
    bare = shapely.contains_xy(bare_hillside(), x, y)
    color = np.where(bare[..., None], color * 0.24 + np.array([0.53, 0.445, 0.345]) * 0.76, color)
    return np.where(
        green[..., None],
        color * 0.34 + np.array([0.40, 0.48, 0.35]) * 0.66,
        np.where(courts[..., None], color * 0.67 + np.array([0.48, 0.49, 0.39]) * 0.33, color),
    )


def build(g, ways, obstacles, specs, widths):
    gardens, housing = planted_land()
    tile = unary_union(
        [gardens, housing, WAREHOUSE_YARD, nanshan_grove()] + [p for p, _, _ in quarters.areas()]
    )
    near_tile = tile.buffer(6)
    market = WAREHOUSE_YARD.buffer(50).union(
        unary_union(
            [p for p, style, _ in quarters.areas() if style in ("oldstreet", "retail")]
        )
    )
    source_roads = []
    stairs = []
    for w in ways:
        if w["kind"] != "road" or w.get("tunnel"):
            continue
        line = LineString(w["pts"])
        if not line.intersects(near_tile):
            continue
        width = widths.get(w["class"], 5)
        if waterfront.corridor(w):
            width = (w.get("lanes") or 2) * 3.25 + 7
        source_roads.append(line.buffer(width / 2 + 0.6))
        if w["class"] == "steps" and not w.get("bridge") and line.intersects(market):
            stairs.append((line, width))
    road_index = STRtree(source_roads)
    excluded = STRtree([Polygon(r).buffer(0) for r in quarters.extract()["reserved"]])
    floor_tints = ("#aba18c", "#b1aa96", "#999482")
    parts = []
    stats = {"nanshan_trees": 0, "courtyard_trees": 0, "terraces": 0, "hillside_stairs": 0}
    rng = np.random.default_rng(1225419204)
    for polygon, gz, style in specs:
        # A narrow apron follows the outside of the true footprint. Courtyards
        # stay open, and adjacent building aprons stop at public rights of way.
        edge = polygon.buffer(1.65 if style == "warehouse" else 1.20, join_style=2)
        near = road_index.query(edge, predicate="intersects")
        neighbours = [
            q
            for q in obstacles.geometries.take(obstacles.query(edge))
            if not q.equals(polygon)
        ]
        cut = unary_union(neighbours + list(road_index.geometries.take(near)))
        paving = edge.difference(polygon).difference(cut)
        for patch in sdk._as_polys(paving):
            if patch.area < 1.0:
                continue
            mesh = sdk.extrude(patch.segmentize(2.5), 1.0)
            xy = mesh.vertices[:, :2]
            terrain = g.z(*xy.T)
            upper = mesh.vertices[:, 2] > 0.5
            top = np.clip(gz - 0.025, terrain + 0.085, terrain + 2.1)
            mesh.vertices[:, 2] = np.where(upper, top, terrain - 0.30)
            parts.append((mesh, sdk.hex_color(floor_tints[int(rng.integers(3))]), 0))
        if not paving.is_empty:
            stats["terraces"] += 1
    for line, width in stairs:
        xy = np.asarray(line.segmentize(1.0).coords)
        ds = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        if ds[-1] < 3:
            continue
        # The original mapped ribbon is the substrate. The raised stone courses
        # provide treads and a readable leading edge on each change of grade.
        zz = g.z(*xy.T) + 0.5
        n = max(3, int(ds[-1] / 0.52))
        station = np.linspace(0.05, ds[-1] - 0.05, n)
        tread = []
        last = None
        for s in station:
            p = np.array([np.interp(s, ds, col) for col in xy.T])
            z = np.interp(s, ds, zz)
            if last:
                q, zq = last
                d = p - q
                length = np.linalg.norm(d)
                if length > 0.1:
                    normal = np.array([d[1], -d[0]]) / length * width / 2
                    shape = Polygon([q - normal, p - normal, p + normal, q + normal])
                    bottom = min(z, zq) - 0.02
                    tread.append(sdk.extrude(shape, max(z, zq) + 0.12 - bottom, bottom))
            last = p, z
        if tread:
            parts.append((sdk.merge(tread), (0.67, 0.63, 0.54), 0))
            stats["hillside_stairs"] += 1
    plant = gardens.union(housing).union(WAREHOUSE_YARD)
    leaf = sdk.sphere(1, subdivisions=1)
    greens = [
        sdk.hex_color(s)
        for s in ("#4c664b", "#526f50", "#668056", "#738260", "#4e705b")
    ]
    zones = [(p, False) for p in sdk._as_polys(plant)] + [(p, True) for p in sdk._as_polys(nanshan_grove())]
    for zone, on_ridge in zones:
        spacing = 9.8 if on_ridge else 12.8
        x, y, X, Y = zone.bounds
        for ix in np.arange(x + 5, X, spacing):
            for iy in np.arange(y + 5, Y, spacing):
                p = np.array([ix, iy]) + rng.uniform(-4.5, 4.5, 2)
                q = Point(p)
                if not zone.contains(q):
                    continue
                in_garden = on_ridge or gardens.covers(q)
                if not in_garden and rng.random() > 0.68:
                    continue
                r = rng.uniform(2.1, 4.0) * (1.48 if on_ridge else 1.16 if in_garden else 1.0)
                shade = q.buffer(r + 0.4)
                if any(
                    len(tree.query(shade, predicate="intersects"))
                    for tree in (road_index, obstacles, excluded)
                ):
                    continue
                z = float(g.z(*p)[0])
                if z < g.level + 2:
                    continue
                h = r * rng.uniform(1.35, 1.9)
                parts.append(
                    (
                        sdk.cylinder(r * 0.075, h, 6, (*p, z - 0.07)),
                        (0.40, 0.34, 0.27),
                        0,
                    )
                )
                angle = rng.uniform(0, 6.283)
                for j in range(4):
                    a = angle + j * 2.4
                    offset = (
                        r * 0.45 * np.array([np.cos(a), np.sin(a)])
                        if j
                        else np.zeros(2)
                    )
                    m = sdk.scale(
                        leaf,
                        r * rng.uniform(0.62, 0.84),
                        r * rng.uniform(0.6, 0.80),
                        r * (0.90 if not j else 0.66),
                    )
                    parts.append(
                        (
                            sdk.translate(
                                m, *(p + offset), z + h + (r * 0.4 if not j else 0)
                            ),
                            greens[rng.integers(len(greens))],
                            0,
                        )
                    )
                stats["nanshan_trees" if on_ridge else "courtyard_trees"] += 1
    return parts, stats
