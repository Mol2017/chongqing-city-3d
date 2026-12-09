"""Dongshuimen's Yuzhong approach, the switchback park and Xiaoshizi Exit 8."""

import json
from functools import lru_cache

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from . import sdk, theatre
from .chaotianmen import strip, xyz
from .ground import DATA
from .road_graph import frame, stations, unit
from .skills.hongya_frontage import graded_rim

ESCALATOR, LOWER, STAIR, LANDING, RAMP, UPPER = range(1017167835, 1017167841)
WALKS = {ESCALATOR, LOWER, STAIR, LANDING, RAMP, UPPER}
TREAD, STONE, STEEL, RED = "#b6aa98", "#968b7b", "#a4adaf", "#99524b"


@lru_cache(maxsize=1)
def survey():
    return json.loads((DATA / "dongshuimen_head.json").read_text())


class Walk:
    """A graded, rounded walking surface tied to the mapped paths at their junctions."""

    def __init__(self, p, anchors, half, junctions):
        self.half = half
        self.length = p.along[-1]
        corners = np.unique(np.r_[p.along, list(anchors)])
        samples = np.linspace(0, self.length, int(self.length / 0.85) + 2)
        samples = samples[np.min(abs(samples[:, None] - corners), axis=1) > 0.012]
        self.s = np.sort(np.r_[corners, samples])
        self.line = LineString(p.xy)
        self.xy, self.edges = self.rounded_edges(p, junctions)
        self.z = np.interp(self.s, *np.asarray(sorted(anchors.items())).T)
        self.right = frame(self.xy)

    def rounded_edges(self, p, junctions):
        # Round the mapped corners while keeping the centreline on its junctions.
        s = np.linspace(0, self.length, int(np.ceil(self.length / 0.15)) + 1)
        step = s[1]
        raw = np.column_stack([np.interp(s, p.along, c) for c in p.xy.T])
        margin = int(np.ceil(4 * 0.48 / step))
        pad = np.arange(margin, 0, -1)[:, None]
        ext = np.vstack([raw[0] + pad * (raw[0] - raw[1]), raw, raw[-1] + pad[::-1] * (raw[-1] - raw[-2])])
        xy = gaussian_filter1d(ext, 0.48 / step, axis=0)[margin:-margin].copy()
        for at in junctions:
            drift = np.array([np.interp(at, s, c) for c in (raw - xy).T])
            xy += np.maximum(0, 1 - abs(s - at) / 1.8)[:, None] * drift
        right = frame(xy)
        # The inside rail on a tight U-turn must stay on its own side of the next run.
        # A normal meets the equidistant bisector at |delta|²/(2 dot(delta,normal)).
        pairs = cKDTree(xy).query_pairs(2.2 * self.half, output_type="ndarray")
        a, b = pairs[(pairs[:, 1] - pairs[:, 0]) * step > 0.42].T
        src, adjacent = np.r_[a, b], np.r_[b, a]
        delta = xy[adjacent] - xy[src]
        facing = np.sum(delta * right[src], axis=1)
        clearance = np.sum(delta**2, axis=1) / (2 * np.maximum(abs(facing), 1.0e-12))

        def sample(q):
            return np.column_stack([np.interp(self.s, s, c) for c in q.T])

        edges = {}
        for side in (-1, 1):
            towards = side * facing > 0
            width = np.full(len(xy), self.half)
            np.minimum.at(width, src[towards], 0.86 * clearance[towards])
            width = np.minimum.reduce([np.r_[width[0], width[:-1]], width, np.r_[width[1:], width[-1]]])
            edges[side] = sample(xy + side * right * width[:, None])
        return sample(xy), edges

    def edge(self, s, side):
        xy = np.column_stack([np.interp(s, self.s, col) for col in self.edges[side].T])
        return xyz(xy, np.interp(s, self.s, self.z))

    def at(self, s, side=0, up=0):
        s = np.atleast_1d(s)
        xy = np.column_stack([np.interp(s, self.s, col) for col in self.xy.T])
        n = unit(np.column_stack([np.interp(s, self.s, col) for col in self.right.T]))
        return xyz(xy + n * side, np.interp(s, self.s, self.z) + up)


