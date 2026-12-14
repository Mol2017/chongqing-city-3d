"""Measure contacts against the final, graded terrain in the binary scene."""

import json
from pathlib import Path
import numpy as np
import shapely


def unpack(m, buffers):
    def read(name, dtype):
        i, offset, count = m[name]
        return np.frombuffer(buffers[i], dtype, count, offset).reshape(-1, 3)

    return (
        read("pos", "<u2") * (np.array(m["span"]) / 65535) + m["lo"],
        read("idx", "<u4" if m["i32"] else "<u2"),
    )


def ground_height(scene, buffers, xy):
    """Vertical rays against actual triangles. Leave holes, e.g. portals, as NaN."""
    result = np.full(len(xy), -np.inf)
    for layer in ("terrain", "lizibaTerrain"):
        vertices, faces = unpack(scene[layer], buffers)
        a, b, c = vertices[faces].transpose(1, 0, 2)
        u, v = b - a, c - a
        det = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
        # Only build an index of the projected bounds, not a polygon per face.
        lo, hi = vertices[faces].min(axis=1), vertices[faces].max(axis=1)
        tree = shapely.STRtree(shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1]))
        i, j = tree.query(shapely.points(xy))
        valid = np.abs(det[j]) > 1e-8
        i, j = i[valid], j[valid]
        dx, dy = (xy[i] - a[j, :2]).T
        x = (dx * v[j, 1] - dy * v[j, 0]) / det[j]
        y = (dy * u[j, 0] - dx * u[j, 1]) / det[j]
        inside = (x >= -1e-6) & (y >= -1e-6) & (x + y <= 1.000001)
        z = a[j, 2] + x * u[j, 2] + y * v[j, 2]
        np.maximum.at(result, i[inside], z[inside])
    result[~np.isfinite(result)] = np.nan
    return result


def baseline(vertices, faces):
    """Outer edges of the bottom faces, including re-entrant corners."""
    bottom = np.max(vertices[faces, 2], axis=1) < vertices[:, 2].min() + 0.025
    if not bottom.any():
        return np.empty((0, 2, 2))
    edges = faces[bottom][:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2)
    _, ix, n = np.unique(np.sort(edges, axis=1), axis=0, return_index=True, return_counts=True)
    return vertices[edges[ix[n == 1]], :2]


def survey(scene, buffers):
    points, ranges = [], {}
    for b in scene["buildings"]:
        if "mesh" not in b or b.get("ship") or b.get("structure"):
            continue
        vertices, faces = unpack(b["mesh"], buffers)
        edges = baseline(vertices, faces)
        if not len(edges):
            continue
        a, c = edges.transpose(1, 0, 2)
        count = np.maximum(1, np.ceil(np.linalg.norm(c - a, axis=1) / 4).astype(int))
        idx = np.repeat(np.arange(len(a)), count)
        dist = (np.arange(len(idx)) - (np.cumsum(count) - count)[idx]) / count[idx]
        points.append(a[idx] + dist[:, None] * (c - a)[idx])
        ranges[b["id"]] = (float(vertices[:, 2].min()), float(vertices[:, 2].max()), len(idx))
    heights = ground_height(scene, buffers, np.concatenate(points))
    start = 0
    for key, (bottom, top, n) in ranges.items():
        z = heights[start : start + n]
        start += n
        z = z[np.isfinite(z)]
        if len(z):
            yield key, bottom, top, z


def files(folder):
    scene = json.loads((folder / "scene.json").read_bytes())
    buffers = [np.memmap(folder / f"scene-{i}.bin", mode="r", dtype="u1") for i in range(scene["chunks"])]
    return scene, buffers


