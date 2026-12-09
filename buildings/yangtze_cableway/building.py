"""Yangtze River Cableway (长江索道): jig-back aerial tramway, one clear span over the Yangtze.

A structure, not a building: everything is laid out along site.path by arc length s
(s = 0 at the Xinhua Road end, z = 0 at the river surface).
"""

from cityagent.sdk import *
from cityagent.skills.rope_platform import inscribe
import math
import numpy as np

ROPE = hex_color("#3f4247")
FRAME = hex_color("#c6c2b6")
STEEL = hex_color("#8a8f94")

# ---- facts this program commits to (see facts.json) -------------------------------------------
GROUND = {
    "xinhua": 112.8,
    "shangxin": 55.2,
}  # station ground lines in this frame (station spec ground_z - river level)
PLATFORM = {
    "xinhua": 12.54,
    "shangxin": 23.25,
}  # platform floor above the station ground (L4 / L7 floor of the stations)
ROPE_OVER_FLOOR = 6.2  # track ropes above the cabin floor / platform
SAG = 27.0  # mid-span sag of the ropes below the chord
TRACK_U = 3.6  # the two tracks run at u = +-3.6 m
ROPE_GAUGE = 0.8  # two track ropes per track, this far apart
HAUL_DROP = 0.55  # haul rope below the track ropes
ROPE_RADIUS = 0.048
S_SADDLE = {
    "xinhua": 14.0,
    "shangxin": 10.5,
}  # saddle frames: distance in from each end of the path
S_ANCHOR = 1.5  # rope anchorage: distance in from each end
S_DOCK = {
    "xinhua": 8.0,
    "shangxin": 7.4,
}  # where a cabin stops: distance in from each end
FRAME_HALF_WIDTH = 8.2
FRAME_OVER_ROPE = 2.4
CABIN_AT = {"a": 0.30, "b": 0.70}  # cabin positions as a fraction of the free span


# ------------------------------------------------------------------------------- centreline


class Centreline:
    """Arc-length parametrised crossing line from spec site.path rows [x, y, z_line, z_terrain].
    u is the offset to the left of the direction of travel."""

    def __init__(self, rows):
        a = np.asarray(rows, dtype=float)
        self.start = a[0, :2]
        span = a[-1, :2] - self.start
        self.length = float(np.linalg.norm(span))
        self.direction = span / self.length
        self.left = np.array([-self.direction[1], self.direction[0]])
        self.rows = a
        self.s = (a[:, :2] - self.start) @ self.direction

    def terrain(self, s):
        return float(np.interp(s, self.s, self.rows[:, 3]))

    def tangent(self, s):
        return self.direction

    def normal(self, s):
        return self.left

    def bearing(self, s):
        return math.degrees(math.atan2(self.direction[1], self.direction[0]))

    def xy(self, s, u=0.0):
        return self.start + s * self.direction + u * self.left


def place_on_line(mesh, line, s, z, u=0.0):
    """Put a mesh modelled with +x across the line (to the left), +y back along it and z up at arc length s, height z."""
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
        for _ in range(80):  # more sag <-> smaller catenary parameter a
            a = math.sqrt(lo * hi)
            self._set(a)
            if (z0 + z1) / 2 - self.z(span / 2) > sag:
                lo = a
            else:
                hi = a
        self.sag = (z0 + z1) / 2 - self.z(span / 2)

    def _set(self, a):
        self.a = a
        self.x0 = self.span / 2 - a * math.asinh(
            (self.z1 - self.z0) / (2 * a * math.sinh(self.span / (2 * a)))
        )

    def z(self, x):
        return self.z0 + self.a * (
            math.cosh((x - self.x0) / self.a) - math.cosh(self.x0 / self.a)
        )

    def slope(self, x):
        return math.sinh((x - self.x0) / self.a)

    def arc(self, xa, xb):
        """Rope length between xa and xb."""
        return self.a * (
            math.sinh((xb - self.x0) / self.a) - math.sinh((xa - self.x0) / self.a)
        )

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
        inside = self.cat.arc(
            min(max(sa, self.s_a), self.s_b) - self.s_a,
            min(max(sb, self.s_a), self.s_b) - self.s_a,
        )
        return (
            inside + max(min(sb, self.s_a) - sa, 0.0) + max(sb - max(sa, self.s_b), 0.0)
        )

    def axis(self, line, s):
        """Unit 3D tangent of the rope above path position s (direction of increasing s)."""
        t = line.tangent(s)
        v = np.array([t[0], t[1], self.slope(s)])
        return v / np.linalg.norm(v)


def shape_rope(line, rope, s0, s1, u, dz=0.0, radius=0.07, step=10.0, sections=6):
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


