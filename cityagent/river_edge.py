"""The waterline shared by the renderer, the natural foreshores and the western extension."""

from collections import Counter

import numpy as np
import shapely
from PIL import Image
from scipy.spatial import cKDTree
from shapely.geometry import box
from shapely.geometry.polygon import orient

from . import river_islands, sdk, theatre

REACH = 48.0


def contact(vertices, faces, level):
    """Cut the finished triangles at the water plane, without tracing map crop edges."""
    z = vertices[:, 2] - level
    wet = z[faces] < 0
    active = wet.any(axis=1) & ~wet.all(axis=1)
    face = faces[active]
    isolated = np.where(
        wet[active].sum(axis=1)[:, None] == 1, wet[active], ~wet[active]
    ).argmax(axis=1)
    corners = face[np.arange(len(face))[:, None], (isolated[:, None] + [0, 1, 2]) % 3]
    a, b = vertices[corners[:, :1]], vertices[corners[:, 1:]]
    t = (level - a[:, :, 2]) / (b[:, :, 2] - a[:, :, 2])
    ends = a[:, :, :2] + (b[:, :, :2] - a[:, :, :2]) * t[:, :, None]
    normal = np.cross(b[:, 0] - a[:, 0], b[:, 1] - a[:, 0])
    grade = np.linalg.norm(normal[:, :2], axis=1) / np.maximum(
        0.00001, abs(normal[:, 2])
    )
    length = np.linalg.norm(ends[:, 1] - ends[:, 0], axis=1)
    keep = length > 0.015
    return ends[keep], np.clip(grade[keep], 0, 1.5)


def bake(level, layers, out):
    """Distance in metres and local slope, sampled from land and masonry (never a pontoon hull)."""
    contacts = [contact(v, f, level) for v, f in layers]
    edges = np.concatenate([edge for edge, _ in contacts])
    grades = np.concatenate([grade for _, grade in contacts])
    lo = np.floor((edges.min(axis=(0, 1)) - REACH - 8) / 4) * 4
    hi = np.ceil((edges.max(axis=(0, 1)) + REACH + 8) / 4) * 4
    # Bound the texture size on mobile GPUs while retaining metre-scale geometry at the shore.
    cell = max(3.25, float(np.max(hi - lo)) / 2048)
    nx, ny = np.ceil((hi - lo) / cell).astype(int)
    delta = edges[:, 1] - edges[:, 0]
    lengths = np.linalg.norm(delta, axis=1)
    counts = np.maximum(1, np.ceil(lengths / 1.5).astype(int))
    ids = np.repeat(np.arange(len(edges)), counts)
    fraction = (
        np.arange(len(ids)) - np.repeat(np.cumsum(counts) - counts, counts) + 0.5
    ) / counts[ids]
    samples = edges[ids, 0] + delta[ids] * fraction[:, None]
    tree = cKDTree(samples)
    atlas = np.zeros((ny, nx, 3), np.uint8)
    atlas[:, :, 0] = 255
    x = lo[0] + (np.arange(nx) + 0.5) * cell
    for start in range(0, ny, 32):
        y = lo[1] + (np.arange(start, min(start + 32, ny)) + 0.5) * cell
        points = np.column_stack([a.ravel() for a in np.meshgrid(x, y)])
        distances, nearest = tree.query(points, distance_upper_bound=REACH + cell)
        near = np.flatnonzero(np.isfinite(distances))
        seg = ids[nearest[near]]
        along = (
            np.einsum("ij,ij->i", points[near] - edges[seg, 0], delta[seg])
            / lengths[seg] ** 2
        )
        closest = edges[seg, 0] + np.clip(along, 0, 1)[:, None] * delta[seg]
        distance = np.linalg.norm(points[near] - closest, axis=1)
        block = atlas[start : start + len(y)].reshape(-1, 3)
        block[near, 0] = np.rint(np.minimum(1, distance / REACH) * 255)
        block[near, 1] = np.rint(grades[seg] * (255 / 1.5))
    Image.fromarray(atlas).save(out, optimize=True)
    return dict(
        file=out.name,
        origin=lo.tolist(),
        size=(np.array([nx, ny]) * cell).tolist(),
        reach=REACH,
    )


def west_rows(west):
    domain = box(west.gx[0], west.gy[0], west.gx[-1], west.gy[-1])
    for land in shapely.get_parts(domain.difference(west.wet)):
        if land.geom_type != "Polygon":
            continue
        ring = orient(land, sign=1).exterior
        for line in theatre.linear_parts(ring.intersection(domain.buffer(-3))):
            if line.length < 80:
                continue
            p, inland, _ = theatre.sample(line, 4.0)
            offsets = np.arange(-28.0, 29.0, 2.0)
            across = p[:, None] + inland[:, None] * offsets[None, :, None]
            z = (
                theatre.ground_height(west, across.reshape(-1, 2)).reshape(
                    across.shape[:2]
                )
                - west.level
            )
            crosses = (z[:, :-1] <= 0) & (z[:, 1:] > 0)
            col = np.argmin(np.where(crosses, abs(offsets[:-1] + 1), np.inf), axis=1)
            row = np.arange(len(p))
            d = offsets[col] - 2 * z[row, col] / np.maximum(
                0.0001, z[row, col + 1] - z[row, col]
            )
            yield (
                "李子坝延伸段",
                p + inland * np.where(crosses.any(axis=1), d, 0)[:, None],
                inland,
                crosses.any(axis=1),
            )


