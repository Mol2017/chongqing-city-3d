"""The inhabited sandstone slope between Cangbai Road, Daijia Lane and the river."""

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

from .. import sdk
from ..road_details import Batch, cut_terrain
from . import hongya_frontage as site, hongya_street

# Surveyed branches of the switchback west of the main building, including its upper rim path.
DAIJIA_PATHS = set(range(1418261450, 1418261471)) | {809713511}
WOOD = (0.50, 0.335, 0.195)
RAIL = (0.405, 0.266, 0.165)
STONE = (0.492, 0.465, 0.398)
PAVING = (0.595, 0.565, 0.486)


def local(points):
    return (points - site.ORIGIN) @ np.column_stack([site.U, site.V])


def xyz(q, z):
    return np.column_stack([q, z])


def path_samples(path, every):
    s = np.linspace(0, path.along[-1], max(2, int(np.ceil(path.along[-1] / every)) + 1))
    q = np.column_stack([np.interp(s, path.along, col) for col in path.xy.T])
    n = np.column_stack([np.interp(s, path.along, col) for col in path.right.T])
    n /= np.maximum(0.001, np.linalg.norm(n, axis=1))[:, None]
    return s, q, n, np.interp(s, path.along, path.z)


def shell(batch, mesh, color, glow=0.0):
    batch.add(mesh.vertices, mesh.faces, color, glow)


