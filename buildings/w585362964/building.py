"""Gospel Church of Jiangbeicheng (江北福音堂), Central Park, Jiangbeizui.

A Gothic-style church rebuilt 2006-2009 (1,430 m2 on two floors). Height, tower and
materials are not documented in what was found, so this is a plausible small Gothic-revival
church on the mapped fan-shaped outline: bell tower with spire at the narrow south tip,
slate roof climbing to a wide north gable, lancet windows between buttresses.
"""
import math

import numpy as np

from cityagent.sdk import *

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


def lancet_outline(width, height, rise_ratio=0.9, n=6):
    """(u, z) outline of a pointed (lancet) arch opening centred on u=0, standing on z=0.
    rise_ratio = arch rise / width (0.87 is the equilateral Gothic arch)."""
    w = width
    rise = min(rise_ratio * w, height * 0.8)
    hs = height - rise
    k = rise / (w * math.sin(math.radians(60)))
    right = [(-w / 2 + w * math.cos(a), hs + w * math.sin(a) * k) for a in np.radians(np.linspace(0, 60, n + 1))]
    left = [(-x, z) for x, z in right[-2::-1]]
    return [(-w / 2, 0.0), (w / 2, 0.0)] + right + left


def shape_lancet(width, height, depth, rise_ratio=0.9):
    """Pointed-arch window or door leaf (wall-local frame, centred on u=0, sill at z=0)."""
    return shape_wall_poly(lancet_outline(width, height, rise_ratio), depth)


def shape_rose(radius, depth, spokes=8, rim=0.28):
    """Rose window (wall-local, centred on the origin). Returns (glass disc, stone tracery)."""
    disc = Polygon(ring(radius, n=24))
    bars = [Polygon(ring(radius + rim, n=24), [ring(radius - 0.05, n=24)[::-1]]), Polygon(ring(radius * 0.22, n=12))]
    for k in range(spokes):
        bar = Polygon([(0, -0.07), (radius, -0.07), (radius, 0.07), (0, 0.07)])
        bars.append(affinity.rotate(bar, 360.0 * k / spokes, origin=(0, 0)))
    return shape_wall_poly(disc, depth), shape_wall_poly(unary_union(bars), depth + 0.08)


def shape_ridge_roof(eave_ring, z_eave, ridge_a, ridge_b):
    """Pitched roof from any eave outline (xy ring at z_eave) up to a ridge line ridge_a -> ridge_b
    (xyz; the ridge may slope). Every eave point is tied to the nearer end of the ridge, so
    the two long sides become roof planes and the short ends become gables or hips."""
    pts = np.asarray(eave_ring, float)[:, :2]
    if not Polygon(pts).exterior.is_ccw:
        pts = pts[::-1]
    a, c = np.asarray(ridge_a, float), np.asarray(ridge_b, float)
    axis = c[:2] - a[:2]
    pick = ((pts - a[:2]) @ axis) / (axis @ axis) >= 0.5
    n = len(pts)
    verts = np.vstack([np.column_stack([pts, np.full(n, z_eave)]), a, c, np.r_[pts.mean(axis=0), z_eave]])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        ri, rj = n + int(pick[i]), n + int(pick[j])
        faces.append((i, j, ri))
        if ri != rj:
            faces.append((j, rj, ri))
        faces.append((j, i, n + 2))                   # underside
    return trimesh.Trimesh(vertices=verts, faces=np.asarray(faces), process=False)


def shape_cross(height, arm, bar=0.2):
    """Latin cross standing on the origin."""
    return merge(box(bar, bar, height, (0, 0, height / 2)), box(arm, bar, bar, (0, 0, height * 0.68)))


# ----------------------------------------------------------------------------- elements