def foundation(vertices, faces, colors, level):
    """Continue actual wall outlines down the bank without covering courtyards."""
    ends = baseline(vertices, faces)
    n = len(ends)
    xy = ends[:, [0, 1, 1, 0]].reshape(-1, 2)
    floor = vertices[:, 2].min()
    z = np.tile([floor, floor, level, level], n)
    wall = np.column_stack((xy, z))
    tri = len(vertices) + np.arange(n)[:, None] * 4 + [0, 1, 2, 0, 2, 3]
    # Code 128 selects weathered masonry in the facade shader.
    block = np.tile(np.array([143, 128, 107, 128], dtype="u1"), (len(wall), 1))
    # Move the original cap to the new bottom without stretching any
    # shared facade vertices. Keep its triangulation, including openings.
    bottom = np.max(vertices[faces, 2], axis=1) < floor + 0.025
    source, cap = np.unique(faces[bottom].reshape(-1), return_inverse=True)
    cap_vertices = vertices[source].copy()
    cap_vertices[:, 2] = level
    cap_faces = len(vertices) + len(wall) + cap.reshape(-1, 3)
    return (
        np.vstack((vertices, wall, cap_vertices)),
        np.vstack((faces[~bottom], tri.reshape(-1, 3), cap_faces)),
        np.vstack((colors, block, colors[source])),
    )


