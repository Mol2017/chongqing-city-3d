"""Clock tower at Changjiahui, Danzishi (弹子石钟楼): square brick tower, 9 storeys to the eave at
30.9 m (map tag), pyramidal roof (map tag), four clock faces.

Stone base with an arched door, grey-brick shaft with red-brick quoins, louvred belfry, clock stage
between two cornices, flared pyramid roof with a finial. Facade details are generic (low confidence).
"""
import math

import numpy as np

from cityagent.sdk import *

BRICK = hex_color("#9aa09d")
RED_BRICK = hex_color("#a5563f")
STONE = hex_color("#cdc4ae")
STONE_JOINT = hex_color("#b3aa94")
LOUVRE = hex_color("#3b3f42")
DIAL = hex_color("#f1ecdb")
RIM = hex_color("#2c2f33")
HAND = hex_color("#1e2023")
SLATE = hex_color("#4a545b")
GOLD = hex_color("#c9a43a")
DOOR = hex_color("#5b3d28")


# ----------------------------------------------------------------------------- wall-mounted shapes
# Wall coordinates: x along the wall, the wall face at y = 0 and the outside at y < 0, z up.
# Put them on a wall with place_on_wall(mesh, edge, u, z).

def shape_arched_panel(width, height, thickness=0.1, segments=10):
    """Flat round-arched panel (door leaf, window, blind arch): `width` wide, `height` to the crown,
    centred on x = 0, standing on z = 0."""
    r = width / 2
    pts = [(-r, 0), (r, 0), (r, height - r)]
    pts += [(r * math.cos(a), height - r + r * math.sin(a)) for a in np.linspace(0, math.pi, segments + 1)[1:-1]]
    pts += [(-r, height - r)]
    return rotate(extrude(pts, thickness), 90, (1, 0, 0))


def shape_wall_disc(radius, thickness, sections=32, inner_radius=0.0):
    """Disc (or ring, with `inner_radius`) lying on a wall, centred on the wall origin."""
    if inner_radius > 0:
        m = extrude(Polygon(ring(radius, n=sections), [ring(inner_radius, n=sections)]), thickness)
    else:
        m = cylinder(radius, thickness, sections)
    return rotate(m, 90, (1, 0, 0))


def shape_clock_hand(length, width, clock_deg, out, thickness=0.06, tail=0.15):
    """Clock hand on a wall: pivots on the wall origin, points `clock_deg` clockwise from 12 as seen
    from outside, floats `out` metres in front of the wall."""
    m = box(width, thickness, length * (1 + tail), (0, -out - thickness / 2, length * (1 - tail) / 2))
    return rotate(m, clock_deg, (0, 1, 0))


def add_clock_faces(b, edges, z_center, radius, dial, rim, hand, hour=10, minute=10, name="clock"):
    """A clock on each wall in `edges`, centred on the wall at height z_center: dial, rim, 12 hour
    marks and hub, hour hands (one part) and one minute hand per face on a continuous joint.
    Adds <name>_dial, <name>_rim, <name>_marks, <name>_hand_hour, <name>_hand_minute_<i> and the
    joints <name>_minute_<i>."""
    dials, rims, marks, hours, minutes = [], [], [], [], []
    h_deg = (hour % 12) * 30 + minute * 0.5
    m_deg = minute * 6
    for e in edges:
        u = e.length / 2
        dials.append(place_on_wall(shape_wall_disc(radius, 0.12), e, u, z_center))
        rims.append(place_on_wall(shape_wall_disc(radius * 1.1, 0.2, inner_radius=radius * 0.97), e, u, z_center))
        for k in range(12):
            long = 0.22 if k % 3 == 0 else 0.13
            mk = box(radius * 0.07, 0.04, radius * long, (0, -0.14, radius * (0.9 - long / 2)))
            marks.append(place_on_wall(rotate(mk, k * 30, (0, 1, 0)), e, u, z_center))
        marks.append(place_on_wall(shape_wall_disc(radius * 0.09, 0.32, 12), e, u, z_center))     # hub
        hours.append(place_on_wall(shape_clock_hand(radius * 0.52, radius * 0.1, h_deg, 0.16), e, u, z_center))
        minutes.append((place_on_wall(shape_clock_hand(radius * 0.8, radius * 0.07, m_deg, 0.24), e, u, z_center),
                        e.point(u, z_center, 0.25), (e.normal[0], e.normal[1], 0.0)))
    b.add(f"{name}_dial", merge(dials), dial, "ornament")
    b.add(f"{name}_rim", merge(rims), rim, "ornament")
    b.add(f"{name}_marks", merge(marks), hand, "ornament")
    b.add(f"{name}_hand_hour", merge(hours), hand, "ornament")
    for i, (mesh, origin, axis) in enumerate(minutes):
        b.add(f"{name}_hand_minute_{i}", mesh, hand, "ornament")
        b.joint(f"{name}_minute_{i}", "continuous", f"{name}_hand_minute_{i}", origin, axis)


