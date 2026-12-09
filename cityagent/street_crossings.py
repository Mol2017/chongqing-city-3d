"""Fit pedestrian crossings to the mapped walking line and the solved carriageway."""

from dataclasses import dataclass, field
from itertools import combinations

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.strtree import STRtree

from .road_graph import Profile, frame, stations, unit
from . import waterfront

PAINT = (0.87, 0.85, 0.78)
PAVERS = (0.66, 0.64, 0.59)
TACTILE = (0.80, 0.64, 0.38)
STUD = (0.91, 0.77, 0.51)
FACES = [[0, 1, 2], [0, 2, 3]]


@dataclass
class Landing:
    side: int
    center: float
    half: float
    depth: float
    outer_z: float


@dataclass
class Crossing:
    node: int
    road: Profile
    center: float
    edges: (
        np.ndarray
    )  # Three stations on the road, at left kerb, centre and right kerb.
    half: float
    marked: bool
    signal: bool
    mapped: bool
    landings: list = field(default_factory=list)

    def station(self, offset):
        half = self.road.width / 2
        return np.interp(offset, [-half, 0, half], self.edges)

    def stop(self, direction, divider=0.0):
        """Place a perpendicular stop bar upstream of the entire skewed crossing."""
        half = self.road.width / 2
        a, b = (
            (-half, half)
            if self.road.way["oneway"]
            else sorted((divider, direction * half))
        )
        offsets = [a, np.clip(0.0, a, b), b]
        leading = min(direction * self.station(o) for o in offsets)
        return direction * (leading - self.half - 2.1)


def carrier(motors):
    """A map node can split a way exactly in the middle of the stripes."""
    p, k = max(
        motors,
        key=lambda entry: (
            min(
                entry[0].along[entry[1]],
                entry[0].along[-1] - entry[0].along[entry[1]],
                7.0,
            ),
            entry[0].width,
        ),
    )
    if 0 < k < len(p.xy) - 1:
        return p, float(p.along[k]), [(p, k)]
    pairs = []
    for (a, i), (b, j) in combinations(motors, 2):
        if i not in (0, len(a.xy) - 1) or j not in (0, len(b.xy) - 1):
            continue
        if abs(a.width - b.width) > 2 or a.way["oneway"] != b.way["oneway"]:
            continue
        if a.way["oneway"] and (i == 0) == (j == 0):
            continue
        ua = unit(a.xy[1 if i == 0 else -2] - a.xy[i])
        ub = unit(b.xy[1 if j == 0 else -2] - b.xy[j])
        if -ua @ ub > 0.77:
            pairs.append((-ua @ ub, a, i, b, j))
    if not pairs:
        return None
    _, a, i, b, j = max(pairs, key=lambda pair: pair[0])
    if i == 0:
        a, i, b, j = b, j, a, i
    ia, ib = (1 if i else -1), (1 if j == 0 else -1)
    xy = np.vstack([a.xy[::ia], b.xy[::ib][1:]])
    z = np.r_[a.z[::ia], b.z[::ib][1:]]
    ss = stations(xy)
    road = Profile(a.way, xy, z, frame(xy), ss, a.width, [], np.zeros(len(ss), bool))
    return road, float(ss[len(a.xy) - 1]), [(a, i), (b, j)]


def intersect_walk(p, center, walks, side):
    """Return the actual meeting of the footway and this kerb, including bent crosswalks."""
    a = max(0, np.searchsorted(p.along, center - 23) - 1)
    b = min(len(p.xy), np.searchsorted(p.along, center + 23) + 1)
    edge = p.xy[a:b] + side * p.width / 2 * p.right[a:b]
    kerb = LineString(edge)
    lengths = stations(edge)
    best = None
    for w, k in walks:
        s = w.along[k]
        lo = max(0, np.searchsorted(w.along, s - 29) - 1)
        hi = min(len(w.xy), np.searchsorted(w.along, s + 29) + 1)
        path = LineString(w.xy[lo:hi])
        for point in shapely.get_parts(kerb.intersection(path)):
            if point.geom_type != "Point":
                continue
            at = np.interp(kerb.project(point), lengths, p.along[a:b])
            if abs(at - center) > min(16, 1.7 * p.width / 2):
                continue
            if best is None or abs(at - center) < abs(best[0] - center):
                best = at, w, path, lo, point
    return best


