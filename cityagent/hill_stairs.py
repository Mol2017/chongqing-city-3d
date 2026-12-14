"""Give mapped stair streets real risers on the final, road-graded slopes."""

import json

import numpy as np
import shapely

from .ground import DATA
from .road_details import Batch
from .streets import WALK_COLORS
from .skills.shibati import STAIR


def stair_bands(scene, buffers):
    """Match paired triangles in the baked walking ribbons to OSM stair lines.

    Using the finished strips respects clipping at junctions and the replaced
    sections at bridge landings. A paving colour alone also picks up plazas.
    """
    from .relief import unpack

    roads = scene["roads"]
    chunk, offset, count = roads["col"]
    colors = np.frombuffer(buffers[chunk], "u1", count, offset).reshape(-1, 4)
    regular = np.array(WALK_COLORS["steps"])
    is_stone = np.zeros(len(colors), dtype=bool)
    for rgb in (regular, np.array([0.53, 0.51, 0.47])):
        is_stone |= (colors[:, :3] == (rgb * 255).astype("u1")).all(axis=1)
    v, f = unpack(roads, buffers)
    f = f[is_stone[f[:, 0]]]
    # Batch.band writes (a,b,b+1) and (a,b+1,a+1) on each strip.
    faces = {tuple(t) for t in f}
    pairs = [(a, b, b + 1, a + 1) for a, b, c in f if b > a + 1 and c == b + 1 and (a, c, a + 1) in faces]
    quads = v[np.array(pairs, dtype=int).reshape(-1, 4)]
    net = json.loads((DATA / "road_network.json").read_bytes())
    nodes = {n: (x, y) for n, x, y in net["nodes"]}
    ways = {
        key: shapely.LineString([nodes[i] for i in path])
        for key, tags, path in net["ways"]
        if tags.get("highway") == "steps" and not tags.get("tunnel") and not tags.get("conveying")
    }
    tree = shapely.STRtree(list(ways.values()))
    ids = np.array(list(ways))
    centers = (quads[:, [0, 3], :2] + quads[:, [1, 2], :2]) * 0.5
    match = tree.nearest(shapely.points(centers.mean(axis=1)))
    # Check both ends, so a crossing at the midpoint cannot become stairs.
    distance = shapely.distance(tree.geometries[match, None], shapely.points(centers))
    for k in np.flatnonzero(distance.max(axis=1) < 0.32):
        a, b, c, d = quads[k]
        if max(abs(a[2] - b[2]), abs(c[2] - d[2])) > 0.02:
            continue
        if a[2] > c[2]:
            a, b, c, d = c, d, a, b
        rise = d[2] - a[2]
        length = np.linalg.norm((c + d - a - b)[:2]) / 2
        shorter = min(np.linalg.norm((c - b)[:2]), np.linalg.norm((d - a)[:2]))
        if rise < 0.13 or length < 0.55 or not 0.075 < rise / length < 0.76 or shorter < length * 0.60:
            continue
        yield int(ids[match[k]]), np.array([a, b, c, d])


def flights(scene, buffers):
    """Split the rise, estimating step counts from local run and elevation.

    Keep the existing sloping bed below the steps so that coarse tiles can
    still show the route. Taper side faces into that bed at every nosing.
    """
    batch = Batch()
    stairs, routes = 0, set()
    for way, (a, b, c, d) in stair_bands(scene, buffers):
        routes.add(way)
        run = np.linalg.norm((c + d - a - b)[:2]) * 0.5
        n = max(1, min(round((d[2] - a[2]) / 0.16), int(run / 0.26)))
        stairs += n
        l, r = np.linspace(a, d, n + 1), np.linspace(b, c, n + 1)
        # Keep treads above the bed under independent tile quantisation.
        l[:, 2] += 0.038
        r[:, 2] += 0.038
        up = np.array([0, 0, (d[2] - a[2]) / n])
        vertices = np.stack([l[:-1], r[:-1], l[:-1] + up, r[:-1] + up, l[1:], r[1:]], axis=1).reshape(
            -1, 3
        )
        idx = 6 * np.arange(n)[:, None]
        tops = (idx + [2, 3, 5, 2, 5, 4]).reshape(-1, 3)
        sides = (idx + [0, 1, 3, 0, 3, 2, 0, 2, 4, 1, 5, 3]).reshape(-1, 3)
        tint = (way % 7) * 0.009
        # Pool light beneath the shop lanterns and give the other stair
        # streets a low ambient return so risers stay legible after dark.
        lit = way == STAIR and -665 < a[1] < -635
        glow = 0.29 if lit else 0.048
        batch.add(vertices, tops, (0.64 + tint, 0.62 + tint, 0.586 + tint), glow)
        batch.add(vertices, sides, (0.465 + tint, 0.432 + tint, 0.391 + tint), glow * 0.7)
    return batch.parts(), dict(steps=stairs, stairWays=len(routes))