def sculpture(g, terrain, paths, footings, ravine, openings):
    # Rows trace individual beds around the bluff. Close spacing in plan marks the steep faces.
    u = np.linspace(-325.0, 114.0, 185)
    t = np.array(
        [
            0,
            0.065,
            0.105,
            0.124,
            0.20,
            0.223,
            0.293,
            0.317,
            0.382,
            0.401,
            0.49,
            0.516,
            0.595,
            0.617,
            0.70,
            0.727,
            0.80,
            0.824,
            0.905,
            0.93,
            1.0,
        ]
    )
    drop = np.array(
        [
            0,
            0.029,
            0.051,
            0.163,
            0.186,
            0.277,
            0.30,
            0.395,
            0.411,
            0.493,
            0.53,
            0.596,
            0.621,
            0.698,
            0.729,
            0.805,
            0.823,
            0.892,
            0.918,
            0.962,
            1.0,
        ]
    )
    inland = np.interp(
        u,
        [-325, -270, -210, -155, -95, -62, 40, 114],
        [-20, -21, -37, -46, -48, -39, -33, -32],
    )
    river = np.interp(
        u,
        [-325, -275, -198, -137, -103, -92, 94, 114],
        [58, 53, 43, 34, 33, 15.10, 15.10, 22],
    )
    bend = np.sin(t[:, None] * np.pi) * (
        1.6 * np.sin(u * 0.078 + t[:, None] * 1.2)
        + 0.75 * np.cos(u * 0.21 - t[:, None] * 1.8)
    )
    vs = inland + t[:, None] * (river - inland) + bend
    us = np.broadcast_to(u, vs.shape)
    q = site.xy(us, vs)
    rim = site.graded_rim(
        g, terrain, np.r_[q.min(axis=(0, 1)) - 3, q.max(axis=(0, 1)) + 3]
    )
    ground = rim(q.reshape(-1, 2)).reshape(vs.shape)
    seam = np.minimum.reduce(
        [
            np.clip((us - u[0]) / 13, 0, 1),
            np.clip((u[-1] - us) / 14, 0, 1),
            np.clip((vs - inland) / 4, 0, 1),
            np.clip((river - vs) / 3, 0, 1),
        ]
    )
    # The adjoining waterfall keeps its independent, surveyed lip and sealed perimeter.
    around_falls = np.clip(np.maximum(-135 - us, us + 105) / 7, 0, 1)
    seam *= np.maximum(around_falls, np.clip(np.maximum(-10 - vs, vs - 33.2) / 5, 0, 1))
    west = ground[0] * (1 - drop[:, None]) + ground[-1] * drop[:, None]
    west += (
        1.05 * np.sin(us * 0.14 + vs * 0.063) + 0.46 * np.sin(us * 0.41 - vs * 0.09)
    ) * np.sin(t[:, None] * np.pi)
    core = site.LANDMARK_DATUM + site.bearing_height(us, vs)
    join = np.clip((us + 111) / 17, 0, 1)
    z = west * (1 - join) + core * join
    # The rock carries the houses along the crest. The exposed ends of its beds reach
    # their foundations then drop towards the footpaths cut across the slope.
    pts = shapely.points(q.reshape(-1, 2))
    for footprint, level in footings:
        dist = shapely.distance(footprint, pts).reshape(z.shape)
        buttress = (
            level
            - 0.38
            - 0.98 * dist
            - 1.85 * np.minimum(1, np.floor(dist / 3.8) * 0.48)
        )
        z = np.maximum(z, buttress)
    # Excavate beneath public paths. The structural walk deck and its posts span each bench.
    corridors = []
    for p in paths:
        _, coords, _, hz = path_samples(p, 1.3)
        clearance = 1.05 if p.way["id"] in DAIJIA_PATHS else 0.38
        corridors.append(
            np.column_stack(
                [coords, hz - clearance, np.full(len(hz), p.width * 0.5 + 0.4)]
            )
        )
    samples = np.vstack(corridors)
    distances, nearest = cKDTree(samples[:, :2]).query(q.reshape(-1, 2), k=6)
    near = samples[nearest]
    cap = np.min(
        near[:, :, 2] + 1.4 * np.maximum(0, distances - near[:, :, 3]), axis=1
    ).reshape(z.shape)
    z = ground + seam * (np.minimum(z, cap) - ground)
    p = np.dstack([q, z])
    ind = np.arange(z.size).reshape(z.shape)
    a, b, c, d = (
        ind[:-1, :-1].ravel(),
        ind[:-1, 1:].ravel(),
        ind[1:, 1:].ravel(),
        ind[1:, :-1].ravel(),
    )
    f = np.vstack([np.stack([a, b, c], axis=1), np.stack([a, c, d], axis=1)])
    gradient = np.gradient(z, axis=0) / np.maximum(0.5, np.gradient(vs, axis=0))
    steep = np.clip((-gradient - 0.24) / 1.32, 0, 1)
    growth = np.clip(
        0.45
        + 0.28 * np.cos(us * 0.14 + vs * 0.10)
        + 0.28 * np.sin(us * 0.24 - vs * 0.08),
        0,
        1,
    )
    ledge = np.array([0.386, 0.411, 0.288]) * (0.85 + 0.31 * growth[:, :, None])
    face = np.array([0.515, 0.453, 0.363])
    colors = ledge * (1 - steep[:, :, None]) + face * steep[:, :, None]
    colors *= (1 + 0.055 * np.cos(us * 0.42 + vs * 0.32))[:, :, None]
    edge = np.vstack([q[0], q[1:, -1], q[-1, -2::-1], q[-2:0:-1, 0]])
    domain = Polygon(edge)
    mesh = (p.reshape(-1, 3), f, colors.reshape(-1, 3), np.full(z.size, 0.06))
    # Use the rendered triangles for planting and post shoes, including the seam against the older DEM.
    surface = site.graded_rim(g, mesh, domain.bounds)
    return domain, cut_terrain(mesh, [ravine, *openings]), surface


def retaining_walls(batch, footings, surface):
    # Fill the exposed downhill side when a public stair cuts below a building's rock footing.
    built = []
    for polygon, level in footings:
        if any(polygon.centroid.distance(prev.centroid) < 0.25 for prev in built):
            continue
        built.append(polygon)
        for ring in (polygon.exterior, *polygon.interiors):
            s = np.linspace(0, ring.length, int(np.ceil(ring.length / 1.4)) + 1)
            q = shapely.get_coordinates(shapely.line_interpolate_point(ring, s))
            low = surface(q) - 0.48
            keep = (low[:-1] < level + 0.05) | (low[1:] < level + 0.05)
            if keep.any():
                batch.band(
                    xyz(q, np.minimum(low, level + 0.09)),
                    xyz(q, np.full(len(q), level + 0.11)),
                    (0.455, 0.419, 0.352),
                    0.055,
                    keep,
                )


