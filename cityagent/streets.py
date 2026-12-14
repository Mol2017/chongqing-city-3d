"""Assemble roads and paths from the connected profiles; retain the bespoke quay and park."""

import numpy as np
import shapely
import trimesh
from shapely.geometry import LineString, Polygon

from . import chaotianmen, dongshuimen_head, jiefangbei, peoples_square, river_islands, theatre, waterfront
from . import road_details as detail
from .skills import qiansimen_landing

SOFFIT = (0.43, 0.43, 0.41)
PIER = (0.50, 0.50, 0.48)

WALK_COLORS = {
    "pedestrian": (0.72, 0.69, 0.62),
    "footway": (0.67, 0.64, 0.58),
    "steps": (0.63, 0.60, 0.55),
    "path": (0.65, 0.62, 0.53),
    "cycleway": (0.49, 0.55, 0.48),
}
LOCAL_COLORS = {
    "track": (0.53, 0.49, 0.41),
    "living_street": (0.46, 0.45, 0.42),
    "service": (0.365, 0.37, 0.37),
}


def mapped_walks(p, banks, obstacles, lights):
    way = p.way
    mids = (p.xy[:-1] + p.xy[1:]) / 2
    keep = np.ones(len(mids), bool)
    if way["id"] in banks.landing_ways or way["id"] in chaotianmen.PIERS or way["id"] == theatre.GANGWAY or way["id"] in peoples_square.REPLACED:
        return ~keep
    if way["id"] in theatre.REPLACED:
        keep &= ~shapely.intersects_xy(theatre.WINDOW, *mids.T)
    if way["id"] in river_islands.TRAILS:
        # The island surface includes the dry sections. Seasonal crossings disappear under water.
        keep &= ~shapely.intersects_xy(banks.channel, *mids.T)
    if way["tunnel"] or way["tags"].get("footway") == "crossing":
        return keep
    waterfront_walk = keep.copy()
    if way["id"] == 1416968844:
        from .skills import hongya_frontage as site
        station = (mids-site.ORIGIN) @ site.U
        # At Dicui the footway shares a street-grade entrance. Keep the solved
        # pavement here, including the dropped kerb where the service road crosses.
        waterfront_walk &= (station < -225) | (station > -113)
    for cut in p.sections(waterfront_walk):
        walks, _ = banks.split_walk(way, LineString(p.xy[cut]))
        for walk in walks:
            banks.walk(way, walk, p.width, obstacles, lights)
            keep &= ~shapely.intersects_xy(walk.buffer(0.08), *mids.T)
    return keep


def crossing_pavement(p, network):
    """At a shared pedestrian crossing the walking surface continues on the asphalt."""
    cuts = list(p.apron_cuts)
    for n, k in p.refs:
        for road, j in network.members.get(n, ()):
            if not road.motor or abs(road.z[j] - p.z[k]) > 0.35:
                continue
            station = road.along[j]
            a = max(0, np.searchsorted(road.along, station - 14.0) - 1)
            b = min(len(road.xy), np.searchsorted(road.along, station + 14.0) + 1)
            cuts.append(
                LineString(road.xy[a:b]).buffer(
                    road.width / 2 - 0.025, cap_style="flat"
                )
            )
    return shapely.union_all(cuts) if cuts else None


def walk_surface(batch, left, right, cut, color):
    """Trim overlapping triangles at the kerb, retaining the grade of every remaining piece."""
    if cut is None:
        batch.band(left, right, color)
        return
    quads = np.stack([left[:-1], right[:-1], right[1:], left[1:]], axis=1)
    candidates = shapely.intersects(shapely.polygons(quads[:, :, :2]), cut)
    batch.band(left, right, color, keep=~candidates)
    for q in quads[candidates]:
        for tri in (q[[0, 1, 2]], q[[0, 2, 3]]):
            base = Polygon(tri[:, :2])
            if base.area < 0.0001:
                continue
            for patch in shapely.get_parts(base.difference(cut)):
                if patch.geom_type != "Polygon" or patch.area < 0.0001:
                    continue
                v, f = trimesh.creation.triangulate_polygon(patch, engine="earcut")
                uv = np.linalg.solve((tri[1:, :2] - tri[0, :2]).T, (v - tri[0, :2]).T)
                batch.add(
                    detail.xyz(v, tri[0, 2] + (tri[1:, 2] - tri[0, 2]) @ uv), f, color
                )


