"""Place markings, stops and vehicle lanes on the same sampled decks as the roads."""

import zlib
from collections import defaultdict
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

from . import quarters, sdk, waterfront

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
            v = np.clip(target, v - 1.35, v + 0.78)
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
        self.mapped_ways = {
            way
            for item in quarters.extract()["street_objects"]
            for way in item.get("ways", ())
        }

    def add(self, way, xy, z, right, width, corridor=None):
        kind = way["class"]
        mapped = way["id"] in self.mapped_ways
        if not mapped and (
            not way.get("name") or kind not in MAIN | {"residential", "unclassified"}
        ):
            return
        if way.get("tunnel") or way.get("kind") != "road" or width < 3.2:
            return
        oneway = way.get("oneway", False)
        count = int(
            np.clip(way.get("lanes") or (2 if corridor else int(width / 3.1)), 1, 6)
        )
        if not oneway:
            count = max(2, count)
        count = min(count, max(1, int(width / 2.65)))
        ds = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        if ds[-1] >= 4:
            self.decks.append(
                Deck(way, xy, z, right, width, count, corridor, ds, LineString(xy))
            )

    def bridge(self, building, spec):
        # These shared road/rail bridges both model a continuous 16 m upper asphalt
        # deck. Use its verified cross-section; the metro below keeps its own motion.
        if spec["id"] not in ("qiansimen_bridge", "dongshuimen_bridge"):
            return
        path = np.asarray(spec["site"]["path"])
        xy = path[:, :2]
        ds = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
        ss = np.unique(np.r_[ds, np.arange(0, ds[-1], 5.0)])
        xyz = np.column_stack([np.interp(ss, ds, col) for col in path[:, :3].T])
        tangent = unit(np.gradient(xyz[:, :2], axis=0))
        xy = xyz[:, :2] + spec["site"]["origin"]
        way = dict(
            id=spec["id"],
            name=spec["name_zh"],
            kind="road",
            **{"class": "primary"},
            bridge=True,
            oneway=False,
            lanes=4,
        )
        assert "road_surface" in building.parts
        self.add(
            way,
            xy,
            xyz[:, 2] + spec["site"]["ground_z"] + 0.08,
            np.column_stack([tangent[:, 1], -tangent[:, 0]]),
            16.0,
        )

    def street_objects(self, obstacles, ground):
        parts = []
        tree = STRtree([d.line for d in self.decks])
        by_id = defaultdict(list)
        for d in self.decks:
            by_id[d.way["id"]].append(d)
        occupied = []
        for item in quarters.extract()["street_objects"]:
            point = Point(item["xy"])
            if item["kind"] == "crossing":
                choices = [
                    d
                    for way in item["ways"]
                    for d in by_id[way]
                    if d.line.distance(point) < 2.0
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
        parts = []
        for d in self.decks:
            if isinstance(d.way["id"], str):
                continue
            focused = (
                -1550 < d.xy[:, 0].mean() < 1950 and 370 < d.xy[:, 1].mean() < 2850
            )
            if not focused and not d.corridor:
                continue
            total = d.along[-1]
            lane = (d.width - 0.9) / d.count
            oneway = d.way.get("oneway")
            painted = []
            if not d.corridor:
                for k in range(1, d.count):
                    if not oneway and k == d.count // 2:
                        continue
                    o = (k - d.count / 2) * lane
                    for s in np.arange(4, total - 3, 10.5):
                        painted.append(
                            d.patch(
                                [
                                    (s, o - 0.075),
                                    (s + 3.2, o - 0.075),
                                    (s + 3.2, o + 0.075),
                                    (s, o + 0.075),
                                ]
                            )
                        )
            if not oneway and d.count > 1:
                k = d.count // 2
                offset = (k - d.count / 2) * lane
                for sep in (-0.14, 0.14):
                    p = [
                        np.column_stack(
                            (d.xy + d.right * (offset + sep + a), d.z + 0.093)
                        )
                        for a in (-0.06, 0.06)
                    ]
                    parts.append((waterfront._strip(*p), YELLOW, 0))
            for s in np.arange(19, total - 10, 96):
                for k in range(d.count):
                    direction = 1 if oneway or k >= d.count // 2 else -1
                    o = (k + 0.5 - d.count / 2) * lane

                    for shape in (
                        ((-2.4, -0.14), (1.0, -0.14), (1.0, 0.14), (-2.4, 0.14)),
                        ((0.65, -0.72), (2.65, 0), (0.65, 0.72)),
                    ):
                        painted.append(
                            d.patch([(s + direction * u, o + v) for u, v in shape])
                        )
                    self.stats["direction_arrows"] += 1
            if painted:
                parts.append((sdk.merge(painted), WHITE, 0))
        return parts

    def lanes(self):
        # Stitch interior OSM way boundaries before placing a stream. Lane centres
        # stay on the right in each direction, even when OSM draws a way in reverse.
        segments, starts = [], defaultdict(list)
        for d in self.decks:
            if d.width < 5.4 or d.way["class"] == "service":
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
                # Through lanes only: lights and bus stop platforms remain curbside.
                key = (name, tuple(np.rint(center[0] * 2).astype(int)))
                starts[key].append(len(segments))
                segments.append((name, kind, center, xyz, d.way["id"]))
        ends, incoming = {}, set()
        options = []
        for i, (name, kind, center, xyz, _) in enumerate(segments):
            for j in starts[name, tuple(np.rint(center[-1] * 2).astype(int))]:
                if i == j:
                    continue
                other = segments[j][3]
                turn = np.dot(
                    unit(xyz[-1, :2] - xyz[-2, :2]), unit(other[1, :2] - other[0, :2])
                )
                delta = np.linalg.norm(xyz[-1] - other[0])
                if turn > 0.65 and delta < 3.4 and abs(xyz[-1, 2] - other[0, 2]) < 1.4:
                    options.append((delta + 2 * (1 - turn), i, j))
        for _, i, j in sorted(options):
            if i not in ends and j not in incoming:
                ends[i] = j
                incoming.add(j)
        used = set()
        lanes = []
        for i in sorted(range(len(segments)), key=lambda i: i in incoming):
            if i in used:
                continue
            name, kind, _, _, way = segments[i]
            group = []
            gates = []
            while i not in used:
                used.add(i)
                group.append(segments[i][3])
                gates.extend(self.gates[segments[i][4]])
                if i not in ends:
                    break
                i = ends[i]
            xyz = np.concatenate(group)
            xyz = xyz[
                np.r_[True, np.linalg.norm(np.diff(xyz[:, :2], axis=0), axis=1) > 0.18]
            ]
            if len(xyz) < 2:
                continue
            along = np.r_[
                0.0, np.cumsum(np.linalg.norm(np.diff(xyz[:, :2], axis=0), axis=1))
            ]
            if along[-1] < 60:
                continue
            focus = (
                -1450 < np.mean(xyz[:, 0]) < 1750 and 330 < np.mean(xyz[:, 1]) < 2850
            )
            if (
                not focus
                and name not in waterfront.CORRIDORS.values()
                and not isinstance(way, str)
            ):
                continue
            seed = zlib.crc32(f"{name}:{way}:{xyz[0].round(1)}".encode())
            speed = (
                6.6
                if kind in ("residential", "unclassified")
                else 9.1
                if kind == "tertiary"
                else 10.8
            )
            gap = (
                (79 if focus else 139)
                if kind not in ("residential", "unclassified")
                else 105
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
