"""Qiansimen Jialing River Bridge (千厮门嘉陵江大桥).

Single shuttle pylon, single cable plane, double-deck steel truss (road above, metro Line 6 below).
A structure, not a building: everything is laid out along site.path by arc length s
(s = 0 at the Yuzhong end, z = 0 at the river surface).
"""
from cityagent.sdk import *
from cityagent.skills.qiansimen_landing import apron_width
import math
import numpy as np

CONCRETE = hex_color("#cdc8bb")
CAP = hex_color("#b3afa4")
STEEL = hex_color("#b5553a")
ASPHALT = hex_color("#4b4e53")
WALK = hex_color("#a6a59f")
RAILING = hex_color("#d6d3c8")
CABLE = hex_color("#ebe6d6")
TRACKBED = hex_color("#6f6c66")
TRAIN = hex_color("#dfe1e3")
TRAIN_GLASS = hex_color("#39475a")
LAMP = hex_color("#8d9196")

# ---- facts this program commits to (see facts.json) -------------------------------------------
MAIN_LENGTH = 720.0          # main bridge, from the Yuzhong end
S_PIER_S = 80.0              # side pier, Yuzhong bank
S_TOWER = 320.0              # pylon: 80 + 240 from the Yuzhong end
S_PIER_N = 632.0             # side pier, Jiangbei bank (320 + 312)
TRUSS_DEPTH = 13.0
TRUSS_HALF_WIDTH = 7.5
DECK_HALF_WIDTH = 12.0
PANEL = 16.0
TOWER_ABOVE_DECK = 100.0
CABLES_PER_SIDE = 9


# ------------------------------------------------------------------------------- centreline

class Centreline:
    """Arc-length parametrised crossing line from spec site.path rows [x, y, z_line, z_terrain].
    u is the offset to the left of the direction of travel, v the height above the line."""

    def __init__(self, rows):
        a = np.asarray(rows, dtype=float)
        seg = np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1)
        self.s = np.concatenate([[0.0], np.cumsum(seg)])
        self.rows = a
        self.length = float(self.s[-1])

    def _col(self, s, k):
        return float(np.interp(s, self.s, self.rows[:, k]))

    def z(self, s):
        """Height of the line (road surface) at s."""
        return self._col(s, 2)

    def terrain(self, s):
        """Ground or river-bed height under the line at s."""
        return self._col(s, 3)

    def tangent(self, s, reach=2.0):
        a = np.array([self._col(max(s - reach, 0.0), 0), self._col(max(s - reach, 0.0), 1)])
        b = np.array([self._col(min(s + reach, self.length), 0), self._col(min(s + reach, self.length), 1)])
        d = b - a
        return d / np.linalg.norm(d)

    def normal(self, s):
        t = self.tangent(s)
        return np.array([-t[1], t[0]])

    def bearing(self, s):
        """Direction of travel in degrees (for rotate_z of meshes modelled with +x along the line)."""
        t = self.tangent(s)
        return math.degrees(math.atan2(t[1], t[0]))

    def point(self, s, u=0.0, v=0.0):
        n = self.normal(s)
        return np.array([self._col(s, 0) + u * n[0], self._col(s, 1) + u * n[1], self.z(s) + v])


def stations(s0, s1, step):
    """Evenly spaced arc lengths from s0 to s1 (both included), about `step` apart."""
    n = max(int(round((s1 - s0) / step)), 1)
    return [s0 + (s1 - s0) * k / n for k in range(n + 1)]


def shape_sweep(line, at, section):
    """Sweep a closed cross-section along a Centreline.
    at: arc lengths; section: ring of (u, v) points (u across, v above the line) or a function s -> ring."""
    rings = []
    for k, s in enumerate(at):
        sec = section(s) if callable(section) else section
        rings.append(([(float(u), float(v)) for u, v in sec], float(k)))
    m = loft(rings)                      # built in (u, v, station index) space ...
    src = np.asarray(m.vertices, dtype=float)
    out = np.empty_like(src)
    for k, s in enumerate(at):           # ... then every station is moved onto the line
        sel = np.abs(src[:, 2] - k) < 1e-6
        p, n = line.point(s), line.normal(s)
        out[sel, 0] = p[0] + src[sel, 0] * n[0]
        out[sel, 1] = p[1] + src[sel, 0] * n[1]
        out[sel, 2] = p[2] + src[sel, 1]
    m.vertices = out
    return m


