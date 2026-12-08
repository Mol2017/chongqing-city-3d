"""Modern towers, L3 facade systems. All of them decorate an existing mass with flat panels
(2 triangles each) and thin fins (8 triangles each): call `b.mass(zone, body_colour)` first; the
body colour is what shows as spandrels, piers and wall between the panels.
"""
from cityagent.sdk import *
from cityagent.skills.modern_common import *


def add_curtain_wall(b, zone_name, glass_color=_GLASS, fin_color=_METAL, fin_spacing=3.0, fin_depth=0.3,
                     fin_width=0.2, sill=0.0, spandrel=0.9, margin=0.3, first_storey=0, last_storey=None,
                     faces="all", min_wall=0.5, name=None):
    """Glass curtain wall / ribbon-window facade on a zone: one flat glass ribbon per storey per wall,
    leaving `sill` m of body below and `spandrel` m at the slab above, plus vertical fins about every
    `fin_spacing` m (0 = no fins). Wide shallow fins (fin_width 0.8) read as the piers of a banded
    masonry facade. Follows curved (many-sided) outlines: every segment gets its ribbon and the fins
    walk the perimeter. `faces`: "all", "long", "ends" or compass point(s). first/last_storey slice
    the zone's storeys (first_storey=2 keeps a two-storey lobby clear).
    Parts: <zone>_glass, <zone>_fins. Cost: 2 triangles per wall per storey + 8 per fin (about 450
    on a 12-storey 36 x 22 m block; 100 without fins)."""
    z = b.zone(zone_name)
    st = _storeys(z, first_storey, last_storey)
    edges = _faces(z, faces, min_wall)
    if not st or not edges:
        return None
    name = name or zone_name
    panes = []
    for e in edges:
        m = margin if e.length >= 3.0 else 0.0
        for s in st:
            if s.height - sill - spandrel > 0.3:
                panes.append(wall_panel(e, m, e.length - m, s.z0 + sill, s.z1 - spandrel, 0.08))
    _add(b, f"{name}_glass", panes, glass_color, "glass")
    if fin_spacing > 0 and fin_depth > 0:
        fins = [_fin(e, u, st[0].z0, st[-1].z1, fin_depth, fin_width) for e, u in _stations(edges, fin_spacing)]
        _add(b, f"{name}_fins", fins, fin_color, "structure")
    return edges