def rock_ledges(mesh, surface, domain, ravine, obstacles, walks):
    """Short exposed beds end in irregular, undercut noses along the western bluff."""
    rng = np.random.default_rng(20416)
    pos, faces, colors, glow = mesh
    vertices = [pos]
    indices = [faces]
    paint = [colors]
    count = len(pos)
    ring = np.array(
        [
            [-1, -0.37],
            [-0.61, -0.85],
            [0.57, -0.71],
            [1, -0.14],
            [0.88, 0.59],
            [0.41, 0.95],
            [-0.56, 0.88],
            [-0.93, 0.44],
        ]
    )
    ix = np.arange(len(ring))
    jj = np.roll(ix, -1)
    sides = np.column_stack([ix, jj, jj + 8, ix, jj + 8, ix + 8]).reshape(-1, 3)
    top = np.column_stack([np.full(8, 16), ix + 8, jj + 8])
    for u, v in zip(rng.uniform(-308, -92, 310), rng.uniform(-32, 46, 310)):
        length, depth = rng.uniform(2.1, 5.4), rng.uniform(1.2, 2.65)
        crest = ring * rng.uniform(0.88, 1.10, (8, 1)) * [length, depth]
        q = site.xy(u + crest[:, 0], v + crest[:, 1])
        shape = Polygon(q)
        if (
            not domain.contains(shape)
            or shape.intersects(ravine)
            or len(obstacles.query(shape, predicate="intersects"))
            or len(walks.query(shape, predicate="intersects"))
        ):
            continue
        ledge = (
            surface(q)
            + 0.20
            + np.clip(crest[:, 1] / depth + 0.45, 0, 1) * rng.uniform(0.68, 1.46)
        )
        toe = q - site.V * 0.26
        low = xyz(toe, surface(toe) - 0.52)
        p = np.vstack([low, xyz(q, ledge), [*q.mean(axis=0), ledge.mean() + 0.30]])
        tint = np.array([0.526, 0.465, 0.374]) * rng.uniform(0.87, 1.08)
        vertices.append(p)
        indices.append(np.vstack([sides, top]) + count)
        count += len(p)
        paint.append(
            np.tile(tint, (len(p), 1)) * np.r_[np.full(8, 0.77), np.ones(9)][:, None]
        )
    return (
        np.vstack(vertices),
        np.vstack(indices),
        np.vstack(paint),
        np.r_[glow, np.full(count - len(pos), 0.06)],
    )


