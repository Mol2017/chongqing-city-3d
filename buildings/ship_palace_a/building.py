"""仿古宫殿式两江游船 — palace-style two-river night-cruise boat (金碧皇宫 / 朝天宫 kind).

Everything is modelled in the ship frame (x towards the bow, y to port, z up, origin at the
ship's centre, z = 0 the river surface) and turned to `site.heading_deg` in one place
(`make_placer`). No direction is hard-coded: sister ships reuse this file unchanged.
"""
import math

import numpy as np

from cityagent.sdk import *

# ---- palette ---------------------------------------------------------------
HULL_IVORY = hex_color("#e6e1d4")
HULL_BOTTOM = hex_color("#4a2f2c")
BOOT_RED = hex_color("#b3261e")
DECK_TEAK = hex_color("#8f6f4c")
WALL_RED = hex_color("#a3271f")
COLUMN_RED = hex_color("#b82a20")
TILE_GOLD = hex_color("#d2a02c")
RIDGE_GOLD = hex_color("#b8801e")
RAIL_GILT = hex_color("#e3c77a")
GLASS = hex_color("#3f4c55")
FRIEZE_TEAL = hex_color("#2f6f78")
DRAGON_GOLD = hex_color("#d8aa2e")
PHOENIX = hex_color("#d8642a")
LED_GOLD = hex_color("#ffd24a")
LED_WARM = hex_color("#ffc040")
LED_AMBER = hex_color("#ffb040")
LED_RED = hex_color("#ff5a2a")
LANTERN_RED = hex_color("#ff3020")
BOARD_RED = hex_color("#e0281c")

PARTS = {  # part name -> (colour, semantic); order is the order they are added
    "hull_bottom": (HULL_BOTTOM, "structure"),
    "hull_stripe": (BOOT_RED, "ornament"),
    "hull_topsides": (HULL_IVORY, "wall"),
    "hull_deck": (DECK_TEAK, "floor"),
    "hull_bulwark": (HULL_IVORY, "wall"),
    "gunwale_lights": (LED_WARM, "sign"),
    "tier_walls": (WALL_RED, "wall"),
    "tier_windows": (GLASS, "window"),
    "tier_columns": (COLUMN_RED, "column"),
    "tier_frieze": (FRIEZE_TEAL, "ornament"),
    "tier_eaves": (TILE_GOLD, "roof"),
    "deck_floors": (DECK_TEAK, "floor"),
    "deck_balustrades": (RAIL_GILT, "balcony"),
    "rail_lights": (LED_AMBER, "sign"),
    "eave_lights": (LED_GOLD, "sign"),
    "column_lights": (LED_RED, "sign"),
    "lanterns": (LANTERN_RED, "sign"),
    "pavilion_walls": (WALL_RED, "wall"),
    "pavilion_windows": (GLASS, "window"),
    "pavilion_columns": (COLUMN_RED, "column"),
    "pavilion_roofs": (TILE_GOLD, "roof"),
    "pavilion_ridges": (RIDGE_GOLD, "ornament"),
    "name_board": (BOARD_RED, "sign"),
    "name_glyphs": (LED_GOLD, "sign"),
    "bow_dragon": (DRAGON_GOLD, "ornament"),
    "bow_phoenix": (PHOENIX, "ornament"),
    "stern_flag": (BOOT_RED, "ornament"),
}


# ---- ship frame ------------------------------------------------------------

def ship_frame(spec):
    """(length, beam, heading_deg) of a ship spec. The bow points along heading_deg
    (counter-clockwise from east); the frame origin is the ship's centre."""
    s = spec["site"]
    return float(s["length_m"]), float(s["beam_m"]), float(s["heading_deg"])


def make_placer(b, heading_deg):
    """Return put(name, meshes, color, semantic): adds a part modelled in the ship frame
    (bow at +x, port at +y) after turning it to the ship's heading."""
    def put(name, meshes, color, semantic):
        m = merge(list(meshes)) if isinstance(meshes, (list, tuple)) else meshes
        return b.add(name, rotate_z(m, heading_deg), color, semantic)
    return put


def stash(bag, key, mesh):
    """Collect a mesh under a part name."""
    bag.setdefault(key, []).append(mesh)


def tri_mesh(tris):
    """Mesh from a list of triangles, each three xyz points."""
    v = np.asarray(tris, dtype=float).reshape(-1, 3)
    return mesh_from(v, np.arange(len(v)).reshape(-1, 3))


