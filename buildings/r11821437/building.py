"""白象居 (Baixiangju), Yuzhong, Chongqing: 24-storey hillside housing of 1992 with no lifts,
entered at storeys 1, 10 and 15 and tied to the hill by sky bridges.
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


def shape_two_sided_quad(p0, p1, p2, p3):
    """Thin sheet through four corner points, visible from both sides (awnings, sheet roofs): 4 triangles."""
    return mesh_from([p0, p1, p2, p3], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)])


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


def add_awnings(b, zone_name, colors, roles="W", density=0.3, width=1.9, out=0.75, drop=0.35, head=0.5,
                first_storey=2, last_storey=None, seed=0, pattern="W", bay=3.3, margin=0.5, name="awnings"):
    """Sloping sheet awnings over windows, each in one of `colors` (faded blue, green, bare steel).
    `density` is the share of windows that have one; 4 triangles each, one part per colour."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = [[] for _ in colors]
    for d in bays_with(z, roles, pattern, bay, margin):
        e, uc = d["edge"], (d["u0"] + d["u1"]) / 2
        w = min(width, d["u1"] - d["u0"])
        for s in storey_range(z, first_storey, last_storey):
            if rng.random() > density:
                continue
            zt = s.z1 - head + 0.3
            ms[int(rng.integers(len(colors)))].append(shape_two_sided_quad(
                e.point(uc - w / 2, zt, 0.0), e.point(uc + w / 2, zt, 0.0),
                e.point(uc + w / 2, zt - drop, out), e.point(uc - w / 2, zt - drop, out)))
    for i, c in enumerate(colors):
        if ms[i]:
            b.add(f"{name}_{i}", merge(ms[i]), c, "ornament")


def add_laundry_rails(b, zone_name, pole_color, cloth_colors, roles="W", density=0.15, out=0.7, width=1.8,
                      sill=0.9, first_storey=2, last_storey=None, seed=0, pattern="W", bay=3.3, margin=0.5,
                      name="laundry"):
    """Clothes rails pushed out under windows with washing on them: two arms and a rail `out` from
    the wall, and two or three hanging cloths in `cloth_colors`. `density` is the share of windows."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    poles, cloths = [], [[] for _ in cloth_colors]
    for d in bays_with(z, roles, pattern, bay, margin):
        e, uc = d["edge"], (d["u0"] + d["u1"]) / 2
        for s in storey_range(z, first_storey, last_storey):
            if rng.random() > density:
                continue
            zr, u0 = s.z0 + sill - 0.1, uc - width / 2
            for uu in (u0, u0 + width - 0.06):
                poles.append(shape_wall_box(e, uu, uu + 0.06, zr - 0.06, zr, out, "tb"))
            poles.append(wall_panel(e, u0, u0 + width, zr - 0.07, zr, out))
            u = u0 + 0.1
            while u < u0 + width - 0.5:
                cw, ch = 0.35 + 0.4 * rng.random(), 0.5 + 0.5 * rng.random()
                cloths[int(rng.integers(len(cloth_colors)))].append(wall_panel(e, u, u + cw, zr - 0.07 - ch, zr - 0.07, out))
                u += cw + 0.1 + 0.3 * rng.random()
    if poles:
        b.add(name + "_rails", merge(poles), pole_color, "ornament")
    for i, c in enumerate(cloth_colors):
        if cloths[i]:
            b.add(f"{name}_cloth_{i}", merge(cloths[i]), c, "ornament")


def add_drain_pipes(b, zone_name, color, every=2, radius=0.07, density=1.0, seed=0,
                    pattern="W", bay=3.3, margin=0.5, name="drain_pipes"):
    """Rainwater and waste pipes running down the face from roof to ground on every `every`-th bay
    line (thinned by `density`). A three-sided strip each."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    ms = []
    for d in layout_bays(z, pattern, bay, margin):
        if d["k"] % every == 0 and d["k"] > 0 and rng.random() < density:
            ms.append(shape_wall_box(d["edge"], d["u0"] - radius, d["u0"] + radius, 0.0, z.top, 2 * radius, "flr", 0.02))
    if ms:
        b.add(name, merge(ms), color, "equipment")


