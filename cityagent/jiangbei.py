"""Sidewalks in the blocks above Beibin Road and the park paths beside Huanghuayuan."""
import json
from collections import Counter
from functools import lru_cache

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon, Point

from . import road_details, sdk, street_crossings, theatre, waterfront
from .ground import DATA


@lru_cache(maxsize=1)
def survey():
    return json.loads((DATA / "jiangbeizui_blocks.json").read_text())


@lru_cache(maxsize=1)
def park_outlines():
    return shapely.union_all([Polygon(park["outline"]) for park in survey()["parks"]])


def road_space(network, extent):
    """Use public road and path widths to keep new sidewalks clear of other ways."""
    shapes, ids = [], []
    for p in network.profiles:
        if p.way["tunnel"] or p.way["bridge"]:
            continue
        line = LineString(p.xy)
        if extent.intersects(line):
            shapes.append(line.buffer(p.width / 2 + .10, cap_style="flat", quad_segs=2))
            ids.append(p.way["id"])
    return shapely.STRtree(shapes), np.asarray(ids)


def clear_paving(left, right, source, rights, obstacles):
    quads = shapely.polygons(np.stack([left[:-1, :2], left[1:, :2], right[1:, :2], right[:-1, :2]], axis=1))
    clear = np.ones(len(quads), bool)
    overlaps = obstacles.query(quads, predicate="intersects")
    clear[overlaps[0]] = False
    index, ids = rights
    row, col = index.query(quads, predicate="intersects")
    clear[row[ids[col] != source]] = False
    return clear


def street_tree(site, xy, z, direction, seed):
    """A flush square tree pit, a trunk and three offset crowns in the furniture strip."""
    site.add("#9e998b", theatre.oriented_box((1.60, 1.12, .06), xy, z + .03, direction))
    site.add("#5d5747", theatre.oriented_box((1.44, .94, .07), xy, z + .04, direction))
    height = 4.7 + (seed % 7) * .13
    site.add("#685b4f", sdk.cylinder(.125, height - 1.0, 6, (*xy, z + .02)))
    normal = np.array([-direction[1], direction[0]])
    tints = ("#53684e", "#697c57", "#536d53", "#647957")
    for j, (u, v, h, radius) in enumerate([(-.47, .12, -.35, 1.34), (.51, -.14, -.14, 1.23), (.02, .06, .57, 1.18)]):
        mesh = sdk.scale(sdk.sphere(1, subdivisions=1), radius, radius * .86, radius * 1.08)
        site.add(tints[(seed + j) % len(tints)], sdk.translate(mesh, *(xy + direction * u + normal * v), z + height + h), "leaves")


def sidewalks(p, rights, obstacles, site, batch, counts):
    width = 2.8 if p.way["class"] == "residential" else 3.3
    half = p.width / 2
    for side in (-1, 1):
        kerb_s, kerb_h, _ = street_crossings.kerb(p, side)
        ss = np.unique(np.r_[kerb_s, np.arange(0., p.along[-1], 2.)])
        height = np.interp(ss, kerb_s, kerb_h)
        inner = p.point(ss, side * (half + .185), height + .009)
        outer = p.point(ss, side * (half + width), height + .025)
        mid = (ss[1:] + ss[:-1]) / 2
        keep = p.free(mid) & clear_paving(inner, outer, p.way["id"], rights, obstacles)
        k = np.clip(np.searchsorted(p.along, mid), 1, len(p.along) - 1)
        keep &= ~(p.built[k] & p.built[k - 1])
        # Crossing landings carry their own kerb ramps and tactile paving.
        for ramp in p.kerb_ramps.get(side, ()):
            keep &= abs(mid - ramp.center) > ramp.half + .93
        if not keep.any():
            continue
        counts["sidewalk_m"] += np.diff(ss)[keep].sum()
        batch.band(inner, outer, (.63, .61, .56), keep=keep)
        # A continuous darker stone course separates the planted strip from the clear walking lane.
        for offset in (half + .43, half + width - .33):
            a = p.point(ss, side * offset, height + .035)
            b = p.point(ss, side * (offset + .12), height + .035)
            batch.band(a, b, (.43, .44, .40), keep=keep)
        lower = outer.copy()
        lower[:, 2] = np.minimum(outer[:, 2] - .20, theatre.ground_height(site.g, outer[:, :2]) - .25)
        batch.band(outer, lower, (.49, .48, .44), keep=keep)
        for j, station in enumerate(np.arange(10 + 8 * (side > 0), p.along[-1] - 5, 24.5)):
            window = (mid > station - 2.8) & (mid < station + 2.8)
            if not window.any() or not keep[window].all() or not p.paint_clear(station - 2.8, station + 2.8):
                continue
            # Leave a clear strip on the building side and keep canopies away from facades.
            pos = p.point(station, side * (half + 1.15), .202)
            if len(obstacles.query(Point(pos[:2]).buffer(2.1), predicate="intersects")):
                continue
            u = p.point(station + 1)[:2] - p.point(station - 1)[:2]
            u /= max(np.linalg.norm(u), .001)
            street_tree(site, pos[:2], pos[2], u, p.way["id"] + j)
            counts["street_trees"] += 1


