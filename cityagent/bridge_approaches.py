"""Bridge-to-street transitions. All distances and elevations use the scene's metre grid."""

from collections import Counter, defaultdict

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from . import bridge_lamps, road_graph
from .liziba import RIVER_SPANS
from .road_details import Batch, xyz
from .theatre import ground_height
from .skills.hongya_frontage import graded_rim

STONE = (0.53, 0.52, 0.49)
PALE = (0.70, 0.68, 0.61)
PAVER = (0.56, 0.55, 0.52)
STEEL = (0.39, 0.43, 0.43)
DARK = (0.18, 0.21, 0.22)
RECESS = (0.105, 0.12, 0.12)
ZINC = (0.64, 0.67, 0.65)
BRASS = (0.76, 0.64, 0.40)
LENS = (0.95, 0.85, 0.60)
SOIL = (0.34, 0.35, 0.26)

# Banks follow the authored path in each spec, not a common north/south ordering.
# These are the OSM approaches connected to the through road or its adjacent footways.
BANKS = {
    "qiansimen_bridge": (
        ("qianYuzhong", "千厮门 · 沧白路", (345984423, 672164472, 672164473)),
        (
            "qianJiangbei",
            "千厮门 · 江北城南大街",
            (345984420, 345984426, 345984428, 345984429, 1416554068, 1416554078),
        ),
    ),
    "dongshuimen_bridge": (
        (
            "dongNanan",
            "东水门 · 上新街涂山路",
            (
                1383565787,
                533423639,
                533423640,
                533423645,
                1526703964,
                1526703955,
                1526703956,
            ),
        ),
        (
            "dongYuzhong",
            "东水门 · 打铜街",
            (533423647, 464099743, 831047004, 1526449547),
        ),
    ),
    "huanghuayuan_bridge": (
        (
            "huangYuzhong",
            "黄花园 · 渝中立交",
            (1531447154, 1531447205, 176330525, 43546530, 39933918, 815816606),
        ),
        (
            "huangJiangbei",
            "黄花园 · 渝鲁大道",
            (1479620115, 1526677125, 1526677124, 230585713),
        ),
    ),
    "shibanpo_bridge": (
        (
            "shiNanan",
            "石板坡双桥 · 江南大道",
            (49182292, 49182296, 278436189, 1527185284, 235468324),
        ),
        (
            "shiYuzhong",
            "石板坡双桥 · 石板坡立交",
            (49182297, 49182361, 49182406, 49182367, 247040106, 49182359, 49182356),
        ),
    ),
    "chaotianmen_bridge": (
        (
            "chaoNanan",
            "朝天门 · 弹子石引桥",
            (137432994, 137405981, 919616006, 919616007, 1177468135, 1177468136),
        ),
        (
            "chaoJiangbei",
            "朝天门 · 五红路引桥",
            (137406458, 137432989, 919616008, 919616009, 458576613),
        ),
    ),
}
WEST_BANKS = {
    40541136: (("yuaoJiangbei", "渝澳 · 华新街"), ("yuaoYuzhong", "渝澳 · 牛角沱")),
    40541141: (
        ("niuYuzhong", "嘉陵江大桥 · 牛角沱"),
        ("niuJiangbei", "嘉陵江大桥 · 华新街"),
    ),
}


def section(line, pos, direction, surface):
    """Measure the actual paved bands. In particular never bridge the gap between twin decks."""
    o = np.asarray(line.interpolate(pos).coords[0])
    tangent = (
        road_graph.unit(
            np.asarray(line.interpolate(min(line.length, pos + 0.2)).coords[0])
            - np.asarray(line.interpolate(max(0.0, pos - 0.2)).coords[0])
        )
        * direction
    )
    left = np.array([-tangent[1], tangent[0]])
    cut = LineString([o - 70 * left, o + 70 * left])
    intervals = sorted(
        tuple(sorted((np.asarray(seg.coords)[[0, -1]] - o) @ left))
        for seg in road_graph.lines(surface.outline.intersection(cut))
        if seg.length > 0.04
    )
    bands = []
    for a, b in intervals:
        if bands and a - bands[-1][1] < 0.12:
            bands[-1][1] = max(bands[-1][1], b)
        else:
            bands.append([a, b])
    return o, tangent, left, bands


# Eight corners and outward-wound faces of an oriented block.
_CORNERS = (
    np.array(
        [
            [-1, -1, -1],
            [1, -1, -1],
            [1, 1, -1],
            [-1, 1, -1],
            [-1, -1, 1],
            [1, -1, 1],
            [1, 1, 1],
            [-1, 1, 1],
        ]
    )
    / 2
)
_FACES = [
    [0, 2, 1],
    [0, 3, 2],
    [4, 5, 6],
    [4, 6, 7],
    [0, 1, 5],
    [0, 5, 4],
    [1, 2, 6],
    [1, 6, 5],
    [2, 3, 7],
    [2, 7, 6],
    [3, 0, 4],
    [3, 4, 7],
]


