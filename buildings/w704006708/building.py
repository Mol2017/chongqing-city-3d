"""w704006708: rebuilt Republican-style (民国风) grey-brick shop building in the Baixiangjie block.

Exemplar for low-rise heritage-style commercial street buildings: shopfront row, pent eave,
lattice windows with stone lintels, brick quoins and cornice, parallel double-pitch tile roofs.
Every element takes bay / storey parameters and a spacing or count that thins it.
"""
import math

import numpy as np

from cityagent.sdk import *

BRICK = hex_color("#7d8284")
BRICK_DARK = hex_color("#6a6f72")
STONE = hex_color("#a39e92")
TIMBER = hex_color("#4b2f25")
TIMBER_RED = hex_color("#6a2f25")
GLASS = hex_color("#33464d")
PANE = hex_color("#bda66f")
WINDOW = hex_color("#55676d")
TILE = hex_color("#41454a")
TILE_RIB = hex_color("#2e3135")
GOLD = hex_color("#c9a14a")
SIGN_BOARDS = [hex_color("#2a2420"), hex_color("#3b1f1a"), hex_color("#1f2f2a")]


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


def tent_strip(p0, p1, half_width, up):
    """Open ridge-shaped strip from p0 to p1 (4 triangles): a cheap raised rib for tile rows and seams.
    `half_width` and `up` are 3D offsets: sideways to each foot and up to the crest."""
    p0, p1, hw, up = (np.asarray(v, float) for v in (p0, p1, half_width, up))
    v = [p0 - hw, p0 + hw, p0 + up, p1 - hw, p1 + hw, p1 + up]
    return mesh_from(v, [(0, 2, 5), (0, 5, 3), (2, 1, 4), (2, 4, 5)])


def split_edges(zone, min_length=2.0):
    """Sort a zone's walls into (eave walls, gable walls) relative to its long axis (the ridge)."""
    _, _, _, ang = oriented_box(zone.polygon)
    eave, gable = [], []
    for e in zone.edges(min_length=min_length):
        (eave if abs(math.cos(math.radians(e.angle - ang))) > 0.7 else gable).append(e)
    return eave, gable


def sloped_slab(edge, u0, u1, z_wall, depth, drop, thickness=0.1):
    """Lean-to slab on a wall: starts at height z_wall on the wall and falls `drop` over `depth` metres out."""
    top = [edge.point(u0, z_wall, 0), edge.point(u1, z_wall, 0), edge.point(u1, z_wall - drop, depth), edge.point(u0, z_wall - drop, depth)]
    v = top + [p - np.array([0, 0, thickness]) for p in top]
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    m = mesh_from(v, f)
    m.fix_normals()
    return m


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


def add_lattice_windows(b, zone_name, pane_color, frame_color, bay=3.0, width=1.5, sill=1.0, head=0.7,
                        lattice=(2, 1), per_bay=1, lintel_color=None, edges=None, storeys=None, skip=None,
                        base=0.0, frame=0.15, name="windows_lattice"):
    """`per_bay` timber lattice windows per bay per storey: a frame panel, a lit pane and
    `lattice` = (vertical, horizontal) glazing bars; `lintel_color` adds a stone lintel and sill.
    skip(edge, bay_index, storey_index) leaves a bay blank. `base` lifts the ground-storey sill
    above a plinth. All flat panels: 4 + 2 * bars (+ 4) triangles per window."""
    z = b.zone(zone_name)
    panes, frames, bars, stones = [], [], [], []
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        for k, (u0, u1) in enumerate(bays(e.length, bay)):
            for si, s in enumerate(storeys if storeys is not None else z.storeys):
                if skip and skip(e, k, si):
                    continue
                lift = base if s.z0 <= z.base + 1e-6 else 0.0
                za, zb = s.z0 + lift + sill, s.z1 - head
                if zb - za < 0.5:
                    continue
                for j in range(per_bay):
                    uc = u0 + (j + 0.5) * (u1 - u0) / per_bay
                    ua, ub = uc - width / 2, uc + width / 2
                    frames.append(wall_panel(e, ua - frame, ub + frame, za - frame, zb + frame, 0.07))
                    panes.append(wall_panel(e, ua, ub, za, zb, 0.09))
                    nv, nh = lattice
                    for i in range(1, nv + 1):
                        um = ua + i * width / (nv + 1)
                        bars.append(wall_panel(e, um - 0.03, um + 0.03, za, zb, 0.11))
                    for i in range(1, nh + 1):
                        zc = za + i * (zb - za) / (nh + 1)
                        bars.append(wall_panel(e, ua, ub, zc - 0.03, zc + 0.03, 0.11))
                    if lintel_color is not None:
                        stones.append(wall_panel(e, ua - 0.3, ub + 0.3, zb + frame, zb + frame + 0.28, 0.1))
                        stones.append(wall_panel(e, ua - 0.25, ub + 0.25, za - frame - 0.15, za - frame, 0.1))
    if panes:
        b.add(name + "_frames", merge(frames), frame_color, "structure")
        b.add(name, merge(panes), pane_color, "window")
        if bars:
            b.add(name + "_bars", merge(bars), frame_color, "structure")
        if stones:
            b.add(name + "_lintels", merge(stones), lintel_color, "ornament")


