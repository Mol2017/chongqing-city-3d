"""Yangtze River Cableway (长江索道): jig-back aerial tramway, one clear span over the Yangtze.

A structure, not a building: everything is laid out along site.path by arc length s
(s = 0 at the Xinhua Road end, z = 0 at the river surface).
"""
from cityagent.sdk import *
import math
import numpy as np

ROPE = hex_color("#3f4247")
FRAME = hex_color("#c6c2b6")
STEEL = hex_color("#8a8f94")
CABIN = hex_color("#c23b30")
CABIN_GLASS = hex_color("#2f3e4d")

# ---- facts this program commits to (see facts.json) -------------------------------------------
GROUND = {"xinhua": 112.8, "shangxin": 55.2}       # station ground lines in this frame (station spec ground_z - river level)
PLATFORM = {"xinhua": 12.54, "shangxin": 23.25}    # platform floor above the station ground (L4 / L7 floor of the stations)
ROPE_OVER_FLOOR = 6.2                              # track ropes above the cabin floor / platform
SAG = 27.0                                         # mid-span sag of the ropes below the chord
TRACK_U = 3.6                                      # the two tracks run at u = +-3.6 m
ROPE_GAUGE = 0.8                                   # two track ropes per track, this far apart
HAUL_DROP = 0.55                                   # haul rope below the track ropes
ROPE_RADIUS = 0.07
S_SADDLE = {"xinhua": 14.0, "shangxin": 10.5}       # saddle frames: distance in from each end of the path
S_ANCHOR = 1.5                                     # rope anchorage: distance in from each end
S_DOCK = {"xinhua": 8.0, "shangxin": 7.4}          # where a cabin stops: distance in from each end
FRAME_HALF_WIDTH = 8.2
FRAME_OVER_ROPE = 2.4
CABIN_AT = {"a": 0.30, "b": 0.70}                  # cabin positions as a fraction of the free span


# ------------------------------------------------------------------------------- centreline

class Centreline:
    """Arc-length parametrised crossing line from spec site.path rows [x, y, z_line, z_terrain].
    u is the offset to the left of the direction of travel."""

    def __init__(self, rows):
        a = np.asarray(rows, dtype=float)
        seg = np.linalg.norm(np.diff(a[:, :2], axis=0), axis=1)
        self.s = np.concatenate([[0.0], np.cumsum(seg)])
        self.rows = a
        self.length = float(self.s[-1])

    def _col(self, s, k):
        return float(np.interp(s, self.s, self.rows[:, k]))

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
        t = self.tangent(s)
        return math.degrees(math.atan2(t[1], t[0]))

    def xy(self, s, u=0.0):
        n = self.normal(s)
        return np.array([self._col(s, 0) + u * n[0], self._col(s, 1) + u * n[1]])


def place_on_line(mesh, line, s, z, u=0.0):
    """Put a mesh modelled with +x across the line (to the left), +y along it and z up at arc length s, height z."""
    n = line.normal(s)
    m = rotate_z(mesh, math.degrees(math.atan2(n[1], n[0])))
    p = line.xy(s, u)
    return translate(m, p[0], p[1], z)


# ------------------------------------------------------------------------------- ropes

class Catenary:
    """Hanging rope between two supports `span` apart (horizontally) at heights z0 and z1, with a given
    sag below the chord at mid span. x runs from 0 at the first support."""

    def __init__(self, span, z0, z1, sag):
        self.span, self.z0, self.z1 = float(span), float(z0), float(z1)
        lo, hi = span / 50.0, span * 500.0
        for _ in range(80):                       # more sag <-> smaller catenary parameter a
            a = math.sqrt(lo * hi)
            self._set(a)
            if (z0 + z1) / 2 - self.z(span / 2) > sag:
                lo = a
            else:
                hi = a
        self.sag = (z0 + z1) / 2 - self.z(span / 2)

    def _set(self, a):
        self.a = a
        self.x0 = self.span / 2 - a * math.asinh((self.z1 - self.z0) / (2 * a * math.sinh(self.span / (2 * a))))

    def z(self, x):
        return self.z0 + self.a * (math.cosh((x - self.x0) / self.a) - math.cosh(self.x0 / self.a))

    def slope(self, x):
        return math.sinh((x - self.x0) / self.a)

    def arc(self, xa, xb):
        """Rope length between xa and xb."""
        return self.a * (math.sinh((xb - self.x0) / self.a) - math.sinh((xa - self.x0) / self.a))

    def lowest(self):
        x = min(max(self.x0, 0.0), self.span)
        return x, self.z(x)