def prepare(graph, obstacles):
    for p in graph.profiles:
        p.crossing_zones.clear()
        p.kerb_ramps.clear()
        p.apron_cuts.clear()
    roads = [p for p in graph.profiles if p.motor and not p.way["tunnel"]]
    lines = [LineString(p.xy) for p in roads]
    tree = STRtree(lines)
    records = []
    for item in graph.crossings:
        node = item["id"]
        members = graph.members[node]
        motors = [
            (p, k)
            for p, k in members
            if p.motor and not p.way["tunnel"] and not p.built[k]
        ]
        if not motors:
            continue
        seat = carrier(motors)
        if seat is None:
            continue
        p, s, sources = seat
        walks = [
            (w, k)
            for w, k in members
            if w.way["class"] in {"footway", "path", "pedestrian", "cycleway"}
            and not w.way["tunnel"]
            and w.way["tags"].get("footway") != "sidewalk"
        ]
        tags = [graph.controls.get(node, {}), *(w.way["tags"] for w, k in walks)]
        marked = not any(
            t.get("crossing") == "unmarked" or t.get("crossing:markings") == "no"
            for t in tags
        )
        signal = any(t.get("crossing") == "traffic_signals" for t in tags)
        hits = {side: intersect_walk(p, s, walks, side) for side in (-1, 1)}
        edges = np.array(
            [hits[-1][0] if hits[-1] else s, s, hits[1][0] if hits[1] else s]
        )
        skew = np.ptp(edges) / p.width
        half = min(
            2.75,
            max(1.75, max((w.width / 2 for w, _ in walks), default=0))
            * np.hypot(1, skew),
        )
        if edges.min() - half < 0 or edges.max() + half > p.along[-1]:
            continue
        cross = Crossing(node, p, s, edges, half, marked, signal, any(hits.values()))
        records.append(cross)
        centerline = p.point(s)
        for src, k in sources:
            direction = (
                1 if p.right[np.searchsorted(p.along, s)] @ src.right[k] >= 0 else -1
            )
            offsets = direction * (edges - s)
            z = src.along[k]
            src.crossing_zones.append(
                (z + min(offsets) - half - 0.35, z + max(offsets) + half + 0.35)
            )
        if len(sources) != 1 or p.way["bridge"]:
            continue
        for side, hit in hits.items():
            if not hit:
                continue
            at, walk, path, lo, point = hit
            road_half = p.width / 2
            step = path.project(point)
            tangent = unit(p.point(at, side)[:2] - p.point(at)[:2])
            tip = path.interpolate(min(path.length, step + 0.4))
            travel = (
                1
                if (np.array(tip.coords[0]) - np.array(point.coords[0])) @ tangent > 0
                else -1
            )
            available = path.length - step if travel == 1 else step
            # A narrow seam between two carriageways is not a pedestrian island.
            depth = min(2.55, available * 0.90 / np.hypot(1, skew))
            if depth < 1.35 or not p.free(at, half + 0.7):
                continue
            outer = path.interpolate(step + travel * depth * np.hypot(1, skew))
            if (np.array(outer.coords[0]) - point.coords[0]) @ tangent < depth * 0.70:
                continue
            if any(
                roads[i] is not p
                and lines[i].distance(outer) < roads[i].width / 2 + 0.48
                and abs(
                    np.interp(lines[i].project(outer), roads[i].along, roads[i].z)
                    - centerline[2]
                )
                < 2.0
                for i in tree.query(outer.buffer(20))
            ):
                continue
            if len(obstacles.query(outer.buffer(1.05), predicate="intersects")):
                continue
            wz = np.interp(walk.along[lo] + path.project(outer), walk.along, walk.z)
            back = p.point(at + (at - s) / road_half * depth)
            if abs(wz - back[2]) > 0.48:
                continue
            landing = Landing(side, at, half, depth, wz)
            p.kerb_ramps.setdefault(side, []).append(landing)
            cross.landings.append(landing)
            width = half + 0.87
            skew_out = (at - s) / road_half * depth
            corners = p.point(
                [at - width, at + width, at + skew_out + width, at + skew_out - width],
                side
                * np.array(
                    [road_half, road_half, road_half + depth, road_half + depth]
                ),
            )
            walk.apron_cuts.append(Polygon(corners[:, :2]))
    return records


