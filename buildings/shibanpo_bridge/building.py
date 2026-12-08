"""Chongqing Yangtze River Bridge at Shibanpo (重庆长江大桥, 1980) and its parallel second bridge
(复线桥, 2006).

Old bridge: prestressed concrete T-frames with 35 m suspended spans, 8 openings, longest 174 m.
Second bridge: continuous rigid frame whose 330 m main span has a steel box in the middle.
Four cast-aluminium statues (Spring, Summer, Autumn, Winter) stand at the bridgeheads.
A structure, not a building: everything is laid out in the bridge frame (s along site.path from
its first point, t to the left, z up, z=0 = river surface).
"""
from cityagent.sdk import *
import math
import numpy as np

OLD_CONCRETE = hex_color("#b8b3a6")
NEW_CONCRETE = hex_color("#c6c3b9")
STEEL_BOX = hex_color("#aeb4b8")
PIER = hex_color("#b0aca1")
CAP = hex_color("#9e9a90")
ASPHALT = hex_color("#4a4d52")
WALK = hex_color("#9a9b98")
KERB = hex_color("#cfccc2")
RAILING = hex_color("#d5d3cb")
LAMP = hex_color("#8b9096")
LINE = hex_color("#e4e2da")
ALUMINIUM = hex_color("#c9ccce")
STONE = hex_color("#a79f90")
JOINT = hex_color("#2f3033")

# ---- facts this program commits to (facts.json) ------------------------------------------------
OLD_T, NEW_T = -12.2, 13.2                 # deck centres (old = east, new = west / upstream)
OLD_WIDTH, NEW_WIDTH = 21.0, 19.0
# old bridge: (station, arm length, root depth) of the seven T-frames, from the south
OLD_FRAMES = ((104.5, 69.5, 11.0), (278.5, 69.5, 11.0), (434.5, 51.5, 8.2), (572.5, 51.5, 8.2),
              (710.5, 51.5, 8.2), (848.5, 51.5, 8.2), (986.5, 51.5, 8.2))
OLD_TIP_DEPTH = 3.2
SUSPENDED_SPAN = 35.0
OLD_BOX_OFFSET, OLD_BOX_WIDTH = 5.3, 5.6   # two single-cell boxes under one slab
# second bridge: supports (station, girder depth there, twin-leg pier?) from the south
NEW_SUPPORTS = ((0.0, 4.5, False), (104.5, 16.0, True), (434.5, 16.0, True), (572.5, 8.0, False),
                (710.5, 8.0, False), (848.5, 8.0, False), (986.5, 8.0, False), (None, 3.6, False))
NEW_MAIN = (104.5, 434.5)                  # the 330 m span
NEW_MAIN_MID_DEPTH = 4.5
STEEL_LENGTH = 108.0
NEW_MID_DEPTH = 3.6
NEW_BOX_WIDTH = 10.0
STATUE_OFFSET = 25.4                       # statues outside the pair of decks
STATUE_LENGTH = 8.0
PLINTH_ABOVE_DECK = 4.5
LAMP_SPACING = 38.0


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


# ------------------------------------------------------------------------------- L5 helpers

def shape_sweep(stations, rings):
    """Solid through cross-section rings [(t, z), ...] (same point count) set at stations s.
    Local frame: s along the bridge, t across, z up."""
    m = loft([(r, s) for s, r in zip(stations, rings)])
    v = np.asarray(m.vertices)
    m.vertices = np.column_stack([v[:, 2], v[:, 0], v[:, 1]])
    return m