def shingle(banks, west, obstacles, dock_lines, road_profiles):
    """Discontinuous lenses of rounded gravel on low-gradient banks, clear of built frontages."""
    rng = np.random.default_rng(66831)
    detail = river_islands.Mesh()
    counts, stones, clumps = Counter(), 0, 0
    planting = np.random.default_rng(61293)
    leaves, plumes = river_islands.grass_model(72)
    plant_colors = np.array(
        [sdk.hex_color(c) for c in ("#65764c", "#768253", "#92915e", "#778858")]
    )
    # Test the finished, laterally displaced centres against road and apron footprints.
    rights = [
        shapely.LineString(p.xy).buffer(p.width / 2 + 1.2, quad_segs=2)
        for p in road_profiles
        if not p.way["tunnel"]
    ]
    rights.extend(
        shapely.LineString(w["pts"]).buffer(w["width"] / 2 + 1.2, quad_segs=2)
        for w in west.data["streets"]
    )
    rights.extend([dock_lines.buffer(1.6), banks.protected, *banks.revetments])
    rights = shapely.STRtree([*rights, *obstacles.geometries])

    def dry_sites(p, level, low, high):
        z = theatre.ground_height(ground, p)
        if not western:
            p = p + banks.curve.offset(p)
        keep = (z > level + low) & (z < level + high)
        ix = rights.query(shapely.points(p), predicate="intersects")[0]
        keep[ix] = False
        return p[keep], z[keep], keep

    # Shallow pebble shoulders with a six-sided base stay inexpensive even at river level.
    angle = np.arange(6) * np.pi / 3
    outline = np.column_stack((np.cos(angle), np.sin(angle))) * [1.0, 0.72]
    model = (
        np.vstack(
            [
                theatre.xyz(outline, -0.17),
                theatre.xyz(outline * 0.72 + [0.07, -0.03], 0.38),
                [[0.08, 0.06, 0.64]],
            ]
        ),
        np.array(
            [
                tri
                for j in range(6)
                for tri in (
                    (j, (j + 1) % 6, j + 6),
                    ((j + 1) % 6, (j + 1) % 6 + 6, j + 6),
                    (j + 6, (j + 1) % 6 + 6, 12),
                )
            ]
        ),
    )
    colors = np.array(
        [
            sdk.hex_color(c)
            for c in ("#8e8677", "#a19783", "#aaa18e", "#787b70", "#82715e", "#989187")
        ]
    )
    for name, xy, inland, found in [*banks.rows, *west_rows(west)]:
        if name == "江心洲":
            continue
        western = name == "李子坝延伸段"
        ground = west if western else banks.g
        eligible = found & ~shapely.intersects_xy(banks.protected, *xy.T)
        grade = (theatre.ground_height(ground, xy + 7 * inland) - ground.level) / 7
        for i in range(int(rng.integers(3, 12)), len(xy) - 3, 13):
            if not eligible[i] or not 0.045 < grade[i] < 0.82 or rng.random() > 0.76:
                continue
            centre, n = xy[i], inland[i]
            if dock_lines.distance(shapely.Point(centre)) < 18 or len(
                obstacles.query(shapely.Point(centre).buffer(15))
            ):
                continue
            tangent = np.array([n[1], -n[0]])
            total = int(rng.integers(25, 64))
            u = rng.uniform(-1, 1, total)
            v = rng.normal(0, 1, total) * np.sqrt(1 - u * u)
            p = (
                centre
                + np.outer(u * rng.uniform(6.0, 15.0), tangent)
                + np.outer(1.4 + 1.8 * v + 0.9 * u * u, n)
            )
            p, z, keep = dry_sites(p, ground.level, -0.27, 2.65)
            if len(z) < 8:
                continue
            size = rng.uniform(0.20, 0.69, len(z)) * (1 + 0.32 * np.abs(v[keep]))
            scale = np.column_stack(
                [
                    size,
                    size * rng.uniform(0.68, 1.1, len(z)),
                    size * rng.uniform(0.55, 1.0, len(z)),
                ]
            )
            detail.scatter(
                model,
                theatre.xyz(p, z + 0.06),
                scale,
                rng.uniform(0, 2 * np.pi, len(z)),
                colors[rng.integers(len(colors), size=len(z))],
            )
            counts[name] += 1
            stones += len(z)
            if grade[i] > 0.59 or planting.random() > 0.73:
                continue
            # Cane grows above the washed gravel. Plumes only stand above taller clumps.
            sites = (
                centre
                + np.outer(planting.normal(0, 3.9, 22), tangent)
                + np.outer(planting.uniform(4.0, 12.0, 22), n)
            )
            sites, z, _ = dry_sites(sites, ground.level, 0.88, 4.1)
            if not len(z):
                continue
            size = planting.uniform(0.72, 1.56, len(z))
            scales = np.column_stack([size * 1.18, size, size])
            facing = planting.uniform(0, 2 * np.pi, len(z))
            base = theatre.xyz(sites, z - 0.045)
            colors_here = plant_colors[
                planting.integers(len(plant_colors), size=len(z))
            ]
            detail.scatter(leaves, base, scales, facing, colors_here)
            tall = size > 0.98
            detail.scatter(
                plumes,
                base[tall],
                scales[tall],
                facing[tall],
                np.broadcast_to(sdk.hex_color("#b4a984"), (tall.sum(), 3)),
            )
            clumps += len(z)
    return detail.arrays(), {
        "bars": dict(counts),
        "cobbles": stones,
        "grass_clumps": clumps,
    }
