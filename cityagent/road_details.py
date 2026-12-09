"""Small road details batched by material, including portal linings and paved junction returns."""

from collections import defaultdict

import numpy as np
import shapely
import trimesh
from shapely.geometry import MultiPoint, Polygon

from . import sdk, waterfront
from .road_graph import MAJOR, unit
from .theatre import ground_height

ASPHALT = (0.276, 0.285, 0.29)
CURB = (0.62, 0.61, 0.55)
GUTTER = (0.415, 0.419, 0.405)
PALE = (0.83, 0.82, 0.75)
YELLOW = (0.86, 0.65, 0.23)
CONCRETE = (0.52, 0.53, 0.51)
LINING = (0.275, 0.286, 0.284)


class Batch:
    def __init__(self):
        self.groups = defaultdict(list)

    def add(self, vertices, faces, color, glow=0.0):
        self.groups[color, glow].append((np.asarray(vertices), np.asarray(faces)))

    def band(self, left, right, color, glow=0.0, keep=None):
        n = len(left)
        i = np.arange(n - 1) if keep is None else np.flatnonzero(keep)
        if len(i):
            faces = np.vstack(
                [
                    np.column_stack([i, i + n, i + n + 1]),
                    np.column_stack([i, i + n + 1, i + 1]),
                ]
            )
            self.add(np.vstack([left, right]), faces, color, glow)

    def fan(self, center, ring, color, glow=0.0):
        n = len(ring)
        self.add(
            np.vstack([center, ring]),
            np.column_stack([np.zeros(n, int), np.arange(n) + 1, np.arange(n) % n + 1]),
            color,
            glow,
        )

    def parts(self):
        out = []
        for (color, glow), meshes in self.groups.items():
            sizes = np.cumsum([0] + [len(v) for v, f in meshes])
            verts = np.vstack([v for v, f in meshes])
            faces = np.vstack([f + off for (v, f), off in zip(meshes, sizes)])
            out.append((sdk.mesh_from(verts, faces), color, glow))
        return out


def xyz(xy, z):
    return np.column_stack([xy, np.broadcast_to(z, len(xy))])


def drains(batch, p, keep):
    # Flush gutters on dense streets, open shoulders on links. Motorways and
    # bridge spans already have edge markings and barriers.
    if (
        p.way["class"] in {"motorway", "trunk", "track"}
        or p.way["bridge"]
        or p.way["tunnel"]
    ):
        return
    for side in (-1, 1):
        half = side * p.width / 2
        inner = p.xy + p.right * (half - side * 0.20)
        outer = p.xy + p.right * half
        batch.band(xyz(inner, p.z + 0.052), xyz(outer, p.z + 0.052), GUTTER, keep=keep)
        if p.way["class"] not in MAJOR | {"residential", "unclassified"}:
            continue
        if side in p.kerb_ramps:
            from .street_crossings import kerb

            ss, height, clear = kerb(p, side)
            lip = p.point(ss, half, height)
            batch.band(
                p.point(ss, half, np.minimum(0.055, height)), lip, CURB, keep=clear
            )
            batch.band(lip, p.point(ss, half + side * 0.19, height), CURB, keep=clear)
        else:
            lip = p.xy + p.right * (half + side * 0.19)
            batch.band(xyz(outer, p.z + 0.055), xyz(outer, p.z + 0.17), CURB, keep=keep)
            batch.band(xyz(outer, p.z + 0.17), xyz(lip, p.z + 0.17), CURB, keep=keep)