class Landing(Batch):
    def __init__(self):
        super().__init__()
        self.lamps = []
        self.pavement = bridge_lamps.Pavement()
        self.signs = []
        self.counts = Counter()

    def block(self, xy, z, tangent, size, color, glow=0):
        a, b, h = (_CORNERS * np.array(size)).T
        side = np.array([-tangent[1], tangent[0]])
        self.add(
            xyz(xy + a[:, None] * tangent + b[:, None] * side, z + h),
            _FACES,
            color,
            glow,
        )

    def lip(self, coords, outward, cross_section, color, glow=0):
        """Sweep a kerb, W-beam, handhold or nosing over a graded, possibly curved alignment."""
        sides = [coords + xyz(outward * u, h) for u, h in cross_section]
        for a, b in zip(sides, sides[1:]):
            self.band(a, b, color, glow)

    def beacon(self, xy, z, tangent, size=(0.25, 0.18, 0.13), radius=5):
        self.block(xy, z, tangent, size, LENS, 0.87)
        self.lamps.append((np.r_[xy, z], radius))

    def parts(self):
        out = []
        for mesh, col, code in super().parts():
            if code < 0.5 and self.lamps:
                level = np.full(len(mesh.vertices), max(0.025, code))
                for bulb, radius in self.lamps:
                    level += (
                        0.29
                        * np.maximum(
                            1 - np.linalg.norm(mesh.vertices - bulb, axis=1) / radius, 0
                        )
                        ** 2
                    )
                code = np.minimum(level, 0.46)
            out.append((mesh, col, code))
        return out


def expansion(site, xy, tangent, left, lo, hi, height):
    """Recessed elastomer strip held by two steel lips, individually seated on the carriageway."""
    if hi - lo < 1.4:
        return
    u = np.linspace(lo + 0.06, hi - 0.06, max(2, int((hi - lo) / 2.3) + 1))
    axis = xy + u[:, None] * left
    level = np.array([height(v) for v in axis])

    def row(s, h):
        return xyz(axis + s * tangent, level + h)

    site.band(row(-0.25, 0.033), row(0.25, 0.033), DARK, 0.07)
    for side in (-1, 1):
        site.band(row(side * 0.25, 0.046), row(side * 0.126, 0.046), ZINC, 0.12)
    # The finger ends alternate across the seal, with a visible black gap for movement.
    for k, t in enumerate(np.arange(lo + 0.21, hi - 0.16, 0.32)):
        pt = xy + t * left + (0.048 if k % 2 else -0.048) * tangent
        site.block(
            pt,
            float(np.interp(t, u, level)) + 0.047,
            tangent,
            (0.23, 0.105, 0.018),
            STEEL,
            0.10,
        )
    site.counts["deck_joints"] += 1


def bridge_walk(site, rows, surface, side, key):
    track = []
    for o, d, n, bands in rows:
        if not bands:
            return
        a, b = bands[0 if side < 0 else -1]
        outer = a if side < 0 else b
        xy = o + n * outer
        track.append(
            (xy, d, n * side, surface.height(o + (outer - side * 0.12) * n), b - a)
        )
    xy, d, n, z, w = map(np.array, zip(*track))

    def edge(offset, h):
        return xyz(
            xy + n * offset[:, None] if np.ndim(offset) else xy + n * offset, z + h
        )

    site.band(edge(-0.18, 0.032), edge(-w + 0.18, 0.032), PAVER, 0.07)
    site.band(edge(-0.24, 0.045), edge(-0.42, 0.045), PALE, 0.09)
    # The pale coping and the recessed panels below it make the end of the
    # viaduct legible from the lower road as well as from the bridge pavement.
    edge_line = edge(0.045, 0)
    site.lip(
        edge_line,
        n,
        [
            (0, -0.83),
            (0.12, -0.79),
            (0.12, -0.19),
            (0.24, -0.15),
            (0.24, 0.035),
            (-0.08, 0.035),
        ],
        STONE,
        0.09,
    )
    for j in range(2, len(xy) - 2, 4):
        p = xy[j] + n[j] * 0.19
        site.block(p, z[j] - 0.45, d[j], (0.12, 0.13, 0.67), DARK, 0.06)
        if j % 8 == 2:
            site.block(
                p + n[j] * 0.06, z[j] - 0.42, d[j], (0.30, 0.10, 0.40), ZINC, 0.11
            )
    # Course joints are physical and follow the changing width at the Hongya exit.
    for k in range(2, len(xy) - 1, 2):
        outside = xy[k] - n[k] * 0.17
        inside = xy[k] - n[k] * (w[k] - 0.17)
        site.band(
            xyz(np.array([outside, inside]) - d[k] * 0.037, z[k] + 0.052),
            xyz(np.array([outside, inside]) + d[k] * 0.037, z[k] + 0.052),
            STEEL,
            0.05,
        )
    for u in (0, 0.115, 0.23):
        site.band(
            edge(-w * 0.52 + u, 0.049), edge(-w * 0.52 + u + 0.047, 0.049), BRASS, 0.12
        )
    # Small fixtures bolt to the outer fascia, leaving the full walking surface open.
    for k in range(6, len(xy) - 1, 8):
        p = xy[k] + n[k] * 0.055
        site.block(p, z[k] - 0.35, d[k], (1.28, 0.15, 0.32), STEEL, 0.08)
        site.beacon(p + n[k] * 0.08, z[k] - 0.33, d[k], (0.94, 0.065, 0.095), 7.3)
    site.counts["bridge_walk_m"] += round(float(road_graph.stations(xy)[-1]))
    # Frame the existing four sculptures with individual plinth wash lights.
    if key == "shibanpo_bridge":
        for k in (3, 6):
            p = xy[k] + n[k] * 0.02
            site.block(p, z[k] + 0.10, d[k], (0.48, 0.22, 0.20), DARK)
            site.beacon(p, z[k] + 0.215, d[k], (0.31, 0.17, 0.055), 8.4)