def shape_trestle_frame(
    width,
    depth,
    height,
    clear_from,
    leg=0.9,
    beam=1.0,
    brace=0.35,
    tier=6.5,
    ring_at=(),
):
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
        for sx in (-1, 1):  # side faces
            ms += [
                beam_bar((sx * hx, -hy, z0), (sx * hx, hy, z1), brace),
                beam_bar((sx * hx, hy, z0), (sx * hx, -hy, z1), brace),
            ]
        for sy in (-1, 1):  # end faces
            ms += [
                beam_bar((-hx, sy * hy, z0), (hx, sy * hy, z1), brace),
                beam_bar((hx, sy * hy, z0), (-hx, sy * hy, z1), brace),
            ]
    return merge(ms)


def beam_bar(p0, p1, size):
    """Square bar between two points (thin wrapper so bracing reads clearly)."""
    return beam(p0, p1, size)


def add_end_frame(
    b, name, line, rope, s_front, s_back, z_ground, z_platform, embed=1.0
):
    """Support frame between two path positions (saddle end and anchorage end), standing on the station
    ground. Returns the saddle and sheave meshes that belong to it."""
    s_mid, depth = (s_front + s_back) / 2, abs(s_front - s_back)
    z0 = z_ground - embed
    z_rope = rope.z(s_front)
    height = z_rope + FRAME_OVER_ROPE - z0
    frame = shape_trestle_frame(
        2 * FRAME_HALF_WIDTH,
        depth,
        height,
        clear_from=z_platform - z0 - 2.5,
        ring_at=(z_platform - z0 - 2.0,),
    )  # tie beams below the cabin pits of the station floor
    b.add(name, place_on_line(frame, line, s_mid, z0), FRAME, "structure")
    # Saddle shoes cradle the bottom of each rope. The wheel treads pass over them.
    extras = []
    for at in (s_front, s_back):
        for side in (-1, 1):
            for k in (-1, 1):
                u = side * TRACK_U + k * ROPE_GAUGE / 2
                top = FRAME_OVER_ROPE - 0.92
                stand = box(0.12, 0.26, top + 0.29, (k * 0.84, 0, (top - 0.29) / 2))
                shoe = merge(
                    stand,
                    box(0.95, 0.29, 0.13, (k * 0.42, 0, -0.24)),
                    box(0.15, 1.44, 0.122, (0, 0, -0.109)),
                )
                extras.append(place_on_line(shoe, line, at, z_rope, u))
    sheaves = []
    for side in (-1, 1):  # horizontal return sheave for the haul rope
        s_sh = s_back + (2.2 if s_front > s_back else -2.2)
        sheaves.append(
            place_on_line(
                merge(
                    cylinder(1.4, 0.35, 20, (0, 0, -HAUL_DROP - 0.175)),
                    box(
                        0.5,
                        0.5,
                        FRAME_OVER_ROPE + HAUL_DROP,
                        (0, 0, (FRAME_OVER_ROPE - HAUL_DROP) / 2 - 0.3),
                    ),
                    box(
                        0.6,
                        3.2,
                        0.6,
                        (0, 1.1 if s_front < s_back else -1.1, FRAME_OVER_ROPE - 0.8),
                    ),
                ),
                line,
                s_sh,
                z_rope,
                side * TRACK_U,
            )
        )
    return extras, sheaves


# ------------------------------------------------------------------------------- vehicles

CAR_L, CAR_W, CAR_H = 6.12, 2.94, 2.66
DOOR_HALF = 0.69
LIGHT_BELTS = (0.155, CAR_H - 0.060)  # centre heights of the skirt and cornice diffusers
LIGHT_POSTS = (CAR_L / 2 - 0.38, 0.94)  # longitudinal side posts and transverse end posts
CEILING_STRIP = (2.48, 0.84, CAR_H - 0.170)  # half-length, lateral offset, emitting face


