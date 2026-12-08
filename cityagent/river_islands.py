"""Five exposed Yangtze islands at the scene datum, with draped paths and local shallows."""

import json

import numpy as np
import shapely
from PIL import Image
from scipy.interpolate import LinearNDInterpolator
from scipy.spatial import Delaunay
from shapely.geometry import LineString, Polygon

from . import sdk
from .ground import DATA, ring, xy
from .theatre import xyz

# These three surfaced sections are a single maintenance track on the beacon bar.
SERVICE = {1291766635, 1291766640, 1291766641}
TRAILS = {
    1291766642,
    1240672900,
    1240672901,
    1240672903,
    1240672904,
    *range(1535148746, 1535148757),
}
ATLAS_TILE = 192
WATER_REACH = 32.0


def load(g, district):
    site = json.loads((DATA / "river_islands.json").read_text())
    raw = json.loads((DATA / "osm_raw.json").read_text())["elements"]
    river = next(e for e in raw if e["type"] == "relation" and e["id"] == site["relation"])
    holes = {m["ref"]: m["geometry"] for m in river["members"] if m["role"] == "inner"}
    paths = [(w["id"], LineString(w["pts"])) for w in district["ways"] if w["id"] in SERVICE | TRAILS]
    islands = [Island(g, s, Polygon(ring(holes[s["way"]])), paths) for s in site["islands"]]
    return islands, site["beacon"]


def distance(points, shape):
    return shapely.distance(shapely.points(points), shape)


def mix(a, b, t):
    return np.asarray(a) + (np.asarray(b) - a) * np.clip(t, 0, 1)[..., None]


