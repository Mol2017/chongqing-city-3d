"""法国领事馆旧址 (former French consulate, c. 1898): arcaded colonial masonry building (券廊式).

Exemplar for colonial / treaty-port masonry buildings: a veranda of round arches on piers on
every storey, brick quoins, corbelled cornice, hip tile roof. Arch smoothness (`segments`),
bay width and quoin density are parameters, so the same functions run cheaply in bulk.
"""
import math

import numpy as np

from cityagent.sdk import *

BRICK = hex_color("#84888a")
BACK_WALL = hex_color("#5d6163")
TRIM = hex_color("#b8b3a6")
RAIL = hex_color("#aaa69b")
PLINTH_STONE = hex_color("#8f8a7e")
TILE = hex_color("#44474b")
RIDGE = hex_color("#303336")
DOOR = hex_color("#5a3a2a")
DOOR_FRAME = hex_color("#3a2a22")
DOOR_GLASS = hex_color("#2f3b40")
CHIMNEY = hex_color("#6f6660")


# ------------------------------------------------------------------ small helpers

def bays(length, bay, margin=0.0):
    """Split a wall `length` long into equal bays close to `bay` wide -> [(u0, u1), ...]."""
    n = max(1, int(round((length - 2 * margin) / bay)))
    w = (length - 2 * margin) / n
    return [(margin + k * w, margin + (k + 1) * w) for k in range(n)]


def edge_box(edge, u0, u1, z0, z1, out0, out1):
    """Box on a wall: u0..u1 along it, z0..z1 high, from out0 to out1 metres outward."""
    m = rotate_z(box(u1 - u0, out1 - out0, z1 - z0), edge.angle)
    m.apply_translation(edge.point((u0 + u1) / 2, (z0 + z1) / 2, (out0 + out1) / 2))
    return m


def split_edges(zone, min_length=2.0):
    """Sort a zone's walls into (eave walls, gable walls) relative to its long axis (the ridge)."""
    _, _, _, ang = oriented_box(zone.polygon)
    eave, gable = [], []
    for e in zone.edges(min_length=min_length):
        (eave if abs(math.cos(math.radians(e.angle - ang))) > 0.7 else gable).append(e)
    return eave, gable


def shape_arch_panel(edge, ua, ub, z_spring, z_top, proud=0.0, soffit=0.0, segments=6, ring=0.0):
    """Wall panel with a round-arched opening between ua and ub: the arch springs at z_spring and the
    panel runs up to z_top. `soffit` > 0 adds the underside of the arch that deep, `ring` > 0 an
    archivolt band that wide. Returns (panel_mesh, ring_mesh_or_None); 2 * segments triangles each layer."""
    r, uc, n = (ub - ua) / 2, (ua + ub) / 2, segments
    arc = [(uc - r * math.cos(t), z_spring + r * math.sin(t)) for t in np.linspace(0, math.pi, n + 1)]
    v = [edge.point(u, zz, proud) for u, zz in arc] + [edge.point(u, z_top, proud) for u, zz in arc]
    f = []
    for i in range(n):
        f += [(i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i)]
    if soffit > 0:
        k = len(v)
        v += [edge.point(u, zz, proud - soffit) for u, zz in arc]
        for i in range(n):
            f += [(i, k + i, k + i + 1), (i, k + i + 1, i + 1)]
    ring_mesh = None
    if ring > 0:
        rv = [edge.point(u, zz, proud + 0.04) for u, zz in arc]
        rv += [edge.point(uc - (r + ring) * math.cos(t), z_spring + (r + ring) * math.sin(t), proud + 0.04) for t in np.linspace(0, math.pi, n + 1)]
        rf = []
        for i in range(n):
            rf += [(i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i)]
        ring_mesh = mesh_from(rv, rf)
    return mesh_from(v, f), ring_mesh


# ------------------------------------------------------------------ L4 elements

