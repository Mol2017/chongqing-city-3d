"""Chongqing Rural Commercial Bank Financial Building (重庆农村商业银行大厦), Jiangbeizui.

218 m, 42 storeys (CTBUH), light blue glass, red bank sign at the top (press report).
The massing is not documented in what was found: modelled as two glass slabs parted by a
recessed slot, with crowns of different height; the taller crown carries the sign.
"""
import math

import numpy as np

from cityagent.sdk import *

BODY = hex_color("#b4d3e6")
BAND = hex_color("#86b6d6")
MULLION = hex_color("#e3eaee")
SPANDREL = hex_color("#c9d6de")
SLOT_GLASS = hex_color("#2b4a63")
CROWN_GLASS = hex_color("#a6cae2")
SIGN_RED = hex_color("#c8242b")
CANOPY = hex_color("#d8dde0")
DOOR = hex_color("#2f4f66")

ROOF_Z = 193.0            # top of the 42 occupied floors (4.6 m each); crowns above
CROWN_B_Z = 206.0         # the lower crown; the higher one reaches the spec height
SLOT_W = 4.5
SLOT_SETBACK = 2.0
SIGN_CHARS = 8            # 重庆农村商业银行


# ----------------------------------------------------------------------------- shapes

def split_slabs(poly, gap, offset=0.0, setback=0.0):
    """Cut a roughly rectangular plate along its long axis into two slabs with a slot `gap` wide
    between them (`offset` shifts the slot sideways). Returns (slab_a, slab_b, slot); the slot
    polygon is shortened by `setback` at both ends so it reads as a recess."""
    (cx, cy), length, width, ang = oriented_box(poly)
    d = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    n = np.array([-d[1], d[0]])
    c = np.array([cx, cy]) + n * offset
    big = length + width

    def strip(o0, o1, half_len):
        return Polygon([c + d * s * half_len + n * o for s, o in ((-1, o0), (1, o0), (1, o1), (-1, o1))])

    a = poly.intersection(strip(gap / 2, big, big))
    bb = poly.intersection(strip(-big, -gap / 2, big))
    slot = poly.intersection(strip(-gap / 2 - 0.3, gap / 2 + 0.3, length / 2 - setback))
    return a, bb, slot


# ----------------------------------------------------------------------------- elements

def add_curtain_wall(b, zone_name, prefix, body, band, mullion, spandrel, mullion_spacing=1.5, head=1.0):
    """Unitised glass curtain wall on one prismatic zone: glass body, a deeper ribbon per storey,
    vertical mullions and a thin spandrel line at each floor.
    Parts: <prefix>_glass, _bands, _mullions, _spandrels."""
    b.mass(zone_name, body, "glass", name=f"{prefix}_glass")
    b.window_bands(zone_name, band, name=f"{prefix}_bands", sill=0.0, head=head, margin=0.2)
    b.spandrels(zone_name, spandrel, height=0.35, proud=0.1, name=f"{prefix}_spandrels")
    b.mullions(zone_name, mullion, spacing=mullion_spacing, depth=0.3, width=0.12, name=f"{prefix}_mullions")


def add_crown_screen(b, zone_name, prefix, glass, mullion, mullion_spacing=1.5, coping_h=0.7):
    """Glass crown screen on a zone: lighter glass box, full-height mullions, a projecting coping.
    Parts: <prefix>_glass, _mullions, _coping."""
    z = b.zone(zone_name)
    b.mass(zone_name, glass, "glass", name=f"{prefix}_glass")
    b.mullions(zone_name, mullion, spacing=mullion_spacing, depth=0.3, width=0.1, name=f"{prefix}_mullions")
    b.add(f"{prefix}_coping", extrude(z.polygon.buffer(0.3, join_style=2), coping_h, z.top - coping_h + 0.05), mullion, "ornament")


def add_roof_sign(b, name, zone_name, color, chars, char_h, drop, min_length=20.0, proud=0.45):
    """Roof sign as a row of `chars` square blocks (one per character), `char_h` high, hung `drop`
    below the top of a crown zone on each of its walls longer than `min_length`."""
    z = b.zone(zone_name)
    ms = []
    for e in z.edges(min_length=min_length):
        pitch = char_h * 1.35
        start = (e.length - (chars - 1) * pitch) / 2
        for k in range(chars):
            u = start + k * pitch
            ms.append(wall_slab(e, u - char_h / 2, u + char_h / 2, z.top - drop - char_h, z.top - drop, proud))
    b.add(name, merge(ms), color, "sign")


def add_canopy_doors(b, zone_name, facing, width, depth, z, canopy_color, door_color, recess=0.0,
                     door_w=1.1, door_h=2.8, swing=1.4):
    """Flat entrance canopy at the middle of the wall of a zone that faces `facing`, with a pair
    of hinged doors under it (set back by `recess` when the entrance sits in a recess).
    Parts: canopy_main, door_main_l, door_main_r."""
    e = max((x for x in b.zone(zone_name).edges() if x.facing == facing), key=lambda x: x.length)
    u = e.length / 2
    b.add("canopy_main", wall_slab(e, u - width / 2, u + width / 2, z, z + 0.4, depth, inset=recess + 0.1), canopy_color, "roof")
    for side, sgn in (("l", -1), ("r", 1)):
        name = f"door_main_{side}"
        u0, u1 = sorted((u, u + sgn * door_w))
        b.add(name, wall_slab(e, u0, u1, 0.05, door_h, 0.08 - recess, inset=recess), door_color, "door")
        h = e.point(u + sgn * door_w, 0.05, 0.04 - recess)
        b.joint(f"{name}_hinge", "revolute", name, h, (0, 0, sgn), 0.0, swing)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    top = b.height
    a, c, slot = split_slabs(b.footprint, SLOT_W, offset=0.8, setback=SLOT_SETBACK)

    for tag, poly, crown_top in (("a", a, top), ("b", c, CROWN_B_Z)):
        b.add_zone(f"slab_{tag}", poly, 0.0, ROOF_Z, levels=42)
        add_curtain_wall(b, f"slab_{tag}", f"slab_{tag}", BODY, BAND, MULLION, SPANDREL)
        b.add_zone(f"crown_{tag}", poly, ROOF_Z, crown_top, levels=1, kind="crown")
        add_crown_screen(b, f"crown_{tag}", f"crown_{tag}", CROWN_GLASS, MULLION)

    b.add_zone("slot", slot, 0.0, ROOF_Z + 6.0, levels=1)
    b.mass("slot", SLOT_GLASS, "glass", name="slot_glass")

    add_roof_sign(b, "sign_bank", "crown_a", SIGN_RED, SIGN_CHARS, 3.4, 2.0)
    add_canopy_doors(b, "main", "SW", 11.0, 4.0, 5.6, CANOPY, DOOR, recess=SLOT_SETBACK)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - b.height) < 0.5, f"top {hi[2]:.1f}"
    assert len(b.zone("slab_a").storeys) == 42 and len(b.zone("slab_b").storeys) == 42
    assert b.zone("crown_a").top > b.zone("crown_b").top > ROOF_Z
    assert b.zone("slab_a").polygon.distance(b.zone("slab_b").polygon) > SLOT_W - 0.1
    assert "sign_bank" in b.parts and len(b.joints) == 2
    assert b.triangle_count() < 120_000