def walkways(batch, paths, surface):
    lamps = []
    for p in paths:
        if p.way["id"] not in DAIJIA_PATHS:
            continue
        _, q, n, z = path_samples(p, 1.5)
        uv = local(q)
        keep = (uv[:, 0] > -317) & (uv[:, 0] < -91) & (uv[:, 1] > -40)
        side = n * (p.width / 2 - 0.12)
        left, right = xyz(q - side, z + 0.20), xyz(q + side, z + 0.20)
        valid = keep[1:] & keep[:-1]
        if not valid.any():
            continue
        # The dark subdeck is visible only in the narrow joints between weathered boards.
        batch.band(left - [0, 0, 0.025], right - [0, 0, 0.025], RAIL, 0.05, valid)
        steps = p.way["class"] == "steps"
        _, q2, n2, h2 = path_samples(p, 0.34 if steps else 0.24)
        axis = local(q2)
        inside = (axis[:, 0] > -317) & (axis[:, 0] < -91) & (axis[:, 1] > -40)
        width = p.width / 2 - 0.13
        a, b = q2 - n2 * width, q2 + n2 * width
        h0 = np.maximum(h2[:-1], h2[1:]) if steps else h2[:-1]
        h1 = h0 if steps else h2[1:]
        l0, l1 = xyz(a[:-1], h0 + 0.20), xyz(a[1:], h1 + 0.20)
        r0, r1 = xyz(b[:-1], h0 + 0.20), xyz(b[1:], h1 + 0.20)
        boards = np.stack(
            [
                0.98 * l0 + 0.02 * l1,
                0.98 * r0 + 0.02 * r1,
                0.98 * r1 + 0.02 * r0,
                0.98 * l1 + 0.02 * l0,
            ],
            axis=1,
        )
        tone = np.random.default_rng(p.way["id"]).integers(0, 5, len(boards))
        for j, weathering in enumerate((0.88, 0.94, 1.0, 1.06, 1.12)):
            verts = boards[inside[:-1] & inside[1:] & (tone == j)].reshape(-1, 3)
            if not len(verts):
                continue
            idx = np.arange(len(verts)).reshape(-1, 4)
            batch.add(
                verts,
                idx[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3),
                tuple(weathering * np.array(WOOD)),
                0.055,
            )
        for flank in (left, right):
            batch.band(flank - [0, 0, 0.34], flank, RAIL, 0.052, valid)
            for h in (0.52, 1.05):
                rail = flank + [0, 0, h]
                batch.band(rail - [0, 0, 0.10], rail + [0, 0, 0.025], RAIL, 0.09, valid)
                shift = np.column_stack([n * 0.095, np.zeros(len(n))])
                batch.band(
                    rail + [0, 0, 0.025],
                    rail + [0, 0, 0.025] + shift,
                    WOOD,
                    0.09,
                    valid,
                )
            for i in np.flatnonzero(keep)[::2]:
                foot = flank[i]
                shell(
                    batch,
                    sdk.cylinder(0.063, 1.10, 6, foot - [0, 0, 0.025]),
                    RAIL,
                    0.065,
                )
            for i in np.flatnonzero(keep)[2::7]:
                foot = flank[i]
                bottom = surface(foot[:2])[0] - 0.46
                if foot[2] - bottom > 0.36:
                    shell(
                        batch,
                        sdk.cylinder(0.19, foot[2] - bottom, 7, (*foot[:2], bottom)),
                        STONE,
                    )
        # Lamps fasten to the outside rail, leaving the path clear.
        for i in np.flatnonzero(keep)[5::13]:
            pt = right[i] + [0, 0, 0.91]
            shell(batch, sdk.box(0.14, 0.14, 0.11, pt), (0.91, 0.76, 0.49), 0.82)
            if all(np.linalg.norm(pt - other) > 14 for other in lamps):
                lamps.append(pt)
    return np.round(lamps, 3).tolist()


