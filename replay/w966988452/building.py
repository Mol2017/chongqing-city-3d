"""REPLAY of Dongshuimen gate (w966988452) with the evolved skill library: the arch tunnel + ring,
battlements, stone courses + plinth and name tablet come from cityagent.skills."""
from cityagent.sdk import *
import math
from cityagent.skills import add_arch_passage, add_battlements, add_stone_courses, add_name_plaque

STONE, COURSE, RING = hex_color("#8e8474"), hex_color("#6f675a"), hex_color("#a39986")
TABLET, TABLET_FIELD, PAVING = hex_color("#b7ae9b"), hex_color("#5c4a3a"), hex_color("#77705f")
PLINTH, WALK = hex_color("#6d6a5c"), hex_color("#9d9584")
NORTH = ["N", "NE", "NW"]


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
    main = b.zone("main")
    walk = main.top - 1.0                       # wall-walk level; battlements make up the rest
    arch_w, arch_h = 3.1, 4.5
    b.add_zone("wall", main.polygon, main.base, walk, levels=1)

    add_arch_passage(b, "wall", width=arch_w, height=arch_h, facing=NORTH, ring=0.45, color=STONE, ring_color=RING,
                     floor_color=PAVING, name="gate")
    rename_part(b, "gate_arch_ring", "arch_ring")
    add_stone_courses(b, "wall", course=0.45, joint=1.3, base_height=0.7, base_proud=0.1, door_gap=arch_w + 0.9,
                      door_height=arch_h + 0.45, door_facing=NORTH, through=True, color=COURSE, base_color=PLINTH, name="stone")
    b.add("walk_paving", extrude(main.inset(0.5), 0.06, walk), WALK, "floor")
    add_name_plaque(b, "wall", width=2.2, height=0.8, z=arch_h + 0.7, proud=0.12, facing=NORTH, board=TABLET, field=TABLET_FIELD,
                    name="name_tablet")
    add_battlements(b, "wall", merlon=0.9, gap=0.55, height=1.0, base=0.4, thickness=0.5, facing=["N", "NE", "E"], color=STONE)
    b.arch = (arch_w, arch_h)
    return b


def run_tests(b):
    for name in ("gate_stone", "arch_ring", "battlements", "name_tablet", "stone_courses"):
        assert name in b.parts, name
    assert b.storey_count == 1
    top = b.bounds()[1][2]
    assert abs(top - b.height) < 0.3, top
    solid = b.footprint.area * (b.height - 1.0)
    w, h = b.arch
    tunnel = (w * (h - w / 2) + math.pi * (w / 2) ** 2 / 2) * 6.0
    vol = abs(b.parts["gate_stone"].mesh.volume)
    assert solid - 1.4 * tunnel < vol < solid - 0.8 * tunnel, (vol, solid, tunnel)
    assert b.triangle_count() < 20000 and len(b.joints) == 0