def kerb(p, side):
    """Sample the lip at both ramp shoulders instead of dropping an entire road segment."""
    ramps = p.kerb_ramps.get(side, ())
    ss = p.along
    if ramps:
        extra = [
            r.center + np.array([-r.half - 0.9, -r.half, r.half, r.half + 0.9])
            for r in ramps
        ]
        ss = np.unique(np.clip(np.r_[ss, np.concatenate(extra)], 0, ss[-1]))
    height = np.full_like(ss, 0.17)
    for ramp in ramps:
        t = np.clip((np.abs(ss - ramp.center) - ramp.half) / 0.9, 0, 1)
        height = np.minimum(height, 0.022 + t * 0.148)
    keep = p.free((ss[:-1] + ss[1:]) / 2)
    i = np.searchsorted(p.along, (ss[:-1] + ss[1:]) / 2).clip(1, len(p.along) - 1)
    return ss, height, keep & ~(p.built[i - 1] & p.built[i])


def drape_mark(batch, road, contour, lift):
    """Clip a convex stencil in station/offset coordinates at each road grade break."""
    polygon = Polygon(contour)
    lo, left, hi, right = polygon.bounds
    cuts = np.r_[lo, road.along[(road.along > lo) & (road.along < hi)], hi]
    for a, b in zip(cuts, cuts[1:]):
        piece = shapely.clip_by_rect(polygon, a, left - 0.01, b, right + 0.01)
        if piece.is_empty or piece.area < 1e-7:
            continue
        station, offset = np.asarray(piece.exterior.coords)[:-1].T
        indices = np.arange(1, len(station) - 1)
        batch.add(
            road.point(station, offset, lift),
            np.column_stack([indices * 0, indices, indices + 1]),
            PAINT,
        )


def paint(batch, cross):
    if not cross.marked:
        return
    p = cross.road
    half = p.width / 2 - 0.24
    n = max(3, round((2 * half) / 0.91))
    pitch = 2 * half / n
    offsets = -half + (np.arange(n) + 0.5) * pitch
    lo, hi = offsets - pitch * 0.25, offsets + pitch * 0.25
    # A bar can straddle a road-graph vertex at the centre of a crossing.
    # Cut it at every change of grade, otherwise a convex road crest hides it.
    for left, right in zip(lo, hi):
        starts = np.array([cross.station(left), cross.station(right)]) - cross.half
        length = 2 * cross.half
        drape_mark(
            batch,
            p,
            [
                (starts[0], left),
                (starts[1], right),
                (starts[1] + length, right),
                (starts[0] + length, left),
            ],
            0.071,
        )


