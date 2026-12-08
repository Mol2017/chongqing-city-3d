"""现代两江观光游船 — modern two-river sightseeing boat (朝天门号 / 交运明珠 kind).

Everything is modelled in the ship frame (x towards the bow, y to port, z up, origin at the
ship's centre, z = 0 the river surface) and turned to `site.heading_deg` in one place
(`make_placer`). No direction is hard-coded: sister ships reuse this file unchanged.
"""
import math

import numpy as np

from cityagent.sdk import *

# ---- palette ---------------------------------------------------------------
WHITE = hex_color("#e9ecea")
GLASS = hex_color("#44708c")
WINDOW = hex_color("#3d6178")
ACCENT_BLUE = hex_color("#1f5fa8")
BOOT_BLUE = hex_color("#1d4f91")
HULL_BOTTOM = hex_color("#5a2a26")
DECK_WOOD = hex_color("#a8865c")
RAIL_GREY = hex_color("#c9cdcc")
RAIL_GLASS = hex_color("#a9c6d2")
SLAB_WHITE = hex_color("#dfe3e2")
MAST_GREY = hex_color("#b4b9ba")
BENCH = hex_color("#6f7f8a")
TYRE = hex_color("#2b2d30")
BUOY = hex_color("#e8642c")
LED_CYAN = hex_color("#3fe0ff")
LED_WARM = hex_color("#ffe9b0")
LED_COOL = hex_color("#cfe8ff")
NAME_RED = hex_color("#ff4636")

