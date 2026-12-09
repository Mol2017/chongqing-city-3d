"""Chaotianmen Yangtze River Bridge (朝天门长江大桥).

190 + 552 + 190 m half-through continuous steel truss tied arch, double deck (road above,
metro Loop line + road below), red steel. A structure, not a building: everything is laid out
in the bridge frame (s along site.path from its first point, t to the left, z up, z=0 = river).
"""
from cityagent.sdk import *
import math
import numpy as np

RED = hex_color("#c0392b")
RED_DARK = hex_color("#a93226")
HANGER = hex_color("#e6e2d8")
ASPHALT = hex_color("#4a4d52")
WALK = hex_color("#8d8f8e")
CONCRETE = hex_color("#b9b5aa")
CAP = hex_color("#a39f95")
RAILING = hex_color("#d5d3cb")
LAMP = hex_color("#8b9096")
TRACKBED = hex_color("#6b675f")
RAIL = hex_color("#a9a9a4")
TRAIN = hex_color("#e3e5e6")
TRAIN_STRIPE = hex_color("#f0c419")
TRAIN_GLASS = hex_color("#35424f")
PORTAL_DARK = hex_color("#3a3c40")

# ---- facts this program commits to (facts.json) ------------------------------------------------
S_CENTRE = 757.0                 # station of the main-span centre on site.path
MAIN_SPAN, SIDE_SPAN = 552.0, 190.0
ARCH_RISE = 128.0                # lower chord, above the middle support
CROWN_DEPTH = 14.0               # truss depth at mid-span
PIER_DEPTH = 73.13               # truss depth over the middle support
LEG_HEIGHT = 40.65               # lower tie above the middle support ("stiffened chord")
TIE_GAP = 11.83                  # upper tie / lower tie spacing = truss depth at the end support
END_RADIUS = 700.0               # reverse curve of the side-span upper chord
TRUSS_HALF = 14.5                # two truss planes 29 m apart
UPPER_WIDTH, LOWER_WIDTH = 36.5, 29.0
MAIN_PANELS = ((16.0, 12), (14.0, 6))     # from mid-span to the main pier (per half span)
SIDE_PANELS = ((14.0, 5), (12.0, 10))     # from the main pier to the side pier
LEG_PANELS = 3                   # side-span panels over which the leg climbs to the lower tie
APPROACH_SPAN = 45.0


# ------------------------------------------------------------------------------- bridge frame

class BridgeAxis:
    """Straight bridge centreline from spec site.path rows [x, y, z_line, z_terrain].
    Local frame: s metres along the line from the first row, t metres to the left, z up."""

    def __init__(self, path, skew=(0.0, 0.0)):
        p = np.asarray(path, dtype=float)
        self.a = p[0, :2].copy()
        d = p[-1, :2] - p[0, :2]
        self.length = float(np.linalg.norm(d))
        self.u = d / self.length
        self.n = np.array([-self.u[1], self.u[0]])
        self.s_path = (p[:, :2] - self.a) @ self.u
        self.z_path, self.g_path = p[:, 2].copy(), p[:, 3].copy()
        self.skew = skew                      # lateral offset of the real axis at s=0 and s=length
        self.slope = float((self.z_path[-1] - self.z_path[0]) / self.length)

    def deck_z(self, s):
        """Deck line height at station s."""
        return float(np.interp(s, self.s_path, self.z_path))

    def ground_z(self, s):
        """Ground or river-bed height under station s (<= 0 means water)."""
        return float(np.interp(s, self.s_path, self.g_path))

    def place(self, mesh, s=0.0, t=0.0, z=0.0, on_deck=False):
        """Map a mesh modelled in local (s, t, z) into the spec frame. With on_deck=True the local
        z is measured from the deck line at each vertex, so long pieces follow the grade."""
        m = mesh.copy()
        v = np.asarray(m.vertices, dtype=float)
        ss, tt, zz = v[:, 0] + s, v[:, 1] + t, v[:, 2] + z
        tt = tt + self.skew[0] + (self.skew[1] - self.skew[0]) * ss / self.length
        if on_deck:
            zz = zz + np.interp(ss, self.s_path, self.z_path)
        xy = self.a + np.outer(ss, self.u) + np.outer(tt, self.n)
        m.vertices = np.column_stack([xy, zz])
        return m

    def direction3(self):
        """Unit vector along the deck (with its grade) in the spec frame."""
        d = np.array([self.u[0], self.u[1], self.slope])
        return d / np.linalg.norm(d)