def upper_landing(batch, paths):
    # Join the river edge of the mapped upper sidewalk to the landmark's roof street.
    path = next(p for p in paths if p.way["id"] == 1416968847)
    _, q, n, h = path_samples(path, 1.8)
    uv = local(q)
    along = uv[:, 0]
    order = np.argsort(along)
    inside = (along[order] >= -62) & (along[order] <= 94)
    order = order[inside]
    walk_normal = n[order] * np.sign(n[order] @ site.V)[:, None]
    back = q[order] + walk_normal * (path.width / 2 - 0.15)
    u = local(back)[:, 0]
    front = site.xy(u, -26.5)
    edge = xyz(front, site.LANDMARK_DATUM + site.upper_street(u) + 0.32)
    curb = xyz(back, h[order] + 0.13)
    batch.band(curb, edge, PAVING, 0.053)
    batch.band(edge - [0, 0, 0.56], edge, STONE, 0.045)
    for i in range(2, len(edge) - 1, 4):
        batch.band(
            np.stack([curb[i], edge[i]]),
            np.stack([curb[i], edge[i]]) + np.r_[site.U * 0.035, 0.012],
            (0.43, 0.419, 0.373),
            0.045,
        )
    # East of the open slip road a pedestrian can walk straight from the carriageway kerb
    # to the balcony. West of that junction the ramp continues below the sidewalk.
    road = next(p for p in paths if p.way["id"] == 59146722)
    _, q, n, h = path_samples(road, 1.5)
    order = np.argsort(local(q)[:, 0])
    shore = n[order] * np.sign(n[order] @ site.V)[:, None]
    lip = q[order] + shore * (road.width / 2 + 0.12)
    axis = local(lip)[:, 0]
    mask = (u >= 41) & (u <= 92)
    landward = xyz(
        np.stack([np.interp(u[mask], axis, col) for col in lip.T], axis=1),
        np.interp(u[mask], axis, h[order]) + 0.12,
    )
    walkway = xyz(back[mask] - (path.width - 0.30) * walk_normal[mask], curb[mask, 2])
    batch.band(landward, walkway, PAVING, 0.05)
    # Shade trees and places to sit make the upper city's continuous public balcony legible.
    crown = sdk.sphere(1, subdivisions=2)
    for i, u0 in enumerate((-48, -28, -4, 23, 43, 70, 86)):
        z0 = site.LANDMARK_DATUM + site.upper_street(u0) + 0.36
        foot = np.r_[site.xy(u0, -25.2), z0]
        shell(batch, sdk.cylinder(1.43, 0.34, 16, foot - [0, 0, 0.12]), STONE, 0.05)
        shell(
            batch,
            sdk.cylinder(1.23, 0.08, 16, foot + [0, 0, 0.20]),
            (0.30, 0.286, 0.207),
            0.035,
        )
        shell(
            batch,
            sdk.cylinder(0.15, 3.35, 8, foot + [0, 0, 0.20]),
            (0.34, 0.29, 0.21),
            0.045,
        )
        for j, angle in enumerate(np.arange(9) * 2.4 + i):
            reach = 1.52 if j < 6 else 0.78
            off = np.array(
                [
                    np.cos(angle) * reach,
                    np.sin(angle) * reach,
                    3.42 + 0.13 * j + 0.19 * np.sin(angle * 2),
                ]
            )
            if j < 6:
                shell(
                    batch,
                    sdk.beam(foot + [0, 0, 2.15], foot + off, 0.13, 0.15),
                    (0.34, 0.29, 0.21),
                    0.045,
                )
            shape = 1 + 0.13 * np.sin(crown.vertices @ [6.7, 2.1, 4.9] + angle)
            batch.add(
                foot + off + crown.vertices * shape[:, None] * [1.21, 1.29, 0.86],
                crown.faces,
                ((0.245, 0.348, 0.216), (0.292, 0.388, 0.229), (0.329, 0.416, 0.249))[
                    j % 3
                ],
                0.035,
            )
        for dz, wid in ((0.48, 0.47), (0.83, 0.11)):
            seat = foot + np.r_[site.V * 2.0, dz]
            shell(
                batch,
                sdk.beam(
                    seat - np.r_[site.U * 1.5, 0],
                    seat + np.r_[site.U * 1.5, 0],
                    wid,
                    0.14,
                ),
                WOOD,
                0.055,
            )
        for along in (-1.14, 1.14):
            shell(
                batch,
                sdk.cylinder(
                    0.082, 0.51, 7, foot + np.r_[site.V * 2.0 + site.U * along, 0]
                ),
                RAIL,
            )


