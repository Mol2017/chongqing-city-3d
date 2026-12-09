"""Mapped Line 2 straddle beams and the lower-deck rail route of Line 6.

Distances follow each track's own horizontal centreline, in metres. The
elevation profile of Line 2 is a model fitted to the streets and bridge.
"""

import json

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d
from shapely.geometry import LineString, Point, Polygon
from shapely.strtree import STRtree

from .ground import ROOT
from .road_details import Batch

MONORAIL = ((1112429974, 775318792, 815816608, 815816609), (585042158, 51816117, 815816607, 815816610))
MONORAIL_IDS = frozenset(i for pair in MONORAIL for i in pair)
PASSAGES = {"w815816611", "cbmf-1951647"}
BRIDGES = {"qiansimen_bridge", "dongshuimen_bridge"}
STOPS = (
    ("黄花园", "Huanghuayuan", -1721.0, 568.0),
    ("大溪沟", "Daxigou", -2342.0, 871.0),
    ("曾家岩", "Zengjiayan", -3154.0, 911.0),
)
WEST_TRACKS = ((825814197, 775318791, 775318790), (825814199, 584178334, 584178337))
WEST_STOPS = (
    ("牛角沱", "Niujiaotuo", -3889.64, 275.24),
    ("李子坝", "Liziba", -4367.45, -589.62),
    ("佛图关", "Fotuguan", -4961.77, -985.17),
)
LIZIBA_RAIL_Z = 232.0

CONCRETE = (0.64, 0.62, 0.57)
WEB = (0.48, 0.47, 0.44)
STEEL = (0.42, 0.46, 0.45)
ALUMINIUM = (0.73, 0.75, 0.72)
IVORY = (0.85, 0.85, 0.79)
JADE = (0.12, 0.42, 0.32)
GLASS = (0.32, 0.47, 0.47)
SHADOW = (0.20, 0.23, 0.23)
TILE = (0.69, 0.67, 0.60)
YELLOW = (0.90, 0.69, 0.22)
LAMP = (0.88, 0.93, 0.91)


def cumulative(xy):
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy[:, :2], axis=0), axis=1))]


def resample(values, s, at):
    at = np.atleast_1d(at)
    return np.column_stack([np.interp(at, s, col) for col in values.T])


def grid(a, b, step=5.0):
    return np.linspace(a, b, max(1, int(np.ceil((b - a) / step))) + 1)


def interval(line, start, end, step=4.0):
    at = grid(start, end, step)
    return shapely.get_coordinates(shapely.line_interpolate_point(line, at))


class Track:
    def __init__(self, xyz):
        self.p = np.asarray(xyz)
        self.s = cumulative(self.p)
        self.line = LineString(self.p[:, :2])
        self.visible = []
        self.stops = []

    def project(self, xy):
        return self.line.project(Point(xy[:2]))

    def point(self, s, u=0.0, h=0.0):
        """Positive u is left of increasing station distance, h is above rail."""
        s, u, h = np.broadcast_arrays(np.atleast_1d(s), u, h)
        p = resample(self.p, self.s, s)
        d = resample(self.p[:, :2], self.s, s + 0.85) - resample(self.p[:, :2], self.s, s - 0.85)
        n = np.column_stack([-d[:, 1], d[:, 0]]) / np.linalg.norm(d, axis=1)[:, None]
        p[:, :2] += n * u[:, None]
        p[:, 2] += h
        return p

    def serial(self):
        return {
            "path": np.column_stack((self.s, self.p)).round(3).tolist(),
            "visible": np.round(self.visible, 3).tolist(),
            "stops": [{"name": name, "s": round(s, 3)} for name, s in self.stops],
        }


