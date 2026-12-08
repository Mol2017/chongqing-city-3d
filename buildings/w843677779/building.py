"""山城记忆馆 (Shibati): small two-storey Bayu timber-frame (穿斗) building on a stone base.

Exemplar for traditional low-rise buildings. Every element is a parametric function in bay /
storey units with a spacing or count parameter that thins it for cheap bulk use.
"""
import math

import numpy as np

from cityagent.sdk import *

STONE = hex_color("#8f8a7e")
PLASTER = hex_color("#e2ddcf")
TIMBER = hex_color("#4a3326")
TIMBER_LIGHT = hex_color("#6e4c36")
TILE = hex_color("#41454a")
TILE_RIB = hex_color("#2e3135")
PAPER = hex_color("#c8b488")
LANTERN = hex_color("#b3261e")
PLAQUE = hex_color("#2a2420")
GOLD = hex_color("#c9a14a")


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


def add_chuandou_frame(b, zone_name, color, bay=3.0, gable_bay=2.0, post=0.24, beam_h=0.22, pitch=0.5,
                       base=0.0, gable_ties=2, proud=0.09, name="frame_timber"):
    """穿斗 timber frame drawn on the walls of a zone: posts every `bay` on the eave walls and every
    `gable_bay` on the gable walls (where they run up to the roof slope of `pitch`), tie beams at
    the base, every floor line and the eave, plus `gable_ties` rows of ties inside each gable."""
    z = b.zone(zone_name)
    eave, gable = split_edges(z)
    ms = []
    lines = [z.base + base] + [s.z1 for s in z.storeys]
    for e in eave:
        for u0, u1 in bays(e.length, bay):
            ms.append(wall_slab(e, u0 - post / 2, u0 + post / 2, z.base + base, z.top, proud))
        ms.append(wall_slab(e, e.length - post / 2, e.length + post / 2, z.base + base, z.top, proud))
        for zl in lines:
            ms.append(wall_slab(e, 0, e.length, zl - beam_h, zl, proud * 0.8))
    for e in gable:
        half = e.length / 2
        rise = pitch * half
        us = [u0 for u0, _ in bays(e.length, gable_bay)] + [e.length]
        for u in us:
            top = z.top + pitch * (half - abs(u - half))
            ms.append(wall_slab(e, u - post / 2, u + post / 2, z.base + base, max(top - 0.05, z.top), proud))
        for zl in lines:
            ms.append(wall_slab(e, 0, e.length, zl - beam_h, zl, proud * 0.8))
        for j in range(1, gable_ties + 1):
            f = j / (gable_ties + 1)
            w = half * (1 - f) - 0.15
            if w > 0.4:
                ms.append(wall_slab(e, half - w, half + w, z.top + rise * f - beam_h, z.top + rise * f, proud * 0.8))
    b.add(name, merge(ms), color, "structure")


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


def add_timber_gallery(b, zone_name, edge, storey_index, color, rail_color, depth=1.1, bay=3.0, rail_h=1.0,
                       post=0.16, struts=True, to_eave=True, name="gallery_timber"):
    """Projecting upper-floor gallery (挑廊) along one wall: deck, railing, a slim post per bay
    rising to the eave and a diagonal strut (撑拱) under the deck at each post."""
    z = b.zone(zone_name)
    s = z.storeys[storey_index]
    e = edge
    ms = [edge_box(e, 0, e.length, s.z0 - 0.2, s.z0, 0, depth),
          edge_box(e, 0, e.length, s.z0 + rail_h - 0.09, s.z0 + rail_h, depth - 0.12, depth),
          edge_box(e, 0, e.length, s.z0 + 0.12, s.z0 + 0.2, depth - 0.1, depth - 0.02)]
    us = [u0 for u0, _ in bays(e.length, bay)] + [e.length]
    for u in us:
        uu = min(max(u, post / 2), e.length - post / 2)
        ms.append(edge_box(e, uu - post / 2, uu + post / 2, s.z0, z.top if to_eave else s.z0 + rail_h, depth - post, depth))
        if struts:
            ms.append(beam(e.point(uu, s.z0 - 1.1, 0.08), e.point(uu, s.z0 - 0.1, depth - 0.15), 0.12))
    b.add(name, merge(ms), color, "balcony")
    b.add(name + "_rail", wall_panel(e, 0, e.length, s.z0 + 0.2, s.z0 + rail_h - 0.09, depth - 0.06), rail_color, "balcony")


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


