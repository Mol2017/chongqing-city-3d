"""REPLAY with skills from cityagent.skills (floating box, stone courses, slot windows, roof monitors, framed portal). Original docstring follows.

长江汇当代美术馆 (Changjianghui Modern Arts), Danzishi: art museum on an irregular mapped outline,
about 30 m, 6 storeys (estimated).

No verified facts on the exterior, so this is a plausible contemporary museum: a stone body with a
few slot windows, a recessed glass clerestory, a dark metal top box, saw-tooth roof lights and a deep
entrance portal on the road side.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import add_floating_box, add_stone_courses, add_slot_windows, add_roof_monitors, add_framed_portal

STONE = hex_color("#cfc8b7")
JOINT = hex_color("#b2ab9b")
SLOT = hex_color("#2f3d45")
CLERESTORY = hex_color("#5a7884")
ZINC = hex_color("#57585a")
SEAM = hex_color("#6c6d70")
ROOF = hex_color("#8e8f8a")
MONITOR_GLASS = hex_color("#86a6b0")
PORTAL = hex_color("#3a3b3d")
DOOR = hex_color("#6f8690")
SIGN = hex_color("#c7402d")


# ----------------------------------------------------------------------------- facade systems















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
    z_body = st[-3].z1          # stone body: all but the top two storeys

    # body + recessed clerestory + floating top box            [skill: add_floating_box]
    add_floating_box(b, "main", levels=1, inset=2.0, overhang=0.0, parapet=0.0, seam_spacing=1.5, detail=1, wall=STONE, glass=CLERESTORY,
                     box_color=ZINC, seam_color=SEAM, name="top")
    rename_part(b, "top_body", "gallery_wall")
    rename_part(b, "top_glass", "clerestory_glass")
    add_stone_courses(b, "main", course=1.2, joint=3.0, z0=0.0, z1=z_body, color=JOINT, name="stone_joints")   # [skill]
    add_slot_windows(b, "main", bay=3.0, width=0.7, density=4, seed=3, last_level=len(st) - 2, color=SLOT, name="slot_windows")   # [skill]
    b.add("roof_slab", extrude(z.inset(0.5), 0.12, z.top - 0.04), ROOF, "roof")

    # saw-tooth roof lights along the long axis, glazed side to the north   [skill: add_roof_monitors]
    add_roof_monitors(b, "main", count=5, width=4.0, height=3.0, length_ratio=0.68, pitch=5.0, toward="N", body=ZINC,
                      glass=MONITOR_GLASS, name="roof_monitors")

    # entrance on the longest wall that looks towards the road on the south-east   [skill: add_framed_portal]
    road = [e for e in z.edges(min_length=12.0) if e.facing in ("S", "SE", "E")]
    front = max(road or z.edges(), key=lambda e: e.length)
    add_framed_portal(b, "main", facing=front.facing, width=11.0, height=8.0, depth=2.4, leaf_width=1.6, leaf_height=3.0,
                      frame=PORTAL, glass=CLERESTORY, door=DOOR, name="door_main")
    rename_part(b, "door_main_portal", "entrance_portal")
    rename_part(b, "door_main_glass", "entrance_glass")
    b.add("sign_museum", wall_slab(front, front.length * 0.5 + 8.0, front.length * 0.5 + 8.9, 3.0, 13.0, 0.5), SIGN, "sign")
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 6 and abs(z.top - 30.0) < 0.01
    top = b.bounds()[1][2]
    assert z.top <= top <= z.top + 4.0, top
    c = b.zone("top_band")      # zone registered by the skill (was "clerestory")
    assert z.polygon.contains(c.polygon), "the clerestory is recessed inside the outline"
    assert b.parts["top_box"].mesh.bounds[0][2] >= c.top - 0.01, "the top box floats above the clerestory"
    m = b.parts["roof_monitors"].mesh.bounds
    fb = z.polygon.bounds
    assert m[0][0] > fb[0] and m[1][0] < fb[2] and m[0][1] > fb[1] and m[1][1] < fb[3], "roof lights stay on the roof"
    assert len(b.joints) == 2
