"""Nanjimen Rail Transit Bridge (南纪门轨道大桥), metro Line 10 over the Yangtze.

Five-span cable-stayed bridge with one high and one low pylon (229 m and 160 m), two cable
planes, 480 m main span, steel-composite box girder carrying rail only.
A structure, not a building: everything is laid out in the bridge frame (s along site.path from
its first point, t to the left, z up, z=0 = river surface).
"""
from cityagent.sdk import *
import math
import numpy as np

PYLON = hex_color("#d2cfc6")
ANCHOR_ZONE = hex_color("#a9a8a3")
CAP = hex_color("#aeaaa0")
PIER = hex_color("#bdb9af")
GIRDER = hex_color("#b9bec2")
DECK_PLATE = hex_color("#8f9192")
TRACKBED = hex_color("#6b675f")
RAIL = hex_color("#a9a9a4")
STAY = hex_color("#ecebe6")
PARAPET = hex_color("#d5d3cb")
GANTRY = hex_color("#7f858b")
TRAIN = hex_color("#e3e5e6")
TRAIN_STRIPE = hex_color("#6a3d9a")
TRAIN_GLASS = hex_color("#35424f")

# ---- facts this program commits to (facts.json) ------------------------------------------------
S_LOW, S_HIGH = 200.0, 680.0           # pylon stations: 480 m main span
H_LOW, H_HIGH = 160.0, 229.0           # pylon heights above the pile cap
CAP_TOP = 1.0                          # pile cap top above the river
S_P1, S_P4, S_P5 = 19.5, 895.5, 990.0  # auxiliary / transition piers (spans 180.5, 215.5, 94.5)
APPROACH_PIERS = (1044.9, 1099.7, 1154.6)
DECK_WIDTH, GIRDER_DEPTH = 23.6, 3.6
STAY_DECK_HALF = 11.0                  # cable planes at the deck edges
STAYS_LOW, STAYS_HIGH = 16, 27         # per side and plane (16 + 27 = 43 in the main span)
STAY_FIRST = 22.0                      # first stay from the pylon axis
MAIN_SPACING = (S_HIGH - S_LOW - 2 * STAY_FIRST) / (STAYS_LOW + STAYS_HIGH - 1)
BACK_SPACING_LOW, BACK_SPACING_HIGH = 10.0, 7.2
ANCHOR_STEP_LOW, ANCHOR_STEP_HIGH = 2.2, 2.4
HALF_BASE, HALF_CROSS = 9.0, 17.5      # pylon leg half spacing at the cap and at the cross beam
MERGE_LOW, MERGE_HIGH = 126.0, 158.0   # where the legs merge into the anchor column
TRACK_OFFSET = 5.3
SIDING = (53.0, 467.0)                 # middle track at the south end (from the map)
GANTRY_SPACING = 48.0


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


def shape_streamlined_girder(length, width, depth, nose=3.3, edge=0.5):
    """Closed steel box girder with wind noses, s from 0 to length, top at z=0: flat top `width`
    wide, vertical edge of `edge`, then the soffit narrows by `nose` on each side."""
    h = width / 2
    ring_ = [(-h + nose, -depth), (h - nose, -depth), (h, -edge), (h, 0.0), (-h, 0.0), (-h, -edge)]
    return shape_sweep([0.0, length], [ring_, ring_])


def shape_box_girder(length, top_width, box_width, soffit_width, depth, slab=0.3):
    """Constant-depth concrete box girder, s from 0 to length, top of slab at z=0."""
    st = [0.0, length]
    slab_ring = [(-top_width / 2, -slab), (top_width / 2, -slab), (top_width / 2, 0), (-top_width / 2, 0)]
    box_ring = [(-soffit_width / 2, -depth), (soffit_width / 2, -depth), (box_width / 2, -slab), (-box_width / 2, -slab)]
    return merge(shape_sweep(st, [slab_ring] * 2), shape_sweep(st, [box_ring] * 2))


def _rect(c_t, size):
    """Rectangle ring centred on (0, c_t); size = (along the bridge, across)."""
    a, w = size[0] / 2, size[1] / 2
    return [(-a, c_t - w), (a, c_t - w), (a, c_t + w), (-a, c_t + w)]


