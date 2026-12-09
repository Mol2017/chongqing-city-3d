"""The Grand Theatre forecourt, Baoding Gate approaches and Jiangbeizui riverside park.

OSM gives the pedestrian areas and paths. Surface levels are reconstructed in the
city's terrain datum. Street furniture and planting are deterministic illustrations.
"""

import json
import math
from collections import defaultdict
from itertools import pairwise

import numpy as np
import shapely
import trimesh
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from . import sdk
from .chaotianmen import strip, xyz
from .ground import CELL, DATA, ROOT

WINDOW = box(-407, 997, 117, 1445)
OVERLOOK, CYCLE, GATE_STEPS, RIVER_STEPS = 964676427, 809715464, 1416968864, 1416968863
DOCK_APPROACH, GANGWAY = 923516024, 1499726164
STAIRS = {GATE_STEPS, RIVER_STEPS, 1291766653, 1291766649, 1416968866, 1416968884}
WALKS = {
    1291766644: 3.3,
    1291766648: 2.6,
    1291766651: 2.15,
    1291766652: 2.2,
    1291766654: 2.2,
    1416968886: 2.1,
    1430301266: 2.3,
}
# The narrow way down the middle of the polygon is already part of its paved surface.
REPLACED = {*WALKS, *STAIRS, OVERLOOK, CYCLE, DOCK_APPROACH, GANGWAY, 1416968862}
PAVING, BAND, EDGE, WALL = "#bbb6aa", "#a09c90", "#c3bcae", "#9b9588"
SANDSTONE, TREAD, SEAT = "#a18f73", "#bcb19c", "#997951"
METAL, BRONZE, LENS = "#535e5a", "#71634e", "#ffe3b4"
SOIL = "#615b47"


def site_polygons():
    data = json.loads((DATA / "theatre_grounds.json").read_text())["features"]
    return {k: Polygon(s["outer"], s["inners"]) for k, s in data.items()}


def spec(bid):
    return json.loads((ROOT / "buildings" / bid / "spec.json").read_text())


def footprint(s):
    return Polygon(np.asarray(s["site"]["footprint"]["outer"]) + s["site"]["origin"])


def ground_height(g, xy):
    """Height on the same triangular faces the viewer draws, including steep banks."""
    xy = np.atleast_2d(xy)
    cell = g.gx[1] - g.gx[0]
    c = np.clip((xy[:, 0] - g.gx[0]) / cell, 0, len(g.gx) - 1.001)
    r = np.clip((xy[:, 1] - g.gy[0]) / cell, 0, len(g.gy) - 1.001)
    j, i = c.astype(int), r.astype(int)
    u, v = c - j, r - i
    sw, ne = g.Z[i, j], g.Z[i + 1, j + 1]
    return np.where(
        u >= v, (1 - u) * sw + (u - v) * g.Z[i, j + 1] + v * ne, (1 - v) * sw + (v - u) * g.Z[i + 1, j] + u * ne
    )


def sample(line, spacing):
    stations = np.linspace(0, line.length, max(2, int(np.ceil(line.length / spacing)) + 1))
    xy = shapely.get_coordinates(shapely.line_interpolate_point(line, stations))
    delta = np.gradient(xy, axis=0)
    delta /= np.maximum(np.linalg.norm(delta, axis=1, keepdims=True), 0.0001)
    return xy, np.column_stack([-delta[:, 1], delta[:, 0]]), stations


def linear_parts(shape):
    return [p for p in shapely.get_parts(shape) if p.geom_type == "LineString" and p.length > 0.2]


def paved(shape, height, spacing=6):
    """Mesh clipped grid cells so light spill follows the fixtures inside large paving areas."""
    lo_x, lo_y, hi_x, hi_y = shape.bounds
    x, y = np.meshgrid(np.arange(lo_x, hi_x, spacing), np.arange(lo_y, hi_y, spacing))
    cells = shapely.box(x.ravel(), y.ravel(), x.ravel() + spacing, y.ravel() + spacing)
    vs, fs, offset = [], [], 0
    for cell in shapely.intersection(cells, shape):
        for p in sdk._as_polys(cell):
            if p.area < 0.02:
                continue
            pts = np.asarray(p.exterior.coords)[:-1]
            if len(pts) == 4 and abs(p.area - spacing**2) < 0.0001:
                faces = np.array([[0, 1, 2], [0, 2, 3]])
            else:
                pts, faces = trimesh.creation.triangulate_polygon(p, engine="earcut")
            if not len(faces):
                continue
            # All faces upward, including clipped cells with clockwise OSM exteriors.
            v, w = pts[faces[:, 1]] - pts[faces[:, 0]], pts[faces[:, 2]] - pts[faces[:, 0]]
            flip = v[:, 0] * w[:, 1] < v[:, 1] * w[:, 0]
            faces[flip] = faces[flip, ::-1]
            fs.append(faces + offset)
            vs.append(pts)
            offset += len(pts)
    xy = np.vstack(vs)
    return sdk.mesh_from(xyz(xy, height(xy)), np.vstack(fs))


def grade(g, poly, ceiling, margin, fade):
    X, Y = np.meshgrid(g.gx, g.gy)
    x0, y0, x1, y1 = poly.bounds
    pad = margin + fade
    mask = (X >= x0 - pad) & (X <= x1 + pad) & (Y >= y0 - pad) & (Y <= y1 + pad) & (g.Z > g.level + 1)
    xy = np.column_stack((X[mask], Y[mask]))
    d = shapely.distance(shapely.points(xy), poly)
    blend = np.clip((pad - d) / fade, 0, 1)
    g.Z[mask] += blend * np.minimum(0, ceiling(xy) - g.Z[mask])


def oriented_box(size, xy, z, direction):
    angle = math.degrees(math.atan2(direction[1], direction[0]))
    return sdk.translate(sdk.rotate_z(sdk.box(*size), angle), *xy, z)