def add_punched_facade(b, zone_name, window_color=_WINDOW, bay=3.6, window_width=2.0, sill=0.9, head=0.6,
                       pier_color=None, pier_width=1.2, pier_depth=0.4, corner_glass_color=None, corner_strip=0.0,
                       course_color=None, short_face=6.0, first_storey=0, last_storey=None, name=None):
    """Masonry / hotel-room facade: one punched window per `bay` per storey on every main wall.
    Options: `pier_color` adds a projecting pier at both ends of each main wall; `corner_glass_color`
    glazes the short walls (chamfers, under `short_face` m) as vertical glass strips and, with
    `corner_strip` > 0, a strip that wide at both ends of the long faces; `course_color` adds a thin
    string course at every floor line.
    Parts: <zone>_windows, <zone>_corner_glass, <zone>_piers, <zone>_courses.
    Cost: 2 triangles per window (about 700 on a 12-storey 36 x 22 m block)."""
    z = b.zone(zone_name)
    st = _storeys(z, first_storey, last_storey)
    if not st:
        return None
    name = name or zone_name
    walls = _walls(z, 1.0)
    main = [e for e in walls if e.length >= short_face] or walls
    main_ids = {e.index for e in main}
    short = [e for e in walls if e.index not in main_ids]
    long_ids = {e.index for e in _faces(z, "long", 1.0)}
    wins, glass, piers, courses = [], [], [], []
    for e in main:
        strip = corner_strip if (corner_glass_color is not None and e.index in long_ids and e.length > 2 * corner_strip + bay) else 0.0
        edge_margin = max((pier_width + 0.4) if pier_color is not None else 0.8, strip + 0.8 if strip else 0.0)
        n = int((e.length - 2 * edge_margin) // bay)
        w = min(window_width, bay - 0.4)
        if n < 1 and e.length > w + 1.2:
            n, edge_margin = 1, (e.length - bay) / 2
        start = (e.length - n * bay) / 2
        for s in st:
            h = s.height - sill - head
            if h > 0.3:
                for k in range(n):
                    u = start + k * bay + (bay - w) / 2
                    wins.append(wall_panel(e, u, u + w, s.z0 + sill, s.z0 + sill + h, 0.08))
            if strip:
                glass += [wall_panel(e, 0.4, strip, s.z0 + 0.3, s.z1 - 0.4, 0.08),
                          wall_panel(e, e.length - strip, e.length - 0.4, s.z0 + 0.3, s.z1 - 0.4, 0.08)]
            if course_color is not None:
                courses.append(wall_panel(e, 0.0, e.length, s.z1 - 0.2, s.z1 + 0.2, 0.14))
        if pier_color is not None and e.length > 2 * pier_width + 1.0:
            piers += [_fin(e, pier_width / 2, st[0].z0, st[-1].z1, pier_depth, pier_width),
                      _fin(e, e.length - pier_width / 2, st[0].z0, st[-1].z1, pier_depth, pier_width)]
    if corner_glass_color is not None:
        for e in short:
            if e.length > 1.6:
                glass += [wall_panel(e, 0.5, e.length - 0.5, s.z0 + 0.4, s.z1 - 0.5, 0.08) for s in st if s.height > 1.2]
    _add(b, f"{name}_windows", wins, window_color, "window")
    _add(b, f"{name}_corner_glass", glass, corner_glass_color, "glass")
    _add(b, f"{name}_piers", piers, pier_color, "structure")
    _add(b, f"{name}_courses", courses, course_color, "ornament")
    return main


def add_bookend_walls(b, zone_name, wall_color=_TRIM, glass_color=_GLASS, wrap=2.5, depth=0.5, slot_width=4.5,
                      joint_every=4, joint_color=_STEEL, first_storey=0, last_storey=None, name=None):
    """Solid 'bookend' end walls of a slab block: each end face is clad `depth` m proud, the cladding
    wraps `wrap` m round the corners onto the long faces, a vertical glass slot `slot_width` wide
    splits the end and a dark joint scores it every `joint_every` storeys. Use with
    add_curtain_wall(faces="long", margin=wrap) on the long faces.
    Parts: <zone>_end_wall, <zone>_end_slot, <zone>_end_joints. Cost: about 100 triangles."""
    z = b.zone(zone_name)
    st = _storeys(z, first_storey, last_storey)
    ends = [e for e in _faces(z, "ends", 2.0)]
    sides = [e for e in _faces(z, "long", 2.0)]
    if not st or not ends:
        return None
    name = name or zone_name
    z0, z1 = st[0].z0, st[-1].z1
    walls, slots, joints = [], [], []
    for e in sides:
        w = min(wrap, e.length * 0.2)
        walls += [wall_slab(e, 0.0, w, z0, z1, depth), wall_slab(e, e.length - w, e.length, z0, z1, depth)]
    for e in ends:
        walls.append(wall_slab(e, -depth, e.length + depth, z0, z1, depth))
        sw = min(slot_width, e.length * 0.4)
        if sw > 0.4 and z1 - z0 > 2.0:
            slots.append(wall_panel(e, (e.length - sw) / 2, (e.length + sw) / 2, z0 + 0.6, z1 - 0.6, depth + 0.06))
        if joint_every and joint_color is not None:
            for s in st[int(joint_every) - 1:-1:int(joint_every)]:
                for u0, u1 in ((-depth, (e.length - sw) / 2), ((e.length + sw) / 2, e.length + depth)):
                    joints.append(wall_panel(e, u0, u1, s.z1 - 0.2, s.z1 + 0.2, depth + 0.05))
    _add(b, f"{name}_end_wall", walls, wall_color, "wall")
    _add(b, f"{name}_end_slot", slots, glass_color, "glass")
    _add(b, f"{name}_end_joints", joints, joint_color, "wall")
    return ends


def add_corner_piers(b, zone_name, color=_METAL, width=0.6, proud=0.4, inset=0.0, first_storey=0, rise=0.0,
                     clad_under=0.0, glass_color=None, strip=2.4, min_wall=1.0, name=None):
    """Vertical strips at the corners of a zone, full height. inset=0: a strip wrapped round every
    corner (corner rails / ribs). inset>0: a pair of pilasters on each long wall, `inset` m in from
    its ends (frames a central shaft). `clad_under` > 0 instead clads every wall shorter than that
    whole, as a solid corner pylon with one vertical window strip (`glass_color`, `strip` wide).
    `rise` carries the piers above the roof.
    Parts: <name> (, <name>_glass); name defaults to "<zone>_corner_piers". Cost: 8 to 12 triangles per strip."""
    z = b.zone(zone_name)
    st = _storeys(z, first_storey)
    z0 = st[0].z0 if st else z.base
    z1 = z.top + rise
    name = name or f"{zone_name}_corner_piers"
    solid, glass = [], []
    for e in _walls(z, min_wall):
        if clad_under > 0:
            if e.length < clad_under:
                solid.append(wall_slab(e, 0, e.length, z0, z1, proud))
                if glass_color is not None and e.length > strip + 2 and z.top - z0 > 3:
                    glass.append(wall_panel(e, e.length / 2 - strip / 2, e.length / 2 + strip / 2, z0 + 1.0, z.top - 1.0, proud + 0.05))
        elif inset > 0:
            if e.length > 2 * inset + 2 * width + 2:
                solid += [_fin(e, inset, z0, z1, proud, width), _fin(e, e.length - inset, z0, z1, proud, width)]
        elif e.length > 2.2 * width:
            solid += [wall_slab(e, 0.0, width, z0, z1, proud), wall_slab(e, e.length - width, e.length, z0, z1, proud)]
    part = _add(b, name, solid, color, "structure")
    _add(b, f"{name}_glass", glass, glass_color, "glass")
    return part


def add_belt_bands(b, zone_name, color=_METAL, every=0, height=0.8, proud=0.4, at_top=True, at_base=False,
                   first_storey=0, name=None):
    """Projecting bands round a zone: a cornice under its top edge (at_top), a plinth course at its
    foot (at_base) and a belt at every `every`-th floor line (0 = none). Each band follows the whole
    outline. Parts: <name>, default "<zone>_bands". Cost: about 12 triangles per belt on a rectangle, 32 for the cornice."""
    z = b.zone(zone_name)
    st = _storeys(z)
    name = name or f"{zone_name}_bands"
    height = min(height, max(z.height * 0.25, 0.1))
    outer = z.polygon.buffer(proud, join_style=2)
    lines = []
    if every and every > 0:
        lines += [st[i - 1].z1 - height / 2 for i in range(int(first_storey) + int(every), len(st), int(every))]
    if at_base:
        lines.append(z.base)
    ms = [extrude(outer, height, zl) for zl in lines]
    if at_top:                                        # a ring, so the roof keeps its own colour
        ms.append(_ring_wall(outer, proud + 0.3, z.top - height, height + 0.03))
    return _add(b, name, ms, color, "ornament")


def add_special_floors(b, zone_name, color=_LOUVRE, every=0, at=(-3,), span=1, glazed=False, trim_color=None,
                       faces="all", margin=0.0, proud=0.14, name=None):
    """Floors that read differently from the rest: dark louvre bands of mechanical / refuge floors,
    or (glazed=True, span=2) the tall clear glazing of a sky lobby. `at` lists storey numbers
    (1-based; negative counts from the top), `every` adds every N-th storey; each band covers `span`
    storeys. A flat panel per wall, standing in front of the ordinary glazing; `trim_color` adds a
    thin trim line above and below. Parts: <name> (, <name>_trim); name defaults to "<zone>_louvres"
    or "<zone>_sky_glass".
    Cost: 2 triangles per wall per band (6 with trim)."""
    z = b.zone(zone_name)
    st = _storeys(z)
    n = len(st)
    picks = set()
    for a in (at or ()):
        i = int(a) - 1 if a > 0 else n + int(a)
        if 0 <= i < n:
            picks.add(i)
    if every and every > 0:
        picks |= set(range(int(every) - 1, n - 1, int(every)))
    edges = _faces(z, faces, 0.5)
    name = name or (f"{zone_name}_sky_glass" if glazed else f"{zone_name}_louvres")
    panels, trims = [], []
    for i in sorted(picks):
        j = min(i + max(int(span), 1), n) - 1
        z0, z1 = st[i].z0 + 0.2, st[j].z1 - 0.2
        if z1 - z0 < 0.5:
            continue
        for e in edges:
            m = margin if e.length > 2 * margin + 1 else 0.0
            panels.append(wall_panel(e, m, e.length - m, z0, z1, proud))
            if trim_color is not None:
                trims += [wall_panel(e, m, e.length - m, z0 - 0.2, z0 + 0.1, proud + 0.06),
                          wall_panel(e, m, e.length - m, z1 - 0.1, z1 + 0.2, proud + 0.06)]
    part = _add(b, name, panels, color, "glass" if glazed else "equipment")
    _add(b, f"{name}_trim", trims, trim_color, "ornament")
    return part


def add_lobby_base(b, zone_name, glass_color=_GLASS_DARK, stone_color=_STONE_DARK, storeys=1, bay=4.2, pier_width=0.9,
                   pier_depth=0.0, fascia=0.9, proud=0.0, min_wall=4.0, name=None):
    """Street-level base over the lowest `storeys` floors: tall glass bays about every `bay` m with
    solid piers between them (one at each corner) under a fascia. `proud` > 0 first wraps the foot in
    a stone plinth that far outside the wall (hides the tower facade behind it); `pier_depth` > 0
    makes the piers project and adds a stone fascia and a transom at each floor line. Walls shorter
    than `min_wall` stay solid. Serves as office lobby and as shopfront.
    Parts: <name>_glass (, <name>_wall, <name>_piers, <name>_fascia); name defaults to "<zone>_base".
    Cost: 2 triangles per bay (about 60 round a 36 x 22 m block), +8 per projecting pier."""
    z = b.zone(zone_name)
    st = _storeys(z)
    k = min(max(int(storeys), 1), len(st))
    z0, z1 = st[0].z0, st[k - 1].z1
    name = name or f"{zone_name}_base"
    poly = z.polygon
    if proud > 0:
        poly = z.polygon.buffer(proud, join_style=2)
        b.add(f"{name}_wall", extrude(poly, z1 - z0, z0), stone_color, "wall")
    fascia = min(fascia, (z1 - z0) * 0.3)
    stone = pier_depth > 0 or proud > 0
    panes, piers, bands = [], [], []
    for e in _walls(z, 1.0, 0.05, poly):
        if fascia > 0 and stone:
            bands.append(wall_panel(e, 0.0, e.length, z1 - fascia, z1, max(pier_depth, 0.0) + 0.06))
        if e.length < min_wall:
            if pier_depth > 0:                        # a short wall between two piers reads as one solid pier
                bands.append(wall_panel(e, 0.0, e.length, z0, z1 - fascia, pier_depth * 0.6))
            continue
        n = max(int(round(e.length / max(bay, 1.0))), 1)
        pitch = e.length / n
        pw = min(pier_width, pitch * 0.4)
        for i in range(n):
            panes.append(wall_panel(e, i * pitch + pw / 2, (i + 1) * pitch - pw / 2, z0 + 0.4, z1 - fascia - 0.1, 0.1))
        if pier_depth > 0:
            piers += [_fin(e, i * pitch, z0, z1 - fascia, pier_depth, pw) for i in range(n + 1)]
            bands += [wall_panel(e, 0.0, e.length, s.z0 - 0.15, s.z0 + 0.15, pier_depth * 0.5) for s in st[1:k]]
    part = _add(b, f"{name}_glass", panes, glass_color, "glass")
    _add(b, f"{name}_piers", piers, stone_color, "column")
    _add(b, f"{name}_fascia", bands, stone_color, "wall")
    return part


def add_podium_facade(b, zone_name, glass_color=_GLASS_DARK, pier_color=_STONE_DARK, band_color=None, shop_storeys=1,
                      bay=6.0, pier_width=1.2, pier_depth=0.35, sill=1.1, head=0.9, window_color=None, parapet=1.2,
                      parapet_color=_STONE, roof_color=None, name=None):
    """Retail podium on a zone: shopfront bays between piers on the lowest `shop_storeys` floors
    (see add_lobby_base), a ribbon window per upper storey per wall (`window_color`, default the
    shopfront glass), a projecting band at each upper floor line when `band_color` is given, a
    parapet of `parapet` m round the roof (0 = none) and a roof finish when `roof_color` is given.
    Parts: <zone>_glass (shopfront), <zone>_piers, <zone>_fascia, <zone>_bands (upper ribbons),
    <zone>_floor_bands, <zone>_parapet, <zone>_roof. Cost: about 250 triangles on a 6-storey block."""
    z = b.zone(zone_name)
    st = _storeys(z)
    name = name or zone_name
    k = min(max(int(shop_storeys), 1), len(st))
    add_lobby_base(b, zone_name, glass_color, pier_color, k, bay, pier_width, pier_depth, name=name)
    upper = st[k:]
    walls = _walls(z, 3.0)
    panes, bands = [], []
    for e in walls:
        m = min(1.2, e.length * 0.1)
        for i, s in enumerate(upper):
            if s.height - sill - head > 0.3:
                panes.append(wall_panel(e, m, e.length - m, s.z0 + sill, s.z1 - head, 0.08))
            if band_color is not None and i < len(upper) - 1:
                bands.append(wall_panel(e, 0.0, e.length, s.z1 - 0.18, s.z1 + 0.18, 0.2))
    _add(b, f"{name}_bands", panes, window_color if window_color is not None else glass_color, "glass")
    _add(b, f"{name}_floor_bands", bands, band_color, "wall")
    if parapet and parapet > 0:
        b.add(f"{name}_parapet", _ring_wall(z.polygon, 0.4, z.top, parapet), parapet_color, "wall")
    if roof_color is not None:
        b.add(f"{name}_roof", extrude(_inset(z.polygon, 0.5), 0.15, z.top), roof_color, "roof")
    return walls


def add_atrium_front(b, zone_name, facing=None, position=0.5, width_ratio=0.35, storeys=None, glass_color=_GLASS_PALE,
                     frame_color=_METAL, bay=3.0, transoms=3, depth=0.6, name=None):
    """Glazed atrium front standing proud of a wall: one tall glass plane in a frame, with a mullion
    every `bay` m and `transoms` horizontal bars. It spans the lowest `storeys` floors (None = the
    whole zone, less a strip at the top), `width_ratio` of the chosen wall, centred at `position`.
    Parts: <name>_glass, <name>_frame (name defaults to "<zone>_atrium"). Cost: about 150 triangles."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    st = _storeys(z)
    z0 = z.base + 0.4
    z1 = st[min(int(storeys), len(st)) - 1].z1 - 0.4 if storeys else z.top - min(2.0, 0.15 * z.height)
    u0, u1 = _span(e, position, ratio=width_ratio, margin=0.6)
    name = name or f"{zone_name}_atrium"
    j = min(0.4, (u1 - u0) * 0.1)
    b.add(f"{name}_glass", wall_panel(e, u0, u1, z0, z1, depth + 0.05), glass_color, "glass")
    fr = [wall_slab(e, u0 - j, u0, z.base, z1 + j, depth + 0.1), wall_slab(e, u1, u1 + j, z.base, z1 + j, depth + 0.1),
          wall_slab(e, u0 - j, u1 + j, z1, z1 + j, depth + 0.1)]
    n = max(int(round((u1 - u0) / bay)), 1)
    for k in range(1, n):
        u = u0 + k * (u1 - u0) / n
        fr.append(_fin(e, u, z0, z1, depth + 0.12, 0.16))
    for k in range(1, int(transoms) + 1):
        zz = z0 + k * (z1 - z0) / (int(transoms) + 1)
        fr.append(wall_panel(e, u0, u1, zz - 0.08, zz + 0.08, depth + 0.13))
    b.add(f"{name}_frame", merge(fr), frame_color, "structure")
    return e


def add_media_screen(b, zone_name, facing=None, position=0.5, width_ratio=0.4, first_storey=1, last_storey=None,
                     frame_color=_DARK, screen_color=_SCREEN, depth=0.5, border=0.4, name=None):
    """Large LED media wall hung on a facade: a framed box with a dark screen face, `width_ratio` of
    the chosen wall wide, covering storeys first_storey..last_storey of the zone.
    Parts: <name> (the screen), <name>_frame; name defaults to "<zone>_screen". Cost: 14 triangles."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    st = _storeys(z, first_storey, last_storey) or _storeys(z)[-1:]
    z0, z1 = st[0].z0 + 0.5, st[-1].z1 - 1.0
    if z1 - z0 < 1.5:
        z0, z1 = st[0].z0 + 0.2, st[-1].z1 - 0.3
    u0, u1 = _span(e, position, ratio=width_ratio, margin=0.5)
    border = min(border, (u1 - u0) * 0.1, (z1 - z0) * 0.15)
    name = name or f"{zone_name}_screen"
    b.add(f"{name}_frame", wall_slab(e, u0, u1, z0, z1, depth), frame_color, "structure")
    b.add(name, wall_panel(e, u0 + border, u1 - border, z0 + border, z1 - border, depth + 0.04), screen_color, "sign")
    return e


def _glyph(edge, u0, z0, g, k, seed, proud):
    """One pseudo-character of 2 to 4 horizontal and 1 to 3 vertical strokes in a g x g cell (flat quads)."""
    t = g * 0.13
    code = (k * 37 + seed * 11) % 17
    n_h, n_v = 2 + code % 3, 1 + (code // 3) % 3
    ms = []
    for i in range(n_h):
        zz = z0 + i * (g - t) / max(n_h - 1, 1)
        cut = g * 0.2 if (code + i) % 4 == 0 else 0.0
        ms.append(wall_panel(edge, u0 + cut, u0 + g - cut, zz, zz + t, proud))
    for j in range(n_v):
        uu = u0 + (g - t) * ((j + 0.5) / n_v if n_v > 1 else 0.5)
        lo = z0 if (code + j) % 3 else z0 + g * 0.4
        ms.append(wall_panel(edge, uu, uu + t, lo, z0 + g, proud))
    return ms


def add_sign_letters(b, zone_name, letters=8, height=2.0, facing=None, position=0.5, width_ratio=0.4, level=0.85,
                     vertical=False, strokes=False, color=_GOLD, depth=0.3, seed=7, name=None):
    """Raised sign letters on a wall: a row of `letters` characters `height` m tall spanning
    `width_ratio` of the wall, or (vertical=True) a column of them reading downward, as on a
    vertical shop sign or an inscription. Each character is a plain block, or with strokes=True a
    small set of horizontal and vertical strokes, different for each, so the sign reads as Chinese
    writing rather than as tiles. `level` is the height of the sign on the zone, 0 (foot) to 1 (top).
    Parts: <name>, default "<zone>_sign". Cost: 12 triangles per block letter, about 10 per stroke letter."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    n = max(int(letters), 1)
    name = name or f"{zone_name}_sign"
    cells = []                                        # (u0, z0, size) of each character cell
    if vertical:
        h = min(height, z.height * 0.8 / (n * 1.25))
        total = h * n * 1.25
        zc = min(max(z.base + level * z.height, z.base + total / 2 + 0.2), z.top - total / 2 - 0.2)
        u0, u1 = _span(e, position, width=h, margin=0.3)
        cells = [(u0, zc + total / 2 - k * h * 1.25 - h, min(h, u1 - u0)) for k in range(n)]
    else:
        u0, u1 = _span(e, position, ratio=width_ratio, margin=0.5)
        pitch = (u1 - u0) / n
        h = min(height, z.height * 0.3)
        zc = min(max(z.base + level * z.height, z.base + h / 2 + 0.2), z.top - h / 2 - 0.2)
        cells = [(u0 + k * pitch + pitch * 0.15, zc - h / 2, h) for k in range(n)]
        if not strokes:
            ms = [wall_slab(e, c[0], c[0] + pitch * 0.7, c[1], c[1] + h, depth) for c in cells]
            return b.add(name, merge(ms), color, "sign")
        cells = [(c[0] + max(pitch * 0.7 - h, 0.0) / 2, c[1], min(h, pitch * 0.7)) for c in cells]
    if strokes:
        ms = [m for k, (cu, cz, g) in enumerate(cells) for m in _glyph(e, cu, cz, g, k, int(seed), min(depth, 0.12))]
    else:
        ms = [wall_slab(e, cu, cu + g, cz, cz + g, depth) for cu, cz, g in cells]
    return b.add(name, merge(ms), color, "sign")