def quad_side(xa, xb, y, za, zb):
    """Vertical flat panel in a plane y = const (a window on a ship's side)."""
    return mesh_from([(xa, y, za), (xb, y, za), (xb, y, zb), (xa, y, zb)], [(0, 1, 2), (0, 2, 3)])


def quad_end(x, ya, yb, za, zb):
    """Vertical flat panel in a plane x = const (a window on a bow or stern face)."""
    return mesh_from([(x, ya, za), (x, yb, za), (x, yb, zb), (x, ya, zb)], [(0, 1, 2), (0, 2, 3)])


def shape_strip(path, width, height=None, closed=False):
    """Thin rectangular bar following a 3D polyline (LED outline, rail, rubbing strake).
    8 triangles per segment, no end caps."""
    P = np.asarray(path, dtype=float)
    if closed:
        P = np.vstack([P, P[:1]])
    height = width if height is None else height
    V, F = [], []
    for a, c in zip(P[:-1], P[1:]):
        d = c - a
        n = np.linalg.norm(d)
        if n < 1e-6:
            continue
        d = d / n
        side = np.cross(d, (0.0, 0.0, 1.0))
        if np.linalg.norm(side) < 1e-6:
            side = np.array([1.0, 0.0, 0.0])
        side = side / np.linalg.norm(side)
        up = np.cross(side, d)
        k = len(V)
        for p in (a, c):
            for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                V.append(p + side * sx * width / 2 + up * sz * height / 2)
        for j in range(4):
            j2 = (j + 1) % 4
            F += [(k + j, k + j2, k + 4 + j2), (k + j, k + 4 + j2, k + 4 + j)]
    return mesh_from(V, F)


# ---- hull ------------------------------------------------------------------

def shape_hull(length, beam, draught, freeboard, bow_len, stern_len, bow_rake, stern_rake,
               sheer_bow, sheer_stern, bow_fullness=0.75, flare=0.5, stern_width=0.84,
               bottom_width=0.72, stripe=0.35, n_bow=10, n_mid=3, n_stern=5):
    """River-ship hull in the ship frame (bow at +x, z = 0 the waterline).

    The plan is full-width amidships, tapers to a stem over `bow_len` (bow_fullness 1 = pointed
    parabola, 0.5 = blunt ellipse; `flare` makes the waterline finer than the deck) and narrows to
    `stern_width` of the beam over `stern_len`. The stem rakes forward by `bow_rake` from keel to
    deck, the transom aft by `stern_rake`. The deck sits `freeboard` above the water and rises by
    `sheer_bow` / `sheer_stern` at the ends. `stripe` is the height of the boot-top band.

    Returns ({'bottom', 'stripe', 'topsides', 'deck'} meshes, deck_line): deck_line is the port
    deck edge, (n, 3) points from stern to stem.
    """
    L, hb = float(length), beam / 2.0
    fb, fs = bow_len / L, stern_len / L
    ts = (list(np.linspace(0.0, fs, n_stern, endpoint=False)) + list(np.linspace(fs, 1 - fb, n_mid, endpoint=False))
          + list(1 - fb + fb * np.sin(np.linspace(0.0, math.pi / 2, n_bow))))
    zdb, zds = freeboard + sheer_bow, freeboard + sheer_stern

    def deck_z(t):
        a = max(0.0, (t - (1 - fb)) / fb)
        c = max(0.0, 1 - t / fs)
        return freeboard + sheer_bow * a * a + sheer_stern * c * c

    def half_breadth(t, depth):
        if t > 1 - fb:
            s = (t - (1 - fb)) / fb
            f = max(1 - s * s, 0.0) ** (bow_fullness * (1 + flare * depth))
        elif t < fs:
            s = 1 - t / fs
            f = 1 - (1 - stern_width) * s * s
        else:
            f = 1.0
        return hb * max(f, 0.012)

    levels = [(None, 1.0), (stripe, 0.997), (0.0, 0.99), (-0.55 * draught, 0.94), (-draught, bottom_width)]
    rings = []
    for t in ts:
        side = []
        for z, wf in levels:
            zz = deck_z(t) if z is None else z
            ze = None if z is None else z
            xb = L / 2 - (0.0 if ze is None else bow_rake * (zdb - ze) / (zdb + draught))
            xs = -L / 2 + (0.0 if ze is None else stern_rake * (zds - ze) / (zds + draught))
            depth = (freeboard - min(zz, freeboard)) / (freeboard + draught)
            side.append((xs + t * (xb - xs), half_breadth(t, depth) * wf, zz))
        rings.append(np.array(side + [(x, -y, z) for x, y, z in reversed(side)]))
    n = len(levels) * 2
    band = ["topsides", "stripe"] + ["bottom"] * (n - 5) + ["stripe", "topsides", "deck"]
    tris = {"bottom": [], "stripe": [], "topsides": [], "deck": []}
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for j in range(n):
            j2 = (j + 1) % n
            tris[band[j]] += [(r0[j], r1[j], r1[j2]), (r0[j], r1[j2], r0[j2])]
    for r in (rings[0], rings[-1]):          # transom and stem caps
        c = r.mean(axis=0)
        for j in range(n):
            j2 = (j + 1) % n
            tris["topsides" if band[j] == "deck" else band[j]].append((c, r[j], r[j2]))
    return {k: tri_mesh(v) for k, v in tris.items()}, np.array([r[0] for r in rings])