def add_gable_tile_roof(b, zone_name, tile_color, rib_color, gable_color, pitch=0.5, eave=1.1, verge=0.6,
                        tile_spacing=0.7, ridge_h=0.35, spans=1, thickness=0.14, upturn=0.5, name="roof"):
    """双坡小青瓦 roof over a zone, ridge along its long axis. `pitch` = rise / half span, `eave` and
    `verge` are the overhangs at the eave and gable sides, `tile_spacing` the distance between tile
    ribs (瓦垄, 4 triangles each; 0 = none), `spans` the number of parallel gables across the depth. Adds <name>_gable
    (the wall inside the gables), <name>_tiles, <name>_ribs, <name>_ridge. Returns the ridge height."""
    z = b.zone(zone_name)
    (cx, cy), L, W, ang = oriented_box(z.polygon)
    w = W / spans
    rise = pitch * w / 2
    Lt = L + 2 * verge
    slabs, ribs, ridges, gables = [], [], [], []
    for k in range(spans):
        yc = -W / 2 + (k + 0.5) * w
        # attic prism closing the gable ends (8 triangles)
        x0, x1 = -L / 2, L / 2
        v = [(x0, yc - w / 2, 0), (x0, yc + w / 2, 0), (x0, yc, rise), (x1, yc - w / 2, 0), (x1, yc + w / 2, 0), (x1, yc, rise)]
        f = [(0, 2, 1), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)]
        prism = mesh_from(v, f)
        prism.fix_normals()
        gables.append(prism)
        for side in (-1, 1):
            outer = (side < 0 and k == 0) or (side > 0 and k == spans - 1)
            ev = eave if outer else 0.0
            p0 = np.array([yc, rise])
            p1 = np.array([yc + side * (w / 2 + ev), -ev * pitch])
            d = p1 - p0
            s_len = float(np.linalg.norm(d))
            phi = math.atan2(d[1], d[0])
            nrm = np.array([-math.sin(phi), math.cos(phi)])
            if nrm[1] < 0:
                nrm = -nrm
            mid = (p0 + p1) / 2 + nrm * thickness / 2
            slab = rotate(box(Lt, s_len, thickness), math.degrees(phi), (1, 0, 0))
            slabs.append(translate(slab, 0, mid[0], mid[1]))
            if tile_spacing > 0:
                n = max(2, int(round(Lt / tile_spacing)))
                off = nrm * thickness
                for i in range(n + 1):
                    x = -Lt / 2 + 0.06 + i * (Lt - 0.12) / n
                    ribs.append(tent_strip((x, p0[0] + off[0], p0[1] + off[1]), (x, p1[0] + off[0], p1[1] + off[1]),
                                           (0.09, 0, 0), (0, nrm[0] * 0.1, nrm[1] * 0.1)))
        zr = rise + thickness
        ridges.append(box(Lt + 0.1, 0.34, ridge_h, (0, yc, zr + ridge_h / 2 - 0.05)))
        if upturn > 0:
            for sx in (-1, 1):
                ridges.append(beam((sx * (Lt / 2 - 1.0), yc, zr + ridge_h * 0.6), (sx * (Lt / 2 + 0.15), yc, zr + ridge_h * 0.6 + upturn), 0.2, 0.22))
            ridges.append(box(0.9, 0.3, 0.3, (0, yc, zr + ridge_h + 0.1)))

    def place(ms):
        return translate(rotate_z(merge(ms), ang), cx, cy, z.top)

    b.add(name + "_gable", place(gables), gable_color, "wall")
    b.add(name + "_tiles", place(slabs), tile_color, "roof")
    if ribs:
        b.add(name + "_ribs", place(ribs), rib_color, "roof")
    b.add(name + "_ridge", place(ridges), rib_color, "roof")
    return z.top + rise + thickness + ridge_h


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