def add_stone_plinth_with_steps(b, zone_name, height, color, proud=0.25, step_edge=None, step_u=None,
                                step_width=3.0, steps=6, tread=0.32, cheek=0.35, name="plinth_stone"):
    """Stone base course `height` high standing `proud` off the walls, with a flight of `steps`
    steps (and two cheek walls) climbing to it at position `step_u` on wall `step_edge`."""
    z = b.zone(zone_name)
    b.add(name, extrude(z.polygon.buffer(proud, join_style=2), height, z.base), color, "structure")
    if step_edge is None or steps < 1:
        return
    e = step_edge
    u = e.length / 2 if step_u is None else step_u
    ms = []
    for i in range(steps):                       # i = 0 is the top tread, next to the wall
        ms.append(edge_box(e, u - step_width / 2, u + step_width / 2, z.base, z.base + height * (steps - i) / steps,
                           proud + tread * i, proud + tread * (i + 1)))
    run = tread * steps
    for s in (-1, 1):                            # cheek walls (垂带)
        uc = u + s * (step_width / 2 + cheek / 2)
        ms.append(edge_box(e, uc - cheek / 2, uc + cheek / 2, z.base, z.base + height * 0.55, proud, proud + run))
    b.add("steps_stone", merge(ms), color, "ground")


def add_brick_quoins_and_cornice(b, zone_name, quoin_color, cornice_color, quoin_h=0.5, quoin_w=(0.95, 0.55),
                                 cornice_h=0.5, cornice_depth=0.3, string_course=True, density=1.0,
                                 proud=0.05, z0=None, z1=None, edges=None):
    """Masonry trim for a zone: alternating long/short quoin blocks at both ends of every wall (flat
    panels, 2 triangles each; `density` < 1 drops blocks), a two-step corbelled cornice under the
    top and a string course at every intermediate floor line. `proud` lifts the quoins clear of any
    corner pier. Adds quoins, cornice, string_course."""
    z = b.zone(zone_name)
    z0 = z.base if z0 is None else z0
    z1 = z.top - cornice_h if z1 is None else z1
    es = edges if edges is not None else z.edges(min_length=3.0)
    n = max(1, int((z1 - z0) / quoin_h))
    h = (z1 - z0) / n
    step = max(1, int(round(1 / max(density, 0.05))))
    quoins, cornice, courses = [], [], []
    for e in es:
        for k in range(0, n, step):
            w_start, w_end = quoin_w[k % 2], quoin_w[(k + 1) % 2]
            quoins.append(wall_panel(e, 0, w_start, z0 + k * h + 0.03, z0 + (k + 1) * h - 0.03, proud))
            quoins.append(wall_panel(e, e.length - w_end, e.length, z0 + k * h + 0.03, z0 + (k + 1) * h - 0.03, proud))
        d1, d2 = cornice_depth * 0.5, cornice_depth
        cornice.append(wall_slab(e, -d1, e.length + d1, z.top - cornice_h, z.top - cornice_h / 2, d1))
        cornice.append(wall_slab(e, -d2, e.length + d2, z.top - cornice_h / 2, z.top, d2))
        if string_course:
            for s in z.storeys[:-1]:
                courses.append(wall_slab(e, 0, e.length, s.z1 - 0.12, s.z1 + 0.12, 0.08))
    b.add("quoins", merge(quoins), quoin_color, "ornament")
    b.add("cornice", merge(cornice), cornice_color, "ornament")
    if courses:
        b.add("string_course", merge(courses), cornice_color, "ornament")


def add_double_door(b, edge, u, z0, width, height, frame_color, leaf_color, swing=1.4, name="door_main"):
    """Two-leaf hinged door in a timber frame at wall position `u`, sill at `z0`.
    Adds <name>_frame, <name>_left, <name>_right and a revolute hinge for each leaf."""
    t = 0.18
    b.add(name + "_frame", merge(wall_slab(edge, u - width / 2 - t, u - width / 2, z0, z0 + height + t, 0.16),
                                 wall_slab(edge, u + width / 2, u + width / 2 + t, z0, z0 + height + t, 0.16),
                                 wall_slab(edge, u - width / 2, u + width / 2, z0 + height, z0 + height + t, 0.16)),
          frame_color, "structure")
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u + min(0, sgn) * width / 2, u + max(0, sgn) * width / 2, z0, z0 + height, 0.1)
        b.add(f"{name}_{side}", leaf, leaf_color, "door")
        lo, hi = (-swing, 0.0) if sgn < 0 else (0.0, swing)
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", edge.point(u + sgn * width / 2, z0, 0.1), (0, 0, 1), lo, hi)