def walks(network):
    profiles = {p.way["id"]: p for p in network.profiles if p.way["id"] in WALKS}
    endpoints = {node for p in profiles.values() for node, k in p.refs if k in (0, len(p.xy) - 1)}
    paths, joined = {}, {}
    for key in (RAMP, ESCALATOR, LOWER, UPPER, STAIR, LANDING):
        p = profiles[key]
        length = p.along[-1]
        anchors = {0.0: p.z[0], length: p.z[-1]}
        for node, k in p.refs:
            if node in joined:
                anchors[p.along[k]] = joined[node]
        if key == ESCALATOR:
            # The covered flights have level transfer landings at both side entrances.
            for node, k in p.refs:
                if node in endpoints and 6.0 < p.along[k] < length - 6.0:
                    s = p.along[k]
                    z = p.z[0] + (p.z[-1] - p.z[0]) * s / length
                    anchors[s - 1.35] = anchors[s + 1.35] = z
        fixed = [p.along[k] for node, k in p.refs if node in endpoints]
        path = Walk(p, anchors, 1.13 if key == RAMP else 1.20, fixed)
        paths[key] = path
        for node, k in p.refs:
            joined[node] = np.interp(p.along[k], path.s, path.z)
    return paths


def ground_patch(paths, original):
    """Meet the graded terrain along the boundary and bench the planted slope below each walk."""
    park = Polygon(survey()["park"])
    corridors = unary_union([w.line.buffer(w.half + 2.8) for w in paths.values()])
    domain = park.buffer(0.45).union(corridors).buffer(10).buffer(-10)
    seeds = np.vstack([xyz(w.xy, w.z) for w in paths.values()])
    tree = cKDTree(seeds[:, :2])

    def soil(q):
        q = np.atleast_2d(q)
        base = original(q)
        d, i = tree.query(q, k=5)
        weights = 1 / (0.35 + d) ** 2
        deck = (seeds[i, 2] * weights).sum(axis=1) / weights.sum(axis=1)
        target = deck - 0.81 - 0.055 * np.minimum(d[:, 0], 8)
        margin = shapely.distance(shapely.points(q), domain.boundary)
        blend = np.clip(margin / 2.5, 0, 1)
        return base + blend * (target - base)

    return domain, soil


def planted_surface(terrain, domain, soil):
    mesh = theatre.paved(domain, soil, 1.4)
    mesh.merge_vertices(digits_vertex=4)
    pts = mesh.vertices[:, :2]
    v, _, c, g = terrain
    lo, hi = pts.min(axis=0) - 42, pts.max(axis=0) + 42
    local = np.all((v[:, :2] >= lo) & (v[:, :2] <= hi), axis=1)
    d, i = cKDTree(v[local, :2]).query(pts, k=4)
    weights = 1 / np.maximum(d, 0.01) ** 2
    weights /= weights.sum(axis=1)[:, None]
    existing = np.sum(c[local][i] * weights[:, :, None], axis=1)
    ambient = np.sum(g[local][i] * weights, axis=1)
    # Fade the outer planting into the actual urban slope colour at its cut edge.
    fade = np.clip(shapely.distance(shapely.points(pts), domain.boundary) / 5.0, 0, 1)
    fleck = 0.025 * np.sin(pts[:, 0] * 0.53 + pts[:, 1] * 0.17) * np.cos(pts[:, 1] * 0.41)
    green = np.array([0.39, 0.44, 0.30]) + fleck[:, None]
    colors = existing * (1 - fade[:, None]) + green * fade[:, None]
    return mesh.vertices, mesh.faces, colors, ambient * (1 - fade) + 0.025 * fade


def railing_runs(s, side, openings):
    mid = (s[1:] + s[:-1]) * 0.5
    keep = np.ones(len(mid), bool)
    for at, facing in openings:
        if side == facing:
            keep &= abs(mid - at) > 1.65
    limits = np.flatnonzero(np.diff(np.r_[False, keep, False]))
    return [slice(a, b + 1) for a, b in zip(limits[::2], limits[1::2])]


