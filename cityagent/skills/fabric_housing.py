"""Fabric kit, part 2: facades of ordinary Chongqing housing on the bay grammar of fabric_bays.

Every skill takes the same three layout parameters (pattern, bay, margin) and a `roles` string:
it draws on the bays whose role letter is in `roles`. Call them all with the same pattern and the
windows, balconies, air-conditioners, cages and awnings line up. Storeys are numbered like a
resident does (1 = ground storey; last_storey None = top, negative counts from the top).
Everything is flat panels and open boxes: a whole 30-storey tower stays under 5 000 triangles.
"""
from cityagent.sdk import *
import math
import numpy as np
from .fabric_bays import (_add, _bays_with, _in_poly, _layout_bays, _pick_edge, _storey_range,
                          shape_two_sided_quad, shape_wall_box)

_WALL, _TRIM, _GLASS = hex_color("#d2c9b8"), hex_color("#e4dfd1"), hex_color("#46585f")
_VOID, _DOOR, _STONE = hex_color("#4d4842"), hex_color("#3a3531"), hex_color("#8a8072")
_AC, _CAGE, _PIPE, _RAIL = hex_color("#d8d8d0"), hex_color("#8d908e"), hex_color("#74777a"), hex_color("#8e8b82")
_STREAK, _LOUVRE = hex_color("#b9b2a2"), hex_color("#6f7477")
_AWNINGS = (hex_color("#5f7f9e"), hex_color("#6d8f78"), hex_color("#8a6a52"))
_CLOTHS = (hex_color("#b9504a"), hex_color("#e0dbcc"), hex_color("#4d6f96"))


