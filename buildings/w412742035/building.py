"""Sheraton Chongqing Hotel (喜来登), Nanbin Road: golden twin towers, 42 storeys, 218 m to the spire tips.

The map has one outline (the podium). It is split in code into podium + two towers standing side by
side on the long south bar; each tower is a chamfered square of gold glass that steps in twice and
ends in an octagonal gold crown with a spire.
"""
import math

import numpy as np

from cityagent.sdk import *

GLASS = hex_color("#cfa63a")
SPANDREL = hex_color("#9a7626")
MULLION = hex_color("#e8cf80")
CROWN = hex_color("#e3bb44")
STONE = hex_color("#cdb994")
STONE_LIGHT = hex_color("#dfd1b3")
PODIUM_GLASS = hex_color("#55492c")
ROOF = hex_color("#8f8b80")
CANOPY = hex_color("#b39450")
DOOR = hex_color("#6d6648")
SIGN = hex_color("#f1e3b0")


# ----------------------------------------------------------------------------- frame helpers

def long_edge_angle(poly):
    """Bearing (degrees, folded into -45..45) of the longest edge of a polygon: the building's grid."""
    pts = np.asarray(poly.exterior.coords)[:, :2]
    d = pts[1:] - pts[:-1]
    k = int(np.argmax(np.linalg.norm(d, axis=1)))
    a = math.degrees(math.atan2(d[k][1], d[k][0]))
    while a > 45:
        a -= 90
    while a <= -45:
        a += 90
    return a