def park_path(p, site, batch, rights, obstacles, counts):
    """Follow the existing grade and junctions from the conference hall to the riverside."""
    length = p.along[-1]
    stairs = p.way["class"] == "steps"
    if not stairs:
        ss = np.unique(np.r_[p.along, np.arange(0., length, 2.)])
        left = p.point(ss, -p.width / 2 + .04, .052)
        right = p.point(ss, p.width / 2 - .04, .052)
        clear = clear_paving(left, right, p.way["id"], rights, obstacles)
        for run in p.sections(clear):
            site.add("#b8aa95", waterfront._strip(left[run], right[run]), "pavement")
    if stairs:
        count = max(2, int(np.ceil(max(length / .8, np.abs(np.diff(p.z)).sum() / .16))))
        ss = np.linspace(0, length, count + 1)
        left = p.point(ss, -p.width / 2 + .05)
        right = p.point(ss, p.width / 2 - .05)
        for a, b, c, d in zip(left[:-1], right[:-1], left[1:], right[1:]):
            z = max(a[2], c[2]) + .045
            coords = np.asarray([a, b, d, c]).copy()
            coords[:, 2] = z
            batch.add(coords, [(0, 1, 2), (0, 2, 3)], (.66, .62, .54))
            low_edge = (a, b) if a[2] < c[2] else (c, d)
            base = np.array(low_edge)
            lip = base.copy()
            lip[:, 2] = z
            batch.band(base, lip, (.48, .47, .42))
        for side in (-1, 1):
            rail_s = np.linspace(.25, length - .25, max(2, int(length / 2.5)))
            rail = p.point(rail_s, side * (p.width / 2 - .09), .09)
            site.rail(rail[:, :2], rail[:, 2], .93)
        counts["stair_flights"] += 1
        counts["treads"] += count
    for j, station in enumerate(np.arange(min(9., length / 2), length - 1., 21.)):
        side = 1 if j % 2 else -1
        pos = p.point(station, side * (p.width / 2 + .32))
        lower = theatre.ground_height(site.g, pos[None, :2])[0]
        # A pole on an elevated landing would otherwise be standing on the terrain below.
        if abs(lower - pos[2]) > 2.2 or len(obstacles.query(Point(pos[:2]).buffer(.43), predicate="intersects")):
            continue
        index, ids = rights
        if any(ids[k] != p.way["id"] for k in index.query(Point(pos[:2]).buffer(.35), predicate="intersects")):
            continue
        normal = p.point(station, -side)[:2] - p.point(station)[:2]
        site.lamp(pos[:2], lower, normal, low=not stairs and j % 4 != 0)
        counts["path_lamps"] += 1
        if not stairs and j % 4 == 2:
            seat = p.point(station, side * (p.width / 2 + 1.02))
            area = Point(seat[:2]).buffer(1.55)
            if not len(obstacles.query(area, predicate="intersects")) and not any(
                ids[k] != p.way["id"] for k in index.query(area, predicate="intersects")
            ):
                site.bench(seat[:2], theatre.ground_height(site.g, seat[None, :2])[0], np.array([-normal[1], normal[0]]))
                counts["benches"] += 1
    counts["park_path_m"] += length


def park_trees(site, cover, roads, obstacles):
    """Sample mapped canopy within the parks, with clear space beside paths and buildings."""
    wood = shapely.union_all([Polygon(p["outer"], p["inners"]) for p in cover])
    x0, y0, x1, y1 = wood.bounds
    x, y = np.meshgrid(np.arange(x0, x1, 16.), np.arange(y0, y1, 16.))
    xy = np.column_stack([x.ravel(), y.ravel()])
    rng = np.random.default_rng(1448227570)
    xy += rng.uniform(-3.3, 3.3, xy.shape)
    xy = xy[shapely.contains_xy(wood, xy[:, 0], xy[:, 1])]
    clearance = shapely.buffer(shapely.points(xy), 3.3, quad_segs=2)
    keep = np.ones(len(xy), bool)
    for index in (roads, obstacles):
        keep[index.query(clearance, predicate="intersects")[0]] = False
    xy = xy[keep]
    for point, z in zip(xy, theatre.ground_height(site.g, xy)):
        site.tree(point, z, rng.uniform(3.7, 5.4), int(rng.integers(3)))
    return len(xy)


def build(ground, network, obstacles, river_lamps):
    src = survey()
    roads, walks = set(src["streets"]), set(src["park_walks"])
    rights = road_space(network, Polygon(src["boundary"]).buffer(190))
    site = theatre.Site(ground, river_lamps)
    batch = road_details.Batch()
    counts = Counter()
    for p in network.profiles:
        if p.way["id"] in roads:
            sidewalks(p, rights, obstacles, site, batch, counts)
        if p.way["id"] in walks:
            park_path(p, site, batch, rights, obstacles, counts)
    counts["park_trees"] = park_trees(site, src["tree_cover"]["patches"], rights[0], obstacles)
    for ring in src["plaza_terraces"]:
        terrace = Polygon(ring)
        inset = terrace.buffer(-2.1, join_style="mitre")
        for surface, color in ((inset, "#b79979"), (terrace.difference(inset), "#c5b5a0")):
            site.add(color, theatre.paved(surface, lambda xy: theatre.ground_height(ground, xy) + .105, 2.5), "pavement")
    # The broad fan-shaped lawn and its stone apron are visible between the two
    # conference pavilions and the river. Cut every mapped surface crossing it.
    lawn = Polygon(src["plaza_lawn"]["outline"])
    edge = lawn.buffer(3.1, join_style="mitre")
    public = rights[0]
    cut = shapely.union_all(public.geometries.take(public.query(edge)))
    patch = edge.difference(lawn).difference(cut)
    site.add("#b6a385", theatre.paved(patch, lambda xy: theatre.ground_height(ground, xy) + .13, 3.), "pavement")
    site.add("#65784f", theatre.paved(lawn.difference(cut), lambda xy: theatre.ground_height(ground, xy) + .09, 4.), "leaves")
    parts, _, lamps, _, _ = site.finish()
    return parts + batch.parts(), lamps, {k: round(v, 1) for k, v in counts.items()}