def shape_haunched_girder(length, top_width, box_width, soffit_width, depth_start, depth_end, depth_min,
                          flat=None, power=1.8, slab=0.3, n=14):
    """Variable-depth box girder for one span, s from 0 to length, top of slab at z=0.
    Depth is depth_start at s=0, depth_end at s=length and depth_min over the range `flat`
    (default: a single point at mid-span); the soffit follows a power curve in between.
    flat=(length, length) or (0, 0) gives a single cantilever arm.
    Returns (slab, box): the deck slab and the box below it."""
    x0, x1 = (length / 2, length / 2) if flat is None else flat

    def depth(x):
        if x < x0 - 1e-6:
            return depth_min + (depth_start - depth_min) * ((x0 - x) / x0) ** power
        if x > x1 + 1e-6 and length - x1 > 1e-6:
            return depth_min + (depth_end - depth_min) * min((x - x1) / (length - x1), 1.0) ** power
        return depth_min

    st = []
    if x0 > 1e-6:
        st += list(np.linspace(0.0, x0, n + 1))
    if x1 - x0 > 1e-6:
        st += [x0, x1]
    if length - x1 > 1e-6:
        st += list(np.linspace(x1, length, n + 1))
    st = sorted(set(min(max(round(float(x), 4), 0.0), length) for x in st))
    slab_ring = [(-top_width / 2, -slab), (top_width / 2, -slab), (top_width / 2, 0), (-top_width / 2, 0)]
    rings = [[(-soffit_width / 2, -depth(x)), (soffit_width / 2, -depth(x)), (box_width / 2, -slab), (-box_width / 2, -slab)]
             for x in st]
    return shape_sweep([0.0, length], [slab_ring] * 2), shape_sweep(st, rings)


def shape_twin_leg_pier(z_base, z_top, width, leg_thickness, leg_spacing):
    """Double thin-wall pier at s=0, t=0: two wall leaves `leg_spacing` apart (centre to centre)
    along the bridge, each `width` across and `leg_thickness` thick, from z_base to z_top."""
    return merge([box(leg_thickness, width, z_top - z_base, center=(sg * leg_spacing / 2, 0, (z_top + z_base) / 2))
                  for sg in (-1, 1)])


def shape_hollow_pier(z_base, z_top, width, thickness, corner_power=6.0):
    """Constant-section box pier at s=0, t=0 (`thickness` along the bridge, `width` across) with
    softened corners."""
    return extrude(ring(thickness / 2, width / 2, 24, power=corner_power), z_top - z_base, z_base)


