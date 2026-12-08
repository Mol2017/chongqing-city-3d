"""REPLAY with skills from cityagent.skills (outline roof, lancet arcade + buttresses, steeple, pointed portal). Original docstring follows.

Gospel Church of Jiangbeicheng (江北福音堂), Central Park, Jiangbeizui.

A Gothic-style church rebuilt 2006-2009 (1,430 m2 on two floors). Height, tower and
materials are not documented in what was found, so this is a plausible small Gothic-revival
church on the mapped fan-shaped outline: bell tower with spire at the narrow south tip,
slate roof climbing to a wide north gable, lancet windows between buttresses.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import add_tile_roof, add_arcade, add_steeple, add_framed_portal, shape_arch_panel

WALL = hex_color("#d6cfbf")
TRIM = hex_color("#b9b1a0")
GLASS = hex_color("#2c3e50")
SLATE = hex_color("#4d5560")
LOUVRE = hex_color("#3a3f45")
DOOR = hex_color("#5a3d28")
GOLD = hex_color("#c9a227")

TOWER_W = 5.6
TOWER_Z = 22.0
SPIRE_Z = 33.2
CROSS_H = 1.8
RIDGE_SOUTH_Z, RIDGE_NORTH_Z = 16.0, 22.0


# ----------------------------------------------------------------------------- shapes (wall-local frame)

def shape_wall_poly(poly_uz, depth):
    """Flat element for a wall: a polygon drawn as (u along the wall, z up), `depth` thick, its
    back on the wall plane and its front `depth` in front of it. Put it up with place_on_wall."""
    return rotate(extrude(poly_uz if isinstance(poly_uz, Polygon) else Polygon(poly_uz), depth), 90, (1, 0, 0))






def shape_rose(radius, depth, spokes=8, rim=0.28):
    """Rose window (wall-local, centred on the origin). Returns (glass disc, stone tracery)."""
    disc = Polygon(ring(radius, n=24))
    bars = [Polygon(ring(radius + rim, n=24), [ring(radius - 0.05, n=24)[::-1]]), Polygon(ring(radius * 0.22, n=12))]
    for k in range(spokes):
        bar = Polygon([(0, -0.07), (radius, -0.07), (radius, 0.07), (0, 0.07)])
        bars.append(affinity.rotate(bar, 360.0 * k / spokes, origin=(0, 0)))
    return shape_wall_poly(disc, depth), shape_wall_poly(unary_union(bars), depth + 0.08)






# ----------------------------------------------------------------------------- elements



def add_gable_front(b, edge, z_eave, z_peak, wall, glass, trim, lancets, rose=None):
    """Gable end on a wall: triangular gable wall from the eaves to the peak, a group of lancets
    (`lancets` = [(u offset from the centre, width, z0, z1)]) and an optional rose window
    (`rose` = (z centre, radius)).
    Parts: gable_wall, gable_lancets, gable_lancet_trim, rose_window, rose_tracery."""
    L = edge.length
    b.add("gable_wall", place_on_wall(shape_wall_poly([(0, 0), (L, 0), (L / 2, z_peak - z_eave)], 0.25), edge, 0.0, z_eave),
          wall, "wall")
    gl, tr = [], []
    for du, w, z0, z1 in lancets:
        tr.append(place_on_wall(shape_arch_panel(w + 0.5, z1 - z0 + 0.5, 0.1, 0.9), edge, L / 2 + du, z0 - 0.25))
        gl.append(place_on_wall(shape_arch_panel(w, z1 - z0, 0.16, 0.9), edge, L / 2 + du, z0))
    b.add("gable_lancets", merge(gl), glass, "window")
    b.add("gable_lancet_trim", merge(tr), trim, "ornament")
    if rose:
        zc, r = rose
        disc, tracery = shape_rose(r, 0.1)
        b.add("rose_window", place_on_wall(disc, edge, L / 2, zc, 0.25), glass, "window")
        b.add("rose_tracery", place_on_wall(tracery, edge, L / 2, zc, 0.25), trim, "ornament")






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
    nave = b.zone("main")
    edges = nave.edges(min_length=1.0, simplify=0)
    tip = min((e for e in edges if e.facing in ("S", "SE", "SW")), key=lambda e: e.length)   # the narrow south end
    north = max((e for e in edges if e.facing == "N"), key=lambda e: e.length)
    sides = [e for e in edges if e.length > 20 and e is not north]

    # L1: tower at the tip, spire zone above it
    inward = -tip.normal
    tc = tip.point(tip.length / 2)[:2] + inward * (TOWER_W / 2 - 0.4)
    d = tip.direction
    sq = [tc + d * sx * TOWER_W / 2 + inward * sy * TOWER_W / 2 for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    b.add_zone("tower", Polygon(sq), 0.0, TOWER_Z, levels=2)
    b.add_zone("spire", Polygon(sq), TOWER_Z, SPIRE_Z + CROSS_H, levels=1, kind="roof")
    b.add_zone("belfry", Polygon(sq), 15.6, 20.6, levels=1)
    b.add_zone("nave_bays", nave.polygon, 0.0, nave.top, levels=1)

    # nave walls, plinth, eaves, roof                         [skill: add_tile_roof(fit="outline")]
    b.mass("main", WALL, name="nave_wall")
    b.add("nave_plinth", extrude(nave.polygon.buffer(0.18, join_style=2), 0.9), TRIM, "wall")
    b.add("nave_eaves", extrude(nave.polygon.buffer(0.4, join_style=2), 0.4, nave.top - 0.35), TRIM, "ornament")
    add_tile_roof(b, "main", form="gable", rise=RIDGE_NORTH_Z - nave.top, overhang=0.0, fit="outline", ridge_bearing=north.angle - 90.0,
                  tile=SLATE, eave=SLATE, name="nave_roof")
    rename_part(b, "nave_roof_tiles", "nave_roof")

    # side walls: lancets between buttresses                  [skill: add_arcade(pointed, buttresses)]
    side_facing = sorted({e.facing for e in sides})
    add_arcade(b, "nave_bays", bay=7.0, width=1.6, sill=5.6, head=nave.top - 12.0, pointed=0.9, buttresses=True, facing=side_facing,
               opening=GLASS, trim=TRIM, buttress_color=TRIM, relief=0.16, name="nave")
    rename_part(b, "nave_openings", "nave_lancets")
    add_arcade(b, "nave_bays", bay=7.0, width=1.3, sill=1.5, head=nave.top - 3.3, facing=side_facing, opening=GLASS, name="nave_low")
    add_gable_front(b, north, nave.top, RIDGE_NORTH_Z, WALL, GLASS, TRIM,
                    lancets=[(-5.2, 1.5, 4.8, 11.0), (0.0, 1.9, 4.8, 12.4), (5.2, 1.5, 4.8, 11.0)], rose=(16.4, 1.8))

    # bell tower with the main door                           [skills: add_steeple, add_arcade, add_framed_portal]
    tower = b.zone("tower")
    b.mass("tower", WALL, name="tower_shaft")
    b.add("tower_courses", merge([extrude(tower.polygon.buffer(0.2, join_style=2), 0.35, h - 0.35) for h in (7.0, 14.6, TOWER_Z)]),
          TRIM, "ornament")
    add_arcade(b, "belfry", width=1.5, sill=0.0, head=0.0, pointed=0.9, opening=LOUVRE, trim=TRIM, relief=0.16, name="tower_belfry")
    add_steeple(b, "tower", height=SPIRE_Z - TOWER_Z, sides=8, pinnacle_height=3.2, cross_height=CROSS_H, roof=SLATE, trim=TRIM,
                cross_color=GOLD, name="tower")
    rename_part(b, "tower_cross", "spire_cross")
    south = max(tower.edges(min_length=1.0, simplify=0), key=lambda e: float(e.normal @ tip.normal))
    add_framed_portal(b, "tower", facing=south.facing, width=2.6, height=4.6, pointed=0.9, leaf_width=1.25, leaf_height=2.9,
                      frame=TRIM, glass=GLASS, door=DOOR, name="door_main")
    for side, short in (("left", "l"), ("right", "r")):
        j = b.joints.pop(f"door_main_{side}_hinge")
        j.name = f"door_main_{short}_hinge"
        b.joints[j.name] = j
    b.add("tower_window", place_on_wall(shape_arch_panel(1.1, 3.6, 0.16, 0.9), south, south.length / 2, 8.4), GLASS, "window")
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - (SPIRE_Z + CROSS_H)) < 0.3, f"top {hi[2]:.1f}"
    assert abs(b.parts["nave_roof"].mesh.bounds[1][2] - RIDGE_NORTH_Z) < 0.01
    spire = b.parts["tower_spire"].mesh.bounds
    assert abs(spire[0][2] - TOWER_Z) < 0.01 and abs(spire[1][2] - SPIRE_Z) < 0.01
    assert len(b.parts["nave_lancets"].mesh.faces) > 0 and "rose_window" in b.parts
    assert len(b.joints) == 2 and len(b.zone("main").storeys) == 2
    assert b.triangle_count() < 120_000