def fit_hillside(scene, buffers):
    """Finish the elevated sites and tie generic blocks to the graded terrain.

    Use a separate chunk for changed meshes. This keeps the original binary
    chunks and previously cached downloads valid between releases.
    """
    from . import lighting
    from .compile import validate
    from .compose import Bin, pack_mesh, weld
    from .ground import ROOT
    from .skills import hillside_blocks as blocks, shibati
    from .rail_transit import PASSAGES

    out = Bin()
    first = scene["chunks"]
    buildings = {b["id"]: b for b in scene["buildings"]}
    stats = dict(samples=0, foundations=0, uphill=0)

    def pack(*args):
        mesh = pack_mesh(out, *args)
        for field in ("pos", "idx", "col"):
            mesh[field][0] += first
        return mesh

    def store(b, *args):
        mesh = pack(*args)
        b["mesh"] = mesh
        b["tris"] = mesh["nt"]

    # The Grand Theatre precinct has its own plaza mesh. Rail passages and
    # architectural models can have intentional voids or stepped foundations.
    skip = {blocks.PODIUM, shibati.SITE, "w923516022", *PASSAGES}
    for key, bottom, top, z in survey(scene, buffers):
        stats["samples"] += 1
        b = buildings[key]
        if (
            b["stage"] != "base"
            or key in skip
            or b.get("moving")
            or b.get("windowBays")
            or b.get("lamps")
            or b.get("daylightMesh")
            or b.get("transparentMesh")
        ):
            continue
        # Do not lift a whole building for a single outlying triangle.
        uphill = max(0.0, float(np.percentile(z, 95)) + 1.5 - top)
        gap = bottom + uphill - float(z.min())
        if gap < 0.8 and uphill < 0.05 and bottom - z.max() <= 0.25:
            continue
        m = b["mesh"]
        vertices, faces = unpack(m, buffers)
        idx, offset, count = m["col"]
        rgba = np.frombuffer(buffers[idx], "u1", count, offset).reshape(-1, 4)
        if uphill > 0:
            vertices[:, 2] += uphill
            b["o"][2] = round(b["o"][2] + uphill, 3)
            b["gradeLift"] = round(uphill, 3)
            stats["uphill"] += 1
        if gap > 0.1:
            vertices, faces, rgba = foundation(vertices, faces, rgba, float(z.min()) - 0.20)
            b["parts"] += 1
            stats["foundations"] += 1
        # Half a code ensures the existing truncating encoder round-trips bytes.
        store(b, vertices, faces, (rgba[:, :3] + 0.5) / 255, (rgba[:, 3] + 0.5) / 255)

    def spec(key):
        return json.loads((ROOT / "buildings" / key / "spec.json").read_text())

    host = spec(blocks.PODIUM)
    deck = round(
        max(
            host["site"]["ground_z"] + host["massing"][0]["top"], host["site"]["terrain_range"][1] + 0.35
        ),
        2,
    )
    for key in (blocks.PODIUM, *blocks.TOWERS, blocks.WALKWAY, shibati.SITE):
        b = buildings[key]
        if key == shibati.SITE:
            model = shibati.street()
            b["zh"] = "十八梯沿街商铺"
            note = "CBMF 补录轮廓横跨地图中的十八梯。按高程和步道线向两侧退让，沿街商铺、檐廊、灯笼和树木为场景推定。"
        elif key == blocks.WALKWAY:
            from .compose import Ground

            model = blocks.walkway(spec(key), scene["roadTraffic"])
            b["deckHeight"] = round(model.deck_z, 2)
            b["rev"] = "按地图的连廊标签和场景车道标高估算，桥板底高出路面约 5.5 米"
            terrain = Ground()
            blocks.bank_garden(model, lambda x, y: float(terrain.z(x, y)[0]))
            scene["streetSigns"].append(
                dict(
                    hillside=True,
                    name="弹子石",
                    en="DANZISHI",
                    xy=[398.2, 2300.32],
                    z=round(model.deck_z + 1.87, 2),
                    front=[0.1645, -0.9864],
                )
            )
            note = "依地图过街连廊轮廓建模，玻璃、构架、灯带、支座和坡地花园均为场景推定。"
        elif key == blocks.PODIUM:
            model = blocks.podium(host, deck)
            note = "按五层裙楼和坡顶标高估算露台，沿下坡侧布置店面。"
        else:
            model = blocks.tower(spec(key), deck)
            b["host"] = blocks.PODIUM
            b["facadeLevels"] = list(model.facade_levels)
            note = "塔楼落在同一裙楼屋面。楼层按地图规格建模，阳台、百叶和屋顶设备为推定细节。"
        if hasattr(model, "lamps"):
            b["lamps"] = model.lamps
        scene["streetSigns"].extend(getattr(model, "shop_signs", []))
        validate(model)
        v, f, c, g = weld(
            [(p.mesh, p.color, lighting.surface_code(model, p)) for p in model.parts.values()]
        )
        store(b, v + b["o"], f, c, g)
        if b["stage"] == "draft":
            scene["stats"]["draft"] -= 1
            scene["stats"]["base"] += 1
        b.update(
            stage="base",
            parts=len(model.parts),
            h=round(float(v[:, 2].max()), 2),
            facts=[note],
            conf="low",
            skills=[
                {blocks.WALKWAY: "walkway", blocks.PODIUM: "podium", shibati.SITE: "street"}.get(
                    key, "tower"
                )
            ],
            detailed=True,
        )
    from .hill_stairs import flights

    steps, stair_stats = flights(scene, buffers)
    if steps:
        scene["hillStairs"] = pack(*weld(steps))
    stats.update(stair_stats)
    scene["stats"]["hillside"] = stats
    scene["tris"] = sum(b["tris"] for b in scene["buildings"])
    scene["chunks"] += len(out.chunks)
    return out.chunks


def finish(scene, folder):
    buffers = [np.memmap(folder / f"scene-{i}.bin", mode="r", dtype="u1") for i in range(scene["chunks"])]
    for i, data in enumerate(fit_hillside(scene, buffers), len(buffers)):
        (folder / f"scene-{i}.bin").write_bytes(data)


if __name__ == "__main__":
    # Read-only audit of the actual published meshes.
    root = Path(__file__).resolve().parents[1] / "viewer"
    scene, buffers = files(root)
    records = {b["id"]: b for b in scene["buildings"]}
    for key, base, roof, heights in survey(scene, buffers):
        b = records[key]
        if b.get("host"):
            # These towers land on a podium. Compare to its roof surface.
            host = records[b["host"]]["mesh"]
            top = host["lo"][2] + host["span"][2]
            if base > top + 0.05:
                print(key, "above host", b["host"], round(base - top, 2))
            continue
        if base > heights.max() + 0.35 or roof < np.percentile(heights, 95):
            print(
                key,
                b["stage"],
                b.get("zh") or b.get("name") or "",
                "base/roof",
                round(base, 1),
                round(roof, 1),
                "terrain",
                round(float(heights.min()), 1),
                round(float(heights.max()), 1),
            )