def handrail(rim, normal, height, radius, sides):
    """A single rail around each bend, sharing the cross-section between adjacent spans."""
    angle = np.arange(sides) * (2 * np.pi / sides)
    rings = rim[:, None, :] + radius * np.cos(angle)[None, :, None] * xyz(normal, 0)[:, None, :]
    rings[:, :, 2] += height + radius * np.sin(angle)
    seams = np.arange((len(rim) - 1) * sides).reshape(-1, sides)
    across = np.roll(seams, -1, axis=1)
    wall = np.stack([seams, seams + sides, across + sides, seams, across + sides, across], axis=-1)
    cap = np.column_stack([np.zeros(sides - 2, int), np.arange(1, sides - 1), np.arange(2, sides)])
    faces = np.vstack([wall.reshape(-1, 3), cap, (cap + (len(rim) - 1) * sides)[:, ::-1]])
    return sdk.mesh_from(rings.reshape(-1, 3), faces)


def deck(site, glass, lights, walk, soil, key, openings):
    z, n = walk.z, walk.right
    left, right = walk.edges[-1], walk.edges[1]
    if key in (STAIR, ESCALATOR):
        # Individual tread tops and risers stay horizontal through each flight.
        count = max(2, int(np.ceil(walk.length / 0.40)))
        s = np.linspace(0, walk.length, count + 1)
        a, b = walk.edge(s, 1), walk.edge(s, -1)
        for i in range(count):
            zz = a[i, 2]
            q = np.array([a[i], a[i + 1], b[i], b[i + 1]])
            q[:, 2] = zz
            site.add(
                "#aebcbd" if key == ESCALATOR else TREAD,
                strip(q[:2], q[2:]),
                0.28 if key == ESCALATOR else "pavement",
            )
            site.add(STONE, strip(q[[1, 3]], np.array([a[i + 1], b[i + 1]])))
    else:
        site.add(TREAD, strip(xyz(right, z), xyz(left, z)), "pavement")

    for sign, edge in ((-1, left), (1, right)):
        base = xyz(edge, z)
        bottom = np.minimum(z - 0.32, soil(edge) - 0.12)
        site.add(STONE, strip(base, xyz(edge, bottom)))
        if key == LOWER:
            continue
        # Open the balustrade where a side landing or another path joins.
        for idx in railing_runs(walk.s, sign, openings):
            rim = base[idx]
            site.add(STEEL, handrail(rim, n[idx], 0.16, 0.076, 6))
            site.add(RED if key == RAMP else STEEL, handrail(rim, n[idx], 1.12, 0.084, 8))
            glass.append(strip(rim + [0, 0, 0.19], rim + [0, 0, 1.07]))
            start, end = walk.s[idx][[0, -1]]
            for p in walk.edge(np.linspace(start, end, max(2, int((end - start) / 2.7) + 1)), sign):
                site.add(STEEL, sdk.cylinder(0.058, 1.10, 6, p))
            if key == RAMP:
                # The rail lens and its faint pavement reflection share a light colour.
                lights.append((handrail(rim, n[idx], 0.98, 0.104, 7), (0.94,) * 3, 0))
                inside = -sign * n[idx]
                lights.append(
                    (strip(rim + xyz(inside * 0.10, 0.025), rim + xyz(inside * 0.35, 0.025)), (0.40,) * 3, 0)
                )


def entrances(paths):
    joins = {i: [] for i in paths}
    for key, w in paths.items():
        for k, adjacent in ((0, 1), (-1, -2)):
            q = Point(w.xy[k])
            for other_key, other in paths.items():
                if other is w or other.line.distance(q) > 0.22:
                    continue
                s = other.line.project(q)
                if 1.6 < s < other.length - 1.6:
                    axis = other.at(s, 1)[0, :2] - other.at(s)[0, :2]
                    side = 1 if np.dot(w.xy[adjacent] - w.xy[k], axis) >= 0 else -1
                    joins[other_key].append((s, side))
    return joins