def add_lancet_bays(b, prefix, zone_name, edges, bays, win_w, win_z0, win_z1, glass, trim, wall_trim,
                    low_window=None, trim_start=1.0, trim_end=1.0, buttress=(0.9, 1.1, 0.6), buttress_z=(6.5, 11.5)):
    """Gothic side wall: `bays` bays per wall, a lancet window (win_z0..win_z1) in each, an
    optional small window below (low_window = (z0, z1, width)) and two-step buttresses on the
    bay lines. trim_start / trim_end shorten the bay run at the two ends of every wall
    (a number, or a function edge -> number).
    Parts: <prefix>_lancets, _lancet_trim, _low_windows, _buttresses."""
    glasses, trims, lows, butts = [], [], [], []
    bw, bd_low, bd_up = buttress
    for e in edges:
        u0 = trim_start(e) if callable(trim_start) else trim_start
        u1 = e.length - (trim_end(e) if callable(trim_end) else trim_end)
        bay = (u1 - u0) / bays
        for k in range(bays + 1):
            u = u0 + k * bay
            butts.append(wall_slab(e, u - bw / 2, u + bw / 2, 0.0, buttress_z[0], bd_low))
            butts.append(wall_slab(e, u - bw / 2, u + bw / 2, buttress_z[0], buttress_z[1], bd_up))
        for k in range(bays):
            u = u0 + (k + 0.5) * bay
            trims.append(place_on_wall(shape_lancet(win_w + 0.5, win_z1 - win_z0 + 0.5, 0.1), e, u, win_z0 - 0.25))
            glasses.append(place_on_wall(shape_lancet(win_w, win_z1 - win_z0, 0.16), e, u, win_z0))
            if low_window:
                z0, z1, w = low_window
                lows.append(wall_slab(e, u - w / 2, u + w / 2, z0, z1, 0.1))
    b.add(f"{prefix}_lancets", merge(glasses), glass, "window")
    b.add(f"{prefix}_lancet_trim", merge(trims), trim, "ornament")
    if lows:
        b.add(f"{prefix}_low_windows", merge(lows), glass, "window")
    b.add(f"{prefix}_buttresses", merge(butts), wall_trim, "structure")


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
        tr.append(place_on_wall(shape_lancet(w + 0.5, z1 - z0 + 0.5, 0.1), edge, L / 2 + du, z0 - 0.25))
        gl.append(place_on_wall(shape_lancet(w, z1 - z0, 0.16), edge, L / 2 + du, z0))
    b.add("gable_lancets", merge(gl), glass, "window")
    b.add("gable_lancet_trim", merge(tr), trim, "ornament")
    if rose:
        zc, r = rose
        disc, tracery = shape_rose(r, 0.1)
        b.add("rose_window", place_on_wall(disc, edge, L / 2, zc, 0.25), glass, "window")
        b.add("rose_tracery", place_on_wall(tracery, edge, L / 2, zc, 0.25), trim, "ornament")


def add_bell_tower(b, zone_name, spire_top, wall, trim, louvre, roof, cross_color, courses, belfry,
                   pinnacle_h=3.2, cross_h=1.8):
    """Square bell tower on a zone: shaft, string courses at the heights in `courses`, a louvred
    lancet on every face (`belfry` = (z0, z1, width)), four corner pinnacles, an octagonal
    spire up to `spire_top` and a cross.
    Parts: tower_shaft, tower_courses, tower_belfry, tower_belfry_trim, tower_pinnacles, tower_spire, spire_cross."""
    z = b.zone(zone_name)
    c = z.polygon.centroid.coords[0]
    es = z.edges(min_length=1.0, simplify=0)
    w = es[0].length
    b.mass(zone_name, wall, name="tower_shaft")
    b.add("tower_courses", merge([extrude(z.polygon.buffer(0.2, join_style=2), 0.35, h - 0.35) for h in list(courses) + [z.top]]),
          trim, "ornament")
    z0, z1, bw = belfry
    b.add("tower_belfry_trim", merge([place_on_wall(shape_lancet(bw + 0.5, z1 - z0 + 0.5, 0.1), e, e.length / 2, z0 - 0.25) for e in es]),
          trim, "ornament")
    b.add("tower_belfry", merge([place_on_wall(shape_lancet(bw, z1 - z0, 0.16), e, e.length / 2, z0) for e in es]),
          louvre, "window")
    pins = []
    for x, y in list(z.polygon.exterior.coords)[:-1]:
        px, py = x + (c[0] - x) * 0.14, y + (c[1] - y) * 0.14
        pins.append(box(0.9, 0.9, 0.8, (px, py, z.top + 0.4)))
        pins.append(rotate_z(cone(0.6, pinnacle_h, 4, (px, py, z.top + 0.8)), 45 + es[0].angle, (px, py, 0)))
    b.add("tower_pinnacles", merge(pins), trim, "ornament")
    r = (w / 2 - 0.25) / math.cos(math.pi / 8)
    b.add("tower_spire", rotate_z(cone(r, spire_top - z.top, 8, (c[0], c[1], z.top)), 22.5 + es[0].angle, (c[0], c[1], 0)),
          roof, "roof")
    b.add("spire_cross", translate(rotate_z(shape_cross(cross_h + 0.4, 1.1), es[0].angle), c[0], c[1], spire_top - 0.4),
          cross_color, "ornament")