def assemble(ground, network, obstacles, stats, lights, river_lamps, banks, traffic, fixture_ceiling=None, shopping_square=None):
    parts = []
    batch = detail.Batch()
    cuts = []
    traffic.configure(network, obstacles)
    for way, coords in network.areas:
        if way["id"] in theatre.REPLACED or way["id"] in banks.landing_ways or way["id"] in chaotianmen.PIERS or way["id"] in peoples_square.REPLACED:
            continue
        shape = (
            Polygon(coords)
            .buffer(0)
            .intersection(network.bounds)
            .difference(theatre.WINDOW)
        )
        if not shape.is_empty and shape.area > 0.3:
            parts.append(
                (
                    theatre.paved(
                        shape, lambda xy: theatre.ground_height(ground, xy) + 0.18, 8.0
                    ),
                    WALK_COLORS.get(way["class"], detail.ASPHALT),
                    0,
                )
            )
    for p in network.profiles:
        w, kind = p.way, p.way["class"]
        if w["id"] in river_islands.SERVICE:
            continue  # The floodable access track is part of the island surface.
        if w["id"] in (qiansimen_landing.WEST_STAIR, qiansimen_landing.EAST_STAIR):
            continue  # The bridgehead stair treads replace the sloped path ribbons.
        if w["id"] in dongshuimen_head.WALKS:
            continue  # These six pedestrian ways share the park's walk decks, stairs and landings.
        if p.motor:
            traffic.add(p, network)
            cuts.extend(detail.cuttings(ground, p))
        name = waterfront.corridor(w)
        if name:
            detail.edge_furniture(
                ground, p, batch, p.free((p.along[:-1] + p.along[1:]) / 2)
            )
            stats["carriageway_m"][name] = round(
                stats["carriageway_m"].get(name, 0.0) + p.along[-1], 2
            )
            for side in [1] if p.way["oneway"] else [-1, 1]:
                edge = side * p.width / 2
                a, b = sorted((edge + side * 0.19, edge + side * 3.03))
                traffic.paving(p, a, b, .199, p.free((p.along[1:]+p.along[:-1])/2))
            parts.extend(
                waterfront.road_parts(ground, p, obstacles, stats, lights, river_lamps, fixture_ceiling)
            )
            continue
        keep = ~(p.built[:-1] & p.built[1:])
        if not p.motor:
            keep &= mapped_walks(p, banks, obstacles, lights)
            if w["id"] == qiansimen_landing.UPPER_WALK:
                keep &= qiansimen_landing.original_pavement(p)
            if w["id"] == 1416554081:
                # The east stair has a level return to the open end of the bridge.
                keep &= qiansimen_landing.local((p.xy[:-1]+p.xy[1:])*.5)[:,0] > 0
        free = keep & p.free((p.along[:-1] + p.along[1:]) / 2)
        if p.motor:
            detail.drains(batch, p, free)
            detail.edge_furniture(ground, p, batch, free)
        col = WALK_COLORS.get(kind, LOCAL_COLORS.get(kind, detail.ASPHALT))
        if w["tags"].get("surface") in ("paving_stones", "sett", "cobblestone"):
            col = (0.53, 0.51, 0.47)
        if w["tunnel"]:
            col = (0.275, 0.28, 0.275)
        walk_cut = None if p.motor else crossing_pavement(p, network)
        if shopping_square is not None and not p.motor and w["id"] in jiefangbei.WALKS:
            walk_cut = shopping_square.domain if walk_cut is None else walk_cut.union(shopping_square.domain)
        if w["tags"].get("footway") == "sidewalk" and not w["tunnel"]:
            traffic.paving(p, -p.width/2+.05, p.width/2-.05, .031, keep, walk_cut)
        for run in p.sections(keep):
            xy, z, r = p.xy[run], p.z[run], p.right[run]
            left, right = xy - r * p.width / 2, xy + r * p.width / 2
            top_l, top_r = detail.xyz(left, z), detail.xyz(right, z)
            if not p.motor:
                walk_surface(batch, top_l, top_r, walk_cut, col)
                continue
            light = 0.0
            if not w["tunnel"] and kind in waterfront.STREET_LAMPS:
                start = p.along[run.start]
                fixtures, light = waterfront.street_lamps(
                    w,
                    xy,
                    z,
                    p.width,
                    obstacles,
                    lights,
                    river_lamps,
                    lambda s, m, profile=p, origin=start: profile.paint_clear(
                        s + origin - m, s + origin + m
                    ),
                    fixture_ceiling,
                )
                parts.extend(fixtures)
            if np.isscalar(light):
                batch.band(top_l, top_r, col, light)
            else:
                parts.append((waterfront._strip(top_l, top_r), col, light))
            if w["tunnel"]:
                continue
            for edge in (top_l, top_r):
                bottom = (
                    z - 0.68
                    if w["bridge"]
                    else np.minimum(
                        z - 0.20, theatre.ground_height(ground, edge[:, :2]) - 0.20
                    )
                )
                batch.band(edge, detail.xyz(edge[:, :2], bottom), (0.49, 0.48, 0.45))
            if w["bridge"]:
                batch.band(
                    top_l - [0, 0, 0.68], top_r - [0, 0, 0.68], SOFFIT
                )
                along = p.along[run]
                for s in np.arange(along[0] + 24, along[-1] - 7, 48):
                    i = min(np.searchsorted(along, s), len(z) - 1)
                    base = theatre.ground_height(ground, xy[i])[0]
                    if z[i] - base > 3.4:
                        from . import sdk

                        h = z[i] - base - 0.65
                        parts.append(
                            (
                                sdk.box(1.6, 1.7, h + 1, (*xy[i], base + (h - 1) / 2)),
                                PIER,
                                0,
                            )
                        )
    detail.junctions(network, batch)
    detail.terminals(network, batch)
    network.stats["terrain_cuttings"] = len(cuts)
    cuts.extend(detail.portals(network, ground, batch, traffic.signs))
    parts.extend(batch.parts())
    return parts, cuts