class Island:
    def __init__(self, g, record, polygon, paths):
        self.way, self.name, self.kind = record["way"], record["name"], record["kind"]
        self.land, self.level = polygon, g.level
        self.origin = np.array(polygon.centroid.coords[0])
        self.axis = np.array(record["downstream"]) / np.linalg.norm(record["downstream"])
        self.cross = self.axis[::-1] * [-1, 1]
        self.carving = record.get("carving")
        self.paths = [
            (i, path.intersection(polygon)) for i, path in paths if path.intersection(polygon).length > 1
        ]
        self.path = shapely.union_all([line for _, line in self.paths]) if self.paths else None
        self.spacing = {"meadow": 5.6, "bar": 2.5, "reef": 1.25}[self.kind]
        self.rng = np.random.default_rng(self.way)
        self.stats = {
            "osm_way": self.way,
            "name": self.name,
            "area_m2": round(polygon.area),
            "dry_path_m": round(sum(line.length for _, line in self.paths)),
        }
        self._mesh(g)

    def signed_distance(self, pts):
        d = distance(pts, self.land.boundary)
        return np.where(shapely.intersects_xy(self.land, *pts.T), d, -d)

    def stations(self, pts):
        relative = pts - self.origin
        return relative @ self.axis, relative @ self.cross

    def world(self, s, t):
        return self.origin + np.asarray(s)[..., None] * self.axis + np.asarray(t)[..., None] * self.cross

    def bed_shift(self, s):
        return 0.033 * s + 0.84 * np.sin(s * 0.063) + 0.30 * np.sin(s * 0.17)

    def _mesh(self, g):
        # Sample the real waterline explicitly, plus a submerged toe. Closely spaced
        # points at path shoulders keep sub-metre trails clear even on the broad bar.
        r = self.spacing
        apron = self.land.buffer(4.0)
        x0, y0, x1, y1 = apron.bounds
        grid = np.stack(np.meshgrid(np.arange(x0, x1, r), np.arange(y0, y1, r)), axis=-1).reshape(-1, 2)
        grid += self.rng.uniform(-0.24 * r, 0.24 * r, grid.shape)
        points = [grid[shapely.contains_xy(apron, *grid.T)]]
        for outline in (apron, self.land):
            points.append(shapely.get_coordinates(outline.boundary.segmentize(min(r, 3.0))))
        if self.kind == "reef":
            along, across = self.stations(np.asarray(self.land.exterior.coords))
            ss, tt = np.meshgrid(
                np.arange(along.min(), along.max(), 1.45),
                np.arange(np.floor(across.min() / 6.1) * 6.1, across.max() + 6.1, 6.1),
            )
            for offset in (-0.25, 0.05, 0.48, 0.90):
                scarps = self.world(ss.ravel(), tt.ravel() + self.bed_shift(ss.ravel()) + offset)
                points.append(scarps[shapely.contains_xy(self.land, *scarps.T)])
            if self.carving:
                ss, tt = np.meshgrid(np.arange(-2, 43, 0.50), np.arange(-12, 12, 0.50))
                crown = self.world(ss.ravel(), tt.ravel())
                points.append(crown[shapely.contains_xy(self.land, *crown.T)])
        if self.path is not None:
            width = 1.75 if self.kind == "bar" else 0.68
            points.append(shapely.get_coordinates(self.path.segmentize(2.2)))
            for gap in (width * 0.68, width + 0.35):
                shoulder = self.path.buffer(gap, quad_segs=2).boundary.intersection(self.land)
                points.append(shapely.get_coordinates(shoulder.segmentize(2.5)))
        pts = np.unique(np.round(np.vstack(points), 4), axis=0)
        tri = Delaunay(pts)
        self.faces = tri.simplices[shapely.intersects_xy(apron, *pts[tri.simplices].mean(axis=1).T)]
        d = self.signed_distance(pts)
        s, t = self.stations(pts)
        wave = np.sin(s * 0.029 + 0.68 * np.sin(t * 0.076)) + 0.52 * np.sin(s * 0.079 - t * 0.046)
        if self.kind == "meadow":
            rise = 1 - np.exp(-np.maximum(0, d) / 43)
            dry = np.maximum(g.z(*pts.T) - g.level, 0)
            relief = rise * (10.5 + 0.44 * dry + 1.45 * wave) + 0.42 * rise * np.sin(
                t * 0.15 + s * 0.032
            )
        elif self.kind == "reef":
            rise = 1 - np.exp(-np.maximum(0, d) / 5.6)
            bed = np.mod(t - self.bed_shift(s), 6.1)
            ledge = np.clip((bed - 0.05) / 0.48, 0, 1) * (1 - 0.78 * np.clip((bed - 0.53) / 5.57, 0, 1))
            joint = np.exp(-((np.sin((s - t * 0.23) * 0.13 + 0.29 * np.sin(s * 0.057)) / 0.16) ** 2))
            relief = rise * (3.4 + 0.75 * wave + 1.65 * ledge - 0.85 * joint)
            if self.carving:
                # Blunt jointed sandstone boss observed on the main Longmen ridge.
                # The daylight face dips toward the inner channel, away from the fairway.
                shell = np.clip(1 - ((s - 20) / 19) ** 2 - ((t - 0.2) / 10.8) ** 2, 0, 1) ** 0.55
                clefts = np.exp(-(((s - 11 - 0.41 * t) / 0.8) ** 2)) + 0.9 * np.exp(
                    -(((s - 28 + 0.33 * t) / 0.96) ** 2)
                )
                relief += rise * shell * (4.7 + 0.38 * np.sin(s * 0.34) - 1.45 * clefts)
        else:
            rise = 1 - np.exp(-np.maximum(0, d) / 14.5)
            relief = rise * (
                5.4 + 0.64 * np.sin(s * 0.04) + 0.39 * wave + 0.32 * np.sin(t * 0.29 + s * 0.023)
            )
        height = self.level + np.where(d > 0, relief, d * 0.58)
        self.vertices = xyz(pts, height)
        self.height = LinearNDInterpolator(tri, height)
        self.color = self.ground_color(pts, d, relief, wave)
        self.stats["relief_m"] = round(float(relief.max()), 1)

    def ground_color(self, pts, d, h, wave):
        s, t = self.stations(pts)
        seam = 0.5 + 0.5 * np.sin(t * 0.65 + s * 0.028 + 0.74 * np.sin(s * 0.067))
        mottle = (
            0.53 * np.sin(0.073 * s - 0.052 * t)
            + 0.26 * np.sin(0.175 * s + 0.12 * t)
            + 0.21 * np.sin(0.36 * t)
        )
        sand = mix([0.57, 0.50, 0.38], [0.76, 0.705, 0.57], 0.52 + 0.28 * mottle + 0.14 * wave)
        mineral = mix([0.404, 0.389, 0.342], [0.605, 0.555, 0.451], 0.36 + 0.22 * seam + 0.23 * mottle)
        if self.kind == "meadow":
            green = mix(
                [0.212, 0.321, 0.209],
                [0.474, 0.546, 0.319],
                0.51 + 0.34 * mottle + 0.19 * wave,
            )
            cover = np.clip((d - 6.0) / 21 + 0.44 * mottle + 0.10 * wave, 0, 1)
            col = mix(sand, green, cover)
        elif self.kind == "bar":
            col = mix(mineral, sand, 0.47 + 0.34 * mottle)
            col = mix(
                col,
                [0.47, 0.49, 0.31],
                np.clip((h - 2.2) / 2, 0, 1) * (0.45 + 0.32 * mottle),
            )
        else:
            col = mineral
        col = mix(
            [0.27, 0.30, 0.285],
            col,
            0.12 + 0.88 * np.clip(h / (1.15 if self.kind == "reef" else 1.9), 0, 1),
        )
        if self.path is not None:
            gap = distance(pts, self.path)
            width = 1.75 if self.kind == "bar" else 0.68
            trail = np.clip((width + 0.38 - gap) / 0.63, 0, 1) * np.clip(d / 3, 0, 1)
            col = mix(
                col,
                mix([0.46, 0.41, 0.315], [0.64, 0.58, 0.445], 0.5 + 0.45 * mottle),
                trail * 0.91,
            )
        return np.clip(col, 0, 1)

    def samples(self, step):
        x0, y0, x1, y1 = self.land.bounds
        pts = np.stack(np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step)), axis=-1).reshape(
            -1, 2
        )
        pts += self.rng.uniform(-0.48 * step, 0.48 * step, pts.shape)
        return pts[shapely.contains_xy(self.land, *pts.T)]


