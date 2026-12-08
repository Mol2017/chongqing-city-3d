"""Chongqing Planning Exhibition Hall (重庆市规划展览馆, the new hall at Danzishi), about 24 m, 4 storeys.

The mapped three-armed free-form outline is kept exactly. Facts on the facade are thin, so the
treatment is a plausible one for a contemporary exhibition hall: a dark glass body wrapped in white
ribbons that flow in and out at each floor, slim fins, a roof terrace with a low glass skylight.
"""
import math

import numpy as np

from cityagent.sdk import *

RIBBON = hex_color("#e8e8e2")
GLASS = hex_color("#48656f")
FIN = hex_color("#d5d8d4")
PLINTH = hex_color("#b7b1a3")
DECK = hex_color("#a9aaa2")
GARDEN = hex_color("#6c8c58")
RAIL = hex_color("#8fb0b8")
SKYLIGHT = hex_color("#7fa5b0")
DOOR = hex_color("#2f4148")


# ----------------------------------------------------------------------------- free-form outline helpers

def shape_smooth_outline(poly, radius):
    """Round every corner of a polygon to at least `radius` (opening + closing), keeping its area."""
    p = poly.buffer(radius, join_style=1).buffer(-2 * radius, join_style=1).buffer(radius, join_style=1)
    if p.geom_type != "Polygon":
        p = max(p.geoms, key=lambda g: g.area)
    return p.simplify(0.15)


def outline_frames(poly, spacing):
    """Stations every `spacing` metres along a polygon outline: list of (x, y, tangent_deg, nx, ny)
    with (nx, ny) the outward normal. For fins, posts or lights on curved walls."""
    ext = poly.exterior
    ccw = ext.is_ccw
    n = max(int(ext.length // spacing), 3)
    out = []
    for k in range(n):
        s = k * ext.length / n
        p, q = ext.interpolate(s), ext.interpolate((s + 0.5) % ext.length)
        tx, ty = q.x - p.x, q.y - p.y
        L = math.hypot(tx, ty) or 1.0
        tx, ty = tx / L, ty / L
        nx, ny = (ty, -tx) if ccw else (-ty, tx)
        out.append((p.x, p.y, math.degrees(math.atan2(ty, tx)), nx, ny))
    return out


def outline_hit(poly, bearing_deg, origin=None):
    """Point where a ray from `origin` (default: the centroid) at `bearing_deg` (from +x) leaves the
    polygon, with the wall there as an Edge-like frame: returns (x, y, tangent_deg, nx, ny)."""
    c = poly.centroid if origin is None else origin
    ox, oy = (c.x, c.y) if hasattr(c, "x") else c
    dx, dy = math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))
    best = None
    for t in np.arange(1.0, 400.0, 0.25):
        if not poly.contains(Polygon([(ox + dx * t - 0.01, oy + dy * t - 0.01), (ox + dx * t + 0.01, oy + dy * t - 0.01),
                                      (ox + dx * t, oy + dy * t + 0.01)])):
            best = t
            break
    ext = poly.exterior
    s = ext.project(Polygon([(ox + dx * best, oy + dy * best), (ox + dx * best + 0.01, oy + dy * best), (ox + dx * best, oy + dy * best + 0.01)]).centroid)
    p, q = ext.interpolate(s), ext.interpolate((s + 0.5) % ext.length)
    tx, ty = q.x - p.x, q.y - p.y
    L = math.hypot(tx, ty)
    tx, ty = tx / L, ty / L
    nx, ny = (ty, -tx) if ext.is_ccw else (-ty, tx)
    return p.x, p.y, math.degrees(math.atan2(ty, tx)), nx, ny


def wall_frame_edge(x, y, tangent_deg, nx, ny, width):
    """Straight Edge of `width` centred on an outline station, for wall_panel / wall_slab / doors."""
    t = np.array([math.cos(math.radians(tangent_deg)), math.sin(math.radians(tangent_deg))])
    n = np.array([nx, ny])
    if t[1] * n[0] - t[0] * n[1] < 0:      # keep 'origin is the left end seen from outside'
        t = -t
    return Edge(np.array([x, y]) - t * width / 2, t, n, width, 0)