def add_plaque_and_lanterns(b, edge, u, z, width, plaque_color, trim_color, lantern_color, hang_from, spread=2.2,
                            lantern_r=0.28, out=0.9):
    """Horizontal name plaque (匾额) above a door and a pair of red lanterns hanging beside it from
    height `hang_from` (the underside of a gallery or eave), `out` metres off the wall."""
    b.add("sign_plaque", merge(wall_slab(edge, u - width / 2, u + width / 2, z, z + width * 0.32, 0.12)), plaque_color, "sign")
    b.add("sign_plaque_text", wall_panel(edge, u - width * 0.36, u + width * 0.36, z + width * 0.08, z + width * 0.24, 0.14), trim_color, "sign")
    ms, cords = [], []
    for s in (-1, 1):
        p = edge.point(u + s * spread, hang_from, out)
        body_h = lantern_r * 2.2
        cords.append(tube([p, (p[0], p[1], p[2] - 0.45)], 0.02, sections=4))
        ms.append(cylinder(lantern_r, body_h, sections=8, base=(p[0], p[1], p[2] - 0.45 - body_h)))
    b.add("sign_lanterns", merge(ms), lantern_color, "sign")
    b.add("lantern_cords", merge(cords), trim_color, "ornament")


# ------------------------------------------------------------------ building

PLINTH = 1.2
PITCH = 0.5
BAY = 3.0
GABLE_BAY = 2.0


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    eave, gable = split_edges(z)
    front = min(eave, key=lambda e: e.point(e.length / 2)[1])      # south long wall (downhill side)
    n_bays = len(bays(front.length, BAY))
    door_bay = n_bays // 2
    u_door = (door_bay + 0.5) * front.length / n_bays

    b.mass("main", PLASTER)
    add_stone_plinth_with_steps(b, "main", PLINTH, STONE, proud=0.25, step_edge=front, step_u=u_door,
                                step_width=3.2, steps=7, tread=0.32)
    add_chuandou_frame(b, "main", TIMBER, bay=BAY, gable_bay=GABLE_BAY, pitch=PITCH, base=PLINTH, gable_ties=2)
    add_lattice_windows(b, "main", PAPER, TIMBER, bay=BAY, width=1.6, sill=0.9, head=0.75, lattice=(2, 1),
                        edges=eave, base=PLINTH, skip=lambda e, k, si: e is front and k == door_bay and si == 0)
    add_lattice_windows(b, "main", PAPER, TIMBER, bay=GABLE_BAY, width=1.15, sill=1.0, head=0.9, lattice=(1, 1),
                        edges=gable, base=PLINTH, skip=lambda e, k, si: k % 2 == 0, name="windows_gable")
    add_timber_gallery(b, "main", front, 1, TIMBER, TIMBER_LIGHT, depth=1.1, bay=BAY)
    add_gable_tile_roof(b, "main", TILE, TILE_RIB, PLASTER, pitch=PITCH, eave=1.2, verge=0.7, tile_spacing=0.7)
    add_double_door(b, front, u_door, PLINTH, 1.8, 2.5, TIMBER, TIMBER_LIGHT)
    add_plaque_and_lanterns(b, front, u_door, PLINTH + 2.75, 2.0, PLAQUE, GOLD, LANTERN,
                            hang_from=z.storeys[1].z0 - 0.2, spread=2.0)
    return b


def run_tests(b):
    z = b.zone("main")
    top = b.bounds()[1][2]
    assert abs(top - (z.top + PITCH * 10.02 / 2 + 0.14 + 0.35 + 0.5)) < 0.8, top   # eave + rise + ridge + upturn
    for name in ("plinth_stone", "steps_stone", "frame_timber", "roof_tiles", "roof_ribs", "gallery_timber"):
        assert name in b.parts, name
    assert b.parts["roof_tiles"].semantic == "roof"
    assert len(b.joints) == 2
    assert b.triangle_count() < 5000, b.triangle_count()
    lo, hi = b.bounds()
    assert hi[0] - lo[0] < 26 and hi[1] - lo[1] < 22        # eaves stay close to the footprint