def canopy(site, glass, walk, openings):
    """Arched glazing over the three flights, following their changes of grade."""
    w = 2.02
    arc = np.linspace(0, np.pi, 11)
    offsets, heights = w * np.cos(arc), 2.32 + 1.46 * np.sin(arc)
    s = np.linspace(0, walk.length, int(walk.length / 1.1) + 2)
    skins = [walk.at(s, v, z) for v, z in zip(offsets, heights)]
    glass.extend(strip(a, b) for a, b in zip(skins, skins[1:]))
    for station in np.linspace(0, walk.length, round(walk.length / 2.9) + 1):
        rib = np.array([walk.at(station, v, z)[0] for v, z in zip(offsets, heights)])
        site.add(STEEL, sdk.tube(rib, 0.095, 7))
        for side in (-w, w):
            if any(facing == np.sign(side) and abs(station - at) < 1.65 for at, facing in openings):
                continue
            foot = walk.at(station, side)[0]
            site.add(STEEL, sdk.cylinder(0.082, 2.34, 7, foot))
    for v, z in zip(offsets[::2], heights[::2]):
        site.add("#88979c", sdk.tube(walk.at(s, v, z), 0.052, 6))
    # Cool-white battens run inside the vault, with a break at each transfer landing.
    for lo, hi in zip(
        [0.0, *sorted(v for v, side in openings)], [*sorted(v for v, side in openings), walk.length]
    ):
        axis = np.linspace(lo + 0.45, hi - 0.45, max(2, round((hi - lo) / 2)))
        for v in (-1.14, 1.14):
            site.add("#bbcfd7", strip(walk.at(axis, v - 0.09, 3.24), walk.at(axis, v + 0.09, 3.24)), 0.82)
    for side in (-1, 1):
        p = walk.at(s, side * (w - 0.10), 2.28)
        site.add("#dae5dd", sdk.tube(p, 0.075, 6), 0.73)
        for idx in railing_runs(s, side, openings):
            span = s[idx]
            glass.append(strip(walk.at(span, side * w, 0.48), walk.at(span, side * w, 2.32)))
            site.add("#61716c", strip(walk.at(span, side * w, -0.45), walk.at(span, side * w, 0.15)))


def plants(site, paths, soil, obstacles):
    park = Polygon(survey()["park"])
    beds = park.buffer(-0.65).difference(
        unary_union([w.line.buffer(w.half + (1.55 if i == ESCALATOR else 0.60)) for i, w in paths.items()])
    )
    # Keep the long switchbacks legible from above. Larger trees stand at the outer margins.
    rng = np.random.default_rng(1017167834)
    placed = []
    for x in np.arange(park.bounds[0], park.bounds[2], 3.75):
        for y in np.arange(park.bounds[1], park.bounds[3], 3.75):
            q = np.array([x, y]) + rng.uniform(-1.3, 1.3, 2)
            pt = Point(q)
            if not beds.covers(pt) or len(obstacles.query(pt.buffer(1.3), predicate="intersects")):
                continue
            z = soil(q)[0]
            if beds.boundary.distance(pt) > 1.05 and all(np.linalg.norm(q - v) > 7.8 for v in placed):
                site.tree(q, z, 1.65 + rng.random() * 0.65, len(placed) % 3)
                placed.append(q)
            else:
                site.planting(q, z, 0.76 + 0.32 * rng.random())
    for k in range(0, len(paths[RAMP].xy), 22):
        q = paths[RAMP].xy[k]
        site.lights.append((*q, paths[RAMP].z[k] + 0.38, 4.1))
    site.stats["park_area_m2"] = round(park.area)