def add_pilasters(b, zone_name, color, edges=None, bay=4.0, width=0.6, proud=0.14, z0=None, z1=None, name="piers_brick"):
    """Flat brick piers on every bay line of the given walls, from z0 to z1."""
    z = b.zone(zone_name)
    z0 = z.base if z0 is None else z0
    z1 = z.top if z1 is None else z1
    ms = []
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        for u in [u0 for u0, _ in bays(e.length, bay)] + [e.length]:
            uu = min(max(u, width / 2), e.length - width / 2)
            ms.append(wall_slab(e, uu - width / 2, uu + width / 2, z0, z1, proud))
    b.add(name, merge(ms), color, "wall")


def add_shopfront_row(b, zone_name, frame_color, glass_color, sign_colors, edges=None, storey_index=0, bay=4.0,
                      pier=0.6, base=0.45, sign_h=0.7, transom=0.6, door_every=2, door_w=1.4, door_color=None,
                      transom_color=None, sign_text_color=None, skip=None, storeys_of=None, name="shopfront",
                      sign_name="sign_shop"):
    """Row of shopfronts on one storey of the given walls. Per bay: a frame panel, glazing (with a door
    leaf every `door_every` bays; 0 = no doors), a transom light and a name board above whose colour
    cycles through `sign_colors` (semantic sign, so it lights at night). Flat panels only, about
    14 triangles per bay. skip(edge, bay_index) leaves a bay blank. `base` is the stall riser / plinth
    height. On sloping sites pass storeys_of(edge) -> [storey indices] to put the shops at street level
    of each wall instead of `storey_index`."""
    z = b.zone(zone_name)
    frames, glass, transoms, doors, texts = [], [], [], [], []
    signs = [[] for _ in sign_colors]
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        for si in (storeys_of(e) if storeys_of else [storey_index]):
            s = z.storeys[si]
            zb = s.z0 + base
            z_sign1 = s.z1 - 0.3
            z_sign0 = z_sign1 - sign_h
            head = z_sign0 - 0.12
            zt = head - transom
            for k, (u0, u1) in enumerate(bays(e.length, bay)):
                if skip and skip(e, k):
                    continue
                ua, ub = u0 + pier / 2 + 0.05, u1 - pier / 2 - 0.05
                if ub - ua < 1.0:
                    continue
                uc = (ua + ub) / 2
                frames.append(wall_panel(e, ua, ub, zb, head + 0.06, 0.05))
                if door_every and k % door_every == door_every - 1:
                    doors.append(wall_panel(e, uc - door_w / 2, uc + door_w / 2, zb, zt - 0.08, 0.08))
                    glass.append(wall_panel(e, ua + 0.12, uc - door_w / 2 - 0.12, zb + 0.35, zt - 0.08, 0.08))
                    glass.append(wall_panel(e, uc + door_w / 2 + 0.12, ub - 0.12, zb + 0.35, zt - 0.08, 0.08))
                else:
                    glass.append(wall_panel(e, ua + 0.12, uc - 0.06, zb + 0.35, zt - 0.08, 0.08))
                    glass.append(wall_panel(e, uc + 0.06, ub - 0.12, zb + 0.35, zt - 0.08, 0.08))
                if transom > 0.2:
                    transoms.append(wall_panel(e, ua + 0.12, ub - 0.12, zt + 0.04, head - 0.06, 0.08))
                ci = (e.index * 3 + k + si) % len(sign_colors)
                signs[ci].append(wall_panel(e, ua + 0.1, ub - 0.1, z_sign0, z_sign1, 0.16))
                if sign_text_color is not None:
                    w = (ub - ua) * (0.5 + 0.12 * ((k * 7 + e.index) % 3))
                    texts.append(wall_panel(e, uc - w / 2, uc + w / 2, z_sign0 + sign_h * 0.28, z_sign1 - sign_h * 0.28, 0.18))
    if not frames:
        return
    b.add(name + "_frames", merge(frames), frame_color, "structure")
    b.add(name + "_glass", merge(glass), glass_color, "glass")
    if transoms:
        b.add(name + "_transoms", merge(transoms), transom_color or glass_color, "window")
    if doors:
        b.add(name + "_doors", merge(doors), door_color or frame_color, "door")
    for ci, ms in enumerate(signs):
        if ms:
            b.add(f"{sign_name}_{ci}", merge(ms), sign_colors[ci], "sign")
    if texts:
        b.add(f"{sign_name}_text", merge(texts), sign_text_color, "sign")