def edge_furniture(ground, p, batch, free):
    """Place flush storm grates in urban gutters and steel rails on exposed flyovers."""
    if p.way["tunnel"] or not free.any():
        return
    sides = (-1, 1)
    if p.way["bridge"] and not waterfront.corridor(p.way):
        for side in sides:
            edge = p.xy + p.right * (side * (p.width / 2 - 0.14))
            drop = p.z - ground_height(ground, edge)
            rail = free & (np.minimum(drop[:-1], drop[1:]) > 2.4)
            batch.band(
                xyz(edge, p.z + 0.55),
                xyz(edge, p.z + 0.83),
                (0.55, 0.58, 0.56),
                keep=rail,
            )
            batch.band(
                xyz(edge, p.z + 0.83),
                xyz(edge - p.right * side * 0.15, p.z + 0.86),
                (0.67, 0.67, 0.61),
                keep=rail,
            )
            for s in np.arange(1.8, p.along[-1] - 0.6, 4.5):
                i = np.searchsorted(p.along, s) - 1
                if not rail[i]:
                    continue
                pos = np.array([np.interp(s, p.along, c) for c in edge.T])
                z = np.interp(s, p.along, p.z)
                u = unit(edge[i + 1] - edge[i]) * 0.065
                batch.band(
                    xyz([pos - u, pos + u], z),
                    xyz([pos - u, pos + u], z + 0.74),
                    (0.40, 0.43, 0.42),
                )
        return
    if p.way["class"] not in MAJOR | {"residential", "unclassified"} or p.way[
        "class"
    ] in {"motorway", "trunk"}:
        return
    for s in np.arange(11.0, p.along[-1] - 1.0, 39.0):
        i = np.searchsorted(p.along, s) - 1
        if not free[i]:
            continue
        center = np.array([np.interp(s, p.along, c) for c in p.xy.T])
        z = np.interp(s, p.along, p.z) + 0.082
        u = unit(p.xy[i + 1] - p.xy[i])
        r = np.array([u[1], -u[0]])
        side = 1 if p.way["oneway"] or (i + p.way["id"]) % 2 else -1
        mid = center + r * (side * (p.width / 2 - 0.31))

        pieces = [(0.76, 0.18, (0.23, 0.25, 0.24), 0.0, 0.0)]
        pieces.extend(
            (0.038, 0.16, (0.48, 0.49, 0.45), off, 0.018)
            for off in np.linspace(-0.30, 0.30, 6)
        )
        for length, halfwidth, color, shift, lift in pieces:
            edge = mid + shift * u + np.array([-1.0, 1.0])[:, None] * u * (length / 2)
            batch.band(
                xyz(edge - r * halfwidth, z + lift),
                xyz(edge + r * halfwidth, z + lift),
                color,
            )


def junctions(graph, batch):
    for n, items in graph.junctions.items():
        if all(p.built[k] for p, k in items):
            continue
        p, k = items[0]
        center = np.r_[p.xy[k], p.z[k]]
        # The end edges of independent ways can have different bearings and widths.
        # Fill their shared footprint even for a short link or a two-arm elbow.
        across = np.vstack(
            [q.xy[j] + s * q.right[j] * q.width / 2 for q, j in items for s in (-1, 1)]
        )
        hull = MultiPoint(across).convex_hull
        if hull.geom_type == "Polygon" and hull.area > 0.015:
            ring = np.asarray(hull.exterior.coords)[:-1]
            batch.fan(center, xyz(ring, center[2]), ASPHALT)
        if graph.branch_degree[n] < 3 or any(q.built[j] for q, j in items):
            continue
        arms = []
        for q, j in items:
            for d in [-1, 1]:
                if not 0 <= j + d < len(q.xy):
                    continue
                u = unit(q.xy[j + d] - q.xy[j])
                arms.append((np.arctan2(u[1], u[0]), u, q, j, d))
        arms.sort(key=lambda a: a[0])
        for a, b in zip(arms, arms[1:] + arms[:1]):
            angle = (b[0] - a[0]) % (2 * np.pi)
            if not 0.68 < angle < 2.55:
                continue
            _, u, p, i, da = a
            _, v, q, j, db = b
            left = np.array([-u[1], u[0]]) * p.width * 0.5
            right = np.array([v[1], -v[0]]) * q.width * 0.5
            st = np.linalg.solve(np.column_stack([u, -v]), right - left)
            reach = min(2.7, 0.35 * min(p.width, q.width))
            da_len = p.along[-1] - p.along[i] if da > 0 else p.along[i]
            db_len = q.along[-1] - q.along[j] if db > 0 else q.along[j]
            if (
                st.min() < -0.5
                or st.max() + reach > 13
                or st[0] + reach > da_len
                or st[1] + reach > db_len
            ):
                continue
            corner = center[:2] + left + u * st[0]
            t = np.linspace(0, 1, 6)[:, None]
            curve = corner + (1 - t) ** 2 * reach * u + t**2 * reach * v
            za = np.interp(p.along[i] + da * (st[0] + reach), p.along, p.z)
            zb = np.interp(q.along[j] + db * (st[1] + reach), q.along, q.z)
            edge = xyz(curve, (za * (1 - t) + zb * t).ravel())
            idx = np.arange(len(edge) - 1)
            batch.add(
                np.vstack([center, edge]),
                np.column_stack([idx * 0, idx + 1, idx + 2]),
                ASPHALT,
            )
            outward = unit((1 - t) * unit(left) + t * unit(right))
            batch.band(edge + [0, 0, 0.02], edge + [0, 0, 0.14], CURB)
            batch.band(edge + [0, 0, 0.14], edge + xyz(outward * 0.23, 0.14), CURB)
            graph.stats["curb_returns"] += 1


