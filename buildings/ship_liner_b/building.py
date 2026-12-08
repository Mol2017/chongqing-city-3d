"""长江三峡豪华游轮 — Yangtze Three Gorges river cruise ship (世纪传奇 / 长江黄金 kind).

Everything is modelled in the ship frame (x towards the bow, y to port, z up, origin at the
ship's centre, z = 0 the river surface) and turned to `site.heading_deg` in one place
(`make_placer`). No direction is hard-coded: sister ships reuse this file unchanged.
"""
import math

import numpy as np

from cityagent.sdk import *

# ---- palette ---------------------------------------------------------------
WHITE = hex_color("#eceeed")
HULL_WHITE = hex_color("#e6e9e8")
SLAB_WHITE = hex_color("#dfe3e2")
CABIN_GLASS = hex_color("#34516a")
LOUNGE_GLASS = hex_color("#4a7592")
RAIL_GLASS = hex_color("#a9c6d2")
RAIL_GREY = hex_color("#c9cdcc")
ACCENT_BLUE = hex_color("#1c4f9a")
BOOT_BLUE = hex_color("#1c3f7a")
HULL_BOTTOM = hex_color("#5a2a26")
DECK_WOOD = hex_color("#9c8463")
SUN_DECK = hex_color("#7f9a8a")
LOUNGER = hex_color("#d8dde4")
MAST_GREY = hex_color("#b4b9ba")
LED_WARM = hex_color("#ffe6a8")
LED_BLUE = hex_color("#58b8ff")
NAME_RED = hex_color("#ff4636")
LOGO_GOLD = hex_color("#ffc83a")