def support_bank(g, shape, surface, reveal, slope, reach):
    """Place an earth shoulder under a high terrace, keeping the rough DEM away from its lip."""
    X, Y = np.meshgrid(g.gx, g.gy)
    x0, y0, x1, y1 = shape.bounds
    mask = (X > x0 - reach) & (X < x1 + reach) & (Y > y0 - reach) & (Y < y1 + reach) & (g.Z > g.level + 1)
    xy = np.column_stack((X[mask], Y[mask]))
    points = shapely.points(xy)
    distances = shapely.distance(points, shape)
    contacts = shapely.get_coordinates(shapely.get_point(shapely.shortest_line(shape, points), 0))
    target = surface(contacts) - reveal - distances * slope
    taper = np.clip((reach - distances) / 10, 0, 1)
    g.Z[mask] += taper * np.maximum(0, target - g.Z[mask])


class Site:
    def __init__(self, g, river_lamps=None, default_glow=0):
        self.g = g
        self.default_glow = default_glow
        self.river_lamps = river_lamps
        self.groups = defaultdict(list)
        self.lights = []
        self.signs = []
        self.building_lights = defaultdict(list)
        self.stats = defaultdict(int)
        self.rng = np.random.default_rng(12969832)

    def add(self, color, mesh, glow=None):
        self.groups[color, self.default_glow if glow is None else glow].append(mesh)

    def lamp(self, xy, z, side, low=False):
        side = np.asarray(side)
        xy = np.asarray(xy)
        if low:
            self.add(BRONZE, sdk.box(0.22, 0.22, 0.86, (*xy, z + 0.43)))
            self.add(LENS, sdk.box(0.25, 0.25, 0.18, (*xy, z + 0.76)), 0.8)
        else:
            h = 4.55
            self.add(METAL, sdk.cylinder(0.085, h, 8, (*xy, z)))
            tip = xy + side * 0.69
            self.add(METAL, sdk.beam((*xy, z + h - 0.20), (*tip, z + h), 0.12, 0.14))
            self.add(METAL, oriented_box((0.52, 0.22, 0.10), tip, z + h, side))
            self.add(LENS, oriented_box((0.44, 0.18, 0.05), tip, z + h - 0.07, side), 0.8)
        if self.river_lamps is not None:
            self.river_lamps.append((*xy, z + .76, "low") if low else (*tip, z + h - .07, "walk"))
        self.lights.append((float(xy[0]), float(xy[1]), z, 4.8 if low else 10.0))

    def bench(self, xy, z, axis):
        axis = np.asarray(axis)
        n = np.array([-axis[1], axis[0]])
        for d in (-1, 1):
            self.add(WALL, oriented_box((0.40, 0.62, 0.40), xy + d * 0.93 * axis, z + 0.2, axis))
        for d in (-1, 0, 1):
            self.add(SEAT, oriented_box((2.8, 0.17, 0.11), xy + d * 0.20 * n, z + 0.46, axis))
        self.stats["benches"] += 1

    def rail(self, xy, z, h=1.06):
        """A continuous steel guard across variable grades, with posts at the supplied samples."""
        if len(xy) < 2:
            return
        coords = xyz(xy, z)
        for p in coords:
            self.add(METAL, sdk.cylinder(0.049, h, 8, p))
        for dz, r in ((h, 0.052), (0.54, 0.028), (0.26, 0.024)):
            self.add(METAL, sdk.tube(coords + [0, 0, dz], r, 6))

    def sign(self, xy, z, front, text, en):
        normal = np.array(front, dtype=float)
        normal /= np.linalg.norm(normal)
        axis = np.array([-normal[1], normal[0]])
        self.add(WALL, oriented_box((1.85, 0.62, 0.17), xy, z + 0.085, axis))
        self.add(METAL, oriented_box((1.55, 0.22, 2.52), xy, z + 1.40, axis))
        self.add(BRONZE, oriented_box((1.59, 0.25, 0.085), xy, z + 2.67, axis))
        centre = np.asarray(xy) + normal * 0.119
        self.signs.append(
            {
                "xy": centre.round(3).tolist(),
                "z": round(z + 1.70, 3),
                "front": normal.round(5).tolist(),
                "name": text,
                "en": en,
            }
        )

    def planting(self, xy, z, radius, taller=False):
        """Loose evergreen and grass clumps on planted slopes without a raised planter box."""
        rng = self.rng
        shades = ("#526d48", "#667b51", "#76865b", "#667753")
        for k in range(4 if taller else 3):
            d = rng.uniform(-0.46, 0.46, 2) * radius
            h = radius * rng.uniform(0.38, 0.7) * (1.15 if taller else 0.74)
            bush = sdk.sphere(1, subdivisions=1)
            bush.vertices *= rng.uniform(0.78, 1.16, (len(bush.vertices), 1))
            bush = sdk.scale(bush, radius * rng.uniform(0.45, 0.83), radius * rng.uniform(0.55, 0.85), h)
            self.add(shades[int(rng.integers(4))], sdk.translate(bush, *(xy + d), z + h * 0.48), "leaves")
        self.stats["shrub_groups"] += 1

    def tree(self, xy, z, r, kind=0):
        rng = self.rng
        palettes = [
            ("#405f47", "#50734e", "#658456"),
            ("#4c664a", "#678153", "#778c5d"),
            ("#536652", "#647a61", "#788c73"),
        ]
        colors = palettes[kind]
        crown_z = z + r * (1.28 if kind == 2 else 1.42)
        self.add("#665b4b", sdk.cylinder(r * 0.069, crown_z - z, 7, (*xy, z - 0.07)))
        spin = rng.uniform(0, math.tau)
        # Forks support a spreading broadleaf crown. Individual leaf clusters break up the outer silhouette.
        for k in range(7):
            a = spin + 2.39996 * k
            d = np.array([math.cos(a), math.sin(a)])
            off = d * (rng.uniform(0.44, 0.66) * r if k else 0.09 * r)
            lift = r * (0.53 if k == 0 else rng.uniform(-0.27, 0.27))
            if k in (1, 3, 5):
                self.add("#70664f", sdk.beam((*xy, crown_z - r * 0.84), (*(xy + off), crown_z + lift), r * 0.085))
            base = sdk.sphere(1, subdivisions=1)
            base.vertices *= rng.uniform(0.80, 1.13, (len(base.vertices), 1))
            dims = np.array([rng.uniform(0.59, 0.81), rng.uniform(0.55, 0.76), rng.uniform(0.46, 0.67)]) * r
            anchor = np.array([*(xy + off), crown_z + lift])
            self.add(colors[(k + kind) % 3], sdk.translate(sdk.scale(base, *dims), *anchor), "leaves")
            for j in range(4):
                a1 = a + rng.uniform(-1.4, 1.4)
                fringe = (
                    anchor
                    + np.array([math.cos(a1) * dims[0], math.sin(a1) * dims[1], rng.uniform(-0.27, 0.24) * r])
                    * 0.85
                )
                twig = sdk.scale(
                    sdk.sphere(1, subdivisions=0),
                    r * 0.31,
                    r * rng.uniform(0.24, 0.36),
                    r * rng.uniform(0.20, 0.31),
                )
                self.add(colors[(k + j) % 3], sdk.translate(twig, *fringe), "leaves")
        self.stats["trees"] += 1

    def finish(self):
        fixtures = np.asarray(self.lights)
        lookup = cKDTree(fixtures[:, :2])
        parts = []
        for (color, glow), meshes in self.groups.items():
            m = sdk.merge(meshes)
            if glow in ("pavement", "leaves"):
                m.merge_vertices(digits_vertex=4)
                near, idx = lookup.query(m.vertices[:, :2], k=min(4, len(fixtures)))
                dz = np.abs(m.vertices[:, 2, None] - fixtures[idx, 2])
                values = 0.26 * np.exp(-((near / fixtures[idx, 3]) ** 2) - (dz / 2.4) ** 2)
                if glow == "leaves":
                    # Reflected path light just reaches the lower canopy.
                    values = 0.048 * np.exp(-((near / (fixtures[idx, 3] * 1.15)) ** 2) - (dz / 6.5) ** 2)
                glow = np.minimum(0.44, values.sum(axis=1))
            parts.append((m, sdk.hex_color(color), glow))
        self.stats["light_samples"] = len(fixtures)
        return parts, dict(self.stats), fixtures[:, :2].tolist(), self.signs, self.building_lights


