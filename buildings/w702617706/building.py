"""w702617706: unnamed 34-storey point residential tower on the Yangtze side of the Yuzhong peninsula,
built as a typical Chongqing residential tower of the 2000s (beige render, brick-red base, bay-window
ribbons, enclosed balcony stacks, light-well slots, a pitched 'hat').
Set-A exemplar for ordinary Chongqing housing: cheap parametric elements, detail density is a parameter."""
from cityagent.sdk import *
import math
import numpy as np


def storey_range(zone, first_storey=1, last_storey=None):
    """Storeys first..last of a zone, counted like a resident does: 1 is the ground storey.
    last_storey None means the top storey, a negative number counts down from the top (-2 = one below the top)."""
    n = len(zone.storeys)
    last = n if last_storey is None else (n + 1 + last_storey if last_storey < 0 else min(last_storey, n))
    return zone.storeys[max(first_storey, 1) - 1:last]


def layout_bays(zone, pattern="W", bay=3.3, margin=0.5, min_length=3.0, fit="bays"):
    """Divide every wall of a zone into equal bays about `bay` metres wide and give each bay a role
    letter from `pattern`, tiled along the wall and centred (W window, B balcony, Y bay window,
    S stair core, N recess slot, A air-conditioner niche, "-" blank: the letters are free).
    `pattern` is one string for all walls or a dict {edge index | facing | "*": string}; a wall
    with an empty string is skipped. fit="units" adjusts the bay width so whole patterns fit.
    Returns a list of dicts: edge, k (bay number), n (bays on that wall), u0, u1 (metres), role."""
    out = []
    for e in zone.edges(min_length=min_length):
        pat = pattern
        if isinstance(pattern, dict):
            pat = pattern.get(e.index, pattern.get(e.facing, pattern.get("*", "")))
        span = e.length - 2 * margin
        if not pat or span < 0.6 * bay:
            continue
        n = max(1, int(round(span / bay)))
        if fit == "units" and n >= len(pat):
            n = len(pat) * max(1, int(round(span / (bay * len(pat)))))
        w = span / n
        shift = (-(-n // len(pat)) * len(pat) - n) // 2
        for k in range(n):
            role = pat[(k + shift) % len(pat)]
            if role != "-":
                out.append({"edge": e, "k": k, "n": n, "u0": margin + k * w, "u1": margin + (k + 1) * w, "role": role})
    return out


def bays_with(zone, roles, pattern="W", bay=3.3, margin=0.5, fit="bays"):
    """The bays of `layout_bays` whose role letter is one of `roles` (a string of letters)."""
    return [d for d in layout_bays(zone, pattern, bay, margin, fit=fit) if d["role"] in roles]


def shape_wall_box(edge, u0, u1, z0, z1, depth=0.5, faces="ftblr", out0=0.0):
    """Box standing on a wall between u0..u1 along it and z0..z1 in height, from `out0` to
    `out0 + depth` off the wall, built only from the faces asked for: f front, t top, b bottom,
    l left, r right, k back. A wall-mounted box never needs its back, so 10 triangles instead of 12;
    a tall strip needs only "flr" (6)."""
    pts = [edge.point(u, z, o) for o in (out0, out0 + depth) for (u, z) in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
    quads = {"f": (4, 5, 6, 7), "r": (5, 1, 2, 6), "l": (0, 4, 7, 3), "t": (7, 6, 2, 3), "b": (0, 1, 5, 4), "k": (1, 0, 3, 2)}
    tris = []
    for c in faces:
        q = quads[c]
        tris += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return mesh_from(pts, tris)


def add_window_strips(b, zone_name, glass, wall, roles="W", width=1.6, per_bay=1, sill=0.9, head=0.5,
                      small_roles="w", small_width=0.8, first_storey=2, last_storey=None,
                      alt_color=None, alt_ratio=0.15, seed=0,
                      pattern="W", bay=3.3, margin=0.5, name="windows"):
    """Punched windows at a fraction of the cost, for tall housing: one full-height glass strip per
    window stack, then one wall-coloured spandrel band per storey per wall laid over the strips.
    Reads as a grid of separate windows; costs 2 triangles per stack plus 2 per storey per wall.
    Bays whose role is in `small_roles` get the narrow kitchen / bathroom window `small_width`.
    alt_color/alt_ratio paint that share of single windows in a second tone (curtains, lit rooms)."""
    z = b.zone(zone_name)
    st = storey_range(z, first_storey, last_storey)
    bays = bays_with(z, roles, pattern, bay, margin)
    if not st or not bays:
        return
    rng = np.random.default_rng(seed)
    strips, alts, bands, seen = [], [], [], []
    for d in bays:
        e, w = d["edge"], (d["u1"] - d["u0"]) / per_bay
        ww = min(small_width if d["role"] in small_roles else width, w - 0.3)
        for i in range(per_bay):
            uc = d["u0"] + (i + 0.5) * w
            strips.append(wall_panel(e, uc - ww / 2, uc + ww / 2, st[0].z0 + sill, st[-1].z1 - head, 0.04))
            for s in st if alt_color is not None else []:
                if rng.random() < alt_ratio:
                    alts.append(wall_panel(e, uc - ww / 2, uc + ww / 2, s.z0 + sill, s.z1 - head, 0.06))
        if not any(e is q for q in seen):
            seen.append(e)
            for s0, s1 in zip(st[:-1], st[1:]):
                bands.append(wall_panel(e, 0.0, e.length, s0.z1 - head, s1.z0 + sill, 0.08))
    b.add(name, merge(strips), glass, "window")
    if bands:
        b.add(name + "_spandrels", merge(bands), wall, "wall")
    if alts:
        b.add(name + "_lit", merge(alts), alt_color, "window")


def add_tile_banding(b, zone_name, color, every=1, height=0.3, offset=0.0, proud=0.12, first_storey=2,
                     last_storey=None, facings=None, name="tile_bands"):
    """Horizontal bands of contrasting tile or paint at the floor lines, one every `every` storeys,
    `height` tall, `offset` metres above the floor line. One flat panel per wall per band."""
    z = b.zone(zone_name)
    ms = []
    for e in z.edges(min_length=1.5):
        if facings and e.facing not in facings:
            continue
        for i, s in enumerate(storey_range(z, first_storey, last_storey)):
            if i % every == 0:
                ms.append(wall_panel(e, 0.0, e.length, s.z0 + offset - height / 2, s.z0 + offset + height / 2, proud))
    if ms:
        b.add(name, merge(ms), color, "wall")


def add_weather_streaks(b, zone_name, color, density=0.4, spacing=3.0, length=(2.0, 7.0), width=(0.3, 0.9),
                        seed=0, name="weather_streaks"):
    """Rain streaks and damp stains on old render or tile: darker vertical patches hanging from the
    roof edge and from random floor lines. `density` is the share of `spacing`-metre slots along
    each wall that get one; 2 triangles each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for e in z.edges(min_length=3.0):
        for k in range(int(e.length // spacing)):
            if rng.random() > density:
                continue
            w = width[0] + rng.random() * (width[1] - width[0])
            u = min(k * spacing + rng.random() * spacing, e.length - w)
            top = z.top if rng.random() < 0.6 else z.storeys[int(rng.integers(len(z.storeys) // 2, len(z.storeys)))].z0
            ln = min(length[0] + rng.random() * (length[1] - length[0]), top - 0.3)
            ms.append(wall_panel(e, u, u + w, top - ln, top, 0.1))
    if ms:
        b.add(name, merge(ms), color, "wall")


def add_recess_slots(b, zone_name, shadow_color, beam_color, roles="N", width=1.8, beam_every=3, first_storey=2,
                     last_storey=None, pattern="W", bay=3.3, margin=0.5, name="recess_slots"):
    """The deep vertical light-well slots that cut a point tower's plan into wings, drawn on the bays
    with a role in `roles` as a full-height shadow strip `width` wide with a tie beam across it
    every `beam_every` storeys."""
    z = b.zone(zone_name)
    st = storey_range(z, first_storey, last_storey)
    slots, beams = [], []
    for d in bays_with(z, roles, pattern, bay, margin):
        uc = (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"])
        slots.append(wall_panel(d["edge"], uc - w / 2, uc + w / 2, st[0].z0, st[-1].z1 + 0.6, 0.1))
        for s in st[beam_every::beam_every]:
            beams.append(wall_panel(d["edge"], uc - w / 2, uc + w / 2, s.z0 - 0.3, s.z0 + 0.1, 0.13))
    if slots:
        b.add(name, merge(slots), shadow_color, "wall")
    if beams:
        b.add(name + "_beams", merge(beams), beam_color, "structure")


def add_balcony_stacks(b, zone_name, wall_color, glass_color, void_color, roles="B", depth=1.2, width_frac=0.92,
                       parapet=1.05, enclosed=0.6, side_glass=False, first_storey=2, last_storey=None, seed=0,
                       pattern="W", bay=3.3, margin=0.5, name="balconies"):
    """Stacked balconies on every bay with a role in `roles`: one projecting column per stack, and per
    storey a solid parapet with either glazing above it (a balcony enclosed later, share `enclosed`)
    or a dark open void. 10 triangles per stack plus 2 per storey (6 with side_glass)."""
    z = b.zone(zone_name)
    st = storey_range(z, first_storey, last_storey)
    rng = np.random.default_rng(seed)
    cols, glass, void = [], [], []
    for d in bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) * width_frac
        u0 = (d["u0"] + d["u1"]) / 2 - w / 2
        cols.append(shape_wall_box(e, u0, u0 + w, st[0].z0 - 0.15, st[-1].z1, depth, "ftblr"))
        for s in st:
            shut = rng.random() < enclosed
            (glass if shut else void).append(wall_panel(e, u0 + 0.12, u0 + w - 0.12, s.z0 + parapet, s.z1 - 0.3, depth + 0.03))
            if side_glass and shut:
                for uu, dd in ((u0 - 0.03, 1), (u0 + w + 0.03, -1)):
                    p = [e.point(uu, zz, oo) for (oo, zz) in ((0.1, s.z0 + parapet), (depth - 0.1, s.z0 + parapet),
                                                              (depth - 0.1, s.z1 - 0.3), (0.1, s.z1 - 0.3))]
                    glass.append(mesh_from(p, [(0, 1, 2), (0, 2, 3)] if dd > 0 else [(2, 1, 0), (3, 2, 0)]))
    if not cols:
        return
    b.add(name, merge(cols), wall_color, "balcony")
    if glass:
        b.add(name + "_glass", merge(glass), glass_color, "glass")
    if void:
        b.add(name + "_void", merge(void), void_color, "balcony")


def add_bay_window_ribbons(b, zone_name, frame_color, glass_color, roles="Y", depth=0.6, width_frac=0.8, sill=0.5,
                           head=0.45, side_glass=True, first_storey=2, last_storey=None,
                           pattern="W", bay=3.3, margin=0.5, name="bay_windows"):
    """Projecting bay windows stacked into a vertical ribbon on every bay with a role in `roles`:
    one shallow column per stack with a glass panel per storey on its front (and returns)."""
    z = b.zone(zone_name)
    st = storey_range(z, first_storey, last_storey)
    cols, glass = [], []
    for d in bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) * width_frac
        u0 = (d["u0"] + d["u1"]) / 2 - w / 2
        cols.append(shape_wall_box(e, u0, u0 + w, st[0].z0 + 0.2, st[-1].z1 - 0.1, depth, "ftblr"))
        for s in st:
            glass.append(wall_panel(e, u0 + 0.1, u0 + w - 0.1, s.z0 + sill, s.z1 - head, depth + 0.03))
            if side_glass:
                for uu, flip in ((u0 - 0.03, False), (u0 + w + 0.03, True)):
                    p = [e.point(uu, zz, oo) for (oo, zz) in ((0.08, s.z0 + sill), (depth - 0.05, s.z0 + sill),
                                                              (depth - 0.05, s.z1 - head), (0.08, s.z1 - head))]
                    glass.append(mesh_from(p, [(2, 1, 0), (3, 2, 0)] if flip else [(0, 1, 2), (0, 2, 3)]))
    if cols:
        b.add(name, merge(cols), frame_color, "wall")
        b.add(name + "_glass", merge(glass), glass_color, "glass")


def add_ac_units(b, zone_name, color, roles="W", density=0.5, size=(0.85, 0.32, 0.6), drop=0.12, sill=0.9,
                 first_storey=2, last_storey=None, faces="ftlr", seed=0,
                 pattern="W", bay=3.3, margin=0.5, name="ac_units"):
    """Air-conditioner outdoor units on brackets just under the window sills. Each bay keeps its
    units on one side so they line up in vertical stacks; `density` is the share of windows that
    have one. size = (width, depth, height). 8 triangles each with faces="ftlr"."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for d in bays_with(z, roles, pattern, bay, margin):
        u = d["u0"] + 0.15 if rng.random() < 0.5 else d["u1"] - 0.15 - size[0]
        p = min(1.0, density * (0.5 + rng.random()))
        for s in storey_range(z, first_storey, last_storey):
            if rng.random() < p:
                zt = s.z0 + sill - drop
                ms.append(shape_wall_box(d["edge"], u, u + size[0], zt - size[2], zt, size[1], faces, 0.05))
    if ms:
        b.add(name, merge(ms), color, "equipment")


def add_security_cages(b, zone_name, color, roles="W", density=0.35, depth=0.45, width=1.8, sill=0.9, head=0.5,
                       first_storey=2, last_storey=None, seed=0, pattern="W", bay=3.3, margin=0.5,
                       name="security_cages"):
    """Steel security cages bolted over windows: a box `depth` proud of the wall around the opening
    with a sheet floor, top and cheeks, and a low rail and head bar across the front so the window
    still shows. `density` is the share of windows caged; 12 triangles each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for d in bays_with(z, roles, pattern, bay, margin):
        e, uc = d["edge"], (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"] - 0.1)
        for s in storey_range(z, first_storey, last_storey):
            if rng.random() > density:
                continue
            z0, z1 = s.z0 + sill - 0.25, s.z1 - head + 0.1
            ms.append(shape_wall_box(e, uc - w / 2, uc + w / 2, z0, z1, depth, "tblr", 0.02))
            ms.append(wall_panel(e, uc - w / 2, uc + w / 2, z0, z0 + 0.5, depth + 0.02))
            ms.append(wall_panel(e, uc - w / 2, uc + w / 2, z1 - 0.15, z1, depth + 0.02))
    if ms:
        b.add(name, merge(ms), color, "ornament")


def add_stair_core_strip(b, zone_name, wall_color, window_color, roles="S", proud=0.4, width_frac=0.85,
                         style="windows", window=(1.0, 0.9), rise=2.8, bulkhead_depth=3.0, door_storey=1,
                         pattern="W", bay=3.3, margin=0.5, name="stair_core"):
    """Stair or lift core shown on the facade: a vertical strip standing `proud` of the wall on every
    bay with a role in `roles`, rising `rise` metres above the roof as the stair bulkhead (a box
    `bulkhead_depth` deep on the roof behind it). style "windows": a small window (width, height)
    at every half-landing; style "grille": an open slot with a landing band per storey, the
    perforated-block stair of old walk-ups. A door is drawn at storey `door_storey`.
    Returns the roof spots (x, y, radius) taken by the bulkheads, for `add_rooftop_clutter(avoid=...)`."""
    z = b.zone(zone_name)
    walls, wins, spots = [], [], []
    for d in bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) * width_frac
        uc = (d["u0"] + d["u1"]) / 2
        walls.append(shape_wall_box(e, uc - w / 2, uc + w / 2, 0.0, z.top + rise, proud, "ftlr"))
        if rise > 0 and bulkhead_depth > 0:
            walls.append(shape_wall_box(e, uc - w / 2, uc + w / 2, z.top, z.top + rise, bulkhead_depth, "tlrk", -bulkhead_depth))
        s = z.storeys[min(door_storey, len(z.storeys)) - 1]
        wins.append(wall_panel(e, uc - 0.6, uc + 0.6, s.z0, s.z0 + 2.2, proud + 0.03))
        if rise > 0 and bulkhead_depth > 0:
            c = e.point(uc, 0.0, -bulkhead_depth / 2)
            spots.append((float(c[0]), float(c[1]), max(w, bulkhead_depth) * 0.75))
        if style == "grille":
            wins.append(wall_panel(e, uc - w * 0.3, uc + w * 0.3, s.z0 + 2.8, z.top - 0.6, proud + 0.03))
            for s in z.storeys[door_storey:]:
                walls.append(wall_panel(e, uc - w * 0.3, uc + w * 0.3, s.z0 - 0.45, s.z0 + 0.45, proud + 0.05))
        else:
            for s in z.storeys[door_storey - 1:]:
                zc = s.z0 + s.height / 2 + 1.0
                if zc + window[1] / 2 < z.top + rise - 0.3:
                    wins.append(wall_panel(e, uc - window[0] / 2, uc + window[0] / 2, zc - window[1] / 2, zc + window[1] / 2, proud + 0.03))
    if walls:
        b.add(name, merge(walls), wall_color, "wall")
        b.add(name + "_windows", merge(wins), window_color, "window")
    return spots


def add_shopfront_ground_floor(b, zone_name, glass_color, sign_colors, canopy_color, facings=None, bay=4.0,
                               sign_height=0.9, canopy_depth=0.9, shutter_color=None, shutter_ratio=0.25,
                               min_length=6.0, proud=0.0, seed=0, name="shop"):
    """Ground storey of small shops on the walls facing `facings` (all walls if None): one shop per
    `bay` metres with a dark opening (a share `shutter_ratio` closed by a roller shutter), a
    signboard above in one of `sign_colors`, and a continuous canopy slab between them.
    `proud` pushes everything out by that much, to sit on a plinth or podium cladding."""
    z = b.zone(zone_name)
    s = z.storeys[0]
    rng = np.random.default_rng(seed)
    zc = s.z1 - sign_height - 0.45
    glass, shut, canopy, signs = [], [], [], [[] for _ in sign_colors]
    for e in z.edges(min_length=min_length):
        if facings and e.facing not in facings:
            continue
        n = max(1, int(round(e.length / bay)))
        w = e.length / n
        canopy.append(shape_wall_box(e, 0.0, e.length, zc, zc + 0.15, canopy_depth + proud, "ftblr"))
        for k in range(n):
            closed = shutter_color is not None and rng.random() < shutter_ratio
            (shut if closed else glass).append(wall_panel(e, k * w + 0.25, (k + 1) * w - 0.25, s.z0 + 0.1, zc, proud + 0.06))
            signs[int(rng.integers(len(sign_colors)))].append(
                wall_panel(e, k * w + 0.15, (k + 1) * w - 0.15, zc + 0.3, zc + 0.3 + sign_height, proud + 0.18))
    if not canopy:
        return
    b.add(name + "_canopy", merge(canopy), canopy_color, "structure")
    if glass:
        b.add(name + "_glass", merge(glass), glass_color, "glass")
    if shut:
        b.add(name + "_shutters", merge(shut), shutter_color, "door")
    for i, c in enumerate(sign_colors):
        if signs[i]:
            b.add(f"{name}_sign_{i}", merge(signs[i]), c, "sign")


def add_slope_base(b, zone_name, color, opening_color, facings=("S", "SE", "E"), storeys=1, opening_every=5.0,
                   proud=0.18, name="slope_base"):
    """Hillside housing shows an extra-tall base on its downhill side: a retaining-wall plinth of
    stone or concrete over the lowest `storeys` storeys of the walls facing `facings`, with a
    small dark opening (store, vent, back door) every `opening_every` metres."""
    z = b.zone(zone_name)
    top = z.storeys[storeys - 1].z1
    base, holes = [], []
    for e in z.edges(min_length=2.0):
        if e.facing not in facings:
            continue
        base.append(shape_wall_box(e, 0.0, e.length, 0.0, top, proud, "ftlr"))
        n = int(e.length // opening_every)
        for k in range(n):
            u = (k + 0.5) * e.length / n
            holes.append(wall_panel(e, u - 0.6, u + 0.6, 0.1, min(2.3, top - 0.5), proud + 0.03))
    if base:
        b.add(name, merge(base), color, "wall")
    if holes:
        b.add(name + "_openings", merge(holes), opening_color, "door")


def add_roof_parapet(b, zone_name, color, height=1.1, thickness=0.25, name="roof_parapet"):
    """Solid parapet wall around the roof edge (and around any inner courts)."""
    z = b.zone(zone_name)
    ring = z.polygon.difference(z.polygon.buffer(-thickness, join_style=2))
    b.add(name, extrude(ring, height, z.top), color, "wall")


def add_residential_crown(b, zone_name, wall_color, roof_color, style="frame", height=6.0, inset=2.5,
                          post_spacing=5.0, beam=0.5, name="crown"):
    """Roof 'hat' of a Chinese residential tower: a lift-machine and water-tank room set back `inset`
    from the roof edge, finished by style: "frame" an open concrete frame of posts along the roof
    edge carrying a ring beam at `height`; "hip" a pitched tile roof with eaves over the room;
    "flat" the bare room with a slab lid."""
    z = b.zone(zone_name)
    room = z.inset(inset)
    room_h = height * (1.0 if style == "flat" else 0.6)
    b.add(name + "_room", extrude(room, room_h, z.top), wall_color, "wall")
    if style == "hip":
        b.add(name + "_roof", hip_roof(room, height - room_h, z.top + room_h, overhang=0.9), roof_color, "roof")
    elif style == "frame":
        posts = []
        for e in z.edges(min_length=3.0):
            n = max(1, int(round(e.length / post_spacing)))
            for k in range(n):
                u = k * e.length / n
                posts.append(shape_wall_box(e, u, u + 0.4, z.top, z.top + height - beam, 0.4, "flrk", -0.4))
        ring = z.polygon.difference(z.polygon.buffer(-0.5, join_style=2))
        b.add(name + "_frame", merge(posts + [extrude(ring, beam, z.top + height - beam)]), roof_color, "structure")
    else:
        b.add(name + "_lid", extrude(room.buffer(0.4, join_style=2), 0.25, z.top + room_h), roof_color, "roof")

WALL, TRIM, ACCENT = hex_color("#d9c7a6"), hex_color("#e6e1d3"), hex_color("#a0624a")
GLASS, LIT, SLOT = hex_color("#3f5f6a"), hex_color("#9c9a80"), hex_color("#5c574f")
CROWN_ROOF, STREAK = hex_color("#8b4a3c"), hex_color("#c6b594")
AC, CAGE = hex_color("#d8d8d0"), hex_color("#8d908e")
SHOP_GLASS, SHUTTER = hex_color("#35474f"), hex_color("#7c7f80")
SIGNS = [hex_color("#b8433a"), hex_color("#d1a93a"), hex_color("#3f68a0")]
ALL_WALLS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")

# W window, Y bay window, B balcony, N light-well slot, S lift / stair core
GRID = dict(pattern={"NW": "WYNWSSWNYW", "SE": "BWNYYNWB", "NE": "YWNWY", "S": "BWB", "SW": "YW"}, bay=3.4, margin=0.6)
PODIUM_STOREYS = 2
CROWN_HEIGHT = 7.0


def build_building(spec, detail=1.0):
    """detail scales every density (1.0 = exemplar, 0.4 = distant LOD)."""
    b = Building(spec)
    b.mass("main", WALL)
    f = PODIUM_STOREYS + 1
    add_window_strips(b, "main", GLASS, WALL, roles="W", width=1.9, first_storey=f, alt_color=LIT,
                      alt_ratio=0.12 * detail, **GRID)
    add_tile_banding(b, "main", TRIM, every=3, height=0.35, first_storey=f)
    add_recess_slots(b, "main", SLOT, TRIM, width=1.7, beam_every=3, first_storey=f, **GRID)
    add_bay_window_ribbons(b, "main", TRIM, GLASS, depth=0.6, side_glass=detail >= 1.0, first_storey=f, **GRID)
    add_balcony_stacks(b, "main", TRIM, GLASS, SLOT, depth=1.3, enclosed=0.8, first_storey=f, **GRID)
    add_stair_core_strip(b, "main", TRIM, GLASS, roles="S", proud=0.4, width_frac=1.0, style="windows",
                         rise=0.0, **GRID, name="lift_core")
    add_ac_units(b, "main", AC, roles="W", density=0.3 * detail, first_storey=f, seed=1, **GRID)
    add_security_cages(b, "main", CAGE, roles="W", density=0.25 * detail, first_storey=f, last_storey=8, seed=2, **GRID)
    add_weather_streaks(b, "main", STREAK, density=0.15 * detail, length=(4.0, 15.0), seed=3)
    add_slope_base(b, "main", ACCENT, SLOT, facings=ALL_WALLS, storeys=PODIUM_STOREYS, opening_every=9.0, name="podium")
    add_shopfront_ground_floor(b, "main", SHOP_GLASS, SIGNS, TRIM, facings=("SE", "S"), bay=4.5,
                               shutter_color=SHUTTER, proud=0.2, seed=4)
    add_roof_parapet(b, "main", WALL, height=1.2)
    add_residential_crown(b, "main", WALL, CROWN_ROOF, style="hip", height=CROWN_HEIGHT, inset=3.0)
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 34
    lo, hi = b.bounds()
    assert abs(hi[2] - (z.top + CROWN_HEIGHT)) < 0.3, "crown must add exactly CROWN_HEIGHT above the roof"
    for part in ("windows", "bay_windows", "balconies", "recess_slots", "lift_core", "crown_roof", "podium"):
        assert part in b.parts, part
    n_stack = len(bays_with(z, "B", **GRID)) + len(bays_with(z, "Y", **GRID))
    assert n_stack >= 10, "a residential tower needs its balcony and bay-window ribbons"
    assert b.triangle_count() < 8000, "tower budget"
