"""Complete the raised street kerbs with footways and retaining faces.

Distances and the planting pattern are visual estimates. Kerbs omitted at
junctions, including drop kerbs, are breaks in the footway by construction.
"""

import numpy as np
import shapely

from . import relief, road_details, sdk
from .road_graph import unit


def material(scene, buffers, key, colors):
    mesh = scene[key]
    v, f = relief.unpack(mesh, buffers)
    chunk, offset, n = mesh["col"]
    rgb = np.frombuffer(buffers[chunk], "u1", n, offset).reshape(-1, 4)[:, :3]
    mask = np.zeros(len(v), dtype=bool)
    for color in colors:
        mask |= (rgb == (np.array(color) * 255).astype("u1")).all(axis=1)
    return v, f[mask[f[:, 0]]]


def bands(faces):
    """Match pairs written by road_details.Batch.band."""
    lookup = set(map(tuple, faces))
    return np.array(
        [(a, b, c, a + 1) for a, b, c in faces if b > a + 1 and c == b + 1 and (a, c, a + 1) in lookup],
        dtype=int,
    ).reshape(-1, 4)


def kerbs(vertices, faces):
    # Exclude vertical faces and the larger portal cornices.
    pairs = bands(faces)
    a, b, c, d = vertices[pairs].transpose(1, 0, 2)
    across = np.stack((b - a, c - d), axis=1)
    widths = np.linalg.norm(across[:, :, :2], axis=2)
    along = (c + d - a - b) * 0.5
    length = np.linalg.norm(along[:, :2], axis=1)
    normal = unit(along[:, [1, 0]] * [1, -1])
    # A kerb is only two quantisation units wide. Reconstruct its outside
    # normal from the long edge, using the cap to choose the correct side.
    sense = (normal[:, None, :] * across[:, :, :2]).sum(axis=2)
    good = (
        (widths.min(axis=1) > 0.085)
        & (widths.max(axis=1) < 0.33)
        & (np.abs(across[:, :, 2]).max(axis=1) < 0.009)
        & (sense.prod(axis=1) > 0.004)
        & (length > 0.36)
        & (length < 8)
        & (abs(along[:, 2]) < 0.21 * length)
    )
    normal *= np.sign(sense.sum(axis=1))[:, None]
    pair = pairs[good][:, [1, 2]]
    direction = normal[good]
    # Mitre bends at the shared vertex. Limit the extension at hairpins.
    ids, index = np.unique(pair, return_inverse=True)
    index = index.reshape(-1, 2)
    total = np.zeros((len(ids), 2))
    for end in index.T:
        np.add.at(total, end, direction)
    vectors = unit(total)[index]
    cosine = (vectors * direction[:, None, :]).sum(axis=2)
    return (
        vertices[pair],
        vectors / np.maximum(0.83, cosine[:, :, None]),
        index,
        length[good],
        cosine.min(axis=1) > 0.78,
    )


def supported_runs(index, good, length):
    # Avoid isolated paving fragments in the middle of junction mouths.
    ix = np.flatnonzero(good)
    if not len(ix):
        return ix
    left = np.r_[True, index[ix[1:], 0] != index[ix[:-1], 1]]
    run = left.cumsum() - 1
    keep = np.bincount(run, weights=length[ix])[run] >= 9
    return ix[keep]