class LineTwo:
    def __init__(self, ways, west, extension=None):
        self.west = float(west)
        ids_by_track = MONORAIL
        self.stations = STOPS
        if extension:
            ways = {**ways, **{int(i): {"pts": pts} for i, pts in extension.items()}}
            ids_by_track = [core + extra for core, extra in zip(MONORAIL, WEST_TRACKS)]
            self.stations += WEST_STOPS
        reference = [ways[i]["pts"] for i in ids_by_track[0][3:]]
        self.reference = LineString(np.vstack([reference[0], *[p[1:] for p in reference[1:]]]))
        # Station platforms have level landings. The crossing at 440 m is
        # below Huanghuayuan Bridge; a ridge rises between Daxigou and Zengjiayan.
        knots = [
            -420,
            -115,
            0,
            125,
            250,
            385,
            470,
            508,
            623,
            780,
            907,
            1100,
            1193,
            1325,
            1706,
            1770,
            1998,
            2160,
            2420,
        ]
        heights = [
            214,
            214,
            209,
            203,
            197.8,
            194.45,
            194.45,
            194.9,
            194.9,
            202,
            202,
            199,
            199,
            199,
            220.8,
            220.8,
            208.5,
            208.5,
            207,
        ]
        if extension:
            # Level landings at the mapped stops. The west-bank profile climbs the Eling hillside.
            knots[-1:] = [2460, 2620, 2810, 3048, 3189, 3420, 3710, 4040, 4185, 4450, 4773, 4915, 5300, 6100]
            heights[-1:] = [218, 223, 219.4, 208.8, 208.8, 215, 228.5, LIZIBA_RAIL_Z,
                            LIZIBA_RAIL_Z, 246, 263.5, 263.5, 279, 286]
        self.axis = np.arange(knots[0], knots[-1] + 1.0)
        self.z = gaussian_filter1d(np.interp(self.axis, knots, heights), 7.0, mode="nearest")
        self.tracks = []
        for k, ids in enumerate(ids_by_track):
            ways_xy = [np.asarray(ways[i]["pts"])[:: 1 if not k else -1] for i in ids]
            east = LineString(ways_xy[0])
            # Stage the next train completely inside the eastern tunnel.
            sections = [interval(east, east.length - 280, east.length)] + [
                np.asarray(LineString(p).segmentize(4.0).coords) for p in ways_xy[1:]
            ]
            full = np.vstack([sections[0]] + [p[1:] for p in sections[1:]])
            d = cumulative(full)
            s0 = d[len(sections[0]) + len(sections[1]) + len(sections[2]) - 3]
            # Project the measured stationing from the riverside guide beam.
            adjacent = shapely.line_locate_point(self.reference, shapely.points(full))
            measures = np.where(d < s0, d - s0, adjacent)
            z = np.interp(measures, self.axis, self.z)
            edge = LineString(full).intersection(LineString([(west, -2800), (west, 3900)]))
            cut = LineString(full).project(edge)
            keep = d < cut + 190.0
            t = Track(np.column_stack([full[keep], z[keep]]))
            lengths = [len(p) - 1 for p in sections]
            ends = np.cumsum(lengths[:3])
            t.visible = [(d[ends[0]], d[ends[1]]), (d[ends[2]], cut)]
            t.stops = [(name, t.project([x, y])) for name, en, x, y in self.stations]
            self.tracks.append(t)
        main = self.tracks[0]
        other = self.tracks[1]
        opposite_s = shapely.line_locate_point(other.line, shapely.points(main.p[:, :2]))
        self.mid = Track((main.p + other.point(opposite_s)) / 2)

    def limit_roads(self, p):
        if p.way["id"] == 39933918:
            # The west exit ramp of Huanghuayuan Bridge crosses both guide
            # beams before joining the road deck, on the same mapped level.
            pts = shapely.points(p.xy)
            for i in np.flatnonzero(shapely.distance(self.reference, pts) < 13.0):
                s = self.reference.project(pts[i])
                p.deck_grades[i] = max(p.z[i], np.interp(s, self.axis, self.z) + 7.2)
        if p.way["tunnel"] or "嘉陵江滨江路" not in p.way["zh"]:
            return
        locations = shapely.points(p.xy)
        dist = shapely.distance(self.reference, locations)
        indices = np.flatnonzero(dist < 10.0 + p.width / 2)
        if len(indices):
            s = shapely.line_locate_point(self.reference, locations[indices])
            for i, z in zip(indices, np.interp(s, self.axis, self.z) - 6.5):
                p.ceilings[i] = min(z, p.ceilings.get(i, np.inf))

    def open_passage(self, site, v, f, color, glow):
        """Trim only the swept loading gauge from two buildings at the tunnel mouth.

        Keep the mapped footprints, upper floors, original face colours and all
        faces outside the cut. A short straight bore fits each individual site.
        """
        poly = Polygon(np.array(site["footprint"]["outer"]) + site["origin"])
        t = self.mid
        samples = np.array([t.project(p) for p in poly.exterior.coords])
        a, b = samples.min() - 4.0, samples.max() + 4.0
        p, q = t.point([a, b])
        axis = q[:2] - p[:2]
        length = np.linalg.norm(axis)
        axis /= length
        normal = np.array([-axis[1], axis[0]])
        slope = (q[2] - p[2]) / length

        def planes(xyz):
            delta = xyz[:, :2] - p[:2]
            along = delta @ axis
            lateral = delta @ normal
            h = xyz[:, 2] - p[2] - along * slope
            return np.column_stack(
                [-along, along - length, lateral - 4.18, -lateral - 4.18, h - 4.69, -h - 1.85]
            )

        dist = planes(v)
        affected = (dist[f].min(axis=1) < 0).all(axis=1)
        # Intersect a triangle with successive half-spaces. Emit each exterior
        # polygon; only the remainder inside all six planes is removed.
        src = np.column_stack([v, color, glow, dist])
        fragments = []
        faces = []
        for face in f[affected]:
            polygon = src[face]
            for k in range(7, 13):
                if not len(polygon):
                    break
                side = polygon[:, k] >= 0
                if not side.any():
                    continue
                if side.all():
                    fragments.append(polygon)
                    break
                outside = []
                inside = []
                for vertex, following, h0, h1 in zip(
                    polygon, np.roll(polygon, -1, axis=0), side, np.roll(side, -1)
                ):
                    (outside if h0 else inside).append(vertex)
                    if h0 != h1:
                        cut = vertex + (following - vertex) * (vertex[k] / (vertex[k] - following[k]))
                        outside.append(cut)
                        inside.append(cut)
                if len(outside) > 2:
                    fragments.append(np.array(outside))
                polygon = np.array(inside)
        offset = len(v)
        for fragment in fragments:
            faces.extend((offset, offset + k, offset + k + 1) for k in range(1, len(fragment) - 1))
            offset += len(fragment)
        if not fragments:
            return v, f[~affected], color, glow
        rows = np.vstack([src, *fragments])
        return rows[:, :3], np.vstack([f[~affected], faces]), rows[:, 3:6], rows[:, 6]

    def fixture_ceiling(self, xy, radius):
        if not (self.west - 10 < xy[0] < -1090 and 233 < xy[1] < 971):
            return np.inf
        pt = Point(xy[:2])
        t = self.tracks[0]
        along = t.project(xy)
        track_z = np.interp(along, t.s, t.p[:, 2])
        if (
            any(abs(along - at) < 57 + radius for _, at in t.stops)
            and self.mid.line.distance(pt) < 10 + radius
        ):
            return track_z - 4.30
        if any(track.line.distance(pt) < 1.55 + radius for track in self.tracks):
            return track_z - 1.74
        return np.inf

    def cut_ground(self, terrain):
        v, f, c, g = terrain
        ids = np.flatnonzero(
            (v[:, 0] >= self.west) & (v[:, 0] < -1100) & (v[:, 1] > 210) & (v[:, 1] < 960)
        )
        p = shapely.points(v[ids, :2])
        dist = shapely.distance(self.reference, p)
        s = shapely.line_locate_point(self.reference, p)
        ceiling = np.interp(s, self.axis, self.z) - 4.5
        blend = np.clip((24.0 - dist) / 10.0, 0, 1)
        v[ids, 2] -= np.maximum(0, v[ids, 2] - ceiling) * blend
        return v, f, c, g


