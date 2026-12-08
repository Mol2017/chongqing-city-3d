"""Crown International (皇冠国际), Nanbin Road: two slab towers (apartments / offices / hotels) joined
by a podium, beside the Sheraton. Heights are estimates (31 storeys, about 102 m; podium 5 storeys).

Plain high-rise treatment on the mapped zones: beige walls, punched windows between light piers, a
glass strip on the short river-facing sides, an open crown frame on each roof.
"""
import math

import numpy as np

from cityagent.sdk import *

WALL = hex_color("#d8cfbb")
PIER = hex_color("#e6dfcf")
WINDOW = hex_color("#4a6272")
STRIP = hex_color("#5f7f90")
BASE = hex_color("#b9ad95")
CROWN = hex_color("#cdb469")
PENTHOUSE = hex_color("#a7a79f")
POD_STONE = hex_color("#c2b79f")
POD_GLASS = hex_color("#3f5360")
SIGN = hex_color("#b23a2e")
DOOR = hex_color("#5a6f78")
ROOF = hex_color("#8f8d85")


# ----------------------------------------------------------------------------- facade systems

def add_slab_tower_facade(b, zone_name, name, wall, window, pier, strip, base, bay=3.7, window_w=2.3,
                          base_top=0.0, base_glass=None, strip_width=7.5, strip_max_wall=30.0, cornice_h=1.2):
    """Residential / office slab tower on a zone: wall mass, punched windows on a `bay` grid, a light
    pier between bays, a podium-height base up to `base_top` (darker wall with glass ribbons in
    `base_glass` and wide piers), a full-height glass strip `strip_width` wide on the middle of every
    wall shorter than `strip_max_wall` (the slab ends), and a cornice.
    Adds <name>_wall/_windows/_piers/_base/_base_glass/_base_piers/_glass_strip/_cornice."""
    z = b.zone(zone_name)
    b.mass(zone_name, wall, name=name + "_wall")
    edges = z.edges(min_length=3.0)
    upper = [s for s in z.storeys if s.z0 >= base_top - 0.1]
    lower = [s for s in z.storeys if s.z0 < base_top - 0.1]
    b.window_grid(zone_name, window, bay=bay, width=window_w, name=name + "_windows", sill=0.9, head=0.6, edges=edges,
                  storeys=upper)
    b.mullions(zone_name, pier, spacing=bay, depth=0.3, width=0.5, name=name + "_piers", z0=base_top, z1=z.top, edges=edges)
    if base_top > 0:
        b.add(name + "_base", merge([wall_slab(e, 0, e.length, 0, base_top, 0.1) for e in edges]), base, "wall")
        b.window_bands(zone_name, base_glass or window, name=name + "_base_glass", sill=0.8, head=0.7, margin=0.8, proud=0.14,
                       storeys=lower, edges=edges)
        b.mullions(zone_name, pier, spacing=bay * 2, depth=0.5, width=0.9, name=name + "_base_piers", z0=0, z1=base_top, edges=edges)
        b.add(name + "_base_cornice", merge([wall_slab(e, 0, e.length, base_top - 1.0, base_top + 0.3, 0.55) for e in edges]), pier, "ornament")
    ends = [e for e in edges if e.length < strip_max_wall]
    if ends:
        strips = [wall_slab(e, e.length / 2 - strip_width / 2, e.length / 2 + strip_width / 2, base_top, z.top, 0.45) for e in ends]
        lines = [wall_panel(e, e.length / 2 - strip_width / 2, e.length / 2 + strip_width / 2, s.z1 - 0.35, s.z1, 0.47)
                 for e in ends for s in z.storeys if s.z1 > base_top]
        b.add(name + "_glass_strip", merge(strips), strip, "glass")
        b.add(name + "_strip_lines", merge(lines), pier, "structure")
    b.add(name + "_cornice", merge([wall_slab(e, 0, e.length, z.top - cornice_h, z.top + 0.6, 0.5) for e in edges]), pier, "ornament")


def add_roof_penthouse(b, zone_name, name, inset, height, color):
    """Set-back roof box (lift overrun / plant) on a zone roof."""
    z = b.zone(zone_name)
    return b.add(name, extrude(z.inset(inset), height, z.top), color, "equipment")