def landing_surface(batch, cross, ramp):
    """A flared apron, inset paving joints and a contrasting warning strip at the lip."""
    p = cross.road
    side = ramp.side
    back_station = ramp.center + (ramp.center - cross.center) * ramp.depth / (
        p.width / 2
    )
    outer_height = ramp.outer_z - p.point(back_station)[2]
    if waterfront.corridor(p.way):
        outer_height = 0.17
    half = p.width / 2
    skew = (ramp.center - cross.center) / half

    def surface(along, out, lift=0.0):
        along, out = np.broadcast_arrays(along, out)
        at = ramp.center + along + skew * out
        crown = np.clip(out / ramp.depth, 0, 1)
        lip = 0.022 + 0.148 * np.clip((np.abs(along) - ramp.half) / 0.90, 0, 1)
        return p.point(
            at, side * (half + out), lip * (1 - crown) + outer_height * crown + lift
        )

    # A continuous bed connects the cut edge of the mapped footway to the ramp.
    # The sample at the back meets the grade of that footway.
    ends = np.array([-ramp.half - 0.87, -ramp.half, 0.0, ramp.half, ramp.half + 0.87])
    batch.band(surface(ends, 0), surface(ends, ramp.depth), (0.52, 0.50, 0.46))
    # Leave narrow sand joints between the staggered slabs.
    span = ramp.half + 0.87
    for y0, y1 in zip(
        np.linspace(0, ramp.depth, 5)[:-1], np.linspace(0, ramp.depth, 5)[1:]
    ):
        row = round(y0 / ramp.depth * 4)
        xs = np.r_[
            -span, np.arange(-span + 0.42 + 0.38 * (row % 2), span - 0.19, 0.86), span
        ]
        for j, (a, b) in enumerate(zip(xs, xs[1:])):
            color = (0.64, 0.62, 0.57) if (row + j) % 4 == 0 else PAVERS
            batch.add(
                surface(
                    [a + 0.012, b - 0.012, b - 0.012, a + 0.012],
                    [y0 + 0.012, y0 + 0.012, y1 - 0.012, y1 - 0.012],
                    0.009,
                ),
                FACES,
                color,
            )
    # Warn at the carriageway edge. The closely spaced studs, unlike the ramp,
    # belong to the detailed mesh, which is packed locally.
    reach = ramp.half - 0.16
    for x in np.arange(-reach, reach - 0.18, 0.326):
        end = min(x + 0.316, reach)
        batch.add(
            surface([x, end, end, x], [0.36, 0.36, 0.69, 0.69], 0.021), FACES, TACTILE
        )
    studs = np.array(
        [
            (x, y)
            for x in np.arange(-reach + 0.07, reach - 0.05, 0.135)
            for y in (0.435, 0.59)
        ]
    )
    if len(studs):
        dx = np.array([-0.026, 0.026, 0.026, -0.026])
        dy = np.array([-0.026, -0.026, 0.026, 0.026])
        verts = surface(studs[:, 0, None] + dx, studs[:, 1, None] + dy, 0.036)
        batch.add(
            verts.reshape(-1, 3),
            (4 * np.arange(len(studs))[:, None, None] + FACES).reshape(-1, 3),
            STUD,
        )


