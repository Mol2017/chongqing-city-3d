"""Huanghuayuan Jialing River Bridge (黄花园嘉陵江大桥).

137.16 + 3 x 250 + 137.16 m prestressed concrete continuous rigid frame: two parallel decks of
haunched single-cell box girders on tall double thin-wall piers. A structure, not a building:
everything is laid out in the bridge frame (s along site.path from its first point, t to the
left, z up, z=0 = river surface).
"""
from cityagent.sdk import *
import math
import numpy as np

GIRDER = hex_color("#c4c0b4")
PIER = hex_color("#b3afa4")
CAP = hex_color("#a09c92")
ASPHALT = hex_color("#4a4d52")
WALK = hex_color("#9a9b98")
KERB = hex_color("#cfccc2")
RAILING = hex_color("#d5d3cb")
LAMP = hex_color("#8b9096")
LINE = hex_color("#e4e2da")

# ---- facts this program commits to (facts.json) ------------------------------------------------
AXIS_SKEW = (1.2, 10.7)          # lateral offset of the real axis at s=0 and at the far end
S_START = 35.6                   # transition pier: start of the rigid frame
SPANS = (137.16, 250.0, 250.0, 250.0, 137.16)
DECK_WIDTH = 15.0                # each of the two decks
DECK_OFFSET = 8.0                # deck centre from the bridge axis (31 m overall)
BOX_WIDTH, SOFFIT_WIDTH = 8.0, 7.0
DEPTH_ROOT, DEPTH_MID = 13.7, 4.3
END_FLAT = 12.0                  # constant-depth length at the abutment end of the end spans
LEG_THICKNESS, LEG_WIDTH, LEG_SPACING = 2.6, 7.5, 10.0
APPROACH_DEPTH = 2.4
PLINTH = 1.6                     # pedestal between the pile cap and the pier leaves
LAMP_SPACING = 40.0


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


def shape_twin_leg_pier(z_base, z_top, width, leg_thickness, leg_spacing, flare=0.0):
    """Double thin-wall pier at s=0, t=0: two wall leaves `leg_spacing` apart (centre to centre)
    along the bridge, each `width` across and `leg_thickness` thick, from z_base to z_top.
    flare > 0 widens the leaves by that much at the base."""
    out = []
    for sg in (-1, 1):
        c = sg * leg_spacing / 2
        top = [(c - leg_thickness / 2, -width / 2), (c + leg_thickness / 2, -width / 2),
               (c + leg_thickness / 2, width / 2), (c - leg_thickness / 2, width / 2)]
        base = [(c - leg_thickness / 2, -width / 2 - flare), (c + leg_thickness / 2, -width / 2 - flare),
                (c + leg_thickness / 2, width / 2 + flare), (c - leg_thickness / 2, width / 2 + flare)]
        out.append(loft([(base, z_base), (top, z_top)]))
    return merge(out)