def paving_bands(site, polygon, height, xs, ys, wide=False):
    x0, y0, x1, y1 = polygon.bounds
    for axis, stations in enumerate((xs, ys)):
        for i, t in enumerate(stations):
            p = ((t, y0 - 1), (t, y1 + 1)) if axis == 0 else ((x0 - 1, t), (x1 + 1, t))
            width = 0.24 if wide and i % 3 == 0 else 0.080
            for line in linear_parts(LineString(p).intersection(polygon)):
                xy, n, _ = sample(line, 4.5)
                z = height(xy) + 0.022
                site.add(BAND, strip(xyz(xy + n * width, z), xyz(xy - n * width, z)), "pavement")


def court_retaining(site, court, outlet, deck):
    # Stepped, planted retaining terraces follow the exposed south and east faces of the plinth.
    ring = np.array(orient(court, sign=1).exterior.coords)
    for a, b in pairwise(ring):
        segment = LineString([a, b])
        xy, n, s = sample(segment, 2.5)
        out = -n
        base = ground_height(site.g, xy + out * 4) - 0.30
        drop = np.maximum(0.08, deck - base)
        above = xyz(xy, deck + 0.025)
        for k in range(1, 5):
            side = xy + out * np.minimum(drop * 0.17, 4.4)[:, None] * (k - 1) / 4
            below = xyz(side, deck - drop * k / 4)
            site.add(WALL if k % 2 else "#978f80", strip(above, below), "pavement")
            next_xy = xy + out * np.minimum(drop * 0.17, 4.4)[:, None] * k / 4
            above = xyz(next_xy, below[:, 2])
            site.add(EDGE if k == 1 else "#778263", strip(below, above), "pavement")
        site.add(WALL, strip(above, xyz(next_xy, ground_height(site.g, next_xy) - 0.45)))
        # Match the plaza's low granite coping and guard rails only on exposed edges.
        accessible = segment.difference(outlet.buffer(2.8))
        for run in linear_parts(accessible):
            p, ns, _ = sample(run, 2.45)
            drop_here = deck - ground_height(site.g, p + out[0] * 3)
            sel = np.where(drop_here > 1.65)[0]
            for ids in np.split(sel, np.where(np.diff(sel) > 1)[0] + 1):
                if len(ids) > 1:
                    q = p[ids] - 0.36 * out[0]
                    site.rail(q, np.full(len(q), deck + 0.10))
                    site.add(
                        EDGE,
                        strip(xyz(q - 0.34 * ns[ids], deck + 0.11), xyz(q + 0.34 * ns[ids], deck + 0.11)),
                        "pavement",
                    )
        if segment.length > 15:
            for t in np.arange(7, segment.length - 2, 15):
                i = np.abs(s - t).argmin()
                if drop[i] > 2.3:
                    q = xy[i] + out[i] * 0.03
                    site.add(METAL, oriented_box((0.79, 0.13, 0.24), q, deck - 0.64, b - a))
                    site.add(LENS, oriented_box((0.62, 0.155, 0.11), q, deck - 0.68, b - a), 0.80)
                    site.lights.append((*q, deck - 0.72, 6.2))