def advance_markings(batch, cross, count, reserved):
    """Pair white warning diamonds on uninterrupted, unsignalised approaches."""
    p = cross.road
    if (
        cross.signal
        or not cross.marked
        or p.way["class"] not in {"primary", "secondary", "tertiary"}
    ):
        return 0
    lane = (p.width - 0.9) / count
    marks = 0
    for k in range(count):
        direction = 1 if p.way["oneway"] or k >= count // 2 else -1
        off = (k + 0.5 - count / 2) * lane
        threshold = cross.stop(direction, (count // 2 - count / 2) * lane)
        for distance in (17.0, 33.0):
            st = threshold - direction * distance
            lo, hi = sorted((st - 2.4 * direction, threshold))
            if lo < 0 or hi > p.along[-1] or not p.paint_clear(lo, hi):
                continue
            i, j = np.searchsorted(p.along, [lo, hi]).clip(0, len(p.xy) - 1)
            if p.built[i : j + 1].any():
                continue
            # Overlapping upstream warnings from two nearby crossings are shared.
            slots = reserved.setdefault((p, k), [])
            if any(abs(st - previous) < 7 for previous in slots):
                continue
            slots.append(st)
            outline = np.array([[-2.4, 0], [0, -0.69], [2.4, 0], [0, 0.69], [-2.4, 0]])

            inner = outline * 0.70
            for a, b, c, d in zip(outline, outline[1:], inner[1:], inner):
                drape_mark(batch, p, np.array([a, b, c, d]) + [st, off], 0.078)
            marks += 1
    return marks


def crossing_sign(batch, p, at, side):
    """Blue pedestrian crossing plate, facing the approaching traffic."""
    half = p.width / 2
    base = p.point(at, side * (half + 0.83), 0.05)
    right = unit((p.point(at, side) - p.point(at))[:2])
    facing = np.array([right[1], -right[0]])

    # Increasing sign coordinates run left to right as read from the traffic lane.
    def face(coords, z, dist=0.052):
        coords = np.asarray(coords)
        return np.column_stack(
            (
                base[:2] + coords[:, 0, None] * right + dist * facing,
                base[2] + z + coords[:, 1],
            )
        )

    def rectangle(x0, x1, y0, y1, z, color, dist):
        batch.add(face([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], z, dist), FACES, color)

    pole = unit(np.array([right[0], right[1], 0])) * 0.048
    base_left = base + np.array([-1, 1])[:, None] * pole
    batch.band(base_left, base_left + [0, 0, 2.88], (0.48, 0.51, 0.50))
    side_edge = base + np.array([-1, 1])[:, None] * np.r_[facing * 0.048, 0]
    batch.band(side_edge, side_edge + [0, 0, 2.88], (0.40, 0.44, 0.44))
    z = 2.82
    rectangle(-0.49, 0.49, -0.49, 0.49, z, (0.74, 0.76, 0.73), 0)
    rectangle(-0.47, 0.47, -0.47, 0.47, z, (0.10, 0.32, 0.59), 0.018)
    batch.add(
        face([[-0.405, -0.318], [0.405, -0.318], [0, 0.385]], z, 0.024),
        [[0, 1, 2]],
        (0.94, 0.94, 0.86),
    )
    dark = (0.105, 0.145, 0.17)
    for x in (-0.205, -0.09, 0.025, 0.14):
        rectangle(x, x + 0.064, -0.278, -0.24, z, dark, 0.032)
    for a, b, h in [
        ((-0.035, 0.1), (0.055, -0.05), 0.05),
        ((0.027, -0.016), (-0.09, -0.19), 0.036),
        ((0.055, -0.05), (0.15, -0.19), 0.034),
        ((-0.005, 0.055), (-0.13, -0.035), 0.027),
        ((0.008, 0.064), (0.135, 0.014), 0.027),
    ]:
        a, b = np.asarray(a), np.asarray(b)
        d = unit(b - a)
        v = np.array([-d[1], d[0]]) * h / 2
        batch.add(face([a - v, b - v, b + v, a + v], z, 0.038), FACES, dark)
    angle = np.arange(8) * np.pi / 4
    head = np.column_stack(
        (-0.052 + 0.048 * np.cos(angle), 0.164 + 0.048 * np.sin(angle))
    )
    batch.fan(
        face([[0, 0]], z, 0.04)[0] + np.r_[-0.052 * right, 0.164],
        face(head, z, 0.04),
        dark,
    )


def paving_joints(batch, p, left, right, height, keep, cut=None):
    """Stagger the slab joints on a mapped foot pavement. Trim all courses at crossings."""
    width = right - left
    if width < 0.6 or not keep.any():
        return 0
    middle = (left + right) / 2.0
    intervals = 0
    for start, a, b in ((0.55, left, middle), (1.18, middle, right)):
        runs = np.arange(start, p.along[-1] - 0.04, 1.32)
        idx = np.searchsorted(p.along, runs).clip(1, len(p.xy) - 1) - 1
        runs = runs[keep[idx] & p.paint_clear(runs - 0.04, runs + 0.04)]
        if not len(runs):
            continue
        u = np.stack(
            [
                p.point(runs - 0.022, a, height),
                p.point(runs - 0.022, b, height),
                p.point(runs + 0.022, b, height),
                p.point(runs + 0.022, a, height),
            ],
            axis=1,
        )
        if cut is not None:
            u = u[~shapely.intersects(shapely.polygons(u[:, :, :2]), cut)]
        if len(u):
            batch.add(
                u.reshape(-1, 3),
                (4 * np.arange(len(u))[:, None, None] + FACES).reshape(-1, 3),
                (0.52, 0.505, 0.47),
            )
            intervals += len(u)
    points = p.point(p.along, middle, height)
    clear = keep & p.paint_clear(p.along[:-1], p.along[1:])
    if cut is not None:
        lines = shapely.linestrings(np.stack([points[:-1, :2], points[1:, :2]], axis=1))
        clear &= ~shapely.intersects(lines, cut)
    batch.band(
        p.point(p.along, middle - 0.018, height),
        p.point(p.along, middle + 0.018, height),
        (0.55, 0.535, 0.495),
        keep=clear,
    )
    return intervals