class Neighbours:
    def __init__(self, profiles):
        self.profiles = profiles
        self.lines = np.array([LineString(p.xy) for p in profiles], dtype=object)
        self.tree = shapely.STRtree(self.lines)

    def free_edge(self, p, points, z):
        """Leave holes at joining carriageways and footways; crossings on another level stay open."""
        keep = np.ones(len(points), bool)
        pp = shapely.points(points)
        pi, ri = self.tree.query(pp, predicate="dwithin", distance=17.0)
        for j in np.unique(ri):
            other = self.profiles[j]
            if other is p or other.way["tunnel"]:
                continue
            which = pi[ri == j]
            ds = shapely.distance(self.lines[j], pp[which])
            touch = which[ds < other.width / 2 + 0.42]
            if len(touch):
                t = shapely.line_locate_point(self.lines[j], pp[touch])
                other_z = np.interp(t, other.along, other.z)
                keep[touch[np.abs(other_z - z[touch]) < 3.0]] = False
        return keep


def road_edge(
    site, p, origin, inward, nearby, height_at, surface_offset=0.0, limit=104.0
):
    """Finish the *mapped* landward part of an approach, stopping each side at its own junctions."""
    if p.way["tunnel"]:
        return
    # Use the original road vertices too: an interpolated chord can cut across a switchback.
    at = np.unique(np.r_[p.along, np.arange(0, p.along[-1], 3.2)])
    xy = road_graph.interpolate(at, p.along, p.xy)
    level = np.interp(at, p.along, p.z) + surface_offset
    right = road_graph.unit(road_graph.interpolate(at, p.along, p.right))
    delta = xy - origin
    inside = (
        (delta @ inward <= 4.0)
        & (delta @ inward >= -limit)
        & (np.linalg.norm(delta, axis=1) <= limit + 5)
    )
    if hasattr(p, "free"):
        inside &= p.free(at, 1.25)
    if not np.any(inside):
        return
    heading = np.column_stack([-right[:, 1], right[:, 0]])
    for side in (-1, 1):
        normal = side * right
        point = xy + normal * (p.width / 2 + 0.06)
        # The west strip stores crossfall independently on the two sides of a street.
        z = (
            np.interp(at, p.along, p.right_z if side > 0 else p.left_z) + surface_offset
            if hasattr(p, "left_z")
            else level
        )
        ids = np.flatnonzero(inside)
        clear = np.zeros(len(at), bool)
        clear[ids] = nearby.free_edge(p, point[ids], z[ids])
        runs = np.flatnonzero(np.diff(np.r_[False, clear, False]))
        for start, stop in runs.reshape(-1, 2):
            if stop - start < 2 or at[stop - 1] - at[start] < 4.0:
                continue
            sel = slice(start, stop)
            edge = xyz(point[sel], z[sel])
            n = normal[sel]
            site.lip(
                edge,
                n,
                [
                    (-0.14, 0.038),
                    (0.12, 0.038),
                    (0.12, 0.19),
                    (0.46, 0.19),
                    (0.46, -0.22),
                ],
                STONE,
                0.07,
            )
            length = at[stop - 1] - at[start]
            if not p.motor:
                site.lip(edge, n, [(-0.41, 0.04), (-0.29, 0.04)], PALE, 0.09)
                site.counts["street_walk_m"] += round(length)
                continue
            rim = point[sel] + n * 0.46
            terrain_z = height_at(rim)
            elevated = z[sel] - terrain_z > 1.9
            cut_face = terrain_z - z[sel] > 0.22
            if np.any(cut_face):
                high = xyz(rim, terrain_z + 0.04)
                face = xyz(rim, z[sel] + 0.16)
                mask = cut_face[1:] | cut_face[:-1]
                site.band(face, high, STONE, 0.095, keep=mask)
                site.band(high, high + xyz(n * 0.20, 0.025), PALE, 0.11, keep=mask)
            # A real drop warrants a guard rail. At-grade urban intersections retain a low kerb.
            if (
                p.way["bridge"]
                or p.way["class"] in {"trunk", "trunk_link", "motorway_link"}
            ) and length > 7:
                site.lip(
                    edge,
                    n,
                    [
                        (0.25, 0.49),
                        (0.34, 0.59),
                        (0.26, 0.69),
                        (0.34, 0.79),
                        (0.25, 0.89),
                    ],
                    ZINC,
                    0.106,
                )
                site.lip(
                    edge, n, [(0.44, -0.18), (0.44, 0.16), (0.13, 0.16)], PALE, 0.07
                )
                if elevated.any():
                    depth = np.maximum(0.18, np.minimum(3.8, z[sel] - terrain_z))
                    site.band(
                        edge + xyz(n * 0.46, -0.16),
                        edge + xyz(n * 0.46, -depth),
                        STONE,
                        0.05,
                        keep=elevated[1:] & elevated[:-1],
                    )
                for s in np.arange(at[start] + 0.7, at[stop - 1] - 0.4, 4.1):
                    j = min(np.searchsorted(at, s), stop - 1)
                    site.block(
                        point[j] + normal[j] * 0.29,
                        z[j] + 0.45,
                        heading[j],
                        (0.12, 0.16, 0.83),
                        STEEL,
                        0.07,
                    )
            for s in np.arange(at[start] + 2.6, at[stop - 1] - 0.6, 11.8):
                j = min(np.searchsorted(at, s), stop - 1)
                pos = point[j] - normal[j] * 0.21
                site.block(
                    pos, z[j] + 0.045, heading[j], (0.82, 0.29, 0.055), DARK, 0.06
                )
                for dt in (-0.27, -0.09, 0.09, 0.27):
                    site.block(
                        pos + heading[j] * dt,
                        z[j] + 0.080,
                        heading[j],
                        (0.055, 0.24, 0.02),
                        ZINC,
                        0.09,
                    )
                if length > 9:
                    site.block(
                        point[j] + normal[j] * 0.26,
                        z[j] + 0.53,
                        heading[j],
                        (0.14, 0.14, 0.76),
                        STEEL,
                        0.08,
                    )
                    site.block(
                        point[j] + normal[j] * 0.26,
                        z[j] + 0.84,
                        heading[j],
                        (0.18, 0.16, 0.115),
                        LENS,
                        0.58,
                    )
            site.counts["road_edge_m"] += round(length)


