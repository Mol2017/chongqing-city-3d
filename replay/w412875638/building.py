"""REPLAY of 千佛寺 (w412875638) with the evolved skill library.

The podium (stone base, pilaster columns, painted band, tiled pent eave, terrace balustrade), the
hall plots (largest inscribed rectangles) and the halls (plinth, columns, band, doors, single and
double-eave roofs, finial) are all built from cityagent.skills. Only the composition is kept.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import (add_stone_courses, add_colonnade, add_bracket_band, add_skirt_eave, add_balustrade, add_hall_zones,
                              add_stone_platform, add_lattice_doors, add_double_eave_roof, add_tile_roof, shape_roof_finial,
                              shape_tile_roof)

WALL = hex_color("#d9a13c")
RED = hex_color("#9f2b22")
TILE = hex_color("#50565a")
RIDGE = hex_color("#8b8f8c")
BAND = hex_color("#2c5f6e")
STONE = hex_color("#bdb6a4")
RAIL = hex_color("#d9d5c8")
LATTICE = hex_color("#6e2a20")
WINDOW = hex_color("#3b2c28")
GOLD = hex_color("#d1a93a")
TERRACE = hex_color("#a9a497")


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


def hall(b, zone_name, towards, column_h, roof_rise, upper_h=0.0, bay=3.6, plinth_h=0.9, finial_h=1.5):
    """One temple hall on the rectangular zone `zone_name` (registered by add_hall_zones), dressed
    with skills; the front is the long side looking along `towards`. Returns the top height."""
    nm = zone_name
    outer = b.zone(nm)
    z0 = outer.base
    zf, z_eave = z0 + plinth_h, z0 + plinth_h + column_h
    (cx, cy), L, W, _ = oriented_box(outer.polygon)
    gallery = min(1.8, W * 0.14)
    long_edges = [e for e in outer.edges() if e.length > 0.99 * L]
    front = max(long_edges, key=lambda e: e.normal[0] * towards[0] + e.normal[1] * towards[1]).facing
    add_stone_platform(b, nm, height=plinth_h, margin=0.8, steps_width=min(6.0, 0.4 * L), rail_height=0.0, facing=front,
                       color=STONE, name=f"{nm}_plinth")
    cella = b.add_zone(f"{nm}_cella", outer.inset(gallery), zf, z_eave, levels=1)
    walls = [extrude(cella.polygon, column_h, zf)]
    add_colonnade(b, nm, bay=bay, radius=0.26, out=-0.3, z0=zf, z1=z_eave - 0.8, beam_depth=0.0, base_height=0.35,
                  color=RED, base_color=RED, name=nm)
    add_bracket_band(b, nm, z=z_eave - 0.8, height=0.8, detail=0, out=0.0, band_color=BAND, name=nm)
    add_lattice_doors(b, f"{nm}_cella", facing=front, bay=bay, height=column_h - 1.5, hinged=False, lattice=None, door=LATTICE,
                      frame=RED, name=f"{nm}_doors")
    if upper_h > 0:
        up = b.add_zone(f"{nm}_upper", outer.inset(gallery + 0.3), z_eave, z_eave + upper_h, levels=1)
        walls.append(extrude(up.polygon, upper_h + 0.4, z_eave - 0.4))
        add_colonnade(b, f"{nm}_upper", bay=bay, radius=0.2, out=0.15, z0=z_eave + 0.5, z1=z_eave + upper_h - 0.7, beam_depth=0.0,
                      base_height=0.3, color=RED, base_color=RED, name=nm)
        add_bracket_band(b, f"{nm}_upper", z=z_eave + upper_h - 0.7, height=0.7, detail=0, out=0.08, band_color=BAND, name=nm)
        ridge = add_double_eave_roof(b, f"{nm}_upper", skirt_z=z_eave, skirt_depth=gallery + 0.3 + 1.5, skirt_rise=0.9, form="hip",
                                     rise=roof_rise, overhang=1.7, upturn=0.8, curve=1.5, detail=1, tile=TILE, ridge=RIDGE,
                                     eave=RED, name=f"{nm}_roof")
    else:
        ridge = add_tile_roof(b, nm, form="hip", rise=roof_rise, overhang=1.7, upturn=0.8, curve=1.5, detail=1, tile=TILE,
                              ridge=RIDGE, eave=RED, name=f"{nm}_roof")
    b.add(f"{nm}_wall", merge(walls), WALL, "wall")
    rename_part(b, f"{nm}_roof_ridges", f"{nm}_ridge")
    b.add(f"{nm}_finial", translate(shape_roof_finial(finial_h, 0.42, "ball"), cx, cy, ridge + 0.2), GOLD, "ornament")
    return ridge + 0.2 + finial_h


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    z_pod = z.storeys[1].z1
    eave_rise, rail_inset = 1.5, 2.6

    # ---- podium: wall, stone base, lattice windows, pilaster columns, painted band, pent eave, terrace
    b.add_zone("base", z.polygon, 0.0, z_pod, levels=2)
    b.mass("base", WALL, name="podium_wall")
    add_stone_courses(b, "base", course=99.0, base_height=1.4, base_proud=0.25, base_color=STONE, name="podium")
    b.window_grid("main", WINDOW, bay=3.6, width=3.6 * 0.42, name="podium_windows", sill=1.6, head=1.0, storeys=z.storeys[:2],
                  edges=z.edges(min_length=3.0))
    add_colonnade(b, "base", bay=3.6, radius=0.24, out=0.12, z0=1.4, z1=z_pod - 0.8, beam_depth=0.0, base_height=0.35,
                  color=RED, base_color=RED, name="podium")
    add_bracket_band(b, "base", z=z_pod - 0.8, height=0.8, detail=0, out=0.13, band_color=BAND, name="podium")
    add_skirt_eave(b, "base", z=z_pod, depth=1.2, rise=eave_rise, inward=rail_inset - 1.2, upturn=0.0, tile=TILE, ridge=RIDGE,
                   eave=RED, name="podium_eave")
    z_terr = z_pod + eave_rise
    b.add("terrace_floor", extrude(z.inset(rail_inset - 1.2 - 0.1), 0.12, z_terr - 0.02), TERRACE, "floor")
    add_balustrade(b, "base", z=z_terr, inset=rail_inset - 1.2 + 0.4, height=1.1, post_spacing=2.4, color=RAIL, name="balustrade_terrace")

    # ---- halls on the largest rectangles inside the outline
    names = add_hall_zones(b, "main", count=3, height=[0.9 + 4.8, 0.6 + 4.0, 0.6 + 3.4], inset=3.2, gap=2.5, min_size=4.5,
                           max_aspect=2.6, base=z_terr, wall=None, prefix="hall")
    c1 = b.zone(names[0]).polygon.centroid
    top = hall(b, names[0], (-1.0, -1.0), column_h=4.8, roof_rise=4.8, upper_h=2.6)       # front towards the river (south-west)
    for nm, (ch, rr) in zip(names[1:], ((4.0, 3.2), (3.4, 2.6))):
        c2 = b.zone(nm).polygon.centroid
        hall(b, nm, (c1.x - c2.x, c1.y - c2.y), column_h=ch, roof_rise=rr, bay=3.0, plinth_h=0.6, finial_h=1.0)
    for old, new in (("hall_1", "hall_main"), ("hall_2", "hall_side"), ("hall_3", "pavilion")):
        for k in list(b.parts):
            if k.startswith(old):
                rename_part(b, k, new + k[len(old):])

    # ---- gate in the podium wall on the river side, with a tiled hood
    gate_e = max(z.edges(min_length=8.0), key=lambda e: -(e.normal[0] + e.normal[1]) + e.length * 0.01)
    um = gate_e.length / 2
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(gate_e, um + (sgn - 1) / 2 * 1.5, um + (sgn + 1) / 2 * 1.5, 0, 3.6, 0.32)
        b.add(f"door_main_{side}", leaf, RED, "door")
        b.joint(f"door_main_{side}_hinge", "revolute", f"door_main_{side}", gate_e.point(um + sgn * 1.5, 0, 0.3), (0, 0, 1), 0.0, 1.4)
    hood = shape_tile_roof(6.0, 1.6, rise=1.4, form="hip", overhang=0.6, upturn=0.4)
    p = gate_e.point(um, 4.3, 0.6)
    b.add("gate_hood", translate(rotate_z(hood, gate_e.angle), p[0], p[1], p[2]), TILE, "roof")
    b.add("gate_frame", merge(wall_slab(gate_e, um - 2.4, um - 1.6, 0, 4.4, 0.45), wall_slab(gate_e, um + 1.6, um + 2.4, 0, 4.4, 0.45),
                              wall_slab(gate_e, um - 2.4, um + 2.4, 3.7, 4.4, 0.45)), STONE, "structure")
    b.hall_top = top
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 4 and abs(z.top - 18.0) < 0.01
    top = b.bounds()[1][2]
    assert 21.0 < top < 26.1, top
    assert abs(top - b.hall_top) < 0.05, "the main hall finial is the highest point"
    foot = z.polygon.buffer(2.5)
    for nm in ("hall_main_wall", "hall_main_columns"):
        m = b.parts[nm].mesh
        hull = Polygon([(m.bounds[0][0], m.bounds[0][1]), (m.bounds[1][0], m.bounds[0][1]), (m.bounds[1][0], m.bounds[1][1]), (m.bounds[0][0], m.bounds[1][1])])
        assert foot.buffer(8).contains(hull), nm
    assert b.parts["hall_main_plinth"].mesh.bounds[0][2] >= z.storeys[1].z1, "halls stand on the terrace"
    assert "hall_side_roof_tiles" in b.parts and len(b.joints) == 2