# ----------------------------------------------------------------------------- facade systems

def add_ribbon_bands(b, zone_name, name, color, levels, overhangs, band_h=1.3, inner_inset=1.5, top_band_h=None):
    """Continuous horizontal ribbons round a free-form zone: at each height in `levels` a band
    `band_h` tall whose outer edge is the outline pushed out by the matching entry of `overhangs`
    (cycled). Bands are rings (hollow inside `inner_inset`) except the top one, which is solid,
    closes the roof and is `top_band_h` tall (a deeper roof fascia) hanging down from its level."""
    z = b.zone(zone_name)
    ms = []
    for i, zc in enumerate(levels):
        o = overhangs[i % len(overhangs)]
        outer = z.polygon.buffer(o, join_style=1)
        if i == len(levels) - 1:
            h = top_band_h or band_h
            ms.append(extrude(outer, h, zc + band_h / 2 - h))
        else:
            inner = z.inset(inner_inset)
            ms.append(extrude(Polygon(outer.exterior.coords, [inner.exterior.coords]), band_h, zc - band_h / 2))
    return b.add(name, merge(ms), color, "wall")


def add_outline_fins(b, zone_name, name, color, spacing, depth, width, z0, z1, inset=0.0):
    """Vertical fins every `spacing` metres along the (inset) outline of a zone, turned to stand
    square to the curve, from z0 to z1."""
    z = b.zone(zone_name)
    poly = z.inset(inset) if inset else z.polygon
    ms = []
    for x, y, tdeg, nx, ny in outline_frames(poly, spacing):
        m = rotate_z(box(width, depth, z1 - z0), tdeg)
        ms.append(translate(m, x + nx * depth / 2, y + ny * depth / 2, (z0 + z1) / 2))
    return b.add(name, merge(ms), color, "structure")


def shape_skylight(radius_x, radius_y, height, sections=24):
    """Low elliptical glass dome standing on z=0."""
    return scale(dome(radius_x, height, sections), 1.0, radius_y / radius_x, 1.0)


def add_roof_terrace(b, zone_name, z_roof, edge_inset, rail_h, garden_inset, deck, rail, garden,
                     skylight=None, skylight_color=None):
    """Accessible roof: deck slab, a rail set `edge_inset` back from the edge, a planted area inset
    `garden_inset`, and optionally an elliptical skylight (cx, cy, rx, ry, h) cut out of the planting.
    Adds roof_deck, roof_rail, roof_garden, skylight, skylight_ring."""
    z = b.zone(zone_name)
    b.add("roof_deck", extrude(z.inset(edge_inset * 0.5), 0.2, z_roof), deck, "roof")
    outer, inner = z.inset(edge_inset), z.inset(edge_inset + 0.15)
    b.add("roof_rail", extrude(Polygon(outer.exterior.coords, [inner.exterior.coords]), rail_h, z_roof + 0.2), rail, "glass")
    g = z.polygon.buffer(-garden_inset, join_style=1).buffer(-3.0, join_style=1).buffer(3.0, join_style=1)
    if g.geom_type != "Polygon":
        g = max(g.geoms, key=lambda q: q.area)
    if skylight:
        cx, cy, rx, ry, h = skylight
        hole = Polygon(ring(rx + 2.0, ry + 2.0, 32, (cx, cy)))
        g = g.difference(hole)
        b.add("skylight", translate(shape_skylight(rx, ry, h), cx, cy, z_roof + 0.6), skylight_color or rail, "glass")
        b.add("skylight_ring", extrude(Polygon(ring(rx + 0.6, ry + 0.6, 32, (cx, cy))), 0.7, z_roof), deck, "structure")
    b.add("roof_garden", extrude(g, 0.35, z_roof + 0.2), garden, "roof")