def station(site, original, back):
    """Sunken Exit 8, its upper terrace and the adjacent outdoor stair on Shaanxi Road."""
    origin = np.asarray(survey()["station_xy"])
    front = unit(np.array([0.89, -0.45]))
    along = np.array([-front[1], front[0]])

    def q(x, v):
        return origin + x * along + v * front

    def rect(x0, x1, v0, v1):
        return Polygon([q(x0, v0), q(x1, v0), q(x1, v1), q(x0, v1)])

    def block(color, x, v, zz, length, depth, height, glow=0):
        site.add(color, theatre.oriented_box((length, depth, height), q(x, v), zz, along), glow)

    # The entrance apron meets the nearest solved road edge at the same elevation.
    boundary = LineString(back[:, :2])
    curb_s = stations(back[:, :2])

    def curb_height(points):
        return np.interp(shapely.line_locate_point(boundary, points), curb_s, back[:, 2])

    landing = min(original([q(0, 6.8)])[0], curb_height(Point(origin)) + 1.3)
    lower, upper = landing - 2.35, landing + 2.70
    well = rect(-3.25, 5.8, -4.5, 7.0)
    inland = Polygon(np.vstack([back[:, :2], back[::-1, :2] - 45 * front]))
    apron = rect(-3.25, 5.8, 7.0, 45.0).intersection(inland)

    def apron_height(xy):
        xy = np.atleast_2d(xy)
        points = shapely.points(xy)
        d = np.maximum((xy - origin) @ front - 7.0, 0)
        u = d / np.maximum(d + shapely.distance(points, boundary), 1e-8)
        return landing * (1 - u) + curb_height(points) * u

    site.add("#aa9b86", theatre.paved(apron, apron_height, 1.1), "pavement")
    for x0, x1, zz in ((-3.25, 1.6, lower), (1.6, 5.8, upper)):
        block(TREAD, (x0 + x1) / 2, -0.85, zz - 0.10, x1 - x0, 1.7, 0.20)
        edges = np.linspace(0, 7, 17)
        for a, b in zip(edges, edges[1:]):
            za = zz + (landing - zz) * a / 7
            zb = zz + (landing - zz) * b / 7
            block(TREAD, (x0 + x1) / 2, (a + b) / 2, za - 0.06, x1 - x0, b - a, 0.12)
            site.add(STONE, strip(xyz([q(x0, b), q(x1, b)], za), xyz([q(x0, b), q(x1, b)], zb)))
            block("#898a81", (x0 + x1) / 2, a + 0.065, za + 0.006, x1 - x0 - 0.08, 0.045, 0.012)
    rail = xyz([q(-0.78, v) for v in (0.0, 7.0)], [lower + 0.89, landing + 0.89])
    site.add(STEEL, sdk.tube(rail, 0.052, 8))
    for v in np.linspace(0, 7, 6):
        site.add(STEEL, sdk.cylinder(0.046, 0.89, 8, (*q(-0.78, v), lower + (landing - lower) * v / 7)))
    for x, t in ((-3.28, lower), (1.6, upper), (5.69, upper)):
        v = np.linspace(0, 7, 17)
        qxy = np.array([q(x, d) for d in v])
        zt = t + (landing - t) * v / 7
        site.add("#a59986", strip(xyz(qxy, zt + 0.54), xyz(qxy, np.minimum(zt, lower) - 0.12)))
        site.add(STEEL, sdk.tube(xyz(qxy, zt + 0.98), 0.065, 7))
        for i in (0, 4, 8, 12, 16):
            site.add(STEEL, sdk.cylinder(0.06, 0.99, 6, (*qxy[i], zt[i])))
    for x in (-3.12, 1.43):
        block("#9d998c", x, -0.85, lower + 1.28, 0.24, 1.75, 2.56)
    block("#292e2c", -0.82, -1.65, lower + 1.22, 4.5, 0.14, 2.44)
    block("#c1b8a4", -0.82, -0.75, lower + 2.76, 4.9, 1.9, 0.67)
    # The stairwell sits under the occupied terrace, with a parapet above the sign.
    block("#948b7e", 1.275, -2.28, upper - 0.21, 9.05, 4.44, 0.42)
    block("#a49d8f", -0.82, -0.13, (upper + lower + 3.03) / 2, 4.86, 0.30, upper - lower - 3.03)
    block("#a19a8e", -0.82, -0.16, upper + 0.43, 4.86, 0.28, 0.86)
    for x in (-3.16, -1.94, -0.72, 0.5, 1.56):
        block("#c0b9a8", x, -0.12, upper + 0.46, 0.16, 0.36, 0.94)
    for x in (-3.25, 5.80):
        block("#a29a8d", x, -2.26, (upper + lower) / 2, 0.16, 4.50, upper - lower)
    for h in (2.08, 2.20, 2.32):
        block("#78817f", -0.82, -0.04, lower + h, 4.27, 0.12, 0.055)
    zsign = lower + 2.77
    site.signs.append(
        dict(
            station=True,
            xy=q(-0.82, 0.225).tolist(),
            z=zsign,
            front=front.tolist(),
            name="小什字",
            en="Xiaoshizi",
            exit="8",
        )
    )
    # Above the stair a small outdoor seating terrace overlooks the street.
    centre = q(-1.16, -2.68)
    site.add("#5e6259", sdk.cylinder(0.045, 2.2, 8, (*centre, upper)))
    site.add("#a34f42", sdk.cone(1.16, 0.38, 8, (*centre, upper + 2.13)))
    mast = q(1.63, 7.35)
    mz = apron_height([mast])[0]
    site.add(STEEL, sdk.cylinder(0.10, 3.8, 10, (*mast, mz)))
    ring = np.linspace(0, 2 * np.pi, 33)
    site.add(
        STEEL,
        sdk.tube(xyz(mast + np.cos(ring)[:, None] * along * 0.68, mz + 3.65 + 0.68 * np.sin(ring)), 0.065, 7),
    )
    block("#307961", 1.63, 7.35, mz + 3.65, 1.65, 0.23, 0.47, 0.32)
    site.signs.append(
        dict(
            stationMark=True, xy=q(1.63, 7.48).tolist(), z=mz + 3.65, front=front.tolist(), name="CRT", en=""
        )
    )
    for u in (-2.4, 0.7):
        p = q(u, 0.15)
        site.lights.append((*p, lower + 2.38, 5.5))
    return well.union(apron)