def add_arcade_veranda(b, zone_name, pier_color, arch_color, ring_color, rail_color, floor_color, door_color,
                       depth=2.6, bay=3.5, pier_w=0.8, corner_w=1.0, pier_d=0.6, slab=0.3, rail_h=0.95,
                       base=0.0, crown_drop=0.65, segments=6, ring=0.25, soffit=0.5, impost=0.22, door_w=1.3, door_h=2.9,
                       storeys=None, edges=None, name="arcade"):
    """Arcaded veranda (券廊) around a zone, one round arch per bay per storey.
    Makes: full-height piers on every bay line (corner piers `corner_w` wide), an arch panel per bay
    per storey with its crown `crown_drop` under the floor line (with an archivolt `ring` and an `impost`
    band on the piers at the springing line), a balustrade panel and rail between
    the piers on the upper storeys (the ground storey stays open above a plinth of height `base`),
    a floor slab per storey over the whole zone, and a tall door on the back wall `depth` behind each
    arch. The caller supplies the solid behind the veranda (the zone inset by `depth`).
    Cost: about 2 * segments * (1 + [soffit > 0] + [ring > 0]) + 4 triangles per arch."""
    z = b.zone(zone_name)
    sts = storeys if storeys is not None else z.storeys
    es = edges if edges is not None else z.edges(min_length=3.0)
    piers, arches, rings, rails, doors = [], [], [], [], []
    c0 = corner_w - pier_w / 2
    for e in es:
        bs = [(u0 + c0, u1 + c0) for u0, u1 in bays(e.length - 2 * c0, bay)]
        piers.append(wall_slab(e, 0, corner_w, z.base + base, z.top, 0.06, pier_d))
        piers.append(wall_slab(e, e.length - corner_w, e.length, z.base + base, z.top, 0.06, pier_d))
        for u0, _ in bs[1:]:
            piers.append(wall_slab(e, u0 - pier_w / 2, u0 + pier_w / 2, z.base + base, z.top, 0.06, pier_d))
        for s in sts:
            ground = s.z0 <= z.base + 1e-6
            zf = s.z0 + (base if ground else 0.0)
            for u0, u1 in bs:
                ua, ub = u0 + pier_w / 2, u1 - pier_w / 2
                r = (ub - ua) / 2
                panel, rg = shape_arch_panel(e, ua, ub, s.z1 - crown_drop - r, s.z1, 0.0, soffit, segments, ring)
                arches.append(panel)
                if rg is not None:
                    rings.append(rg)
                if impost > 0:                       # impost band on the pier to the left of this arch
                    zi = s.z1 - crown_drop - r
                    u_l = 0.0 if u0 == bs[0][0] else u0 - pier_w / 2
                    rings.append(wall_panel(e, u_l - 0.04, ua + 0.04, zi - impost, zi, 0.09))
                    if u1 == bs[-1][1]:
                        rings.append(wall_panel(e, ub - 0.04, e.length + 0.04, zi - impost, zi, 0.09))
                if not ground:
                    rails.append(wall_panel(e, ua, ub, zf, zf + rail_h, -0.12))
                uc = (ua + ub) / 2
                if depth + 0.4 < uc < e.length - depth - 0.4:
                    doors.append(wall_panel(e, uc - door_w / 2, uc + door_w / 2, zf + 0.05, zf + door_h, -(depth - 0.07)))
            if not ground:
                rails.append(wall_slab(e, corner_w, e.length - corner_w, zf + rail_h - 0.1, zf + rail_h + 0.03, 0.0, 0.3))
    floors = [extrude(z.inset(0.06), slab, s.z1 - slab) for s in sts]
    b.add(name + "_floors", merge(floors), floor_color, "floor")
    b.add(name + "_piers", merge(piers), pier_color, "column")
    b.add(name + "_arches", merge(arches), arch_color, "wall")
    if rings:
        b.add(name + "_rings", merge(rings), ring_color, "ornament")
    if rails:
        b.add(name + "_balustrade", merge(rails), rail_color, "balcony")
    if doors:
        b.add(name + "_doors", merge(doors), door_color, "window")