class Mesh:
    """Accumulate coloured triangles in one indexed draw per island."""

    def __init__(self):
        self.v, self.f, self.c, self.g = [], [], [], []
        self.offset = 0

    def add(self, vertices, faces, colors, glow=0):
        v = np.asarray(vertices)
        self.v.append(v)
        self.f.append(np.asarray(faces) + self.offset)
        self.c.append(np.broadcast_to(colors, v.shape))
        self.g.append(np.broadcast_to(glow, len(v)))
        self.offset += len(v)

    def solid(self, shape, color, glow=0):
        self.add(shape.vertices, shape.faces, sdk.hex_color(color), glow)

    def scatter(self, model, points, scale, angle, colors):
        if not len(points):
            return
        v, f = model
        verts = v[None, :, :] * scale[:, None, :]
        c, s = np.cos(angle)[:, None], np.sin(angle)[:, None]
        x, y = verts[:, :, 0].copy(), verts[:, :, 1].copy()
        verts[:, :, 0], verts[:, :, 1] = c * x - s * y, s * x + c * y
        verts += points[:, None, :]
        faces = f[None, :, :] + np.arange(len(points))[:, None, None] * len(v)
        self.add(
            verts.reshape(-1, 3),
            faces.reshape(-1, 3),
            np.repeat(colors, len(v), axis=0),
        )

    def arrays(self):
        return (
            np.vstack(self.v),
            np.vstack(self.f),
            np.vstack(self.c),
            np.concatenate(self.g),
        )


def cobble_model(seed, slab):
    rng = np.random.default_rng(seed)
    angles = np.arange(8) * np.pi / 4 + rng.uniform(-0.13, 0.13, 8)
    rim = np.column_stack([np.cos(angles), np.sin(angles)]) * rng.uniform(0.85, 1.14, (8, 1))
    shoulder = rim * rng.uniform(0.72, 0.90, (8, 1))
    v = np.vstack(
        [
            xyz(rim * 0.88, np.full(8, -0.36)),
            xyz(rim, rng.uniform(0.05, 0.23, 8)),
            xyz(shoulder, rng.uniform(0.49, 0.67, 8)),
            [[0.10, -0.08, 0.69 if slab else 0.87]],
        ]
    )
    i = np.arange(8)
    j = (i + 1) % 8
    f = np.vstack(
        [
            np.column_stack(face)
            for face in (
                (i, j, j + 8),
                (i, j + 8, i + 8),
                (i + 8, j + 8, j + 16),
                (i + 8, j + 16, i + 16),
                (i + 16, j + 16, np.full(8, 24)),
            )
        ]
    )
    return v, f