def add_corner_quoins(b, name, edges, z0, z1, color, course=0.6, long=1.3, short=0.8, proud=0.1):
    """Alternating long/short corner blocks (quoins) at both ends of every wall between z0 and z1."""
    ms = []
    n = max(int(round((z1 - z0) / course)), 1)
    h = (z1 - z0) / n
    for e in edges:
        for k in range(n):
            w = long if k % 2 == 0 else short
            w2 = short if k % 2 == 0 else long
            ms.append(wall_slab(e, 0, w, z0 + k * h, z0 + (k + 1) * h - 0.04, proud))
            ms.append(wall_slab(e, e.length - w2, e.length, z0 + k * h, z0 + (k + 1) * h - 0.04, proud))
    return b.add(name, merge(ms), color, "ornament")


def shape_cornice_ring(poly, z, steps=((0.25, 0.3), (0.55, 0.3), (0.9, 0.25))):
    """Stepped cornice round a polygon at height z: `steps` is a list of (projection, height) courses
    stacked upwards."""
    ms, zz = [], z
    for proj, h in steps:
        ms.append(extrude(poly.buffer(proj, join_style=2), h, zz))
        zz += h
    return merge(ms)


def shape_pyramid_roof(poly, rise, overhang=0.6, flare=0.22, flare_scale=0.74):
    """Pyramidal roof over a polygon with a bell-cast: a flatter skirt over the first `flare` of the
    rise (down to `flare_scale` of the plan), then a steep pyramid to the apex. Base at z = 0."""
    outer = np.asarray(resample_ring(poly.buffer(overhang, join_style=2), 48))
    c = np.asarray(poly.centroid.coords[0])
    return loft([(outer, 0.0), (c + (outer - c) * flare_scale, rise * flare), (c + (outer - c) * 0.02, rise)])


