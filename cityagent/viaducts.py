"""Carry elevated street decks over the lower road network.

The original pier boxes are independent meshes. Re-seat their eight
vertices on their own deck, keeping all carriageway and lane samples fixed.
"""

import numpy as np
import shapely
from scipy.spatial import cKDTree

from . import relief, road_details, streets
from .road_graph import unit
from .street_edges import bands, material, ramp_gardens


def bridge_sections(scene, buffers):
    v, f = material(scene, buffers, "roads", (streets.SOFFIT,))
    pairs = bands(f)
    runs = np.r_[True, pairs[:-1, 3] != pairs[1:, 0]].cumsum()
    sections = np.concatenate((v[pairs[:, :2]], v[pairs[:, [3, 2]]]))
    return sections, np.tile(runs, 2)


def pier_boxes(scene, buffers):
    v, f = material(scene, buffers, "roads", (streets.PIER,))
    ids = np.array([np.unique(box) for box in f.reshape(-1, 36)])
    if ids.shape[1] != 8 or np.max(np.abs(np.ptp(v[ids][:, :, :2], axis=1) - [1.6, 1.7])) > 0.16:
        raise ValueError("Unexpected geometry in the pier material")
    return ids, v[ids]


def clearance(shapes, low, high, layer):
    """Return a mask of spans not occupying traffic space below the soffit."""
    clear = np.ones(len(low), bool)
    i, j = layer.tree.query(shapes, predicate="intersects")
    clear[i[(layer.high[j] > low[i]) & (layer.low[j] < high[i])]] = False
    return clear