def grass_model(seed):
    rng = np.random.default_rng(seed)
    verts = []
    faces = []
    plumes = []
    plumef = []
    for j in range(8):
        a = j * 2.4 + rng.uniform(-0.4, 0.4)
        out = np.array([np.cos(a), np.sin(a)])
        width = out[::-1] * [-1, 1] * rng.uniform(0.042, 0.082)
        root = out * rng.uniform(0.07, 0.38)
        length = rng.uniform(0.48, 1.15)
        height = rng.uniform(0.53, 0.95)
        mid = root + out * length * 0.44
        tip = root + out * length
        i = len(verts)
        verts.extend(
            [
                (*root, 0),
                (*(mid - width), height * 0.83),
                (*mid, height * 0.90),
                (*(mid + width), height * 0.83),
                (*tip, height * 0.67),
            ]
        )
        faces.extend(
            [
                (i, i + 1, i + 2),
                (i, i + 2, i + 3),
                (i + 1, i + 4, i + 2),
                (i + 2, i + 4, i + 3),
            ]
        )
        if j % 3 == 0:
            top = mid + out * 0.16
            i = len(verts)
            verts.extend(
                [
                    (*(root - width * 0.16), 0),
                    (*(root + width * 0.16), 0),
                    (*(top + width * 0.14), height * 1.29),
                    (*(top - width * 0.14), height * 1.29),
                ]
            )
            faces.extend([(i, i + 1, i + 2), (i, i + 2, i + 3)])
            i = len(plumes)
            side = out[::-1] * [-1, 1] * 0.048
            crown = top + out * 0.15
            plumes.extend(
                [
                    (*top, height * 1.26),
                    (*(crown - side), height * 1.44),
                    (*(crown + side), height * 1.44),
                    (*(crown + out * 0.19), height * 1.55),
                ]
            )
            plumef.extend([(i, i + 1, i + 2), (i + 1, i + 3, i + 2)])
    return (np.array(verts), np.array(faces)), (np.array(plumes), np.array(plumef))