def add_pent_eave(b, zone_name, z_wall, tile_color, bracket_color, edges=None, depth=0.9, drop=0.35,
                  bracket_spacing=4.0, rib_spacing=0.0, name="pent_eave"):
    """Tiled pent roof (腰檐) along the given walls at height `z_wall`, `depth` deep, on diagonal timber
    brackets every `bracket_spacing` metres (0 = none). `rib_spacing` adds tile ribs."""
    z = b.zone(zone_name)
    slabs, brackets, ribs = [], [], []
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        slabs.append(sloped_slab(e, -0.15, e.length + 0.15, z_wall, depth, drop))
        if bracket_spacing > 0:
            for u in [u0 for u0, _ in bays(e.length, bracket_spacing)] + [e.length]:
                uu = min(max(u, 0.2), e.length - 0.2)
                brackets.append(beam(e.point(uu, z_wall - drop - 0.75, 0.1), e.point(uu, z_wall - drop - 0.12, depth * 0.85), 0.1))
        if rib_spacing > 0:
            n = max(2, int(round(e.length / rib_spacing)))
            for i in range(n + 1):
                u = i * e.length / n
                ribs.append(tent_strip(e.point(u, z_wall, 0.0), e.point(u, z_wall - drop, depth),
                                       np.r_[e.direction * 0.08, 0], (0, 0, 0.09)))
    b.add(name, merge(slabs), tile_color, "roof")
    if brackets:
        b.add(name + "_brackets", merge(brackets), bracket_color, "structure")
    if ribs:
        b.add(name + "_ribs", merge(ribs), tile_color, "roof")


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


# ------------------------------------------------------------------ building

BAY = 4.0
PLINTH = 0.45
PITCH = 0.5
SPANS = 2


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    eave, gable = split_edges(z)
    front = min(eave, key=lambda e: e.point(e.length / 2)[1])          # south street wall
    n_bays = len(bays(front.length, BAY))
    door_bay = n_bays // 2                                             # an even index = a glazed bay
    u_door = (door_bay + 0.5) * front.length / n_bays
    ground, upper = z.storeys[0], z.storeys[1]

    b.mass("main", BRICK)
    add_stone_plinth_with_steps(b, "main", PLINTH, STONE, proud=0.15, step_edge=front, step_u=u_door,
                                step_width=3.0, steps=3, tread=0.32, cheek=0.3)
    add_pilasters(b, "main", BRICK_DARK, edges=eave, bay=BAY, width=0.6, z0=PLINTH, z1=z.top - 0.5)
    add_shopfront_row(b, "main", TIMBER, GLASS, SIGN_BOARDS, edges=eave, storey_index=0, bay=BAY, pier=0.6,
                      base=PLINTH, sign_h=0.65, transom=0.55, door_every=2, door_color=TIMBER_RED,
                      transom_color=PANE, sign_text_color=GOLD)
    add_double_door(b, front, u_door, PLINTH, 1.8, 2.45, TIMBER, TIMBER_RED)
    add_pent_eave(b, "main", ground.z1 + 0.55, TILE, TIMBER, edges=eave, depth=1.0, drop=0.4, bracket_spacing=BAY)
    add_lattice_windows(b, "main", WINDOW, TIMBER, bay=BAY, width=1.1, sill=1.1, head=0.8, lattice=(1, 2), per_bay=2,
                        lintel_color=STONE, edges=eave, storeys=[upper], name="windows_upper")
    add_lattice_windows(b, "main", WINDOW, TIMBER, bay=gable[0].length / 3, width=1.2, sill=1.1, head=0.9, lattice=(1, 2),
                        lintel_color=STONE, edges=gable, base=PLINTH, name="windows_gable")
    add_brick_quoins_and_cornice(b, "main", STONE, BRICK_DARK, quoin_h=0.5, proud=0.17, z0=PLINTH, edges=z.edges(min_length=3.0))
    add_gable_tile_roof(b, "main", TILE, TILE_RIB, BRICK, pitch=PITCH, eave=0.8, verge=0.25, tile_spacing=0.8,
                        spans=SPANS, upturn=0.0)
    return b


def run_tests(b):
    z = b.zone("main")
    top = b.bounds()[1][2]
    rise = PITCH * 15.69 / SPANS / 2
    assert abs(top - (z.top + rise + 0.14 + 0.35)) < 0.4, top
    for name in ("plinth_stone", "piers_brick", "shopfront_frames", "shopfront_glass", "pent_eave", "quoins", "cornice", "roof_tiles"):
        assert name in b.parts, name
    assert sum(1 for p in b.parts.values() if p.semantic == "sign") >= 3
    assert len(z.storeys) == 2
    assert len(b.joints) == 2
    assert b.triangle_count() < 5000, b.triangle_count()