def shape_passengers():
    """Standing figures stay inside the glazing. Some hands reach a rail or an overhead grip."""
    groups = {
        k: []
        for k in ("coats_ochre", "coats_navy", "coats_jade", "trousers", "skin", "hair")
    }
    for i, (x, y, h, heading) in enumerate(
        [
            (-2.14, 0.38, 1.70, 8),
            (-1.50, -0.50, 1.60, -20),
            (-0.89, 0.62, 1.75, -9),
            (0.04, 0.42, 1.67, -23),
            (0.72, -0.66, 1.66, 152),
            (1.44, 0.65, 1.73, 21),
            (2.08, -0.23, 1.59, 131),
        ]
    ):

        def put(name, mesh):
            m = scale(mesh, h / 1.70, h / 1.70, h / 1.70)
            groups[name].append(translate(rotate_z(m, heading), x, y, 0.115))

        coat = ("coats_navy", "coats_ochre", "coats_jade")[i % 3]
        put(
            coat,
            loft(
                [
                    (ring(0.19, 0.119, 10), 0.84),
                    (ring(0.225, 0.148, 10), 1.26),
                    (ring(0.16, 0.105, 10), 1.40),
                ]
            ),
        )
        for side in (-1, 1):
            put(
                "trousers",
                beam(
                    (0.10 * side, 0.01, 0.91),
                    (0.126 * side, 0.035 * side, 0.09),
                    0.124,
                    0.15,
                ),
            )
            put("trousers", box(0.14, 0.23, 0.082, (side * 0.126, 0.065, 0.05)))
            hand = (side * 0.24, 0.135, 1.55 if i % 3 == 0 and side == 1 else 1.0)
            elbow = (side * 0.258, 0.07, 1.23 if hand[2] > 1.5 else 1.07)
            put(coat, beam((side * 0.19, 0, 1.32), elbow, 0.118))
            put(coat, beam(elbow, hand, 0.088))
            put("skin", sphere(0.056, hand, 1))
        put(
            "skin",
            scale(sphere(1, subdivisions=2), 0.115, 0.105, 0.146).apply_translation(
                (0, 0.012, 1.545)
            ),
        )
        put(
            "hair",
            scale(sphere(1, subdivisions=1), 0.119, 0.108, 0.09).apply_translation(
                (0, -0.008, 1.62)
            ),
        )
    return groups


def belt_panel(a, c, z0, z1, depth=0.048):
    v = np.asarray(c) - a
    mid = (np.asarray(a) + c) / 2
    return translate(
        rotate_z(
            box(np.linalg.norm(v), depth, z1 - z0),
            math.degrees(math.atan2(v[1], v[0])),
        ),
        *mid,
        (z0 + z1) / 2,
    )


def add_cabin_lights(add, rim, inside):
    """Fit warm-white rails to the body, with separate amber and ruby corner lenses."""
    corners = np.asarray(rim)
    directions = np.roll(corners, -1, axis=0) - corners
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    normals = np.column_stack([directions[:, 1], -directions[:, 0]])
    previous = np.roll(normals, 1, axis=0)
    # Mitre the offset contour so the lenses meet around each bevel.
    mitres = (previous + normals) / (1 + (previous * normals).sum(axis=1))[:, None]
    points = corners + 0.076 * mitres
    low, high = LIGHT_BELTS
    rails, posts, amber, ruby, channels = [], [], [], [], []
    for i, (a, c) in enumerate(zip(points, np.roll(points, -1, axis=0))):
        d, n = directions[i], normals[i]
        length = np.linalg.norm(c - a)
        long_side = abs(d[0]) > 0.99
        end_face = abs(d[1]) > 0.99
        door_side = long_side and n[1] * inside > 0
        for z in LIGHT_BELTS:
            corner_lens = amber if z == high else ruby
            if not (long_side or end_face):
                corner_lens.append(belt_panel(a, c, z - 0.042, z + 0.042, 0.042))
                continue
            cap = 0.16
            for p, q in ((a, a + cap * d), (c - cap * d, c)):
                corner_lens.append(belt_panel(p, q, z - 0.042, z + 0.042, 0.042))
            runs = [(cap, length - cap)]
            if door_side and z == low:
                runs = [(cap, length / 2 - DOOR_HALF), (length / 2 + DOOR_HALF, length - cap)]
            for start, stop in runs:
                p, q = a + start * d, a + stop * d
                rails.append(belt_panel(p, q, z - 0.023, z + 0.023, 0.030))
                channels.append(belt_panel(p - 0.035 * n, q - 0.035 * n, z - 0.036, z + 0.036, 0.074))
        if long_side or end_face:
            offset = LIGHT_POSTS[0 if long_side else 1]
            for sign in (-1, 1):
                p = (a + c) / 2 + sign * offset * d
                posts.append(belt_panel(p - 0.020 * d, p + 0.020 * d, low, high, 0.032))
                channels.append(belt_panel(p - 0.035 * d - 0.033 * n, p + 0.035 * d - 0.033 * n,
                                           low, high, 0.077))
    add("light_channels", channels, "#929592", "equipment")
    add("outline_lights", rails + posts, "#efe8d4", "sign")
    add("amber_corners", amber, "#f5ca98", "sign")
    add("red_corners", ruby, "#ad463c", "sign")


