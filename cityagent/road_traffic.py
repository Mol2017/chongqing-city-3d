"""Place markings, stops and vehicle lanes on the same sampled decks as the roads."""

import itertools
import zlib
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

from . import quarters, sdk, waterfront
from . import road_details as detail
from .road_graph import MAJOR, MOTOR

MAIN = {"primary", "secondary", "tertiary", "trunk", "motorway"}
WHITE = (0.87, 0.85, 0.76)
YELLOW = (0.88, 0.65, 0.22)
METAL = (0.28, 0.32, 0.32)


def unit(vector):
    return vector / np.maximum(np.linalg.norm(vector, axis=-1, keepdims=True), 1e-8)


@dataclass
class Deck:
    way: dict
    xy: np.ndarray
    z: np.ndarray
    right: np.ndarray
    width: float
    count: int
    corridor: str
    along: np.ndarray
    line: LineString
    nodes: tuple

    def point(self, distance, offset, lift=0.0):
        edge = self.xy + self.right * offset
        return np.array(
            [
                np.interp(distance, self.along, edge[:, 0]),
                np.interp(distance, self.along, edge[:, 1]),
                np.interp(distance, self.along, self.z) + lift,
            ]
        )

    def patch(self, points, lift=0.085):
        p = [self.point(d, offset, lift) for d, offset in points]
        return sdk.mesh_from(p, [(0, k, k + 1) for k in range(1, len(points) - 1)])


def street_light(vertices, encoded, lamps):
    """Apply the same nearby luminaires to road paint, trees, curbs and bus shelters."""
    sources = np.asarray([p[:3] for p in lamps if p[3] in ("road", "street")])
    if not len(sources):
        return encoded
    weights = encoded.copy()
    tree = cKDTree(sources)
    for start in range(0, len(vertices), 65536):
        v = vertices[start : start + 65536]
        dist, ids = tree.query(v, k=2, distance_upper_bound=32.0)
        d = sources[np.minimum(ids, len(sources) - 1)] - v[:, None, :]
        horizontal = np.sum(d[:, :, :2] ** 2, axis=2)
        valid = np.isfinite(dist) & (d[:, :, 2] > -0.45)
        illumination = np.sum(
            valid * 0.38 * np.exp(-horizontal / 95.0 - ((d[:, :, 2] - 6.2) / 8.8) ** 2),
            axis=1,
        )
        weights[start : start + len(v)] = np.maximum(
            weights[start : start + len(v)], np.minimum(0.46, illumination + 0.009)
        )
    return weights


def join_lanes(paths):
    """Round turns at real junctions and keep the grade of the approach and exit."""
    if len(paths) == 1:
        return paths[0]
    axes = [
        np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
        for p in paths
    ]
    head = np.zeros(len(paths))
    tail = np.array([s[-1] for s in axes])
    for i in range(len(paths) - 1):
        a, b = paths[i], paths[i + 1]
        alignment = unit(a[-1, :2] - a[-2, :2]) @ unit(b[1, :2] - b[0, :2])
        offset = np.linalg.norm(a[-1, :2] - b[0, :2])
        if alignment < 0.80 or offset > 0.65:
            # Even a straight junction may drop a lane or change its width.
            blend = np.clip(2.2 * offset, 8.0, 14.0)
            tail[i] -= min(blend, axes[i][-1] * 0.28)
            head[i + 1] = min(blend, axes[i + 1][-1] * 0.28)
    pieces = []
    for i, (path, axis) in enumerate(zip(paths, axes)):
        keep = (axis > head[i]) & (axis < tail[i])
        s = np.r_[head[i], axis[keep], tail[i]]
        frame = np.column_stack([np.interp(s, axis, col) for col in path.T])
        if head[i] > 0:
            a, b = pieces[-1][-1], frame[0]
            before = unit(pieces[-1][-1] - pieces[-1][-2])
            after = unit(frame[1] - frame[0])
            reach = min(8.0, np.linalg.norm(b - a) * 0.42)
            t = np.linspace(0.0, 1.0, 8)[1:-1, None]
            arc = (
                (1 - t) ** 3 * a
                + 3 * (1 - t) ** 2 * t * (a + reach * before)
                + 3 * (1 - t) * t**2 * (b - reach * after)
                + t**3 * b
            )
            pieces.append(arc)
        pieces.append(frame)
    return np.concatenate(pieces)