def bridge_path(name, start, end, offset):
    site = json.loads((ROOT / "buildings" / name / "spec.json").read_text())["site"]
    p = np.asarray(site["path"])[:, :3] + [*site["origin"], site["ground_z"]]
    p[:, 2] += -13.0 + 1.05 + 0.18  # authored trackbed, sleeper and steel rail head
    track = Track(p)
    return track.point(grid(start, end)[::-1], offset)


def line_six(ways):
    tracks = []
    for k, lower_id in enumerate((327734438, 1214317362)):
        side = 2.5 if not k else -2.5
        north = bridge_path("qiansimen_bridge", 0, 805, side)
        south = bridge_path("dongshuimen_bridge", 175, 1100, side)
        connector = np.asarray(ways[lower_id]["pts"])[:: 1 if not k else -1]
        line = LineString(connector)
        xy = interval(line, line.project(Point(north[-1, :2])), line.project(Point(south[0, :2])))
        s = cumulative(xy)
        xy += (north[-1, :2] - xy[0]) * np.clip(1 - s / 100, 0, 1)[:, None] + (
            south[0, :2] - xy[-1]
        ) * np.clip(1 - (s[-1] - s) / 110, 0, 1)[:, None]
        z = np.interp(s, [0, s[-1] * 0.52, s[-1]], [north[-1, 2], 213.0, south[0, 2]])
        link = np.column_stack([xy, z])

        def extension(endpoint, neighbour, distance):
            d = endpoint - neighbour
            return endpoint + d / np.linalg.norm(d[:2]) * distance

        before = extension(north[0], north[1], 230.0)
        after = extension(south[-1], south[-2], 365.0)
        p = np.vstack([before, north, link[1:-1], south, after])
        t = Track(p)
        t.visible = [
            (t.project(north[0]), t.project(north[-1])),
            (t.project(south[0]), t.project(south[-1])),
        ]
        t.stops = [
            (name, t.project(xy))
            for name, xy in (("大剧院", (-527, 1192)), ("小什字", (92, 217)), ("上新街", (1409, -222)))
        ]
        tracks.append(t)
    return tracks