def plaque(site, xy, z, normal, text):
    """A bridge name plate facing the water-side approach; nothing protrudes into a traffic lane."""
    direction = np.array([-normal[1], normal[0]])
    for offset in (-1.57, 1.57):
        site.block(
            xy + offset * direction,
            z + 1.13,
            direction,
            (0.14, 0.18, 2.26),
            STEEL,
            0.09,
        )
    site.block(xy, z + 2.04, direction, (4.55, 0.18, 0.92), DARK, 0.08)
    site.signs.append(
        dict(
            xy=(xy + 0.11 * normal).round(3).tolist(),
            z=round(float(z + 2.04), 3),
            front=normal.round(5).tolist(),
            name=text,
            bridge=True,
        )
    )
    site.beacon(xy + 0.12 * normal, z + 2.52, direction, (0.94, 0.17, 0.07), 6.5)


# Distances along the bridge, to its left, above the deck, and along to the look-at.
# Bank-side views include the first span when there is an unobstructed public approach.
CAMERAS = {
    "qianJiangbei": (-83, 29, 43, 8, 3.55),
    "shiNanan": (-102, -51, 58, 8, 3.55),
    "chaoJiangbei": (-103, 51, 45, 8, 3.55),
    "huangJiangbei": (-84, -30, 46, 8, 3.55),
    "nanjiYuzhong": (57, 25, 17, -2, 3.55),
    "nanjiNanan": (69, -13, 24, 0, 1.65),
}


def camera_pose(key, origin, inward, z):
    along, side, height, focus, rise = CAMERAS.get(key, (95, -65, 57, 1, 1.65))
    left = np.array([-inward[1], inward[0]])
    eye = origin + along * inward + side * left
    return dict(
        eye=np.round(np.r_[eye, z + height], 2).tolist(),
        at=np.round(np.r_[origin + focus * inward, z + rise], 2).tolist(),
        fitAspect=1.42,
    )


def approach_aprons(site, crossing, end, nearby, ways):
    """Taper the two asphalt shoulders from the measured deck edge to the signed street grade."""
    direction = 1 - 2 * end
    axis = crossing.axis
    origin, t, n, bands = section(
        axis, end * axis.length + direction * 1.2, direction, crossing.upper
    )
    for a, b in bands:
        sections = [(a, b)] if len(bands) > 1 else [(a, 0.0), (0.0, b)]
        for lo, hi in sections:
            mid = (lo + hi) / 2
            start = origin + mid * n
            target = Point(start - 16 * t)
            best = None
            for i in nearby.tree.query(target, predicate="dwithin", distance=12):
                p = nearby.profiles[i]
                if p.way["id"] not in ways or not p.motor or p.way["tunnel"]:
                    continue
                line = nearby.lines[i]
                u = line.project(target)
                center = np.asarray(line.interpolate(u).coords[0])
                norm = road_graph.unit(
                    road_graph.interpolate(np.array([u]), p.along, p.right)[0]
                )
                alignment = abs(norm @ n)
                level = np.interp(u, p.along, p.z)
                if (
                    alignment < 0.69
                    or (start - center) @ t < 7
                    or abs(level - crossing.upper.height(start)) > 4.5
                ):
                    continue
                score = (
                    line.distance(target)
                    + 6 * (1 - alignment)
                    + 0.35 * abs(level - crossing.upper.height(start))
                )
                if best is None or score < best[0]:
                    best = (score, p, u, center, norm * np.sign(norm @ n), level)
            if best is None:
                continue
            _, p, u, center, norm, level = best
            # Respect actual junction mouths and the separation between the parallel Shibanpo decks.
            if not p.free(u, 1.0):
                continue
            for side in (-1, 1):
                top = start + side * n * ((hi - lo) / 2 - 0.08)
                bottom = center + side * norm * (p.width / 2 - 0.035)
                t0 = np.linspace(0, 1, 8)
                outer = (1 - t0[:, None]) * top + t0[:, None] * bottom
                local = (
                    road_graph.unit((1 - t0[:, None]) * n + t0[:, None] * norm) * side
                )
                z = (1 - t0) * crossing.upper.height(top) + t0 * level
                if not nearby.free_edge(p, outer[-2:], z[-2:]).all():
                    continue
                shoulder = xyz(outer, z + 0.057)
                width = 0.12 + np.sin(np.pi * t0) * min(
                    0.84, abs((hi - lo - p.width) / 2) * 0.46 + 0.14
                )
                site.band(
                    shoulder - xyz(local * width[:, None], 0),
                    shoulder,
                    (0.39, 0.40, 0.395),
                    0.10,
                )
                site.lip(
                    shoulder,
                    local,
                    [(0, -0.44), (0.18, -0.44), (0.18, 0.095), (0, 0.095)],
                    STONE,
                    0.10,
                )
                site.counts["apron_returns"] += 1


