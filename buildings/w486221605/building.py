"""w486221605: 55-storey, 194 m residential tower of the 日月光中心 (ASE / SML Center) complex at Jiaochangkou,
Yuzhong. Which tower of the complex it is and its real facade could not be established, so it is built as a
typical 2010s super-tall residential tower: stone-coloured piers, dark glass, bay-window and balcony
ribbons, louvred air-conditioner niches, refuge floors, an open framed crown.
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


def add_pier_strips(b, zone_name, color, roles="WYB", every=1, width=0.45, proud=0.14, first_storey=1,
                    last_storey=None, rise=0.0, pattern="W", bay=3.3, margin=0.5, name="piers"):
    """Vertical painted piers on the bay lines of the bays with a role in `roles` (every `every`-th
    line), running the height of the storeys given and `rise` metres past the roof: the vertical
    emphasis of newer towers. A flat strip each."""
    z = b.zone(zone_name)
    st = storey_range(z, first_storey, last_storey)
    ms = []
    for d in bays_with(z, roles, pattern, bay, margin):
        us = [d["u0"]] if d["k"] % every == 0 else []
        if d["k"] == d["n"] - 1:
            us.append(d["u1"])
        for u in us:
            ms.append(wall_panel(d["edge"], u - width / 2, u + width / 2, st[0].z0, st[-1].z1 + rise, proud))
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


def add_refuge_floor_bands(b, zone_name, color, trim_color, storeys=(15, 30, 45), proud=0.16, name="refuge_floors"):
    """Refuge / plant storeys of a super-tall residential tower: a dark louvred band wrapping every
    wall at each storey number in `storeys`, with a light trim line above and below."""
    z = b.zone(zone_name)
    dark, trim = [], []
    for n in storeys:
        if n > len(z.storeys):
            continue
        s = z.storeys[n - 1]
        for e in z.edges(min_length=1.5):
            dark.append(wall_panel(e, 0.0, e.length, s.z0 + 0.3, s.z1 - 0.3, proud))
            trim.append(wall_panel(e, 0.0, e.length, s.z0 - 0.1, s.z0 + 0.3, proud + 0.02))
            trim.append(wall_panel(e, 0.0, e.length, s.z1 - 0.3, s.z1 + 0.1, proud + 0.02))
    if dark:
        b.add(name, merge(dark), color, "equipment")
        b.add(name + "_trim", merge(trim), trim_color, "wall")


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


def add_ac_niche_stacks(b, zone_name, louvre_color, ledge_color, roles="A", width=1.1, ledge_every=1,
                        first_storey=2, last_storey=None, pattern="W", bay=3.3, margin=0.5, name="ac_niches"):
    """Newer towers hide the air-conditioners: a full-height dark louvred niche `width` wide in the
    middle of every bay with a role in `roles`, with a concrete ledge every `ledge_every` storeys."""
    z = b.zone(zone_name)
    st = storey_range(z, first_storey, last_storey)
    lou, led = [], []
    for d in bays_with(z, roles, pattern, bay, margin):
        uc = (d["u0"] + d["u1"]) / 2
        lou.append(wall_panel(d["edge"], uc - width / 2, uc + width / 2, st[0].z0, st[-1].z1, 0.1))
        for s in st[::ledge_every]:
            led.append(wall_panel(d["edge"], uc - width / 2, uc + width / 2, s.z0 - 0.12, s.z0 + 0.14, 0.13))
    if lou:
        b.add(name, merge(lou), louvre_color, "equipment")
        b.add(name + "_ledges", merge(led), ledge_color, "structure")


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

WALL, PIER = hex_color("#d3ccbc"), hex_color("#e4dfd1")
GLASS, LIT = hex_color("#3a5266"), hex_color("#8d948c")
SLOT, LOUVRE, REFUGE_BAND, VOID = hex_color("#5b5e60"), hex_color("#6f7477"), hex_color("#4a4f53"), hex_color("#55585a")
BASE, BASE_GLASS = hex_color("#9b9588"), hex_color("#33464f")
ALL_WALLS = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")

# W window, Y bay window, B balcony, A louvred air-conditioner niche, N recess slot
GRID = dict(pattern={"SW": "BYWAWNWAWYB", "NE": "BYWAWNWAWYB", "SE": "BYWAWYB", "NW": "BYWAWYB"}, bay=3.1, margin=0.5)
BASE_STOREYS = 5              # stone base beside the 6-storey mall podium
REFUGE_STOREYS = (15, 29, 43)  # one refuge floor at most every 50 m
CROWN_HEIGHT = 12.0           # roof 182 m + crown = 194 m (the mapped height)


def build_building(spec, detail=1.0):
    """detail scales every density (1.0 = exemplar, 0.4 = distant LOD)."""
    b = Building(spec)
    z = b.zone("main")
    b.mass("main", WALL)
    f = BASE_STOREYS + 1
    add_window_strips(b, "main", GLASS, WALL, roles="W", width=1.8, sill=1.0, head=0.6, first_storey=f, alt_color=LIT,
                      alt_ratio=0.12 * detail, **GRID)
    add_recess_slots(b, "main", SLOT, PIER, width=1.8, beam_every=5, first_storey=f, **GRID)
    add_ac_niche_stacks(b, "main", LOUVRE, PIER, width=1.1, ledge_every=1 if detail >= 1.0 else 3, first_storey=f, **GRID)
    add_pier_strips(b, "main", PIER, roles="WYBAN", width=0.5, first_storey=f, **GRID)
    add_refuge_floor_bands(b, "main", REFUGE_BAND, PIER, storeys=REFUGE_STOREYS)
    add_bay_window_ribbons(b, "main", PIER, GLASS, depth=0.6, width_frac=0.72, sill=0.6, side_glass=detail >= 1.0,
                           first_storey=f, **GRID)
    add_balcony_stacks(b, "main", PIER, GLASS, VOID, depth=1.3, enclosed=0.9, parapet=1.1, first_storey=f, **GRID)
    add_slope_base(b, "main", BASE, VOID, facings=ALL_WALLS, storeys=BASE_STOREYS, opening_every=12.0, proud=0.2,
                   name="podium")
    b.window_bands("main", BASE_GLASS, name="podium_glass", sill=0.9, head=0.8, margin=1.5, proud=0.24,
                   storeys=z.storeys[1:BASE_STOREYS])
    add_roof_parapet(b, "main", PIER, height=1.4)
    add_residential_crown(b, "main", WALL, PIER, style="frame", height=CROWN_HEIGHT, inset=3.0,
                          post_spacing=3.1, beam=0.8)
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 55 and abs(z.top - 182.0) < 0.01
    lo, hi = b.bounds()
    assert abs(hi[2] - 194.0) < 0.3, "top of the crown is the mapped height, 194 m"
    for part in ("windows", "bay_windows", "balconies", "ac_niches", "refuge_floors", "crown_frame", "podium"):
        assert part in b.parts, part
    gaps = [z.storeys[n - 1].z0 for n in REFUGE_STOREYS] + [z.top]
    assert max(b - a for a, b in zip([0.0] + gaps[:-1], gaps)) <= 50.0, "refuge floors at most 50 m apart"
    assert b.triangle_count() < 8000, "tower budget"