def footways(scene, buffers, kerb, decks, lots, walks):
    edge, normal, links, length, good = kerbs(*kerb)
    near = shapely.STRtree([r[1] for r in lots])
    line = shapely.linestrings(edge[:, :, :2])
    query, d = near.query_nearest(line, return_distance=True, all_matches=False)
    distance = np.empty(len(line))
    distance[query[0]] = d
    # Limit work to inhabited frontages, leave open land and motorway ramps
    # alone. Taper to the neighbour's width where lots pinch the walkway.
    good &= (distance > 1.25) & (distance < 36)
    width = np.full(links.max() + 1, 2.5)
    for end in links.T:
        np.minimum.at(width, end, np.clip(distance - 0.35, 1.0, 2.5))
    outside = edge.copy()
    outside[:, :, :2] += normal * width[links][:, :, None]
    inside = edge.copy()
    inside[:, :, :2] -= normal * 0.035
    inside[:, :, 2] -= 0.014
    outside[:, :, 2] -= 0.042
    quad = np.concatenate((inside, outside[:, ::-1]), axis=1)
    surface = shapely.polygons(quad[:, :, :2])
    good &= shapely.is_valid(surface) & (shapely.area(surface) > length * 0.9)
    # Query the entire strip. A sample at its centre would miss a narrow
    # intersection at one end, or put a retaining wall across a lower road.
    select = np.flatnonzero(good)
    i, j = decks.tree.query(surface[select], predicate="intersects")
    i = select[i]
    good[
        i[
            (decks.high[j] > edge[i, :, 2].min(axis=1) - 11)
            & (decks.low[j] < edge[i, :, 2].max(axis=1) + 0.45)
        ]
    ] = False
    # Keep existing footways, stair landings and dropped crossings open.
    select = np.flatnonzero(good)
    i, j = walks.tree.query(surface[select], predicate="intersects")
    i = select[i]
    good[
        i[
            (walks.high[j] > edge[i, :, 2].min(axis=1) - 7.8)
            & (walks.low[j] < edge[i, :, 2].max(axis=1) + 1.2)
        ]
    ] = False
    select = np.flatnonzero(good)
    z = outside[:, :, 2]
    grade = np.full(z.shape, np.nan)
    rays = np.concatenate(
        (outside[select, :, :2], outside[select, :, :2].mean(axis=1, keepdims=True)), axis=1
    )
    height = relief.ground_height(scene, buffers, rays.reshape(-1, 2)).reshape(-1, 3)
    grade[select] = height[:, :2]
    drop = z - grade
    good &= (drop.min(axis=1) > -0.08) & (drop.max(axis=1) < 7.5)
    good[select] &= (z[select].mean(axis=1) > height[:, 2] - 0.08) & (
        np.abs(height[:, :2].mean(axis=1) - height[:, 2]) < 0.7
    )
    ids = supported_runs(links, good, length)
    if not len(ids):
        return []
    a, b = inside[ids].transpose(1, 0, 2)
    c, d = outside[ids].transpose(1, 0, 2)
    bottom = outside[ids].copy()
    bottom[:, :, 2] = grade[ids] - 0.52
    e, f = bottom.transpose(1, 0, 2)
    batch = road_details.Batch()

    def panel(a, b, c, d, color, mask=None):
        q = np.stack((a, b, c, d), axis=1)
        if mask is not None:
            q = q[mask]
        if len(q):
            faces = 4 * np.arange(len(q))[:, None] + [0, 1, 2, 0, 2, 3]
            batch.add(q.reshape(-1, 3), faces.reshape(-1, 3), color)

    panel(a, b, d, c, (0.69, 0.66, 0.60))
    panel(c, d, f, e, (0.49, 0.46, 0.40))
    # A closed return at each break, and a coping and parapet on drops.
    start = np.r_[True, links[ids[1:], 0] != links[ids[:-1], 1]]
    end = np.r_[start[1:], True]
    wall = (0.52, 0.49, 0.43)
    panel(a, c, e, a + (e - c), wall, start)
    panel(b, d, f, b + (f - d), wall, end)
    high = drop[ids].min(axis=1) > 1.65
    up = np.array([0, 0, 0.95])
    panel(c, d, d + up, c + up, wall, high)
    inset = normal[ids] * 0.21
    rim = outside[ids] + up
    rim[:, :, :2] -= inset
    ca, db = rim.transpose(1, 0, 2)
    panel(c + up, d + up, db, ca, (0.72, 0.70, 0.63), high)
    panel(ca, db, db - up, ca - up, wall, high)
    ends = high & (end | ~np.r_[high[1:], False])
    begins = high & (start | ~np.r_[False, high[:-1]])
    panel(c, c + up, ca, ca - up, wall, begins)
    panel(d, d + up, db, db - up, wall, ends)
    # Plant away from crossings, elevated roads and facades.
    trees = planting(
        scene, batch, edge[ids], outside[ids], distance[ids], drop[ids], start, end, length[ids], decks
    )
    scene["stats"]["streetFit"].update(
        footwayMetres=round(float(length[ids].sum())),
        retainingMetres=round(float(length[ids][high].sum())),
        streetTrees=trees,
    )
    return batch.parts()