def lower_road_joint(site, crossing, end):
    # The lower road/rail level enters the hillside *before* the upper abutment.
    # Find the real end of that mesh and leave the central railway corridor uninterrupted.
    d = 1 - 2 * end
    for distance in np.arange(4.0, 380.0, 4.0):
        o, t, n, bands = section(
            crossing.axis, end * crossing.axis.length + d * distance, d, crossing.lower
        )
        if not bands or max(b - a for a, b in bands) < 18:
            continue
        o, t, n, bands = section(
            crossing.axis,
            end * crossing.axis.length + d * (distance + 2),
            d,
            crossing.lower,
        )
        for a, b in bands:
            for lo, hi in ((a, min(b, -4.85)), (max(a, 4.85), b)):
                if hi - lo < 2:
                    continue
                expansion(site, o, t, n, lo, hi, crossing.lower.height)
                sign = np.sign(lo + hi)
                for m in (0, 4, 8, 12, 16, 20):
                    q = o + t * m + n * (4.79 * sign)
                    z = crossing.lower.height(q)
                    site.block(q, z + 0.27, t, (0.14, 0.14, 0.52), STEEL, 0.1)
                    site.beacon(q, z + 0.55, t, (0.20, 0.17, 0.10), 4.5)
                site.counts["lower_carriageways"] += 1
        break


def road_bank(crossing, end, network, nearby, ground, street_lights, terrain):
    key = crossing.key
    name, label, ways = BANKS[key][end]
    site = Landing()
    d = 1 if end == 0 else -1
    start = end * crossing.axis.length

    def at(offset, surface):
        return section(crossing.axis, start + d * offset, d, surface)

    origin, inward, _, _ = at(0, crossing.upper)
    height_at = graded_rim(ground, terrain, np.r_[origin - 146, origin + 146])
    o, t, n, bands = at(3.6, crossing.upper)
    z = crossing.upper.height(o + (bands[0][0] + bands[0][1]) * 0.5 * n)
    # Use the surveyed meshes for both the night lighting and its height above the road.
    # The adjacent tower faces, river, tracks and lower-level streets receive no duplicate light.
    # On Huanghuayuan the lamp rows continue across the full box-girder span.
    # Both approaches end at the same centre section so the light grids meet.
    full_span = crossing.key == "huanghuayuan_bridge"
    reach = crossing.axis.length / 2 if full_span else 130.
    positions = np.r_[np.arange(1., reach, 3.5), reach] if full_span else np.arange(1., 131., 3.5)
    rows = [at(s, crossing.upper) for s in positions]
    for index in range(len(bands)):
        # The flare at a particular abutment may change the number of separate strips.
        strips = []
        for center, tangent, normal, edges in rows:
            if index >= len(edges):
                break
            a, b = edges[index]
            pts = center + np.outer([a + 0.09, b - 0.09], normal)
            strips.append(xyz(pts, [crossing.upper.height(p) + 0.038 for p in pts]))
        if len(strips) > 1:
            strips = np.asarray(strips)
            site.pavement.add_strip(strips[:, 0], strips[:, 1])
    for pos in crossing.lamp_heads:
        if np.linalg.norm(pos[:2] - origin) < reach + 25:
            # Neighbouring bulbs contribute to both end grids at the centre joint.
            if not full_span or (crossing.axis.project(Point(pos[:2])) <= reach) == (end == 0):
                site.beacon(pos[:2], pos[2] - 0.10, inward, (0.86, 0.40, 0.075), 8.0)
            site.pavement.lights.append((pos, 24.0))
    for pos in street_lights:
        if np.linalg.norm(pos[:2] - origin) < 128:
            site.pavement.lights.append((pos, 19.0))
    for a, b in bands:
        expansion(site, o, t, n, a, b, crossing.upper.height)
    approach_aprons(site, crossing, end, nearby, ways)
    if crossing.lower is not None:
        lower_road_joint(site, crossing, end)
    walks = [at(s, crossing.walk) for s in np.arange(1.6, 67, 2.0)]
    for side in (-1, 1):
        bridge_walk(site, walks, crossing.walk, side, key)
    o, t, n, w = walks[11]
    if w:
        # Parallel to the parapet and on its *outside* face.
        p = o + (w[-1][1] + 0.22) * n
        plaque(
            site,
            p,
            crossing.walk.height(o + (w[-1][1] - 0.23) * n),
            n,
            {
                "qiansimen_bridge": "千厮门嘉陵江大桥",
                "dongshuimen_bridge": "东水门长江大桥",
                "shibanpo_bridge": "重庆长江大桥",
                "huanghuayuan_bridge": "黄花园嘉陵江大桥",
                "chaotianmen_bridge": "朝天门长江大桥",
            }[key],
        )
    for p in network.profiles:
        if p.way["id"] in ways:
            road_edge(site, p, origin, inward, nearby, height_at)
            if p.motor and not p.way["tunnel"]:
                bridge_lamps.profile_strip(p, origin, inward, site.pavement)
    return site, dict(
        key=name,
        label=label,
        view=camera_pose(name, origin, inward, z),
        counts=dict(site.counts),
    )


