"""Masonry towers and churches: corner quoins and a steeple.

Merged from the Danzishi clock tower (add_corner_quoins) and the Jiangbei Gospel Church
(add_bell_tower: spire, pinnacles, cross). The clock itself, cornices / string courses and plain
masts are in the modern family (add_clock_face, add_belt_bands, add_spire); pyramid roofs are
add_pavilion_roof(upturn=0) and arched belfry openings add_arcade(louvres=...) of this family.
"""
from cityagent.sdk import *
import math
import numpy as np
from cityagent.skills.trad_common import *
from cityagent.skills.trad_roofs import _finial


def add_corner_quoins(b, zone_name, course=0.6, long=1.3, short=0.8, proud=0.1, z0=None, z1=None, detail=0,
                      color=_BRICK_RED, name="quoins"):
    """Corner quoins: alternating long / short blocks at both ends of every wall of a zone, one
    per `course` of height, between z0 and z1 (default: the whole zone). The blocks shrink on
    short walls, and at most 40 courses are drawn (taller courses on a tall tower).
    detail 0: flat panels standing `proud` off the wall; detail 1: solid blocks.
    Parts: <name>. Cost: 4 triangles per course per wall at detail 0 (about 640 on a 4-sided,
    24 m shaft), 24 at detail 1."""
    zone = b.zone(zone_name)
    za = zone.base if z0 is None else z0
    zb = zone.top if z1 is None else z1
    n = min(max(int(round((zb - za) / max(course, 0.2))), 1), 40)
    h = (zb - za) / n
    ms = []
    for e in _all_edges(zone, 1.0):
        lo, sh = min(long, 0.3 * e.length), min(short, 0.2 * e.length)
        for k in range(n):
            w, w2 = (lo, sh) if k % 2 == 0 else (sh, lo)
            a, c = za + k * h, za + (k + 1) * h - min(0.04, 0.1 * h)
            if detail >= 1:
                ms += [wall_slab(e, 0, w, a, c, proud), wall_slab(e, e.length - w2, e.length, a, c, proud)]
            else:
                ms += [wall_panel(e, 0, w, a, c, proud), wall_panel(e, e.length - w2, e.length, a, c, proud)]
    _put(b, name, ms, color, "ornament")
    return n


def add_steeple(b, zone_name, height=None, sides=8, pinnacles=True, pinnacle_height=None, cross_height=1.8,
                roof=_SLATE, trim=_STONE, cross_color=_GOLD, name="steeple"):
    """Steeple on top of a (roughly square) tower zone: a spire of `sides` faces rising `height`
    above the zone top (default 1.6 x the tower width, 20 m at most), a pinnacle on a block at each
    of the four corners, and a cross on the tip (cross_height=0: none; use shape_roof_finial for
    another ornament). On an oblong zone the spire is fitted to the shorter side.
    Parts: <name>_spire, <name>_pinnacles, <name>_cross. Returns the z of the tip.
    Cost: 2 x sides + 4 x 20 + 24 triangles (about 120)."""
    zone = b.zone(zone_name)
    (cx, cy), L, W, ang = _main_rect(zone.polygon, 1.5)
    H = height if height else min(1.6 * W, 20.0)
    n = max(int(sides), 3)
    r = max(W / 2 - 0.25, 0.3) / math.cos(math.pi / n)
    spire = rotate_z(cone(r, H, n, (cx, cy, zone.top)), _HALF / n + ang, (cx, cy, 0))
    _put(b, f"{name}_spire", spire, roof, "roof")
    if pinnacles:
        ph = pinnacle_height if pinnacle_height else min(0.3 * H, 0.6 * W)
        pw = min(0.9, 0.2 * W)
        pins = []
        for px, py in _rect_points((cx, cy), L - 1.1 * pw, W - 1.1 * pw, ang):
            pins.append(rotate_z(box(pw, pw, pw, (px, py, zone.top + pw / 2)), ang, (px, py, 0)))
            pins.append(rotate_z(cone(pw * 0.67, ph, 4, (px, py, zone.top + pw)), _QUARTER / 2 + ang, (px, py, 0)))
        _put(b, f"{name}_pinnacles", pins, trim, "ornament")
    top = zone.top + H
    if cross_height > 0:
        cross = translate(rotate_z(_finial(cross_height + 0.4, style="cross"), ang), cx, cy, top - 0.4)
        _put(b, f"{name}_cross", cross, cross_color, "ornament")
        top += cross_height
    return top