def populate(island, mesh):
    rng = island.rng
    pts = island.samples(3.4 if island.kind == "meadow" else 1.65)
    d = island.signed_distance(pts)
    z = island.height(pts)
    s, t = island.stations(pts)
    wave = (
        0.52 * np.sin(0.096 * s + 0.13 * t)
        + 0.32 * np.sin(0.24 * t - 0.025 * s)
        + 0.16 * np.sin(0.22 * s)
    )
    gap = distance(pts, island.path) if island.path is not None else np.full(len(pts), np.inf)
    clear = gap > (3 if island.kind == "bar" else 1.4)
    rock_zone = d < (21 + wave * 12 if island.kind == "meadow" else 14 + wave * 6)
    chance = 0.19 + 0.31 * (wave + 0.6)
    reef = island.kind == "reef"
    if reef:
        chance *= 0.19 * np.clip((8 - d) / 5, 0, 1)
    sel = clear & rock_zone & (rng.random(len(d)) < chance)
    sites, dz, station = pts[sel], z[sel], d[sel]
    angles = float(np.arctan2(island.axis[1], island.axis[0])) + rng.normal(0, 0.29, len(sites))
    sizes = np.minimum(
        rng.lognormal(-0.11, 0.56, len(sites)).clip(0.21, 2.5),
        np.maximum(0.24, station * 0.77),
    )
    sizes *= 0.68 if reef else 0.72
    scale = np.column_stack(
        [
            sizes * (1.8 if reef else 1.16),
            sizes * rng.uniform(0.52, 0.94, len(sites)),
            sizes * rng.uniform(0.37, 0.77, len(sites)),
        ]
    )
    palette = np.array(
        [
            [0.49, 0.45, 0.37],
            [0.63, 0.60, 0.52],
            [0.74, 0.72, 0.64],
            [0.43, 0.445, 0.41],
            [0.58, 0.52, 0.43],
        ]
    )
    colors = palette[rng.integers(0, len(palette), len(sites))]
    if island.kind != "meadow":
        colors = mix(colors, [0.50, 0.475, 0.40], np.full(len(colors), 0.58))
    colors = mix(
        colors,
        [0.31, 0.34, 0.32],
        0.73 * np.clip((1.26 - (dz - island.level)) / 1.3, 0, 1),
    )
    for j in range(3):
        ix = np.arange(j, len(sites), 3)
        mesh.scatter(
            cobble_model(j + 17, reef),
            xyz(sites[ix], dz[ix] - 0.09),
            scale[ix],
            angles[ix],
            colors[ix],
        )
    island.stats["cobbles"] = len(sites)
    if reef:
        island.stats["grass_clumps"] = 0
        return
    high = z - island.level
    habitat = (
        0.77 * np.sin(s * 0.033 + t * 0.074)
        + 0.33 * np.sin(s * 0.115 - 0.024 * t)
        + 0.26 * np.cos(0.13 * t)
    )
    select = (
        clear
        & (d > (4.0 if island.kind == "meadow" else 6))
        & (rng.random(len(pts)) < np.clip(0.23 + 0.36 * habitat, 0, 0.92))
    )
    if island.kind == "bar":
        select &= (high > 2.45) & (habitat > 0.32)
    sites, heights = pts[select], high[select]
    base_z = z[select] - 0.055
    # Lower riparian turf gives way to patches of tall cane and pale panicles on the crest.
    tall = np.clip((heights - (8 if island.kind == "meadow" else 3.7)) / 5, 0, 1)
    size = rng.uniform(0.52, 1.06, len(sites)) * (0.68 + 1.4 * tall)
    angles = rng.uniform(0, 2 * np.pi, len(sites))
    sc = np.column_stack([size * 1.15, size, size])
    palette = np.array(
        [
            [0.37, 0.435, 0.235],
            [0.49, 0.54, 0.29],
            [0.57, 0.568, 0.32],
            [0.41, 0.47, 0.26],
            [0.53, 0.55, 0.33],
        ]
    )
    col = palette[rng.integers(0, len(palette), len(sites))]
    for j in range(3):
        ix = np.arange(j, len(sites), 3)
        leaf, plume = grass_model(72 + j)
        mesh.scatter(leaf, xyz(sites[ix], base_z[ix]), sc[ix], angles[ix], col[ix])
        flowering = ix[(tall[ix] > 0.2) & (rng.random(len(ix)) < 0.57)]
        mesh.scatter(
            plume,
            xyz(sites[flowering], base_z[flowering]),
            sc[flowering],
            angles[flowering],
            mix([0.59, 0.50, 0.32], [0.83, 0.775, 0.58], rng.random(len(flowering))),
        )
    island.stats["grass_clumps"] = len(sites)
    if island.kind == "meadow":
        # Islands of taller growth surrounded by exposed grassland, following the flood bars.
        s, t = island.stations(sites)
        coppice = (
            (tall > 0.48)
            & (np.sin(s * 0.044 + t * 0.062) + 0.52 * np.cos(0.107 * t) > 0.58)
            & (rng.random(len(s)) < 0.15)
        )
        group, base = sites[coppice], base_z[coppice]
        spread = rng.uniform(0.70, 1.7, len(group))
        color = mix([0.224, 0.324, 0.221], [0.390, 0.463, 0.292], rng.random(len(group)))
        crown = sdk.sphere(1, subdivisions=1)
        for j in range(5):
            angle = angles[coppice] + j * 2.4
            offset = (
                spread[:, None] * np.column_stack([np.cos(angle), np.sin(angle)]) * (0.48 if j else 0.08)
            )
            dims = np.column_stack([spread * 1.02, spread * 0.73, spread * (0.85 if not j else 0.63)])
            mesh.scatter(
                (crown.vertices, crown.faces),
                xyz(group + offset, base + spread * (0.90 if not j else 0.66)),
                dims,
                angle,
                color * (0.91 + j * 0.043),
            )
        island.stats["shrub_groups"] = len(group)