def add_entrance_portal(b, zone_name, bearing_deg, width, height, depth, frame, glass, door, leaf_w=1.8, leaf_h=3.2,
                        canopy=0.0):
    """Projecting entrance portal where the ray at `bearing_deg` from the zone centroid meets the
    wall: a frame `width` x `height` standing `depth` proud, glass infill, a two-leaf hinged door
    and, if `canopy` > 0, a flat canopy reaching that many metres further out above the doors.
    Adds entrance_portal, entrance_glass, door_main_left/right and their joints. Returns the Edge."""
    z = b.zone(zone_name)
    x, y, tdeg, nx, ny = outline_hit(z.polygon, bearing_deg)
    e = wall_frame_edge(x - nx * 1.0, y - ny * 1.0, tdeg, nx, ny, width)
    t = 0.7
    frame_m = merge(wall_slab(e, 0, t, 0, height, depth + 1.0), wall_slab(e, width - t, width, 0, height, depth + 1.0),
                    wall_slab(e, 0, width, height - t, height, depth + 1.0))
    b.add("entrance_portal", frame_m, frame, "structure")
    b.add("entrance_glass", wall_slab(e, t, width - t, 0, height - t, depth * 0.5 + 1.0), glass, "glass")
    if canopy:
        b.add("entrance_canopy", wall_slab(e, -1.0, width + 1.0, leaf_h + 0.8, leaf_h + 1.3, depth + 1.0 + canopy), frame, "structure")
    for side, sgn in (("left", -1), ("right", 1)):
        u0, u1 = width / 2 + (sgn - 1) / 2 * leaf_w, width / 2 + (sgn + 1) / 2 * leaf_w
        leaf = translate(wall_slab(e, u0, u1, 0, leaf_h, 0.1), nx * (depth * 0.5 + 1.0), ny * (depth * 0.5 + 1.0), 0)
        b.add(f"door_main_{side}", leaf, door, "door")
        b.joint(f"door_main_{side}_hinge", "revolute", f"door_main_{side}", e.point(width / 2 + sgn * leaf_w, 0, depth * 0.5 + 1.05),
                (0, 0, 1), 0.0, 1.4)
    return e


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    floors = [s.z1 for s in z.storeys]                     # floor lines incl. the roof
    b.add("plinth", extrude(z.polygon.buffer(0.3, join_style=1), 1.2), PLINTH, "wall")
    b.add("hall_glass", extrude(z.inset(1.2), z.height - 0.4, 0.0), GLASS, "glass")
    add_ribbon_bands(b, "main", "ribbon_bands", RIBBON, floors, overhangs=(1.2, 2.6, 1.6, 3.0), band_h=1.5, top_band_h=2.6)
    add_outline_fins(b, "main", "facade_fins", FIN, spacing=2.4, depth=0.9, width=0.16, z0=1.2, z1=z.top - 1.8, inset=1.2)

    # roof terrace with a low skylight over the widest part of the plan
    c = z.polygon.centroid
    add_roof_terrace(b, "main", z.top + 0.75, edge_inset=2.0, rail_h=1.1, garden_inset=7.0, deck=DECK, rail=RAIL,
                     garden=GARDEN, skylight=(c.x, c.y, 13.0, 9.0, 2.2), skylight_color=SKYLIGHT)

    # entrance on the south-west bay, towards Nanbin Road and the river
    add_entrance_portal(b, "main", 222.0, width=22.0, height=10.5, depth=2.6, frame=RIBBON, glass=GLASS, door=DOOR,
                        leaf_w=2.0, leaf_h=3.4, canopy=4.0)
    return b


def run_tests(b):
    z = b.zone("main")
    top = b.bounds()[1][2]
    assert z.top < top < z.top + 5.0, f"roof elements should stay within 5 m of the roof, top is {top:.1f}"
    # the mapped free-form outline is respected: glass body inside it, ribbons within 3.5 m of it
    g = b.parts["hall_glass"].mesh.bounds
    fb = z.polygon.bounds
    assert g[0][0] >= fb[0] and g[1][0] <= fb[2] and g[0][1] >= fb[1] and g[1][1] <= fb[3]
    r = b.parts["ribbon_bands"].mesh.bounds
    assert r[0][0] > fb[0] - 3.5 and r[1][0] < fb[2] + 3.5
    assert len(z.storeys) == 4 and len(b.joints) == 2
    for n in ("roof_garden", "skylight", "entrance_portal", "facade_fins"):
        assert n in b.parts, n