def shape_diamond_pylon(z_base, z_cross, z_merge, z_top, half_base, half_cross, leg_base=(10.0, 5.8),
                        leg_cross=(8.6, 5.2), leg_top=(7.2, 4.8), column_top=(5.6, 6.0), beam_depth=5.0,
                        plinth=6.0):
    """Diamond cable-stayed pylon at s=0, t=0. Two legs start `half_base` either side of the axis
    at z_base, spread to `half_cross` at the cross beam under the girder (top of beam = z_cross),
    lean inwards and merge at z_merge into a single anchor column that tapers to z_top.
    Sizes are (along the bridge, across)."""
    parts = []
    half_merge = leg_top[1] / 2
    for sg in (-1, 1):
        parts.append(loft([(_rect(sg * half_base, leg_base), z_base),
                           (_rect(sg * half_cross, leg_cross), z_cross),
                           (_rect(sg * half_merge, leg_top), z_merge)]))
    parts.append(loft([(_rect(0.0, (leg_top[0], 2 * leg_top[1])), z_merge), (_rect(0.0, column_top), z_top)]))
    parts.append(box(leg_cross[0] * 0.8, 2 * half_cross, beam_depth, center=(0, 0, z_cross - beam_depth / 2)))
    parts.append(box(leg_base[0] + 2.0, 2 * half_base + leg_base[1] + 2.0, plinth, center=(0, 0, z_base + plinth / 2)))
    return merge(parts)


def pylon_leg_half(z, z_cross, z_merge, half_cross, half_merge):
    """Half spacing of the diamond pylon's leg centres at height z above the cross beam."""
    if z >= z_merge:
        return half_merge
    return half_merge + (half_cross - half_merge) * (z_merge - z) / (z_merge - z_cross)


def shape_stay_fan(deck_z, s_tower, direction, count, first, spacing, deck_half, z_anchor_top, anchor_step,
                   tower_half_at, radius=0.14, sections=5, deck_drop=0.2, tower_offset=1.5):
    """Both cable planes on one side of a pylon (semi-fan). deck_z(s) gives the deck height;
    direction is +1 / -1 along s. Stay k (k=0 next to the pylon) is anchored on the deck edge
    (t = +-deck_half) at first + k*spacing from the pylon and on the pylon at
    z_anchor_top - (count-1-k)*anchor_step, tower_half_at(z) off the axis."""
    out = []
    for k in range(count):
        s = s_tower + direction * (first + k * spacing)
        z_t = z_anchor_top - (count - 1 - k) * anchor_step
        th = tower_half_at(z_t)
        for sg in (-1, 1):
            out.append(tube([(s, sg * deck_half, deck_z(s) - deck_drop),
                             (s_tower + direction * tower_offset, sg * th, z_t)], radius, sections=sections))
    return merge(out)


def shape_stay_deck_anchors(s_tower, direction, count, first, spacing, deck_half, size=(1.6, 0.9, 0.9)):
    """Anchor blocks on both deck edges for one stay fan, in deck-relative z (top of deck = 0)."""
    out = []
    for k in range(count):
        s = s_tower + direction * (first + k * spacing)
        for sg in (-1, 1):
            out.append(box(size[0], size[1], size[2], center=(s, sg * deck_half, size[2] / 2 - 0.1)))
    return merge(out)


def shape_anchor_zone_panels(z0, z1, z_merge, z_top, depth_merge, depth_top, width=2.6, proud=0.05):
    """Recessed-looking strips on the two faces of the anchor column that look along the bridge,
    between heights z0 and z1 (flat quads standing `proud` off the tapering faces)."""
    out = []

    def half_depth(z):
        f = (z - z_merge) / (z_top - z_merge)
        return (depth_merge + (depth_top - depth_merge) * f) / 2 + proud

    for sg in (-1, 1):
        a, c = sg * half_depth(z0), sg * half_depth(z1)
        v = [(a, -width / 2, z0), (a, width / 2, z0), (c, width / 2, z1), (c, -width / 2, z1)]
        out.append(trimesh.Trimesh(vertices=v, faces=[[0, 1, 2], [0, 2, 3]] if sg > 0 else [[0, 2, 1], [0, 3, 2]], process=False))
    return merge(out)