def simplify_lane(xyz):
    """Keep grades and bends while reducing the size of the browser's lane paths."""
    keep = {0, len(xyz) - 1}
    stack = [(0, len(xyz) - 1)]
    while stack:
        a, b = stack.pop()
        if b - a < 2:
            continue
        span = xyz[b] - xyz[a]
        rel = xyz[a + 1 : b] - xyz[a]
        t = np.clip(rel @ span / max(span @ span, 1e-8), 0, 1)
        err = np.linalg.norm(rel - t[:, None] * span, axis=1)
        k = int(np.argmax(err))
        if err[k] > 0.13:
            split = a + 1 + k
            keep.add(split)
            stack.extend(((a, split), (split, b)))
    return xyz[sorted(keep)]


def timetable(length, speed, count, gates):
    """Periodic traffic at mapped signal crossings. Brake for red and the car ahead.
    Store piecewise linear distance/time curves for one repeating set of departures.
    """
    cycle = 120  # half-second ticks in one minute
    phases = max(3, min(10, round(60 * speed * count / length)))
    departures = {int(i * cycle / phases) for i in range(phases)}
    travel = int(length / speed * 2) + cycle * (len(gates) + 3)
    warmup = (travel // cycle + 2) * cycle
    live = []
    schedules = {}
    for tick in range(-warmup, travel + 2 * cycle):
        now = tick / 2
        if tick % cycle in departures:
            live.append([0.0, speed, tick])
            if 0 <= tick < cycle:
                schedules[tick] = [(0.0, 0.0)]
        ahead = length + 120.0
        for car in live:
            x, v, born = car
            limit = ahead - 12.4
            for stop, phase in gates:
                if stop >= x - 0.005 and (now + phase) % 60 < 21.0:
                    limit = min(limit, stop)
                    break
            room = max(0.0, limit - x)
            target = min(speed, (4.6 * room) ** 0.5)
            v = min(v + 0.78, max(v - 1.35, target))
            nx = min(x + max(0.0, v) * 0.5, x + room)
            car[0], car[1] = nx, (nx - x) * 2
            ahead = x
            if born in schedules:
                schedules[born].append(((tick + 1 - born) / 2, min(nx, length)))
        live = [c for c in live if c[0] < length]
        if tick > cycle and not any(c[2] in schedules for c in live):
            break
    result = []
    for born, positions in sorted(schedules.items()):
        if positions[-1][1] < length - 0.01:
            raise ValueError("Incomplete signal timetable")
        curve = LineString(positions).simplify(0.045)
        result.append(
            {
                "depart": born / 2,
                "curve": np.round(np.asarray(curve.coords), 2).tolist(),
            }
        )
    return result


class Traffic:
    def __init__(self):
        self.decks = []
        self.stats = defaultdict(int)
        self.signs = []
        self.gates = defaultdict(list)
        self.signals = []
        self.crossing_groups = []
        self.profiles = []

    def configure(self, graph):
        self.graph = graph
        self.objects = list(quarters.extract()["street_objects"])
        known = {o["id"] for o in self.objects if o["kind"] == "crossing"}
        self.objects.extend(o for o in graph.crossings if o["id"] not in known)

    def add(self, p, graph):
        way = p.way
        if way["class"] not in MOTOR:
            return
        lanes = way.get("lanes") or round((p.width - 0.5) / 3.3)
        count = int(np.clip(lanes, 1, 6))
        if not way["oneway"]:
            count = max(2, count)
        count = min(count, max(1, int(p.width / 2.5)))
        self.profiles.append((p, count))
        nodes = {k: n for n, k in p.refs}
        idx = sorted(
            {0, len(p.xy) - 1} | {k for n, k in p.refs if graph.branch_degree[n] >= 3}
        )
        for a, b in itertools.pairwise(idx):
            pts = p.xy[a : b + 1]
            along = p.along[a : b + 1] - p.along[a]
            if along[-1] <= 0.02:
                continue
            self.decks.append(
                Deck(
                    way,
                    pts,
                    p.z[a : b + 1],
                    p.right[a : b + 1],
                    p.width,
                    count,
                    waterfront.corridor(way),
                    along,
                    LineString(pts),
                    (nodes.get(a), nodes.get(b)),
                )
            )

    def street_objects(self, obstacles, ground):
        parts = []
        tree = STRtree([d.line for d in self.decks])
        by_id = defaultdict(list)
        for d in self.decks:
            by_id[d.way["id"]].append(d)
        occupied = []
        for item in self.objects:
            point = Point(item["xy"])
            if item["kind"] == "crossing":
                choices = [
                    d
                    for way in item["ways"]
                    for d in by_id[way]
                    if d.line.distance(point) < 2.0 and d.along[-1] >= 6.0
                ]
                if not choices:
                    continue
                d = min(choices, key=lambda a: a.line.distance(point))
                s = d.line.project(point)
                # Where OSM splits a road at the crossing, centre the paint on the
                # first intact stretch of pavement instead of painting half a stripe.
                if d.along[-1] < 6.0:
                    continue
                s = np.clip(s, 2.3, d.along[-1] - 2.3)
                if any(np.linalg.norm(d.point(s, 0.0) - p) < 3.0 for p in occupied):
                    continue
                occupied.append(d.point(s, 0.0))
                span = d.width - 1.0
                n = max(3, round(span / 0.89))
                bars = []
                for off in np.linspace(-span / 2 + 0.29, span / 2 - 0.29, n):
                    bars.append(
                        d.patch(
                            [
                                (s - 1.8, off - 0.23),
                                (s + 1.8, off - 0.23),
                                (s + 1.8, off + 0.23),
                                (s - 1.8, off + 0.23),
                            ]
                        )
                    )
                parts.append((sdk.merge(bars), WHITE, 0))
                if item.get("signal"):
                    self.signal(d, s, item["id"], parts)
                self.stats["crossings"] += 1
                continue
            choices = [self.decks[i] for i in tree.query(point.buffer(26))]
            choices = [
                d
                for d in choices
                if not d.way.get("bridge")
                and not d.way.get("tunnel")
                and d.way["class"] in MAIN | {"residential", "unclassified"}
                and 0.21 < d.line.distance(point) < d.width / 2 + 17.0
            ]
            if not choices:
                continue
            d = min(
                choices, key=lambda a: abs(a.line.distance(point) - a.width / 2 - 2.0)
            )
            s = d.line.project(point)
            if d.along[-1] < 9:
                continue
            s = np.clip(s, 4.0, d.along[-1] - 4.0)
            centre, right = d.point(s, 0), unit((d.point(s, 1) - d.point(s, 0))[:2])
            side = 1 if np.dot(np.asarray(item["xy"]) - centre[:2], right) > 0 else -1
            if d.way.get("oneway") and side < 0:
                continue
            outward = right * side
            loc = centre[:2] + outward * (d.width / 2 + 1.7)
            if len(obstacles.query(Point(loc).buffer(3.0), predicate="intersects")):
                continue
            z = max(
                float(ground.z(*loc)[0]), centre[2] + (0.16 if d.corridor else 0.02)
            )
            self.shelter(parts, loc, outward, z, item["name"])
        return parts

    def shelter(self, parts, loc, outward, z, name):
        tangent = np.array([-outward[1], outward[0]])
        angle = np.degrees(np.arctan2(tangent[1], tangent[0]))

        def piece(size, x, y, h, color, glow=0):
            p = loc + tangent * x + outward * y
            parts.append(
                (
                    sdk.translate(sdk.rotate_z(sdk.box(*size), angle), *p, z + h),
                    color,
                    glow,
                )
            )

        piece((7.0, 2.35, 0.22), 0, 0, -0.075, (0.59, 0.58, 0.54))
        for x in (-2.8, 0, 2.8):
            piece((0.12, 0.14, 2.65), x, 0.72, 1.32, METAL)
        piece((6.85, 2.38, 0.18), 0, 0, 2.74, (0.29, 0.35, 0.36))
        piece((6.7, 0.085, 0.105), 0, -1.15, 2.68, (0.98, 0.87, 0.64), 0.8)
        piece((4.45, 0.08, 1.65), 0.56, 0.70, 1.48, (0.49, 0.61, 0.60))
        piece((3.4, 0.55, 0.15), 0.45, 0.18, 0.49, (0.55, 0.45, 0.31))
        for x in (-0.82, 1.65):
            piece((0.15, 0.35, 0.44), x, 0.18, 0.22, METAL)
        piece((0.96, 0.16, 1.75), -2.15, 0.66, 1.49, (0.18, 0.33, 0.38))
        face = loc + tangent * (-2.15) + outward * 0.56
        self.signs.append(
            {
                "xy": np.round(face, 2).tolist(),
                "z": round(z + 1.68, 2),
                "front": (-outward).tolist(),
                "name": name,
                "en": "CHONGQING  /  BUS",
                "bus": True,
            }
        )
        self.stats["bus_shelters"] += 1

    def signal(self, d, s, osm, parts):
        centre = d.point(s, 0)
        group = next(
            (
                phase
                for p, phase in self.crossing_groups
                if np.linalg.norm(p - centre) < 29
            ),
            None,
        )
        if group is None:
            group = int(osm % 60)
            self.crossing_groups.append((centre, group))
        self.gates[d.way["id"]].append((centre, group))
        for direction in [1] if d.way.get("oneway") else [1, -1]:
            # A kerbside head faces approaching traffic. The painted bar is set
            # back from the pedestrian stripes on its own half of the carriageway.
            side = direction
            half = d.width / 2
            pos = d.point(s + direction * 2.0, side * (half + 0.68), 0.14)
            facing = unit(
                (d.point(s - 0.45 * direction, 0) - d.point(s + 0.45 * direction, 0))[
                    :2
                ]
            )
            angle = np.degrees(np.arctan2(facing[1], facing[0]))
            parts.append((sdk.cylinder(0.105, 4.10, 8, pos), METAL, 0))
            head = sdk.rotate_z(sdk.box(0.33, 0.45, 1.14), angle)
            parts.append(
                (sdk.translate(head, *pos[:2], pos[2] + 3.8), (0.17, 0.19, 0.19), 0)
            )
            front = pos[:2] + facing * 0.19
            self.signals.append(
                {
                    "xy": front.round(3).tolist(),
                    "z": round(pos[2] + 3.8, 3),
                    "front": facing.round(5).tolist(),
                    "phase": group,
                }
            )
            stop = s - 4.5 * direction
            if 0 < stop < d.along[-1]:
                left = -half + 0.38 if d.way.get("oneway") else 0
                a, b = (left, half - 0.38) if direction == 1 else (-half + 0.38, 0)
                parts.append(
                    (
                        d.patch(
                            [
                                (stop - 0.18, a),
                                (stop + 0.18, a),
                                (stop + 0.18, b),
                                (stop - 0.18, b),
                            ]
                        ),
                        WHITE,
                        0,
                    )
                )

    def marks(self):
        batch = detail.Batch()
        for p, count in self.profiles:
            kind = p.way["class"]
            if kind not in MAJOR and not kind.endswith("_link"):
                continue
            self.mark_lanes(batch, p, count)
        return batch.parts()

    def mark_lanes(self, batch, p, count):
        along = p.along
        has_bridge_paint = p.way.get("deck_model") not in {
            "qiansimen_bridge",
            "dongshuimen_bridge",
        }
        visible = (
            ~(p.built[:-1] & p.built[1:])
            if has_bridge_paint
            else np.ones(len(along) - 1, bool)
        )
        free = p.free((along[:-1] + along[1:]) / 2) & visible
        lane = (p.width - 0.9) / count
        one = p.way["oneway"]

        def stripe(offset, a, b, color):
            left = detail.xyz(p.xy + p.right * (offset + a), p.z + 0.068)
            right = detail.xyz(p.xy + p.right * (offset + b), p.z + 0.068)
            batch.band(left, right, color, keep=free)

        def painted(start, finish, offset, half):
            keep = p.free(start, 1.5) & p.free(finish, 1.5)
            idx = np.searchsorted(along, (start + finish) / 2).clip(1, len(along) - 1)
            keep &= visible[idx - 1]
            start, finish = start[keep], finish[keep]
            if not len(start):
                return

            def at(s, o):
                edge = detail.xyz(p.xy + p.right * o, p.z + 0.085)
                return np.column_stack([np.interp(s, along, c) for c in edge.T])

            v = np.stack(
                [
                    at(start, offset - half),
                    at(start, offset + half),
                    at(finish, offset + half),
                    at(finish, offset - half),
                ],
                axis=1,
            )
            f = np.arange(len(v))[:, None] * 4 + np.array([0, 1, 2, 0, 2, 3])
            batch.add(v.reshape(-1, 3), f.reshape(-1, 3), WHITE)

        for side in (-1, 1):
            if not waterfront.corridor(p.way):
                stripe(side * (p.width / 2 - 0.27), -0.075, 0.075, WHITE)
        for k in range(1, count):
            offset = (k - count / 2) * lane
            if not one and k == count // 2:
                for sep in (-0.15, 0.15) if p.width >= 9.5 else (0.0,):
                    stripe(offset + sep, -0.068, 0.068, YELLOW)
            else:
                starts = np.arange(1.8, along[-1] - 3.9, 10.5)
                painted(starts, starts + 3.5, offset, 0.085)
        for s in np.arange(21.0, along[-1] - 9.0, 94.0):
            i = np.searchsorted(along, s)
            if p.built[i] or not p.free(s, 3.0):
                continue
            for k in range(count):
                direction = 1 if one or k >= count // 2 else -1
                off = (k + 0.5 - count / 2) * lane
                hull = np.array(
                    [
                        [-2.5, -0.15],
                        [0.65, -0.15],
                        [0.65, -0.69],
                        [2.63, 0],
                        [0.65, 0.69],
                        [0.65, 0.15],
                        [-2.5, 0.15],
                    ]
                )
                ss = s + direction * hull[:, 0]
                xy = np.column_stack(
                    [
                        np.interp(ss, along, p.xy[:, c])
                        + (off + hull[:, 1]) * np.interp(ss, along, p.right[:, c])
                        for c in (0, 1)
                    ]
                )
                batch.add(
                    detail.xyz(xy, np.interp(ss, along, p.z) + 0.092),
                    [[0, 1, 5], [0, 5, 6], [2, 3, 4]],
                    WHITE,
                )
                self.stats["direction_arrows"] += 1

    def lanes(self):
        # Stitch interior OSM way boundaries before placing a stream. Lane centres
        # stay on the right in each direction, even when OSM draws a way in reverse.
        segments, starts = [], defaultdict(list)
        for d in self.decks:
            if (
                d.width < 4.9
                or d.way["class"] not in MAIN | {"residential", "unclassified"}
                and not d.way["class"].endswith("_link")
            ):
                continue
            if d.way["tags"].get("access") in {"no", "private"} or (
                not d.way["oneway"] and d.count < 2
            ):
                continue
            name = d.corridor or d.way["name"] or f"OSM {d.way['id']}"
            oneway = d.way.get("oneway", False)
            kind = d.way["class"]
            lane = (d.width - 0.9) / d.count
            for k in range(d.count):
                direction = 1 if oneway or k >= d.count // 2 else -1
                offset = (k + 0.5 - d.count / 2) * lane
                order = slice(None, None, direction)
                center = d.xy[order]
                xyz = np.column_stack((d.xy + offset * d.right, d.z))[order]
                # Lane pairing uses the map node, including the two arms of a T-junction.
                start_node, end_node = d.nodes[::direction]
                if start_node is not None:
                    starts[start_node].append(len(segments))
                segments.append((name, kind, center, xyz, d.way["id"], end_node))
        ends, incoming = {}, set()
        arrivals = defaultdict(list)
        for i, segment in enumerate(segments):
            if segment[-1] is not None:
                arrivals[segment[-1]].append(i)
        for node, ins in arrivals.items():
            outs = starts.get(node, [])
            if not outs:
                continue
            cost = np.full((len(ins), len(outs)), 10000.0)
            for row, i in enumerate(ins):
                name, _, _, path, way, _ = segments[i]
                before = unit(path[-1, :2] - path[-2, :2])
                for col, j in enumerate(outs):
                    if i == j:
                        continue
                    other = segments[j][3]
                    after = unit(other[1, :2] - other[0, :2])
                    turn = before @ after
                    delta = np.linalg.norm(path[-1] - other[0])
                    if (
                        turn < -0.40
                        or delta > 12.0
                        or abs(path[-1, 2] - other[0, 2]) > 0.04
                    ):
                        continue
                    # Prefer through lanes and the same street. A complete one-to-one
                    # assignment also serves the side road at a T, without duplicating its exit.
                    cost[row, col] = (
                        delta
                        + 6.0 * (1.0 - turn)
                        + (0.0 if name == segments[j][0] else 1.2)
                    )
            rows, cols = linear_sum_assignment(cost)
            for row, col in zip(rows, cols):
                if cost[row, col] < 10000.0:
                    i, j = ins[row], outs[col]
                    ends[i] = j
                    incoming.add(j)
        used = set()
        lanes = []
        for i in sorted(range(len(segments)), key=lambda i: i in incoming):
            if i in used:
                continue
            name, kind, _, _, way, _ = segments[i]
            group = []
            way_ids = set()
            while i not in used:
                used.add(i)
                group.append(segments[i][3])
                way_ids.add(segments[i][4])
                if i not in ends:
                    break
                i = ends[i]
            xyz = join_lanes(group)
            xyz = xyz[
                np.r_[True, np.linalg.norm(np.diff(xyz[:, :2], axis=0), axis=1) > 0.18]
            ]
            if len(xyz) < 2:
                continue
            xyz = simplify_lane(xyz)
            along = np.r_[
                0.0, np.cumsum(np.linalg.norm(np.diff(xyz[:, :2], axis=0), axis=1))
            ]
            if along[-1] < 60:
                continue
            focus = (
                -1450 < np.mean(xyz[:, 0]) < 1750 and 330 < np.mean(xyz[:, 1]) < 2850
            )
            seed = zlib.crc32(f"{name}:{way}:{xyz[0].round(1)}".encode())
            speed = (
                6.6
                if kind in ("residential", "unclassified")
                else 9.1
                if kind == "tertiary"
                else 10.8
            )
            gap = (
                (84 if focus else 168)
                if kind not in ("residential", "unclassified")
                else (109 if focus else 174)
            )
            count = max(1, round(along[-1] / gap))
            self.stats["vehicles"] += count
            lanes.append(
                {
                    "name": name,
                    "points": np.round(xyz, 2).tolist(),
                    "count": count,
                    "seed": seed,
                    "speed": round(speed * (0.91 + (seed % 13) * 0.014), 2),
                    "bus": kind in MAIN,
                }
            )
            gates = [gate for way_id in sorted(way_ids) for gate in self.gates[way_id]]
            if gates:
                centreline = LineString(xyz[:, :2])
                controls = sorted(
                    {
                        (round(centreline.project(Point(point[:2])) - 10.4, 2), phase)
                        for point, phase in gates
                        if centreline.distance(Point(point[:2])) < 12
                    }
                )
                controls = [
                    (station, phase)
                    for station, phase in controls
                    if 5.0 < station < along[-1] - 5
                ]
                if controls:
                    lanes[-1]["gates"] = controls
                    lanes[-1]["schedule"] = timetable(
                        along[-1], lanes[-1]["speed"], count, controls
                    )
                    self.stats["signal_streams"] += 1
        self.stats["signal_heads"] = len(self.signals)
        self.stats["streams"] = len(lanes)
        return lanes
