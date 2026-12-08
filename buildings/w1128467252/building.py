"""w1128467252: unnamed 12-storey slab block, 19 x 55 m, between the hill and Changjiang Binjiang Road,
built as a typical Chongqing slab of the 1990s: pale yellow tile, access galleries and two lift / stair
towers on the uphill side (entered by short bridges at storey 3), balcony stacks and shops on the river side.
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


def add_punched_windows(b, zone_name, glass, frame=None, roles="W", width=1.5, per_bay=1, sill=0.9, head=0.5,
                        small_roles="w", small_width=0.8, first_storey=2, last_storey=None, density=1.0, seed=0,
                        pattern="W", bay=3.3, margin=0.5, name="windows"):
    """Separate punched windows, one flat panel each (2 triangles), on the bays with a role in `roles`.
    `frame` adds a slightly larger panel behind each (painted surround / steel frame). density < 1
    leaves that share of openings blank (bricked-up or shuttered), which suits old walk-ups.
    Bays whose role is in `small_roles` get the narrow kitchen / bathroom window `small_width`."""
    z = b.zone(zone_name)
    rng = np.random.default_rng(seed)
    gl, fr = [], []
    for d in bays_with(z, roles, pattern, bay, margin):
        e, w = d["edge"], (d["u1"] - d["u0"]) / per_bay
        ww = min(small_width if d["role"] in small_roles else width, w - 0.3)
        for i in range(per_bay):
            uc = d["u0"] + (i + 0.5) * w
            for s in storey_range(z, first_storey, last_storey):
                if rng.random() > density:
                    continue
                gl.append(wall_panel(e, uc - ww / 2, uc + ww / 2, s.z0 + sill, s.z1 - head, 0.06))
                if frame is not None:
                    fr.append(wall_panel(e, uc - ww / 2 - 0.12, uc + ww / 2 + 0.12, s.z0 + sill - 0.14, s.z1 - head + 0.1, 0.03))
    if gl:
        b.add(name, merge(gl), glass, "window")
    if fr:
        b.add(name + "_frames", merge(fr), frame, "wall")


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

WALL, BAND, BALCONY = hex_color("#d8cd9f"), hex_color("#e4dfd0"), hex_color("#e0d8ba")
GLASS, VOID, DOOR = hex_color("#4a6769"), hex_color("#57524a"), hex_color("#6b4a38")
TOWER, GALLERY, BASE = hex_color("#bd9c78"), hex_color("#cfc8ae"), hex_color("#8f8778")
STREAK, AC, CAGE, PIPE = hex_color("#c3b98c"), hex_color("#d8d8d0"), hex_color("#8d908e"), hex_color("#74777a")
AWNINGS = [hex_color("#5f7f9e"), hex_color("#6d8f78"), hex_color("#8a6a52")]
CLOTHS = [hex_color("#b9504a"), hex_color("#e0dbcc"), hex_color("#4d6f96")]
SHOP_GLASS, SHUTTER, CANOPY = hex_color("#35474f"), hex_color("#7c7f80"), hex_color("#9a968c")
SIGNS = [hex_color("#b8433a"), hex_color("#d1a93a"), hex_color("#3f68a0"), hex_color("#3f8a5c")]
DECK, RAIL = hex_color("#a7a399"), hex_color("#8e8b82")
TANK, SHED, SHED_ROOF = hex_color("#a3a9ad"), hex_color("#c4bda4"), hex_color("#4f7396")

# river side and gables: W window, w small window, B balcony;  hill side: S = lift / stair tower
GRID = dict(pattern={"E": "BWWB", "S": "WwWwW", "N": "WwWwW"}, bay=3.4, margin=0.3)
CORES = dict(pattern={"W": "---S--------S---"}, bay=3.4, margin=0.3)
ENTRY_STOREY = 3      # the hill is two storeys higher on the west side
TOWER_RISE = 2.8


def build_building(spec, detail=1.0):
    """detail scales every density (1.0 = exemplar, 0.4 = distant LOD)."""
    b = Building(spec)
    z = b.zone("main")
    b.mass("main", WALL)
    add_tile_banding(b, "main", BAND, every=1, height=0.22, facings=("E", "S", "N"))
    add_punched_windows(b, "main", GLASS, BAND, roles="Ww", width=1.6, first_storey=2, **GRID)
    add_balcony_stacks(b, "main", BALCONY, GLASS, VOID, depth=1.3, enclosed=0.7, first_storey=2, **GRID)
    add_gallery_access(b, "main", GALLERY, VOID, DOOR, facing="W", depth=1.5, first_storey=ENTRY_STOREY, bay=3.4)
    taken = add_stair_core_strip(b, "main", TOWER, GLASS, roles="S", proud=3.2, width_frac=1.5, style="windows",
                                 window=(1.2, 1.0), rise=TOWER_RISE, bulkhead_depth=3.0, door_storey=ENTRY_STOREY,
                                 **CORES, name="lift_tower")
    for tag, d in zip("ab", bays_with(z, "S", **CORES)):
        add_sky_bridge(b, "main", DECK, RAIL, DOOR, facing="W", u_frac=(d["u0"] + d["u1"]) / 2 / d["edge"].length,
                       storey=ENTRY_STOREY, length=7.0, width=2.2, pier=False, name=f"entry_bridge_{tag}")
    add_shopfront_ground_floor(b, "main", SHOP_GLASS, SIGNS, CANOPY, facings=("E",), bay=4.2,
                               shutter_color=SHUTTER, seed=1)
    add_slope_base(b, "main", BASE, VOID, facings=("S", "N"), storeys=1, opening_every=7.0)
    add_ac_units(b, "main", AC, roles="W", density=0.45 * detail, seed=2, **GRID)
    add_security_cages(b, "main", CAGE, roles="Ww", density=0.3 * detail, last_storey=7, seed=3, **GRID)
    add_awnings(b, "main", AWNINGS, roles="Ww", density=0.25 * detail, seed=4, **GRID)
    add_laundry_rails(b, "main", RAIL, CLOTHS, roles="W", density=0.1 * detail, seed=5, **GRID)
    add_drain_pipes(b, "main", PIPE, every=2, seed=6, **GRID)
    add_weather_streaks(b, "main", STREAK, density=0.35 * detail, length=(2.0, 8.0), seed=7)
    add_roof_parapet(b, "main", WALL, height=1.1)
    add_rooftop_clutter(b, "main", TANK, SHED, SHED_ROOF, RAIL, tanks=3, sheds=2, rails=3, avoid=taken, seed=8)
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 12
    lo, hi = b.bounds()
    assert abs(hi[2] - (z.top + TOWER_RISE)) < 0.3, "only the lift towers rise above the roof clutter"
    assert len(bays_with(z, "S", **CORES)) == 2, "two lift / stair towers on the gallery side"
    for part in ("gallery", "lift_tower", "entry_bridge_a", "entry_bridge_b", "balconies", "shop_canopy", "roof_tanks"):
        assert part in b.parts, part
    deck = b.parts["entry_bridge_a"].mesh.bounds
    assert abs(deck[1][2] - z.storeys[ENTRY_STOREY - 1].z0) < 0.01, "entry bridge at the floor of storey 3"
    assert b.triangle_count() < 6000, "ordinary-housing budget"