def add_body_shell(add, key, inside, trim, bright):
    """Form the skirt, separately glazed bays, roof and undercarriage around the boarding opening."""
    L, W, H = CAR_L / 2, CAR_W / 2, CAR_H
    corner = 0.21
    rim = [
        (-L + corner, -W),
        (L - corner, -W),
        (L, -W + corner),
        (L, W - corner),
        (L - corner, W),
        (-L + corner, W),
        (-L, W - corner),
        (-L, -W + corner),
    ]
    structure = [extrude(rim, 0.11)]
    header = [extrude(rim, 0.125, H - 0.13)]
    panels = []
    glazing = []
    rubber = []
    brightwork = []
    waist = []
    wave = []
    liner, valance, courtesy = [], [], []
    for i, (a, c) in enumerate(zip(rim, rim[1:] + rim[:1])):
        a = np.asarray(a)
        c = np.asarray(c)
        v = c - a
        length = np.linalg.norm(v)
        d = v / length
        out = np.array([d[1], -d[0]])
        long = abs(v[0]) > 4
        end = abs(v[1]) > 2
        door_edge = long and abs(a[1] - inside * W) < 0.01
        spans = (
            [(0, length)]
            if not door_edge
            else [(0, length / 2 - DOOR_HALF), (length / 2 + DOOR_HALF, length)]
        )
        header.append(belt_panel(a, c, H - 0.245, H - 0.11, 0.087))
        for low, high in spans:
            x = a + d * low
            y = a + d * high
            structure.append(belt_panel(x, y, 0.105, 0.91, 0.085))
            liner.append(
                belt_panel(x - 0.054 * out, y - 0.054 * out, 0.13, 0.91, 0.018)
            )
            valance.append(
                belt_panel(x - 0.052 * out, y - 0.052 * out, H - 0.34, H - 0.15, 0.026)
            )
            if long:
                courtesy.append(
                    belt_panel(
                        x + 0.07 * d - 0.057 * out,
                        y - 0.07 * d - 0.057 * out,
                        H - 0.34,
                        H - 0.306,
                        0.032,
                    )
                )
            panels.append(
                belt_panel(
                    x + 0.028 * d + 0.056 * out,
                    y - 0.028 * d + 0.056 * out,
                    0.205,
                    0.836,
                    0.024,
                )
            )
            waist.extend(
                [
                    belt_panel(x + 0.055 * out, y + 0.055 * out, 0.866, 0.906, 0.033),
                    belt_panel(x + 0.056 * out, y + 0.056 * out, 0.135, 0.174, 0.035),
                ]
            )
            if door_edge or long or end:
                count = max(1, round((high - low) / 1.36)) if long else 2
            else:
                count = 1
            for k in range(count):
                p = x + d * ((high - low) * k / count)
                q = x + d * ((high - low) * (k + 1) / count)
                structure.append(
                    belt_panel(p - 0.030 * d, p + 0.030 * d, 0.90, H - 0.21, 0.069)
                )
                rubber.extend(
                    [
                        belt_panel(p + 0.026 * d, q - 0.027 * d, 0.918, 0.957, 0.036),
                        belt_panel(
                            p + 0.026 * d, q - 0.027 * d, H - 0.278, H - 0.24, 0.036
                        ),
                    ]
                )
                glazing.append(
                    belt_panel(p + 0.034 * d, q - 0.034 * d, 0.945, H - 0.27, 0.012)
                )
                if long or end:
                    brightwork.append(
                        belt_panel(
                            p + 0.019 * d + 0.018 * out,
                            q - 0.020 * d + 0.018 * out,
                            1.94,
                            1.97,
                            0.031,
                        )
                    )
        # The livery follows the lower side panels without crossing the doors.
        if long:
            for low, high in spans:
                if high - low < 1.0:
                    continue
                fractions = np.linspace(0, 1, 30)
                u = low + fractions * (high - low)
                centres = a + u[:, None] * d + 0.075 * out
                curve = (
                    0.43
                    + 0.10 * np.sin(2 * np.pi * (fractions - 0.30))
                    + 0.048 * np.sin(4 * np.pi * (fractions + 0.03))
                )
                for y_offset, thickness in ((0.0, 0.031), (-0.065, 0.010)):
                    verts = np.empty((2 * len(u), 3))
                    verts[::2, :2] = verts[1::2, :2] = centres
                    verts[::2, 2] = curve + y_offset
                    verts[1::2, 2] = curve + y_offset + thickness
                    faces = [
                        tri
                        for j in range(len(u) - 1)
                        for tri in (
                            (2 * j, 2 * j + 2, 2 * j + 1),
                            (2 * j + 1, 2 * j + 2, 2 * j + 3),
                        )
                    ]
                    wave.append(mesh_from(verts, faces))
    add("", structure, bright, "vehicle")
    add("header", header, "#e2d5ae" if key == "a" else bright, "vehicle")
    add("interior_liner", liner + valance, "#e6ddc6", "wall")
    add(
        "interior_floor",
        extrude(np.asarray(rim) * [0.983, 0.965], 0.022, 0.111),
        "#81877d",
        "floor",
    )
    add(
        "interior_headliner",
        extrude(np.asarray(rim) * [0.986, 0.974], 0.024, H - 0.158),
        "#e4dfcd",
        "wall",
    )
    add("valance_lights", courtesy, "#ffe8b5", "sign")
    add("side_panels", panels, "#b44936" if key == "a" else "#e5e8de", "vehicle")
    add("waist_trim", waist, trim)
    add("livery", wave, "#e3b75a" if key == "a" else trim, "ornament")
    add("seals", rubber, "#273437")
    add("sashes", brightwork, "#9caaa7")
    add("glazing", glazing, "#829d9e", "glass")
    add_cabin_lights(add, rim, inside)
    # A drained roof, inspection hatch, louvres and two soft rain lips.
    roof = loft(
        [
            (np.asarray(rim) * 1.018, H - 0.025),
            (np.asarray(rim) * 1.018, H + 0.045),
            (np.asarray(rim) * [0.95, 0.88], H + 0.15),
        ]
    )
    add(
        "roof",
        [
            roof,
            box(0.90, 0.78, 0.095, (-1.94, 0, H + 0.194)),
            box(0.7, 0.66, 0.12, (1.97, 0, H + 0.205)),
        ],
        "#dddcc9",
        "roof",
    )
    add(
        "roof_grilles",
        [box(0.045, 0.54, 0.035, (1.72 + k * 0.081, 0, H + 0.277)) for k in range(7)],
        "#626d6a",
        "equipment",
    )
    # Underside runners, panel fasteners and the removable floor crossmembers.
    beams = [box(5.65, 0.09, 0.16, (0, y, -0.058)) for y in (-0.98, 0.98)]
    beams.extend(
        box(0.082, 2.72, 0.085, (x, 0, -0.069)) for x in np.linspace(-2.65, 2.65, 8)
    )
    for x in (-1.96, 1.96):
        beams.append(box(0.72, 1.01, 0.14, (x, 0, -0.12)))
    add("underside", beams, "#495553", "equipment")
    fittings = []
    for sy in (-1, 1):
        for x in np.linspace(-2.73, 2.73, 10):
            if sy == inside and abs(x) < DOOR_HALF:
                continue
            fittings.append(
                translate(
                    rotate(cylinder(0.031, 0.014, 8), -90 * sy, (1, 0, 0)),
                    x,
                    sy * (W + 0.066),
                    0.785,
                )
            )
    add("fasteners", fittings, "#92968c", "equipment")