# ------------------------------------------------------------------------------- L5 helpers

def shape_sweep(stations, rings):
    """Solid through cross-section rings [(t, z), ...] (same point count) set at stations s.
    Local frame: s along the bridge, t across, z up."""
    m = loft([(r, s) for s, r in zip(stations, rings)])
    v = np.asarray(m.vertices)
    m.vertices = np.column_stack([v[:, 2], v[:, 0], v[:, 1]])
    return m


def shape_box_girder(length, top_width, box_width, soffit_width, depth, slab=0.3):
    """Constant-depth concrete box girder, s from 0 to length, top of slab at z=0."""
    st = [0.0, length]
    slab_ring = [(-top_width / 2, -slab), (top_width / 2, -slab), (top_width / 2, 0), (-top_width / 2, 0)]
    box_ring = [(-soffit_width / 2, -depth), (soffit_width / 2, -depth), (box_width / 2, -slab), (-box_width / 2, -slab)]
    return merge(shape_sweep(st, [slab_ring] * 2), shape_sweep(st, [box_ring] * 2))


def shape_railing(length, height=1.2, post_spacing=6.0, rail=0.12, post=0.14):
    """Open railing running from s=0 to s=length at t=0: top rail, mid rail and posts, standing on z=0."""
    parts = [box(length, rail, rail, center=(length / 2, 0, height - rail / 2)),
             box(length, rail * 0.7, rail * 0.7, center=(length / 2, 0, height * 0.5))]
    n = max(int(round(length / post_spacing)), 1)
    for k in range(n + 1):
        parts.append(box(post, post, height, center=(k * length / n, 0, height / 2)))
    return merge(parts)


def shape_deck_with_barriers(length, width, thickness, kerb_offsets=(), kerb=(0.45, 0.9),
                             rail_offsets=(), rail_height=1.2, post_spacing=6.0):
    """Deck slab (top at z=0, s from 0 to length) with solid kerb barriers and open railings at the
    given lateral offsets. Returns (slab, barriers or None, railings or None)."""
    slab = box(length, width, thickness, center=(length / 2, 0, -thickness / 2))
    ks = [box(length, kerb[0], kerb[1], center=(length / 2, t, kerb[1] / 2)) for t in kerb_offsets]
    rs = [translate(shape_railing(length, rail_height, post_spacing), 0, t, 0) for t in rail_offsets]
    return slab, (merge(ks) if ks else None), (merge(rs) if rs else None)


def shape_lamp_post(height=10.0, arm=2.2, pole=0.22):
    """Street lamp standing on z=0 at the origin, arm reaching towards +t."""
    return merge(box(pole, pole, height, center=(0, 0, height / 2)),
                 box(pole * 0.8, arm, pole * 0.8, center=(0, arm / 2, height - 0.1)),
                 box(0.5, 0.9, 0.18, center=(0, arm, height - 0.25)))


def shape_portal_pier(z_ground, soffits, half_spacing, column=(2.6, 2.6), beam_depth=1.8, overhang=1.5, embed=1.5,
                      slender=11.0):
    """Two-column pier at s=0 with a cross beam under each deck soffit in `soffits` (heights, the
    highest one ends the columns). Columns start `embed` below the ground and are thickened so
    that height / thickness never exceeds `slender`."""
    top = max(soffits)
    parts = []
    grow = max(1.0, (top - z_ground) / (slender * column[0]))      # keep tall columns stocky
    column = (column[0] * grow, column[1] * grow)
    for sg in (-1, 1):
        parts.append(box(column[0], column[1], top - z_ground + embed,
                         center=(0, sg * half_spacing, (top + z_ground - embed) / 2)))
    for zs in soffits:
        parts.append(box(column[0] * 0.9, 2 * half_spacing + column[1] + 2 * overhang, beam_depth,
                         center=(0, 0, zs - beam_depth / 2)))
    return merge(parts)