def bridgehead_pavement(site, road, original):
    # Pavement along the west side of Shaanxi Road, including the path to the station entrance.
    s = road.along[(road.xy[:, 1] > 142) & (road.xy[:, 1] < 230)]
    xy = np.column_stack([np.interp(s, road.along, v) for v in road.xy.T])
    station = np.asarray(survey()["station_xy"])
    nearest = np.argmin(np.linalg.norm(xy - station, axis=1))
    n = road.right[np.searchsorted(road.along, s)]
    sign = np.sign((station - xy[nearest]) @ n[nearest])
    z = np.interp(s, road.along, road.z) + 0.155
    edge = xy + sign * (road.width / 2 + 0.02) * n
    back = edge + sign * 2.65 * n
    site.add("#b0a38c", strip(xyz(edge, z), xyz(back, z)), "pavement")
    for line in (edge, back):
        site.add(STONE, strip(xyz(line, z), xyz(line, np.minimum(z - 0.20, original(line) - 0.15))))
    for k in range(1, len(s) - 1, 3):
        if abs(xy[k, 1] - station[1]) < 10:
            continue
        q = (edge[k] + 2 * back[k]) / 3
        site.add("#827869", theatre.oriented_box((1.0, 0.95, 0.12), q, z[k] + 0.06, n[k]))
        site.tree(q, z[k] + 0.12, 1.55, k % 3)
    return Polygon(np.vstack([edge, back[::-1]])), xyz(back, z)


def build(g, terrain, network, obstacles):
    paths = walks(network)
    ground = graded_rim(g, terrain, [225, 42, 411, 245])
    domain, soil = ground_patch(paths, ground)
    site = theatre.Site(g)
    glass = []
    lights = []
    gaps = entrances(paths)
    for key, w in paths.items():
        deck(site, glass, lights, w, soil, key, gaps[key])
    roof = []
    canopy(site, roof, paths[ESCALATOR], gaps[ESCALATOR])
    plants(site, paths, soil, obstacles)
    road = next(p for p in network.profiles if p.way["id"] == 832123487)
    pavement, back = bridgehead_pavement(site, road, ground)
    well = station(site, ground, back)
    upper = paths[UPPER]
    pt = upper.at(upper.length * 0.20, -2.05)[0]
    site.sign(
        pt[:2],
        soil(pt[:2])[0],
        upper.right[len(upper.right) // 5],
        "东水门景观步道",
        "Dongshuimen Scenic Walk",
    )
    for s in (upper.length * 0.12, upper.length * 0.53, upper.length * 0.82):
        p = upper.at(s, -1.55)[0]
        site.lamp(p[:2], p[2], (0, 1), low=True)
    site.stats["switchback_m"] = round(paths[RAMP].length)
    site.stats["rise_m"] = round(float(np.ptp(paths[RAMP].z)), 1)
    site.stats["covered_escalator_m"] = round(paths[ESCALATOR].length)
    parts, stats, _, signs, _ = site.finish()
    layers = {
        "grounds": parts,
        "glass": [(sdk.merge(glass), (0.66, 0.81, 0.83), 0), (sdk.merge(roof), (0.70, 0.84, 0.87), 1.0)],
        "rails": lights,
    }
    return layers, stats, signs, [domain, well, pavement], planted_surface(terrain, domain, soil)