def add_cabin_interior(add, inside):
    """Fit the passenger room with rails, straps, a console, lighting and occupants."""
    L, W, H = CAR_L / 2, CAR_W / 2, CAR_H
    # Cabin fittings stay visible through the individual panes.
    inner = [
        box(0.55, 1.72, 0.08, (2.59, 0, 0.58)),
        box(0.48, 1.36, 0.08, (-2.60, -0.13, 0.58)),
        box(0.58, 0.52, 0.17, (-2.25, -0.86, 0.99)),
        box(0.33, 0.36, 0.80, (-2.25, -0.86, 0.51)),
    ]
    for x in (-2.60, 2.59):
        for y in (-0.53, 0.53):
            inner.append(box(0.09, 0.09, 0.43, (x, y, 0.345)))
    bars = []
    straps = []
    fixtures = []
    for sy in (-1, 1):
        for z in (1.19, 1.48):
            for x0, x1 in (
                [(-L + 0.18, -0.76), (0.76, L - 0.18)]
                if sy == inside
                else [(-L + 0.18, L - 0.18)]
            ):
                bars.append(
                    tube([(x0, sy * (W - 0.12), z), (x1, sy * (W - 0.12), z)], 0.023, 8)
                )
        bars.append(tube([(-2.68, sy * 0.64, 2.34), (2.68, sy * 0.64, 2.34)], 0.026, 8))
        for x in (-2.37, -1.50, -0.50, 0.55, 1.52, 2.37):
            bars.append(
                tube([(x, sy * 0.64, 2.34), (x, sy * 0.64, H - 0.08)], 0.023, 6)
            )
            straps.append(
                tube(
                    [
                        (x, sy * 0.64, 2.34),
                        (x - 0.085, sy * 0.64, 2.08),
                        (x + 0.085, sy * 0.64, 2.08),
                        (x, sy * 0.64, 2.34),
                    ],
                    0.019,
                    6,
                )
            )
        half_length, offset, underside = CEILING_STRIP
        fixtures.append(box(2 * half_length, 0.092, 0.038, (0, sy * offset, underside + 0.019)))
    add("interior", inner, "#b69a76", "equipment")
    add("rails", bars, "#b6c0b5", "equipment")
    add("straps", straps, "#4c5551", "equipment")
    add("ceiling_light", fixtures, "#fff0d7", "sign")
    add(
        "marker_lights",
        [
            box(0.034, 0.102, 0.093, (sx * (L + 0.035), y, 0.917))
            for sx in (-1, 1)
            for y in (-1.07, 1.07)
        ],
        "#f7cc91",
        "sign",
    )
    for part, meshes in shape_passengers().items():
        color = {
            "trousers": "#3c4546",
            "hair": "#34302e",
            "skin": "#bd9375",
            "coats_navy": "#40596b",
            "coats_jade": "#668075",
            "coats_ochre": "#aa7154",
        }[part]
        add(part, meshes, color, "ornament")