class RopeLine:
    """Height of the track ropes along the whole path: level inside the stations, a catenary between the
    saddle frames at s_a and s_b."""

    def __init__(self, s_a, z_a, s_b, z_b, sag):
        self.s_a, self.s_b = s_a, s_b
        self.cat = Catenary(s_b - s_a, z_a, z_b, sag)

    def z(self, s):
        return self.cat.z(min(max(s, self.s_a), self.s_b) - self.s_a)

    def slope(self, s):
        return self.cat.slope(s - self.s_a) if self.s_a < s < self.s_b else 0.0

    def arc(self, sa, sb):
        """Rope length between two arc lengths of the path (sa < sb)."""
        inside = self.cat.arc(min(max(sa, self.s_a), self.s_b) - self.s_a, min(max(sb, self.s_a), self.s_b) - self.s_a)
        return inside + max(min(sb, self.s_a) - sa, 0.0) + max(sb - max(sa, self.s_b), 0.0)

    def axis(self, line, s):
        """Unit 3D tangent of the rope above path position s (direction of increasing s)."""
        t = line.tangent(s)
        v = np.array([t[0], t[1], self.slope(s)])
        return v / np.linalg.norm(v)


def shape_rope(line, rope, s0, s1, u, dz=0.0, radius=0.07, step=20.0, sections=5):
    """One rope following the RopeLine from s0 to s1, offset u across the line and dz in height."""
    at = [s0] + [s for s in (rope.s_a, rope.s_b) if s0 < s < s1]
    n = max(int(round((rope.s_b - rope.s_a) / step)), 2)
    at += [rope.s_a + (rope.s_b - rope.s_a) * k / n for k in range(1, n)]
    at = sorted(set(at + [s1]))
    pts = []
    for s in at:
        p = line.xy(s, u)
        pts.append((p[0], p[1], rope.z(s) + dz))
    return tube(pts, radius, sections)


# ------------------------------------------------------------------------------- end frames

def shape_trestle_frame(width, depth, height, clear_from, leg=0.9, beam=1.0, brace=0.35, tier=6.5,
                        ring_at=()):
    """Four-legged support frame. Local frame: x across the line, y along it, legs at (+-width/2, +-depth/2),
    base at z = 0, top at z = height. Below `clear_from` the four faces are X-braced in tiers of about `tier`
    metres; above it the frame is left open (the cabins pass through). Ring beams at the top and at each
    height in ring_at."""
    hx, hy = width / 2, depth / 2
    ms = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            ms.append(box(leg, leg, height, (sx * hx, sy * hy, height / 2)))
    for z in list(ring_at) + [height - beam / 2]:
        for sy in (-1, 1):
            ms.append(box(width + leg, leg * 0.8, beam, (0, sy * hy, z)))
        for sx in (-1, 1):
            ms.append(box(leg * 0.8, depth + leg, beam, (sx * hx, 0, z)))
    n = max(int(round(clear_from / tier)), 1)
    h = clear_from / n
    for k in range(n):
        z0, z1 = k * h, (k + 1) * h
        for sx in (-1, 1):                      # side faces
            ms += [beam_bar((sx * hx, -hy, z0), (sx * hx, hy, z1), brace), beam_bar((sx * hx, hy, z0), (sx * hx, -hy, z1), brace)]
        for sy in (-1, 1):                      # end faces
            ms += [beam_bar((-hx, sy * hy, z0), (hx, sy * hy, z1), brace), beam_bar((hx, sy * hy, z0), (-hx, sy * hy, z1), brace)]
    return merge(ms)


def beam_bar(p0, p1, size):
    """Square bar between two points (thin wrapper so bracing reads clearly)."""
    return beam(p0, p1, size)


def shape_saddle(width, length, drop):
    """Rope saddle hanging `drop` below a cross beam: local frame x across, y along, top at z = 0."""
    return merge(box(width, length, drop * 0.45, (0, 0, -drop * 0.225)),
                 box(width * 0.35, length * 0.7, drop, (0, 0, -drop / 2)),
                 box(width, length * 1.3, 0.3, (0, 0, -drop + 0.05)))