def supports(scene, buffers, folder, decks, walks, lots):
    ids, pier = pier_boxes(scene, buffers)
    span, run = bridge_sections(scene, buffers)
    centre = span.mean(axis=1)
    across = span[:, 1] - span[:, 0]
    width = np.linalg.norm(across, axis=1)
    normal = unit(across)
    head = pier.mean(axis=1)
    head[:, 2] = pier[:, :, 2].max(axis=1)
    bottom = pier[:, :, 2].min(axis=1)
    index = cKDTree(centre)
    error, seat = index.query(head)
    if error.max() > 0.2:
        raise ValueError("A support no longer matches its overhead span")

    # Enumerate the nearest alternative stations on the SAME continuous
    # soffit. A crossing flyover is often closer in XY than the next bent.
    origins = []
    for k, near in enumerate(index.query_ball_point(head, 25)):
        stations = sorted({i for i in near if run[i] == run[seat[k]]})
        _, unique = np.unique(centre[stations], axis=0, return_index=True)
        origins.extend((k, stations[j]) for j in unique)
    k, station = np.asarray(origins).T
    offsets = np.r_[0.0, np.arange(1.8, 13, 0.9), -np.arange(1.8, 13, 0.9)]
    k, station = [np.repeat(a, len(offsets)) for a in (k, station)]
    offset = np.resize(offsets, len(k))
    position = centre[station] + normal[station] * offset[:, None]
    distance = np.linalg.norm(head[k] - centre[station], axis=1)
    score = distance + abs(offset) * 1.65 + np.maximum(0, abs(offset) - width[station] / 2) * 4
    x, y, z = position.T
    # Include room for the footing, rounding of the position buffer, and
    # a pedestrian on the shoulder. Count the full height of each column.
    boxes = shapely.box(x - 1.08, y - 1.08, x + 1.08, y + 1.08)
    grade = relief.ground_height(scene, buffers, position[:, :2])
    foot = np.where(np.isfinite(grade), grade - 0.45, bottom[k])
    foot = np.maximum(foot, scene["roads"]["lo"][2] + 0.1)
    ok = (z - foot > 1.25) & (np.isfinite(grade) | (distance < 0.2))
    ok &= clearance(boxes, foot, z - 1.15, decks)
    ok &= clearance(boxes, foot, z - 1.15, walks)
    i, j = shapely.STRtree([lot[1] for lot in lots]).query(boxes, predicate="intersects")
    roof = np.array([lot[3] for lot in lots])
    base = np.array([lot[2] for lot in lots])
    ok[i[(roof[j] > foot[i]) & (base[j] < z[i])]] = False
    # A transverse hammerhead may overhang the pier but must itself clear
    # vehicles. Don't deepen the deck where a lower road is unusually close.
    radius = np.maximum(width[station] * 0.38, 1.4)
    left = centre[station] + normal[station] * np.minimum(offset - 1.0, -radius)[:, None]
    right = centre[station] + normal[station] * np.maximum(offset + 1.0, radius)[:, None]
    cap = shapely.linestrings(np.stack((left[:, :2], right[:, :2]), axis=1))
    cap_ok = clearance(cap, z - 5.4, z - 1.15, decks)
    # At shallow crossings use a flush transversal beam instead of
    # hanging the full depth of a pier head into the lane below.
    shallow = ~cap_ok & (abs(offset) > width[station] / 2 - 0.85)
    ok &= ~shallow | ((abs(offset) < width[station] / 2 + 3.8) & clearance(cap, z - 3.8, z - 1.15, decks))
    score += shallow * 60

    chosen = np.full(len(head), -1)
    for i in np.argsort(score, kind="stable"):
        if ok[i] and chosen[k[i]] < 0:
            chosen[k[i]] = i
    valid = np.flatnonzero(chosen >= 0)
    sel = chosen[valid]
    updated = pier.copy()
    step = np.asarray(scene["roads"]["span"][:2]) / 65535
    updated[valid, :, :2] += np.rint((position[sel, None, :2] - head[valid, None, :2]) / step) * step
    updated[valid, :, 2] = np.where(
        pier[valid, :, 2] > bottom[valid, None] + 0.5, z[sel, None] + 0.025, foot[sel, None]
    )
    # Record only the existing vertex slots. Original indices, colours, and
    # dimensions of every other mesh in the same chunk stay unchanged.
    mesh = scene["roads"]
    chunk, byte, n = mesh["pos"]
    data = bytearray(buffers[chunk])
    q = np.frombuffer(data, "<u2", n, byte).reshape(-1, 3)
    revised = np.rint((updated - mesh["lo"]) * (65535 / np.asarray(mesh["span"])))
    if revised.min() < 0 or revised.max() > 65535:
        raise ValueError("Support outside the original road extent")
    q[ids] = revised.astype("<u2")
    (folder / f"scene-{chunk}.bin").write_bytes(data)
    scene["stats"]["streetFit"].update(
        movedPiers=int((score[sel] > 0.2).sum()), unresolvedPiers=int(len(head) - len(valid))
    )
    if len(head) > len(valid):
        print("Retained original supports", np.where(chosen < 0)[0].tolist())
    batch = road_details.Batch()
    # Taper a concrete pier head from its stem to the girder bearings.
    for i in sel[cap_ok[sel]]:
        u = normal[station[i]]
        side = np.array([u[1], -u[0], 0.0])
        top = np.array([left[i] - side, right[i] - side, right[i] + side, left[i] + side]) + [0, 0, 0.06]
        shoulder = top - [0, 0, 0.46]
        base = position[i] + np.array([-u - side, u - side, u + side, -u + side]) * 0.88 - [0, 0, 1.51]
        for a, b in ((top, shoulder), (shoulder, base)):
            batch.band(a[[0, 1, 2, 3, 0]], b[[0, 1, 2, 3, 0]], (0.64, 0.62, 0.56))
        batch.add(
            np.vstack([top, base]), [[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]], (0.46, 0.46, 0.43)
        )

    for i in sel[shallow[sel]]:
        u = normal[station[i]]
        side = np.array([u[1], -u[0], 0.0]) * 1.25
        upper = np.array([left[i] - side, right[i] - side, right[i] + side, left[i] + side]) + [
            0,
            0,
            0.22,
        ]
        batch.band(upper[[0, 1, 2, 3, 0]], upper[[0, 1, 2, 3, 0]] - [0, 0, 0.5], (0.57, 0.56, 0.52))
        batch.add(
            np.vstack([upper, upper - [0, 0, 0.5]]),
            [[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]],
            (0.52, 0.52, 0.47),
        )

    # Box girders follow every bend. Omit their extra depth above close
    # lower decks; traffic and the soffit already exist in the base layer.
    half = len(span) // 2
    a, b = span[:half].transpose(1, 0, 2)
    c, d = span[half:].transpose(1, 0, 2)
    pieces = shapely.polygons(np.stack([a, b, d, c], axis=1)[:, :, :2])
    low = np.minimum(a[:, 2], c[:, 2])
    allow = clearance(pieces, low - 5.6, low - 1.15, decks)
    section = np.stack(
        [
            0.19 * a + 0.81 * b,
            0.24 * a + 0.76 * b - [0, 0, 0.88],
            0.76 * a + 0.24 * b - [0, 0, 0.88],
            0.81 * a + 0.19 * b,
        ],
        axis=1,
    )
    end = np.stack(
        [
            0.19 * c + 0.81 * d,
            0.24 * c + 0.76 * d - [0, 0, 0.88],
            0.76 * c + 0.24 * d - [0, 0, 0.88],
            0.81 * c + 0.19 * d,
        ],
        axis=1,
    )
    for j in range(3):
        quad = np.stack([section[:, j], section[:, j + 1], end[:, j + 1], end[:, j]], axis=1)[allow]
        faces = 4 * np.arange(len(quad))[:, None] + [0, 1, 2, 0, 2, 3]
        batch.add(
            quad.reshape(-1, 3),
            faces.reshape(-1, 3),
            (0.43, 0.43, 0.40) if j == 1 else (0.56, 0.55, 0.51),
        )
    garden, rgba = ramp_gardens(
        scene,
        buffers,
        decks,
        walks,
        lots,
        centre[:half],
        normal[:half],
        width[:half],
        updated.mean(axis=1),
    )
    return batch.parts() + garden, rgba