def add_sliding_doors(add, b, name, anchor, tangent, inside, bright, groups):
    """Two leaves slide into opposite pockets along the island-facing wall."""
    W = CAR_W / 2
    for sign, tag in [(-1, "door_left"), (1, "door_right")]:
        x = sign * DOOR_HALF / 2
        y = inside * (W + 0.072)
        leaf = [
            box(DOOR_HALF - 0.016, 0.052, 0.73, (x, y, 0.497)),
            box(DOOR_HALF - 0.016, 0.052, 0.20, (x, y, 2.39)),
        ]
        for sx in (-1, 1):
            leaf.append(
                box(0.043, 0.058, 1.47, (x + sx * (DOOR_HALF / 2 - 0.025), y, 1.59))
            )
        group = add(tag, leaf, bright, "door")
        add(
            tag + "_outline_lights",
            box(DOOR_HALF - 0.032, 0.024, 0.046, (x, y + inside * 0.033, LIGHT_BELTS[0])),
            "#efe8d4",
            "sign",
            group,
        )
        add(
            tag + "_pane",
            box(DOOR_HALF - 0.085, 0.014, 1.42, (x, y, 1.57)),
            "#8aa5a1",
            "glass",
            group,
        )
        add(
            tag + "_handle",
            box(0.03, 0.045, 0.24, (x - sign * 0.244, y + inside * 0.041, 1.12)),
            "#aab5ad",
            "equipment",
            group,
        )
        b.joint(
            group + "_slide",
            "prismatic",
            group,
            anchor,
            (*tangent * sign, 0.0),
            0.0,
            DOOR_HALF + 0.08,
            parent=name,
        )
        groups[group] = {"role": "door", "travel": sign * (DOOR_HALF + 0.08)}


def add_running_gear(add):
    """The suspension stays plumb, while the wheel carriage and access cage pitch with the cables."""
    H = CAR_H
    # Four splayed suspension arms with angled cross-bracing and a small inspection ladder.
    zt = ROPE_OVER_FLOOR
    hang = []
    ladder = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            hang.append(
                beam(
                    (sx * 2.15, sy * 0.89, H + 0.12),
                    (sx * 0.61, sy * 0.35, zt - 0.34),
                    0.145,
                    0.11,
                )
            )
            hang.append(box(0.37, 0.31, 0.15, (sx * 2.11, sy * 0.89, H + 0.15)))
        hang.append(beam((sx * 1.33, -0.61, 4.49), (sx * 1.33, 0.61, 4.49), 0.125))
    for sy in (-1, 1):
        hang.append(beam((-1.25, sy * 0.60, 4.64), (1.25, sy * 0.60, 4.64), 0.105))
        hang.append(
            beam((-0.61, sy * 0.35, zt - 0.34), (0.61, sy * 0.35, zt - 0.34), 0.15)
        )
    for u in (-0.19, 0.19):
        ladder.append(beam((-1.97, u, H + 0.16), (-0.54, u, zt - 0.34), 0.04))
    for f in np.linspace(0.06, 0.93, 9):
        x = -1.97 + 1.43 * f
        z = H + 0.16 + (zt - 0.34 - H - 0.16) * f
        ladder.append(tube([(x, -0.20, z), (x, 0.20, z)], 0.025, 8))
    add("hanger", hang, "#7d837b")
    add("ladder", ladder, "#acae9d", "equipment")
    bogie = []
    hubs = []
    for sy in (-1, 1):
        y = sy * ROPE_GAUGE / 2
        bogie.append(box(3.24, 0.108, 0.15, (0, y + sy * 0.18, zt + 0.40)))
        for x in (-1.38, -0.96, -0.40, 0, 0.40, 0.96, 1.38):
            for rad, thick, dy in (
                (0.195, 0.12, 0),
                (0.222, 0.033, 0.078),
                (0.222, 0.033, -0.078),
            ):
                wheel = rotate(
                    cylinder(rad, thick, 16, (0, 0, -thick / 2)), 90, (1, 0, 0)
                )
                bogie.append(translate(wheel, x, y + dy, zt + 0.242))
            hub = rotate(cylinder(0.065, 0.08, 12, (0, 0, -0.04)), 90, (1, 0, 0))
            hubs.append(translate(hub, x, y + sy * 0.265, zt + 0.242))
        for x in (-1.12, 1.12):
            bogie.append(
                beam((x, y, zt + 0.40), (x * 0.51, sy * 0.34, zt - 0.36), 0.135)
            )
        bogie.append(box(0.68, 0.14, 0.14, (0, sy * 0.21, zt - HAUL_DROP)))
    bogie.append(box(1.64, 1.28, 0.13, (0, 0, zt - 0.29)))
    truck = add("bogie", bogie, "#394345", "equipment")
    add("hub", hubs, "#858579", "equipment", truck)
    # Inspection footboard and the open steel guard visible alongside the wheel train.
    grid = []
    for y in (-0.92, 0.92):
        for z in (-0.36, 0.10, 0.63):
            grid.append(beam((-1.43, y, zt + z), (1.43, y, zt + z), 0.036))
        for x in np.linspace(-1.43, 1.43, 9):
            grid.append(beam((x, y, zt - 0.36), (x, y, zt + 0.63), 0.025))
        for x in np.linspace(-1.33, 1.33, 14):
            grid.append(beam((x, y, zt - 0.35), (x, y * 0.56, zt - 0.35), 0.027))
    add("maintenance", grid, "#717d79", "equipment", truck)
    return truck