def forecourt(site, areas, deck, building, annex, overlook):
    court = areas["forecourt"]
    paved_area = court.difference(building.buffer(-0.40)).difference(annex.buffer(-0.10))
    height = lambda xy: np.full(len(xy), deck + 0.024)
    site.add(PAVING, paved(paved_area, height), "pavement")
    site.stats["forecourt_m2"] = round(paved_area.area)
    paving_bands(site, paved_area, height, np.arange(-295, 45, 7.8), np.arange(1226, 1407, 7.8), True)
    court_retaining(site, court, overlook, deck)
    # Preserve the wide axial approach to the foyers. The perimeter carries the tree beds, seats and lights.
    for row in [((-209, 1397), (-18, 1396)), ((-277, 1287), (-220, 1378)), ((-243, 1234), (-161, 1234))]:
        path = LineString(row)
        xy, n, _ = sample(path, 12)
        axis = (xy[-1] - xy[0]) / path.length
        for i in range(1, len(xy) - 1):
            p = xy[i]
            bed = oriented_box((5.8, 2.7, 0.19), p, deck + 0.105, axis)
            if not paved_area.covers(Polygon(bed.vertices[:, :2]).convex_hull.buffer(1)):
                continue
            site.add(EDGE, bed, "pavement")
            site.add(SOIL, oriented_box((5.40, 2.32, 0.07), p, deck + 0.22, axis))
            site.tree(p, deck + 0.23, site.rng.uniform(2.4, 3.2), i % 2)
            if i % 2:
                site.bench(p + n[i] * 2.0, deck + 0.03, axis)
            else:
                site.lamp(p - n[i] * 1.90, deck + 0.05, n[i])
    for x, y, dx, dy in [(29, 1325, -1, 0), (9, 1279, -1, 0.2), (-9, 1366, -1, -0.4), (-272, 1266, 1, 0.2)]:
        if paved_area.contains(Point(x, y)):
            site.lamp(np.array([x, y]), deck + 0.04, (dx, dy))
    for x, y, sign in [(-11, 1291, 1), (-16, 1310, 1), (-277, 1304, -1)]:
        if paved_area.contains(Point(x, y)):
            site.sign(np.array([x, y]), deck + 0.025, (sign, 0), "重庆大剧院", "CHONGQING GRAND THEATRE")
    for x, y in [(-15, 1281), (-10, 1315), (-277, 1285)]:
        for dy in (-1, 1):
            p = np.array([x, y + dy * 1.5])
            if paved_area.contains(Point(p)):
                site.add(METAL, sdk.cylinder(0.13, 0.83, 10, (*p, deck + 0.02)))
                site.add(EDGE, sdk.cylinder(0.134, 0.06, 10, (*p, deck + 0.71)))


def parking_lot(site, area, height, exclusions):
    site.add("#696a65", paved(area, height, 4.5), "pavement")
    # Visible ties to the surveyed outline take precedence over nearby predicted building footprints.
    for xs, ys in [(np.arange(-230, -146, 2.7), 1205.0), (np.arange(-204, -158, 2.7), 1190.5)]:
        for i, x in enumerate(xs):
            stall = box(x - 1.34, ys - 2.55, x + 1.34, ys + 2.55)
            if not area.covers(stall) or exclusions.intersects(stall):
                continue
            for dx, dy, sz in [(-1.29, 0, (0.09, 5.1, 0.02)), (0, 2.45, (2.6, 0.10, 0.02))]:
                q = np.array([x + dx, ys + dy])
                site.add("#c1bca8", sdk.box(*sz, (*q, height(q[None])[0] + 0.035)))
            if i % 4 in (0, 3):
                p = np.array([x, ys])
                z = height(p[None])[0]
                color = ("#b8b7b0", "#707978", "#546879", "#887368")[i % 4]
                site.add("#404644", sdk.box(1.48, 3.65, 0.32, (*p, z + 0.19)))
                site.add(color, sdk.box(1.76, 4.24, 0.55, (*p, z + 0.55)))
                site.add("#596a6a", sdk.box(1.43, 2.13, 0.46, (x, ys - 0.12, z + 1.03)))
                site.add(color, sdk.box(1.36, 1.78, 0.09, (x, ys - 0.12, z + 1.26)))
    xy, _, _ = sample(area.exterior, 2)
    site.add(WALL, strip(xyz(xy, height(xy)), xyz(xy, ground_height(site.g, xy) - 0.25)))


def overlook_plaza(site, poly, elevation, gate_xy):
    site.add(TREAD, paved(poly, elevation, 3), "pavement")
    paving_bands(site, poly, elevation, np.arange(-227, -32, 4.2), np.arange(1125, 1214, 4.2))
    exterior = np.asarray(orient(poly, sign=1).exterior.coords)
    main_access = shapely.unary_union([Point(gate_xy), Point(-195.1, 1128.7), Point(-34.6, 1211.2)]).buffer(4.4)
    for a, b in pairwise(exterior):
        line = LineString([a, b])
        p, n, _ = sample(line, 2.3)
        z = elevation(p)
        # Granite lip over a sloping planted face, with its toe meeting the park on each side.
        z = elevation(p)
        out = -n
        foot = ground_height(site.g, p + out * 2.0)
        gap = np.maximum(0.30, z - foot)
        width = np.clip((gap - 0.65) * 1.05, 0.12, 5.2)
        toe = p + out * width[:, None]
        bottom = ground_height(site.g, toe) - 0.12
        lip = np.maximum(bottom - 0.05, z - 0.82)
        site.add(SANDSTONE, strip(xyz(p, z), xyz(p, lip)), "pavement")
        site.add("#687d54", strip(xyz(p, lip), xyz(toe, bottom)))
        for j in range(1, len(p) - 1, 2):
            if width[j] > 0.9 and not main_access.covers(Point(p[j])):
                q = p[j] + out[j] * width[j] * 0.56
                site.planting(q, 0.44 * lip[j] + 0.56 * bottom[j], min(1.7, width[j] * 0.59), taller=True)
        for run in linear_parts(line.difference(main_access)):
            p, n, _ = sample(run, 2.15)
            z = elevation(p)
            # Low stone edge and rail along the long, river-facing side of the terrace.
            if np.mean(n[:, 1]) > 0.42 and run.length > 7:
                site.rail(p + n * 0.28, z + 0.08, 0.96)
                site.add(EDGE, strip(xyz(p, z + 0.1), xyz(p + n * 0.56, z + 0.1)), "pavement")
                for i in range(4, len(p) - 1, 10):
                    site.lamp(p[i] + n[i] * 0.61, z[i], n[i], low=True)
    for q, axis in [
        ((-211, 1141), (0.90, 0.435)),
        ((-211, 1150), (0.90, 0.435)),
        ((-174, 1148), (0.94, 0.342)),
        ((-136, 1163), (0.94, 0.342)),
        ((-87, 1185), (0.86, 0.51)),
        ((-55, 1203), (0.86, 0.51)),
    ]:
        pt = np.array(q)
        if poly.buffer(-1.2).covers(Point(pt)):
            site.bench(pt, elevation(pt[None])[0], np.array(axis))
    q = np.array([-205.9, 1157.2])
    site.sign(q, elevation(q[None])[0], (0.39, -0.92), "保定门", "BAODING GATE")
    for q in [[-216, 1164.5], [-203, 1166]]:
        pt = np.array(q)
        site.lamp(pt, elevation(pt[None])[0], np.array([0, 1]), low=True)
    site.stats["lookout_m2"] = round(poly.area)