def terminals(graph, batch):
    for n, p, k in graph.terminals:
        if p.way["tunnel"]:
            continue
        tag = graph.controls.get(n, {})
        half = p.width / 2
        center = p.xy[k]
        nxt = 1 if k == 0 else k - 1
        out = unit(center - p.xy[nxt])
        side = np.array([-out[1], out[0]])
        z = p.z[k]
        mapped_turn = tag.get("highway") in ("turning_circle", "turning_loop")
        garage = tag.get("amenity") == "parking_entrance" or tag.get("entrance")
        construction = "construction" in graph.features[n]
        walk = any(not q.motor for q, j in graph.members[n])
        if mapped_turn:
            theta = np.linspace(0, 2 * np.pi, 26)
            ring = center + (
                np.cos(theta)[:, None] * out + np.sin(theta)[:, None] * side
            ) * max(half, 5.6)
            graph.stats["turning_areas"] += 1
        else:
            # Finish the existing width within its apron. There is no invented
            # road connection across a property, hillside or construction site.
            depth = min(half, 1.4) if walk or garage else min(half, 2.6)
            theta = np.linspace(-np.pi / 2, np.pi / 2, 9)
            ring = (
                center
                + depth * np.cos(theta)[:, None] * out
                + half * np.sin(theta)[:, None] * side
            )
        batch.fan(np.r_[center, z + 0.015], xyz(ring, z + 0.015), ASPHALT)
        if walk or garage:
            lip = center + 0.34 * out + np.array([-1.0, 1.0])[:, None] * half * side
            batch.band(xyz(lip, z + 0.055), xyz(lip + 0.24 * out, z + 0.055), GUTTER)
            graph.stats["access_thresholds"] += 1
        else:
            edge = xyz(ring, z + 0.03)
            batch.band(edge, edge + [0, 0, 0.14], CURB)
            batch.band(
                edge + [0, 0, 0.14],
                xyz(ring + 0.20 * unit(ring - center), z + 0.17),
                CURB,
            )
        if construction:
            for a, b in [(-0.82, -0.12), (0.12, 0.82)]:
                e = center + out * 0.55 + np.array([a, b])[:, None] * half * side
                batch.band(xyz(e, z + 0.18), xyz(e, z + 0.82), (0.80, 0.55, 0.24))
            graph.stats["construction_ends"] += 1