def add_gallery_access(b, zone_name, slab_color, shadow_color, door_color, facing="N", depth=1.5, parapet=1.05,
                       first_storey=2, last_storey=None, door_every=2, bay=3.3, edge_index=None, name="gallery"):
    """Open access galleries along the longest wall facing `facing` (or wall `edge_index`): at every
    storey a floor slab and a solid parapet `depth` out from the wall, the wall behind in shadow
    with a flat door every `door_every` bays, and a roof slab over the top gallery."""
    z = b.zone(zone_name)
    cands = [e for e in z.edges(min_length=3.0) if (e.index == edge_index if edge_index is not None else e.facing == facing)]
    if not cands:
        return
    e = max(cands, key=lambda q: q.length)
    st = storey_range(z, first_storey, last_storey)
    n = max(1, int(round(e.length / bay)))
    w = e.length / n
    slabs, shadow, doors = [], [], []
    for s in st:
        slabs.append(shape_wall_box(e, 0.0, e.length, s.z0 - 0.2, s.z0, depth, "ftblr"))
        slabs.append(shape_wall_box(e, 0.0, e.length, s.z0, s.z0 + parapet, 0.12, "ftlrk", depth - 0.12))
        shadow.append(wall_panel(e, 0.0, e.length, s.z0, s.z1 - 0.2, 0.05))
        for k in range(0, n, door_every):
            doors.append(wall_panel(e, (k + 0.5) * w - 0.45, (k + 0.5) * w + 0.45, s.z0, s.z0 + 2.1, 0.08))
    slabs.append(shape_wall_box(e, 0.0, e.length, st[-1].z1 - 0.2, st[-1].z1, depth, "ftblr"))
    b.add(name, merge(slabs), slab_color, "balcony")
    b.add(name + "_shadow", merge(shadow), shadow_color, "wall")
    b.add(name + "_doors", merge(doors), door_color, "door")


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


def add_sky_bridge(b, zone_name, deck_color, rail_color, door_color, facing="N", u_frac=0.5, storey=10, length=8.0,
                   width=2.2, rail=1.1, pier=True, pier_width=1.8, edge_index=None, name="sky_bridge"):
    """Footbridge from an upper storey straight out to the street on the hillside: a deck at the
    floor level of `storey` leaving the longest wall facing `facing` at `u_frac` of its length,
    solid parapets, a door on the wall and (pier=True) a slab pier `pier_width` wide under a
    wider landing at the far end."""
    z = b.zone(zone_name)
    cands = [e for e in z.edges(min_length=2.0) if (e.index == edge_index if edge_index is not None else e.facing == facing)]
    if not cands:
        return
    e = max(cands, key=lambda q: q.length)
    s = z.storeys[min(storey, len(z.storeys)) - 1]
    u = u_frac * e.length
    ms = [shape_wall_box(e, u - width / 2, u + width / 2, s.z0 - 0.35, s.z0, length, "ftblr")]
    if pier:
        ms.append(shape_wall_box(e, u - pier_width / 2, u + pier_width / 2, 0.0, s.z0 - 0.35, 0.8, "flrk", length - 1.2))
        ms.append(shape_wall_box(e, u - width / 2 - 0.6, u + width / 2 + 0.6, s.z0 - 0.6, s.z0 - 0.35, 2.2, "fblrk", length - 2.0))
    rails = [shape_wall_box(e, uu, uu + 0.14, s.z0, s.z0 + rail, length, "ftlr") for uu in (u - width / 2, u + width / 2 - 0.14)]
    b.add(name, merge(ms), deck_color, "structure")
    b.add(name + "_rails", merge(rails), rail_color, "structure")
    b.add(name + "_door", wall_panel(e, u - 0.65, u + 0.65, s.z0, s.z0 + 2.2, 0.2), door_color, "door")


def add_roof_parapet(b, zone_name, color, height=1.1, thickness=0.25, name="roof_parapet"):
    """Solid parapet wall around the roof edge (and around any inner courts)."""
    z = b.zone(zone_name)
    ring = z.polygon.difference(z.polygon.buffer(-thickness, join_style=2))
    b.add(name, extrude(ring, height, z.top), color, "wall")


def shape_shed(length, width, low, high):
    """Lean-to shed: a box `length` x `width` whose top slopes from `high` at the back (y = +width/2)
    to `low` at the front. Returns (walls, roof sheet); the sheet overhangs 0.25 m."""
    x, y = length / 2, width / 2
    v = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, low), (x, -y, low), (x, y, high), (-x, y, high)]
    f = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)]
    k = (high - low) / width
    o = 0.25
    roof = shape_two_sided_quad((-x - o, -y - o, low - k * o + 0.06), (x + o, -y - o, low - k * o + 0.06),
                                (x + o, y + o, high + k * o + 0.06), (-x - o, y + o, high + k * o + 0.06))
    return mesh_from(v, f), roof