def west_bank(span, end, neighbours, ground):
    key = span.way["id"]
    name, label = WEST_BANKS[key][end]
    site = Landing()
    start = 0 if end == 0 else span.along[-1]
    d = 1 if end == 0 else -1
    s = start + d * np.linspace(
        0, span.along[-1] / 2, int(np.ceil(span.along[-1] / 4)) + 1
    )
    xy = road_graph.interpolate(s, span.along, span.xy)
    z = np.interp(s, span.along, span.z) + 0.21
    inward = road_graph.unit(xy[1] - xy[0])
    right = road_graph.frame(xy)
    heading = np.column_stack([-right[:, 1], right[:, 0]])
    width = span.width / 2
    site.pavement.add_strip(
        xyz(xy - right * (width - 0.06), z + 0.032),
        xyz(xy + right * (width - 0.06), z + 0.032),
    )
    expansion(site, xy[2], heading[2], -right[2], -width, width, lambda pt: z[2])
    for side in (-1, 1):
        n = side * right
        edge = xyz(xy + n * width, z)
        # Cantilevered footways and riveted outer beams are separate from the western carriageway.
        outer = 2.05 if key == 40541141 else 1.55
        site.lip(
            edge,
            n,
            [(0, 0.03), (0.10, 0.20), (outer, 0.20), (outer, -0.48), (0.10, -0.67)],
            PAVER,
            0.09,
        )
        site.lip(edge, n, [(outer - 0.30, 0.235), (outer - 0.50, 0.235)], PALE, 0.12)
        for h in (0.56, 0.89, 1.30):
            site.lip(
                edge,
                n,
                [
                    (outer - 0.15, h),
                    (outer - 0.15, h + 0.075),
                    (outer - 0.06, h + 0.075),
                ],
                STEEL,
                0.08,
            )
        for j in range(0, len(xy), 2):
            pt = xy[j] + n[j] * (width + outer - 0.11)
            site.block(pt, z[j] + 0.75, heading[j], (0.12, 0.14, 1.12), STEEL, 0.08)
            if j % 8 == 0:
                site.beacon(pt, z[j] + 1.34, heading[j], (0.20, 0.18, 0.09), 6)
        for j in range(7 if side < 0 else 15, len(xy), 17):
            base = xy[j] + n[j] * (width + outer - 0.54)
            bridge_lamps.streetlamp(site, base, z[j] + 0.20, heading[j], n[j])
        # The original bridge has riveted steel fascia. The companion crossing
        # has a deeper concrete edge beam. Continue the footway over mid-river.
        if key == 40541141:
            site.lip(
                edge,
                n,
                [
                    (-0.26, -0.42),
                    (-0.26, -1.50),
                    (0.13, -1.50),
                    (0.13, -1.36),
                    (-0.14, -1.36),
                    (-0.14, -0.42),
                ],
                STEEL,
                0.055,
            )
            for j in range(2, min(len(xy), 39), 2):
                site.block(
                    xy[j] + n[j] * width,
                    z[j] - 0.88,
                    heading[j],
                    (0.15, 0.32, 1.00),
                    ZINC,
                    0.065,
                )
        else:
            site.lip(
                edge,
                n,
                [(0, -0.38), (-0.37, -1.38), (-0.91, -1.38), (-1.15, -0.30)],
                STONE,
                0.07,
            )
        site.counts["bridge_walk_m"] += round(float(abs(s[-1] - s[0])))
    plaque(
        site,
        xy[10] + right[10] * (width + outer + 0.14),
        z[10] + 0.20,
        right[10],
        RIVER_SPANS[key],
    )
    for p in neighbours.profiles:
        if (
            p is not span
            and np.min(np.linalg.norm(p.xy[[0, -1]] - xy[0], axis=1)) < 0.08
        ):
            road_edge(
                site, p, xy[0], inward, neighbours, lambda pts: ground.z(*pts.T), 0.21
            )
            bridge_lamps.profile_strip(p, xy[0], inward, site.pavement, 0.21)
            # Place approach lamps on a clear outside shoulder at its actual crossfall.
            end_at = 0 if np.linalg.norm(p.xy[0] - xy[0]) < 0.08 else -1
            along = np.abs(p.along - p.along[end_at])
            for dist in (15, 52, 92):
                if dist > along.max() - 3:
                    continue
                j = np.argmin(abs(along - dist))
                normal = p.right[j]
                tangent = np.array([-normal[1], normal[0]])
                for side in (1, -1):
                    point = p.xy[j] + side * normal * (p.width / 2 + 0.34)
                    level = (p.right_z if side == 1 else p.left_z)[j] + 0.21
                    if neighbours.free_edge(p, point[None, :], np.array([level]))[0]:
                        bridge_lamps.streetlamp(
                            site, point, level, tangent, normal * side
                        )
                        break
    return site, dict(
        key=name,
        label=label,
        view=camera_pose(name, xy[0], inward, z[0]),
        counts=dict(site.counts),
    )


def bore_track(way, origin, rail_start, inward):
    points = np.asarray(way["pts"])
    if np.linalg.norm(points[-1] - origin) < np.linalg.norm(points[0] - origin):
        points = points[::-1]
    line = LineString(points)
    distance = np.array(
        [0.0, 2.0, 4.0, 7.0, 9.0, 12.0, 15.0, 18.0, 22.0, 26.0, 31.0, 36.0, 41.0, 46.0]
    )
    xy = shapely.get_coordinates(shapely.line_interpolate_point(line, distance))
    # Preserve the authored gauge at the rail expansion joint; fair the sub-metre OSM difference.
    xy += (rail_start - xy[0]) * np.maximum(0, 1 - distance[:, None] / 20.0) ** 2
    return distance, xy