def egret(mesh, body, base, a, feeding):
    fwd = np.array([np.cos(a), np.sin(a), 0])
    side = np.array([-np.sin(a), np.cos(a), 0])

    def at(along, across, z):
        return base + fwd * along + side * across + [0, 0, z]

    mesh.solid(
        sdk.translate(sdk.rotate_z(body, np.degrees(a)), *at(0, 0, 0.35)),
        "#eee9d7",
    )
    for sign in (-1, 1):
        mesh.solid(
            sdk.tube(
                [
                    at(-0.045, sign * 0.049, 0.33),
                    at(-0.06, sign * 0.049, 0.16),
                    at(0.012, sign * 0.049, 0),
                ],
                0.012,
                5,
            ),
            "#4d5142",
        )
    head = at(0.27 if feeding else 0.18, 0, 0.31 if feeding else 0.69)
    neck = [at(0.125, 0, 0.4), at(0.19, 0, 0.48), head]
    mesh.solid(sdk.tube(neck, 0.037, 7), "#f2eedf")
    mesh.solid(
        sdk.translate(sdk.scale(sdk.sphere(1, subdivisions=1), 0.068, 0.046, 0.049), *head),
        "#efeada",
    )
    mesh.solid(
        sdk.beam(head + fwd * 0.03, head + fwd * 0.18 + [0, 0, -0.042], 0.022, 0.022),
        "#88783c",
    )


def roost(island, mesh):
    # Two feeding groups on the Shanhuba shingle. Sample the shore; keep standing birds
    # clear of tracks and foot all poses on the same triangles as the substrate.
    rng = island.rng
    body = sdk.scale(sdk.sphere(1, subdivisions=1), 0.225, 0.092, 0.115)
    stats = 0
    for anchor in [(-2236, -1452), (-1726, -1475)]:
        foot = island.land.boundary.interpolate(island.land.boundary.project(shapely.Point(anchor)))
        pos = np.array(foot.coords[0])
        for j in range(42):
            p = pos + rng.normal(0, [7.5, 2.85])
            d = island.signed_distance(p[None, :])[0]
            if not -0.32 < d < 3.5 or (
                island.path is not None and shapely.Point(p).distance(island.path) < 2
            ):
                continue
            a = rng.uniform(0, 2 * np.pi)
            floor = float(island.height(p[None, :])[0])
            egret(mesh, body, np.r_[p, floor], a, j % 3 == 0)
            stats += 1
    island.stats["egrets"] = stats


def beacon(island, mesh, record):
    p = np.array(xy(record["lat"], record["lon"]))
    z = float(island.height(p[None, :])[0])

    def at(x, y, h):
        return (p[0] + x, p[1] + y, z + h)

    # Floodable concrete plinth, steel access ladder, open service gallery and lantern.
    mesh.solid(sdk.cylinder(1.68, 2.14, 12, at(0, 0, -1.10)), "#aaa491")
    for lo, hi, color in [
        (1.04, 2.25, "#e2dfc7"),
        (2.25, 3.55, "#436c57"),
        (3.55, 4.84, "#e2dfc7"),
        (4.84, 6.1, "#436c57"),
    ]:
        mesh.solid(sdk.cylinder(0.70, hi - lo, 12, at(0, 0, lo)), color)
    mesh.solid(sdk.cylinder(1.16, 0.17, 16, at(0, 0, 6.1)), "#5d6258")
    for a in np.arange(8) * np.pi / 4:
        x, y = 1.03 * np.cos(a), 1.03 * np.sin(a)
        mesh.solid(sdk.cylinder(0.038, 0.85, 6, at(x, y, 6.24)), "#c7c9b7")
    for h in (6.70, 7.06):
        ring = [at(1.03 * np.cos(a), 1.03 * np.sin(a), h) for a in np.linspace(0, 2 * np.pi, 17)]
        mesh.solid(sdk.tube(ring, 0.031, 5), "#c4c9ba")
    for y in (-0.19, 0.19):
        mesh.solid(sdk.tube([at(0.82, y, 1.04), at(0.82, y, 6.35)], 0.029, 6), "#50594e")
    for h in np.arange(1.19, 6.15, 0.34):
        mesh.solid(sdk.beam(at(0.82, -0.19, h), at(0.82, 0.19, h), 0.036), "#768371")
    mesh.solid(sdk.cylinder(0.27, 1.05, 12, at(0, 0, 6.26)), "#515951")
    mesh.solid(sdk.cylinder(0.275, 0.42, 16, at(0, 0, 7.31)), "#20e875", 1)
    mesh.solid(sdk.cone(0.39, 0.24, 12, at(0, 0, 7.73)), "#486651")
    return [*map(float, p), round(z + 7.53, 3)]