def shape_main_pier(z_bottom, z_top, half_spacing, shaft=(14.0, 11.0), cap=(30.0, 50.0, 8.0), beam_depth=6.0):
    """River pier under a two-plane truss, at s=0: pile cap (s, t, height) on the bed, two tapered
    shafts under the truss planes, a wall between them and a cross beam on top."""
    cs, ct, ch = cap
    parts = [box(cs, ct, ch, center=(0, 0, z_bottom + ch / 2))]
    z0 = z_bottom + ch
    for sg in (-1, 1):
        t = sg * half_spacing
        base = [(-shaft[0] / 2 * 1.25, t - shaft[1] / 2 * 1.2), (shaft[0] / 2 * 1.25, t - shaft[1] / 2 * 1.2),
                (shaft[0] / 2 * 1.25, t + shaft[1] / 2 * 1.2), (-shaft[0] / 2 * 1.25, t + shaft[1] / 2 * 1.2)]
        head = [(-shaft[0] / 2, t - shaft[1] / 2), (shaft[0] / 2, t - shaft[1] / 2),
                (shaft[0] / 2, t + shaft[1] / 2), (-shaft[0] / 2, t + shaft[1] / 2)]
        parts.append(loft([(base, z0), (head, z_top - beam_depth)]))
    parts.append(box(shaft[0] * 0.45, 2 * half_spacing, (z_top - beam_depth - z0) * 0.55,
                     center=(0, 0, z0 + (z_top - beam_depth - z0) * 0.275)))
    parts.append(box(shaft[0] * 1.05, 2 * half_spacing + shaft[1] * 1.15, beam_depth,
                     center=(0, 0, z_top - beam_depth / 2)))
    return merge(parts)


# ------------------------------------------------------------------------------- arch geometry

def arch_chord_profiles(main_span, side_span, rise, crown_depth, pier_depth, leg_height, tie_gap,
                        end_radius, leg_run):
    """Chord curves of a half-through truss arch, heights measured from the upper tie (deck) and x
    from mid-span. Lower chord: parabola of the given rise from the middle supports; in the side
    span a straight leg climbing to the lower tie over `leg_run`, then the lower tie itself.
    Upper chord: parabola at the crown, tangent to a reverse circle of `end_radius` that passes
    over the pier at `pier_depth` above the support and lands flat on the deck before the end.
    Returns (z_lower(x), z_upper(x), info dict)."""
    half = main_span / 2
    z_sup = -(leg_height + tie_gap)
    z_crown = z_sup + rise + crown_depth
    z_pier = z_sup + pier_depth
    R = end_radius
    xc = half + math.sqrt(R * R - (R - z_pier) ** 2)      # where the circle touches the deck line

    def gap(x):                                           # parabola minus circle at a common tangent
        s = math.sqrt(R * R - (xc - x) ** 2)
        return z_crown - x * (xc - x) / (2 * s) - (R - s)

    lo, hi = 1.0, half
    for _ in range(60):
        mid = (lo + hi) / 2
        if gap(mid) > 0:
            hi = mid
        else:
            lo = mid
    xt = (lo + hi) / 2
    a = (xc - xt) / (2 * xt * math.sqrt(R * R - (xc - xt) ** 2))

    def z_lower(x):
        ax = abs(x)
        if ax <= half:
            return z_sup + rise * (1 - (ax / half) ** 2)
        if ax <= half + leg_run:
            return z_sup + (ax - half) / leg_run * leg_height
        return -tie_gap

    def z_upper(x):
        ax = abs(x)
        if ax <= xt:
            return z_crown - a * ax * ax
        if ax < xc:
            return R - math.sqrt(R * R - (xc - ax) ** 2)
        return 0.0

    return z_lower, z_upper, {"z_support": z_sup, "z_crown": z_crown, "z_pier": z_pier,
                              "x_tangent": xt, "x_flat": xc, "end": half + side_span}


def truss_panel_nodes(main_panels, side_panels):
    """Panel-point stations (x from mid-span, both halves) from (panel length, count) runs:
    main_panels from mid-span to the pier, side_panels from the pier to the end."""
    xs, x = [0.0], 0.0
    for length, count in tuple(main_panels) + tuple(side_panels):
        for _ in range(count):
            x += length
            xs.append(x)
    return sorted(set([-v for v in xs] + xs))