def shape_bulwark(deck_line, height, x_min=None, x_max=None, across_stern=False):
    """Solid rail standing on the deck edge on both sides, between x_min and x_max of the ship
    frame; `across_stern` closes it along the transom."""
    pts = [p for p in deck_line if (x_min is None or p[0] >= x_min) and (x_max is None or p[0] <= x_max)]
    up = np.array([0.0, 0.0, height])
    tris = []
    for sgn in (1.0, -1.0):
        m = np.array([1.0, sgn, 1.0])
        for a, c in zip(pts[:-1], pts[1:]):
            a, c = a * m, c * m
            tris += [(a, c, c + up), (a, c + up, a + up)]
    if across_stern and pts:
        a, c = pts[0], pts[0] * np.array([1.0, -1.0, 1.0])
        tris += [(a, c, c + up), (a, c + up, a + up)]
    return tri_mesh(tris)


def shape_railing(path, height, post_spacing=1.6, post=0.1, rail=0.08, closed=False):
    """Open railing standing on a 3D polyline (deck edge): square posts about every
    `post_spacing`, a mid rail and a top rail. Returns (posts_and_mid_rail, top_rail) so the top
    rail can be a separate (lit) part."""
    P = np.asarray(path, dtype=float)
    if closed:
        P = np.vstack([P, P[:1]])
    posts = []
    for a, c in zip(P[:-1], P[1:]):
        d = float(np.linalg.norm(c - a))
        n = max(1, int(round(d / post_spacing)))
        for k in range(n):
            q = a + (c - a) * k / n
            posts.append(box(post, post, height, center=(q[0], q[1], q[2] + height / 2)))
    q = P[-1]
    posts.append(box(post, post, height, center=(q[0], q[1], q[2] + height / 2)))
    posts.append(shape_strip(P + [0, 0, height * 0.5], rail))
    return merge(posts), shape_strip(P + [0, 0, height], rail * 1.4)


# ---- Chinese roofs ---------------------------------------------------------

def eave_ring(x0, x1, hw, fracs=None, upturn_len=2.5, n_curve=3):
    """Points round the rectangle x0..x1 by ±hw (counter-clockwise from the stern-starboard
    corner), denser within `upturn_len` of each corner. Returns (xy, closeness, fracs):
    closeness is 1 at a corner and 0 beyond upturn_len; pass `fracs` back in to lay matching
    points on another rectangle."""
    corners = [(x0, -hw), (x1, -hw), (x1, hw), (x0, hw)]
    pts, close, out = [], [], []
    for i in range(4):
        a, c = np.array(corners[i], float), np.array(corners[(i + 1) % 4], float)
        side = max(float(np.linalg.norm(c - a)), 1e-6)
        if fracs is None:
            ul = min(upturn_len, side * 0.45)
            fr = [k / n_curve * ul / side for k in range(n_curve + 1)] + [1 - k / n_curve * ul / side for k in range(n_curve, 0, -1)]
        else:
            fr = fracs[i]
            ul = min(upturn_len, side * 0.45)
        out.append(fr)
        for f in fr:
            pts.append(a + (c - a) * f)
            close.append(max(0.0, 1 - min(f, 1 - f) * side / ul))
    return np.array(pts), np.array(close), out