def solid(batch, track, s, section, color, glow=0):
    """Closed longitudinal sweep, using (offset, height) section corners."""
    rings = [track.point(s, u, h) for u, h in section]
    for a, b in zip(rings, rings[1:] + rings[:1]):
        batch.band(a, b, color, glow)
    for i in (0, -1):
        cap = np.array([a[i] for a in rings])
        batch.fan(cap.mean(0), cap, color, glow)


def slab(b, t, s, a, c, z, h, color, glow=0):
    solid(b, t, s, [(a, z), (a, z + h), (c, z + h), (c, z)], color, glow)


def rod(b, a, c, radius, color, glow=0):
    d = c - a
    unit = d / max(np.linalg.norm(d), 0.001)
    ref = np.array([1.0, 0.0, 0.0]) if abs(unit[2]) > 0.85 else np.array([0.0, 0.0, 1.0])
    u = np.cross(ref, unit)
    u *= radius / np.linalg.norm(u)
    v = np.cross(unit, u)
    corners = np.arange(7)[:, None] * (2 * np.pi / 6)
    ring = np.cos(corners) * u + np.sin(corners) * v
    b.band(a + ring, c + ring, color, glow)


def pillar(b, t, s, offset, ground, top, height):
    xyz = t.point(s, offset, top)[0]
    foot = min(float(ground.z(*xyz[:2])[0]) - 1.0, xyz[2] - height)
    slab(
        b,
        t,
        [s - 0.8, s + 0.8],
        offset - 0.70,
        offset + 0.70,
        foot - t.point(s)[0, 2],
        xyz[2] - foot,
        CONCRETE,
    )