def path_ribbon(site, line, width, kind):
    xy, n, _ = sample(line, 1.45)
    fade = np.clip(shapely.distance(shapely.points(xy), WINDOW.boundary) / 12, 0, 1)
    regular = 2.0 if kind == 1430301266 else 2.4

    def side(offset):
        p = xy + n * (offset * (fade + (1 - fade) * regular / width))[:, None]
        heights = ground_height(site.g, p) + 0.29
        return xyz(p, fade * heights + (1 - fade) * (site.g.z(*xy.T) + 0.5))

    if kind == CYCLE:
        site.add("#986958", strip(side(-width / 2), side(0.54)), "pavement")
        site.add("#9e9e8c", strip(side(0.54), side(width / 2)), "pavement")
        site.add("#d2bba0", strip(side(0.50) + [0, 0, 0.026], side(0.58) + [0, 0, 0.026]), "pavement")
    else:
        color = "#a69d85" if kind == 1430301266 else "#adab9c"
        site.add(color, strip(side(-width / 2), side(width / 2)), "pavement")
    for sign in (-1, 1):
        edge = side(sign * width / 2)
        site.add("#8d8879", strip(edge, edge - [0, 0, 0.55]))
    if kind in (CYCLE, 1291766644):
        xy, n, _ = sample(line, 24 if kind == CYCLE else 37)
        for i in range(1, len(xy) - 1):
            p = xy[i] + n[i] * (width / 2 + 0.55)
            z = ground_height(site.g, [p])[0]
            site.lamp(p, z, -n[i], low=kind != CYCLE)
    return round(line.length, 1)


def stone_stair(site, line, width, height, portal=False, gate_station=0):
    """Closed stone treads with an intermediate landing between flights of at most 12 risers."""
    lo, hi = height[0], height[-1]
    if not portal and hi < lo:
        line = LineString(list(line.coords)[::-1])
        lo, hi = hi, lo
    run = line.length
    start = min(gate_station + 4.0, run * 0.33) if portal else 0
    count = max(1, int(np.ceil(abs(hi - lo) / 0.17)))
    flights = int(np.ceil(count / 12))
    left = run - start
    landing = min(1.3, left * 0.23 / max(flights - 1, 1))
    tread = (left - landing * (flights - 1)) / count
    ds = [0.0, start] if start > 0 else [0.0]
    zs = [lo] if start > 0 else []
    for i in range(count):
        ds.append(ds[-1] + tread)
        zs.append(lo + (hi - lo) * (i + 0.5) / count)
        if (i + 1) % 12 == 0 and i + 1 < count:
            ds.append(ds[-1] + landing)
            zs.append(zs[-1])
    ds[-1] = run
    if not portal:
        # Advance each riser to where the hillside first reaches its tread. This keeps a
        # flat landing on a bend from disappearing in the 20 m DEM between its endpoints.
        profile, normals, stations = sample(line, 0.18)
        soils = [ground_height(site.g, profile + normals * off) for off in (-width * 0.44, 0, width * 0.44)]
        envelope = np.maximum.accumulate(np.max(soils, axis=0) + 0.14)
        levels, first = np.unique(envelope, return_index=True)
        limits = np.interp(zs[:-1], levels, stations[first], left=0, right=run)
        adjusted = np.asarray(ds, dtype=float)
        adjusted[1:-1] = np.minimum(adjusted[1:-1], limits)
        minimum = min(0.22, run / len(zs) * 0.60)
        for j in range(len(adjusted) - 2, 0, -1):
            adjusted[j] = max(j * minimum, min(adjusted[j], adjusted[j + 1] - minimum))
        ds = adjusted
    xy = shapely.get_coordinates(shapely.line_interpolate_point(line, ds))
    tang = np.gradient(xy, axis=0)
    tang /= np.linalg.norm(tang, axis=1, keepdims=True)
    n = np.column_stack([-tang[:, 1], tang[:, 0]])
    w = np.full(len(ds), width)
    if portal:
        w = np.interp(ds, [0, start, start + 5, run], [2.03, 2.03, width, width])
    a, b = xy + n * w[:, None] / 2, xy - n * w[:, None] / 2
    treads, risers, edges = [], [], []
    for k, z in enumerate(zs):
        a2 = a[k : k + 2]
        b2 = b[k : k + 2]
        treads.append(strip(xyz(a2, z), xyz(b2, z)))
        next_z = zs[min(k + 1, len(zs) - 1)]
        cross = np.array([a[k + 1], b[k + 1]])
        if abs(next_z - z) > 0.005:
            risers.append(strip(xyz(cross, z), xyz(cross, next_z)))
        for q in (a2, b2):
            edges.append(strip(xyz(q, z), xyz(q, np.minimum(z - 0.24, ground_height(site.g, q) - 0.22))))
    for color, meshes in [(TREAD, treads), (SANDSTONE, risers), (WALL, edges)]:
        if meshes:
            site.add(color, sdk.merge(meshes), "pavement")
    for edge in (a, b):
        inds = np.where(np.asarray(ds) > start + 0.70)[0][:: max(1, int(2.1 / max(tread, 0.1)))]
        if len(inds) > 1:
            z = np.interp(np.asarray(ds)[inds], ds[:-1], zs)
            site.rail(edge[inds], z, 0.89)
    if portal or line.length > 40:
        for i in range(9, len(a) - 2, 21):
            if ds[i] > start + 2:
                z = zs[min(i, len(zs) - 1)]
                site.lamp(a[i] + n[i] * 0.16, z, n[i], low=True)
    site.stats["stairways"] += 1
    site.stats["risers"] += count