def rail_bank(spec, end, railways, g):
    path = np.asarray(spec["path"])
    offset = np.asarray(spec["origin"])
    origin = path[[0, -1][end], :2] + offset
    z0 = path[[0, -1][end], 2] + spec["ground_z"]
    inward = road_graph.unit(path[-1, :2] - path[0, :2]) * (1 if end == 0 else -1)
    left = np.array([-inward[1], inward[0]])
    site = Landing()
    cut = []
    traces = []
    ways = (534924936, 1134456891) if end == 0 else (878019565, 1134456895)
    for way_id in ways:
        way = railways[way_id]
        mapped = min(
            (way["pts"][0], way["pts"][-1]), key=lambda p: np.linalg.norm(p - origin)
        )
        sign = np.sign((mapped - origin) @ left)
        s, xy = bore_track(way, origin, origin + sign * 5.3 * left, inward)
        right = road_graph.frame(xy)
        # Match the original bridge railheads at both joints, with a shallow grade into the hillside.
        z = z0 + 0.018 * s
        bed = xyz(xy, z)
        traces.append((xy, right, bed))
        site.lip(
            bed,
            right,
            [(-4.12, -0.52), (-4.12, 0.08), (4.12, 0.08), (4.12, -0.52)],
            STONE,
            0.06,
        )
        site.lip(
            bed,
            right,
            [(-1.62, 0.09), (-1.62, 0.34), (1.62, 0.34), (1.62, 0.09)],
            DARK,
            0.07,
        )
        for u in (-0.72, 0.72):
            site.lip(
                bed,
                right,
                [
                    (u - 0.08, 0.36),
                    (u - 0.08, 0.54),
                    (u + 0.08, 0.54),
                    (u + 0.08, 0.36),
                ],
                ZINC,
                0.13,
            )
        for dist in np.arange(0.7, 42, 0.76):
            j = np.searchsorted(s, dist) - 1
            w = (dist - s[j]) / (s[j + 1] - s[j])
            pt = xy[j] * (1 - w) + xy[j + 1] * w
            t = road_graph.unit(xy[j + 1] - xy[j])
            site.block(
                pt, z0 + 0.018 * dist + 0.35, t, (0.22, 2.53, 0.095), STONE, 0.07
            )
        site.lip(
            bed, right, [(-0.036, 5.72), (-0.036, 5.79), (0.036, 5.79)], STEEL, 0.11
        )
        site.lip(
            bed,
            right,
            [(2.26, 0.09), (2.26, 0.71), (3.47, 0.71), (3.47, 0.09)],
            PALE,
            0.09,
        )

        # Horseshoe sections, recessed reveal, then a darker lined bore and a daylight hood.
        def arch(station, radius):
            center = bed[station]
            n = right[station]
            angle = np.linspace(np.pi, 0, 17)
            x = np.r_[-radius, np.cos(angle) * radius, radius]
            h = np.r_[-0.46, 3.0 + np.sin(angle) * radius, -0.46]
            return center + xyz(x[:, None] * n, h)

        face = 3
        for j in range(face, len(s) - 1):
            site.band(
                arch(j, 3.82), arch(j + 1, 3.82), RECESS if j > 6 else DARK, 0.036
            )
            site.band(arch(j, 4.44), arch(j + 1, 4.44), STONE, 0.065)
            if j in (3, 5, 8):
                site.band(arch(j, 3.82), arch(j, 3.71), PALE, 0.12)
                site.band(
                    arch(j, 3.71),
                    arch(j, 3.71)
                    + np.r_[road_graph.unit(xy[j + 1] - xy[j]) * 0.24, 0.0],
                    STEEL,
                    0.10,
                )
        site.band(arch(face, 4.44), arch(face, 3.82), PALE, 0.16)
        site.fan(bed[-1] + [0, 0, 2.5], arch(-1, 3.82), RECESS)
        for j in (4, 7, 10):
            pos = xy[j] + 3.61 * right[j]
            t = road_graph.unit(xy[j + 1] - xy[j])
            site.block(pos, z[j] + 2.75, t, (1.12, 0.23, 0.28), DARK, 0.09)
            site.beacon(pos - 0.13 * right[j], z[j] + 2.72, t, (0.84, 0.07, 0.12), 7.5)
        direction = road_graph.unit(xy[1] - xy[0])
        # Cabinets and cable troughs occupy the outer service shoulder at the bridge end.
        for u in (3.16, 3.72):
            p = xy[1] + u * right[1]
            site.block(p, z[1] + 1.47, direction, (0.73, 0.41, 1.48), STEEL, 0.11)
        site.counts["rail_bores"] += 1
    # Remove the original hill only over the portal throat. Rebuild its cover above
    # the tunnel, matching the undisturbed terrain exactly at the rear and sides.
    traces.sort(key=lambda v: (v[0][0] - origin) @ left)
    neg, pos = traces
    center = (neg[0] + pos[0]) * 0.5
    normal = road_graph.frame(center)
    if normal[0] @ left < 0:
        normal = -normal
    low = neg[0] - normal * 4.55
    high = pos[0] + normal * 4.55
    lo = low - normal * 1.45
    hi = high + normal * 1.45
    outer = np.vstack([lo, hi[::-1]])
    cut.append(Polygon(outer).buffer(0.025, join_style="mitre"))
    # Flared cheek walls lead straight into the arch faces, leaving both track openings clear.
    for points, outer_side, n in ((low, lo, -normal), (high, hi, normal)):
        level = z0 + 0.018 * s
        flank = xyz(points[:4], level[:4] + np.linspace(0.28, 6.85, 4))
        floor = xyz(points[:4], level[:4] - 0.54)
        site.band(floor, flank, STONE, 0.08)
        site.band(flank, flank + xyz(n[:4] * 0.55, 0.02), PALE, 0.12)
        site.band(
            flank + xyz(n[:4] * 0.55, 0.02),
            xyz(outer_side[:4], ground_height(g, outer_side[:4])),
            SOIL,
            0.07,
        )
    # At the tunnel lips fill the spandrel above the two arches. The opening itself stays hollow.
    roof_height = z0 + 0.018 * s + 7.63
    from_left = np.linspace(0.0, 1.0, 43)
    roof = []
    for j in range(3, len(s)):
        pts = low[j] + np.outer(from_left, high[j] - low[j])
        natural = ground_height(g, pts)
        roof.append(xyz(pts, np.maximum(natural, roof_height[j])))
    for a, b in zip(roof, roof[1:]):
        site.band(a, b, SOIL, 0.085)
    for pts, side in ((lo, 0), (hi, -1)):
        site.band(
            xyz(pts[3:], ground_height(g, pts[3:])),
            np.array([r[side] for r in roof]),
            SOIL,
            0.08,
        )
    front = roof[0]
    j = 3
    offsets = (front[:, :2] - center[j]) @ normal[j]
    d = np.minimum(
        abs(offsets - (neg[0][j] - center[j]) @ normal[j]),
        abs(offsets - (pos[0][j] - center[j]) @ normal[j]),
    )
    lip = (
        z0
        + 0.018 * s[j]
        + np.where(d <= 4.40, 3.0 + np.sqrt(np.maximum(0, 4.40**2 - d * d)), 0.18)
    )
    site.band(front, xyz(front[:, :2], lip), STONE, 0.13)
    label = ("南纪门 · 南岸隧道口", "南纪门 · 渝中隧道口")[end]
    key = ("nanjiNanan", "nanjiYuzhong")[end]
    return (
        site,
        dict(
            key=key,
            label=label,
            view=camera_pose(key, origin, inward, z0),
            counts=dict(site.counts),
        ),
        cut,
    )