def add_end_frame(b, name, line, rope, s_front, s_back, z_ground, z_platform, embed=1.0):
    """Support frame between two path positions (saddle end and anchorage end), standing on the station
    ground. Returns the saddle and sheave meshes that belong to it."""
    s_mid, depth = (s_front + s_back) / 2, abs(s_front - s_back)
    z0 = z_ground - embed
    z_rope = rope.z(s_front)
    height = z_rope + FRAME_OVER_ROPE - z0
    frame = shape_trestle_frame(2 * FRAME_HALF_WIDTH, depth, height, clear_from=z_platform - z0 - 2.5,
                                ring_at=(z_platform - z0 - 2.0,))      # tie beams below the cabin pits of the station floor
    b.add(name, place_on_line(frame, line, s_mid, z0), FRAME, "structure")
    extras = []
    drop = FRAME_OVER_ROPE - 1.0 + 0.2                     # from the underside of the top beam to the ropes
    for s in (s_front, s_back):
        for side in (-1, 1):
            extras.append(place_on_line(shape_saddle(ROPE_GAUGE + 0.7, 1.6, drop), line, s, z_rope + FRAME_OVER_ROPE - 1.0,
                                        side * TRACK_U))
    sheaves = []
    for side in (-1, 1):                                  # horizontal return sheave for the haul rope
        s_sh = s_back + (2.2 if s_front > s_back else -2.2)
        sheaves.append(place_on_line(merge(cylinder(1.4, 0.35, 20, (0, 0, -HAUL_DROP - 0.175)),
                                           box(0.5, 0.5, FRAME_OVER_ROPE + HAUL_DROP, (0, 0, (FRAME_OVER_ROPE - HAUL_DROP) / 2 - 0.3)),
                                           box(0.6, 3.2, 0.6, (0, 1.1 if s_front < s_back else -1.1, FRAME_OVER_ROPE - 0.8))),
                                     line, s_sh, z_rope, side * TRACK_U))
    return extras, sheaves


# ------------------------------------------------------------------------------- cabin

def shape_cabin(length=5.6, width=2.9, height=2.7, drop=6.2, slope=0.0):
    """Tramway cabin hanging from its carriage. Local frame: x along the rope (horizontal), y across, origin on
    the track ropes; the cabin floor is `drop` below. slope = dz/dx of the rope: the carriage follows it, the
    cabin hangs plumb. Returns (body, glass, hanger) meshes."""
    floor = -drop
    roof = floor + height
    post = 0.24                                           # window posts: corners, two per side, one per end
    posts = [(sx * (length / 2 - post / 2), sy * (width / 2 - post / 2)) for sx in (-1, 1) for sy in (-1, 1)]
    posts += [(x, sy * (width / 2 - post / 2)) for x in (-length / 6, length / 6) for sy in (-1, 1)]
    posts += [(sx * (length / 2 - post / 2), 0.0) for sx in (-1, 1)]
    body = merge(box(length, width, height * 0.42, (0, 0, floor + height * 0.21)),
                 box(length, width, height * 0.16, (0, 0, roof - height * 0.08)),
                 *[box(post, post, height, (x, y, floor + height / 2)) for x, y in posts])
    glass = box(length - 0.1, width - 0.1, height * 0.44, (0, 0, floor + height * 0.63))
    truck = merge(box(3.6, ROPE_GAUGE + 0.5, 0.4, (0, 0, 0.12)),
                  *[box(0.5, ROPE_GAUGE + 0.7, 0.55, (x, 0, 0.05)) for x in (-1.5, -0.5, 0.5, 1.5)])
    truck = rotate(truck, -math.degrees(math.atan(slope)), (0, 1, 0))
    hanger = merge(truck,
                   box(length + 0.2, width + 0.2, 0.16, (0, 0, roof + 0.08)),
                   beam((0, 0, 0.0), (0, 0, roof), 0.32),
                   beam((0, 0, -0.4), (length * 0.32, 0, roof), 0.24),
                   beam((0, 0, -0.4), (-length * 0.32, 0, roof), 0.24))
    return body, glass, hanger


def add_cabin(b, key, line, rope, s, side, s_dock_a, s_dock_b):
    """A cabin on the track at u = side * TRACK_U, at path position s, with a prismatic joint along the rope
    whose limits are the rope lengths back to dock A and on to dock B."""
    body, glass, hanger = shape_cabin(drop=ROPE_OVER_FLOOR, slope=rope.slope(s))
    p = line.xy(s, side * TRACK_U)
    origin = (p[0], p[1], rope.z(s))

    def put(m):
        return translate(rotate_z(m, line.bearing(s)), *origin)

    name = "cabin_" + key
    b.add(name, put(body), CABIN, "vehicle")
    b.add(name + "_glass", put(glass), CABIN_GLASS, "window", parent=name)
    b.add(name + "_hanger", put(hanger), STEEL, "structure", parent=name)
    b.joint(name + "_run", "prismatic", name, origin, rope.axis(line, s),
            lower=-rope.arc(s_dock_a, s), upper=rope.arc(s, s_dock_b))


# ------------------------------------------------------------------------------- the cableway

def rope_line(line):
    """The RopeLine this model uses: saddle frames just inside both station fronts."""
    z_a = GROUND["xinhua"] + PLATFORM["xinhua"] + ROPE_OVER_FLOOR
    z_b = GROUND["shangxin"] + PLATFORM["shangxin"] + ROPE_OVER_FLOOR
    return RopeLine(S_SADDLE["xinhua"], z_a, line.length - S_SADDLE["shangxin"], z_b, SAG)