def portals(graph, ground, batch, signs):
    """Open a short cut in the DEM at each transition and build a lined throat.
    Everything farther underground stays behind the terrain, including through routes.
    """
    cuts = []
    ends = defaultdict(int)
    from .skills.qiansimen_landing import replaces_portal

    for n, p, k in graph.portals:
        ends[p] += 1
    for n, p, k in graph.portals:
        if replaces_portal(p.way["id"], p.xy[k]):
            continue
        height = 4.95 if p.way["class"] in MAJOR else 4.3
        distance = abs(p.along - p.along[k])
        buried = (ground_height(ground, p.xy) > p.z + height + 0.7) & (distance > 12.0)
        shelter = distance[buried].min() if buried.any() else 55.0
        length = min(max(12.0, shelter + 2.0), 65.0, p.along[-1] / ends[p])
        if length < 1.2:
            continue
        ds = np.linspace(0, length, max(4, int(length / 2) + 1))
        s = ds if k == 0 else p.along[-1] - ds
        xy = np.column_stack([np.interp(s, p.along, p.xy[:, i]) for i in (0, 1)])
        z = np.interp(s, p.along, p.z)
        right = unit(
            np.column_stack([np.interp(s, p.along, p.right[:, i]) for i in (0, 1)])
        )
        half = p.width / 2 + 0.32

        def edge(offset, h, xy=xy, right=right, z=z):
            return xyz(xy + right * offset, z + h)

        for side in (-1, 1):
            toe = side * half
            batch.band(edge(toe, 0), edge(toe, height - 0.7), LINING)
            batch.band(
                edge(toe, height - 0.7), edge(toe - side * 0.65, height), CONCRETE
            )
            batch.band(edge(toe, 0.76), edge(toe, 1.02), PALE, 0.11)
            for j in range(1, len(s) - 1, 3):
                a, b = edge(toe - side * 0.19, height - 0.62)[j : j + 2]
                batch.add(
                    [a, b, b + [0, 0, 0.15], a + [0, 0, 0.15]],
                    [[0, 1, 2], [0, 2, 3]],
                    (0.99, 0.81, 0.52),
                    0.85,
                )
        batch.band(edge(-half + 0.65, height), edge(half - 0.65, height), LINING)
        # Stone portal frame is attached to the deck and has an open aperture.
        end = min(1, len(ds) - 1)
        for side in (-1, 1):
            a, b = side * half, side * (half + 0.78)
            batch.band(edge(a, 0)[: end + 1], edge(b, 0)[: end + 1], CONCRETE)
            batch.band(
                edge(b, 0)[: end + 1], edge(b, height + 0.65)[: end + 1], CONCRETE
            )
            batch.add(
                [
                    edge(a, 0)[0],
                    edge(b, 0)[0],
                    edge(b, height + 0.6)[0],
                    edge(a, height + 0.05)[0],
                ],
                [[0, 1, 2], [0, 2, 3]],
                CONCRETE,
            )
        outer_l, outer_r = (
            edge(-half - 0.78, height + 0.65),
            edge(half + 0.78, height + 0.65),
        )
        batch.add(
            [
                edge(-half, height - 0.05)[0],
                edge(half, height - 0.05)[0],
                outer_r[0],
                outer_l[0],
            ],
            [[0, 1, 2], [0, 2, 3]],
            CURB,
        )
        batch.band(outer_l, outer_r, CONCRETE)
        # The concrete collar stays visible at the mouth. Soil over the buried
        # part blends back into the unmodified DEM on both sides of the cut.
        # At the inland end of the Cangbai ramp the existing upper street passes close
        # above the collar. A generic earth mound pokes through its pedestrian approach.
        if p.way["id"] != 672164472:
            clearance = z - ground_height(ground, xy)
            fade = np.clip((ds - 1.3) / 7.0, 0, 1) * np.clip((2.0 - clearance) / 2.0, 0, 1)
            crown = z + height + 0.65
            shoulder_width = np.minimum(6.0, half * 0.73) * fade
            for side in (-1, 1):
                rim = xy + right * (side * (half + 0.78))
                soil = np.maximum(
                    crown + 0.04 + 0.30 * fade, ground_height(ground, rim) + 0.03
                )
                batch.band(xyz(rim, z - 0.24), xyz(rim, soil), CONCRETE)
                outer = rim + right * (side * shoulder_width[:, None])
                batch.band(
                    xyz(rim, soil),
                    xyz(outer, ground_height(ground, outer) - 0.04),
                    (0.44, 0.46, 0.38),
                    keep=(fade[1:] + fade[:-1]) > 0.05,
                )
                top_center = np.maximum(
                    crown + 0.08 + 0.48 * fade, ground_height(ground, xy) + 0.04
                )
                batch.band(
                    xyz(rim, soil),
                    xyz(xy, top_center),
                    (0.46, 0.48, 0.40),
                    keep=ds[:-1] >= 1.3,
                )
        # Reflective bands on each jamb keep the width legible after dark.
        outward = unit(xy[0] - xy[1])
        for side in (-1, 1):
            foot = xy[0] + side * right[0] * (half + 0.37) + outward * 0.075
            across = right[0] * 0.27
            for h in (0.55, 1.02, 1.49):
                low = np.array([foot - across, foot + across])
                batch.band(
                    xyz(low, [z[0] + h, z[0] + h + 0.18 * side]),
                    xyz(low, [z[0] + h + 0.17, z[0] + h + 0.18 * side + 0.17]),
                    YELLOW,
                    0.10,
                )
        if "隧道" in p.way["zh"]:
            loc = xy[0] + outward * 0.16
            signs.append(
                {
                    "tunnel": True,
                    "name": p.way["zh"],
                    "xy": loc.round(3).tolist(),
                    "z": round(z[0] + height + 0.27, 3),
                    "front": outward.round(5).tolist(),
                }
            )
        l, r = xy - right * (half + 0.38), xy + right * (half + 0.38)
        cut = Polygon(np.vstack([l, r[::-1]])).buffer(0)
        if not cut.is_empty:
            cuts.append(cut)
    return cuts