def shape_truss_plane(xs, z_lower, z_upper, tie_z, pier_xs, chord=1.6, web=1.0):
    """One vertical N-truss plane in the (x, z) plane at t=0. Chords follow the two profile
    functions; verticals at every node; one diagonal per panel descending away from the nearest
    pier. Where the lower chord dips below `tie_z` the tie is a middle chord and the bay is split.
    Returns (chords, webs)."""
    chords, webs = [], []
    zb = [z_lower(x) for x in xs]
    zt = [z_upper(x) for x in xs]

    def P(x, z):
        return (x, 0.0, z)

    def near_first(i, j):
        di = min(abs(xs[i] - p) for p in pier_xs)
        dj = min(abs(xs[j] - p) for p in pier_xs)
        return (i, j) if di <= dj else (j, i)

    for i in range(len(xs)):
        if zt[i] - zb[i] > 0.5:
            webs.append(beam(P(xs[i], zb[i]), P(xs[i], zt[i]), web))
        if i + 1 == len(xs):
            break
        j = i + 1
        chords.append(beam(P(xs[i], zb[i]), P(xs[j], zb[j]), chord))
        if max(zt[i], zt[j]) - tie_z > 0.5 or abs(zt[i] - zb[i]) > 0.5:
            chords.append(beam(P(xs[i], zt[i]), P(xs[j], zt[j]), chord))
        n, f = near_first(i, j)
        lo_f = max(zb[f], tie_z)
        if zt[n] - lo_f > 1.0:
            webs.append(beam(P(xs[n], zt[n]), P(xs[f], lo_f), web))
        if zb[n] < tie_z - 0.5 and zb[f] < tie_z - 0.5:
            webs.append(beam(P(xs[n], zb[n]), P(xs[f], tie_z), web))
    return merge(chords), merge(webs)


def shape_lateral_bracing(xs, z_of, half_width, size=0.7, z_range=(-1e9, 1e9)):
    """Struts between two truss planes (t = +-half_width) at each node of the chord z_of(x), with
    X diagonals in every panel. Nodes whose height is outside z_range are left open."""
    out = []
    ok = [z_range[0] <= z_of(x) <= z_range[1] for x in xs]
    for i, x in enumerate(xs):
        if not ok[i]:
            continue
        z = z_of(x)
        out.append(beam((x, -half_width, z), (x, half_width, z), size))
        if i + 1 < len(xs) and ok[i + 1]:
            x2, z2 = xs[i + 1], z_of(xs[i + 1])
            out.append(beam((x, -half_width, z), (x2, half_width, z2), size * 0.8))
            out.append(beam((x, half_width, z), (x2, -half_width, z2), size * 0.8))
    return merge(out) if out else None


def shape_sway_frames(xs, z_low, z_high, half_width, size=0.6, min_height=8.0):
    """X frames in the cross-section plane at each node, between heights z_low(x) and z_high(x)
    (skipped where that is lower than min_height)."""
    out = []
    for x in xs:
        z0, z1 = z_low(x), z_high(x)
        if z1 - z0 < min_height:
            continue
        out.append(beam((x, -half_width, z0), (x, half_width, z1), size))
        out.append(beam((x, half_width, z0), (x, -half_width, z1), size))
        out.append(beam((x, -half_width, z0), (x, half_width, z0), size))
    return merge(out) if out else None


def shape_hangers(xs, z_top_of, z_bottom, half_width, size=0.3, min_length=2.0, pair_gap=0.0):
    """Vertical hangers in both truss planes from the chord z_top_of(x) down to z_bottom.
    pair_gap > 0 makes each hanging point a pair of hangers that far apart along the bridge."""
    out = []
    offsets = (-pair_gap / 2, pair_gap / 2) if pair_gap > 0 else (0.0,)
    for x in xs:
        z1 = z_top_of(x)
        if z1 - z_bottom < min_length:
            continue
        for sg in (-1, 1):
            for dx in offsets:
                out.append(beam((x + dx, sg * half_width, z_bottom), (x + dx, sg * half_width, z1), size))
    return merge(out)


# ------------------------------------------------------------------------------- L4 elements