def floating_landing(site, outline, approach, bridge):
    """The two mapped access ways terminate on the landward side of a surveyed floating deck."""
    g = site.g
    floor = g.level + 1.68
    site.add("#47524f", sdk.extrude(outline, 1.78, g.level - 0.19))
    site.add("#978e7a", sdk.extrude(outline.buffer(-0.08), 0.10, floor - 0.10), "pavement")
    shell = orient(outline, sign=1)
    entrance = np.asarray(bridge.coords[0])
    anchor = np.asarray(bridge.coords[-1])
    opening = Point(entrance).buffer(2.2)
    for run in linear_parts(LineString(shell.exterior.coords).difference(opening)):
        p, _, _ = sample(run, 2.3)
        site.rail(p, np.full(len(p), floor), 1.07)
    p, n, _ = sample(LineString(shell.exterior.coords), 4.2)
    for j in range(1, len(p) - 1):
        if np.linalg.norm(p[j] - entrance) > 3:
            site.add("#3e4543", oriented_box((0.85, 0.42, 0.55), p[j] - n[j] * 0.14, floor - 0.76, p[j + 1] - p[j]))
    # Keep the final descent above the water as the 20 m ground grid dips below the river.
    path = np.asarray(approach.coords)
    q, n, s = sample(approach, 1.4)
    distances = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    raw = ground_height(g, q) + 0.29
    top = max(g.level + 2.32, raw[-1])
    shore = np.interp(s, distances[-2:], (ground_height(g, path[-2:])[0] + 0.29, top))
    z = np.where(s >= distances[-2], np.maximum(raw, shore), raw)
    site.add("#aca590", strip(xyz(q + n * 1.32, z), xyz(q - n * 1.32, z)), "pavement")
    for sign in (-1, 1):
        edge = q + sign * n * 1.30
        site.add(WALL, strip(xyz(edge, z), xyz(edge, z - 0.36)))
        keep = np.r_[np.arange(1, len(q) - 1, 2), len(q) - 1]
        site.rail(edge[keep], z[keep], 0.99)
    # Rail the floating footbridge with light steel triangles and narrow cross battens.
    line = LineString([anchor, entrance])
    q, n, s = sample(line, 2.60)
    z = np.linspace(top, floor, len(q))
    site.add("#8e948d", strip(xyz(q + n * 1.22, z), xyz(q - n * 1.22, z)), "pavement")
    for sign in (-1, 1):
        edge = q + sign * n * 1.22
        site.rail(edge, z, 1.10)
        site.add("#8f9691", strip(xyz(edge, z), xyz(edge, z - 0.40)))
        for j in range(len(q) - 1):
            site.add(
                METAL,
                sdk.beam(
                    (*edge[j], z[j] + (0.20 if j % 2 else 1.02)),
                    (*edge[j + 1], z[j + 1] + (1.02 if j % 2 else 0.20)),
                    0.07,
                ),
            )
    long_edges = np.diff(np.asarray(shell.exterior.coords), axis=0)
    axis = long_edges[np.linalg.norm(long_edges, axis=1).argmax()]
    axis = axis / np.linalg.norm(axis)
    side = np.array([-axis[1], axis[0]])
    centre = np.asarray(shell.centroid.coords[0])

    def at(u, v):
        return centre + axis * u + side * v

    for u in (-18, -9, 0, 9, 18):
        for v in (-2.75, 2.75):
            site.add(METAL, sdk.cylinder(0.11, 3.3, 10, (*at(u, v), floor)))
        site.add(EDGE, oriented_box((0.16, 6.8, 0.13), at(u, 0), floor + 3.26, axis))
        if u in (-9, 9):
            site.lamp(at(u, -3.65), floor, side, low=True)
            site.bench(at(u, 1.75), floor, axis)
    for sign in (-1, 1):
        ridge = np.array([at(-19, 0), at(19, 0)])
        eave = ridge + sign * side * 3.55
        site.add("#80918b", strip(xyz(ridge, floor + 3.89), xyz(eave, floor + 3.32)))
        site.add("#a8aea2", strip(xyz(eave, floor + 3.32), xyz(eave, floor + 3.13)))
    for u in (-18, 0, 18):
        q = at(u, -2.6)
        site.add(LENS, oriented_box((1.4, 0.22, 0.075), q, floor + 3.18, axis), 0.8)
        site.lights.append((*q, floor, 5.4))
    site.stats["pontoon_m2"] = round(outline.area)