def add_rooftop_clutter(b, zone_name, tank_color, shed_color, shed_roof_color, rail_color, tanks=2, sheds=2,
                        rails=2, tank_size=(1.0, 1.8), shed_size=(4.5, 3.0, 2.3), inset=1.4, avoid=(), seed=0, name="roof"):
    """Roofscape of old Chongqing housing: `tanks` round water tanks on stands (radius, height),
    `sheds` added rooms with lean-to sheet-steel roofs (length, width, height) and `rails`
    clothes-drying frames, scattered over the roof without overlapping, aligned with the building.
    `avoid` is a list of (x, y, radius) roof spots already taken (stair bulkheads, lift rooms)."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    area = z.inset(inset)
    x0, y0, x1, y1 = area.bounds
    ang = oriented_box(z.polygon)[3]
    used = []

    def spot(l, w):
        for _ in range(60):
            x, y = x0 + rng.random() * (x1 - x0), y0 + rng.random() * (y1 - y0)
            fp = affinity.rotate(Polygon([(x - l / 2, y - w / 2), (x + l / 2, y - w / 2), (x + l / 2, y + w / 2), (x - l / 2, y + w / 2)]), ang)
            clear = all(math.hypot(x - ax, y - ay) > ar + max(l, w) / 2 for ax, ay, ar in avoid)
            if clear and area.contains(fp) and not any(fp.intersects(q) for q in used):
                used.append(fp)
                return x, y
        return None

    tk, sh, sr, rl = [], [], [], []
    for _ in range(sheds):
        l, w, h = shed_size[0] * (0.7 + 0.6 * rng.random()), shed_size[1], shed_size[2]
        p = spot(l, w)
        if p:
            walls, roof = shape_shed(l, w, h, h + 0.5)
            turn = ang + (math.degrees(math.pi) if rng.random() < 0.5 else 0.0)
            sh.append(translate(rotate_z(walls, turn), p[0], p[1], z.top))
            sr.append(translate(rotate_z(roof, turn), p[0], p[1], z.top))
    for _ in range(tanks):
        r, h = tank_size
        p = spot(2 * r + 0.4, 2 * r + 0.4)
        if p:
            tk.append(translate(rotate_z(box(1.6 * r, 1.6 * r, 0.5, (0, 0, 0.25)), ang), p[0], p[1], z.top))
            tk.append(cylinder(r, h, 8, (p[0], p[1], z.top + 0.5)))
    for _ in range(rails):
        p = spot(3.2, 0.6)
        if p:
            fr = merge([box(0.08, 0.08, 1.9, (-1.5, 0, 0.95)), box(0.08, 0.08, 1.9, (1.5, 0, 0.95)), box(3.1, 0.06, 0.06, (0, 0, 1.87))])
            rl.append(translate(rotate_z(fr, ang), p[0], p[1], z.top))
    for part, ms, col, sem in ((name + "_tanks", tk, tank_color, "equipment"), (name + "_sheds", sh, shed_color, "wall"),
                               (name + "_shed_roofs", sr, shed_roof_color, "roof"), (name + "_rails", rl, rail_color, "ornament")):
        if ms:
            b.add(part, merge(ms), col, sem)


def add_roof_bulkheads(b, zone_name, wall_color, lid_color, count=2, size=(4.5, 3.2, 2.8), offset=0.0,
                       name="roof_bulkheads"):
    """Stair bulkheads / lift machine rooms on a flat roof: `count` boxes (length, width, height)
    spaced evenly along the long axis of the building, `offset` metres off its centre line, each
    with an overhanging slab lid. Returns their roof spots (x, y, radius) for `add_rooftop_clutter(avoid=...)`."""
    z = b.zone(zone_name)
    (cx, cy), length, _, ang = oriented_box(z.polygon)
    a = math.radians(ang)
    ms, lids, spots = [], [], []
    for i in range(count):
        t = ((i + 0.5) / count - 0.5) * length
        x, y = cx + t * math.cos(a) - offset * math.sin(a), cy + t * math.sin(a) + offset * math.cos(a)
        ms.append(translate(rotate_z(box(size[0], size[1], size[2], (0, 0, size[2] / 2)), ang), x, y, z.top))
        lids.append(translate(rotate_z(box(size[0] + 0.6, size[1] + 0.6, 0.2, (0, 0, size[2] + 0.1)), ang), x, y, z.top))
        spots.append((x, y, max(size[0], size[1]) * 0.75))
    b.add(name, merge(ms), wall_color, "wall")
    b.add(name + "_lids", merge(lids), lid_color, "roof")
    return spots

WALL, BALCONY = hex_color("#bdb8aa"), hex_color("#c8c1ad")
GLASS, LIT, VOID = hex_color("#46585f"), hex_color("#8a8f7c"), hex_color("#4a463f")
STREAK, STONE = hex_color("#a8a396"), hex_color("#857d70")
CAGE, AC, PIPE = hex_color("#8d908e"), hex_color("#d6d6cf"), hex_color("#74777a")
AWNINGS = [hex_color("#5f7f9e"), hex_color("#6d8f78"), hex_color("#8a6a52")]
CLOTHS = [hex_color("#b9504a"), hex_color("#d9d4c4"), hex_color("#4d6f96")]
DECK, RAIL, DOOR = hex_color("#a7a399"), hex_color("#8e8b82"), hex_color("#2e2c29")
TANK, SHED, SHED_ROOF = hex_color("#9aa0a3"), hex_color("#b3ada0"), hex_color("#4f7396")

# bay grid: river side living rooms and balconies, hill side kitchens and service balconies
GRID = dict(pattern={"SE": "BWWB", "NW": "WwBw", "SW": "WwW", "NE": "WwW", 3: "w", 5: "w", 9: "w"}, bay=3.5, margin=0.4)
ENTRY_STOREYS = (10, 15)      # public corridor levels reached from the hill (besides storey 1)


def build_building(spec, detail=1.0):
    """detail scales every density (1.0 = exemplar, 0.4 = distant LOD)."""
    b = Building(spec)
    b.mass("main", WALL)
    add_window_strips(b, "main", GLASS, WALL, roles="Ww", width=1.7, alt_color=LIT, alt_ratio=0.12 * detail, **GRID)
    add_balcony_stacks(b, "main", BALCONY, GLASS, VOID, depth=1.3, enclosed=0.65,
                       pattern={"SE": "BWWB"}, bay=3.5, margin=0.4, name="balconies_river")
    add_balcony_stacks(b, "main", BALCONY, GLASS, VOID, depth=0.9, width_frac=0.8, enclosed=0.45, seed=3,
                       pattern={"NW": "WwBw"}, bay=3.5, margin=0.4, name="balconies_hill")
    add_tile_banding(b, "main", STREAK, every=1, height=0.16, facings=("SE", "NW"), name="floor_lines")
    for n, u, length in zip(ENTRY_STOREYS, (0.3, 0.74), (13.0, 9.0)):
        add_gallery_access(b, "main", BALCONY, VOID, DOOR, facing="NW", depth=1.7, first_storey=n, last_storey=n,
                           bay=3.5, name=f"corridor_{n}")
        add_sky_bridge(b, "main", DECK, RAIL, DOOR, facing="NW", u_frac=u, storey=n, length=length, width=2.4, pier_width=1.2,
                       name=f"sky_bridge_{n}")
    add_slope_base(b, "main", STONE, VOID, facings=("SE", "SW", "NE"), storeys=1, opening_every=6.0)
    add_ac_units(b, "main", AC, roles="W", density=0.3 * detail, seed=1, **GRID)
    add_security_cages(b, "main", CAGE, roles="Ww", density=0.16 * detail, last_storey=12, seed=2, **GRID)
    add_awnings(b, "main", AWNINGS, roles="Ww", density=0.14 * detail, seed=4, **GRID)
    add_laundry_rails(b, "main", RAIL, CLOTHS, roles="W", density=0.06 * detail, seed=5, **GRID)
    add_drain_pipes(b, "main", PIPE, every=2, density=0.8, seed=6, **GRID)
    add_weather_streaks(b, "main", STREAK, density=0.5 * detail, length=(3.0, 12.0), seed=7)
    add_roof_parapet(b, "main", WALL, height=1.2)
    taken = add_roof_bulkheads(b, "main", WALL, STREAK, count=2, size=(5.0, 3.6, 2.8), offset=5.6, name="roof_bulkheads")
    taken += add_roof_bulkheads(b, "main", WALL, STREAK, count=2, size=(5.0, 3.6, 2.8), offset=-5.6, name="roof_bulkheads_river")
    add_rooftop_clutter(b, "main", TANK, SHED, SHED_ROOF, RAIL, tanks=3, sheds=1, rails=2, avoid=taken, seed=8)
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 24
    for n in ENTRY_STOREYS:
        assert f"sky_bridge_{n}" in b.parts and f"corridor_{n}" in b.parts
        deck = b.parts[f"sky_bridge_{n}"].mesh.bounds
        assert abs(deck[1][2] - z.storeys[n - 1].z0) < 0.01, "bridge deck must sit at the floor of its storey"
    lo, hi = b.bounds()
    assert hi[2] < z.top + 4.0, "nothing but bulkheads and tanks above the roof"
    hill = max((e for e in z.edges() if e.facing == "NW"), key=lambda e: e.length)
    reach = (b.parts["sky_bridge_10"].mesh.vertices[:, :2] @ hill.normal).max() - hill.origin @ hill.normal
    assert reach > 12.0, "the storey-10 bridge must reach out towards the hill (north-west)"
    assert b.triangle_count() < 6000, "ordinary-housing budget"