class PierSites:
    """Keep the shafts outside active lanes; bridge wide carriageways with a bent."""

    def __init__(self, profiles):
        self.roads = [
            p
            for p in profiles
            if p.motor
            and not p.way["tunnel"]
            and np.min(p.xy[:, 0]) < -1080
            and (np.max(p.xy[:, 1]) > 210 or np.min(p.xy[:, 0]) < -3200)
        ]
        self.index = STRtree([LineString(p.xy) for p in self.roads])

    def offsets(self, t, s, nominal, top):
        candidates = nominal + np.arange(-22, 23) * 0.9
        p = t.point(s, candidates, top)
        free = np.ones(len(p), bool)
        for i, road in self.index.query(shapely.points(p[:, :2]), predicate="dwithin", distance=23.0).T:
            profile = self.roads[road]
            line = self.index.geometries[road]
            pt = Point(p[i, :2])
            if (
                line.distance(pt) < profile.width / 2 + 0.99
                and np.interp(line.project(pt), profile.along, profile.z) < p[i, 2] + 0.3
            ):
                free[i] = False
        if free[22]:
            return [nominal]
        near = candidates[free]
        if not len(near):
            # Omit this bent in a broad interchange. Neighbouring spans remain.
            return []
        nearest = near[np.argmin(abs(near - nominal))]
        if abs(nearest - nominal) < 5:
            return [nearest]
        left = near[near < nominal]
        right = near[near > nominal]
        return [left[-1], right[0]] if len(left) and len(right) else [nearest]


def monorail_beams(b, layout, ground, sites):
    for t in layout.tracks:
        for a, c in t.visible:
            s = grid(a, c)
            solid(
                b,
                t,
                s,
                [(-0.43, 0), (0.43, 0), (0.43, -1.20), (0.32, -1.50), (-0.32, -1.50), (-0.43, -1.20)],
                CONCRETE,
            )
            for off in (-0.45, 0.45):
                slab(b, t, s, off - 0.035, off + 0.035, -1.00, 0.12, STEEL)
            for at in np.arange(a + 9, c - 0.2, 21.5):
                slab(b, t, [at, at + 0.14], -0.44, 0.44, -0.10, 0.12, WEB)
    t = layout.mid
    for a, c in layout.tracks[0].visible:
        a, c = [t.project(layout.tracks[0].point(k)[0]) for k in (a, c)]
        for s in np.arange(a + 10, c - 1, 21.5):
            offsets = sites.offsets(t, s, 0, -2.12)
            if not offsets:
                continue
            centre = Point(t.point(s)[0, :2])
            bearings = [-layout.tracks[0].line.distance(centre), layout.tracks[1].line.distance(centre)]
            cap = max(abs(bearings[0]), bearings[1]) + .8
            for off in offsets:
                pillar(b, t, s, off, ground, -2.12, 9.0)
            if any(abs(off) > 0.2 for off in offsets):
                slab(
                    b,
                    t,
                    [s - 0.87, s + 0.87],
                    min(-1.0, min(offsets) - 0.77),
                    max(1.0, max(offsets) + 0.77),
                    -2.75,
                    1.07,
                    CONCRETE,
                )
            solid(
                b,
                t,
                [s - 0.85, s + 0.85],
                [
                    (-cap, -1.55),
                    (cap, -1.55),
                    (cap, -1.9),
                    (0.9, -2.66),
                    (-0.9, -2.66),
                    (-cap, -1.9),
                ],
                CONCRETE,
            )
            for off in bearings:
                slab(b, t, [s - 0.45, s + 0.45], off - 0.42, off + 0.42, -1.58, 0.13, SHADOW)
    # Keep the train visible into the open ends of the short covered way. The
    # lining, roof and the adjacent building shell enclose the rest of the bore.
    short, main = layout.tracks[0].visible
    tunnel = [t.project(layout.tracks[0].point(k)[0]) for k in (short[1], main[0])]
    for tr in layout.tracks:
        s = grid(tr.visible[0][1], tr.visible[1][0])
        slab(b, tr, s, -0.43, 0.43, -1.5, 1.5, CONCRETE)
    span = grid(tunnel[0] - 0.5, tunnel[1] + 0.5)
    for side in (-1, 1):
        slab(b, t, span, side * 3.89, side * 4.24, -1.82, 6.38, WEB)
    slab(b, t, span, -4.24, 4.24, 4.51, 0.36, WEB)
    slab(b, t, span, -4.22, 4.22, -1.96, 0.18, WEB)
    for at, sign in [(short[0], -1), (short[1], 1), (main[0], -1)]:
        s = t.project(layout.tracks[0].point(at)[0])
        span = grid(min(s, s + sign * 3.0), max(s, s + sign * 3.0))
        for side in (-1, 1):
            slab(b, t, span, side * 3.84, side * 4.55, -2.1, 6.92, CONCRETE)
        slab(b, t, span, -4.55, 4.55, 4.46, 0.52, CONCRETE)


