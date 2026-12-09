"""Hongyadong's Jiabin Road viaduct and the Hongya Dicui ravine, in local metres."""

import numpy as np
import trimesh
from shapely import STRtree, points, polygons
from shapely.geometry import Polygon

from .. import sdk


# The long axis follows the OSM footprint towards Qiansimen Bridge. v increases riverwards.
ORIGIN = np.array([-357.35232, 444.75831])
U = np.array([0.94021185, 0.34059020])
V = np.array([-U[1], U[0]])
LANDMARK_DATUM = 197.87
CARRIAGEWAYS = {672167672, 831047009, 831047010, 176330516}
PAVEMENTS = {1416968840, 1416968841, 1416968842, 1416968845, 1416968869}


def xy(u, v):
    return ORIGIN + np.asarray(u)[..., None] * U + np.asarray(v)[..., None] * V


def street_height(u):
    """Relative height of the inner kerb along the modelled, sloping frontage."""
    return 6.32 - 0.082 * u


def constrain_viaduct(p):
    """Both carriageways and mapped footways occupy one physical deck above the bank."""
    way = p.way["id"]
    if way not in CARRIAGEWAYS | PAVEMENTS:
        return
    station = (p.xy - ORIGIN) @ U
    # The west end of the lower forecourt meets the service road under the viaduct.
    # Leave the descending approach to the graph's crossing and shared-node constraints.
    west = -76 if way == 1416968840 else -100
    within = np.flatnonzero((station >= west) & (station <= 102))
    height = LANDMARK_DATUM + street_height(station)
    if way in PAVEMENTS:
        height += 0.18
    p.deck_grades.update((int(i), float(height[i])) for i in within)


def viaduct_supports(g):
    """Transverse concrete pier caps, paired riverward legs and the deck soffit."""
    concrete = (0.54, 0.54, 0.505)
    dark = (0.41, 0.42, 0.40)
    parts = []
    for u in np.arange(-95.0, 98.0, 17.5):
        top = LANDMARK_DATUM + street_height(u) - 1.28
        a, b = xy(u, 39.4), xy(u, 58.6)
        parts.append((sdk.beam((*a, top - 0.46), (*b, top - 0.46), 1.46, 0.96), concrete, 0))
        for v in (42.3, 56.5):
            point = xy(u, v)
            base = float(g.z(*point)[0]) - 0.65
            if top - base < 1.6:
                continue
            parts.append((sdk.cylinder(0.79, top - base, 12, (*point, base)), concrete, 0))
            pad = sdk.rotate_z(sdk.box(2.30, 2.24, 0.75), 19.91)
            parts.append((sdk.translate(pad, *point, base + 0.50), dark, 0))
    for a, b in zip((-98.0, 0.0), (0.0, 98.0)):
        levels = [LANDMARK_DATUM + street_height(u) - 1.27 for u in (a, b)]
        vertices = [(*xy(u, v), h) for u, h in zip((a, b), levels) for v in (39.6, 58.3)]
        mesh = trimesh.Trimesh(vertices=vertices, faces=[(0, 1, 3), (0, 3, 2)], process=False)
        parts.append((mesh, dark, 0))
    return parts


def graded_rim(g, terrain):
    """Sample the actual graded DEM triangles on the small Hongya site, including the approach cuttings."""
    if terrain is None:
        return lambda q: g.z(*np.atleast_2d(q).T)
    vertices, faces = terrain[:2]
    centre = xy(-120.0, 12.0)
    triangles = vertices[faces]
    around = np.all(triangles[:, :, :2].min(axis=1) < centre + 55.0, axis=1)
    around &= np.all(triangles[:, :, :2].max(axis=1) > centre - 55.0, axis=1)
    nearby = triangles[around]
    normals = np.cross(nearby[:, 1] - nearby[:, 0], nearby[:, 2] - nearby[:, 0])
    valid = abs(normals[:, 2]) > 1.0e-7
    nearby, normals = nearby[valid], normals[valid]
    index = STRtree(polygons(nearby[:, :, :2]))

    def sample(q):
        q = np.atleast_2d(q)
        z = g.z(*q.T)
        at, face = index.query(points(q), predicate="intersects")
        origin, n = nearby[face, 0], normals[face]
        z[at] = origin[:, 2] - np.sum((q[at] - origin[:, :2]) * n[:, :2], axis=1) / n[:, 2]
        return z

    return sample