def cuttings(ground, p):
    """Cut only the occupied pavement where the original triangulated DEM would bury it."""
    if not p.motor or p.way["tunnel"]:
        return []
    half = p.width / 2
    right_edge = half
    left_edge = -half
    if waterfront.corridor(p.way):
        right_edge += 3.1
        if not p.way["oneway"]:
            left_edge -= 3.1
    buried = np.zeros(len(p.xy) - 1, bool)
    for off in (left_edge, 0.0, right_edge):
        xy = p.xy + p.right * off
        for t in (0.0, 0.5, 1.0):
            coords = (1 - t) * xy[:-1] + t * xy[1:]
            road_z = (1 - t) * p.z[:-1] + t * p.z[1:]
            buried |= ground_height(ground, coords) > road_z + 0.025
    buried &= ~(p.built[:-1] & p.built[1:])
    cuts = []
    for run in p.sections(buried):
        left = p.xy[run] + p.right[run] * (left_edge + 0.008)
        right = p.xy[run] + p.right[run] * (right_edge - 0.008)
        polygon = Polygon(np.vstack([left, right[::-1]])).buffer(0)
        if not polygon.is_empty:
            cuts.extend(shapely.get_parts(polygon))
    return cuts


def grade_terrain(ground, mesh, profiles):
    """Blend cut shoulders and the ground between paired carriageways into the roadbed.

    A narrow polygon cut alone leaves a tall sliver of the old 20 m DEM in a
    median or at a bridgehead. Refine just the nearby terrain faces and lower
    them against all overlapping roadbeds, including the surface under a bridge.
    """
    from scipy.spatial import cKDTree

    samples = []
    for p in profiles:
        if (not p.motor and not p.ceilings) or p.way["tunnel"]:
            continue
        half = p.width / 2
        shoulder = half + (3.1 if waterfront.corridor(p.way) else 0.0)
        upper = np.maximum.reduce(
            [
                ground_height(ground, p.xy + off * p.right)
                for off in (-shoulder, 0.0, shoulder)
            ]
        )
        needed = upper > p.z - 0.12
        needed = needed | np.r_[False, needed[:-1]] | np.r_[needed[1:], False]
        if needed.any():
            samples.append(
                np.column_stack(
                    [
                        p.xy[needed],
                        p.z[needed] - 0.42,
                        np.full(needed.sum(), shoulder + 1.9),
                    ]
                )
            )
    if not samples:
        return mesh
    src = np.vstack(samples)
    # Co-located samples from stacked or split ways inherit the lower roadbed.
    order = np.argsort(src[:, 2], kind="stable")
    _, indices = np.unique(
        np.floor(src[order, :2] / 1.5).astype(int), axis=0, return_index=True
    )
    src = src[order[indices]]
    tree = cKDTree(src[:, :2])

    def lowered(v):
        out = v.copy()
        for start in range(0, len(v), 30000):
            rows = v[start : start + 30000]
            d, ids = tree.query(
                rows[:, :2], k=min(20, len(src)), distance_upper_bound=38.0
            )
            if d.ndim == 1:
                d, ids = d[:, None], ids[:, None]
            seeds = src[np.minimum(ids, len(src) - 1)]
            limit = seeds[:, :, 2] + 0.68 * np.maximum(0.0, d - seeds[:, :, 3])
            out[start : start + len(rows), 2] = np.minimum(
                rows[:, 2], limit.min(axis=1)
            )
        return out

    v, f, c, g = mesh
    tri = v[f]
    centre = tri.mean(axis=1)
    dist, nearest = tree.query(centre[:, :2])
    radius = np.linalg.norm(tri[:, :, :2] - centre[:, None, :2], axis=2).max(axis=1)
    near = (dist < radius + src[nearest, 3] + 13.0) & (
        tri[:, :, 2].max(axis=1) > src[nearest, 2] - 0.75
    )
    # The shore already has a 5 m terrain mesh. Keep every original shoreline
    # colour and interpolate it on the larger 20 m triangles that need refining.
    refine = near & (radius > 6.0)
    verts = lowered(v)
    if not refine.any():
        return verts, f, c, g
    steps = 4
    weights, lookup, faces = [], {}, []
    for i in range(steps + 1):
        for j in range(steps + 1 - i):
            lookup[i, j] = len(weights)
            weights.append([1.0 - (i + j) / steps, i / steps, j / steps])
    for i in range(steps):
        for j in range(steps - i):
            faces.append([lookup[i, j], lookup[i + 1, j], lookup[i, j + 1]])
            if i + j < steps - 1:
                faces.append([lookup[i + 1, j], lookup[i + 1, j + 1], lookup[i, j + 1]])
    w = np.asarray(weights)
    selected = f[refine]
    sampled = (w @ v[selected]).reshape(-1, 3)
    # Share vertices across the refined cells; otherwise small local cuttings
    # would multiply the size of the terrain chunk.
    _, first, inv = np.unique(
        sampled[:, :2].round(5), axis=0, return_index=True, return_inverse=True
    )
    new = lowered(sampled[first])
    cols = (w @ c[selected]).reshape(-1, 3)[first]
    glow = (g[selected] @ w.T).ravel()[first]
    refined = inv.reshape(len(selected), -1)[:, faces].reshape(-1, 3) + len(v)
    return (
        np.vstack([verts, new]),
        np.vstack([f[~refine], refined]),
        np.vstack([c, cols]),
        np.r_[g, glow],
    )