PARTS = {  # part name -> (colour, semantic); order is the order they are added
    "hull_bottom": (HULL_BOTTOM, "structure"),
    "hull_stripe": (BOOT_BLUE, "ornament"),
    "hull_topsides": (HULL_WHITE, "wall"),
    "hull_deck": (DECK_WOOD, "floor"),
    "hull_bulwark": (HULL_WHITE, "wall"),
    "hull_line": (ACCENT_BLUE, "ornament"),
    "hull_windows": (CABIN_GLASS, "window"),
    "gunwale_lights": (LED_WARM, "sign"),
    "cabin_walls": (WHITE, "wall"),
    "cabin_windows": (CABIN_GLASS, "window"),
    "balcony_slabs": (SLAB_WHITE, "floor"),
    "balcony_fins": (WHITE, "wall"),
    "balcony_glass": (RAIL_GLASS, "balcony"),
    "balcony_rails": (RAIL_GREY, "balcony"),
    "deck_lights": (LED_WARM, "sign"),
    "atrium_frame": (WHITE, "wall"),
    "atrium_glass": (LOUNGE_GLASS, "glass"),
    "lounge_walls": (WHITE, "wall"),
    "lounge_glass": (LOUNGE_GLASS, "glass"),
    "lounge_slabs": (SLAB_WHITE, "floor"),
    "deck_railings": (RAIL_GREY, "balcony"),
    "sun_deck_floor": (SUN_DECK, "floor"),
    "sun_deck_lights": (LED_BLUE, "sign"),
    "wheelhouse": (WHITE, "wall"),
    "wheelhouse_glass": (LOUNGE_GLASS, "glass"),
    "sky_lounge": (WHITE, "wall"),
    "sky_lounge_glass": (LOUNGE_GLASS, "glass"),
    "sun_canopy": (WHITE, "roof"),
    "canopy_lights": (LED_BLUE, "sign"),
    "sun_loungers": (LOUNGER, "equipment"),
    "funnel": (WHITE, "structure"),
    "funnel_band": (ACCENT_BLUE, "ornament"),
    "funnel_logo": (LOGO_GOLD, "sign"),
    "liferafts": (SLAB_WHITE, "equipment"),
    "mast": (MAST_GREY, "equipment"),
    "mast_lights": (LED_WARM, "sign"),
    "name_glyphs": (NAME_RED, "sign"),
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


def quad_side(xa, xb, y, za, zb):
    """Vertical flat panel in a plane y = const (a window on a ship's side)."""
    return mesh_from([(xa, y, za), (xb, y, za), (xb, y, zb), (xa, y, zb)], [(0, 1, 2), (0, 2, 3)])


def quad_end(x, ya, yb, za, zb):
    """Vertical flat panel in a plane x = const (a window on a bow or stern face, a partition)."""
    return mesh_from([(x, ya, za), (x, yb, za), (x, yb, zb), (x, ya, zb)], [(0, 1, 2), (0, 2, 3)])


# ---- modern deckhouses -------------------------------------------------------

def deckhouse_ring(x0, x1, hw, nose=0.0, n=5, power=2.4, rake=0.0):
    """Plan outline of a deckhouse in the ship frame, counter-clockwise from the stern-starboard
    corner: square stern at x0, straight sides at ±hw, and a rounded nose of length `nose` ending
    at x1 (power 2 = ellipse, larger = blunter). `rake` shortens the nose by that much without
    moving the side walls: loft a ring to its raked twin for a front that leans back while the
    sides (and their mullions) stay vertical. Rings made with the same `n` have matching points."""
    x1, nose = x1 - rake, nose - rake
    pts = [(x0, -hw), (x1 - nose, -hw)]
    for k in range(1, 2 * n):
        a = -math.pi / 2 + k * math.pi / (2 * n)
        c, s = math.cos(a), math.sin(a)
        pts.append((x1 - nose + nose * abs(c) ** (2 / power), hw * math.copysign(abs(s) ** (2 / power), s)))
    pts += [(x1 - nose, hw), (x0, hw)]
    return np.array(pts)


def shape_deckhouse(ring0, z0, ring1, z1):
    """Solid deckhouse lofted from outline ring0 at z0 to ring1 at z1 (same point count)."""
    return loft([(ring0, z0), (ring1, z1)])


def shape_skin_band(ring0, z0, ring1, z1, f0, f1, proud=0.05, bay=None, gap=0.25, min_edge=0.0, edges=None):
    """Flat glazing panels on the skin lofted between ring0 at z0 and ring1 at z1, from height
    fraction f0 to f1: ribbon windows that follow a curved or raked wall. With `bay`, each wall
    longer than a bay is split into panels with `gap` of wall between them (mullions).
    `edges` limits it to some outline edges (index of the edge's first point)."""
    r0, r1 = np.asarray(ring0, float), np.asarray(ring1, float)
    n = len(r0)
    V, F = [], []
    for i in (range(n) if edges is None else edges):
        j = (i + 1) % n
        d = r0[j] - r0[i]
        length = float(np.linalg.norm(d))
        if length < max(min_edge, 1e-6):
            continue
        nrm = np.array([d[1], -d[0]]) / length * proud
        m = max(1, int(round(length / bay))) if bay else 1
        g = gap / length / 2 if m > 1 else 0.0
        for k in range(m):
            ua, ub = k / m + g, (k + 1) / m - g
            q = []
            for u, f in ((ua, f0), (ub, f0), (ub, f1), (ua, f1)):
                bot = r0[i] + (r0[j] - r0[i]) * u
                top = r1[i] + (r1[j] - r1[i]) * u
                xy = bot + (top - bot) * f + nrm
                q.append((xy[0], xy[1], z0 + (z1 - z0) * f))
            s = len(V)
            V += q
            F += [(s, s + 1, s + 2), (s, s + 2, s + 3)]
    return mesh_from(V, F)


def ring_offset(ring, d):
    """Outline grown by d metres (negative shrinks), as a list of xy points."""
    return np.array(Polygon(ring).buffer(d, join_style=2).exterior.coords)[:-1]


def add_sun_canopy(bag, x0, x1, hw, z_deck, z_top, thickness=0.25, post_spacing=5.5, post_r=0.09):
    """Flat sun-deck canopy in the ship frame: a roof slab x0..x1 by ±hw with its top at z_top,
    on two rows of round posts standing on the deck at z_deck, and a light strip round its edge."""
    stash(bag, "sun_canopy", box(x1 - x0, 2 * hw, thickness, center=((x0 + x1) / 2, 0, z_top - thickness / 2)))
    n = max(1, int(round((x1 - x0 - 1.0) / post_spacing)))
    for k in range(n + 1):
        x = x0 + 0.5 + k * (x1 - x0 - 1.0) / n
        for sgn in (1, -1):
            stash(bag, "sun_canopy", cylinder(post_r, z_top - thickness - z_deck, sections=6, base=(x, sgn * (hw - 0.4), z_deck)))
    ring = [(x0, -hw), (x1, -hw), (x1, hw), (x0, hw)]
    stash(bag, "canopy_lights", shape_strip([(x, y, z_top - thickness / 2) for x, y in ring_offset(ring, 0.07)], 0.18, closed=True))


def shape_fin_funnel(length, width, height, rake, top_scale=0.55, top_width=0.6):
    """Raked fin-shaped dummy funnel: base `length` x `width` centred on the origin at z = 0,
    top `top_scale` as long and `top_width` as wide, swept `rake` metres aft (-x).
    Returns (fin, accent band round it at 62-82 % of the height)."""
    def rect(cx, half_l, half_w):
        return [(cx - half_l, -half_w), (cx + half_l, -half_w), (cx + half_l, half_w), (cx - half_l, half_w)]
    fin = loft([(rect(0, length / 2, width / 2), 0.0), (rect(-rake, length * top_scale / 2, width * top_width / 2), height)])
    f0, f1 = 0.62, 0.82
    def at(f, grow):
        return rect(-rake * f, length * (1 + (top_scale - 1) * f) / 2 + grow, width * (1 + (top_width - 1) * f) / 2 + grow)
    band = loft([(at(f0, 0.04), height * f0), (at(f1, 0.04), height * f1)])
    return fin, band


def add_mast(bag, x, y, z0, height, arm=2.4, pole_r=0.11):
    """Signal mast standing at (x, y, z0) of the ship frame: pole, crosstree `arm` wide, a radar
    scanner bar on a bracket, and lit lamps at the truck and yardarms."""
    stash(bag, "mast", cylinder(pole_r, height, sections=6, base=(x, y, z0)))
    stash(bag, "mast", box(0.1, arm, 0.1, center=(x, y, z0 + height * 0.72)))
    stash(bag, "mast", box(0.5, 0.12, 0.1, center=(x + 0.3, y, z0 + height * 0.42)))
    stash(bag, "mast", box(0.22, 1.7, 0.16, center=(x + 0.5, y, z0 + height * 0.42 + 0.14)))
    stash(bag, "mast_lights", sphere(0.16, center=(x, y, z0 + height), subdivisions=0))
    for sgn in (1, -1):
        stash(bag, "mast_lights", sphere(0.12, center=(x, y + sgn * arm / 2, z0 + height * 0.72 + 0.1), subdivisions=0))


def shape_standing_letters(n_chars, size, pitch, thickness=0.12):
    """Row of `n_chars` square tiles (stand-ins for lit standing letters) along x, centred on the
    origin, bottoms at z = 0, on a thin base rail."""
    ms = [box(size, thickness, size, center=((k - (n_chars - 1) / 2) * pitch, 0, size / 2 + 0.12)) for k in range(n_chars)]
    ms.append(box((n_chars - 1) * pitch + size, thickness, 0.14, center=(0, 0, 0.07)))
    return merge(ms)


# ---- cruise-ship decks -------------------------------------------------------

def add_balcony_deck(bag, xa, xb, z0, z1, hw_wall, hw_edge, bay=3.9, rail_x0=None, door_h=2.3, rail_h=1.05, slab_t=0.24):
    """One deck of balcony cabins in the ship frame, both sides: a recessed wall block xa..xb by
    ±hw_wall from floor z0 to ceiling z1, the ceiling slab out to the balcony edge ±hw_edge, one
    glazed balcony door per `bay`, a partition fin between neighbouring balconies, a glass
    balustrade strip with handrail along the edge (starting at `rail_x0`, where it also crosses
    the ship: the aft terrace rail) and a light strip along the slab edge above."""
    rail_x0 = xa if rail_x0 is None else rail_x0
    stash(bag, "cabin_walls", box(xb - xa, 2 * hw_wall, z1 - z0, center=((xa + xb) / 2, 0, (z0 + z1) / 2)))
    sx0 = xa - 0.6
    stash(bag, "balcony_slabs", box(xb - sx0, 2 * hw_edge, slab_t, center=((sx0 + xb) / 2, 0, z1)))
    n = max(1, int(round((xb - xa) / bay)))
    step = (xb - xa) / n
    for k in range(n + 1):
        x = xa + k * step
        for sgn in (1, -1):
            stash(bag, "balcony_fins", quad_end(x, sgn * hw_wall, sgn * hw_edge, z0, z1))
            if k < n:
                stash(bag, "cabin_windows", quad_side(x + 0.55, x + step - 0.55, sgn * (hw_wall + 0.05), z0 + 0.15, z0 + 0.15 + door_h))
    for sgn in (1, -1):
        stash(bag, "balcony_glass", quad_side(rail_x0, xb, sgn * hw_edge, z0 + 0.1, z0 + rail_h))
        stash(bag, "balcony_rails", shape_strip([(rail_x0, sgn * hw_edge, z0 + rail_h), (xb, sgn * hw_edge, z0 + rail_h)], 0.08))
        stash(bag, "deck_lights", shape_strip([(sx0, sgn * (hw_edge + 0.07), z1), (xb, sgn * (hw_edge + 0.07), z1)], 0.2))
    stash(bag, "balcony_glass", quad_end(rail_x0, -hw_edge, hw_edge, z0 + 0.1, z0 + rail_h))
    stash(bag, "balcony_rails", shape_strip([(rail_x0, -hw_edge, z0 + rail_h), (rail_x0, hw_edge, z0 + rail_h)], 0.08))
    stash(bag, "deck_lights", shape_strip([(sx0 - 0.07, -hw_edge, z1), (sx0 - 0.07, hw_edge, z1)], 0.2))
    m = 4                                                    # windows of the saloon on the aft face
    for j in range(m):
        ya = -hw_wall + 0.8 + j * (2 * hw_wall - 1.6) / m
        stash(bag, "cabin_windows", quad_end(xa - 0.05, ya + 0.3, ya + (2 * hw_wall - 1.6) / m - 0.3, z0 + 0.15, z0 + 0.15 + door_h))


def add_lounge_tier(bag, ring0, z0, ring1, z1, sill=0.5, head=0.7, bay=3.0, gap=0.3, slab_out=0.3, slab_t=0.24, rail_h=1.05):
    """One level of a round-nosed public block (lobby, restaurant, observation lounge): white
    house lofted from outline ring0 at z0 to ring1 at z1 (see deckhouse_ring; the stern edge is
    left blank because it joins the cabin block), ribbon glazing in bays, a slab at the ceiling
    with a light strip round it, and a railing round the nose of the roof terrace."""
    h = z1 - z0
    n = len(ring0)
    stash(bag, "lounge_walls", shape_deckhouse(ring0, z0, ring1, z1))
    stash(bag, "lounge_glass", shape_skin_band(ring0, z0, ring1, z1, sill / h, 1 - head / h, bay=bay, gap=gap, edges=range(n - 1)))
    stash(bag, "lounge_slabs", extrude(Polygon(ring_offset(ring1, slab_out)), slab_t, z1 - slab_t / 2))
    out = slab_out + 0.07
    path = [(ring1[0][0], ring1[0][1] - out)] + [tuple(p) for p in ring_offset(ring1[1:-1], out) if p[0] >= ring1[1][0] - 1e-6] + [(ring1[-1][0], ring1[-1][1] + out)]
    path = sorted(path, key=lambda p: math.atan2(p[1], p[0] - ring1[1][0] + 1e-9))
    stash(bag, "deck_lights", shape_strip([(x, y, z1) for x, y in path], 0.2))
    posts, top = shape_railing([(x, y, z1 + slab_t / 2) for x, y in ring1[1:-1]], rail_h, post_spacing=2.0, rail=0.06)
    stash(bag, "deck_railings", [posts, top])


# ---- the ship ----------------------------------------------------------------

def build_building(spec):
    b = Building(spec)
    L, B, heading = ship_frame(spec)
    put = make_placer(b, heading)
    hb = B / 2
    floors = [s.z1 for s in b.zone("hull").storeys]          # floors of decks 2..6, then the top line
    freeboard, draught = floors[0], 2.5                      # deck 1 is inside the hull
    bag = {}

    hull, deck_line = shape_hull(L, B, draught, freeboard, bow_len=0.16 * L, stern_len=0.07 * L,
                                 bow_rake=0.035 * L, stern_rake=0.012 * L, sheer_bow=1.4, sheer_stern=0.0,
                                 bow_fullness=0.7, flare=0.7, stern_width=0.9, bottom_width=0.8, stripe=0.5,
                                 n_bow=14, n_mid=6, n_stern=6)
    for k in ("bottom", "stripe", "topsides", "deck"):
        stash(bag, "hull_" + k, hull[k])
    stash(bag, "hull_bulwark", shape_bulwark(deck_line, 1.0, x_min=0.40 * L))
    for sgn in (1.0, -1.0):
        stash(bag, "gunwale_lights", shape_strip(deck_line * [1, sgn, 1] + [0, sgn * 0.08, -0.12], 0.2))
        stash(bag, "hull_line", shape_strip(deck_line * [1, sgn, 1] + [0, sgn * 0.03, -0.75], 0.1, 0.32))
    wx0, wx1, wbay = -0.40 * L, 0.30 * L, 3.9                # hull windows of deck 1 along the parallel midbody
    nw = int((wx1 - wx0) / wbay)
    for k in range(nw):
        x = wx0 + k * wbay
        for sgn in (1, -1):
            stash(bag, "hull_windows", quad_side(x + 1.1, x + wbay - 1.1, sgn * (hb + 0.03), 1.45, 2.45))

    # decks 2-5: balcony cabins from the stepped stern to the public block at x_pub
    hw_wall, hw_edge, x_pub = 0.86 * hb, 0.97 * hb, 0.20 * L
    aft = [-0.455 * L, -0.44 * L, -0.425 * L, -0.41 * L]
    for i in range(4):
        add_balcony_deck(bag, aft[i], x_pub, floors[i], floors[i + 1], hw_wall, hw_edge,
                         rail_x0=(aft[i - 1] if i else aft[0]) - 0.6)
    stern = np.array([p for p in deck_line if p[0] <= aft[0]]) * [1, 0.985, 1]
    posts, top = shape_railing(np.vstack([stern[::-1], stern * [1, -1, 1]]), 1.05, post_spacing=2.0, rail=0.06)
    stash(bag, "deck_railings", [posts, top])

    # atrium bay: curtain glass over four decks on both sides
    ax0, ax1, abay = -0.03 * L, 0.05 * L, 2.0
    stash(bag, "atrium_frame", box(ax1 - ax0, 2 * hw_edge + 0.1, floors[4] - floors[0], center=((ax0 + ax1) / 2, 0, (floors[0] + floors[4]) / 2)))
    na = int(round((ax1 - ax0) / abay))
    for k in range(na):
        x = ax0 + k * (ax1 - ax0) / na
        for i in range(4):
            for sgn in (1, -1):
                stash(bag, "atrium_glass", quad_side(x + 0.15, x + (ax1 - ax0) / na - 0.15, sgn * (hw_edge + 0.11), floors[i] + 0.3, floors[i + 1] - 0.3))

    # forward public block: round nose stepping back and raked at every deck
    nose_x = [0.405 * L, 0.39 * L, 0.375 * L, 0.36 * L]
    for i in range(4):
        r0 = deckhouse_ring(x_pub, nose_x[i], hw_edge, nose=0.075 * L, n=7)
        r1 = deckhouse_ring(x_pub, nose_x[i], hw_edge, nose=0.075 * L, n=7, rake=0.012 * L)
        add_lounge_tier(bag, r0, floors[i], r1, floors[i + 1], sill=0.5 if i else 0.9)
    top_ring = r1

    # sun deck (deck 6): floor finish, perimeter rail with a blue light line
    zs, zt = floors[4] + 0.12, floors[5]
    xs = aft[3] - 0.6
    stash(bag, "sun_deck_floor", box(x_pub - xs + 0.4, 2 * hw_edge - 0.2, 0.05, center=((xs + x_pub) / 2 + 0.3, 0, zs)))
    stash(bag, "sun_deck_floor", extrude(Polygon(ring_offset(top_ring, -0.1)), 0.05, zs - 0.025))
    nose = [tuple(p) for p in top_ring[1:-1]]
    loop = [(xs, hw_edge, zs), (xs, -hw_edge, zs)] + [(x, y, zs) for x, y in nose]
    posts, top = shape_railing(loop, 1.1, post_spacing=2.5, rail=0.07, closed=True)
    stash(bag, "deck_railings", posts)
    stash(bag, "sun_deck_lights", top)

    # wheelhouse with bridge wings and mast
    wa = deckhouse_ring(0.265 * L, 0.345 * L, 0.6 * hb, nose=0.035 * L, n=6)
    wb = deckhouse_ring(0.265 * L, 0.345 * L, 0.6 * hb, nose=0.035 * L, n=6, rake=0.012 * L)
    zw = zs + 2.9
    stash(bag, "wheelhouse", shape_deckhouse(wa, zs, wb, zw))
    stash(bag, "wheelhouse_glass", shape_skin_band(wa, zs, wb, zw, 0.42, 0.86, bay=2.0, gap=0.16))
    stash(bag, "wheelhouse", extrude(Polygon(ring_offset(wb, 0.6)), 0.2, zw))
    stash(bag, "canopy_lights", shape_strip([(x, y, zw + 0.1) for x, y in ring_offset(wb, 0.66)], 0.16, closed=True))
    for sgn in (1, -1):
        stash(bag, "wheelhouse", box(0.025 * L, 0.36 * hb, 1.2, center=(0.30 * L, sgn * 0.78 * hb, zs + 0.6)))
    add_mast(bag, 0.29 * L, 0.0, zw + 0.2, floors[5] + 4.6 - 0.16 - zw - 0.2, arm=4.0, pole_r=0.16)

    # sky lounge amidships (top of the atrium) with the lit name on both sides
    sa = deckhouse_ring(-0.05 * L, 0.11 * L, 0.62 * hb, nose=0.03 * L, n=5)
    stash(bag, "sky_lounge", shape_deckhouse(sa, zs, sa, zt - 0.2))
    stash(bag, "sky_lounge_glass", shape_skin_band(sa, zs, sa, zt - 0.2, 0.2, 0.86, bay=3.0, gap=0.3))
    stash(bag, "sky_lounge", extrude(Polygon(ring_offset(sa, 0.5)), 0.2, zt - 0.2))
    stash(bag, "canopy_lights", shape_strip([(x, y, zt - 0.1) for x, y in ring_offset(sa, 0.56)], 0.18, closed=True))
    for sgn in (1, -1):
        stash(bag, "name_glyphs", translate(shape_standing_letters(4, 1.8, 3.0, thickness=0.16), 0.02 * L, sgn * (0.62 * hb + 0.3), zt))

    # aft sun deck: canopy, funnel with band and logo, loungers, life rafts
    add_sun_canopy(bag, -0.24 * L, -0.09 * L, 0.7 * hb, zs, zt - 0.3, post_spacing=5.6, post_r=0.1)
    fl, fw, fh, fr, ftw = 0.075 * L, 0.55 * hb, 7.0, 0.02 * L, 0.6
    fin, band = shape_fin_funnel(fl, fw, fh, fr, top_scale=0.6, top_width=ftw)
    fx = -0.31 * L
    stash(bag, "funnel", translate(fin, fx, 0, zs))
    stash(bag, "funnel_band", translate(band, fx, 0, zs))
    lean = math.degrees(math.atan2((1 - ftw) * fw / 2, fh))
    for sgn in (1, -1):
        disc = rotate(cylinder(1.1, 0.08, sections=12, base=(0, 0, -0.04)), 90, (1, 0, 0))
        disc = rotate(disc, sgn * lean, (1, 0, 0))
        stash(bag, "funnel_logo", translate(disc, fx - fr * 0.38, sgn * (fw / 2 * (1 + (ftw - 1) * 0.38) + 0.1), zs + 0.38 * fh))
        for k in range(4):
            raft = rotate(cylinder(0.35, 1.3, sections=8, base=(0, 0, -0.65)), 90, (0, 1, 0))
            stash(bag, "liferafts", translate(raft, -0.39 * L + k * 2.0, sgn * 0.82 * hb, zs + 0.45))
        for row in (0.55, 0.8):
            for k in range(7):
                stash(bag, "sun_loungers", box(1.9, 0.7, 0.3, center=(0.135 * L + k * 0.017 * L, sgn * row * hb, zs + 0.17)))

    # ensign staff at the stern
    stash(bag, "mast", cylinder(0.07, 4.0, sections=6, base=(-0.475 * L, 0, freeboard)))
    stash(bag, "funnel_band", box(1.8, 0.05, 1.1, center=(-0.475 * L - 0.95, 0, freeboard + 3.4)))

    # forecastle gear
    stash(bag, "mast", box(2.0, 3.0, 0.8, center=(0.44 * L, 0, freeboard + 0.9)))
    stash(bag, "mast", cylinder(0.07, 3.5, sections=6, base=(0.485 * L, 0, freeboard + 1.0)))

    for name, (color, semantic) in PARTS.items():
        put(name, bag[name], color, semantic)
    b.top_declared = floors[5] + 4.6
    return b


def run_tests(b):
    L, B, heading = ship_frame(b.spec)
    u = np.array([math.cos(math.radians(heading)), math.sin(math.radians(heading))])
    n = np.array([-u[1], u[0]])
    for name in PARTS:
        assert name in b.parts, f"missing part {name}"
    hull = np.vstack([b.parts[k].mesh.vertices for k in ("hull_bottom", "hull_stripe", "hull_topsides")])
    along, across = hull[:, :2] @ u, hull[:, :2] @ n
    fore, aft = np.abs(across[along > 0.44 * L]).max(), np.abs(across[along < -0.44 * L]).max()
    assert fore < 0.8 * aft, f"bow must be the narrow end at +heading (fore {fore:.1f} m, aft {aft:.1f} m)"
    assert along.max() > 0.49 * L and along.min() < -0.49 * L, "hull does not fill the length"
    assert np.abs(across).max() > 0.48 * B, "hull does not fill the beam"
    assert hull[along > 0.4 * L][:, 2].max() > hull[np.abs(along) < 0.2 * L][:, 2].max() + 0.5, "no sheer at the bow"
    lo, hi = b.bounds()
    assert -2.5 - 1e-6 <= lo[2] <= -1.5, f"draught {-lo[2]:.2f} m out of range"
    assert (b.parts["wheelhouse"].mesh.centroid[:2] @ u) > 0.2 * L, "wheelhouse is not forward"
    assert (b.parts["funnel"].mesh.centroid[:2] @ u) < -0.2 * L, "funnel is not aft"
    assert (b.parts["lounge_glass"].mesh.centroid[:2] @ u) > 0.2 * L, "public block is not forward"
    allv = np.vstack([p.mesh.vertices for p in b.parts.values()])
    assert np.abs(allv[:, :2] @ u).max() <= L / 2 + 0.3, "parts stick out of the envelope lengthwise"
    assert np.abs(allv[:, :2] @ n).max() <= B / 2 + 0.3, "parts stick out of the envelope sideways"
    assert len([p for p in b.parts.values() if p.semantic == "sign"]) >= 6, "night lighting parts missing"
    assert len(b.parts["cabin_windows"].mesh.faces) >= 2 * 4 * 2 * 20, "too few balcony cabins"
    assert abs(hi[2] - b.top_declared) < 0.3
    assert b.triangle_count() < 30000