def add_punched_windows(b, zone_name, glass=_GLASS, frame=None, roles="W", width=1.5, per_bay=1, sill=0.9, head=0.5,
                        small_roles="w", small_width=0.8, first_storey=2, last_storey=None, density=1.0, seed=0,
                        pattern="W", bay=3.3, margin=0.5, bars=(0, 0), lintel_color=None, base=0.0,
                        short_role=None, name="windows"):
    """Separate punched windows, one flat panel each, on the bays with a role in `roles`.
    `frame` adds a slightly larger panel behind each (painted surround, timber or steel frame).
    density < 1 leaves that share of openings blank (bricked up, shuttered): right for old walk-ups.
    Bays whose role is in `small_roles` get the narrow kitchen / bathroom window `small_width`.
    Heritage options: bars = (vertical, horizontal) glazing bars per window (lattice sashes),
    `lintel_color` a stone lintel and sill; `base` lifts the ground-storey sill above a plinth.
    Parts: <name> (window), <name>_frames, <name>_bars, <name>_lintels.
    Cost: 2 triangles per window, +2 with a frame, +2 per bar, +4 with lintels."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    gl, fr, br, st = [], [], [], []
    for d in _bays_with(z, roles, pattern, bay, margin, short_role=short_role):
        e, w = d["edge"], (d["u1"] - d["u0"]) / per_bay
        ww = min(small_width if d["role"] in small_roles else width, w - 0.3)
        if ww < 0.35:
            continue
        for i in range(per_bay):
            uc = d["u0"] + (i + 0.5) * w
            for s in _storey_range(z, first_storey, last_storey):
                if rng.random() > density:
                    continue
                za = s.z0 + sill + (base if s.z0 <= z.base + 1e-6 else 0.0)
                zb = s.z1 - head
                if zb - za < 0.4:
                    continue
                gl.append(wall_panel(e, uc - ww / 2, uc + ww / 2, za, zb, 0.06))
                if frame is not None:
                    fr.append(wall_panel(e, uc - ww / 2 - 0.12, uc + ww / 2 + 0.12, za - 0.14, zb + 0.1, 0.03))
                for j in range(1, int(bars[0]) + 1):
                    um = uc - ww / 2 + j * ww / (bars[0] + 1)
                    br.append(wall_panel(e, um - 0.03, um + 0.03, za, zb, 0.08))
                for j in range(1, int(bars[1]) + 1):
                    zc = za + j * (zb - za) / (bars[1] + 1)
                    br.append(wall_panel(e, uc - ww / 2, uc + ww / 2, zc - 0.03, zc + 0.03, 0.08))
                if lintel_color is not None:
                    st.append(wall_panel(e, uc - ww / 2 - 0.3, uc + ww / 2 + 0.3, zb + 0.1, zb + 0.38, 0.07))
                    st.append(wall_panel(e, uc - ww / 2 - 0.25, uc + ww / 2 + 0.25, za - 0.29, za - 0.14, 0.07))
    _add(b, name, gl, glass, "window")
    if frame is not None:
        _add(b, name + "_frames", fr, frame, "wall")
        _add(b, name + "_bars", br, frame, "structure")
    if lintel_color is not None:
        _add(b, name + "_lintels", st, lintel_color, "ornament")


def add_window_strips(b, zone_name, glass=_GLASS, wall=_WALL, roles="W", width=1.6, per_bay=1, sill=0.9, head=0.5,
                      small_roles="w", small_width=0.8, first_storey=2, last_storey=None,
                      alt_color=None, alt_ratio=0.15, seed=0,
                      pattern="W", bay=3.3, margin=0.5, short_role=None, name="windows"):
    """Punched windows at a fraction of the cost, for tall housing: one full-height glass strip per
    window stack, then one wall-coloured spandrel band per storey per wall laid over the strips.
    Reads as a grid of separate windows. Bays whose role is in `small_roles` get the narrow
    kitchen / bathroom window `small_width`. alt_color / alt_ratio paint that share of single
    windows in a second tone (curtains, lit rooms).
    Parts: <name> (window), <name>_spandrels, <name>_lit.
    Cost: 2 triangles per stack + 2 per storey per wall (+2 per alt window)."""
    z = b.zone(zone_name)
    st = _storey_range(z, first_storey, last_storey)
    bays = _bays_with(z, roles, pattern, bay, margin, short_role=short_role)
    if not st or not bays:
        return
    rng = np.random.default_rng(seed)
    strips, alts, bands, seen = [], [], [], set()
    for d in bays:
        e, w = d["edge"], (d["u1"] - d["u0"]) / per_bay
        ww = min(small_width if d["role"] in small_roles else width, w - 0.3)
        if ww < 0.35 or st[-1].z1 - head - st[0].z0 - sill < 0.4:
            continue
        for i in range(per_bay):
            uc = d["u0"] + (i + 0.5) * w
            strips.append(wall_panel(e, uc - ww / 2, uc + ww / 2, st[0].z0 + sill, st[-1].z1 - head, 0.04))
            for s in st if alt_color is not None else []:
                if rng.random() < alt_ratio:
                    alts.append(wall_panel(e, uc - ww / 2, uc + ww / 2, s.z0 + sill, s.z1 - head, 0.06))
        if e.index not in seen:
            seen.add(e.index)
            for s0, s1 in zip(st[:-1], st[1:]):
                bands.append(wall_panel(e, 0.0, e.length, s0.z1 - head, s1.z0 + sill, 0.08))
    _add(b, name, strips, glass, "window")
    _add(b, name + "_spandrels", bands, wall, "wall")
    if alt_color is not None:
        _add(b, name + "_lit", alts, alt_color, "window")


def add_tile_banding(b, zone_name, color=_TRIM, every=1, height=0.3, offset=0.0, proud=0.12, first_storey=2,
                     last_storey=None, facings=None, name="tile_bands"):
    """Horizontal bands of contrasting tile or paint at the floor lines, one every `every` storeys,
    `height` tall, `offset` metres above the floor line, on all walls or those facing `facings`.
    Cost: 2 triangles per wall per band."""
    z = b.zone(zone_name)
    ms = []
    for e in z.edges(min_length=1.5):
        if facings and e.facing not in facings:
            continue
        for i, s in enumerate(_storey_range(z, first_storey, last_storey)):
            if i % max(int(every), 1) == 0:
                ms.append(wall_panel(e, 0.0, e.length, s.z0 + offset - height / 2, s.z0 + offset + height / 2, proud))
    _add(b, name, ms, color, "wall")


def add_weather_streaks(b, zone_name, color=_STREAK, density=0.4, spacing=3.0, length=(2.0, 7.0), width=(0.3, 0.9),
                        seed=0, name="weather_streaks"):
    """Rain streaks and damp stains on old render or tile: darker vertical patches hanging from the
    roof edge and from random floor lines. `density` is the share of `spacing`-metre slots along
    each wall that get one. Cost: 2 triangles each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    n_st = len(z.storeys)
    for e in z.edges(min_length=3.0):
        for k in range(int(e.length // spacing)):
            if rng.random() > density:
                continue
            w = width[0] + rng.random() * (width[1] - width[0])
            u = min(k * spacing + rng.random() * spacing, e.length - w)
            top = z.top if (rng.random() < 0.6 or n_st < 2) else z.storeys[int(rng.integers(n_st // 2, n_st))].z0
            ln = min(length[0] + rng.random() * (length[1] - length[0]), top - z.base - 0.3)
            if ln > 0.3:
                ms.append(wall_panel(e, u, u + w, top - ln, top, 0.1))
    _add(b, name, ms, color, "wall")


def add_balcony_stacks(b, zone_name, wall_color=_TRIM, glass_color=_GLASS, void_color=_VOID, roles="B", depth=1.2,
                       width_frac=0.92, parapet=1.05, enclosed=0.6, side_glass=False, first_storey=2,
                       last_storey=None, seed=0, pattern="W", bay=3.3, margin=0.5, name="balconies"):
    """Stacked balconies on every bay with a role in `roles`: one projecting column per stack, and
    per storey a solid parapet with either glazing above it (a balcony enclosed later, share
    `enclosed`) or a dark open void. Bays narrower than 1.8 m get none.
    Parts: <name> (balcony), <name>_glass, <name>_void.
    Cost: 10 triangles per stack + 2 per storey (6 with side_glass)."""
    z = b.zone(zone_name)
    st = _storey_range(z, first_storey, last_storey)
    if not st:
        return
    rng = np.random.default_rng(seed)
    cols, glass, void = [], [], []
    for d in _bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) * width_frac
        if w < 1.8:
            continue
        u0 = (d["u0"] + d["u1"]) / 2 - w / 2
        cols.append(shape_wall_box(e, u0, u0 + w, st[0].z0 - 0.15, st[-1].z1, depth, "ftblr"))
        for s in st:
            shut = rng.random() < enclosed
            if s.z1 - 0.3 - s.z0 - parapet < 0.3:
                continue
            (glass if shut else void).append(wall_panel(e, u0 + 0.12, u0 + w - 0.12, s.z0 + parapet, s.z1 - 0.3, depth + 0.03))
            if side_glass and shut:
                for uu, dd in ((u0 - 0.03, 1), (u0 + w + 0.03, -1)):
                    p = [e.point(uu, zz, oo) for (oo, zz) in ((0.1, s.z0 + parapet), (depth - 0.1, s.z0 + parapet),
                                                              (depth - 0.1, s.z1 - 0.3), (0.1, s.z1 - 0.3))]
                    glass.append(mesh_from(p, [(0, 1, 2), (0, 2, 3)] if dd > 0 else [(2, 1, 0), (3, 2, 0)]))
    if not cols:
        return
    b.add(name, merge(cols), wall_color, "balcony")
    _add(b, name + "_glass", glass, glass_color, "glass")
    _add(b, name + "_void", void, void_color, "balcony")


def add_bay_window_ribbons(b, zone_name, frame_color=_TRIM, glass_color=_GLASS, roles="Y", depth=0.6, width_frac=0.8,
                           sill=0.5, head=0.45, side_glass=True, first_storey=2, last_storey=None,
                           pattern="W", bay=3.3, margin=0.5, name="bay_windows"):
    """Projecting bay windows (飘窗) stacked into a vertical ribbon on every bay with a role in
    `roles`: one shallow column per stack with a glass panel per storey on its front (and returns).
    Parts: <name>, <name>_glass. Cost: 10 triangles per stack + 2 per storey (6 with side_glass)."""
    z = b.zone(zone_name)
    st = _storey_range(z, first_storey, last_storey)
    if not st:
        return
    cols, glass = [], []
    for d in _bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) * width_frac
        if w < 1.2:
            continue
        u0 = (d["u0"] + d["u1"]) / 2 - w / 2
        cols.append(shape_wall_box(e, u0, u0 + w, st[0].z0 + 0.2, st[-1].z1 - 0.1, depth, "ftblr"))
        for s in st:
            if s.height - sill - head < 0.3:
                continue
            glass.append(wall_panel(e, u0 + 0.1, u0 + w - 0.1, s.z0 + sill, s.z1 - head, depth + 0.03))
            if side_glass:
                for uu, flip in ((u0 - 0.03, False), (u0 + w + 0.03, True)):
                    p = [e.point(uu, zz, oo) for (oo, zz) in ((0.08, s.z0 + sill), (depth - 0.05, s.z0 + sill),
                                                              (depth - 0.05, s.z1 - head), (0.08, s.z1 - head))]
                    glass.append(mesh_from(p, [(2, 1, 0), (3, 2, 0)] if flip else [(0, 1, 2), (0, 2, 3)]))
    if cols:
        b.add(name, merge(cols), frame_color, "wall")
        _add(b, name + "_glass", glass, glass_color, "glass")


def add_recess_slots(b, zone_name, shadow_color=_VOID, beam_color=_TRIM, roles="N", width=1.8, beam_every=3,
                     first_storey=2, last_storey=None, pattern="W", bay=3.3, margin=0.5, name="recess_slots"):
    """The deep vertical light-well slots that cut a point tower's plan into wings, drawn on the
    bays with a role in `roles` as a full-height shadow strip `width` wide with a tie beam across
    it every `beam_every` storeys. Parts: <name>, <name>_beams.
    Cost: 2 triangles per slot + 2 per beam."""
    z = b.zone(zone_name)
    st = _storey_range(z, first_storey, last_storey)
    if not st:
        return
    slots, beams = [], []
    for d in _bays_with(z, roles, pattern, bay, margin):
        uc = (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"])
        slots.append(wall_panel(d["edge"], uc - w / 2, uc + w / 2, st[0].z0, st[-1].z1 + 0.6, 0.1))
        for s in st[max(int(beam_every), 1)::max(int(beam_every), 1)]:
            beams.append(wall_panel(d["edge"], uc - w / 2, uc + w / 2, s.z0 - 0.3, s.z0 + 0.1, 0.13))
    _add(b, name, slots, shadow_color, "wall")
    _add(b, name + "_beams", beams, beam_color, "structure")


def add_pier_strips(b, zone_name, color=_TRIM, roles="WYB", every=1, width=0.45, proud=0.14, first_storey=1,
                    last_storey=None, rise=0.0, depth=0.0, z0=None, z1=None, pattern="W", bay=3.3, margin=0.5,
                    name="piers"):
    """Vertical piers on the bay lines of the bays with a role in `roles` (every `every`-th line),
    running the height of the storeys given (or z0..z1) and `rise` metres past the roof: the
    painted vertical emphasis of newer towers (flat strips), or with depth > 0 the projecting
    brick pilasters of a Republican shop front (three-sided boxes).
    Cost: 2 triangles per pier (6 with depth)."""
    z = b.zone(zone_name)
    st = _storey_range(z, first_storey, last_storey)
    if not st:
        return
    za = st[0].z0 if z0 is None else z0
    zb = st[-1].z1 + rise if z1 is None else z1
    ms = []
    for d in _bays_with(z, roles, pattern, bay, margin):
        us = [d["u0"]] if d["k"] % max(int(every), 1) == 0 else []
        if d["k"] == d["n"] - 1:
            us.append(d["u1"])
        for u in us:
            if depth > 0:
                ms.append(shape_wall_box(d["edge"], u - width / 2, u + width / 2, za, zb, depth, "ftlr"))
            else:
                ms.append(wall_panel(d["edge"], u - width / 2, u + width / 2, za, zb, proud))
    _add(b, name, ms, color, "wall")


def add_refuge_floor_bands(b, zone_name, color=_LOUVRE, trim_color=_TRIM, storeys=(15, 30, 45), proud=0.16,
                           name="refuge_floors"):
    """Refuge / plant storeys of a tall residential tower: a dark louvred band wrapping every wall
    at each storey number in `storeys`, with a light trim line above and below.
    Parts: <name>, <name>_trim. Cost: 6 triangles per wall per refuge storey."""
    z = b.zone(zone_name)
    dark, trim = [], []
    for n in storeys:
        if n > len(z.storeys) or n < 1:
            continue
        s = z.storeys[int(n) - 1]
        for e in z.edges(min_length=1.5):
            dark.append(wall_panel(e, 0.0, e.length, s.z0 + 0.3, s.z1 - 0.3, proud))
            trim.append(wall_panel(e, 0.0, e.length, s.z0 - 0.1, s.z0 + 0.3, proud + 0.02))
            trim.append(wall_panel(e, 0.0, e.length, s.z1 - 0.3, s.z1 + 0.1, proud + 0.02))
    _add(b, name, dark, color, "equipment")
    _add(b, name + "_trim", trim, trim_color, "wall")


def add_ac_niche_stacks(b, zone_name, louvre_color=_LOUVRE, ledge_color=_TRIM, roles="A", width=1.1, ledge_every=1,
                        first_storey=2, last_storey=None, pattern="W", bay=3.3, margin=0.5, name="ac_niches"):
    """Newer towers hide the air-conditioners: a full-height dark louvred niche `width` wide in the
    middle of every bay with a role in `roles`, with a concrete ledge every `ledge_every` storeys.
    Parts: <name>, <name>_ledges. Cost: 2 triangles per niche + 2 per ledge."""
    z = b.zone(zone_name)
    st = _storey_range(z, first_storey, last_storey)
    if not st:
        return
    lou, led = [], []
    for d in _bays_with(z, roles, pattern, bay, margin):
        uc = (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"] - 0.1)
        lou.append(wall_panel(d["edge"], uc - w / 2, uc + w / 2, st[0].z0, st[-1].z1, 0.1))
        for s in st[::max(int(ledge_every), 1)]:
            led.append(wall_panel(d["edge"], uc - w / 2, uc + w / 2, s.z0 - 0.12, s.z0 + 0.14, 0.13))
    _add(b, name, lou, louvre_color, "equipment")
    _add(b, name + "_ledges", led, ledge_color, "structure")


def add_ac_units(b, zone_name, color=_AC, roles="W", density=0.5, size=(0.85, 0.32, 0.6), drop=0.12, sill=0.9,
                 first_storey=2, last_storey=None, faces="ftlr", seed=0,
                 pattern="W", bay=3.3, margin=0.5, name="ac_units"):
    """Air-conditioner outdoor units on brackets just under the window sills (housing and the
    office floors of commercial blocks alike). Each bay keeps its units on one side so they line
    up in vertical stacks; `density` is the share of windows that have one. size = (width, depth,
    height). Cost: 8 triangles each with faces="ftlr"."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for d in _bays_with(z, roles, pattern, bay, margin):
        if d["u1"] - d["u0"] < size[0] + 0.5:
            continue
        u = d["u0"] + 0.15 if rng.random() < 0.5 else d["u1"] - 0.15 - size[0]
        p = min(1.0, density * (0.5 + rng.random()))
        for s in _storey_range(z, first_storey, last_storey):
            if rng.random() < p:
                zt = s.z0 + sill - drop
                ms.append(shape_wall_box(d["edge"], u, u + size[0], zt - size[2], zt, size[1], faces, 0.05))
    _add(b, name, ms, color, "equipment")


def add_security_cages(b, zone_name, color=_CAGE, roles="W", density=0.35, depth=0.45, width=1.8, sill=0.9, head=0.5,
                       first_storey=2, last_storey=None, seed=0, pattern="W", bay=3.3, margin=0.5,
                       name="security_cages"):
    """Steel security cages (防盗网) bolted over windows: a box `depth` proud of the wall around the
    opening with a sheet floor, top and cheeks, and a low rail and head bar across the front so the
    window still shows. `density` is the share of windows caged. Cost: 12 triangles each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for d in _bays_with(z, roles, pattern, bay, margin):
        e, uc = d["edge"], (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"] - 0.1)
        if w < 0.6:
            continue
        for s in _storey_range(z, first_storey, last_storey):
            if rng.random() > density:
                continue
            z0, z1 = s.z0 + sill - 0.25, s.z1 - head + 0.1
            if z1 - z0 < 0.9:
                continue
            ms.append(shape_wall_box(e, uc - w / 2, uc + w / 2, z0, z1, depth, "tblr", 0.02))
            ms.append(wall_panel(e, uc - w / 2, uc + w / 2, z0, z0 + 0.5, depth + 0.02))
            ms.append(wall_panel(e, uc - w / 2, uc + w / 2, z1 - 0.15, z1, depth + 0.02))
    _add(b, name, ms, color, "ornament")


def add_awnings(b, zone_name, colors=_AWNINGS, roles="W", density=0.3, width=1.9, out=0.75, drop=0.35, head=0.5,
                first_storey=2, last_storey=None, seed=0, pattern="W", bay=3.3, margin=0.5, name="awnings"):
    """Sloping sheet awnings over windows, each in one of `colors` (faded blue, green, bare steel).
    `density` is the share of windows that have one. Parts: <name>_<i> per colour.
    Cost: 4 triangles each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = [[] for _ in colors]
    for d in _bays_with(z, roles, pattern, bay, margin):
        e, uc = d["edge"], (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"])
        for s in _storey_range(z, first_storey, last_storey):
            if rng.random() > density:
                continue
            zt = s.z1 - head + 0.3
            ms[int(rng.integers(len(colors)))].append(shape_two_sided_quad(
                e.point(uc - w / 2, zt, 0.0), e.point(uc + w / 2, zt, 0.0),
                e.point(uc + w / 2, zt - drop, out), e.point(uc - w / 2, zt - drop, out)))
    for i, c in enumerate(colors):
        _add(b, f"{name}_{i}", ms[i], c, "ornament")


def add_laundry_rails(b, zone_name, pole_color=_RAIL, cloth_colors=_CLOTHS, roles="W", density=0.15, out=0.7,
                      width=1.8, sill=0.9, first_storey=2, last_storey=None, seed=0, pattern="W", bay=3.3,
                      margin=0.5, name="laundry"):
    """Clothes rails pushed out under windows with washing on them: two arms and a rail `out` from
    the wall, and two or three hanging cloths in `cloth_colors`. `density` is the share of windows.
    Parts: <name>_rails, <name>_cloth_<i>. Cost: about 12 triangles each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    poles, cloths = [], [[] for _ in cloth_colors]
    for d in _bays_with(z, roles, pattern, bay, margin):
        e, uc = d["edge"], (d["u0"] + d["u1"]) / 2
        wd = min(width, d["u1"] - d["u0"])
        if wd < 1.0:
            continue
        for s in _storey_range(z, first_storey, last_storey):
            if rng.random() > density:
                continue
            zr, u0 = s.z0 + sill - 0.1, uc - wd / 2
            for uu in (u0, u0 + wd - 0.06):
                poles.append(shape_wall_box(e, uu, uu + 0.06, zr - 0.06, zr, out, "tb"))
            poles.append(wall_panel(e, u0, u0 + wd, zr - 0.07, zr, out))
            u = u0 + 0.1
            while u < u0 + wd - 0.5:
                cw, ch = 0.35 + 0.4 * rng.random(), 0.5 + 0.5 * rng.random()
                cloths[int(rng.integers(len(cloth_colors)))].append(wall_panel(e, u, u + cw, zr - 0.07 - ch, zr - 0.07, out))
                u += cw + 0.1 + 0.3 * rng.random()
    _add(b, name + "_rails", poles, pole_color, "ornament")
    for i, c in enumerate(cloth_colors):
        _add(b, f"{name}_cloth_{i}", cloths[i], c, "ornament")


def add_drain_pipes(b, zone_name, color=_PIPE, every=2, radius=0.07, density=1.0, seed=0,
                    pattern="W", bay=3.3, margin=0.5, name="drain_pipes"):
    """Rainwater and waste pipes running down the face from roof to ground on every `every`-th bay
    line (thinned by `density`). Cost: 6 triangles each (a three-sided strip)."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for d in _layout_bays(z, pattern, bay, margin):
        if d["k"] % max(int(every), 1) == 0 and d["k"] > 0 and rng.random() < density:
            ms.append(shape_wall_box(d["edge"], d["u0"] - radius, d["u0"] + radius, z.base, z.top, 2 * radius, "flr", 0.02))
    _add(b, name, ms, color, "equipment")


def add_stair_core_strip(b, zone_name, wall_color=_TRIM, window_color=_GLASS, roles="S", proud=0.4, width_frac=0.85,
                         style="windows", window=(1.0, 0.9), rise=2.8, bulkhead_depth=3.0, door_storey=1,
                         pattern="W", bay=3.3, margin=0.5, name="stair_core"):
    """Stair or lift core shown on the facade: a vertical strip standing `proud` of the wall on
    every bay with a role in `roles`, rising `rise` metres above the roof as the stair bulkhead (a
    box `bulkhead_depth` deep on the roof behind it). style "windows": a small window (width,
    height) at every half-landing; style "grille": an open slot with a landing band per storey,
    the perforated-block stair of old walk-ups. A door is drawn at storey `door_storey`.
    Returns the roof spots (x, y, radius) taken by the bulkheads, for add_rooftop_clutter(avoid=...).
    Parts: <name>, <name>_windows. Cost: 8 (+8) triangles per core + 2 per storey."""
    z = b.zone(zone_name)
    walls, wins, spots = [], [], []
    door_storey = min(max(int(door_storey), 1), max(len(z.storeys), 1))
    inner = z.polygon.buffer(-0.3)
    for d in _bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) * width_frac
        uc = (d["u0"] + d["u1"]) / 2
        deep = bulkhead_depth
        if rise > 0 and deep > 0:                # keep the bulkhead on the roof of thin or odd plans
            while deep > 1.0 and not _in_poly(inner, *e.point(uc, 0.0, -deep)[:2]):
                deep *= 0.6
            if deep <= 1.0:
                deep = 0.0
        walls.append(shape_wall_box(e, uc - w / 2, uc + w / 2, z.base, z.top + rise, proud, "ftlr"))
        if rise > 0 and deep > 0:
            walls.append(shape_wall_box(e, uc - w / 2, uc + w / 2, z.top, z.top + rise, deep, "tlrk", -deep))
            c = e.point(uc, 0.0, -deep / 2)
            spots.append((float(c[0]), float(c[1]), max(w, deep) * 0.75))
        s = z.storeys[door_storey - 1]
        dw = min(0.6, w / 2 - 0.05)
        wins.append(wall_panel(e, uc - dw, uc + dw, s.z0, s.z0 + min(2.2, s.height - 0.2), proud + 0.03))
        if style == "grille":
            if z.top - 0.6 - (s.z0 + 2.8) > 0.5:
                wins.append(wall_panel(e, uc - w * 0.3, uc + w * 0.3, s.z0 + 2.8, z.top - 0.6, proud + 0.03))
            for s2 in z.storeys[door_storey:]:
                walls.append(wall_panel(e, uc - w * 0.3, uc + w * 0.3, s2.z0 - 0.45, s2.z0 + 0.45, proud + 0.05))
        else:
            ww = min(window[0], w - 0.2)
            for s2 in z.storeys[door_storey - 1:]:
                zc = s2.z0 + s2.height / 2 + 1.0
                if zc + window[1] / 2 < z.top + rise - 0.3:
                    wins.append(wall_panel(e, uc - ww / 2, uc + ww / 2, zc - window[1] / 2, zc + window[1] / 2, proud + 0.03))
    if walls:
        b.add(name, merge(walls), wall_color, "wall")
        b.add(name + "_windows", merge(wins), window_color, "window")
    return spots


def add_gallery_access(b, zone_name, slab_color=_TRIM, shadow_color=_VOID, door_color=_DOOR, facing="N", depth=1.5,
                       parapet=1.05, first_storey=2, last_storey=None, door_every=2, bay=3.3, edge_index=None,
                       name="gallery"):
    """Open access galleries (外廊) along the longest wall facing `facing` (or wall `edge_index`; the
    longest wall of all when none faces that way): at every storey a floor slab and a solid
    parapet `depth` out from the wall, the wall behind in shadow with a flat door every
    `door_every` bays, and a roof slab over the top gallery.
    Parts: <name> (balcony), <name>_shadow, <name>_doors.
    Cost: 20 triangles per storey + 2 per door."""
    z = b.zone(zone_name)
    e = _pick_edge(z, edge_index, facing, min_length=3.0)
    st = _storey_range(z, first_storey, last_storey)
    if e is None or not st:
        return
    n = max(1, int(round(e.length / bay)))
    w = e.length / n
    slabs, shadow, doors = [], [], []
    for s in st:
        slabs.append(shape_wall_box(e, 0.0, e.length, s.z0 - 0.2, s.z0, depth, "ftblr"))
        slabs.append(shape_wall_box(e, 0.0, e.length, s.z0, s.z0 + parapet, 0.12, "ftlrk", depth - 0.12))
        shadow.append(wall_panel(e, 0.0, e.length, s.z0, s.z1 - 0.2, 0.05))
        for k in range(0, n, max(int(door_every), 1)):
            if w > 1.1:
                doors.append(wall_panel(e, (k + 0.5) * w - 0.45, (k + 0.5) * w + 0.45, s.z0, s.z0 + min(2.1, s.height - 0.3), 0.08))
    slabs.append(shape_wall_box(e, 0.0, e.length, st[-1].z1 - 0.2, st[-1].z1, depth, "ftblr"))
    b.add(name, merge(slabs), slab_color, "balcony")
    b.add(name + "_shadow", merge(shadow), shadow_color, "wall")
    _add(b, name + "_doors", doors, door_color, "door")


def add_slope_base(b, zone_name, color=_STONE, opening_color=_VOID, facings=None, storeys=1, opening_every=5.0,
                   proud=0.18, height=None, name="slope_base"):
    """Hillside buildings show an extra-tall plain base on the downhill side: a retaining-wall
    plinth of stone or concrete over the lowest `storeys` storeys (or the lowest `height` metres)
    of the walls facing `facings` (None = every wall), with a small dark opening (store, vent,
    back door) every `opening_every` metres (0 = none). Also serves as the tile-clad base of a tower.
    Parts: <name>, <name>_openings. Cost: 8 triangles per wall + 2 per opening."""
    z = b.zone(zone_name)
    if not z.storeys:
        return
    top = z.storeys[min(max(int(storeys), 1), len(z.storeys)) - 1].z1 if height is None else z.base + height
    top = min(top, z.top)
    base, holes = [], []
    for e in z.edges(min_length=2.0):
        if facings and e.facing not in facings:
            continue
        base.append(shape_wall_box(e, 0.0, e.length, z.base, top, proud, "ftlr"))
        n = int(e.length // opening_every) if opening_every > 0 else 0
        for k in range(n):
            u = (k + 0.5) * e.length / n
            if top - z.base > 1.6:
                holes.append(wall_panel(e, u - 0.6, u + 0.6, z.base + 0.1, z.base + min(2.3, top - z.base - 0.5), proud + 0.03))
    _add(b, name, base, color, "wall")
    _add(b, name + "_openings", holes, opening_color, "door")


def add_sky_bridge(b, zone_name, deck_color=_STONE, rail_color=_RAIL, door_color=_DOOR, facing="N", u_frac=0.5,
                   storey=10, length=8.0, width=2.2, rail=1.1, pier=True, pier_width=1.8, edge_index=None,
                   name="sky_bridge"):
    """Footbridge from an upper storey straight out to the street on the hillside (the Chongqing
    way into a slab on a slope): a deck at the floor level of `storey` leaving the longest wall
    facing `facing` at `u_frac` of its length, solid parapets, a door on the wall and (pier=True)
    a slab pier `pier_width` wide under a wider landing at the far end.
    Parts: <name>, <name>_rails, <name>_door. Cost: about 50 triangles."""
    z = b.zone(zone_name)
    e = _pick_edge(z, edge_index, facing, min_length=2.0)
    if e is None or not z.storeys:
        return
    s = z.storeys[min(max(int(storey), 1), len(z.storeys)) - 1]
    width = min(width, e.length)
    u = min(max(u_frac * e.length, width / 2), e.length - width / 2)
    ms = [shape_wall_box(e, u - width / 2, u + width / 2, s.z0 - 0.35, s.z0, length, "ftblr")]
    if pier and s.z0 > 1.0:
        ms.append(shape_wall_box(e, u - pier_width / 2, u + pier_width / 2, 0.0, s.z0 - 0.35, 0.8, "flrk", length - 1.2))
        ms.append(shape_wall_box(e, u - width / 2 - 0.6, u + width / 2 + 0.6, s.z0 - 0.6, s.z0 - 0.35, 2.2, "fblrk", length - 2.0))
    rails = [shape_wall_box(e, uu, uu + 0.14, s.z0, s.z0 + rail, length, "ftlr") for uu in (u - width / 2, u + width / 2 - 0.14)]
    b.add(name, merge(ms), deck_color, "structure")
    b.add(name + "_rails", merge(rails), rail_color, "structure")
    dw = min(0.65, width / 2 - 0.1)
    b.add(name + "_door", wall_panel(e, u - dw, u + dw, s.z0, s.z0 + min(2.2, s.height - 0.2), 0.2), door_color, "door")