def shape_pile_cap(length, width, z_bottom, z_top, n=10):
    """Stadium-shaped pile cap at the origin: `length` along the bridge, `width` across (rounded
    noses up- and downstream)."""
    r = length / 2
    c = max(width / 2 - r, 0.0)
    pts = [(r * math.cos(math.pi * k / n), c + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    pts += [(-r * math.cos(math.pi * k / n), -c - r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    return extrude(pts, z_top - z_bottom, z_bottom)


def shape_railing(length, height=1.2, post_spacing=6.0, rail=0.12, post=0.14):
    """Open railing running from s=0 to s=length at t=0: top rail, mid rail and posts, standing on z=0."""
    parts = [box(length, rail, rail, center=(length / 2, 0, height - rail / 2)),
             box(length, rail * 0.7, rail * 0.7, center=(length / 2, 0, height * 0.5))]
    n = max(int(round(length / post_spacing)), 1)
    for k in range(n + 1):
        parts.append(box(post, post, height, center=(k * length / n, 0, height / 2)))
    return merge(parts)


def shape_lamp_post(height=10.0, arm=2.2, pole=0.22):
    """Street lamp standing on z=0 at the origin, arm reaching towards +t."""
    return merge(box(pole, pole, height, center=(0, 0, height / 2)),
                 box(pole * 0.8, arm, pole * 0.8, center=(0, arm / 2, height - 0.1)),
                 box(0.5, 0.9, 0.18, center=(0, arm, height - 0.25)))


def shape_deck_furniture(length, width, walks=(2.5, 2.5), lanes=4, kerb=(0.45, 0.85), rail_height=1.2,
                         post_spacing=6.0):
    """Surface of one deck, s from 0 to length, centred on t=0, standing on z=0: asphalt, raised
    walkways of the given widths on the -t and +t edges (0 = a solid kerb barrier instead), outer
    railings on walkway edges and lane lines. Returns dict asphalt / walk / kerbs / railing / lines."""
    half = width / 2
    edges = {-1: walks[0], 1: walks[1]}
    lo = -half + (walks[0] if walks[0] > 0 else kerb[0])
    hi = half - (walks[1] if walks[1] > 0 else kerb[0])
    road_w, road_c = hi - lo, (hi + lo) / 2
    walk, kerbs, rails = [], [], []
    for side, w in edges.items():
        if w > 0:
            walk.append(box(length, w, 0.3, center=(length / 2, side * (half - w / 2), 0.15)))
            kerbs.append(box(length, 0.3, 0.55, center=(length / 2, side * (half - w - 0.15), 0.275)))
            rails.append(translate(shape_railing(length, rail_height, post_spacing), 0, side * (half - 0.12), 0.3))
        else:
            kerbs.append(box(length, kerb[0], kerb[1], center=(length / 2, side * (half - kerb[0] / 2), kerb[1] / 2)))
    lane = road_w / lanes
    lines = [box(length, 0.15, 0.03, center=(length / 2, lo + k * lane, 0.115)) for k in range(1, lanes)]
    return {"asphalt": box(length, road_w, 0.1, center=(length / 2, road_c, 0.05)),
            "walk": merge(walk) if walk else None, "kerbs": merge(kerbs),
            "railing": merge(rails) if rails else None, "lines": merge(lines)}


# ------------------------------------------------------------------------------- statues

def shape_plinth(length, width, height, cap=0.5):
    """Stone plinth standing on z=0: battered shaft with a projecting cap."""
    base = [(-length / 2 * 1.08, -width / 2 * 1.12), (length / 2 * 1.08, -width / 2 * 1.12),
            (length / 2 * 1.08, width / 2 * 1.12), (-length / 2 * 1.08, width / 2 * 1.12)]
    top = [(-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2)]
    return merge(loft([(base, 0.0), (top, height - cap)]),
                 box(length + 0.5, width + 0.5, cap, center=(0, 0, height - cap / 2)))


def shape_season_figure(length=8.0, lift=22.0, arm_front=35.0, arm_back=-150.0, knee=25.0, attribute=None,
                        base_height=0.11):
    """Stylised horizontal human figure (the bridgehead statues are flying / reclining nudes about
    `length` long): head towards +x, lying on a low wave-like base that stands on z=0.
    lift = how far the torso is raised (degrees), arm_front / arm_back = arm directions in the
    x-z plane (degrees from +x), knee = bend of the upper leg. attribute: None, 'flower',
    'sheaf' or 'branch' held in the front hand. base_height = height of the base as a fraction of length."""
    L = length
    r_t, r_leg, r_arm = 0.085 * L, 0.052 * L, 0.036 * L
    hip = np.array([-0.08 * L, 0.0, base_height * L + 0.03 * L])
    d = np.array([math.cos(math.radians(lift)), 0.0, math.sin(math.radians(lift))])
    chest = hip + 0.2 * L * d
    shoulder = hip + 0.31 * L * d
    head = shoulder + 0.085 * L * np.array([math.cos(math.radians(lift + 20)), 0.0, math.sin(math.radians(lift + 20))])
    parts = []
    torso = scale(sphere(1.0, subdivisions=2), 0.19 * L, r_t * 1.25, r_t)
    torso = translate(rotate(torso, -lift, (0, 1, 0)), *((hip + shoulder) / 2))
    parts.append(torso)
    parts.append(sphere(r_t * 1.05, center=hip, subdivisions=1))
    parts.append(sphere(0.055 * L, center=head, subdivisions=2))
    parts.append(tube([shoulder, head], r_arm * 1.1, sections=8))
    # legs trailing behind; the upper one bent at the knee
    for side, bend in ((-1, 0.0), (1, knee)):
        h = hip + np.array([0, side * 0.045 * L, 0])
        a = math.radians(180.0 - bend)
        kn = h + 0.24 * L * np.array([math.cos(a), 0, math.sin(a) * 0.9 - 0.02])
        a2 = math.radians(180.0 + bend * 0.8)
        ft = kn + 0.25 * L * np.array([math.cos(a2), 0, math.sin(a2) * 0.6])
        parts.append(tube([h, kn], r_leg, sections=8))
        parts.append(tube([kn, ft], r_leg * 0.8, sections=8))
        parts.append(sphere(r_leg * 1.05, center=kn, subdivisions=1))
        parts.append(sphere(r_leg * 0.9, center=ft, subdivisions=1))
    # arms
    hand_front = None
    for side, ang in ((1, arm_front), (-1, arm_back)):
        sh = shoulder + np.array([0, side * 0.085 * L, 0])
        a = math.radians(ang)
        el = sh + 0.15 * L * np.array([math.cos(a), 0, math.sin(a)])
        a2 = math.radians(ang + (25.0 if side > 0 else -20.0))
        hd = el + 0.14 * L * np.array([math.cos(a2), 0, math.sin(a2)])
        parts.append(tube([sh, el, hd], r_arm, sections=8))
        parts.append(sphere(r_arm * 1.3, center=hd, subdivisions=1))
        parts.append(sphere(r_arm * 1.25, center=sh, subdivisions=1))
        if side > 0:
            hand_front = hd
    if attribute == "flower":
        for k in range(5):
            a = 2 * math.pi * k / 5
            parts.append(sphere(0.025 * L, center=hand_front + 0.035 * L * np.array([math.cos(a), math.sin(a), 0.6]), subdivisions=1))
    elif attribute == "sheaf":
        parts.append(tube([hand_front + np.array([-0.08 * L, 0, -0.02 * L]), hand_front + np.array([0.1 * L, 0, 0.06 * L])], 0.035 * L, sections=8))
    elif attribute == "branch":
        parts.append(tube([hand_front, hand_front + np.array([0.12 * L, 0, 0.1 * L])], 0.012 * L, sections=6))
        parts.append(sphere(0.04 * L, center=hand_front + np.array([0.13 * L, 0, 0.11 * L]), subdivisions=1))
    # low base (wave / cloud) carrying the hips and legs
    parts.append(scale(sphere(1.0, subdivisions=2), 0.42 * L, 0.16 * L, base_height * L, about=(0, 0, 0)))
    m = merge(parts)
    m = translate(m, -0.18 * L, 0, 0)
    keep = m.vertices[:, 2] < 0                         # flatten the underside of the base onto z=0
    v = m.vertices.copy()
    v[keep, 2] = 0.0
    m.vertices = v
    return m


def add_season_statues(b, axis, offset, plinth_above_deck, length):
    """Four bridgehead statues on stone plinths, two at each end, outside the pair of decks."""
    poses = {"spring": dict(lift=28.0, arm_front=55.0, arm_back=-160.0, knee=30.0, attribute="flower"),
             "summer": dict(lift=14.0, arm_front=10.0, arm_back=-170.0, knee=12.0, attribute=None),
             "autumn": dict(lift=24.0, arm_front=30.0, arm_back=-140.0, knee=28.0, attribute="sheaf"),
             "winter": dict(lift=32.0, arm_front=70.0, arm_back=-120.0, knee=18.0, attribute="branch")}
    places = (("summer", 9.0, -1), ("autumn", 9.0, 1), ("spring", axis.length - 9.0, 1), ("winter", axis.length - 9.0, -1))
    plinths = []
    for name, s, side in places:
        t = side * offset
        z_top = axis.deck_z(s) + plinth_above_deck
        z_base = axis.ground_z(s) - 6.0
        plinths.append(axis.place(shape_plinth(length * 0.95, 3.2, z_top - z_base), s=s, t=t, z=z_base))
        fig = shape_season_figure(length, **poses[name])
        if s > axis.length / 2:
            fig = rotate_z(fig, 180.0)                    # heads point towards the river
        b.add("statue_" + name, axis.place(fig, s=s, t=t, z=z_top), ALUMINIUM, "ornament")
    b.add("statue_plinths", merge(plinths), STONE, "ornament")


# ------------------------------------------------------------------------------- L4 elements

def pier_base(axis, s):
    """(cap bottom, cap top) for a pier at station s: on the river bed in water, in the ground on land."""
    g = axis.ground_z(s)
    return (min(g, 0.0) - 1.0, 1.5) if g <= 0 else (g - 3.0, g + 0.6)


def add_t_frame_bridge(b, axis, t_c, frames, width, tip_depth, suspended, box_offset, box_width):
    """Old bridge: at every frame station a hollow pier carrying two balanced cantilever arms
    (two single-cell boxes under one slab); the gaps between arm tips and to the abutments are
    closed by suspended spans, drawn a little shallower so the hinges read."""
    boxes, hung, slabs, piers, caps = [], [], [], [], []
    tips = [0.0]
    for s, arm, root in frames:
        _, g0 = shape_haunched_girder(arm, width, box_width, box_width - 0.6, tip_depth, root, tip_depth, flat=(0.0, 0.0), power=1.6)
        _, g1 = shape_haunched_girder(arm, width, box_width, box_width - 0.6, root, tip_depth, tip_depth, flat=(arm, arm), power=1.6)
        for off in (-box_offset, box_offset):
            boxes.append(axis.place(g0, s=s - arm, t=t_c + off, on_deck=True))
            boxes.append(axis.place(g1, s=s, t=t_c + off, on_deck=True))
        tips += [s - arm, s + arm]
        z0, z1 = pier_base(axis, s)
        z_top = axis.deck_z(s) - root + 0.4
        piers.append(axis.place(shape_hollow_pier(z1 - 0.2, z_top, 2 * box_offset + box_width - 1.0, 6.0), s=s, t=t_c))
        caps.append(axis.place(shape_pile_cap(13.0, 2 * box_offset + box_width + 6.0, z0, z1), s=s, t=t_c))
    tips.append(axis.length)
    for s0, s1 in zip(tips[0::2], tips[1::2]):
        if s1 - s0 < 1.0:
            continue
        _, g = shape_haunched_girder(s1 - s0 - 0.6, width, box_width - 0.4, box_width - 0.8, tip_depth - 0.5, tip_depth - 0.5, tip_depth - 0.5, n=1)
        for off in (-box_offset, box_offset):
            hung.append(axis.place(g, s=s0 + 0.3, t=t_c + off, on_deck=True))
    slabs.append(axis.place(box(axis.length, width, 0.35, center=(axis.length / 2, 0, -0.175)), t=t_c, on_deck=True))
    joints = [axis.place(box(0.6, width - 5.6, 0.05, center=(s, 0, 0.12)), t=t_c, on_deck=True) for s in tips[1:-1]]
    b.add("old_expansion_joints", merge(joints), JOINT, "ornament")
    b.add("old_piers", merge(piers), PIER, "structure")
    b.add("old_girder", merge(boxes), OLD_CONCRETE, "structure")
    b.add("old_suspended_spans", merge(hung), OLD_CONCRETE, "structure")
    b.add("old_slab", merge(slabs), OLD_CONCRETE, "floor")
    return caps


def add_rigid_frame_bridge(b, axis, t_c, supports, main, main_mid_depth, steel_length, mid_depth, width, box_width):
    """Second bridge: haunched box girders between the supports; the main span is two concrete
    cantilevers closed by a steel box of `steel_length`; twin-leg piers where flagged."""
    girders, steel, piers, caps = [], [], [], []
    sup = [(axis.length if s is None else s, d, twin) for s, d, twin in supports]
    for k, ((s0, d0, _), (s1, d1, _)) in enumerate(zip(sup[:-1], sup[1:])):
        L = s1 - s0
        if (s0, s1) == tuple(main):
            arm = (L - steel_length) / 2
            _, g0 = shape_haunched_girder(arm, width, box_width, box_width - 1.0, d0, main_mid_depth, main_mid_depth, flat=(arm, arm))
            _, g1 = shape_haunched_girder(arm, width, box_width, box_width - 1.0, main_mid_depth, d1, main_mid_depth, flat=(0.0, 0.0))
            girders.append(axis.place(g0, s=s0, t=t_c, on_deck=True))
            girders.append(axis.place(g1, s=s1 - arm, t=t_c, on_deck=True))
            _, gs = shape_haunched_girder(steel_length, width, box_width, box_width - 1.0, main_mid_depth, main_mid_depth, main_mid_depth, n=1)
            steel.append(axis.place(gs, s=s0 + arm, t=t_c, on_deck=True))
            continue
        if 0 < k < len(sup) - 2:                           # interior span: haunch at both ends
            _, g = shape_haunched_girder(L, width, box_width, box_width - 1.0, d0, d1, mid_depth)
        elif k > 0:                                        # end span falling to the abutment
            _, g = shape_haunched_girder(L, width, box_width, box_width - 1.0, d0, d1, d1, flat=(L - 18.0, L))
        else:
            _, g = shape_haunched_girder(L, width, box_width, box_width - 1.0, d0, d1, d0, flat=(0.0, 18.0))
        girders.append(axis.place(g, s=s0, t=t_c, on_deck=True))
    for s, d, twin in sup[1:-1]:
        z0, z1 = pier_base(axis, s)
        z_top = axis.deck_z(s) - d + 0.4
        if twin:
            piers.append(axis.place(shape_twin_leg_pier(z1 - 0.2, z_top, box_width - 0.6, 2.8, 9.0), s=s, t=t_c))
            caps.append(axis.place(shape_pile_cap(18.0, box_width + 7.0, z0, z1), s=s, t=t_c))
        else:
            piers.append(axis.place(shape_hollow_pier(z1 - 0.2, z_top, box_width - 0.8, 5.0), s=s, t=t_c))
            caps.append(axis.place(shape_pile_cap(12.0, box_width + 5.0, z0, z1), s=s, t=t_c))
    b.add("new_girder", merge(girders), NEW_CONCRETE, "structure")
    b.add("new_steel_box", merge(steel), STEEL_BOX, "structure")
    b.add("new_slab", axis.place(box(axis.length, width, 0.35, center=(axis.length / 2, 0, -0.175)), t=t_c, on_deck=True), NEW_CONCRETE, "floor")
    b.add("new_piers", merge(piers), PIER, "structure")
    return caps


def add_deck_surfaces(b, axis, decks):
    """Road surface, walkways, kerbs, railings, lane lines and lamps. decks = [(t centre, width,
    (walk on -t, walk on +t))]."""
    acc = {k: [] for k in ("asphalt", "walk", "kerbs", "railing", "lines")}
    lamps = []
    L = axis.length
    n = int((L - 20.0) // LAMP_SPACING)
    for t_c, width, walks in decks:
        f = shape_deck_furniture(L, width, walks)
        for k, m in f.items():
            if m is not None:
                acc[k].append(axis.place(m, t=t_c, on_deck=True))
        for k in range(n + 1):
            s = 10.0 + k * (L - 20.0) / n
            for side in (-1, 1):
                w = walks[0] if side < 0 else walks[1]
                lamp = rotate_z(shape_lamp_post(10.0, 2.4), 180.0 if side > 0 else 0.0)
                lamps.append(axis.place(translate(lamp, s, t_c + side * (width / 2 - max(w, 0.45) - 0.1), 0.0), on_deck=True))
    b.add("deck_asphalt", merge(acc["asphalt"]), ASPHALT, "floor")
    b.add("sidewalks", merge(acc["walk"]), WALK, "floor")
    b.add("barriers", merge(acc["kerbs"]), KERB, "structure")
    b.add("railings", merge(acc["railing"]), RAILING, "structure")
    b.add("lane_lines", merge(acc["lines"]), LINE, "ornament")
    b.add("lamps", merge(lamps), LAMP, "equipment")


def add_abutments(b, axis, half_width):
    """Abutment blocks under both decks at the two ends, wide enough to carry the statue plinths."""
    out = []
    for s_end, d in ((0.0, 1.0), (axis.length, -1.0)):
        z = axis.deck_z(s_end)
        out.append(axis.place(box(16.0, 2 * half_width, 11.0, center=(s_end + d * 6.0, 0, z - 5.9))))
    b.add("abutments", merge(out), CAP, "structure")


# ------------------------------------------------------------------------------- program

def build_building(spec):
    b = Building(spec)
    axis = BridgeAxis(spec["site"]["path"])
    caps = add_t_frame_bridge(b, axis, OLD_T, OLD_FRAMES, OLD_WIDTH, OLD_TIP_DEPTH, SUSPENDED_SPAN,
                              OLD_BOX_OFFSET, OLD_BOX_WIDTH)
    caps += add_rigid_frame_bridge(b, axis, NEW_T, NEW_SUPPORTS, NEW_MAIN, NEW_MAIN_MID_DEPTH, STEEL_LENGTH,
                                   NEW_MID_DEPTH, NEW_WIDTH, NEW_BOX_WIDTH)
    b.add("pile_caps", merge(caps), CAP, "structure")
    add_deck_surfaces(b, axis, [(OLD_T, OLD_WIDTH, (2.5, 2.5)), (NEW_T, NEW_WIDTH, (0.0, 2.5))])
    add_abutments(b, axis, STATUE_OFFSET + 3.0)
    add_season_statues(b, axis, STATUE_OFFSET, PLINTH_ABOVE_DECK, STATUE_LENGTH)
    return b


def run_tests(b):
    axis = BridgeAxis(b.spec["site"]["path"])
    for name in ("old_girder", "old_suspended_spans", "old_piers", "new_girder", "new_steel_box", "new_piers",
                 "statue_spring", "statue_summer", "statue_autumn", "statue_winter"):
        assert name in b.parts, name
    # the old bridge's openings: 104.5 + 174 + 156 + 4 x 138 + 86.5 (the last one to the path end)
    st = [0.0] + [f[0] for f in OLD_FRAMES] + [axis.length]
    spans = [round(b_ - a_, 1) for a_, b_ in zip(st[:-1], st[1:])]
    assert spans[:7] == [104.5, 174.0, 156.0, 138.0, 138.0, 138.0, 138.0], spans
    assert abs(spans[7] - 86.5) < 1.0, spans
    # every gap between cantilever tips is a 35 m suspended span
    tips = [0.0]
    for s, arm, _ in OLD_FRAMES:
        tips += [s - arm, s + arm]
    tips.append(axis.length)
    for a_, b_ in zip(tips[0::2], tips[1::2]):
        assert abs((b_ - a_) - SUSPENDED_SPAN) < 1.0, (a_, b_)
    # second bridge: 330 m main span with a 108 m steel box in the middle
    assert abs((NEW_MAIN[1] - NEW_MAIN[0]) - 330.0) < 0.1
    sb = b.parts["new_steel_box"].mesh
    al = (sb.vertices[:, :2] - axis.a) @ axis.u
    assert abs((al.max() - al.min()) - STEEL_LENGTH) < 0.5
    assert abs((al.max() + al.min()) / 2 - sum(NEW_MAIN) / 2) < 0.5
    # second bridge is upstream (left of the south-to-north path = west) of the old one
    def across(name):
        return float(((b.parts[name].mesh.vertices[:, :2] - axis.a) @ axis.n).mean())
    assert across("new_girder") > 0 > across("old_girder")
    assert b.parts["pile_caps"].mesh.bounds[0][2] <= -6.0
    assert b.triangle_count() < 120000