def station(b, layout, ground, idx, signs, sites):
    name, en, _, _ = layout.stations[idx]
    for k, t in enumerate(layout.tracks):
        s = t.stops[idx][1]
        side = -1 if k == 0 else 1  # side platforms open on each train's right
        half = 57.0
        run = grid(s - half, s + half, 3.0)
        a, outer = side * 1.54, side * 6.55
        floor = 1.08
        slab(b, t, run, a, outer, floor - 0.47, 0.47, TILE, 0.16)
        slab(b, t, run, side * 1.57, side * 1.76, floor + 0.012, 0.022, YELLOW, 0.22)
        slab(b, t, run, side * 2.17, side * 2.49, floor + 0.015, 0.024, (0.83, 0.66, 0.34), 0.20)
        # Separate side canopies leave the train visible through the central slot.
        roof = grid(s - half + 1.6, s + half - 1.6, 3)
        solid(
            b,
            t,
            roof,
            [
                (side * 0.98, 5.62),
                (side * 3.55, 5.96),
                (side * 6.97, 5.52),
                (side * 6.97, 5.36),
                (side * 3.55, 5.77),
                (side * 0.98, 5.48),
            ],
            (0.65, 0.70, 0.68),
        )
        slab(b, t, roof, side * 6.92, side * 7.01, 5.22, 0.26, JADE, 0.19)
        slab(b, t, roof, side * 0.98, side * 1.07, 5.39, 0.15, IVORY, 0.16)
        for at in np.arange(s - half + 2.8, s + half - 1, 7.8):
            slab(
                b,
                t,
                [at - 0.095, at + 0.095],
                side * 5.05 - 0.09,
                side * 5.05 + 0.09,
                floor,
                4.55,
                ALUMINIUM,
                0.17,
            )
            post = t.point(at, side * 5.05, 4.45)[0]
            for offset, h in [(1.04, 5.52), (6.88, 5.43)]:
                rod(b, post, t.point(at, side * offset, h)[0], 0.064, ALUMINIUM, 0.22)
            slab(b, t, [at - 0.96, at + 0.96], side * 3.78, side * 3.99, 5.53, 0.16, STEEL, 0.19)
            slab(b, t, [at - 0.90, at + 0.90], side * 3.80, side * 3.97, 5.505, 0.026, LAMP, 0.88)
            for dx in (-0.74, 0.74):
                rod(
                    b,
                    t.point(at + dx, side * 3.89, 5.69)[0],
                    t.point(at + dx, side * 3.89, 5.84)[0],
                    0.025,
                    STEEL,
                )
        for offset, h in [(1.64, 5.55), (3.56, 5.79), (5.84, 5.49)]:
            slab(
                b,
                t,
                roof,
                side * offset - 0.045,
                side * offset + 0.045,
                h - 0.12,
                0.125,
                ALUMINIUM,
                0.16,
            )
        for at in np.arange(s - half + 3.0, s + half - 1.0, 3.9):
            slab(
                b,
                t,
                [at - 0.041, at + 0.041],
                side * 1.06,
                side * 6.85,
                5.41,
                0.091,
                (0.52, 0.57, 0.55),
                0.16,
            )
        # Glazed parapet, visible mullions, sheltered seating and station cabinets.
        slab(b, t, run, outer, outer + side * 0.1, floor, 0.28, IVORY, 0.18)
        slab(b, t, run, outer, outer + side * 0.065, floor + 0.28, 0.76, GLASS, 0.12)
        slab(b, t, run, outer, outer + side * 0.11, floor + 1.04, 0.07, ALUMINIUM, 0.22)
        for at in np.arange(s - half + 1, s + half, 2.5):
            slab(
                b,
                t,
                [at - 0.045, at + 0.045],
                outer - side * 0.055,
                outer + side * 0.085,
                floor + 0.25,
                0.86,
                ALUMINIUM,
                0.14,
            )
        for ds in (-42, -16, 16, 42):
            at = s + ds
            slab(b, t, [at - 1.38, at + 1.38], side * 4.5, side * 5.06, floor + 0.43, 0.10, STEEL, 0.20)
            slab(
                b,
                t,
                [at - 1.38, at + 1.38],
                side * 5.0,
                side * 5.06,
                floor + 0.48,
                0.43,
                ALUMINIUM,
                0.21,
            )
            for dx in (-1.0, 1.0):
                slab(
                    b, t, [at + dx - 0.08, at + dx + 0.08], side * 4.72, side * 4.92, floor, 0.43, STEEL
                )
        # Alternating doorway bays, anti-slip edge panels and boarding arrows.
        for at in np.arange(s - half + 1.0, s + half, 2.05):
            slab(
                b,
                t,
                [at, at + 0.055],
                side * 1.77,
                side * 2.12,
                floor + 0.017,
                0.013,
                (0.45, 0.44, 0.40),
            )
        for car in range(6):
            for door in (-3.7, 3.25):
                at = s + (car - 2.5) * 15.15 + door
                for mirror in (-1, 1):
                    ss = np.array([at + mirror * 0.64, at + mirror * 0.91, at + mirror * 0.80])
                    arrow = t.point(ss, side * np.array([2.72, 2.72, 2.54]), floor + 0.035)
                    b.add(arrow, [[0, 1, 2]], IVORY, 0.26)
        for ds in (-39, 0, 39):
            at = s + ds
            anchor = t.point(at, side * 6.33, 3.10)[0]
            if anchor[0] - 2.6 < layout.west:
                continue
            ahead = t.point(at + 1, side * 6.33, 3.10)[0] - anchor
            signs.append(
                {
                    "name": name,
                    "en": en,
                    "at": anchor.round(3).tolist(),
                    "dir": ahead[:2].round(4).tolist(),
                    "side": side,
                }
            )
            for dx in (-1.75, 1.75):
                slab(
                    b,
                    t,
                    [at + dx - 0.04, at + dx + 0.04],
                    side * 6.33 - 0.045,
                    side * 6.33 + 0.045,
                    3.55,
                    1.94,
                    STEEL,
                )
        # Perpendicular signs read from down the platform, including the route
        # direction. Both faces are printed on the same physical lightbox.
        for ds in (-31.0, 30.0):
            at = s + ds
            anchor = t.point(at, side * 4.66, 4.03)[0]
            if anchor[0] - 2.6 < layout.west:
                continue
            across = t.point(at, side * 4.66 + 1.0, 4.03)[0] - anchor
            signs.append(
                {
                    "name": name,
                    "en": en,
                    "at": anchor.round(3).tolist(),
                    "dir": across[:2].round(4).tolist(),
                    "direction": "鱼洞" if not k else "较场口",
                }
            )
            slab(b, t, [at - 0.075, at + 0.075], side * 3.54, side * 5.78, 3.73, 0.60, SHADOW)
            for off in (3.73, 5.58):
                slab(
                    b,
                    t,
                    [at - 0.035, at + 0.035],
                    side * off - 0.033,
                    side * off + 0.033,
                    4.30,
                    1.19,
                    STEEL,
                )
        for at in np.arange(s - 48, s + 54, 18):
            nominal = side * 5.65
            offsets = sites.offsets(t, at, nominal, floor - 0.65)
            for off in offsets:
                pillar(b, t, at, off, ground, floor - 0.55, 7.0)
            if offsets:
                slab(
                    b,
                    t,
                    [at - 0.72, at + 0.72],
                    min(nominal - 0.9, min(offsets) - 0.70),
                    max(nominal + 0.9, max(offsets) + 0.70),
                    floor - 1.17,
                    0.72,
                    CONCRETE,
                )
        # One street entrance and an external lift serve each station; the
        # central concourse links both side platforms below the guide beams.
        slab(b, t, grid(s + 13, s + 22), -side * 2.10, side * 9.0, -3.98, 0.40, TILE, 0.12)
        slab(b, t, [s + 13, s + 13.23], -side * 2.10, side * 9.0, -3.6, 1.02, GLASS, 0.15)
        at = s + 17.0
        for step in range(30):
            x = at - (29 - step) * 0.29
            slab(
                b,
                t,
                [x - 0.16, x + 0.16],
                side * 6.50,
                side * 8.35,
                -3.58 + step * 0.155 - 0.24,
                0.24,
                TILE,
                0.18,
            )
        for offset in (6.58, 8.27):
            rod(
                b,
                t.point(at - 8.5, side * offset, -2.56)[0],
                t.point(at, side * offset, 2.0)[0],
                0.05,
                STEEL,
            )
        slab(b, t, [at - 0.23, at + 1.92], side * 6.45, side * 8.42, 0.80, 0.28, TILE, 0.16)
        if k == 1:
            lift = at + 3.65
            foot = (
                min(float(ground.z(*t.point(lift, side * 8)[0, :2])[0]), t.point(lift)[0, 2] - 5.0)
                - t.point(lift)[0, 2]
            )
            slab(
                b, t, [lift - 1.62, lift + 1.62], side * 6.45, side * 9.5, foot, 5.8 - foot, GLASS, 0.10
            )
            for x in (lift - 1.64, lift + 1.64):
                for u in (6.48, 9.48):
                    slab(
                        b,
                        t,
                        [x - 0.075, x + 0.075],
                        u - 0.08,
                        u + 0.08,
                        foot,
                        5.85 - foot,
                        ALUMINIUM,
                        0.16,
                    )
            for h in np.arange(foot + 0.2, 5.8, 2.7):
                slab(b, t, [lift - 1.67, lift + 1.67], 6.43, 9.53, h, 0.09, STEEL)
            slab(b, t, [lift - 1.78, lift + 1.78], 6.38, 9.58, 5.78, 0.24, IVORY, 0.12)