def shape_pile_cap(length, width, z_bottom, z_top, n=10):
    """Stadium-shaped pile cap at the origin: `length` along the bridge, `width` across (rounded
    noses up- and downstream)."""
    r = length / 2
    c = width / 2 - r
    pts = [(r * math.cos(math.pi * k / n), c + r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    pts += [(-r * math.cos(math.pi * k / n), -c - r * math.sin(math.pi * k / n)) for k in range(n + 1)]
    return extrude(pts, z_top - z_bottom, z_bottom)


def shape_wall_pier(z_base, z_top, width, thickness, cap_overhang=1.0, cap_depth=1.6):
    """Single wall pier at s=0, t=0 with a hammerhead cap."""
    return merge(box(thickness, width, z_top - cap_depth - z_base, center=(0, 0, (z_top - cap_depth + z_base) / 2)),
                 box(thickness + 0.6, width + 2 * cap_overhang, cap_depth, center=(0, 0, z_top - cap_depth / 2)))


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


def shape_deck_furniture(length, width, walk_width, walk_side, lanes=3, kerb=(0.45, 0.85), rail_height=1.2,
                         post_spacing=6.0):
    """Surface of one carriageway deck, s from 0 to length, centred on t=0, standing on z=0:
    asphalt, a raised walkway on the `walk_side` (+1 = +t) edge with an outer railing, solid
    kerbs on the other edge and between road and walkway, and lane lines.
    Returns dict asphalt / walk / kerbs / railing / lines."""
    half = width / 2
    road_w = width - walk_width - kerb[0]
    road_c = -walk_side * (half - kerb[0] - road_w / 2)
    out = {"asphalt": box(length, road_w, 0.1, center=(length / 2, road_c, 0.05)),
           "walk": box(length, walk_width, 0.3, center=(length / 2, walk_side * (half - walk_width / 2), 0.15))}
    out["kerbs"] = merge(box(length, kerb[0], kerb[1], center=(length / 2, -walk_side * (half - kerb[0] / 2), kerb[1] / 2)),
                         box(length, 0.3, 0.6, center=(length / 2, walk_side * (half - walk_width - 0.15), 0.3)))
    out["railing"] = translate(shape_railing(length, rail_height, post_spacing), 0, walk_side * (half - 0.12), 0.3)
    lane = road_w / lanes
    paint = [box(length, .16, .03, center=(length / 2, road_c + side * (road_w / 2 - .28), .115))
             for side in (-1, 1)]
    for s in np.arange(1.5, length - 6, 15):
        for k in range(1, lanes):
            paint.append(box(6, .15, .03, center=(s + 3, road_c - road_w / 2 + k * lane, .115)))
    out["lines"] = merge(paint)
    return out


# ------------------------------------------------------------------------------- L4 elements

def pier_stations(s_start, spans):
    """Stations of all supports of a continuous bridge starting at s_start."""
    out = [s_start]
    for L in spans:
        out.append(out[-1] + L)
    return out


def add_rigid_frame_girders(b, axis, stations, deck_offsets):
    """Haunched box girders of every span of both decks."""
    slabs, boxes = [], []
    last = len(stations) - 2
    for k, (s0, s1) in enumerate(zip(stations[:-1], stations[1:])):
        L = s1 - s0
        if k == 0:
            args = dict(depth_start=DEPTH_MID, depth_end=DEPTH_ROOT, depth_min=DEPTH_MID, flat=(0.0, END_FLAT))
        elif k == last:
            args = dict(depth_start=DEPTH_ROOT, depth_end=DEPTH_MID, depth_min=DEPTH_MID, flat=(L - END_FLAT, L))
        else:
            args = dict(depth_start=DEPTH_ROOT, depth_end=DEPTH_ROOT, depth_min=DEPTH_MID)
        slab, girder = shape_haunched_girder(L, DECK_WIDTH, BOX_WIDTH, SOFFIT_WIDTH, **args)
        for t in deck_offsets:
            slabs.append(axis.place(slab, s=s0, t=t, on_deck=True))
            boxes.append(axis.place(girder, s=s0, t=t, on_deck=True))
    b.add("girder", merge(boxes), GIRDER, "structure")
    b.add("girder_slab", merge(slabs), GIRDER, "floor")


def add_main_piers(b, axis, stations, deck_offsets):
    """Double thin-wall piers under each deck at the inner supports, on one pile cap per pier line."""
    legs, caps = [], []
    for s in stations[1:-1]:
        g = axis.ground_z(s)
        cap_top = 1.5 if g <= 0 else g + 0.5
        cap_bot = min(g, 0.0) - 1.0 if g <= 0 else g - 3.0
        z_top = axis.deck_z(s) - DEPTH_ROOT + 0.2
        for t in deck_offsets:
            legs.append(axis.place(shape_twin_leg_pier(cap_top + PLINTH - 0.2, z_top, LEG_WIDTH, LEG_THICKNESS, LEG_SPACING), s=s, t=t))
            caps.append(axis.place(box(LEG_SPACING + LEG_THICKNESS + 2.4, LEG_WIDTH + 2.4, PLINTH, center=(s, t, cap_top + PLINTH / 2))))
        span_t = max(deck_offsets) - min(deck_offsets) + LEG_WIDTH + 5.0
        caps.append(axis.place(shape_pile_cap(LEG_SPACING + LEG_THICKNESS + 6.0, span_t, cap_bot, cap_top), s=s))
    b.add("pier_legs", merge(legs), PIER, "structure")
    b.add("pile_caps", merge(caps), CAP, "structure")


def add_south_approach(b, axis, s_frame, deck_offsets):
    """Constant-depth approach span from the path start to the transition pier, the transition
    pier itself and both abutments."""
    slab_ring = [(-DECK_WIDTH / 2, -0.3), (DECK_WIDTH / 2, -0.3), (DECK_WIDTH / 2, 0), (-DECK_WIDTH / 2, 0)]
    box_ring = [(-SOFFIT_WIDTH / 2, -APPROACH_DEPTH), (SOFFIT_WIDTH / 2, -APPROACH_DEPTH), (BOX_WIDTH / 2, -0.3), (-BOX_WIDTH / 2, -0.3)]
    span = merge(shape_sweep([0.0, s_frame], [slab_ring] * 2), shape_sweep([0.0, s_frame], [box_ring] * 2))
    b.add("approach_girder", merge([axis.place(span, t=t, on_deck=True) for t in deck_offsets]), GIRDER, "structure")
    z_top = axis.deck_z(s_frame) - DEPTH_MID
    g = axis.ground_z(s_frame)
    piers = [axis.place(shape_wall_pier(g - 2.0, z_top, LEG_WIDTH, 3.0), s=s_frame, t=t) for t in deck_offsets]
    b.add("pier_transition", merge(piers), PIER, "structure")
    width = max(deck_offsets) - min(deck_offsets) + DECK_WIDTH + 2.0
    abut = []
    for s_end, d in ((0.0, 1.0), (axis.length, -1.0)):
        z = axis.deck_z(s_end)
        abut.append(axis.place(box(9.0, width, 10.0, center=(s_end + d * 4.5, 0, z - 5.3))))
        for sg in (-1, 1):                               # wing walls
            abut.append(axis.place(box(16.0, 1.2, 8.0, center=(s_end + d * 8.0, sg * width / 2, z - 3.8))))
    b.add("abutments", merge(abut), CAP, "structure")


def add_deck_surfaces(b, axis, s0, s1, deck_offsets):
    """Asphalt, walkways, kerbs, railings, lane lines and lamps on both decks from s0 to s1."""
    acc = {k: [] for k in ("asphalt", "walk", "kerbs", "railing", "lines")}
    for t in deck_offsets:
        side = 1 if t > 0 else -1
        f = shape_deck_furniture(s1 - s0, DECK_WIDTH, 2.5, side)
        for k, m in f.items():
            acc[k].append(axis.place(m, s=s0, t=t, on_deck=True))
    b.add("deck_asphalt", merge(acc["asphalt"]), ASPHALT, "floor")
    b.add("sidewalks", merge(acc["walk"]), WALK, "floor")
    b.add("barriers", merge(acc["kerbs"]), KERB, "structure")
    b.add("railings", merge(acc["railing"]), RAILING, "structure")
    lenses = []
    for side in (-1, 1):
        edge = side * (DECK_OFFSET + DECK_WIDTH / 2 - .10)
        # Short breaks match the joints between parapet lighting modules.
        for s in np.arange(s0, s1 - .20, 12):
            length = min(11.65, s1 - s - .12)
            lenses.append(axis.place(box(length, .16, .25), s=s + length / 2,
                                     t=edge, z=1.27, on_deck=True))
    b.add("parapet_lights", merge(lenses), hex_color("#e2cfb2"), "sign")
    b.add("lane_lines", merge(acc["lines"]), LINE, "ornament")
    lamps = []
    n = int((s1 - s0 - 20.0) // LAMP_SPACING)
    for k in range(n + 1):
        s = s0 + 10.0 + k * (s1 - s0 - 20.0) / n
        for t in deck_offsets:
            side = 1 if t > 0 else -1
            lamp = rotate_z(shape_lamp_post(10.0, 2.6), 180.0 if side > 0 else 0.0)
            lamps.append(axis.place(translate(lamp, s, t + side * (DECK_WIDTH / 2 - 2.7), 0.3), on_deck=True))
    b.add("lamps", merge(lamps), LAMP, "equipment")


# ------------------------------------------------------------------------------- program

def build_building(spec):
    b = Building(spec)
    axis = BridgeAxis(spec["site"]["path"], skew=AXIS_SKEW)
    stations = pier_stations(S_START, SPANS)
    b.span_count = len(SPANS)
    stations[-1] = min(stations[-1], axis.length)
    offsets = (-DECK_OFFSET, DECK_OFFSET)
    add_main_piers(b, axis, stations, offsets)        # first part = root: the piers standing in the river
    add_rigid_frame_girders(b, axis, stations, offsets)
    add_south_approach(b, axis, S_START, offsets)
    add_deck_surfaces(b, axis, 0.0, axis.length, offsets)
    return b


def run_tests(b):
    axis = BridgeAxis(b.spec["site"]["path"], skew=AXIS_SKEW)
    for name in ("girder", "pier_legs", "pile_caps", "deck_asphalt", "railings", "lamps", "abutments"):
        assert name in b.parts, name
    st = pier_stations(S_START, SPANS)
    assert abs(st[-1] - axis.length) < 1.0, "the five spans should end at the north end of the path"
    # piers reach the river bed
    assert b.parts["pile_caps"].mesh.bounds[0][2] <= -6.0
    # haunch: the girder is 13.7 m deep at a pier and 4.3 m at mid-span
    g = b.parts["girder"].mesh
    along = (g.vertices[:, :2] - axis.a) @ axis.u
    for s, depth in ((st[2], DEPTH_ROOT), ((st[2] + st[3]) / 2, DEPTH_MID)):
        near = g.vertices[np.abs(along - s) < 1.0]
        assert len(near) > 0
        assert abs((axis.deck_z(s) - near[:, 2].min()) - depth) < 0.4, (s, depth)
    # two decks, 31 m overall
    across = (b.parts["girder_slab"].mesh.vertices[:, :2] - axis.a) @ axis.n
    assert abs((across.max() - across.min()) - (2 * DECK_OFFSET + DECK_WIDTH)) < 12.0
    assert b.triangle_count() < 120000