def build_building(spec):
    b = Building(spec)
    line = Centreline(spec["site"]["path"])
    L = line.length
    rope = rope_line(line)
    s0, s1 = S_ANCHOR, L - S_ANCHOR

    # --- ropes: per track two track ropes and one haul rope
    track, haul = [], []
    for side in (-1, 1):
        for g in (-ROPE_GAUGE / 2, ROPE_GAUGE / 2):
            track.append(shape_rope(line, rope, s0, s1, side * TRACK_U + g, 0.0, ROPE_RADIUS))
        haul.append(shape_rope(line, rope, s0 + 2.2, s1 - 2.2, side * TRACK_U, -HAUL_DROP, ROPE_RADIUS * 0.8))
    b.add("track_ropes", merge(track), ROPE, "cable")
    b.add("haul_ropes", merge(haul), ROPE, "cable")

    # --- support frames at both ends, on the station ground
    sad_a, sh_a = add_end_frame(b, "frame_xinhua", line, rope, S_SADDLE["xinhua"], S_ANCHOR,
                                GROUND["xinhua"], GROUND["xinhua"] + PLATFORM["xinhua"])
    sad_b, sh_b = add_end_frame(b, "frame_shangxin", line, rope, L - S_SADDLE["shangxin"], L - S_ANCHOR,
                                GROUND["shangxin"], GROUND["shangxin"] + PLATFORM["shangxin"])
    b.add("saddles", merge(sad_a + sad_b), STEEL, "equipment")
    b.add("sheaves", merge(sh_a + sh_b), STEEL, "equipment")

    # --- the two cabins (jig-back: one on each track, mirrored positions)
    dock_a, dock_b = S_DOCK["xinhua"], L - S_DOCK["shangxin"]
    for key, side in (("a", 1), ("b", -1)):
        s = rope.s_a + CABIN_AT[key] * (rope.s_b - rope.s_a)
        add_cabin(b, key, line, rope, s, side, dock_a, dock_b)
    return b


def run_tests(b):
    line = Centreline(b.spec["site"]["path"])
    rope = rope_line(line)
    L = line.length
    # vertical interval between the two platforms: 47 m
    interval = (GROUND["xinhua"] + PLATFORM["xinhua"]) - (GROUND["shangxin"] + PLATFORM["shangxin"])
    assert abs(interval - 47.0) < 1.0, "vertical interval %.1f" % interval
    # the rope really sags: 27 m below the chord at mid span, lowest point below the south station
    assert abs(rope.cat.sag - SAG) < 0.05, "sag %.2f" % rope.cat.sag
    x_low, z_low = rope.cat.lowest()
    assert rope.s_a < rope.s_a + x_low < rope.s_b and z_low < rope.z(L) - 5.0
    # rope length close to the published 1166 m slope length
    total = rope.arc(S_DOCK["xinhua"], L - S_DOCK["shangxin"])
    assert abs(total - 1166.0) < 12.0, "rope length between docks %.1f" % total
    # a hanging cabin clears the terrain and the water everywhere between the frames
    for s in np.linspace(rope.s_a, rope.s_b, 120):
        assert rope.z(s) - ROPE_OVER_FLOOR > max(line.terrain(s), 0.0) + 5.0, "cabin hits the ground at s=%.0f" % s
    # the mesh follows the catenary
    v = b.parts["track_ropes"].mesh.vertices
    mid = line.xy(L / 2)
    near = v[np.linalg.norm(v[:, :2] - mid, axis=1) < 12.0]
    assert len(near) and abs(near[:, 2].mean() - rope.z(L / 2)) < 0.6
    # frames stand on the station ground and carry the ropes
    for name, key in (("frame_xinhua", "xinhua"), ("frame_shangxin", "shangxin")):
        lo, hi = b.parts[name].mesh.bounds
        assert lo[2] <= GROUND[key] - 0.5 and hi[2] >= GROUND[key] + PLATFORM[key] + ROPE_OVER_FLOOR + 1.0
    # cabins: separate parts on prismatic joints along the rope
    for key in ("a", "b"):
        j = b.joints["cabin_%s_run" % key]
        assert j.kind == "prismatic" and abs(np.linalg.norm(j.axis) - 1.0) < 1e-6
        s = rope.s_a + CABIN_AT[key] * (rope.s_b - rope.s_a)
        assert np.allclose(j.axis, rope.axis(line, s), atol=1e-6) and j.axis[2] < 0.0
        assert j.lower < 0.0 < j.upper and abs((j.upper - j.lower) - total) < 0.5
        cab = b.parts["cabin_" + key].mesh.bounds
        assert abs(cab[0][2] - (rope.z(s) - ROPE_OVER_FLOOR)) < 0.05, "cabin floor level"
    assert b.triangle_count() < 120000