def shelters(batch, paths, surface, obstacles):
    """Two roofed landings reached directly from the switchback, with posts down to rock."""
    roofs = (0.35, 0.35, 0.30)
    for way, station in [(1418261460, -195), (1418261470, -267)]:
        path = next(p for p in paths if p.way["id"] == way)
        _, q, n, z = path_samples(path, 2.0)
        uv = local(q)
        for i in np.argsort(abs(uv[:, 0] - station)):
            if abs(uv[i, 0] - station) > 45:
                break
            river = n[i] * np.sign(n[i] @ site.V)
            along = np.array([river[1], -river[0]])
            origin = q[i] + river * (path.width / 2 + 1.72)
            h = z[i] + 0.21

            def at(x, y, dz=0, origin=origin, along=along, river=river, h=h):
                return np.r_[origin + along * x + river * y, h + dz]

            footprint = Polygon(
                [
                    at(a, b)[:2]
                    for a, b in [
                        (-3.55, -1.88),
                        (3.55, -1.88),
                        (3.55, 1.88),
                        (-3.55, 1.88),
                    ]
                ]
            )
            if len(obstacles.query(footprint, predicate="intersects")):
                continue
            for dy, dz, color in [(1.76, -0.16, WOOD), (1.82, -0.41, RAIL)]:
                batch.band(
                    np.stack([at(-3.2, -dy, dz), at(3.2, -dy, dz)]),
                    np.stack([at(-3.2, dy, dz), at(3.2, dy, dz)]),
                    color,
                    0.07,
                )
            for a in (-2.85, 2.85):
                for b in (-1.47, 1.47):
                    foot = at(a, b)
                    bottom = min(surface(foot[:2])[0] - 0.42, h - 0.58)
                    shell(
                        batch,
                        sdk.cylinder(0.19, h - bottom, 8, (*foot[:2], bottom)),
                        STONE,
                        0.04,
                    )
                    shell(
                        batch,
                        sdk.cylinder(0.136, 2.86, 8, foot - [0, 0, 0.18]),
                        WOOD,
                        0.10,
                    )
                    shell(
                        batch,
                        sdk.beam(
                            at(a, b, 1.88), at(a - np.sign(a) * 0.68, b, 2.64), 0.14
                        ),
                        RAIL,
                        0.07,
                    )
            for b in (-2.12, 2.12):
                eave = np.stack(
                    [
                        at(x, b, 2.57 + (0.13 if abs(x) > 3 else 0))
                        for x in (-3.65, -2.83, 2.83, 3.65)
                    ]
                )
                ridge = np.stack([at(x, 0, 3.78) for x in (-3.65, -2.83, 2.83, 3.65)])
                batch.band(eave, ridge, roofs, 0.04)
                batch.band(eave - [0, 0, 0.16], eave, WOOD, 0.11)
            shell(
                batch, sdk.beam(at(-3.46, 0, 3.8), at(3.46, 0, 3.8), 0.16), roofs, 0.06
            )
            for hrail in (0.48, 0.98):
                shell(
                    batch,
                    sdk.beam(at(-3.16, 1.75, hrail), at(3.16, 1.75, hrail), 0.10),
                    RAIL,
                    0.08,
                )
            shell(
                batch,
                sdk.beam(at(-2.48, 1.18, 0.45), at(2.48, 1.18, 0.45), 0.46, 0.13),
                WOOD,
                0.06,
            )
            break


def plants(batch, surface, corridors, obstacles, ravine, domain):
    rng = np.random.default_rng(71045)
    # The west escarpment has groups of broadleaf trees interspersed with bare rock and low ground cover.
    u = rng.uniform(-319, -91, 4700)
    v = rng.uniform(-45, 55, len(u))
    q = site.xy(u, v)
    points = shapely.points(q)
    allowed = shapely.contains(domain.buffer(-1), points) & ~shapely.intersects(
        ravine.buffer(0.8), points
    )
    hit, _ = corridors.query(points, predicate="intersects")
    allowed[hit] = False
    hit, _ = obstacles.query(points, predicate="intersects")
    allowed[hit] = False
    q = q[allowed]
    uv = local(q)
    z = surface(q)
    density = (
        0.47
        + 0.22 * np.sin(uv[:, 0] * 0.073 + uv[:, 1] * 0.12)
        + 0.24 * np.cos(uv[:, 1] * 0.24 - uv[:, 0] * 0.061)
    )
    sphere = sdk.sphere(1, subdivisions=1)
    base = sphere.vertices
    faces = sphere.faces
    greens = [
        (0.213, 0.325, 0.201),
        (0.263, 0.370, 0.226),
        (0.315, 0.412, 0.241),
        (0.352, 0.433, 0.265),
    ]
    for i in np.flatnonzero(rng.random(len(q)) < density):
        tree = rng.random() < 0.28
        if tree and (
            len(obstacles.query(shapely.Point(q[i]), predicate="dwithin", distance=3.2))
            or len(
                corridors.query(shapely.Point(q[i]), predicate="dwithin", distance=2.2)
            )
        ):
            tree = False
        size = rng.uniform(2.6, 5.7) if tree else rng.uniform(0.68, 1.58)
        center = np.r_[q[i], z[i]]
        trunk = size * (1.04 if tree else 0.12)
        if tree:
            shell(
                batch,
                sdk.cylinder(size * 0.075, trunk + 1.2, 7, center - [0, 0, 0.56]),
                (0.332, 0.292, 0.213),
            )
        for j, angle in enumerate((0.1, 2.42, 4.58)):
            radius = size * (0.63, 0.77, 0.63)[j]
            offset = np.r_[
                np.cos(angle + i) * size * 0.38,
                np.sin(angle + i) * size * 0.38,
                trunk + size * (0.13 + j * 0.15),
            ]
            batch.add(
                center + offset + base * [radius, radius * 0.87, radius * 0.72],
                faces,
                greens[(i + j) % 4],
                0.035,
            )

    # In the river photograph, broadleaf crowns frame the feet of the white houses.
    # Keep the taller trees off the stair landings and clear the mapped footpaths.
    bank_trees = [
        (-145.0, 33.2, 2.5), (-149.0, 34.0, 3.4), (-153.0, 35.2, 3.0),
        (-157.0, 36.8, 2.3), (-161.0, 37.2, 2.25), (-165.0, 38.0, 2.5),
        (-169.0, 38.0, 1.9), (-173.0, 38.4, 2.0), (-177.0, 38.8, 1.9),
        (-181.0, 39.2, 1.8), (-185.0, 39.2, 1.3), (-197.0, 40.4, 1.15),
        (-205.0, 28.0, 1.2), (-209.0, 41.6, 3.15),
    ]
    detailed = sdk.sphere(1, subdivisions=2)
    for j, (u, v, reach) in enumerate(bank_trees):
        q = site.xy(u, v)
        root = shapely.Point(q)
        if (
            not domain.covers(root)
            or obstacles.query(root, predicate="dwithin", distance=reach).size
            or corridors.query(root, predicate="dwithin", distance=reach).size
        ):
            continue
        foot = float(surface(q)[0]) - 0.18
        fork = np.r_[q, foot + reach * 1.18]
        shell(batch, sdk.beam(np.r_[q, foot], fork, reach * 0.105), (0.35, 0.31, 0.23), 0.10)
        for k, a in enumerate(np.arange(5) * 2.40 + j):
            spread = reach * (0.19 if k == 0 else 0.51)
            tip = fork + [spread * np.cos(a), spread * np.sin(a), reach * (0.50 + 0.27 * np.cos(a))]
            shell(batch, sdk.beam(fork, tip, reach * 0.056), (0.39, 0.34, 0.25), 0.12)
            radius = reach * (0.55 + 0.07 * np.sin(j + k))
            texture = 1 + 0.09 * np.sin(detailed.vertices @ [13.5, 7.0, 18.6] + j + k)
            leaves = tip + detailed.vertices * texture[:, None] * [radius, radius * 0.96, radius * 0.81]
            batch.add(leaves, detailed.faces, greens[(j + k) % 4], 0.08)