def planting(scene, batch, edge, outside, distance, drop, start, end, length, decks):
    # Keep a regular cadence on each continuous run, with the first tree
    # inset from the end. No trunks on short or steep sections.
    along = length.cumsum()
    station = along - np.maximum.accumulate(np.where(start, along - length, 0))
    choose = (
        (station // 18 > (station - length) // 18)
        & ~start
        & ~end
        & (distance > 4.7)
        & (drop.max(axis=1) < 2.2)
        & (length > 2.5)
    )
    pos = (0.25 * edge[choose] + 0.75 * outside[choose]).mean(axis=1)
    i, j = decks.tree.query(shapely.points(pos[:, :2]), predicate="dwithin", distance=1.68)
    safe = clear_tracks(scene, pos)
    safe[i[(decks.high[j] > pos[i, 2] - 2) & (decks.low[j] < pos[i, 2] + 8)]] = False
    pos = pos[safe]
    rng = np.random.default_rng(1981)
    size = rng.uniform(0.78, 1.08, len(pos))
    trees(batch, pos, size, rng)
    return len(pos)


def clear_tracks(scene, pos):
    from scipy.spatial import cKDTree

    tracks = np.vstack(
        [
            np.array(track["path"])[:, 1:4]
            for line in scene["railTransit"]["lines"]
            for track in line["tracks"]
        ]
    )
    return cKDTree(tracks).query(pos + [0, 0, 3.5])[0] > 8


def trees(batch, pos, size, rng):
    def instances(model, centres, scales, color):
        if len(centres):
            v = centres[:, None, :] + model.vertices * scales[:, None, None]
            f = np.arange(len(v))[:, None, None] * len(model.vertices) + model.faces
            batch.add(v.reshape(-1, 3), f.reshape(-1, 3), color)

    instances(sdk.cylinder(0.15, 4.3, 6, base=(0, 0, -0.22)), pos, size, (0.39, 0.31, 0.23))
    model = sdk.sphere(1, subdivisions=1)
    model.vertices *= np.array([1.75, 1.65, 1.98])
    palette = [(0.26, 0.42, 0.28), (0.32, 0.47, 0.28), (0.30, 0.44, 0.30), (0.38, 0.50, 0.31)]
    choice = rng.integers(len(palette), size=len(pos))
    for k, rgb in enumerate(palette):
        mask = choice == k
        instances(model, pos[mask] + size[mask, None] * [0, 0, 4.75], size[mask], rgb)


def ramp_gardens(scene, buffers, decks, walks, lots, station, normal, width, piers):
    """Infer pockets of planting on unoccupied verges around high ramps."""
    from scipy.spatial import cKDTree

    rng = np.random.default_rng(91)
    # Uneven groups to either side of the elevated span. Use the actual
    # graded landing height rather than the deck height for the trunks.
    source = np.arange(0, len(station), 2)
    side = rng.choice([-1, 1], len(source))
    offset = side * (width[source] * 0.5 + rng.uniform(1.3, 10, len(source)))
    xy = station[source, :2] + normal[source, :2] * offset[:, None]
    z = relief.ground_height(scene, buffers, xy)
    ok = (z > scene["water_level"] + 6) & (station[source, 2] - z > 5)
    pos = np.column_stack((xy, z))[ok]
    ok = clear_tracks(scene, pos)
    p = shapely.points(pos[:, :2])
    footprints = shapely.STRtree([r[1] for r in lots])
    i, j = footprints.query(p, predicate="dwithin", distance=3.6)
    ok[i] = False
    for layer, radius in ((decks, 5.9), (walks, 2.5)):
        i, j = layer.tree.query(p, predicate="dwithin", distance=radius)
        ok[i[(layer.high[j] > pos[i, 2] - 5) & (layer.low[j] < pos[i, 2] + 12)]] = False
    ok &= cKDTree(piers[:, :2]).query(pos[:, :2])[0] > 4
    pos = pos[ok]
    # Suppress close duplicates where two slip roads run side by side.
    tree = cKDTree(pos[:, :2])
    keep = np.ones(len(pos), bool)
    for i, j in sorted(tree.query_pairs(4.4)):
        if keep[i]:
            keep[j] = False
    pos = pos[keep]
    scene["stats"]["streetFit"]["rampTrees"] = len(pos)
    if not len(pos):
        return [], None
    batch = road_details.Batch()
    trees(batch, pos, rng.uniform(0.83, 1.54, len(pos)), rng)

    # Fade grass into the existing terrain vertex colours, retaining the
    # exact heights and night light channel. No floating lawn polygons.
    mesh = scene["terrain"]
    v, _ = relief.unpack(mesh, buffers)
    k, o, n = mesh["col"]
    rgba = np.frombuffer(buffers[k], "u1", n, o).reshape(-1, 4).copy()
    dist = cKDTree(pos).query(v)[0]
    blend = 0.85 * np.clip((9.0 - dist) / 6, 0, 1)[:, None]
    rgba[:, :3] = rgba[:, :3] * (1 - blend) + np.array([87, 117, 72]) * blend
    return batch.parts(), rgba