def shape_finial_rod(height, ball_radius):
    """Roof finial: ball, rod and a small point, standing on z = 0."""
    return merge(sphere(ball_radius, (0, 0, ball_radius * 0.8), 1), cylinder(ball_radius * 0.22, height * 0.8, 8),
                 cone(ball_radius * 0.3, height * 0.25, 8, (0, 0, height * 0.75)))


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    st = z.storeys
    n = len(st)
    z_base = st[1].z1                 # stone base: 2 storeys
    z_belfry = st[n - 5].z1           # belfry starts 4 storeys below the eave
    z_clock = st[n - 3].z1            # clock stage: top 2 storeys
    z_eave = z.top
    INSET = 0.35

    # ---- L1 refinement: base, shaft, belfry/clock stage
    b.add("tower_base", extrude(z.polygon, z_base), STONE, "wall")
    shaft = b.add_zone("shaft", z.inset(INSET), z_base, z_belfry, levels=n - 6)
    belfry = b.add_zone("belfry", z.inset(INSET), z_belfry, z_eave, levels=4)
    b.add("tower_shaft", extrude(shaft.polygon, z_eave - z_base, z_base), BRICK, "wall")
    base_e, shaft_e, bel_e = z.edges(), shaft.edges(), belfry.edges()

    # ---- base: stone courses, door, blind arches
    courses = [wall_panel(e, 0, e.length, zz, zz + 0.08, 0.02) for e in base_e for zz in np.arange(0.8, z_base - 0.4, 0.8)]
    b.add("tower_base_courses", merge(courses), STONE_JOINT, "wall")
    door_e = min(base_e, key=lambda e: e.normal[0] + e.normal[1])            # the face looking south-west
    arches = []
    for e in base_e:
        arches.append(place_on_wall(shape_arched_panel(3.4, 5.6, 0.12), e, e.length / 2, 0.0))
    b.add("door_arch", merge(arches), LOUVRE, "ornament")
    leaf = place_on_wall(shape_arched_panel(2.2, 4.2, 0.1), door_e, door_e.length / 2, 0.0, out=0.13)
    b.add("door_main", leaf, DOOR, "door")
    b.joint("door_main_hinge", "revolute", "door_main", door_e.point(door_e.length / 2 - 1.1, 0, 0.15), (0, 0, 1), 0.0, 1.4)
    b.add("cornice_base", shape_cornice_ring(z.polygon, z_base - 0.5, ((0.15, 0.25), (0.35, 0.25))), STONE, "ornament")

    # ---- shaft: quoins, string course and a slit window per storey
    add_corner_quoins(b, "tower_quoins", shaft_e, z_base, z_belfry, RED_BRICK)
    strings, slits = [], []
    for s in shaft.storeys:
        for e in shaft_e:
            strings.append(wall_slab(e, 0, e.length, s.z1 - 0.25, s.z1, 0.12))
            slits.append(place_on_wall(shape_arched_panel(1.0, min(2.1, s.height - 1.0), 0.06), e, e.length / 2, s.z0 + 0.5))
    b.add("tower_strings", merge(strings), RED_BRICK, "ornament")
    b.add("shaft_windows", merge(slits), LOUVRE, "window")

    # ---- belfry: one louvred arch per face, red-brick surround; clock stage above
    opens, frames, slats = [], [], []
    bh = z_clock - z_belfry
    for e in bel_e:
        frames.append(place_on_wall(shape_arched_panel(4.3, bh - 0.9, 0.1), e, e.length / 2, z_belfry + 0.3))
        opens.append(place_on_wall(shape_arched_panel(3.5, bh - 1.4, 0.16), e, e.length / 2, z_belfry + 0.5))
        for zz in np.arange(z_belfry + 1.0, z_clock - 2.6, 0.55):
            slats.append(wall_panel(e, e.length / 2 - 1.7, e.length / 2 + 1.7, zz, zz + 0.12, 0.2))
    b.add("belfry_frames", merge(frames), RED_BRICK, "ornament")
    b.add("belfry_openings", merge(opens), LOUVRE, "window")
    b.add("belfry_louvres", merge(slats), STONE_JOINT, "ornament")
    add_corner_quoins(b, "belfry_quoins", bel_e, z_belfry, z_eave, RED_BRICK)
    b.add("cornice_low", shape_cornice_ring(belfry.polygon, z_clock - 0.4, ((0.2, 0.25), (0.45, 0.25))), STONE, "ornament")
    b.add("cornice_top", shape_cornice_ring(belfry.polygon, z_eave - 0.85), STONE, "ornament")
    add_clock_faces(b, bel_e, (z_clock + z_eave) / 2 - 0.15, min(bel_e[0].length * 0.24, (z_eave - z_clock) * 0.38), DIAL, RIM, HAND)

    # ---- roof
    ROOF_RISE, FINIAL_H = 6.6, 2.0
    b.add("roof_pyramid", translate(shape_pyramid_roof(belfry.polygon, ROOF_RISE, overhang=1.1), 0, 0, z_eave), SLATE, "roof")
    c = belfry.polygon.centroid
    b.add("roof_finial", translate(shape_finial_rod(FINIAL_H + 0.3, 0.45), c.x, c.y, z_eave + ROOF_RISE - 0.3), GOLD, "ornament")
    return b


def run_tests(b):
    z = b.zone("main")
    assert abs(z.top - 30.9) < 0.01 and len(z.storeys) == 9, "the mapped eave height and storeys are kept"
    top = b.bounds()[1][2]
    assert 37.0 < top < 41.0, top
    faces = [n for n in b.parts if n.startswith("clock_hand_minute_")]
    assert len(faces) == 4, "one minute hand per face"
    d = b.parts["clock_dial"].mesh.bounds
    assert d[0][2] > b.zone("belfry").base and d[1][2] < z.top, "clock dials sit in the top stage below the eave"
    r = b.parts["roof_pyramid"].mesh.bounds
    assert abs(r[0][2] - z.top) < 0.05, "the roof starts at the mapped eave"
    assert len(b.joints) == 5