def add_pointed_portal(b, edge, width, height, trim, recess_color, door_color, door_h=2.9, swing=1.4):
    """Pointed doorway at the middle of a wall: moulded surround, dark tympanum and a pair of
    hinged door leaves. Parts: portal_trim, portal_recess, door_main_l, door_main_r."""
    u = edge.length / 2
    b.add("portal_trim", place_on_wall(shape_lancet(width + 0.9, height + 0.5, 0.22), edge, u, 0.0), trim, "ornament")
    b.add("portal_recess", place_on_wall(shape_lancet(width, height, 0.28), edge, u, 0.0), recess_color, "window")
    for side, sgn in (("l", -1), ("r", 1)):
        name = f"door_main_{side}"
        u0, u1 = sorted((u, u + sgn * (width / 2 - 0.05)))
        b.add(name, wall_slab(edge, u0, u1, 0.05, door_h, 0.36, inset=-0.28), door_color, "door")
        b.joint(f"{name}_hinge", "revolute", name, edge.point(u + sgn * (width / 2 - 0.05), 0.05, 0.32), (0, 0, sgn), 0.0, swing)


# ----------------------------------------------------------------------------- building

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

    # nave walls, plinth, eaves, roof
    b.mass("main", WALL, name="nave_wall")
    b.add("nave_plinth", extrude(nave.polygon.buffer(0.18, join_style=2), 0.9), TRIM, "wall")
    b.add("nave_eaves", extrude(nave.polygon.buffer(0.4, join_style=2), 0.4, nave.top - 0.35), TRIM, "ornament")
    ridge_s = np.r_[tc + inward * (TOWER_W / 2 - 0.3), RIDGE_SOUTH_Z]
    ridge_n = north.point(north.length / 2, RIDGE_NORTH_Z)
    b.add("nave_roof", shape_ridge_roof(list(nave.polygon.exterior.coords)[:-1], nave.top, ridge_s, ridge_n), SLATE, "roof")

    # side walls: lancets between buttresses, keeping clear of the tower end
    def near_tower(e, end):
        p = e.point(0.0 if end == 0 else e.length)[:2]
        return 8.0 if np.linalg.norm(p - tc) < 10 else 1.2

    add_lancet_bays(b, "nave", "main", sides, 4, 1.6, 5.6, 12.0, GLASS, TRIM, TRIM, low_window=(1.5, 3.3, 1.3),
                    trim_start=lambda e: near_tower(e, 0), trim_end=lambda e: near_tower(e, 1))
    add_gable_front(b, north, nave.top, RIDGE_NORTH_Z, WALL, GLASS, TRIM,
                    lancets=[(-5.2, 1.5, 4.8, 11.0), (0.0, 1.9, 4.8, 12.4), (5.2, 1.5, 4.8, 11.0)], rose=(16.4, 1.8))

    # bell tower with the main door
    add_bell_tower(b, "tower", SPIRE_Z, WALL, TRIM, LOUVRE, SLATE, GOLD, courses=(7.0, 14.6), belfry=(15.6, 20.6, 1.5),
                   cross_h=CROSS_H)
    south = max(b.zone("tower").edges(min_length=1.0, simplify=0), key=lambda e: float(e.normal @ tip.normal))
    add_pointed_portal(b, south, 2.6, 4.6, TRIM, GLASS, DOOR)
    b.add("tower_window", place_on_wall(shape_lancet(1.1, 3.6, 0.16), south, south.length / 2, 8.4), GLASS, "window")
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