PARTS = {  # part name -> (colour, semantic); order is the order they are added
    "hull_bottom": (HULL_BOTTOM, "structure"),
    "hull_stripe": (BOOT_BLUE, "ornament"),
    "hull_topsides": (WHITE, "wall"),
    "hull_deck": (DECK_WOOD, "floor"),
    "hull_bulwark": (WHITE, "wall"),
    "hull_fenders": (TYRE, "equipment"),
    "gunwale_lights": (LED_COOL, "sign"),
    "house_walls": (WHITE, "wall"),
    "house_windows": (WINDOW, "window"),
    "house_glass": (GLASS, "glass"),
    "deck_slabs": (SLAB_WHITE, "floor"),
    "deck_floors": (DECK_WOOD, "floor"),
    "deck_lights": (LED_CYAN, "sign"),
    "deck_railings": (RAIL_GREY, "balcony"),
    "lifebuoys": (BUOY, "equipment"),
    "sun_balustrade": (RAIL_GLASS, "balcony"),
    "sun_canopy": (WHITE, "roof"),
    "canopy_lights": (LED_WARM, "sign"),
    "sun_benches": (BENCH, "equipment"),
    "wheelhouse": (WHITE, "wall"),
    "wheelhouse_glass": (GLASS, "glass"),
    "funnel_fin": (WHITE, "structure"),
    "fin_band": (ACCENT_BLUE, "ornament"),
    "liferafts": (SLAB_WHITE, "equipment"),
    "fin_logo": (LED_CYAN, "sign"),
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


def add_deck_tier(bag, ring0, z0, ring1, z1, glass_key, sill, head, bay=2.4, gap=0.4, slab_out=0.3, slab_t=0.22):
    """One enclosed deck of a modern boat: lofted white house between the two outlines, a ribbon
    of glazing from `sill` above the floor to `head` below the ceiling (stashed under
    `glass_key`), a deck-edge slab projecting `slab_out` at the top, an LED strip round the slab
    edge and a floor finish on the roof. Returns the roof outline (ring1)."""
    h = z1 - z0
    stash(bag, "house_walls", shape_deckhouse(ring0, z0, ring1, z1))
    stash(bag, glass_key, shape_skin_band(ring0, z0, ring1, z1, sill / h, 1 - head / h, bay=bay, gap=gap))
    edge = ring_offset(ring1, slab_out)
    stash(bag, "deck_slabs", extrude(Polygon(edge), slab_t, z1 - slab_t / 2))
    stash(bag, "deck_floors", extrude(Polygon(ring_offset(ring1, -0.05)), 0.04, z1 + slab_t / 2))
    stash(bag, "deck_lights", shape_strip([(x, y, z1 - 0.02) for x, y in ring_offset(ring1, slab_out + 0.06)], 0.16, closed=True))
    return ring1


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


def shape_tyre_fender(radius, thickness):
    """Old-tyre fender hanging flat against a ship's side: a disc with its axis across the ship
    (along y), centred on the origin."""
    return rotate(cylinder(radius, thickness, sections=8, base=(0, 0, -thickness / 2)), 90, (1, 0, 0))


def shape_standing_letters(n_chars, size, pitch, thickness=0.12):
    """Row of `n_chars` square tiles (stand-ins for lit standing letters) along x, centred on the
    origin, bottoms at z = 0, on a thin base rail."""
    ms = [box(size, thickness, size, center=((k - (n_chars - 1) / 2) * pitch, 0, size / 2 + 0.12)) for k in range(n_chars)]
    ms.append(box((n_chars - 1) * pitch + size, thickness, 0.14, center=(0, 0, 0.07)))
    return merge(ms)


# ---- the ship ----------------------------------------------------------------

def build_building(spec):
    b = Building(spec)
    L, B, heading = ship_frame(spec)
    put = make_placer(b, heading)
    hb = B / 2
    decks = [s.z1 for s in b.zone("hull").storeys]            # floors of decks 2, 3, 4 and the canopy line
    freeboard, draught = 1.3, 1.6
    bag = {}

    hull, deck_line = shape_hull(L, B, draught, freeboard, bow_len=0.28 * L, stern_len=0.10 * L,
                                 bow_rake=0.07 * L, stern_rake=0.02 * L, sheer_bow=1.0, sheer_stern=0.15,
                                 bow_fullness=0.9, flare=0.6, stern_width=0.88, bottom_width=0.74, stripe=0.4,
                                 n_bow=14, n_mid=6, n_stern=6)
    for k in ("bottom", "stripe", "topsides", "deck"):
        stash(bag, "hull_" + k, hull[k])
    stash(bag, "hull_bulwark", shape_bulwark(deck_line, 0.8, x_min=0.27 * L))
    for sgn in (1.0, -1.0):
        stash(bag, "gunwale_lights", shape_strip(deck_line * [1, sgn, 1] + [0, sgn * 0.07, -0.15], 0.16))
    aft = np.array([p for p in deck_line if p[0] <= 0.27 * L]) * [1, 0.985, 1]      # rail from the bulwark round the stern
    posts, top = shape_railing(np.vstack([aft[::-1], aft * [1, -1, 1]]), 1.0, post_spacing=2.0, rail=0.06)
    stash(bag, "deck_railings", [posts, top])

    # enclosed decks 1-3: (stern x / L, bow x / L, half width / half beam, nose / L, rake / L)
    hw12, hw3 = 0.90 * hb, 0.82 * hb
    r1 = deckhouse_ring(-0.44 * L, 0.30 * L, hw12, nose=0.11 * L, n=7)
    add_deck_tier(bag, r1, freeboard, r1, decks[0], "house_windows", sill=0.75, head=0.4)
    r2a, r2b = deckhouse_ring(-0.40 * L, 0.33 * L, hw12, nose=0.12 * L, n=7), deckhouse_ring(-0.40 * L, 0.33 * L, hw12, nose=0.12 * L, n=7, rake=0.035 * L)
    add_deck_tier(bag, r2a, decks[0], r2b, decks[1], "house_glass", sill=0.95, head=0.75)
    r3a, r3b = deckhouse_ring(-0.33 * L, 0.25 * L, hw3, nose=0.10 * L, n=7), deckhouse_ring(-0.33 * L, 0.25 * L, hw3, nose=0.10 * L, n=7, rake=0.04 * L)
    add_deck_tier(bag, r3a, decks[1], r3b, decks[2], "house_glass", sill=0.95, head=0.8)
    stash(bag, "fin_band", shape_skin_band(r2a, decks[0], r2b, decks[1], 0.06, 0.2, proud=0.07))   # blue belt under the deck-2 glazing

    posts, top = shape_railing([(x, y, decks[0] + 0.11) for x, y in ring_offset(r1, 0.1)], 1.0, rail=0.06, closed=True)
    stash(bag, "deck_railings", [posts, top])
    # railings: deck 3 terrace (roof of deck 2), glass balustrade round the sun deck (roof of deck 3)
    posts, top = shape_railing([(x, y, decks[1] + 0.11) for x, y in ring_offset(r2b, 0.1)], 1.0, rail=0.06, closed=True)
    stash(bag, "deck_railings", [posts, top])
    rs = ring_offset(r3b, 0.12)
    stash(bag, "sun_balustrade", shape_skin_band(rs, decks[2] + 0.1, rs, decks[2] + 1.0, 0.0, 1.0, proud=0.0))
    stash(bag, "deck_railings", shape_strip([(x, y, decks[2] + 1.03) for x, y in rs], 0.08, closed=True))

    # sun deck: wheelhouse forward, canopy amidships, fin funnel aft, benches under the canopy
    zs, zc = decks[2] + 0.11, decks[3]
    wa = deckhouse_ring(0.09 * L, 0.205 * L, 0.5 * hb, nose=0.045 * L)
    wb = deckhouse_ring(0.09 * L, 0.205 * L, 0.5 * hb, nose=0.045 * L, rake=0.022 * L)
    zw = zs + 2.45
    stash(bag, "wheelhouse", shape_deckhouse(wa, zs, wb, zw))
    stash(bag, "wheelhouse_glass", shape_skin_band(wa, zs, wb, zw, 0.42, 0.86, bay=1.8, gap=0.14))
    visor = ring_offset(wb, 0.45)
    stash(bag, "wheelhouse", extrude(Polygon(visor), 0.18, zw))
    stash(bag, "canopy_lights", shape_strip([(x, y, zw + 0.09) for x, y in ring_offset(wb, 0.5)], 0.14, closed=True))
    for sgn in (1, -1):      # bridge wings
        stash(bag, "wheelhouse", box(0.04 * L, 0.26 * hb, 1.1, center=(0.125 * L, sgn * 0.62 * hb, zs + 0.55)))
    add_mast(bag, 0.125 * L, 0.0, zw + 0.18, zc + 2.6 - zw - 0.18)
    cx0, cx1, chw = -0.215 * L, 0.07 * L, 0.74 * hb
    add_sun_canopy(bag, cx0, cx1, chw, zs, zc)
    nb = max(2, int(round((cx1 - cx0 - 2.0) / 2.6)))
    for k in range(nb + 1):
        x = cx0 + 1.0 + k * (cx1 - cx0 - 2.0) / nb
        for sgn in (1, -1):
            stash(bag, "sun_benches", box(0.5, 0.5 * chw, 0.45, center=(x, sgn * 0.42 * chw, zs + 0.22)))
    for sgn in (1, -1):      # lit standing letters on both canopy edges, facing outboard
        letters = shape_standing_letters(5, 1.05, 1.8)
        stash(bag, "name_glyphs", translate(letters, (cx0 + cx1) / 2, sgn * (chw - 0.1), zc))
    fin, band = shape_fin_funnel(0.095 * L, 0.3 * hb, 3.7, 0.03 * L)
    fx = -0.272 * L
    stash(bag, "funnel_fin", translate(fin, fx, 0, zs))
    stash(bag, "fin_band", translate(band, fx, 0, zs))

    # tyre fenders hung along the parallel midbody, lifebuoys on the terrace rails
    mid = [p for p in deck_line if abs(p[1]) > 0.995 * hb]
    xa, xb = mid[0][0], mid[-1][0]
    nf = max(2, int(round((xb - xa) / 4.5)))
    for k in range(nf + 1):
        for sgn in (1, -1):
            stash(bag, "hull_fenders", translate(shape_tyre_fender(0.42, 0.22), xa + k * (xb - xa) / nf, sgn * (hb + 0.1), freeboard - 0.5))
    for level, ring in ((decks[0], r1), (decks[1], r2b)):
        xs = ring[0][0]
        for sgn in (1, -1):
            stash(bag, "lifebuoys", box(0.12, 0.7, 0.7, center=(xs - 0.12, sgn * 0.45 * hb, level + 0.65)))
            stash(bag, "lifebuoys", box(0.7, 0.12, 0.7, center=(xs + 0.06 * L, sgn * (abs(ring[0][1]) + 0.12), level + 0.65)))

    # life-raft canisters on the sun deck aft, a lit logo disc on each side of the fin
    for sgn in (1, -1):
        for k in range(2):
            stash(bag, "liferafts", rotate(cylinder(0.32, 1.2, sections=8, base=(0, 0, -0.6)), 90, (0, 1, 0), ).apply_translation((fx - 0.02 * L + k * 1.6, sgn * 0.6 * hb, zs + 0.4)))
        stash(bag, "fin_logo", rotate(cylinder(0.55, 0.06, sections=10, base=(0, 0, -0.03)), 90, (1, 0, 0)).apply_translation((fx - 0.012 * L, sgn * (0.15 * hb * (1 - 0.4 * 1.6 / 3.7) + 0.06), zs + 1.6)))

    # foredeck gear: windlass and a short jack staff
    stash(bag, "mast", box(1.2, 1.6, 0.6, center=(0.36 * L, 0, freeboard + 0.5)))
    stash(bag, "mast", cylinder(0.05, 2.6, sections=6, base=(0.47 * L, 0, freeboard + 0.6)))

    for name, (color, semantic) in PARTS.items():
        put(name, bag[name], color, semantic)
    b.top_declared = zc + 2.6 + 0.16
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
    assert (b.parts["wheelhouse"].mesh.centroid[:2] @ u) > 0.03 * L, "wheelhouse is not forward"
    assert (b.parts["funnel_fin"].mesh.centroid[:2] @ u) < -0.25 * L, "fin funnel is not aft"
    allv = np.vstack([p.mesh.vertices for p in b.parts.values()])
    assert np.abs(allv[:, :2] @ u).max() <= L / 2 + 0.3, "parts stick out of the envelope lengthwise"
    assert np.abs(allv[:, :2] @ n).max() <= B / 2 + 0.3, "parts stick out of the envelope sideways"
    assert len([p for p in b.parts.values() if p.semantic == "sign"]) >= 5, "night lighting parts missing"
    assert any(p.semantic == "window" for p in b.parts.values()) and any(p.semantic == "glass" for p in b.parts.values())
    assert abs(hi[2] - b.top_declared) < 0.3
    assert b.triangle_count() < 30000