def shape_pile_cap(length, width, z_bottom, z_top, n=10):
    """Stadium-shaped pile cap at the origin: `length` along the bridge, `width` across (rounded
    noses up- and downstream)."""
    r = length / 2
    c = max(width / 2 - r, 0.0)
    pts = [(r * math.cos(math.pi * k / n), c + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    pts += [(-r * math.cos(math.pi * k / n), -c - r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    return extrude(pts, z_top - z_bottom, z_bottom)


def shape_frame_pier(z_base, z_top, half_spacing, column=(4.0, 3.6), ties=2, cap_depth=3.0, slender=14.0):
    """Two-column pier at s=0 with a cap beam under the girder and `ties` tie beams spaced up the
    height. Columns are thickened so height / thickness stays under `slender`."""
    h = z_top - z_base
    grow = max(1.0, h / (slender * column[0]))
    cs, ct = column[0] * grow, column[1] * grow
    parts = [box(cs, ct, h, center=(0, sg * half_spacing, (z_top + z_base) / 2)) for sg in (-1, 1)]
    parts.append(box(cs * 1.05, 2 * half_spacing + ct + 2.0, cap_depth, center=(0, 0, z_top - cap_depth / 2)))
    for k in range(1, ties + 1):
        z = z_base + (h - cap_depth) * k / (ties + 1)
        parts.append(box(cs * 0.7, 2 * half_spacing, cs * 0.7, center=(0, 0, z)))
    return merge(parts)


def shape_wall_pier(z_base, z_top, width, thickness, cap_overhang=2.5, cap_depth=2.2):
    """Single wall pier at s=0, t=0 with a hammerhead cap."""
    return merge(box(thickness, width, z_top - cap_depth - z_base, center=(0, 0, (z_top - cap_depth + z_base) / 2)),
                 box(thickness + 0.6, width + 2 * cap_overhang, cap_depth, center=(0, 0, z_top - cap_depth / 2)))


def shape_ocs_gantry(half_width, height=6.8, post=0.3):
    """Overhead-line portal frame across the tracks at s=0, standing on z=0."""
    return merge(box(post, post, height, center=(0, -half_width, height / 2)),
                 box(post, post, height, center=(0, half_width, height / 2)),
                 box(post, 2 * half_width, post, center=(0, 0, height - post / 2)),
                 box(post * 0.6, 2 * half_width, post * 0.6, center=(0, 0, height - 1.0)))


def shape_metro_train(cars=6, car_length=22.8, width=3.0, height=3.8, gap=0.6):
    """Metro train centred on the origin, running along +s, wheels at z=0.
    Returns (bodies, window band, colour stripe)."""
    bodies, glass, stripe = [], [], []
    total = cars * car_length + (cars - 1) * gap
    for k in range(cars):
        c = -total / 2 + car_length / 2 + k * (car_length + gap)
        bodies.append(box(car_length, width, height - 0.5, center=(c, 0, 0.5 + (height - 0.5) / 2)))
        bodies.append(box(car_length * 0.8, width * 0.7, 0.5, center=(c, 0, 0.25)))
        for sg in (-1, 1):
            glass.append(box(car_length - 2.4, 0.06, 1.0, center=(c, sg * (width / 2 + 0.02), 2.4)))
            stripe.append(box(car_length - 0.4, 0.06, 0.35, center=(c, sg * (width / 2 + 0.02), 1.4)))
    return merge(bodies), merge(glass), merge(stripe)


# ------------------------------------------------------------------------------- L4 elements

def add_pylon(b, axis, name, s, height, z_merge, stays, back_spacing, anchor_step, back_dir):
    """One diamond pylon on its pile cap with its two stay fans.
    Returns (cap, cables, deck anchor blocks, anchor-zone panels) meshes."""
    z_base = CAP_TOP
    z_top = z_base + height
    z_cross = axis.deck_z(s) - GIRDER_DEPTH - 2.0
    half_merge = 2.4
    pyl = shape_diamond_pylon(z_base, z_cross, z_merge, z_top, HALF_BASE, HALF_CROSS)
    b.add(name, axis.place(pyl, s=s), PYLON, "structure")
    bed = min(axis.ground_z(s), 0.0) - 1.0
    cap = axis.place(shape_pile_cap(26.0, 2 * HALF_BASE + 18.0, bed, CAP_TOP), s=s)
    half_at = lambda z: max(1.8, pylon_leg_half(z, z_cross, z_merge, HALF_CROSS, half_merge))
    z_anchor = z_top - 6.0
    fans = [shape_stay_fan(axis.deck_z, s, -back_dir, stays, STAY_FIRST, MAIN_SPACING, STAY_DECK_HALF, z_anchor, anchor_step, half_at),
            shape_stay_fan(axis.deck_z, s, back_dir, stays, STAY_FIRST, back_spacing, STAY_DECK_HALF, z_anchor, anchor_step, half_at)]
    anchors = merge(shape_stay_deck_anchors(s, -back_dir, stays, STAY_FIRST, MAIN_SPACING, STAY_DECK_HALF),
                    shape_stay_deck_anchors(s, back_dir, stays, STAY_FIRST, back_spacing, STAY_DECK_HALF))
    z_low_anchor = z_anchor - (stays - 1) * anchor_step
    panel = shape_anchor_zone_panels(max(z_low_anchor - 2.0, z_merge + 1.0), z_anchor + 2.0, z_merge, z_top, 7.2, 5.6)
    return cap, axis.place(merge(fans)), axis.place(anchors, on_deck=True), axis.place(panel, s=s)


def add_girder_and_tracks(b, axis, s_main_end):
    """Steel box girder over the cable-stayed bridge, concrete box on the north approach, deck
    plate, parapets, track beds, rails (two main tracks + the southern siding), catenary."""
    L = axis.length
    b.add("girder", axis.place(shape_streamlined_girder(s_main_end, DECK_WIDTH, GIRDER_DEPTH), on_deck=True), GIRDER, "structure")
    app = shape_box_girder(L - s_main_end, DECK_WIDTH, 12.0, 10.0, 3.0)
    b.add("approach_girder", axis.place(app, s=s_main_end, on_deck=True), PIER, "structure")
    b.add("deck_plate", axis.place(box(L, DECK_WIDTH - 1.2, 0.08, center=(L / 2, 0, 0.04)), on_deck=True), DECK_PLATE, "floor")
    par = [box(L, 0.4, 1.3, center=(L / 2, sg * (DECK_WIDTH / 2 - 0.2), 0.65)) for sg in (-1, 1)]
    b.add("parapets", axis.place(merge(par), on_deck=True), PARAPET, "structure")
    tracks = [(TRACK_OFFSET, 0.0, L), (-TRACK_OFFSET, 0.0, L), (0.0, SIDING[0], SIDING[1])]
    beds, rails, wires = [], [], []
    for t, s0, s1 in tracks:
        beds.append(box(s1 - s0, 3.2, 0.3, center=((s0 + s1) / 2, t, 0.23)))
        for g in (-0.72, 0.72):
            rails.append(box(s1 - s0, 0.12, 0.16, center=((s0 + s1) / 2, t + g, 0.46)))
        wires.append(box(s1 - s0, 0.08, 0.08, center=((s0 + s1) / 2, t, 5.75)))
    b.add("track_beds", axis.place(merge(beds), on_deck=True), TRACKBED, "floor")
    b.add("rails", axis.place(merge(rails), on_deck=True), RAIL, "structure")
    b.add("contact_wires", axis.place(merge(wires), on_deck=True), GANTRY, "cable")
    n = int((L - 30.0) // GANTRY_SPACING)
    gantries = [translate(shape_ocs_gantry(DECK_WIDTH / 2 - 2.4), 15.0 + k * (L - 30.0) / n, 0, 0) for k in range(n + 1)]
    b.add("ocs_gantries", axis.place(merge(gantries), on_deck=True), GANTRY, "equipment")


def add_piers(b, axis, caps):
    """Auxiliary piers of the cable-stayed bridge, approach piers and both abutments."""
    piers, abut = [], []
    for s in (S_P4, S_P5):
        g = axis.ground_z(s)
        z_cap = CAP_TOP if g <= 0 else g + 0.5
        z_top = axis.deck_z(s) - GIRDER_DEPTH
        piers.append(axis.place(shape_frame_pier(z_cap - 0.2, z_top, 6.5), s=s))
        caps.append(axis.place(shape_pile_cap(14.0, 30.0, min(g, 0.0) - 1.0, z_cap), s=s))
    g = axis.ground_z(S_P1)
    piers.append(axis.place(shape_wall_pier(g - 3.0, axis.deck_z(S_P1) - GIRDER_DEPTH, 12.0, 3.5), s=S_P1))
    for s in APPROACH_PIERS:
        g = axis.ground_z(s)
        piers.append(axis.place(shape_wall_pier(g - 2.0, axis.deck_z(s) - 3.0, 9.0, 3.4), s=s))
    for s_end, d in ((0.0, 1.0), (axis.length, -1.0)):
        z = axis.deck_z(s_end)
        abut.append(axis.place(box(12.0, DECK_WIDTH + 3.0, 10.0, center=(s_end + d * 4.5, 0, z - 5.0 - 0.2))))
    b.add("piers", merge(piers), PIER, "structure")
    b.add("abutments", merge(abut), CAP, "structure")


def add_metro_train(b, axis, s, t, z_rel, travel):
    """A Line 10 train on the deck with a prismatic joint along the bridge."""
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
    cap_h, cab_h, anc_h, pan_h = add_pylon(b, axis, "pylon_high", S_HIGH, H_HIGH, MERGE_HIGH, STAYS_HIGH, BACK_SPACING_HIGH, ANCHOR_STEP_HIGH, +1)
    cap_l, cab_l, anc_l, pan_l = add_pylon(b, axis, "pylon_low", S_LOW, H_LOW, MERGE_LOW, STAYS_LOW, BACK_SPACING_LOW, ANCHOR_STEP_LOW, -1)
    caps = [cap_h, cap_l]
    add_piers(b, axis, caps)
    b.add("pylon_caps", merge(caps), CAP, "structure")
    add_girder_and_tracks(b, axis, S_P5)
    b.add("stay_cables", merge(cab_h, cab_l), STAY, "cable")
    b.add("stay_anchors", merge(anc_h, anc_l), GIRDER, "structure")
    b.add("pylon_anchor_zone", merge(pan_h, pan_l), ANCHOR_ZONE, "ornament")
    add_metro_train(b, axis, 560.0, -TRACK_OFFSET, 0.54, 420.0)
    return b


def run_tests(b):
    axis = BridgeAxis(b.spec["site"]["path"])
    for name in ("pylon_high", "pylon_low", "stay_cables", "girder", "piers", "metro_train"):
        assert name in b.parts, name
    assert abs((S_HIGH - S_LOW) - 480.0) < 0.1
    hi, lo = b.parts["pylon_high"].mesh, b.parts["pylon_low"].mesh
    assert abs(hi.bounds[1][2] - (CAP_TOP + H_HIGH)) < 0.5 and abs(lo.bounds[1][2] - (CAP_TOP + H_LOW)) < 0.5
    assert hi.bounds[0][2] <= CAP_TOP + 0.1 and lo.bounds[0][2] <= CAP_TOP + 0.1
    assert b.parts["pylon_caps"].mesh.bounds[0][2] <= -6.0
    # the high pylon is on the north (Yuzhong) side of the low one
    al = lambda m: float(((m.vertices[:, :2] - axis.a) @ axis.u).mean())
    assert al(hi) - al(lo) > 470.0
    # 43 stays per plane in the main span, two planes, two sides of each pylon
    cyl = len(tube([(0, 0, 0), (1, 0, 0)], 0.14, sections=5).faces)
    assert len(b.parts["stay_cables"].mesh.faces) == cyl * 4 * (STAYS_LOW + STAYS_HIGH)
    assert STAYS_LOW + STAYS_HIGH == 43
    # stays stay inside their spans
    assert S_LOW - (STAY_FIRST + (STAYS_LOW - 1) * BACK_SPACING_LOW) > S_P1
    assert S_HIGH + STAY_FIRST + (STAYS_HIGH - 1) * BACK_SPACING_HIGH < S_P4
    assert "metro_run" in b.joints
    assert b.triangle_count() < 120000