def local_to_world(deg, x, y):
    """Map a local (x, y) into the map frame for a local frame turned by `deg`."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (x * c - y * s, x * s + y * c)


def shape_chamfered_rect(center, size_x, size_y, chamfer, deg=0.0):
    """Rectangle with cut corners (8 points, CCW) centred on `center`, turned by `deg`."""
    hx, hy, c = size_x / 2, size_y / 2, chamfer
    pts = [(-hx + c, -hy), (hx - c, -hy), (hx, -hy + c), (hx, hy - c), (hx - c, hy), (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c)]
    out = []
    for x, y in pts:
        wx, wy = local_to_world(deg, x, y)
        out.append((center[0] + wx, center[1] + wy))
    return out


def shape_ngon(sides, across_flats, deg=0.0, center=(0.0, 0.0)):
    """Regular polygon with `sides` faces, `across_flats` wide, one face normal at bearing `deg`."""
    r = across_flats / 2 / math.cos(math.pi / sides)
    return [(center[0] + r * math.cos(math.radians(deg) + math.pi / sides + 2 * math.pi * k / sides),
             center[1] + r * math.sin(math.radians(deg) + math.pi / sides + 2 * math.pi * k / sides)) for k in range(sides)]


# ----------------------------------------------------------------------------- facade systems

def add_gold_curtain_wall(b, zone_name, name, glass, spandrel, mullion, z0=None, z1=None, mullion_spacing=1.5,
                          spandrel_h=0.6, corner_max=8.0, mass=True, ribs_per_wall=2, rib_width=0.9, rib_depth=0.55):
    """Tinted reflective curtain wall on a zone between z0 and z1: glass mass, a dark spandrel line at
    every floor, light vertical mullions every `mullion_spacing` metres on the long walls,
    `ribs_per_wall` wide full-height ribs dividing each long wall into equal bays, and a solid
    light strip on walls shorter than `corner_max` (the chamfered corners).
    Adds <name>_glass, <name>_spandrels, <name>_mullions, <name>_ribs, <name>_corners."""
    z = b.zone(zone_name)
    z0 = z.base if z0 is None else z0
    z1 = z.top if z1 is None else z1
    if mass:
        b.add(name + "_glass", extrude(z.polygon, z1 - z0, z0), glass, "glass")
    edges = z.edges(min_length=2.0, simplify=0.1)
    long_e = [e for e in edges if e.length >= corner_max]
    short_e = [e for e in edges if e.length < corner_max]
    st = b.storeys_between(zone_name, z0, z1)
    sp = [wall_panel(e, 0, e.length, s.z1 - spandrel_h, s.z1, 0.05) for e in edges for s in st]
    if sp:
        b.add(name + "_spandrels", merge(sp), spandrel, "wall")
    if long_e:
        b.mullions(zone_name, mullion, spacing=mullion_spacing, depth=0.3, width=0.2, name=name + "_mullions",
                   z0=z0, z1=z1, edges=long_e)
        if ribs_per_wall:
            ribs = []
            for e in long_e:
                for k in range(ribs_per_wall + 2):
                    u = k * e.length / (ribs_per_wall + 1)
                    ribs.append(wall_slab(e, max(u - rib_width / 2, 0), min(u + rib_width / 2, e.length), z0, z1 + 0.6, rib_depth))
            b.add(name + "_ribs", merge(ribs), mullion, "structure")
    if short_e:
        strips = []
        for e in short_e:
            for u in (0.0, e.length):
                strips.append(wall_slab(e, max(u - 0.35, 0), min(u + 0.35, e.length), z0, z1, 0.3))
            strips.append(wall_slab(e, e.length / 2 - 0.3, e.length / 2 + 0.3, z0, z1, 0.25))
        b.add(name + "_corners", merge(strips), mullion, "structure")


def add_setback_tier(b, base_zone, name, inset, z0, z1, levels, glass, spandrel, mullion, trim, pinnacle_h=4.0):
    """Setback tier on top of a tower: the base zone's outline shrunk by `inset`, from z0 to z1, with
    the same curtain wall, a parapet band on the ledge below and a pinnacle on each ledge corner.
    Adds zone <name> and parts <name>_glass/_spandrels/_mullions/_corners/_trim."""
    base = b.zone(base_zone)
    z = b.add_zone(name, base.inset(inset), z0, z1, levels=levels)
    add_gold_curtain_wall(b, name, name, glass, spandrel, mullion)
    trim_m = []
    ledge = Zone(name + "_ledge", base.inset(max(inset - 3.0, 0.0)), z0, z0 + 1.2)
    for e in ledge.edges(min_length=1.0, simplify=0.1):
        trim_m.append(wall_slab(e, 0, e.length, z0 - 0.3, z0 + 1.0, 0.3))
    for x, y in list(ledge.inset(0.5).exterior.coords)[:-1]:
        trim_m.append(translate(cone(0.55, pinnacle_h, 6), x, y, z0))
    for e in z.edges(min_length=1.0, simplify=0.1):
        trim_m.append(wall_slab(e, 0, e.length, z1 - 0.8, z1 + 0.5, 0.3))
    b.add(name + "_trim", merge(trim_m), trim, "ornament")
    return z


def add_tower_crown(b, name, center, deg, width, z0, lantern_h, cap_h, spire_h, sides=8, curve=1.6,
                    glass=GLASS, gold=CROWN, steps=8):
    """Tower crown: a `sides`-gon lantern `width` across and `lantern_h` tall with a fin on every
    corner, a projecting cornice, a concave pointed cap `cap_h` tall and a spire `spire_h` tall.
    Adds <name>_crown_lantern/_fins/_cornice/_cap and <name>_spire. Returns the tip height."""
    cx, cy = center
    pts = shape_ngon(sides, width, deg, center)
    b.add(name + "_crown_lantern", extrude(pts, lantern_h, z0), glass, "glass")
    fins = []
    for x, y in pts:
        a = math.degrees(math.atan2(y - cy, x - cx))
        fins.append(translate(rotate_z(box(1.0, 0.45, lantern_h + 2.5, (0.2, 0, (lantern_h + 2.5) / 2)), a), x, y, z0))
        fins.append(translate(cone(0.5, 3.5, 6), x + 0.4 * math.cos(math.radians(a)), y + 0.4 * math.sin(math.radians(a)), z0 + lantern_h + 2.3))
    b.add(name + "_crown_fins", merge(fins), gold, "ornament")
    zc = z0 + lantern_h
    b.add(name + "_crown_cornice", extrude(shape_ngon(sides, width + 1.6, deg, center), 0.8, zc - 0.4), gold, "ornament")
    secs = []
    for i in range(steps + 1):
        t = i / steps
        r = (width + 0.6) * (1 - t) ** curve + 0.9 * t
        secs.append((shape_ngon(sides, r, deg, center), zc + 0.4 + cap_h * t))
    b.add(name + "_crown_cap", loft(secs), gold, "roof")
    zs = zc + 0.4 + cap_h
    spire = merge(translate(sphere(1.0, subdivisions=1), cx, cy, zs + 0.3),
                  translate(cone(0.85, spire_h, 8), cx, cy, zs))
    b.add(name + "_spire", spire, gold, "ornament")
    return zs + spire_h


def add_gold_tower(b, name, center, deg, width, chamfer, shaft_top, tiers, levels, crown, colors=None):
    """Gold-glass tower: chamfered square shaft to `shaft_top`, setback tiers [(inset, top, levels)],
    then the crown (lantern_h, cap_h, spire_h, lantern_width). The shaft zone runs to the top of
    the last tier and carries all `levels` storeys. Returns the tip height."""
    c = dict(glass=GLASS, spandrel=SPANDREL, mullion=MULLION, gold=CROWN)
    c.update(colors or {})
    roof = tiers[-1][1]
    b.add_zone(name, shape_chamfered_rect(center, width, width, chamfer, deg), 0.0, roof, levels=levels)
    add_gold_curtain_wall(b, name, name, c["glass"], c["spandrel"], c["mullion"], z0=0.0, z1=shaft_top)
    z = shaft_top
    for i, (inset, top, lv) in enumerate(tiers, 1):
        add_setback_tier(b, name, f"{name}_tier{i}", inset, z, top, lv, c["glass"], c["spandrel"], c["mullion"], c["gold"])
        z = top
    lantern_h, cap_h, spire_h, lantern_w = crown
    return add_tower_crown(b, name, center, deg, lantern_w, roof, lantern_h, cap_h, spire_h, glass=c["glass"], gold=c["gold"])


# ----------------------------------------------------------------------------- podium elements

def add_stone_podium(b, zone_name, stone, pier, glass, roof, pier_spacing=6.0, cornice_h=1.2):
    """Stone podium with glass ribbon per storey, stone piers and a cornice.
    Adds podium_wall, podium_glass, podium_piers, podium_cornice, podium_roof."""
    z = b.zone(zone_name)
    b.mass(zone_name, stone, name="podium_wall")
    b.window_bands(zone_name, glass, name="podium_glass", sill=0.8, head=0.7, margin=0.8)
    b.mullions(zone_name, pier, spacing=pier_spacing, depth=0.45, width=0.9, name="podium_piers")
    b.add("podium_cornice", merge([wall_slab(e, 0, e.length, z.top - cornice_h, z.top + 0.4, 0.5) for e in z.edges()]), pier, "ornament")
    b.add("podium_roof", extrude(z.inset(0.6), 0.25, z.top), roof, "roof")


def add_porte_cochere(b, rect_pts, height, column_radius, columns_long, roof_color, column_color, slab=1.0):
    """Drop-off canopy over a rectangle (4 map-frame points, first edge = the long front): flat roof
    slab at `height` on round columns along both long sides. Adds canopy_roof, canopy_columns."""
    poly = Polygon(rect_pts)
    b.add("canopy_roof", merge(extrude(poly, slab, height - slab), extrude(poly.buffer(-1.2, join_style=2), 0.6, height)), roof_color, "roof")
    p = [np.array(q) for q in rect_pts]
    cols = []
    for a, c in ((p[0], p[1]), (p[3], p[2])):
        for k in range(columns_long):
            t = (k + 0.5) / columns_long
            q = a + (c - a) * t
            inward = (poly.centroid.x - q[0], poly.centroid.y - q[1])
            n = math.hypot(*inward)
            cols.append(cylinder(column_radius, height - slab, 12, (q[0] + inward[0] / n * 1.5, q[1] + inward[1] / n * 1.5, 0)))
    b.add("canopy_columns", merge(cols), column_color, "column")


def add_double_door(b, edge, u_mid, leaf_w, leaf_h, color, z=0.0, name="door_main"):
    """Two-leaf entrance door on a wall, each leaf on its own hinge joint (revolute, 0..1.4 rad)."""
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u_mid + (sgn - 1) / 2 * leaf_w, u_mid + (sgn + 1) / 2 * leaf_w, z, z + leaf_h, 0.1)
        b.add(f"{name}_{side}", leaf, color, "door")
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", edge.point(u_mid + sgn * leaf_w, z, 0.05), (0, 0, 1), 0.0, 1.4)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    deg = long_edge_angle(main.polygon)
    loc = np.array([local_to_world(-deg, x, y) for x, y in list(main.polygon.exterior.coords)[:-1]])
    ys = np.sort(loc[:, 1])
    bar_y0, bar_y1 = ys[0], float(np.median(loc[(loc[:, 1] > ys[0] + 5) & (loc[:, 1] < ys[0] + 0.6 * (ys[-1] - ys[0])), 1]))
    bar_x0, bar_x1 = loc[:, 0].min(), loc[:, 0].max()
    porch = loc[loc[:, 1] > ys[-1] - 1.0]                       # the two outer corners of the north porch
    px0, px1, py1 = porch[:, 0].min(), porch[:, 0].max(), ys[-1]
    py0 = float(np.max(loc[(loc[:, 1] < py1 - 3.0), 1]))        # where the porch leaves the block

    # ---- podium: the mapped outline without the porch
    porch_world = [local_to_world(deg, x, y) for x, y in ((px0, py0), (px1, py0), (px1, py1 + 0.5), (px0, py1 + 0.5))]
    pod_poly = main.polygon.difference(Polygon(porch_world).buffer(0.05))
    if pod_poly.geom_type != "Polygon":
        pod_poly = max(pod_poly.geoms, key=lambda g: g.area)
    b.add_zone("podium", pod_poly, 0.0, main.top, levels=len(main.storeys))
    add_stone_podium(b, "podium", STONE, STONE_LIGHT, PODIUM_GLASS, ROOF)

    # ---- two towers side by side on the south bar
    TOWER_W, CHAMFER, GAP = 29.0, 4.5, 9.5
    xm, ym = (bar_x0 + bar_x1) / 2, (bar_y0 + bar_y1) / 2
    tips = []
    for nm, sgn in (("tower_w", -1), ("tower_e", 1)):
        c = local_to_world(deg, xm + sgn * (TOWER_W + GAP) / 2, ym)
        tips.append(add_gold_tower(b, nm, c, deg, TOWER_W, CHAMFER, shaft_top=144.0,
                                   tiers=[(3.0, 156.0, 3), (6.0, 165.0, 2)], levels=42,
                                   crown=(9.0, 22.0, 21.6, 11.5)))

    # ---- porte-cochere over the mapped north porch, entrance doors and sign
    add_porte_cochere(b, [local_to_world(deg, x, y) for x, y in ((px1, py1), (px0, py1), (px0, py0 - 0.5), (px1, py0 - 0.5))],
                      height=9.0, column_radius=0.6, columns_long=4, roof_color=CANOPY, column_color=STONE_LIGHT)
    north = [e for e in b.zone("podium").edges() if e.facing in ("N", "NE", "NW")]
    wx, wy = local_to_world(deg, (px0 + px1) / 2, py0)
    front = min(north, key=lambda e: abs((wx - e.origin[0]) * e.normal[0] + (wy - e.origin[1]) * e.normal[1]) +
                (0 if 0 <= (wx - e.origin[0]) * e.direction[0] + (wy - e.origin[1]) * e.direction[1] <= e.length else 1e3))
    um = (wx - front.origin[0]) * front.direction[0] + (wy - front.origin[1]) * front.direction[1]
    add_double_door(b, front, um, 1.6, 3.6, DOOR)
    b.add("door_frame", merge(wall_slab(front, um - 4.5, um + 4.5, 0, 4.4, 0.06)), PODIUM_GLASS, "glass")
    # sign band on the porch fascia, facing the road
    fascia = Zone("porch", Polygon(porch_world), 0, 9.0)
    nface = max(fascia.edges(), key=lambda e: e.normal[0] * math.cos(math.radians(deg + 90)) + e.normal[1] * math.sin(math.radians(deg + 90)))
    b.add("sign_hotel", wall_slab(nface, nface.length * 0.2, nface.length * 0.8, 9.1, 10.6, 0.25), SIGN, "sign")
    b.tips = tips
    return b


def run_tests(b):
    top = b.bounds()[1][2]
    assert abs(top - 218.0) < 2.0, f"spire tips should be at 218 m, are at {top:.1f}"
    assert abs(b.tips[0] - b.tips[1]) < 0.01, "twin towers must be the same height"
    tw, te = b.zone("tower_w").polygon, b.zone("tower_e").polygon
    assert tw.distance(te) > 8.0, "towers need a clear gap"
    assert abs(tw.area - te.area) < 1.0
    foot = b.footprint.buffer(1.0)
    assert foot.contains(tw) and foot.contains(te), "towers must stand inside the mapped outline"
    assert len(b.zone("tower_w").storeys) == 42
    for n in ("tower_w_crown_cap", "tower_e_crown_cap", "canopy_roof", "sign_hotel"):
        assert n in b.parts, n
    assert b.parts["podium_wall"].mesh.bounds[1][2] <= 24.5
