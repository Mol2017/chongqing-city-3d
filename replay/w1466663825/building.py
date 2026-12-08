"""REPLAY with skills from cityagent.skills (quoins, arches, stone courses, pyramid roof). Original docstring follows.

Clock tower at Changjiahui, Danzishi (弹子石钟楼): square brick tower, 9 storeys to the eave at
30.9 m (map tag), pyramidal roof (map tag), four clock faces.

Stone base with an arched door, grey-brick shaft with red-brick quoins, louvred belfry, clock stage
between two cornices, flared pyramid roof with a finial. Facade details are generic (low confidence).
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import add_stone_courses, add_arcade, shape_arch_panel, add_corner_quoins, add_pavilion_roof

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




def shape_cornice_ring(poly, z, steps=((0.25, 0.3), (0.55, 0.3), (0.9, 0.25))):
    """Stepped cornice round a polygon at height z: `steps` is a list of (projection, height) courses
    stacked upwards."""
    ms, zz = [], z
    for proj, h in steps:
        ms.append(extrude(poly.buffer(proj, join_style=2), h, zz))
        zz += h
    return merge(ms)






# ----------------------------------------------------------------------------- building

def rename_part(b, old, new):
    """Replay only: give a part made by a skill (<name>_<role>) the name the original program and
    facts.json use, so that the declared facts can be checked unchanged."""
    if old not in b.parts or new in b.parts:
        return
    p = b.parts.pop(old)
    p.name = new
    b.parts[new] = p
    for q in b.parts.values():
        if q.parent == old:
            q.parent = new
    for j in b.joints.values():
        if j.child == old:
            j.child = new
        if j.parent == old:
            j.parent = new
    if b.root == old:
        b.root = new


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
    b.add_zone("base", z.polygon, 0.0, z_base, levels=1)
    shaft = b.add_zone("shaft", z.inset(INSET), z_base, z_belfry, levels=n - 6)
    belfry = b.add_zone("belfry", z.inset(INSET), z_belfry, z_eave, levels=4)
    b.add_zone("belfry_open", z.inset(INSET), z_belfry, z_clock, levels=1)
    b.add("tower_shaft", extrude(shaft.polygon, z_eave - z_base, z_base), BRICK, "wall")
    base_e, shaft_e, bel_e = z.edges(), shaft.edges(), belfry.edges()

    # ---- base: stone courses, door, blind arches            [skills: add_stone_courses, add_arcade, shape_arch_panel]
    add_stone_courses(b, "base", course=0.8, color=STONE_JOINT, name="tower_base")
    door_e = min(base_e, key=lambda e: e.normal[0] + e.normal[1])            # the face looking south-west
    add_arcade(b, "base", width=3.4, sill=0.0, head=z_base - 5.6, lit=False, opening=LOUVRE, name="door_arch")
    leaf = place_on_wall(shape_arch_panel(2.2, 4.2, 0.1, segments=10), door_e, door_e.length / 2, 0.0, out=0.13)
    b.add("door_main", leaf, DOOR, "door")
    b.joint("door_main_hinge", "revolute", "door_main", door_e.point(door_e.length / 2 - 1.1, 0, 0.15), (0, 0, 1), 0.0, 1.4)
    b.add("cornice_base", shape_cornice_ring(z.polygon, z_base - 0.5, ((0.15, 0.25), (0.35, 0.25))), STONE, "ornament")

    # ---- shaft: quoins, string course and a slit window per storey      [skills: add_corner_quoins, add_arcade]
    add_corner_quoins(b, "shaft", course=0.6, long=1.3, short=0.8, proud=0.1, detail=1, color=RED_BRICK, name="tower_quoins")
    strings = [wall_slab(e, 0, e.length, s.z1 - 0.25, s.z1, 0.12) for s in shaft.storeys for e in shaft_e]
    b.add("tower_strings", merge(strings), RED_BRICK, "ornament")
    add_arcade(b, "shaft", width=1.0, sill=0.5, head=0.7, first_level=1, last_level=None, opening=LOUVRE, name="shaft_windows")

    # ---- belfry: one louvred arch per face, red-brick surround; clock stage above   [skills: add_arcade, add_corner_quoins]
    add_arcade(b, "belfry_open", width=3.5, sill=0.5, head=0.9, louvres=8, opening=LOUVRE, trim=RED_BRICK,
               buttress_color=STONE_JOINT, name="belfry")
    add_corner_quoins(b, "belfry", course=0.6, long=1.3, short=0.8, proud=0.1, detail=1, color=RED_BRICK, name="belfry_quoins")
    b.add("cornice_low", shape_cornice_ring(belfry.polygon, z_clock - 0.4, ((0.2, 0.25), (0.45, 0.25))), STONE, "ornament")
    b.add("cornice_top", shape_cornice_ring(belfry.polygon, z_eave - 0.85), STONE, "ornament")
    add_clock_faces(b, bel_e, (z_clock + z_eave) / 2 - 0.15, min(bel_e[0].length * 0.24, (z_eave - z_clock) * 0.38), DIAL, RIM, HAND)

    # ---- roof                                                [skill: add_pavilion_roof]
    ROOF_RISE, FINIAL_H = 6.6, 2.0
    add_pavilion_roof(b, "belfry", rise=ROOF_RISE, overhang=1.1, upturn=0.0, curve=1.15, plan="polygon", finial=FINIAL_H + 0.3,
                      finial_style="ball", tile=SLATE, ridge=SLATE, eave=SLATE, gold=GOLD, name="roof")
    rename_part(b, "roof_tiles", "roof_pyramid")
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