def add_cabin(b, key, line, rope, s, side, dock_a, dock_b):
    """One open-framed tram with independently glazed sliding doors and a pitching wheel carriage."""
    name = "cabin_" + key
    anchor = np.r_[line.xy(s, side * TRACK_U), rope.z(s)]
    heading = line.bearing(s)
    pitch = math.degrees(math.atan(rope.slope(s)))
    tangent = line.tangent(s)
    normal = line.normal(s)
    floor = -ROPE_OVER_FLOOR
    trim = "#c03b30" if key == "a" else "#607c86"
    bright = "#c54835" if key == "a" else "#b6c3c1"
    ink = "#f1dfc4" if key == "a" else "#274c60"
    groups = {}

    def add(part, meshes, color, sem="structure", parent=None):
        local = merge(meshes) if isinstance(meshes, (tuple, list)) else meshes
        if part in ("bogie", "hub", "maintenance"):
            local = rotate(local, -pitch, (0, 1, 0), about=(0, 0, ROPE_OVER_FLOOR))
        world = translate(rotate_z(translate(local, 0, 0, floor), heading), *anchor)
        full = name + ("_" + part if part else "")
        b.add(
            full,
            world,
            hex_color(color),
            sem,
            parent=parent or (name if part else None),
        )
        return full

    def lettering(text, x, y, z, n, w, h, color):
        p = anchor + np.r_[x * tangent + y * normal, floor + z]
        face = n[0] * tangent + n[1] * normal
        inscribe(b, text, p, face, w, h, color, name)

    add_body_shell(add, key, -side, trim, bright)
    add_cabin_interior(add, -side)
    add_sliding_doors(add, b, name, anchor, tangent, -side, bright, groups)
    truck = add_running_gear(add)
    groups[truck] = {"role": "bogie"}
    for sx in (-1, 1):
        lettering(
            "长 江 索 道", sx * (CAR_L / 2 + 0.073), 0, 0.526, (sx, 0), 1.74, 0.39, ink
        )
    lettering(
        "01" if key == "a" else "02",
        -2.30,
        side * (CAR_W / 2 + 0.078),
        0.65,
        (0, side),
        0.39,
        0.22,
        ink,
    )
    b.joint(
        name + "_run",
        "prismatic",
        name,
        anchor,
        rope.axis(line, s),
        lower=-rope.arc(dock_a, s),
        upper=rope.arc(s, dock_b),
    )
    b.cableway["cars"][name] = dict(
        lateral=side * TRACK_U, restPitch=math.radians(pitch), groups=groups
    )


# ------------------------------------------------------------------------------- the cableway


def rope_line(line):
    """The RopeLine this model uses: saddle frames just inside both station fronts."""
    z_a = GROUND["xinhua"] + PLATFORM["xinhua"] + ROPE_OVER_FLOOR
    z_b = GROUND["shangxin"] + PLATFORM["shangxin"] + ROPE_OVER_FLOOR
    return RopeLine(
        S_SADDLE["xinhua"], z_a, line.length - S_SADDLE["shangxin"], z_b, SAG
    )