def shape_eave_roof(outer, inner, z, rise, upturn, upturn_len=2.5, curve=1.7, rings=4, cap=True):
    """Concave Chinese roof surface with upturned corners (翘角).

    outer = (x0, x1, half_width) of the eave edge, inner = (x0, x1, half_width) of the rectangle
    the roof rises to, `rise` above the eave height `z`. A thin inner rectangle gives a hip roof
    with a ridge (庑殿), a tiny square a pyramidal roof (攒尖), the wall rectangle a skirt eave
    (腰檐, use cap=False). Corners are lifted by `upturn` over `upturn_len` along each eave.
    Returns (mesh, grid): grid[k] is ring k as (n, 3) points, grid[0] the eave edge."""
    po, close, fr = eave_ring(*outer, upturn_len=upturn_len)
    pi, _, _ = eave_ring(*inner, fracs=fr, upturn_len=upturn_len)
    grid = []
    for k in range(rings + 1):
        s = k / rings
        xy = po + (pi - po) * s
        zz = z + rise * s ** curve + upturn * close ** 2 * (1 - s) ** 2
        grid.append(np.column_stack([xy, zz]))
    n = len(po)
    tris = []
    for g0, g1 in zip(grid[:-1], grid[1:]):
        for j in range(n):
            j2 = (j + 1) % n
            tris += [(g0[j], g0[j2], g1[j2]), (g0[j], g1[j2], g1[j])]
    if cap:
        top = grid[-1]
        c = top.mean(axis=0)
        for j in range(n):
            tris.append((c, top[j], top[(j + 1) % n]))
    return tri_mesh(tris), grid