def waterside_planting(site, land):
    """Plant away from the paths, giving the historic portal and the public deck clear views."""
    rng = site.rng
    minx, miny, maxx, maxy = land.bounds
    stems = []
    reed_meshes = [[], []]
    for xy in rng.uniform((minx, miny), (maxx, maxy), (4400, 2)):
        p = Point(xy)
        if not land.covers(p):
            continue
        z = ground_height(site.g, [xy])[0]
        if z < site.g.level + 0.7:
            continue
        if z < site.g.level + 9.2:
            if rng.random() < 0.66:
                # Narrow soft grass blades mixed with sandy stones along the fluctuating waterline.
                for k in range(9):
                    theta = rng.uniform(0, 2 * math.pi)
                    d = np.array([math.cos(theta), math.sin(theta)])
                    base = xy + d * rng.uniform(0, 0.43)
                    w = rng.uniform(0.035, 0.085)
                    h = rng.uniform(0.63, 1.40)
                    n = np.array([-d[1], d[0]])
                    reed_meshes[k % 2].append(
                        sdk.mesh_from(
                            [
                                (*base, z - 0.03),
                                (*(base + w * n), z - 0.03),
                                (*(base + 0.45 * d + w * 0.6 * n), z + h * 0.64),
                                (*(base + 0.68 * d), z + h),
                            ],
                            [[0, 1, 2], [0, 2, 3]],
                        )
                    )
            elif rng.random() < 0.65:
                rock = sdk.scale(
                    sdk.sphere(1, subdivisions=0),
                    rng.uniform(0.5, 1.3),
                    rng.uniform(0.5, 1.1),
                    rng.uniform(0.26, 0.58),
                )
                site.add("#a29780", sdk.translate(rock, *xy, z))
            continue
        distance = min((np.linalg.norm(xy - old) for old in stems), default=100)
        density = 0.58 + 0.36 * math.sin(xy[0] * 0.047 + xy[1] * 0.018) * math.cos(xy[1] * 0.045)
        if distance < 2.1:
            continue
        if distance < 6.0 or rng.random() > density:
            if rng.random() < 0.28 and land.boundary.distance(p) > 1.0:
                site.planting(xy, z, rng.uniform(1.1, 2.25))
            continue
        r = rng.uniform(2.8, 5.75)
        if land.boundary.distance(p) < r * 0.65:
            continue
        stems.append(xy)
        site.tree(xy, z, r, int(rng.choice(3, p=[0.49, 0.34, 0.17])))
    for col, blades in zip(("#898a58", "#a69b70"), reed_meshes):
        if blades:
            site.add(col, sdk.merge(blades))


def visitors(site, points, height):
    # Small groups give the treads, terrace and stone portal a pedestrian scale.
    rng = site.rng
    clothing = ("#786858", "#68757d", "#80534d", "#667254", "#bbac90", "#6d7588", "#a18665")
    for x, y in points:
        q = np.array([x, y])
        z = height(q[None])[0]
        h = rng.uniform(1.52, 1.84)
        a = rng.uniform(0, math.tau)
        axis = np.array([math.cos(a), math.sin(a)])
        n = np.array([-axis[1], axis[0]])

        def pos(u, v, f, q=q, n=n, axis=axis, z=z, h=h):
            return (*(q + n * u + axis * v), z + h * f)

        for s in (-1, 1):
            site.add("#494c4a", sdk.beam(pos(0.082 * s, 0.11 * s, 0.035), pos(0.066 * s, 0, 0.53), 0.108, 0.12))
            site.add(
                "#494441",
                oriented_box((0.22, 0.12, 0.10), q + n * 0.085 * s + axis * (0.11 * s + 0.025), z + 0.055, axis),
            )
        coat = clothing[int(rng.integers(len(clothing)))]
        torso = sdk.scale(sdk.sphere(1, subdivisions=1), 0.22, 0.148, h * 0.209)
        site.add(coat, sdk.translate(sdk.rotate_z(torso, math.degrees(a) + 90), *q, z + h * 0.63))
        for s in (-1, 1):
            site.add(coat, sdk.beam(pos(0.16 * s, 0, 0.77), pos(0.20 * s, -0.07 * s, 0.48), 0.08, 0.1))
        head = sdk.scale(sdk.sphere(1, subdivisions=1), 0.109, 0.115, 0.143)
        site.add("#b0957e", sdk.translate(head, *q, z + h * 0.90))
        hair = sdk.scale(sdk.sphere(1, subdivisions=1), 0.115, 0.120, 0.078)
        site.add("#514238", sdk.translate(hair, *q, z + h * 0.96))
        site.stats["visitors"] += 1