def western_joints(profiles):
    links = defaultdict(list)
    for p in profiles:
        for k in (0, -1):
            links[tuple(p.xy[k].round(2))].append((p, k))
    site = Landing()
    for connection in links.values():
        bridges = [(p, k) for p, k in connection if p.way["bridge"]]
        if len(bridges) != 1 or not any(
            not p.way["bridge"] and not p.way["tunnel"] for p, k in connection
        ):
            continue
        p, k = bridges[0]
        if p.way["id"] in RIVER_SPANS or p.along[-1] < 9:
            continue
        s = 1.7 if k == 0 else p.along[-1] - 1.7
        point = road_graph.interpolate(np.array([s]), p.along, p.xy)[0]
        n = road_graph.unit(road_graph.interpolate(np.array([s]), p.along, p.right)[0])
        t = np.array([-n[1], n[0]])
        expansion(
            site,
            point,
            t,
            n,
            -p.width / 2,
            p.width / 2,
            lambda xy: np.interp(s, p.along, p.z) + 0.21,
        )
    return site


def urban_joints(network, river_heads):
    """Only actual bridge-to-street nodes qualify. Adjacent OSM pieces on the same viaduct do not."""
    tiles = defaultdict(Landing)
    counts = Counter()
    seen = set()
    for p in network.profiles:
        if (
            not p.way["bridge"]
            or p.way["tunnel"]
            or p.way.get("deck_model")
            or p.along[-1] < 9
        ):
            continue
        for node, k in p.refs:
            if (
                k not in (0, len(p.xy) - 1)
                or node is None
                or (node, p.way["id"]) in seen
            ):
                continue
            incident = network.members[node]
            if not any(
                q.motor == p.motor
                and not q.way["bridge"]
                and not q.way["tunnel"]
                and abs(q.z[j] - p.z[k]) < 0.38
                for q, j in incident
            ):
                continue
            if any(
                q is not p and q.motor == p.motor and q.way["bridge"]
                for q, j in incident
            ):
                continue
            where = p.xy[k]
            if any(np.linalg.norm(where - h) < 112 for h in river_heads):
                continue
            seen.add((node, p.way["id"]))
            s = 1.4 if k == 0 else p.along[-1] - 1.4
            c = road_graph.interpolate(np.atleast_1d(s), p.along, p.xy)[0]
            n = road_graph.unit(
                road_graph.interpolate(np.atleast_1d(s), p.along, p.right)[0]
            )
            t = np.array([-n[1], n[0]])
            z = np.interp(s, p.along, p.z)
            tile = tiles[tuple(np.floor_divide(c, 850).astype(int))]
            if p.motor:
                expansion(tile, c, t, n, -p.width / 2, p.width / 2, lambda pt: z)
                counts["road"] += 1
            else:
                for ds in (-0.18, 0.18):
                    tile.block(
                        c + ds * t,
                        z + 0.044,
                        t,
                        (0.095, max(0.7, p.width - 0.19), 0.058),
                        PALE,
                        0.14,
                    )
                counts["footway"] += 1
    return [v.parts() for v in tiles.values()], dict(counts)


def build(
    g,
    bridges,
    network,
    west,
    west_profiles,
    rail_site,
    railways,
    lamps=(),
    terrain=None,
):
    sites = []
    signs = []
    cuts = []
    heads = []
    street_lights = [np.asarray(v[:3]) for v in lamps if v[-1] in ("street", "road")]

    def collect(site, info):
        signs.extend(site.signs)
        sites.append((info, site.parts(), site.pavement.mesh()))

    roads = Neighbours(network.profiles)
    for crossing in bridges.items:
        for end in (0, 1):
            site, info = road_bank(
                crossing, end, network, roads, g, street_lights, terrain
            )
            heads.append(np.asarray(crossing.axis.coords[[0, -1][end]]))
            collect(site, info)
    for end in (0, 1):
        site, info, bore_cuts = rail_bank(rail_site, end, railways, g)
        cuts.extend(bore_cuts)
        collect(site, info)
    roads = Neighbours(west_profiles)
    for p in west_profiles:
        if p.way["id"] in RIVER_SPANS:
            for end in (0, 1):
                site, info = west_bank(p, end, roads, west)
                collect(site, info)
    local, counts = urban_joints(network, heads)
    western = western_joints(west_profiles)
    if western.groups:
        local.append(western.parts())
    counts["western_road"] = western.counts["deck_joints"]
    return sites, signs, cuts, local, counts