def cut_terrain(mesh, cuts):
    """Clip individual intersected triangles, interpolating both original colour and light."""
    if not cuts:
        return mesh
    vertices, faces, colors, glow = mesh
    triangles = vertices[faces]
    centroids = np.mean(triangles[:, :, :2], axis=1)
    from scipy.spatial import cKDTree

    index = cKDTree(centroids)
    radius = np.max(np.linalg.norm(triangles[:, :, :2] - centroids[:, None, :], axis=2))
    candidates = defaultdict(list)
    for cut in cuts:
        x, y, X, Y = cut.bounds
        for i in index.query_ball_point(
            ((x + X) / 2, (y + Y) / 2), np.hypot(X - x, Y - y) / 2 + radius
        ):
            candidates[i].append(cut)
    keep = np.ones(len(faces), bool)
    vs, fs, cs, gs = [vertices], [], [colors], [glow]
    size = len(vertices)
    for i, near in candidates.items():
        original = triangles[i]
        tri = Polygon(original[:, :2])
        if not any(h.intersects(tri) for h in near):
            continue
        rest = tri.difference(shapely.union_all(near))
        keep[i] = False
        for poly in shapely.get_parts(rest):
            if poly.geom_type != "Polygon" or poly.area < 1e-6:
                continue
            v, f = trimesh.creation.triangulate_polygon(poly, engine="earcut")
            uv = np.linalg.solve(
                (original[1:, :2] - original[0, :2]).T, (v - original[0, :2]).T
            ).T
            weights = np.column_stack([1 - uv.sum(axis=1), uv])
            vs.append(weights @ original)
            cs.append(weights @ colors[faces[i]])
            gs.append(weights @ glow[faces[i]])
            fs.append(f + size)
            size += len(v)
    return (
        np.vstack(vs),
        np.vstack([faces[keep], *fs]),
        np.vstack(cs),
        np.concatenate(gs),
    )