def ravine(g, terrain=None):
    """Recessed rock, planted shelves and small wet channels below OSM waterfall node 4143911790."""
    rng = np.random.default_rng(4143911790)
    lip = np.array([-120.89, -4.47])
    u = np.linspace(-135.0, -105.0, 32)
    v = np.array(
        [
            -10.0,
            -6.0,
            -4.47,
            -3.5,
            -0.8,
            0.7,
            4.9,
            6.4,
            11.0,
            12.6,
            16.2,
            17.6,
            21.8,
            23.0,
            26.7,
            27.9,
            31.0,
            33.2,
        ]
    )
    drop = np.array(
        [
            -2.8,
            -0.65,
            0.0,
            0.60,
            1.25,
            6.1,
            6.55,
            11.0,
            11.8,
            15.65,
            16.1,
            18.9,
            19.3,
            21.45,
            21.85,
            23.6,
            23.72,
            25.5,
        ]
    )
    left = np.clip((u - u[0]) / 4.3, 0, 1)
    right = np.clip((u[-1] - u) / 4.3, 0, 1)
    weight = np.minimum(left, right)
    rim = graded_rim(g, terrain)
    crest = float(g.z(*xy(*lip))[0])
    toe = float(rim(xy(lip[0], 31.0))[0])
    drop *= (crest - toe - 0.36) / drop[-2]
    rows = []
    for i, (y, d) in enumerate(zip(v, drop)):
        bend = (
            1.22 * np.sin(u * 0.39 + i * 0.11)
            + 0.64 * np.sin(u * 0.66 - i * 0.12)
            + 0.39 * np.sin(u * 0.23 + i * 0.25)
        )
        # Keep shelf edges coherent across neighbouring columns and meet the DEM at the full rim.
        blend = weight * min(1.0, i / 2, (len(v) - 1 - i) / 2)
        q = xy(u, y + bend * blend)
        dem = rim(q)
        rough = 0.41 * np.sin(u * 0.71 + i * 0.5) + 0.32 * np.sin(u * 0.37 - i * 0.7)
        # Faulted sandstone follows the wet cleft; neighbouring shoulders break the shelf at different heights.
        fault = 0.85 * np.tanh((u + 128.0 + 0.85 * np.sin(i * 0.48)) * 1.95) - 0.73 * np.tanh(
            (u + 115.0 + 0.65 * np.cos(i * 0.33)) * 2.1
        )
        ledge = crest - d - 0.10 * (u - lip[0]) + rough + fault
        rows.append(np.column_stack([q, dem + blend * (ledge - dem)]))
    rows = np.asarray(rows)
    boundary = np.vstack([rows[0, :, :2], rows[1:, -1, :2], rows[-1, -2::-1, :2], rows[-2:0:-1, 0, :2]])
    surface = []
    colors = []
    for i in range(len(rows) - 1):
        for j in range(len(u) - 1):
            a, b, c, d = rows[i, j], rows[i, j + 1], rows[i + 1, j + 1], rows[i + 1, j]
            steep = abs(c[2] - a[2]) / max(0.5, v[i + 1] - v[i]) > 1.5
            damp = np.exp(-(((u[j] - lip[0] - 1.3 * np.sin(i * 0.48)) / 4.1) ** 2))
            sandstone = np.array([0.455, 0.408, 0.346]) if steep else np.array([0.414, 0.43, 0.341])
            base = sandstone * (1 - 0.32 * damp)
            for tri in ((a, b, c), (a, c, d)):
                surface.extend(tri)
                colors.extend([base * rng.uniform(0.87, 1.095)] * 3)
    # A narrow buried return seals the detailed rock to the adjoining terrain even at an open road cutting.
    edge = np.vstack([rows[0], rows[1:, -1], rows[-1, -2::-1], rows[-2:0:-1, 0]])
    for a, b in zip(edge, np.roll(edge, -1, axis=0)):
        foot_a, foot_b = a.copy(), b.copy()
        foot_a[2] -= 9.0
        foot_b[2] -= 9.0
        surface.extend([a, b, foot_b, a, foot_b, foot_a])
        colors.extend([[0.414, 0.39, 0.341]] * 6)
    rock = [
        np.asarray(surface),
        np.arange(len(surface)).reshape(-1, 3),
        np.asarray(colors),
        np.full(len(surface), 0.075),
    ]

    def on_row(x, k):
        return np.array([np.interp(x, u, axis) for axis in rows[k].T])

    decor = []
    # Loose sandstone blocks and low shrubs collect beside the flow and on the wider benches.
    for k in (2, 6, 8, 10, 12, 14, 16):
        for j in range(14):
            x = rng.uniform(u[1] + 0.4, u[-2] - 0.4)
            if abs(x - lip[0]) < (1.5 if j % 3 else 2.7):
                continue
            p = on_row(x, k)
            shrub = j % 3 != 0
            size = rng.uniform(0.43, 0.96)
            piece = sdk.sphere(1, subdivisions=1)
            piece.vertices *= rng.uniform(0.80, 1.17, (len(piece.vertices), 1))
            piece.apply_scale([size * 1.13, size * 0.88, size * (0.78 if shrub else 0.51)])
            piece.apply_translation(p + [0, 0, 0.21 if shrub else 0.05])
            tone = rng.uniform(0.82, 1.10)
            color = np.array([0.295, 0.388, 0.224] if shrub else [0.405, 0.38, 0.323]) * tone
            decor.append((piece, color, 0.075 if shrub else 0.055))
    # Ferns and climbing foliage spill over the fractured shelves. One mesh holds the individual pointed leaflets.
    leaves, leaf_faces = [], []
    for k in (2, 4, 6, 8, 10, 12, 14):
        for j in range(12):
            x = rng.uniform(u[2], u[-3])
            if abs(x - lip[0]) < 2.1:
                continue
            base = on_row(x, k) + np.r_[V * 0.16, 0.10]
            for n in range(7):
                angle = rng.uniform(0, 2 * np.pi)
                tangent = U * np.cos(angle) + V * np.sin(angle)
                perp = np.r_[-tangent[1], tangent[0], 0.0]
                size = rng.uniform(0.35, 1.16)
                for level in range(1, 7):
                    t = level / 7.0
                    mid = base + np.r_[tangent * size * t, size * (0.45 * np.sin(t * np.pi) - 0.48 * t * t)]
                    for sign in (-1, 1):
                        tip = mid + sign * perp * size * 0.27 * (1 - 0.72 * t) + np.r_[tangent * 0.17, 0.07]
                        width = np.r_[tangent * 0.054, 0.0]
                        n0 = len(leaves)
                        leaves.extend([mid - width, mid + width, tip])
                        leaf_faces.append((n0, n0 + 1, n0 + 2))
    decor.append(
        (trimesh.Trimesh(vertices=leaves, faces=leaf_faces, process=False), (0.265, 0.375, 0.228), 0.17)
    )
    # Two small timber lookouts bracket the water in the November street view.
    for x, k, size in [(-130.6, 8, 4.55), (-110.4, 13, 3.85)]:
        point = on_row(x, k)
        base = point[2] + 0.59
        h = 2.82

        def pt(a, b, z):
            return np.r_[point[:2] + a * U + b * V, z]

        def block(a, b, z, w, d, ht):
            mesh = sdk.rotate_z(sdk.box(w, d, ht), 19.91)
            return sdk.translate(mesh, *pt(a, b, z + ht / 2))

        decor.append((block(0, 0, base - 0.44, size + 0.20, size * 0.85, 0.44), (0.43, 0.38, 0.31), 0.08))
        for a in (-1, 1):
            for b in (-1, 1):
                foot = pt(a * size * 0.35, b * size * 0.29, base)
                decor.append((sdk.cylinder(0.12, h, 8, foot), (0.39, 0.255, 0.18), 0.245))
                decor.append((sdk.cylinder(0.19, 2.8, 8, foot - [0, 0, 2.8]), (0.43, 0.40, 0.33), 0.1))
        for side in (-1, 1):
            decor.append(
                (
                    block(side * size * 0.36, 0, base + 0.91, 0.12, size * 0.61, 0.09),
                    (0.46, 0.32, 0.21),
                    0.15,
                )
            )
        perimeter = np.array(
            [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1]]
        )
        eaves = [pt(a * size * 0.60, b * size * 0.52, base + h + 0.22 * abs(a * b)) for a, b in perimeter]
        crown = [pt(a * size * 0.18, b * 0.12, base + h + 1.28) for a, b in perimeter]
        for a, b, c, d in zip(eaves, eaves[1:], crown, crown[1:]):
            decor.append(
                (
                    trimesh.Trimesh(vertices=[a, b, c, d], faces=[[0, 1, 3], [0, 3, 2]], process=False),
                    (0.37, 0.36, 0.32),
                    0.13,
                )
            )
            decor.append((sdk.beam(a, b, 0.09, 0.105), (0.94, 0.69, 0.30), 0.86))
        decor.append((sdk.beam(crown[0], crown[2], 0.15, 0.16), (0.73, 0.58, 0.35), 0.56))

    # Narrow threads peel off the ledges; the rock is visible between streams.
    water_pos, water_faces, water_col = [], [], []
    for n in range(23):
        offset = (n - 11) * 0.155 + 0.13 * np.sin(n * 1.8)
        half = 0.019 + 0.045 * rng.uniform(0.56, 1.52)
        start = 2 if n not in (0, 1, 12) else 5
        end = 16 if n % 5 else 13
        section = []
        for k in range(start, end + 1):
            f = (k - start) / max(1.0, end - start)
            drift = (
                0.78 * np.sin(k * 0.33 + n * 0.08)
                + 0.31 * np.sin(k * 0.71 + n * 0.29)
                + 0.38 * np.tanh(offset) * np.sin(k * 0.42)
            )
            centre = lip[0] + offset * (0.62 + 0.38 * f) + drift
            section.extend(
                [
                    on_row(centre + sign * half * (0.74 + 0.45 * f), k) + np.r_[V * 0.18, 0.17]
                    for sign in (-1, 1)
                ]
            )
        old = len(water_pos)
        water_pos.extend(section)
        water_col.extend(
            [[0.66 + 0.13 * (n % 3), 0.78 + 0.06 * (n % 2), 0.77 + 0.055 * (n % 3)]] * len(section)
        )
        for j in range(0, len(section) - 2, 2):
            water_faces.extend([(old + j, old + j + 1, old + j + 3), (old + j, old + j + 3, old + j + 2)])
    water = [np.array(water_pos), np.array(water_faces), np.array(water_col), np.zeros(len(water_pos))]
    return Polygon(boundary), rock, decor, water