def cover_old_dem(terrain, islands, channel):
    """Sink only the old emergent triangles beneath the new independent skins.

    The 20 m DEM is still used by bridges, the stream-function solver and the mainland.
    The closest island is 21 m off the bank; intersect its collar with the old water/
    island outline so no mainland vertices can be lowered at that narrow channel.
    """
    vertices = terrain[0].copy()
    for island in islands:
        x0, y0, x1, y1 = island.land.bounds
        patch = (
            (vertices[:, 0] > x0 - 19)
            & (vertices[:, 0] < x1 + 19)
            & (vertices[:, 1] > y0 - 19)
            & (vertices[:, 1] < y1 + 19)
        )
        ids = np.flatnonzero(patch)
        inside = shapely.intersects_xy(
            island.land.buffer(18).intersection(channel), *vertices[ids, :2].T
        )
        idx = ids[inside]
        vertices[idx, 2] = np.minimum(vertices[idx, 2], island.level - 2.6)
    return (vertices, *terrain[1:])


def bake_shallows(islands, out):
    """Distance to each shore and shelter behind it, in five georeferenced atlas tiles."""
    side = ATLAS_TILE
    atlas = np.full((side * 2, side * 3, 3), 255, np.uint8)
    rects = []
    for k, island in enumerate(islands):
        x0, y0, x1, y1 = island.land.bounds
        xmin, ymin = x0 - WATER_REACH - 3, y0 - WATER_REACH - 3
        w, h = x1 - x0 + 2 * (WATER_REACH + 3), y1 - y0 + 2 * (WATER_REACH + 3)
        u = (np.arange(side) + 0.5) / side
        pts = np.column_stack([a.ravel() for a in np.meshgrid(xmin + w * u, ymin + h * u)])
        d = np.maximum(-island.signed_distance(pts), 0)
        dist = d.reshape(side, side)
        gy, gx = np.gradient(dist, h / side, w / side)
        lee = np.clip(0.5 + 0.5 * (gx * island.axis[0] + gy * island.axis[1]), 0, 1)
        field = np.stack([np.minimum(dist / WATER_REACH, 1), lee, np.zeros_like(lee)], axis=-1)
        row, col = divmod(k, 3)
        atlas[row * side : (row + 1) * side, col * side : (col + 1) * side] = np.rint(
            255 * field
        ).astype(np.uint8)
        rects.append([round(xmin, 3), round(ymin, 3), round(w, 3), round(h, 3)])
    Image.fromarray(atlas).save(out)
    return {"file": out.name, "rects": rects}


def build(islands, mark, bank_light, pack):
    entries = []
    source = None
    for island in islands:
        mesh = Mesh()
        mesh.add(island.vertices, island.faces, island.color)
        populate(island, mesh)
        if island.kind == "meadow":
            roost(island, mesh)
        if island.way == mark["island"]:
            source = beacon(island, mesh, mark)
        v, f, c, emit = mesh.arrays()
        light = np.maximum(emit, bank_light.sample(v))
        entry = {"kind": island.kind, "mesh": pack(v, f, c, light), **island.stats}
        if island.carving:
            entry["carving"] = {
                "text": island.carving["text"],
                "size": island.carving["size"],
                "at": island.world(*island.carving["station"]).tolist(),
                "axis": island.axis.tolist(),
            }
        entries.append(entry)
    return entries, source