def build(g, terrain, network, obstacles, footings, ravine, openings, metadata=None):
    # Retain only roads and walks in this part of the riverbank; buried routes have their own geometry.
    paths = []
    for p in network.profiles:
        if p.way["tunnel"]:
            continue
        uv = local(p.xy)
        if (
            uv[:, 0].max() >= -335
            and uv[:, 0].min() <= 120
            and uv[:, 1].max() >= -80
            and uv[:, 1].min() <= 76
        ):
            paths.append(p)
    domain, mesh, surface = sculpture(g, terrain, paths, footings, ravine, openings)
    details = Batch()
    retaining_walls(details, footings, surface)
    lamps = walkways(details, paths, surface)
    upper_landing(details, paths)
    shelters(details, paths, surface, obstacles)
    corridors = shapely.STRtree(
        [shapely.LineString(p.xy).buffer(p.width / 2 + 0.45) for p in paths]
    )
    mesh = rock_ledges(mesh, surface, domain, ravine, obstacles, corridors)
    planting_domain = domain
    if {831047039, 809713506, 1416968843, 672167671}.issubset(p.way["id"] for p in paths):
        grading = site.graded_rim(g, terrain, domain.bounds)

        def street_surface(q):
            z = grading(q)
            inside = shapely.intersects_xy(domain, *q.T)
            if inside.any():
                z[inside] = surface(q[inside])
            return z

        street_cuts, entrance_lamps, frontage = hongya_street.build(details, paths, street_surface)
        if metadata is not None:
            metadata["streetFrontage"] = frontage
        mesh = cut_terrain(mesh, street_cuts)
        openings.extend(street_cuts)
        lamps.extend(entrance_lamps)
        planting_domain = domain.difference(shapely.union_all(street_cuts))
    plants(details, surface, corridors, obstacles, ravine, planting_domain)
    return domain, mesh, details.parts(), lamps