def lookout_walk(network):
    """The mapped upper walkway crosses above the cleft. Fit its own deck, posts and rails to its grade."""
    parts = []
    wood = (0.395, 0.295, 0.222)
    stone = (0.45, 0.44, 0.415)
    for p in network.profiles:
        if p.way["id"] != 1418261460:
            continue
        station = (p.xy - ORIGIN) @ U
        use = np.flatnonzero((station > -148) & (station < -94))
        if len(use) < 2:
            continue
        for side in (-1, 1):
            edge = np.column_stack([p.xy + side * p.width * 0.49 * p.right, p.z])
            for a, b in zip(use[:-1], use[1:]):
                if b != a + 1:
                    continue
                for level, width, depth, tint in (
                    (-0.16, 0.22, 0.31, stone),
                    (0.64, 0.075, 0.075, wood),
                    (1.05, 0.11, 0.10, wood),
                ):
                    parts.append(
                        (
                            sdk.beam(edge[a] + [0, 0, level], edge[b] + [0, 0, level], width, depth),
                            tint,
                            0.07,
                        )
                    )
            along = p.along[use]
            for s in np.arange(along[0], along[-1] + 0.01, 1.95):
                at = np.array([np.interp(s, along, c) for c in edge[use].T])
                parts.append((sdk.cylinder(0.058, 1.09, 6, at), wood, 0.08))
        for s in np.arange(along[0] + 1.0, along[-1], 8.4):
            c = np.array([np.interp(s, along, axis) for axis in np.column_stack([p.xy[use], p.z[use]]).T])
            # The path predates the high-resolution cliff. Footings descend into the bedrock.
            parts.append((sdk.cylinder(0.22, 8.05, 8, c - [0, 0, 8.15]), stone, 0.04))
    return parts