def roof_light_lines(grid, hips=True):
    """Light-line paths of a roof made by shape_eave_roof: the closed eave edge and, if `hips`,
    the four hip ridges from the corners up."""
    n = len(grid[0])
    paths = [np.vstack([grid[0], grid[0][:1]])]
    if hips:
        for c in range(4):
            paths.append(np.array([g[c * n // 4] for g in grid]))
    return paths


def shape_lantern(radius, height):
    """Round paper lantern, top at z = 0 (hangs below its origin). 20 triangles."""
    return scale(sphere(radius, center=(0, 0, 0), subdivisions=0), 1.0, 1.0, height / (2 * radius), about=(0, 0, 0)).apply_translation((0, 0, -height / 2))


def shape_name_board(width, height, n_chars, thickness=0.08):
    """Plaque (匾额) in the xz plane facing -y, centred on the origin: returns (board, glyphs);
    the glyphs are `n_chars` square tiles standing in for the characters."""
    board = box(width, thickness, height)
    g = height * 0.6
    pitch = width / (n_chars + 0.6)
    glyphs = [box(g, thickness, g, center=((k - (n_chars - 1) / 2) * pitch, -thickness * 0.6, 0)) for k in range(n_chars)]
    return board, merge(glyphs)


# ---- palace tiers and pavilions ---------------------------------------------

def add_palace_tier(bag, x0, x1, hw, z0, z1, bay=3.0, col_out=0.6, col_r=0.2, overhang=1.5, eave_drop=0.55,
                    upturn=0.55, sill=0.6, rail_h=0.9, bridge_front=False):
    """One storey of a palace hall on a deck, in the ship frame: wall box x0..x1 by ±hw from z0
    to z1, a ring of columns `col_out` outside the wall at about `bay` spacing, one window per
    bay, a tiled skirt eave round the wall head (edge `eave_drop` below z1, reaching `overhang`
    out, corners lifted by `upturn`), lanterns under the eave, light strips on eave and columns,
    and a balustrade round the roof, which is the gallery deck of the tier above.
    `bridge_front` glazes the bow face as a wheelhouse."""
    stash(bag, "tier_walls", box(x1 - x0, 2 * hw, z1 - z0, center=((x0 + x1) / 2, 0, (z0 + z1) / 2)))
    stash(bag, "deck_floors", box(x1 - x0 - 0.1, 2 * hw - 0.1, 0.08, center=((x0 + x1) / 2, 0, z1 + 0.04)))
    # skirt eave
    ze = z1 - eave_drop
    roof, grid = shape_eave_roof((x0 - overhang, x1 + overhang, hw + overhang), (x0, x1, hw), ze, eave_drop + 0.05, upturn, cap=False)
    stash(bag, "tier_eaves", roof)
    stash(bag, "eave_lights", shape_strip(roof_light_lines(grid, hips=False)[0], 0.24))
    # column ring
    cx0, cx1, chw = x0 - col_out, x1 + col_out, hw + col_out
    n = max(2, int(round((cx1 - cx0) / bay)))
    step = (cx1 - cx0) / n
    col_top = z1 - 0.8 * eave_drop
    fz = col_top - 0.3     # painted architrave (额枋) tying the column heads together
    for sgn in (1, -1):
        stash(bag, "tier_frieze", box(cx1 - cx0, 0.14, 0.42, center=((cx0 + cx1) / 2, sgn * chw, fz)))
        stash(bag, "tier_frieze", box(0.14, 2 * chw, 0.42, center=(cx0 if sgn < 0 else cx1, 0, fz)))
    win_z0, win_z1 = z0 + sill, fz - 0.3
    lant_z = ze - 0.02
    for k in range(n + 1):
        x = cx0 + k * step
        for sgn in (1, -1):
            stash(bag, "tier_columns", cylinder(col_r, col_top - z0, sections=6, base=(x, sgn * chw, z0)))
            stash(bag, "column_lights", box(0.13, 0.13, col_top - z0 - 0.3, center=(x, sgn * (chw + col_r + 0.02), (z0 + col_top) / 2)))
        if k < n:
            xa, xb = max(x + 0.45, x0 + 0.25), min(x + step - 0.45, x1 - 0.25)
            for sgn in (1, -1):
                if xb - xa > 0.5:
                    stash(bag, "tier_windows", quad_side(xa, xb, sgn * (hw + 0.05), win_z0, win_z1))
                stash(bag, "lanterns", translate(shape_lantern(0.36, 0.8), x + step / 2, sgn * (chw + 0.45), lant_z))
    ne = max(2, int(round(2 * chw / bay)))
    estep = 2 * chw / ne
    for x, sgn in ((cx0, -1), (cx1, 1)):
        xw = (x0 if sgn < 0 else x1) + sgn * 0.05
        for j in range(ne + 1):
            y = -chw + j * estep
            if 0 < j < ne:
                stash(bag, "tier_columns", cylinder(col_r, col_top - z0, sections=6, base=(x, y, z0)))
                stash(bag, "column_lights", box(0.13, 0.13, col_top - z0 - 0.3, center=(x + sgn * (col_r + 0.02), y, (z0 + col_top) / 2)))
            if j < ne and not (bridge_front and sgn > 0):
                ya, yb = max(y + 0.45, -hw + 0.25), min(y + estep - 0.45, hw - 0.25)
                stash(bag, "tier_windows", quad_end(xw, ya, yb, win_z0, win_z1))
                stash(bag, "lanterns", translate(shape_lantern(0.36, 0.8), x + sgn * 0.45, y + estep / 2, lant_z))
        if bridge_front and sgn > 0:
            stash(bag, "tier_windows", quad_end(xw, -hw + 0.3, hw - 0.3, z0 + 1.0, win_z1))
    # balustrade round the roof deck
    r0, r1, rhw = x0 + 0.15, x1 - 0.15, hw - 0.15
    ring = [(r0, -rhw), (r1, -rhw), (r1, rhw), (r0, rhw)]
    posts, top = shape_railing([(x, y, z1) for x, y in ring], rail_h, closed=True)
    stash(bag, "deck_balustrades", posts)
    stash(bag, "rail_lights", top)


def add_pavilion(bag, cx, half_len, half_w, z0, body_h, overhang=1.2, rise=2.3, upturn=0.7, col_r=0.18,
                 upper=None, col_bay=2.6, board_chars=0):
    """Pavilion on a deck, centred at x = cx of the ship frame: a ring of columns on the
    rectangle ±half_len by ±half_w, a red body 0.5 m inside it, `body_h` high, and a tiled roof
    with upturned corners rising `rise`: a hip roof with a ridge when the plan is oblong, a
    pyramidal roof with a ball finial when it is square. `upper=(shrink, height)` makes it a
    double-eave hall (重檐): a skirt eave, then an upper body smaller by `shrink` and `height`
    tall under the main roof. `board_chars` > 0 hangs a name plaque on both long sides.
    Returns the z of the highest point."""
    x0, x1 = cx - half_len, cx + half_len
    stash(bag, "pavilion_walls", box(2 * half_len - 1.0, 2 * half_w - 1.0, body_h, center=(cx, 0, z0 + body_h / 2)))
    nl = max(1, int(round(2 * half_len / col_bay)))
    nw = max(1, int(round(2 * half_w / col_bay)))
    for k in range(nl + 1):
        x = x0 + k * 2 * half_len / nl
        for sgn in (1, -1):
            stash(bag, "pavilion_columns", cylinder(col_r, body_h - 0.25, sections=6, base=(x, sgn * half_w, z0)))
        if k < nl:
            xa, xb = x + 0.75, x + 2 * half_len / nl - 0.75
            if xb - xa > 0.4:
                for sgn in (1, -1):
                    stash(bag, "pavilion_windows", quad_side(xa, xb, sgn * (half_w - 0.45), z0 + 0.5, z0 + body_h - 0.6))
    for j in range(nw + 1):
        y = -half_w + j * 2 * half_w / nw
        if 0 < j < nw:
            for x in (x0, x1):
                stash(bag, "pavilion_columns", cylinder(col_r, body_h - 0.25, sections=6, base=(x, y, z0)))
        if j < nw:
            ya, yb = y + 0.75, y + 2 * half_w / nw - 0.75
            if yb - ya > 0.4:
                for x in (x0 + 0.45, x1 - 0.45):
                    stash(bag, "pavilion_windows", quad_end(x, ya, yb, z0 + 0.5, z0 + body_h - 0.6))
    ze = z0 + body_h - 0.4
    ul = min(2.2, half_w)
    if upper is not None:
        shrink, upper_h = upper
        ux0, ux1, uhw = x0 + shrink, x1 - shrink, half_w - shrink * 0.75
        skirt, grid = shape_eave_roof((x0 - overhang, x1 + overhang, half_w + overhang), (ux0, ux1, uhw), ze, 1.0, upturn, upturn_len=ul, cap=False)
        stash(bag, "pavilion_roofs", skirt)
        for p in roof_light_lines(grid):
            stash(bag, "eave_lights", shape_strip(p, 0.22))
        zu = ze + 0.6
        stash(bag, "pavilion_walls", box(ux1 - ux0, 2 * uhw, upper_h, center=(cx, 0, zu + upper_h / 2)))
        for sgn in (1, -1):
            stash(bag, "pavilion_windows", quad_side(ux0 + 0.4, ux1 - 0.4, sgn * (uhw + 0.05), zu + 0.75, zu + upper_h - 0.55))
        if board_chars:
            bw, bh = min(0.5 * (ux1 - ux0), 1.1 * board_chars), 0.9
            for sgn in (1, -1):
                board, glyphs = shape_name_board(bw, bh, board_chars)
                if sgn > 0:
                    board, glyphs = rotate_z(board, 180), rotate_z(glyphs, 180)
                zb = zu + upper_h - 0.25
                stash(bag, "name_board", translate(rotate(board, -sgn * 18, (1, 0, 0)), cx, sgn * (uhw + 0.45), zb))
                stash(bag, "name_glyphs", translate(rotate(glyphs, -sgn * 18, (1, 0, 0)), cx, sgn * (uhw + 0.45), zb))
        x0, x1, half_w, ze = ux0, ux1, uhw, zu + upper_h - 0.4
        half_len = (x1 - x0) / 2
    oblong = half_len > half_w + 0.6
    inner = (cx - (half_len - half_w) * 0.95, cx + (half_len - half_w) * 0.95, 0.14) if oblong else (cx - 0.12, cx + 0.12, 0.12)
    roof, grid = shape_eave_roof((x0 - overhang, x1 + overhang, half_w + overhang), inner, ze, rise, upturn, upturn_len=ul)
    stash(bag, "pavilion_roofs", roof)
    for p in roof_light_lines(grid):
        stash(bag, "eave_lights", shape_strip(p, 0.22))
    zt = ze + rise
    if oblong:
        rl = inner[1] - inner[0]
        stash(bag, "pavilion_ridges", box(rl + 0.5, 0.32, 0.4, center=(cx, 0, zt + 0.15)))
        for sgn in (1, -1):   # ridge-end ornaments (鸱吻)
            stash(bag, "pavilion_ridges", box(0.4, 0.34, 0.8, center=(cx + sgn * (rl / 2 + 0.2), 0, zt + 0.45)))
        stash(bag, "eave_lights", shape_strip([(inner[0] - 0.2, 0, zt + 0.42), (inner[1] + 0.2, 0, zt + 0.42)], 0.14))
        return zt + 0.85
    stash(bag, "pavilion_ridges", cylinder(0.14, 0.5, sections=6, base=(cx, 0, zt - 0.1)))
    stash(bag, "pavilion_ridges", sphere(0.3, center=(cx, 0, zt + 0.55), subdivisions=1))
    stash(bag, "pavilion_ridges", cone(0.1, 0.5, sections=6, base=(cx, 0, zt + 0.8)))
    return zt + 1.3


def shape_figurehead(height, reach, neck_r, head_len, tail=False):
    """Prow figure (dragon; with `tail` a phoenix with swept tail plumes) in the ship frame:
    foot at the origin, S-curved neck rising `height` and reaching `reach` forward (+x), boxy
    head with snout and two swept horns."""
    neck = [(0, 0, 0), (-0.12 * reach, 0, 0.30 * height), (0.02 * reach, 0, 0.58 * height),
            (0.38 * reach, 0, 0.82 * height), (0.72 * reach, 0, 0.90 * height)]
    hx, hz, hl = 0.72 * reach, 0.90 * height, head_len
    ms = [tube(neck, neck_r, sections=6),
          box(hl * 0.8, hl * 0.42, hl * 0.42, center=(hx + hl * 0.3, 0, hz)),
          box(hl * 0.45, hl * 0.3, hl * 0.22, center=(hx + hl * 0.8, 0, hz - hl * 0.08))]
    for sgn in (1, -1):
        ms.append(beam((hx, sgn * 0.12 * hl, hz + 0.15 * hl), (hx - 0.6 * hl, sgn * 0.28 * hl, hz + 0.7 * hl), 0.09 * hl))
    for (ax, _, az), (bx, _, bz) in zip(neck[1:-1], neck[2:]):     # mane plates along the back of the neck
        ms.append(box(0.5 * neck_r, 0.12, 2.2 * neck_r, center=((ax + bx) / 2 - 1.3 * neck_r, 0, (az + bz) / 2 + 0.6 * neck_r)))
    if tail:
        for sgn in (-1, 0, 1):
            ms.append(tube([(-0.1 * reach, 0, 0.2 * height), (-0.6 * reach, sgn * 0.25 * reach, 0.55 * height),
                            (-1.1 * reach, sgn * 0.5 * reach, 0.5 * height)], neck_r * 0.45, sections=5))
    return merge(ms)


# ---- the ship ----------------------------------------------------------------

def build_building(spec):
    b = Building(spec)
    L, B, heading = ship_frame(spec)
    put = make_placer(b, heading)
    hb = B / 2
    decks = [s.z1 for s in b.zone("hull").storeys]            # floors of decks 2, 3, 4 and the top line
    freeboard, draught = 1.0, 1.8
    bag = {}

    hull, deck_line = shape_hull(L, B, draught, freeboard, bow_len=0.25 * L, stern_len=0.12 * L,
                                 bow_rake=0.05 * L, stern_rake=0.024 * L, sheer_bow=1.5, sheer_stern=0.3,
                                 bow_fullness=0.75, flare=0.5, stern_width=0.84)
    # three hall tiers, each set back from the one below: (stern x / L, bow x / L, half width / half beam)
    tiers = [(-0.43, 0.30, 0.80), (-0.39, 0.235, 0.65), (-0.325, 0.15, 0.525)]
    for k in ("bottom", "stripe", "topsides", "deck"):
        stash(bag, "hull_" + k, hull[k])
    stash(bag, "hull_bulwark", shape_bulwark(deck_line, 0.75, x_min=0.33 * L))
    aft = np.array([p for p in deck_line if p[0] <= tiers[0][0] * L + 1.0]) * [1, 0.98, 1]
    posts, top = shape_railing(np.vstack([aft[::-1], aft * [1, -1, 1]]), 0.9)
    stash(bag, "deck_balustrades", posts)
    stash(bag, "rail_lights", top)
    for sgn in (1.0, -1.0):
        stash(bag, "gunwale_lights", shape_strip(deck_line * [1, sgn, 1] + [0, sgn * 0.08, -0.14], 0.22))

    z0 = freeboard
    for i, (fx0, fx1, fw) in enumerate(tiers):
        add_palace_tier(bag, fx0 * L, fx1 * L, fw * hb, z0, decks[i], bay=3.0, overhang=1.5 - 0.05 * i,
                        eave_drop=0.5 if i == 0 else 0.75, upturn=0.7, sill=0.4 if i == 0 else 0.6, bridge_front=(i == 2))
        z0 = decks[i]

    # top deck: double-eave main hall between two square kiosks
    zt = decks[2]
    body_h = (decks[3] - zt) - 0.8
    tops = [add_pavilion(bag, -0.257 * L, 0.28 * hb, 0.28 * hb, zt, body_h, overhang=1.1, rise=2.3, upturn=0.6),
            add_pavilion(bag, -0.092 * L, 0.073 * L, 0.375 * hb, zt, body_h, overhang=1.25, rise=2.2, upturn=0.7,
                         upper=(1.3, 1.9), board_chars=4),
            add_pavilion(bag, 0.076 * L, 0.28 * hb, 0.28 * hb, zt, body_h, overhang=1.1, rise=2.3, upturn=0.6)]

    # prow figures: dragon to port, phoenix to starboard
    fx = L / 2 - 0.075 * L
    stash(bag, "bow_dragon", translate(shape_figurehead(4.8, 3.0, 0.32, 1.6), fx, 0.15 * hb, freeboard))
    stash(bag, "bow_phoenix", translate(shape_figurehead(4.2, 2.6, 0.24, 1.25, tail=True), fx, -0.15 * hb, freeboard))

    # stern flag staff
    sx = -L / 2 + 0.02 * L
    stash(bag, "stern_flag", cylinder(0.06, 4.2, sections=6, base=(sx, 0, freeboard)))
    stash(bag, "stern_flag", box(1.5, 0.04, 0.95, center=(sx - 0.8, 0, freeboard + 3.6)))

    for name, (color, semantic) in PARTS.items():
        put(name, bag[name], color, semantic)
    b.top_declared = max(tops)
    return b


def run_tests(b):
    L, B, heading = ship_frame(b.spec)
    u = np.array([math.cos(math.radians(heading)), math.sin(math.radians(heading))])
    n = np.array([-u[1], u[0]])
    for name in PARTS:
        assert name in b.parts, f"missing part {name}"
    hull = np.vstack([b.parts[k].mesh.vertices for k in ("hull_bottom", "hull_stripe", "hull_topsides")])
    along, across = hull[:, :2] @ u, hull[:, :2] @ n
    fore, aft = np.abs(across[along > 0.42 * L]).max(), np.abs(across[along < -0.42 * L]).max()
    assert fore < 0.8 * aft, f"bow must be the narrow end at +heading (fore {fore:.1f} m, aft {aft:.1f} m)"
    assert along.max() > 0.49 * L and along.min() < -0.49 * L, "hull does not fill the length"
    assert np.abs(across).max() > 0.48 * B, "hull does not fill the beam"
    assert hull[along > 0.4 * L][:, 2].max() > hull[np.abs(along) < 0.2 * L][:, 2].max() + 0.5, "no sheer at the bow"
    lo, hi = b.bounds()
    assert -2.5 <= lo[2] <= -1.5, f"draught {-lo[2]:.2f} m out of range"
    for name in ("bow_dragon", "bow_phoenix"):
        assert (b.parts[name].mesh.centroid[:2] @ u) > 0.35 * L, f"{name} is not at the bow"
    assert (b.parts["stern_flag"].mesh.centroid[:2] @ u) < -0.4 * L, "flag is not at the stern"
    allv = np.vstack([p.mesh.vertices for p in b.parts.values()])
    assert np.abs(allv[:, :2] @ u).max() <= L / 2 + 0.3, "parts stick out of the envelope lengthwise"
    assert np.abs(allv[:, :2] @ n).max() <= B / 2 + 0.3, "parts stick out of the envelope sideways"
    signs = [p for p in b.parts.values() if p.semantic == "sign"]
    assert len(signs) >= 6, "night lighting parts missing"
    assert any(p.semantic == "window" for p in b.parts.values())
    assert abs(hi[2] - b.top_declared) < 0.3
    assert b.triangle_count() < 30000