def rect_ring(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def place_on_line(mesh, line, s, z, u=0.0):
    """Put a mesh modelled with +x across the bridge (to the left) and z up at arc length s, height z."""
    n = line.normal(s)
    m = rotate_z(mesh, math.degrees(math.atan2(n[1], n[0])))
    p = line.point(s, u)
    return translate(m, p[0], p[1], z)


# ------------------------------------------------------------------------------- pylon

def shuttle_half_width(z, height, z_deck, w_base, w_deck, w_neck, w_top, neck_rise):
    """Half width of the shuttle outline at height z above its base."""
    if z <= z_deck:
        return w_base / 2 + (w_deck - w_base) / 2 * math.sin(math.pi / 2 * z / z_deck)
    z_neck = z_deck + neck_rise
    if z <= z_neck:
        t = (z - z_deck) / neck_rise
        return w_deck / 2 + (w_neck - w_deck) / 2 * (t * t * (3 - 2 * t))
    return w_neck / 2 + (w_top - w_neck) / 2 * (z - z_neck) / (height - z_neck)


def chamfered_section(x0, x1, depth, chamfer):
    """Eight-point ring: a rectangle from x0 to x1, `depth` deep (centred on y = 0), with cut corners."""
    c = max(min(chamfer, (x1 - x0) * 0.45, depth * 0.45), 0.01)
    h = depth / 2
    return [(x0, -h + c), (x0 + c, -h), (x1 - c, -h), (x1, -h + c), (x1, h - c), (x1 - c, h), (x0 + c, h), (x0, h - c)]


def shape_shuttle_pylon(height, z_deck, w_base=18.0, w_deck=35.0, w_top=7.0, w_neck=10.0, neck_rise=46.0,
                        eye_width=26.4, eye_drop=14.6, eye_rise=34.0, depth_base=12.0, depth_top=5.5,
                        chamfer=1.3, steps=14):
    """Shuttle ("needle") pylon of the Chongqing twin river bridges, lofted in three pieces (no booleans).
    Local frame: x across the bridge, y along it, z up from the pylon base.
    The outline swells from w_base to w_deck at deck height z_deck, pinches to w_neck `neck_rise` above the
    deck and runs as a needle to w_top at `height`. The eye the deck passes through is eye_width wide at deck
    level, has a flat sill eye_drop below the deck and closes in a pointed arch eye_rise above it: below the
    sill the pylon is one solid body, beside the eye two legs, above the apex one shaft.
    Depth along the bridge tapers from depth_base to depth_top; all sections have chamfered corners."""
    def hw(z):
        return shuttle_half_width(z, height, z_deck, w_base, w_deck, w_neck, w_top, neck_rise)

    def depth(z):
        return depth_base + (depth_top - depth_base) * z / height

    leg = (w_deck - eye_width) / 2
    z_sill, z_apex = z_deck - eye_drop, z_deck + eye_rise

    def eye_hw(z):
        if z <= z_deck:
            return hw(z) - leg
        t = min((z - z_deck) / eye_rise, 1.0)
        return eye_width / 2 * math.cos(math.pi / 2 * t) ** 0.8

    body_z = list(np.linspace(0.0, z_sill, steps))
    leg_z = list(np.linspace(z_sill, z_deck, 5)) + list(np.linspace(z_deck, z_apex, steps))[1:]
    z_neck = z_deck + neck_rise
    shaft_z = list(np.linspace(z_apex, max(z_neck, z_apex + 1.0), 6)) + [height]
    body = loft([(chamfered_section(-hw(z), hw(z), depth(z), 2 * chamfer), z) for z in body_z])
    right = loft([(chamfered_section(max(eye_hw(z) - 0.05, 0.0), hw(z), depth(z), chamfer), z) for z in leg_z])
    left = loft([(chamfered_section(-hw(z), -max(eye_hw(z) - 0.05, 0.0), depth(z), chamfer), z) for z in leg_z])
    shaft = loft([(chamfered_section(-hw(z), hw(z), depth(z), chamfer), z) for z in shaft_z])
    return merge(body, left, right, shaft)


def shape_pile_cap(length, width, z0, z1, n=24):
    """Rounded-rectangle pile cap, `length` across the bridge and `width` along it, from z0 to z1."""
    return extrude(ring(length / 2, width / 2, n, power=4.0), z1 - z0, z0)


# ------------------------------------------------------------------------------- cables

def shape_stay_fan(line, s_tower, side, count, first_offset, deck_spacing, z_low, tower_spacing,
                   radius=0.25, sections=5, v_anchor=-0.2, sag_ratio=0.0, segments=1):
    """One half of a single-plane stay-cable fan.
    side: +1 / -1, the direction along the line. Cable k runs from the pylon axis at height
    z_low + k * tower_spacing down to the deck centreline at s_tower + side * (first_offset + k * deck_spacing).
    sag_ratio > 0 with segments > 1 gives each cable a parabolic sag of that fraction of its length."""
    axis = line.point(s_tower)
    cables = []
    for k in range(count):
        a = np.array([axis[0], axis[1], z_low + k * tower_spacing])
        b = line.point(s_tower + side * (first_offset + k * deck_spacing), 0.0, v_anchor)
        pts = []
        for j in range(segments + 1):
            t = j / segments
            p = a + (b - a) * t
            p[2] -= 4 * sag_ratio * np.linalg.norm(b - a) * t * (1 - t)
            pts.append(p)
        cables.append(tube(pts, radius, sections))
    return merge(cables)


def stay_lengths(line, s_tower, count, first_offset, deck_spacing, z_low, tower_spacing):
    """Straight lengths of the cables of one half fan (shortest first)."""
    axis = line.point(s_tower)
    out = []
    for k in range(count):
        b = line.point(s_tower + first_offset + k * deck_spacing)
        out.append(float(np.linalg.norm(b - np.array([axis[0], axis[1], z_low + k * tower_spacing]))))
    return out


def shape_deck_anchors(line, s_tower, side, count, first_offset, deck_spacing, size=(1.2, 2.4, 0.9)):
    """Anchor housings on the deck centreline, one per stay cable."""
    out = []
    for k in range(count):
        s = s_tower + side * (first_offset + k * deck_spacing)
        m = rotate_z(box(size[1], size[0], size[2]), line.bearing(s))
        p = line.point(s, 0.0, size[2] / 2 - 0.05)
        out.append(translate(m, *p))
    return merge(out)


# ------------------------------------------------------------------------------- deck and truss

def shape_warren_truss(line, s0, s1, panel, half_width, v_top, v_bot, chord=1.0, web=0.7):
    """Two parallel Warren truss planes at u = +-half_width between arc lengths s0 and s1.
    v_top / v_bot are the chord centre heights relative to the line; `panel` is the bottom node spacing."""
    n = max(int(round((s1 - s0) / panel)), 1)
    p = (s1 - s0) / n
    at = [s0 + k * p / 2 for k in range(2 * n + 1)]
    ms = []
    for side in (-1, 1):
        u = side * half_width
        for v in (v_top, v_bot):
            ms.append(shape_sweep(line, at, rect_ring(u - chord / 2, u + chord / 2, v - chord / 2, v + chord / 2)))
        for k in range(n):
            a = line.point(s0 + k * p, u, v_bot)
            m = line.point(s0 + (k + 0.5) * p, u, v_top)
            c = line.point(s0 + (k + 1) * p, u, v_bot)
            ms += [beam(a, m, web), beam(m, c, web)]
    return merge(ms)


def shape_twin_pier(width, thickness, height, column=3.2, cap=2.6, tie_top=None, tie=1.8):
    """Two-shaft pier with a cap beam. Local frame: x across the bridge, base at z = 0, top at z = height.
    tie_top: optional height of the top of a second cross beam (e.g. carrying a lower deck between the shafts)."""
    cap = min(cap, height * 0.4)
    ms = [box(width, thickness, cap, (0, 0, height - cap / 2))]
    for side in (-1, 1):
        ms.append(box(column, thickness * 0.85, height - cap + 0.2, (side * (width / 2 - column / 2), 0, (height - cap + 0.2) / 2)))
    if tie_top is not None and tie < tie_top < height - cap:
        ms.append(box(width, thickness * 0.85, tie, (0, 0, tie_top - tie / 2)))
    return merge(ms)


def shape_hammer_pier(width, thickness, height, stem=4.0, head=2.0):
    """Single stem with a hammerhead. Local frame as shape_twin_pier."""
    head = min(head, height * 0.5)
    return merge(box(stem, thickness, height - head + 0.2, (0, 0, (height - head + 0.2) / 2)),
                 box(width, thickness, head, (0, 0, height - head / 2)))


def add_pier(b, name, line, s, v_top, mesh_fn, embed=2.0, color=CONCRETE):
    """Stand a pier under the line at s: from `embed` below the terrain up to v_top below the road."""
    z0 = line.terrain(s) - embed
    z1 = line.z(s) + v_top
    b.add(name, place_on_line(mesh_fn(z1 - z0), line, s, z0), color, "column")


def shape_lamp_posts(line, s0, s1, spacing, u, height=9.0, arm=2.2):
    """Street lamps along both deck edges: a post at u = +-u with an arm reaching over the road."""
    out = []
    for s in stations(s0, s1, spacing):
        for side in (-1, 1):
            out.append(place_on_line(merge(box(0.25, 0.25, height, (0, 0, height / 2)),
                                           box(arm, 0.18, 0.18, (-side * arm / 2, 0, height - 0.1))),
                                     line, s, line.z(s), side * u - (apron_width(s) if side < 0 else 0)))
    return merge(out)


def shape_metro_train(line, s_centre, v_floor, cars=6, car_length=19.5, width=3.0, height=3.7, gap=0.6, u=0.0):
    """A metro train standing on the line: returns (bodies, window bands). Each car is placed at its own
    arc length so the train follows the grade and any curve."""
    bodies, glass = [], []
    total = cars * car_length + (cars - 1) * gap
    for k in range(cars):
        s = s_centre - total / 2 + car_length / 2 + k * (car_length + gap)
        p = line.point(s, u, v_floor)
        rot = line.bearing(s)
        bodies.append(translate(rotate_z(box(car_length, width, height, (0, 0, height / 2)), rot), *p))
        glass.append(translate(rotate_z(box(car_length * 0.9, width + 0.08, height * 0.26, (0, 0, height * 0.62)), rot), *p))
    return merge(bodies), merge(glass)


def line_axis(line, s):
    """Unit 3D tangent of the line at s (for a prismatic joint running along it)."""
    t = line.tangent(s)
    g = (line.z(s + 5) - line.z(s - 5)) / 10.0
    a = np.array([t[0], t[1], g])
    return a / np.linalg.norm(a)


# ------------------------------------------------------------------------------- the bridge

def build_building(spec):
    b = Building(spec)
    line = Centreline(spec["site"]["path"])
    L = line.length
    W, TW = DECK_HALF_WIDTH, TRUSS_HALF_WIDTH
    v_bot = -TRUSS_DEPTH                                   # underside of the truss

    # --- upper (road) deck of the main bridge, root part
    main_at = stations(0.0, MAIN_LENGTH, 8.0)
    def wing(s):
        east = -W - apron_width(s)
        return [(east, 0), (east, -0.4), (-TW - 0.7, -1.2), (TW + 0.7, -1.2), (W, -0.4), (W, 0)]
    b.add("deck_road", shape_sweep(line, main_at, wing), STEEL, "floor")
    full_at = stations(0.0, L, 8.0)
    b.add("road_surface", shape_sweep(line, full_at, lambda s: rect_ring(-8.0 - apron_width(s), 8.0, -0.02, 0.08)), ASPHALT, "floor")
    west_walk = shape_sweep(line, full_at, rect_ring(8.6, 11.7, -.02, .25))
    east_walk = shape_sweep(line, full_at, lambda s: rect_ring(-11.7-apron_width(s), -8.6-apron_width(s), -.02, .25))
    b.add("sidewalks", merge(west_walk,east_walk), WALK, "floor")
    b.add("median", shape_sweep(line, main_at, rect_ring(-0.7, 0.7, -0.02, 0.45)), WALK, "floor")
    # The Hongyadong public stair boards through the outside guard at the Yuzhong end.
    rails = [shape_sweep(line, stations(3.30, L, 8.0), rect_ring(11.77, 11.93, 0.0, 1.25))]
    for u, half, height in ((-11.85,.08,1.25),(-8.3,.15,.85),(8.3,.15,.85)):
        def rail(s):
            offset = u - (apron_width(s) if u < 0 else 0)
            return rect_ring(offset-half, offset+half, 0, height)
        rails.append(shape_sweep(line, full_at, rail))
    b.add("railings", merge(rails), RAILING, "structure")

    # --- truss and lower (metro) deck
    b.add("truss", shape_warren_truss(line, 4.0, MAIN_LENGTH, PANEL, TW, -1.7, v_bot + 0.5), STEEL, "structure")
    b.add("deck_rail", shape_sweep(line, main_at, rect_ring(-TW + 0.4, TW - 0.4, v_bot + 0.45, v_bot + 0.85)), STEEL, "floor")
    b.add("rail_tracks", merge([shape_sweep(line, main_at, rect_ring(u - 1.3, u + 1.3, v_bot + 0.84, v_bot + 1.05))
                                for u in (-2.5, 2.5)]), TRACKBED, "floor")

    # --- pylon: top is 100 m above the deck, base on the river bed
    z_deck_t = line.z(S_TOWER)
    z_base = line.terrain(S_TOWER)
    height = z_deck_t + TOWER_ABOVE_DECK - z_base
    pylon = shape_shuttle_pylon(height, z_deck_t - z_base)
    b.add("tower", place_on_line(pylon, line, S_TOWER, z_base), CONCRETE, "structure")
    b.add("tower_cap", place_on_line(shape_pile_cap(30.0, 20.0, -2.0, 9.0), line, S_TOWER, z_base), CAP, "structure")
    sill = z_deck_t - 14.6
    b.add("tower_bearings", merge([place_on_line(box(2.4, 3.2, z_deck_t + v_bot - sill + 0.2,
                                                     (0, 0, (z_deck_t + v_bot - sill + 0.2) / 2)),
                                                 line, S_TOWER, sill - 0.1, u) for u in (-TW, TW)]), CAP, "structure")

    # --- stay cables: 9 + 9 in one plane on the centreline
    fan = dict(count=CABLES_PER_SIDE, first_offset=112.0, deck_spacing=PANEL,
               z_low=z_deck_t + 48.0, tower_spacing=5.5)
    b.add("cables", merge([shape_stay_fan(line, S_TOWER, side, **fan) for side in (-1, 1)]), CABLE, "cable")
    b.add("cable_anchors", merge([shape_deck_anchors(line, S_TOWER, side, fan["count"], fan["first_offset"],
                                                     fan["deck_spacing"]) for side in (-1, 1)]), CAP, "structure")

    # --- piers of the main bridge
    def main_pier(h):
        return shape_twin_pier(19.0, 4.5, h)
    add_pier(b, "pier_side_s", line, S_PIER_S, v_bot, main_pier)
    add_pier(b, "pier_side_n", line, S_PIER_N, v_bot, main_pier)
    add_pier(b, "pier_transition", line, MAIN_LENGTH, v_bot, main_pier)

    # --- Jiangbei approach: road box girder, lower metro viaduct, piers
    app_at = stations(MAIN_LENGTH, L, 8.0)
    box_girder = [(-W, 0), (-W, -0.4), (-5.5, -2.4), (5.5, -2.4), (W, -0.4), (W, 0)]
    b.add("approach_deck", shape_sweep(line, app_at, box_girder), CONCRETE, "floor")
    s_portal = 805.0                                       # the metro meets the ground here
    rail_at = stations(MAIN_LENGTH, s_portal, 8.0)
    rail_box = [(-5.5, v_bot + 0.85), (-5.5, v_bot + 0.2), (-3.0, v_bot - 1.2), (3.0, v_bot - 1.2),
                (5.5, v_bot + 0.2), (5.5, v_bot + 0.85)]
    b.add("rail_viaduct", merge(shape_sweep(line, rail_at, rail_box),
                                *[shape_sweep(line, rail_at, rect_ring(u - 1.3, u + 1.3, v_bot + 0.84, v_bot + 1.05))
                                  for u in (-2.5, 2.5)]), CONCRETE, "floor")
    piers = []
    for s in (760.0, 800.0, 840.0):
        z0, z1 = line.terrain(s) - 2.0, line.z(s) - 2.4
        if s < s_portal:      # the metro viaduct runs under the road: straddle it and carry it on a tie beam
            piers.append(place_on_line(shape_twin_pier(17.0, 2.6, z1 - z0, 2.4, 2.0, tie_top=line.z(s) + v_bot - 1.2 - z0),
                                       line, s, z0))
        else:
            piers.append(place_on_line(shape_hammer_pier(9.0, 2.6, z1 - z0), line, s, z0))
    b.add("approach_piers", merge(piers), CONCRETE, "column")
    z_r = line.z(s_portal) + v_bot
    b.add("rail_portal", merge(place_on_line(box(1.6, 5.0, 9.5, (-6.3, 0, 2.0)), line, s_portal, z_r),
                               place_on_line(box(1.6, 5.0, 9.5, (6.3, 0, 2.0)), line, s_portal, z_r),
                               place_on_line(box(14.2, 5.0, 1.6, (0, 0, 7.5)), line, s_portal, z_r)), CONCRETE, "structure")

    # --- abutments at both ends (they sit in the hillside)
    # Paired jambs and a lintel leave the lower-deck rail envelope open at the city end.
    portal = [place_on_line(box(4.2, 6.0, 14.0), line, 2.5, line.z(2.5)-8.4, u)
              for u in (-9.1, 9.1)]
    portal.append(place_on_line(box(22.4, 6.0, 1.4), line, 2.5, line.z(2.5)-1.9))
    portal.append(place_on_line(box(2*W+2, 5.0, 6.0), line, L-2.5, line.z(L-2.5)-3.2))
    b.add("abutments", merge(portal), CONCRETE, "structure")

    # --- lamps
    b.add("lamps", shape_lamp_posts(line, 20.0, L - 20.0, 40.0, 11.3), LAMP, "equipment")

    # --- metro Line 6 train on the lower deck, free to run along the truss
    s_train, train_len = 470.0, 6 * 19.5 + 5 * 0.6
    body, glass = shape_metro_train(line, s_train, v_bot + 1.05 + 0.25, u=-2.5)
    b.add("metro_train", body, TRAIN, "vehicle")
    b.add("metro_train_windows", glass, TRAIN_GLASS, "window", parent="metro_train")
    b.joint("metro_run", "prismatic", "metro_train", line.point(s_train, -2.5, v_bot + 1.3), line_axis(line, s_train),
            lower=-(s_train - train_len / 2 - 10.0), upper=MAIN_LENGTH - 10.0 - train_len / 2 - s_train)
    return b


def run_tests(b):
    line = Centreline(b.spec["site"]["path"])
    lo, hi = b.bounds()
    z_deck_t = line.z(S_TOWER)
    # pylon: top 100 m above the deck, foot on the river bed
    t = b.parts["tower"].mesh.bounds
    assert abs(t[1][2] - (z_deck_t + TOWER_ABOVE_DECK)) < 0.5, "pylon top"
    assert t[0][2] <= line.terrain(S_TOWER) + 0.1 <= 0.0, "pylon must stand on the river bed"
    tv = b.parts["tower"].mesh.vertices
    across = (tv[:, :2] - line.point(S_TOWER)[:2]) @ line.normal(S_TOWER)
    assert abs(np.ptp(across) - 35.0) < 0.5, "pylon is 35 m wide at the deck"
    top_ring = across[tv[:, 2] > t[1][2] - 0.1]
    assert abs(np.ptp(top_ring) - 7.0) < 0.5, "pylon is 7 m wide at the top"
    # every pier reaches its ground
    for name, s in (("pier_side_s", S_PIER_S), ("pier_side_n", S_PIER_N), ("pier_transition", MAIN_LENGTH)):
        assert b.parts[name].mesh.bounds[0][2] <= line.terrain(s) - 1.0, name + " does not reach the ground"
    # deck follows z_line and keeps both ends
    d = b.parts["road_surface"].mesh
    for s in (0.0, line.length / 2, line.length):
        p = line.point(s)
        near = d.vertices[np.linalg.norm(d.vertices[:, :2] - p[:2], axis=1) < 9.0]
        assert len(near) and abs(near[:, 2].max() - (p[2] + 0.08)) < 0.3, "deck off the line at s=%.0f" % s
    # 9 + 9 cables, longest about 257 m
    assert len(b.parts["cables"].mesh.faces) == 2 * CABLES_PER_SIDE * len(tube([(0, 0, 0), (0, 0, 1)], 0.25, 5).faces)
    longest = stay_lengths(line, S_TOWER, CABLES_PER_SIDE, 112.0, PANEL, z_deck_t + 48.0, 5.5)[-1]
    assert abs(longest - 256.85) < 6.0, "longest stay %.1f m" % longest
    # deck passes through the eye: the tower mesh has no material on the centreline at road level
    tm = b.parts["tower"].mesh
    c = line.point(S_TOWER)
    band = tm.vertices[np.abs(tm.vertices[:, 2] - (z_deck_t + 3.0)) < 3.0]
    assert np.linalg.norm(band[:, :2] - c[:2], axis=1).min() > DECK_HALF_WIDTH, "eye too narrow for the deck"
    assert "metro_run" in b.joints and b.joints["metro_run"].kind == "prismatic"
    assert b.triangle_count() < 120000