def add_crown_frame(b, zone_name, name, height, spacing, color, inset=0.6, fin_depth=0.9, fin_width=0.35, beam_h=0.8,
                    rake=0.0):
    """Open roof crown on a zone: vertical fins every `spacing` metres along the roof edge rising
    `height` above it, tied by a ring beam on top. `rake` > 0 makes fins grow by that fraction
    towards the middle of each wall (a pointed 'crown' outline). Adds <name>."""
    z = b.zone(zone_name)
    ring_zone = Zone(name, z.inset(inset), z.top, z.top + height)
    ms = []
    for e in ring_zone.edges(min_length=3.0):
        n = max(int(round(e.length / spacing)), 1)
        for k in range(n + 1):
            u = k * e.length / n
            h = height * (1 + rake * (1 - abs(2 * u / e.length - 1)))
            m = rotate_z(box(fin_width, fin_depth, h), e.angle + 90)
            ms.append(translate(m, *e.point(u, z.top + h / 2, -fin_depth / 2)))
        ms.append(wall_slab(e, 0, e.length, z.top + height - beam_h, z.top + height, 0.1, inset=fin_depth))
    return b.add(name, merge(ms), color, "structure")


def add_stone_podium(b, zone_name, stone, pier, glass, roof, pier_spacing=6.0, cornice_h=1.2):
    """Stone podium with a glass ribbon per storey, stone piers and a cornice.
    Adds podium_wall, podium_glass, podium_piers, podium_cornice, podium_roof."""
    z = b.zone(zone_name)
    b.mass(zone_name, stone, name="podium_wall")
    b.window_bands(zone_name, glass, name="podium_glass", sill=0.8, head=0.7, margin=0.8)
    b.mullions(zone_name, pier, spacing=pier_spacing, depth=0.45, width=0.9, name="podium_piers")
    b.add("podium_cornice", merge([wall_slab(e, 0, e.length, z.top - cornice_h, z.top + 0.4, 0.5) for e in z.edges()]), pier, "ornament")
    b.add("podium_roof", extrude(z.inset(0.6), 0.25, z.top), roof, "roof")


def add_double_door(b, edge, u_mid, leaf_w, leaf_h, color, z=0.0, name="door_main"):
    """Two-leaf entrance door on a wall, each leaf on its own hinge joint (revolute, 0..1.4 rad)."""
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u_mid + (sgn - 1) / 2 * leaf_w, u_mid + (sgn + 1) / 2 * leaf_w, z, z + leaf_h, 0.1)
        b.add(f"{name}_{side}", leaf, color, "door")
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", edge.point(u_mid + sgn * leaf_w, z, 0.05), (0, 0, 1), 0.0, 1.4)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    pod = b.zone("fill1")
    add_stone_podium(b, "fill1", POD_STONE, PIER, POD_GLASS, ROOF)
    for nm, zn in (("tower_e", "part1"), ("tower_w", "part2")):
        add_slab_tower_facade(b, zn, nm, WALL, WINDOW, PIER, STRIP, BASE, base_top=pod.top, base_glass=POD_GLASS)
        add_roof_penthouse(b, zn, nm + "_penthouse", 4.0, 3.5, PENTHOUSE)
        add_crown_frame(b, zn, nm + "_crown", 6.0, 3.7, CROWN, rake=0.35)

    # entrance and name sign on the podium wall that looks to Nanbin Road and the river (north)
    north = max(pod.edges(min_length=6.0), key=lambda e: e.normal[1] + e.length * 0.001)
    um = north.length / 2
    b.add("entrance_canopy", wall_slab(north, um - 6.0, um + 6.0, 4.6, 5.1, 3.5), PIER, "structure")
    b.add("entrance_glass", wall_slab(north, um - 5.0, um + 5.0, 0, 4.6, 0.08), POD_GLASS, "glass")
    add_double_door(b, north, um, 1.6, 3.2, DOOR)
    b.add("sign_name", wall_slab(north, um - 7.0, um + 7.0, pod.top - 3.6, pod.top - 1.6, 0.7), SIGN, "sign")
    return b


def run_tests(b):
    e, w, p = b.zone("part1"), b.zone("part2"), b.zone("fill1")
    assert len(e.storeys) == 31 and len(w.storeys) == 31 and len(p.storeys) == 5
    assert p.top < 0.3 * e.top, "the link between the towers is a low podium"
    top = b.bounds()[1][2]
    assert e.top + 5.0 < top < e.top + 10.0, top
    for nm, z in (("tower_e", e), ("tower_w", w)):
        c = b.parts[nm + "_crown"].mesh.bounds
        assert abs(c[0][2] - z.top) < 0.05, "crown stands on the roof"
        fb = z.polygon.bounds
        assert c[0][0] >= fb[0] - 0.5 and c[1][0] <= fb[2] + 0.5, "crown stays over its tower"
    assert e.polygon.distance(w.polygon) > 15.0
    assert len(b.joints) == 2