def build(layout, six, ground, profiles, pack):
    # Pack each station and bridge on its own local quantisation grid. A mesh
    # spanning both rivers would round an entire small mullion or rail head away.
    signs, meshes = [], []

    def finish(batch):
        parts = []
        for m, color, glow in batch.parts():
            if m.bounds[0, 0] < layout.west:
                m = m.slice_plane([layout.west, 0, 0], [1, 0, 0], cap=False)
            parts.append((m, color, glow))
        meshes.append(pack(parts))

    sites = PierSites(profiles)
    beams = Batch()
    monorail_beams(beams, layout, ground, sites)
    finish(beams)
    for i, (name, en, x, y) in enumerate(layout.stations):
        if name == "李子坝":
            # Its platforms and portals are part of the residential building mesh.
            for k, track in enumerate(layout.tracks):
                for shift in (-42., 42.):
                    s = track.stops[i][1] + shift
                    u = 3.65 if k else -3.65
                    at = track.point(s, u, 3.72)[0]
                    tangent = track.point(s+1., u, 3.72)[0] - at
                    signs.append({"name":name, "en":en, "at":at.round(3).tolist(),
                                  "dir":tangent[:2].round(4).tolist(), "direction":"较场口" if k else "鱼洞"})
            continue
        platform = Batch()
        station(platform, layout, ground, i, signs, sites)
        finish(platform)
    for crossing in range(len(six[0].visible)):
        bridge = Batch()
        for t in six:
            a, c = t.visible[crossing]
            along = grid(a, c)
            for gauge in (-0.7175, 0.7175):
                slab(bridge, t, along, gauge - 0.038, gauge + 0.038, -0.105, 0.105, (0.59, 0.60, 0.57))
            for s in np.arange(a + 0.5, c - 0.3, 1.05):
                slab(bridge, t, [s - 0.12, s + 0.12], -1.07, 1.07, -0.18, 0.075, (0.49, 0.47, 0.43))
        finish(bridge)
    routes = []
    for t in layout.tracks:
        route = t.serial()
        route["covered"] = [route["visible"][0][1], route["visible"][1][0]]
        routes.append(route)
    return {
        "meshes": meshes,
        "westernEdge": layout.west,
        "signs": signs,
        "lines": [{"id": "2", "tracks": routes}, {"id": "6", "tracks": [t.serial() for t in six]}],
    }