def build(g, district, obstacles, river_lamps=None):
    polys = site_polygons()
    site = Site(g, river_lamps)
    theatre, gate = spec("w486221629"), spec("w1271204042")
    gate_xy = np.array(gate["site"]["origin"])
    floor = gate["site"]["ground_z"]
    deck = theatre["site"]["ground_z"]
    ways = {w["id"]: LineString(w["pts"]) for w in district["ways"] if w["id"] in REPLACED}
    overlook = Polygon(ways[OVERLOOK].coords)

    def overlook_level(xy):
        x, y = np.asarray(xy).T
        east = np.clip((x + 195) / 160, 0, 1)
        level = floor + 0.04 + 0.14 * (y - 1169.1) + 0.013 * (x + 212.1) + 4.93 * east**1.8
        join = np.clip((x + 41) / 4, 0, 1)
        return (1 - join) * np.minimum(level, deck + 0.024) + join * (deck + 0.024)

    def parking_level(xy):
        return 196.60 + 0.035 * (xy[:, 1] - 1196) - 0.031 * (xy[:, 0] + 190)

    orig = np.array(ways[GATE_STEPS].coords)
    # Resolve the crossing at the 4 m wall thickness the line map cannot represent.
    wall = np.asarray(gate["site"]["wall_axis"])
    d = wall[2] - wall[0]
    normal = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    gate_path = LineString([orig[0], gate_xy - normal * 3.4, gate_xy, gate_xy + normal * 3.7, *orig[2:]])
    gate_station = gate_path.project(Point(gate_xy))
    support_bank(g, polys["forecourt"], lambda xy: np.full(len(xy), deck), 1.50, 0.58, 48)
    support_bank(g, overlook, overlook_level, 1.10, 0.57, 38)
    support_bank(g, polys["parking"], parking_level, 1.25, 0.68, 25)
    grade(g, polys["forecourt"], lambda xy: deck - 0.60, 8, 17)
    pond = polys["pond"]
    water_z = 184.3
    grade(g, pond, lambda xy: water_z - 0.42, 4, 26)
    grade(g, polys["parking"], lambda xy: parking_level(xy) - 0.60, 3, 8)
    grade(g, overlook, lambda xy: overlook_level(xy) - 0.74, 6, 13)
    grade(g, Point(gate_xy), lambda xy: floor - 0.85, 11, 16)
    summit = ground_height(g, [orig[-1]])[0] + 0.47

    def stair_ceiling(xy):
        dist = shapely.line_locate_point(gate_path, shapely.points(xy))
        f = np.clip((dist - gate_station - 4) / (gate_path.length - gate_station - 4), 0, 1)
        return floor + (summit - floor) * f - 0.72

    grade(g, gate_path, stair_ceiling, 3.5, 8.5)
    forecourt(site, polys, deck, footprint(theatre), footprint(spec("w923516022")), overlook)
    parking_lot(site, polys["parking"], parking_level, gate_path.buffer(2.8))
    overlook_plaza(site, overlook, overlook_level, orig[0])
    # Match the uppermost steps to the surface of the city's service road.
    upper = ways[GATE_STEPS].coords[-1]
    summit = g.z(*upper)[0] + 0.5
    stone_stair(site, gate_path, 3.25, [floor + 0.038, summit], True, gate_station)
    for i in sorted(STAIRS - {GATE_STEPS}):
        for line in linear_parts(ways[i].intersection(WINDOW)):
            xy = np.asarray(line.coords)[[0, -1]]
            levels = ground_height(g, xy) + 0.29
            if i == RIVER_STEPS:
                levels[1] = overlook_level(xy[1:])[0]
            stone_stair(site, line, 2.8 if i == RIVER_STEPS else 2.35, levels)
    for i, width in {CYCLE: 5.25, **WALKS}.items():
        for line in linear_parts(ways[i].intersection(WINDOW)):
            length = path_ribbon(site, line, width, i)
            key = "cycle_m" if i == CYCLE else "walk_m"
            site.stats[key] = round(site.stats[key] + length, 1)
    floating_landing(site, polys["pontoon"], ways[DOCK_APPROACH], ways[GANGWAY])
    pond_height = lambda xy: np.full(len(xy), water_z)
    site.add("#657666", paved(pond, pond_height, 8))
    xy, n, _ = sample(LineString(orient(pond, sign=1).exterior.coords), 2)
    site.add(
        "#8e8a70",
        strip(
            xyz(xy + n * 0.62, water_z + 0.02),
            xyz(xy - n * 1.8, np.maximum(water_z + 0.10, ground_height(g, xy - n * 1.8) + 0.09)),
        ),
    )
    site.stats["pond_m2"] = round(pond.area)
    excluded = [
        polys["forecourt"].buffer(3.8),
        polys["parking"].buffer(2),
        pond.buffer(0.9),
        overlook.buffer(2.1),
        gate_path.buffer(4.4),
        LineString([(-194, 1136), (-215, 1173)]).buffer(4.7),
    ]
    local_buildings = obstacles.geometries.take(obstacles.query(WINDOW.buffer(10)))
    excluded.extend(p.buffer(2.4) for p in local_buildings)
    for w in district["ways"]:
        if w["kind"] != "road" or w["tunnel"] or w["bridge"]:
            continue
        path = LineString(w["pts"])
        if path.intersects(WINDOW):
            distance = 4.4 if w["id"] == CYCLE else (2.95 if w["class"] in ("steps", "footway", "path") else 5.8)
            excluded.append(path.intersection(WINDOW.buffer(10)).buffer(distance))
    wet = unary_union([Polygon(p["outer"], p["inners"]).intersection(WINDOW) for p in district["water"]])
    land = polys["park"].difference(unary_union([*excluded, wet]))
    waterside_planting(site, land)
    fixed = lambda xy: np.full(len(xy), deck + 0.03)
    visitors(
        site,
        [
            (-12, 1297),
            (-12.65, 1296.65),
            (-7, 1304),
            (-8, 1304.4),
            (-7.4, 1305),
            (-16, 1282),
            (6, 1317),
            (6.8, 1317.6),
            (-278, 1306),
            (-104, 1378),
            (-103, 1378.5),
            (-168, 1236),
        ],
        fixed,
    )
    visitors(
        site,
        [
            (-201, 1145),
            (-202, 1144.7),
            (-218, 1158),
            (-212, 1164),
            (-217.2, 1166.0),
            (-116, 1167),
            (-116.9, 1166.7),
        ],
        overlook_level,
    )
    ends = footprint(theatre).bounds
    for x in (ends[0], ends[2]):
        east = x > theatre["site"]["origin"][0]
        for dy in (-7, 0, 7):
            q = np.array([x + (1.2 if east else -1.2), theatre["site"]["origin"][1] + dy])
            site.lights.append((*q, deck + 0.06, 11.5))
            site.building_lights["w486221629"].append([float(q[0]), float(q[1]), deck + 3.0, 12.0])
    for along in (-13, -5.0, 2.8, 9.8, 20, 30):
        q = gate_xy + np.array([along, 0.067 * along]) - normal * 2.82
        z = max(floor - 0.11, ground_height(g, [q])[0])
        site.add(METAL, oriented_box((0.48, 0.34, 0.19), q, z + 0.12, d))
        lens = sdk.rotate(oriented_box((0.40, 0.23, 0.05), [0, 0], 0, d), 28, (1, 0, 0))
        site.add(LENS, sdk.translate(lens, *q, z + 0.23), 0.8)
        site.building_lights["w1271204042"].append([float(q[0]), float(q[1]), float(z + 0.30), 8.6])
        site.lights.append((*q, z + 0.15, 4.9))
    return site.finish()