def add_truss_arch(b, axis, s_centre):
    """The red steel: two truss planes, bracing, hangers and the two tie girders."""
    leg_run = sum(SIDE_PANELS[0][0] for _ in range(LEG_PANELS))
    z_lower, z_upper, info = arch_chord_profiles(MAIN_SPAN, SIDE_SPAN, ARCH_RISE, CROWN_DEPTH, PIER_DEPTH,
                                                 LEG_HEIGHT, TIE_GAP, END_RADIUS, leg_run)
    xs = truss_panel_nodes(MAIN_PANELS, SIDE_PANELS)
    half = MAIN_SPAN / 2
    chords, webs = shape_truss_plane(xs, z_lower, z_upper, -TIE_GAP, (-half, half))
    put = lambda m: axis.place(m, s=s_centre, on_deck=True)
    b.add("arch_chords", put(merge(translate(chords, 0, TRUSS_HALF, 0), translate(chords, 0, -TRUSS_HALF, 0))), RED, "structure")
    b.add("arch_webs", put(merge(translate(webs, 0, TRUSS_HALF, 0), translate(webs, 0, -TRUSS_HALF, 0))), RED, "structure")
    # bracing: keep 8 m headroom over the upper deck and the whole lower-deck storey free
    head = 8.0
    under = -TIE_GAP - 2.2
    brac = [shape_lateral_bracing(xs, z_upper, TRUSS_HALF, 0.7, (head, 1e9)),
            shape_lateral_bracing(xs, z_lower, TRUSS_HALF, 0.7, (head, 1e9)),
            shape_lateral_bracing(xs, z_lower, TRUSS_HALF, 0.7, (-1e9, under)),
            shape_sway_frames(xs, lambda x: max(z_lower(x), head), z_upper, TRUSS_HALF, 0.6, 9.0),
            shape_sway_frames(xs, z_lower, lambda x: under, TRUSS_HALF, 0.6, 9.0)]
    b.add("arch_bracing", put(merge([m for m in brac if m is not None])), RED_DARK, "structure")
    main_nodes = [x for x in xs if abs(x) < half - 1]
    b.add("hangers", put(shape_hangers(main_nodes, z_lower, -TIE_GAP, TRUSS_HALF, 0.26, pair_gap=1.0)), HANGER, "cable")
    end = info["end"]
    ties = []
    for sg in (-1, 1):
        ties.append(beam((-end, sg * TRUSS_HALF, -TIE_GAP), (end, sg * TRUSS_HALF, -TIE_GAP), 1.6, 1.5))
        ties.append(beam((-end, sg * TRUSS_HALF, -1.0), (end, sg * TRUSS_HALF, -1.0), 1.2, 1.3))
    b.add("tie_girders", put(merge(ties)), RED, "structure")
    return xs, z_lower, z_upper, info


def add_main_decks(b, axis, s_centre, xs, end):
    """Upper road deck (36.5 m, walkways outside the trusses) and lower deck (metro in the middle,
    road lanes at the sides) over the steel main bridge, with floor beams at the panel points."""
    L = 2 * end
    put = lambda m: axis.place(m, s=s_centre - end, on_deck=True)
    road_w = 2 * TRUSS_HALF - 2.0
    slab, kerbs, _ = shape_deck_with_barriers(L, road_w, 0.5, kerb_offsets=(-road_w / 2 + 0.3, 0.0, road_w / 2 - 0.3))
    b.add("deck_upper", put(slab), ASPHALT, "floor")
    walk_w = (UPPER_WIDTH - 2 * TRUSS_HALF) / 2 - 0.9
    walks, rails = [], []
    for sg in (-1, 1):
        tc = sg * (UPPER_WIDTH / 2 - walk_w / 2)
        walks.append(box(L, walk_w, 0.35, center=(L / 2, tc, -0.175)))
        rails.append(translate(shape_railing(L, 1.3, 8.0), 0, sg * (UPPER_WIDTH / 2 - 0.1), 0))
    b.add("deck_upper_walk", put(merge(walks)), WALK, "floor")
    low, low_kerbs, _ = shape_deck_with_barriers(L, LOWER_WIDTH - 1.8, 0.5, kerb_offsets=(-4.6, 4.6))
    b.add("deck_lower", put(translate(low, 0, 0, -TIE_GAP + 0.5)), WALK, "floor")
    b.add("barriers", put(merge(kerbs, translate(low_kerbs, 0, 0, -TIE_GAP + 0.5))), CONCRETE, "structure")
    for sg in (-1, 1):
        rails.append(translate(shape_railing(L, 1.2, 8.0), 0, sg * (TRUSS_HALF - 1.2), -TIE_GAP + 0.5))
    b.add("railings", put(merge(rails)), RAILING, "structure")
    beams = []
    for x in xs:
        beams.append(box(0.9, UPPER_WIDTH - 0.6, 1.3, center=(x + end, 0, -1.15)))
        beams.append(box(0.9, 2 * TRUSS_HALF, 1.5, center=(x + end, 0, -TIE_GAP - 0.5)))
    b.add("deck_beams", put(merge(beams)), RED_DARK, "structure")
    tracks = []
    for tc in (-2.4, 2.4):
        tracks.append(box(L, 3.0, 0.22, center=(L / 2, tc, -TIE_GAP + 0.61)))
    rails_steel = [box(L, 0.12, 0.16, center=(L / 2, tc + g, -TIE_GAP + 0.8)) for tc in (-2.4, 2.4) for g in (-0.72, 0.72)]
    b.add("rail_tracks", put(merge(tracks)), TRACKBED, "floor")
    b.add("rail_steel", put(merge(rails_steel)), RAIL, "structure")