def add_hip_tile_roof(b, zone_name, height, tile_color, ridge_color, overhang=0.7, chimneys=2, chimney_color=None,
                      chimney_h=1.1, name="roof"):
    """Hipped tile roof over a zone, `height` high with an eave `overhang`, a ridge bar along the long
    axis and `chimneys` brick chimneys spread along the ridge. Adds <name>_tiles, <name>_ridge, chimneys."""
    z = b.zone(zone_name)
    (cx, cy), L, W, ang = oriented_box(z.polygon)
    b.add(name + "_tiles", hip_roof(z.polygon, height, z.top, overhang), tile_color, "roof")
    ridge_len = max(L + 2 * overhang - 0.96 * (W + 2 * overhang), 0.6)

    def place(m):
        return translate(rotate_z(m, ang), cx, cy, 0)

    b.add(name + "_ridge", place(box(ridge_len + 0.6, 0.45, 0.3, (0, 0, z.top + height + 0.1))), ridge_color, "roof")
    if chimneys > 0:
        ms = []
        for i in range(chimneys):
            x = (i + 0.5) / chimneys * ridge_len - ridge_len / 2
            y = W * 0.16 * (1 if i % 2 == 0 else -1)
            zt = z.top + height + chimney_h
            ms.append(box(0.9, 0.9, zt - z.top - height * 0.3, (x, y, (zt + z.top + height * 0.3) / 2)))
            ms.append(box(1.15, 1.15, 0.2, (x, y, zt + 0.1)))
        b.add("chimneys", place(merge(ms)), chimney_color or ridge_color, "structure")


# ------------------------------------------------------------------ building

VERANDA = 2.6
BAY = 3.5
PLINTH = 0.9
ROOF_H = 3.4


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    core = b.add_zone("core", z.inset(VERANDA), z.base, z.top, levels=len(z.storeys))
    long_walls, _ = split_edges(z)
    front = max(long_walls, key=lambda e: e.normal[0])                 # east long wall
    core_front = max(core.edges(min_length=3.0), key=lambda e: float(e.normal @ front.normal))

    b.mass("core", BACK_WALL)
    add_stone_plinth_with_steps(b, "main", PLINTH, PLINTH_STONE, proud=0.2, step_edge=front, step_width=3.4,
                                steps=5, tread=0.34, cheek=0.45)
    add_arcade_veranda(b, "main", BRICK, BRICK, TRIM, RAIL, TRIM, DOOR_GLASS, depth=VERANDA, bay=BAY, pier_w=0.8,
                       corner_w=1.0, base=PLINTH, segments=6, ring=0.25, soffit=0.5, impost=0.22)
    add_brick_quoins_and_cornice(b, "main", TRIM, TRIM, quoin_h=0.5, quoin_w=(1.0, 0.62), cornice_h=0.55,
                                 cornice_depth=0.35, density=0.5, proud=0.1, z0=PLINTH)
    add_hip_tile_roof(b, "main", ROOF_H, TILE, RIDGE, overhang=0.7, chimneys=2, chimney_color=CHIMNEY)
    add_double_door(b, core_front, core_front.length / 2, PLINTH, 1.6, 2.9, DOOR_FRAME, DOOR)
    return b


def run_tests(b):
    z = b.zone("main")
    top = b.bounds()[1][2]
    assert abs(top - (z.top + ROOF_H + 1.1 + 0.2)) < 0.3, top
    for name in ("mass_core", "arcade_piers", "arcade_arches", "arcade_balustrade", "roof_tiles", "chimneys"):
        assert name in b.parts, name
    n_arch = len(b.parts["arcade_arches"].mesh.faces) // 24
    assert n_arch == (9 + 5) * 2 * 3, n_arch                 # 9 + 5 bays, two of each wall, three storeys
    assert b.zone("core").polygon.within(z.polygon.buffer(0.01))
    assert len(b.joints) == 2
    assert b.triangle_count() < 5500, b.triangle_count()