def build_building(spec):
    b = Building(spec)
    line = Centreline(spec["site"]["path"])
    L = line.length
    rope = rope_line(line)
    s0, s1 = S_ANCHOR, L - S_ANCHOR

    # A double carrying and double hauling arrangement on each track.
    track, haul = [], []
    for side in (-1, 1):
        for g in (-ROPE_GAUGE / 2, ROPE_GAUGE / 2):
            track.append(
                shape_rope(line, rope, s0, s1, side * TRACK_U + g, 0.0, ROPE_RADIUS)
            )
        for g in (-0.21, 0.21):
            haul.append(
                shape_rope(
                    line,
                    rope,
                    s0 + 2.2,
                    s1 - 2.2,
                    side * TRACK_U + g,
                    -HAUL_DROP,
                    0.031,
                )
            )
    b.add("track_ropes", merge(track), ROPE, "cable")
    b.add("haul_ropes", merge(haul), ROPE, "cable")

    shields = [
        shape_rope(line, rope, s0, s1, side * 6.55, FRAME_OVER_ROPE - 0.17, 0.026)
        for side in (-1, 1)
    ]
    b.add("lightning_wires", merge(shields), hex_color("#687272"), "cable")

    # --- support frames at both ends, on the station ground
    sad_a, sh_a = add_end_frame(
        b,
        "frame_xinhua",
        line,
        rope,
        S_SADDLE["xinhua"],
        S_ANCHOR,
        GROUND["xinhua"],
        GROUND["xinhua"] + PLATFORM["xinhua"],
    )
    sad_b, sh_b = add_end_frame(
        b,
        "frame_shangxin",
        line,
        rope,
        L - S_SADDLE["shangxin"],
        L - S_ANCHOR,
        GROUND["shangxin"],
        GROUND["shangxin"] + PLATFORM["shangxin"],
    )
    b.add("saddles", merge(sad_a + sad_b), STEEL, "equipment")
    b.add("sheaves", merge(sh_a + sh_b), STEEL, "equipment")

    # --- the two cabins (jig-back: one on each track, mirrored positions)
    dock_a, dock_b = S_DOCK["xinhua"], L - S_DOCK["shangxin"]
    # Sample the very same catenary and station saddles used for the steelwork.
    stations = np.unique(
        np.r_[dock_a, rope.s_a, np.arange(rope.s_a, rope.s_b, 5.0), rope.s_b, dock_b]
    )
    path = [
        [round(rope.arc(dock_a, s), 5), *np.round(line.xy(s), 5), round(rope.z(s), 5)]
        for s in stations
    ]
    b.cableway = dict(
        path=path,
        direction=line.direction.tolist(),
        lighting=dict(floorDrop=ROPE_OVER_FLOOR, halfSize=[CAR_L / 2, CAR_W / 2],
                      belts=LIGHT_BELTS, posts=LIGHT_POSTS, ceiling=CEILING_STRIP),
        cars={},
        travel=252,
        dwell=18,
        ramp=13,
    )
    for key, side in (("a", 1), ("b", -1)):
        s = rope.s_a + CABIN_AT[key] * (rope.s_b - rope.s_a)
        add_cabin(b, key, line, rope, s, side, dock_a, dock_b)
    return b


def run_tests(b):
    line = Centreline(b.spec["site"]["path"])
    rope = rope_line(line)
    L = line.length
    # vertical interval between the two platforms: 47 m
    interval = (GROUND["xinhua"] + PLATFORM["xinhua"]) - (
        GROUND["shangxin"] + PLATFORM["shangxin"]
    )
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
        assert rope.z(s) - ROPE_OVER_FLOOR > max(line.terrain(s), 0.0) + 5.0, (
            "cabin hits the ground at s=%.0f" % s
        )
    # the mesh follows the catenary
    v = b.parts["track_ropes"].mesh.vertices
    mid = line.xy(L / 2)
    near = v[np.linalg.norm(v[:, :2] - mid, axis=1) < 12.0]
    assert len(near) and abs(near[:, 2].mean() - rope.z(L / 2)) < 0.6
    # frames stand on the station ground and carry the ropes
    for name, key in (("frame_xinhua", "xinhua"), ("frame_shangxin", "shangxin")):
        lo, hi = b.parts[name].mesh.bounds
        assert (
            lo[2] <= GROUND[key] - 0.5
            and hi[2] >= GROUND[key] + PLATFORM[key] + ROPE_OVER_FLOOR + 1.0
        )
    # cabins: separate parts on prismatic joints along the rope
    for key in ("a", "b"):
        j = b.joints["cabin_%s_run" % key]
        assert j.kind == "prismatic" and abs(np.linalg.norm(j.axis) - 1.0) < 1e-6
        s = rope.s_a + CABIN_AT[key] * (rope.s_b - rope.s_a)
        assert np.allclose(j.axis, rope.axis(line, s), atol=1e-6) and j.axis[2] < 0.0
        assert j.lower < 0.0 < j.upper and abs((j.upper - j.lower) - total) < 0.5
        cab = b.parts["cabin_" + key].mesh.bounds
        assert abs(cab[0][2] - (rope.z(s) - ROPE_OVER_FLOOR)) < 0.05, (
            "cabin floor level"
        )
    route = np.asarray(b.cableway["path"])
    assert np.all(np.diff(route[:, 0]) > 0) and abs(route[-1, 0] - total) < 1.0e-4
    assert 2 * TRACK_U - CAR_W > 4.0
    for k in ("a", "b"):
        name = "cabin_" + k
        assert (
            b.parts[name + "_glazing"].parent == name
            and b.parts[name + "_hub"].parent == name + "_bogie"
        )
        assert all(
            b.parts[name + "_door_" + side + "_pane"].parent == name + "_door_" + side
            for side in ("left", "right")
        )
    assert b.triangle_count() < 120000