def add_lamps(b, axis, s0, s1, spacing, offset, height=10.0):
    """Lamp posts on both edges of the upper roadway between stations s0 and s1."""
    out = []
    n = max(int((s1 - s0) // spacing), 1)
    for k in range(n + 1):
        s = s0 + k * (s1 - s0) / n
        for sg in (-1, 1):
            lamp = shape_lamp_post(height)
            lamp = rotate_z(lamp, 180.0 if sg > 0 else 0.0)
            out.append(axis.place(translate(lamp, s, sg * offset, 0), on_deck=True))
    b.add("lamps", merge(out), LAMP, "equipment")


def add_piers(b, axis, s_centre, info):
    """Main river piers under the middle supports and portal piers under the end supports."""
    half, end = MAIN_SPAN / 2, info["end"]
    mains, bearings, sides = [], [], []
    for sg in (-1, 1):
        s = s_centre + sg * half
        z_bearing = axis.deck_z(s) + info["z_support"] - 0.8
        z_top = z_bearing - 1.4
        z_bot = min(axis.ground_z(s), 0.0) - 1.0
        mains.append(axis.place(shape_main_pier(z_bot, z_top, TRUSS_HALF), s=s))
        for tg in (-1, 1):
            bearings.append(axis.place(box(4.0, 4.0, 1.5, center=(s, tg * TRUSS_HALF, z_top + 0.7))))
        s2 = s_centre + sg * end
        z_seat = axis.deck_z(s2) - TIE_GAP - 0.8 - 0.6
        sides.append(axis.place(shape_portal_pier(axis.ground_z(s2), [z_seat], TRUSS_HALF, column=(4.5, 5.0),
                                                  beam_depth=3.5, overhang=1.0, embed=2.0), s=s2))
        for tg in (-1, 1):
            bearings.append(axis.place(box(2.4, 2.4, 0.8, center=(s2, tg * TRUSS_HALF, z_seat + 0.3))))
    b.add("pier_main", merge(mains), CONCRETE, "structure")
    b.add("pier_side", merge(sides), CONCRETE, "structure")
    b.add("pier_bearings", merge(bearings), CAP, "structure")


def lower_deck_reach(axis, s_from, s_to, gap, step=5.0):
    """Walk from s_from towards s_to and return the station where the ground comes up to the
    lower deck (gap below the deck line); s_to if it never does."""
    n = int(abs(s_to - s_from) // step)
    d = 1.0 if s_to > s_from else -1.0
    for k in range(n + 1):
        s = s_from + d * k * step
        if axis.ground_z(s) >= axis.deck_z(s) - gap - 0.5:
            return s
    return s_to


def add_double_deck_approach(b_lists, axis, s_bridge, s_end, gap, upper_width, lower_width, span,
                             half_spacing, upper_depth=2.6, lower_depth=2.2):
    """Concrete approach viaduct from the end of the steel bridge (s_bridge) to the end of the path
    (s_end): upper road girder all the way, lower girder until the ground meets it, two-column
    piers every `span` wherever the ground is at least 3 m under the soffit, an abutment at the end
    and a portal where the lower deck runs into the hillside. Appends to the lists in b_lists."""
    d = 1.0 if s_end > s_bridge else -1.0
    s_lo, s_hi = min(s_bridge, s_end), max(s_bridge, s_end)
    up = shape_box_girder(s_hi - s_lo, upper_width, upper_width * 0.62, upper_width * 0.5, upper_depth)
    b_lists["upper"].append(axis.place(up, s=s_lo, on_deck=True))
    s_low_end = lower_deck_reach(axis, s_bridge, s_end, gap)
    l_lo, l_hi = min(s_bridge, s_low_end), max(s_bridge, s_low_end)
    low = shape_box_girder(l_hi - l_lo, lower_width, lower_width * 0.7, lower_width * 0.6, lower_depth)
    b_lists["lower"].append(axis.place(low, s=l_lo, z=-gap + 0.5, on_deck=True))
    for tc in (-2.4, 2.4):
        b_lists["tracks"].append(axis.place(box(l_hi - l_lo, 3.0, 0.22, center=((l_hi - l_lo) / 2, tc, -gap + 0.61)), s=l_lo, on_deck=True))
    rails = [translate(shape_railing(s_hi - s_lo, 1.3, 8.0), 0, sg * (upper_width / 2 - 0.1), 0) for sg in (-1, 1)]
    b_lists["railings"].append(axis.place(merge(rails), s=s_lo, on_deck=True))
    kerbs = [box(s_hi - s_lo, 0.45, 0.9, center=((s_hi - s_lo) / 2, t, 0.45)) for t in (-upper_width / 2 + 4.2, 0.0, upper_width / 2 - 4.2)]
    # The two footways continue along the concrete approaches outside the traffic barriers.
    for side in (-1, 1):
        width = 3.75
        tread = box(s_hi - s_lo, width, .17, center=((s_hi-s_lo)/2, side*(upper_width/2-width/2), .085))
        b_lists["walk"].append(axis.place(tread, s=s_lo, on_deck=True))
    b_lists["asphalt"].append(axis.place(box(s_hi - s_lo, upper_width - 9.0, 0.12, center=((s_hi - s_lo) / 2, 0, 0.06)), s=s_lo, on_deck=True))
    b_lists["barriers"].append(axis.place(merge(kerbs), s=s_lo, on_deck=True))
    low_rails = [translate(shape_railing(l_hi - l_lo, 1.2, 8.0), 0, sg * (lower_width / 2 - 0.2), -gap + 0.5) for sg in (-1, 1)]
    b_lists["railings"].append(axis.place(merge(low_rails), s=l_lo, on_deck=True))
    k = 1
    while abs(k * span) < abs(s_end - s_bridge) - 0.4 * span:
        s = s_bridge + d * k * span
        k += 1
        g = axis.ground_z(s)
        z_up = axis.deck_z(s) - upper_depth
        if z_up - g < 3.0:
            continue
        soffits = [z_up]
        if (s - s_bridge) * d < (s_low_end - s_bridge) * d - 2.0:
            soffits.append(axis.deck_z(s) - gap + 0.5 - lower_depth)
        b_lists["piers"].append(axis.place(shape_portal_pier(g, soffits, half_spacing), s=s))
    # abutment at the end of the path and tunnel-mouth portal for the lower deck
    z_end = axis.deck_z(s_end)
    b_lists["abutments"].append(axis.place(box(10.0, upper_width + 3.0, 9.0, center=(s_end - d * 5.0, 0, z_end - 4.8))))
    zl = axis.deck_z(s_low_end) - gap + 0.5
    portal = [box(5.0, 2.0, 9.5, center=(s_low_end, sg * (lower_width / 2 + 1.0), zl + 3.2)) for sg in (-1, 1)]
    portal.append(box(5.0, lower_width + 4.0, 2.0, center=(s_low_end, 0, zl + 7.0)))
    b_lists["abutments"].append(axis.place(merge(portal)))
    b_lists["portal_dark"].append(axis.place(box(0.6, lower_width, 6.0, center=(s_low_end + d * 2.0, 0, zl + 3.0))))


def shape_metro_train(cars=6, car_length=22.8, width=3.0, height=3.7, gap=0.6):
    """Metro train centred on the origin, running along +s, wheels at z=0.
    Returns (bodies, window band, colour stripe)."""
    bodies, glass, stripe = [], [], []
    total = cars * car_length + (cars - 1) * gap
    for k in range(cars):
        c = -total / 2 + car_length / 2 + k * (car_length + gap)
        bodies.append(box(car_length, width, height - 0.5, center=(c, 0, 0.5 + (height - 0.5) / 2)))
        bodies.append(box(car_length * 0.8, width * 0.7, 0.5, center=(c, 0, 0.25)))
        for sg in (-1, 1):
            glass.append(box(car_length - 2.4, 0.06, 1.0, center=(c, sg * (width / 2 + 0.02), 2.35)))
            stripe.append(box(car_length - 0.4, 0.06, 0.35, center=(c, sg * (width / 2 + 0.02), 1.35)))
    return merge(bodies), merge(glass), merge(stripe)


def add_metro_train(b, axis, s, t, z_rel, travel):
    """A Loop-line train on the lower deck with a prismatic joint along the bridge."""
    body, glass, stripe = shape_metro_train()
    put = lambda m: axis.place(m, s=s, t=t, z=z_rel, on_deck=True)
    b.add("metro_train", put(body), TRAIN, "vehicle")
    b.add("metro_train_glass", put(glass), TRAIN_GLASS, "glass", parent="metro_train")
    b.add("metro_train_stripe", put(stripe), TRAIN_STRIPE, "ornament", parent="metro_train")
    origin = axis.place(box(0.1, 0.1, 0.1), s=s, t=t, z=z_rel, on_deck=True).centroid
    b.joint("metro_run", "prismatic", "metro_train", origin, axis.direction3(), -travel, travel)


# ------------------------------------------------------------------------------- program

def build_building(spec):
    b = Building(spec)
    axis = BridgeAxis(spec["site"]["path"])
    xs, z_lower, z_upper, info = add_truss_arch(b, axis, S_CENTRE)
    end = info["end"]
    add_main_decks(b, axis, S_CENTRE, xs, end)
    add_piers(b, axis, S_CENTRE, info)
    lists = {k: [] for k in ("upper", "lower", "tracks", "railings", "barriers", "piers", "abutments", "portal_dark", "asphalt", "walk")}
    add_double_deck_approach(lists, axis, S_CENTRE - end, 0.0, TIE_GAP, UPPER_WIDTH, LOWER_WIDTH, APPROACH_SPAN, 11.0)
    add_double_deck_approach(lists, axis, S_CENTRE + end, axis.length, TIE_GAP, UPPER_WIDTH, LOWER_WIDTH, APPROACH_SPAN, 11.0)
    b.add("approach_deck_upper", merge(lists["upper"]), CONCRETE, "floor")
    b.add("approach_deck_lower", merge(lists["lower"]), CONCRETE, "floor")
    b.add("approach_walk", merge(lists["walk"]), WALK, "floor")
    b.add("approach_asphalt", merge(lists["asphalt"]), ASPHALT, "floor")
    b.add("approach_tracks", merge(lists["tracks"]), TRACKBED, "floor")
    b.add("approach_railings", merge(lists["railings"]), RAILING, "structure")
    b.add("approach_barriers", merge(lists["barriers"]), CONCRETE, "structure")
    b.add("approach_piers", merge(lists["piers"]), CONCRETE, "structure")
    b.add("abutments", merge(lists["abutments"]), CAP, "structure")
    b.add("portal_dark", merge(lists["portal_dark"]), PORTAL_DARK, "wall")
    add_lamps(b, axis, 20.0, axis.length - 20.0, 46.0, TRUSS_HALF + 1.3)
    add_metro_train(b, axis, S_CENTRE - 120.0, 2.4, -TIE_GAP + 0.75, 330.0)
    return b


def run_tests(b):
    axis = BridgeAxis(b.spec["site"]["path"])
    for name in ("arch_chords", "arch_webs", "arch_bracing", "hangers", "tie_girders", "deck_upper",
                 "deck_lower", "pier_main", "pier_side", "approach_piers", "metro_train"):
        assert name in b.parts, name
    # crown: upper deck at mid-span + 89.52 m (142 m above the middle support)
    crown = axis.deck_z(S_CENTRE) + (ARCH_RISE + CROWN_DEPTH - LEG_HEIGHT - TIE_GAP)
    top = b.parts["arch_chords"].mesh.bounds[1][2]
    assert abs(top - crown) < 2.0, (top, crown)
    # the main piers stand on the river bed and are 552 m apart
    pm = b.parts["pier_main"].mesh
    assert pm.bounds[0][2] <= -6.0
    along = (pm.vertices[:, :2] - axis.a) @ axis.u
    east, west = along[along < S_CENTRE], along[along > S_CENTRE]
    assert abs(((west.max() + west.min()) / 2 - (east.max() + east.min()) / 2) - MAIN_SPAN) < 1.0
    # steel main bridge is 932 m long
    tg = b.parts["tie_girders"].mesh
    al = (tg.vertices[:, :2] - axis.a) @ axis.u
    assert abs((al.max() - al.min()) - (MAIN_SPAN + 2 * SIDE_SPAN)) < 3.0
    assert "metro_run" in b.joints
    assert b.triangle_count() < 120000
