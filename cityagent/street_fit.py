"""Fit ordinary blocks and roadside paving to the final street decks, in metres.

The western extension and the main city use different grade solvers. Inspect
the triangles that survived both solvers, junction fills and portal clipping.
Do this after the hillside pass so we also see newly exposed foundations.
"""

import json

import numpy as np
import shapely
from shapely import affinity

from . import bank_infill, quarters, lighting, liziba, relief, road_details, sdk, streets, waterfront
from .compose import Bin, Ground, pack_mesh, weld
from .compile import validate
from .ground import ROOT, poly_json
from .rail_transit import PASSAGES
from .skills.district import recipe_district
from .skills.river_quarters import build_frontage
from .stamp import recipe_seed
from .street_edges import footways, material
from .viaducts import supports


class Decks:
    def __init__(self, triangles):
        shapes = shapely.polygons(triangles[:, :, :2])
        keep = shapely.area(shapes) > 0.015
        self.tree = shapely.STRtree(shapes[keep])
        self.low = triangles[keep, :, 2].min(axis=1)
        self.high = triangles[keep, :, 2].max(axis=1)

    @classmethod
    def streets(cls, scene, buffers):
        # The tunnel floor uses its own material and must never cut a
        # building above the portal. Retain elevated ramps and bridges.
        main = (
            road_details.ASPHALT,
            waterfront.ASPHALT,
            streets.LOCAL_COLORS["service"],
            streets.LOCAL_COLORS["living_street"],
        )
        layers = []
        for key, colors in (("roads", main), ("lizibaStreets", (liziba.ASPHALT,))):
            v, f = material(scene, buffers, key, colors)
            layers.append(v[f])
        return cls(np.concatenate(layers))

    @classmethod
    def walks(cls, scene, buffers):
        v, f = material(scene, buffers, "roads", streets.WALK_COLORS.values())
        groups = [v[f]]
        for tile in scene["streetPaving"]:
            v, f = relief.unpack(tile, buffers)
            groups.append(v[f])
        return cls(np.concatenate(groups))

    def nearby(self, shape, low, high):
        i = self.tree.query(shape, predicate="intersects")
        return i[(self.high[i] > low - 4.2) & (self.low[i] < high + 0.25)]

    def union(self, ids):
        return shapely.union_all(self.tree.geometries[ids], grid_size=0.01)


def lots(scene, buffers):
    """Use closed wall bases, not bounding boxes enclosing courts or balconies."""
    for b in scene["buildings"]:
        if b.get("ship") or b.get("structure") or "mesh" not in b:
            continue
        v, f = relief.unpack(b["mesh"], buffers)
        if b["stage"] != "base" or b.get("detailed"):
            yield b, shapely.box(*v[:, :2].min(axis=0), *v[:, :2].max(axis=0)), float(
                v[:, 2].min()
            ), float(v[:, 2].max())
            continue
        edges = relief.baseline(v, f)
        if len(edges):
            shape = shapely.build_area(shapely.multilinestrings(edges))
            if shape.area > 5:
                yield b, shape, float(v[:, 2].min()), float(v[:, 2].max())


def ordinary(b):
    return (
        b["stage"] == "base"
        and b["id"] not in PASSAGES
        and not any(
            b.get(k)
            for k in (
                "moving",
                "detailed",
                "windowBays",
                "lamps",
                "daylightMesh",
                "transparentMesh",
                "displays",
            )
        )
        and not (ROOT / "buildings" / b["id"] / "building.py").exists()
    )


def wings(shape):
    # A tiny spur between two slip roads is not another apartment tower.
    shape = shape.buffer(-1.25, join_style="mitre").buffer(1.25, join_style="mitre").intersection(shape)
    return sorted(
        (p.simplify(0.22) for p in shapely.get_parts(shape) if p.area >= 22 and p.buffer(-1.65).area > 1),
        key=lambda p: -p.area,
    )


def adjust(site, space, adjacent, levels):
    """Keep each usable wing. For a misplaced supplementary footprint try
    the nearest buildable strip along the same frontage, up to 15 metres away.
    """
    protected = space.buffer(1.85, quad_segs=3)
    parts = wings(site.difference(protected))
    min_depth = min(8.0, 4.6 + 0.15 * levels)
    viable = [p for p in parts if not p.buffer(-min_depth / 2).is_empty]
    if viable and viable[0].area > max(0.32 * site.area, 38):
        return viable
    if adjacent is None:
        return viable or parts[:1] or wings(site.difference(space.buffer(0.95)))[:1]
    free = site.buffer(12, quad_segs=4).difference(protected).difference(adjacent.buffer(0.9))
    # Expand locally. Prefer the smallest change that retains a viable plan.
    parts = parts[:1]
    for distance in (3, 6, 9, 12):
        options = wings(free.intersection(site.buffer(distance, quad_segs=2, join_style="mitre")))
        if not options:
            continue
        p = options[0]
        if p.area > site.area:
            scale = np.sqrt(site.area / p.area)
            inset = p.buffer(-0.5 * (1 - scale) * np.sqrt(p.area), join_style="mitre")
            shrunk = wings(inset)
            if shrunk:
                p = shrunk[0]
        if not parts or p.area > parts[0].area:
            parts = [p]
        if p.area >= 0.66 * site.area and not p.buffer(-min_depth / 2).is_empty:
            break
    if not parts:
        # Narrow strips between parallel streets sometimes have room only
        # along the kerb. Preserve clearance for projecting balconies.
        clear = site.buffer(15).difference(space.buffer(1.15)).difference(adjacent.buffer(0.9))
        return wings(clear)[:1]
    return parts


def canopy(site, roads, z, ground):
    """A building=roof over a drive is an open canopy, including its supports."""
    edge = site.exterior
    beam = z + 5.1
    samples = shapely.line_interpolate_point(edge, np.arange(0, edge.length, 1.0))
    usable = samples[shapely.distance(samples, roads) > 0.58]
    # At tightly cropped roof outlines put the posts outside the kerb.
    if len(usable) < 4:
        edge = site.buffer(1.2, join_style="mitre").exterior
        samples = shapely.line_interpolate_point(edge, np.arange(0, edge.length, 1.0))
        usable = samples[shapely.distance(samples, roads) > 0.58]
    posts = []
    for point in usable:
        if all(point.distance(p) > 6 for p in posts):
            posts.append(point)
    if len(posts) < 2:
        return []
    frame = site.union(shapely.union_all([p.buffer(0.42) for p in posts])).convex_hull
    parts = [
        (sdk.extrude(frame, 0.40, beam), (0.58, 0.56, 0.51), 0),
        (sdk.extrude(frame.buffer(0.12), 0.13, beam + 0.40), (0.35, 0.40, 0.42), 0),
    ]
    for p in posts:
        parts.append((sdk.cylinder(0.26, beam - ground, 8, (p.x, p.y, ground)), (0.68, 0.66, 0.60), 0))
    return parts


def podium(spec, roads, origin):
    """Clip only affected zones, retaining their separate heights and courts."""
    result = []
    for zone in spec["massing"]:
        ring = zone["polygon"]
        poly = affinity.translate(shapely.Polygon(ring["outer"], ring["inners"]), *origin)
        if poly.distance(roads) < 0.9:
            poly = poly.difference(roads.buffer(0.95, quad_segs=2)).simplify(0.05)
        for part in shapely.get_parts(poly):
            if part.area > 2:
                result.append((zone, part))
    return result


def refit(b, spec, sections):
    zones = []
    x, y, _ = b["o"]
    for i, (source, p) in enumerate(sections):
        zones.append(dict(source, name=f"wing{i}", polygon=poly_json(p, x, y)))
    model = sdk.Building(
        dict(
            spec, site=dict(spec["site"], footprint=zones[0]["polygon"], footing_depth=0.0), massing=zones
        )
    )
    style = quarters.frontage(spec, b["arch"])[0] if b.get("quarter") else None
    if style:
        build_frontage(model, recipe_seed(b["id"]), style)
    else:
        recipe_district(model, recipe_seed(b["id"]), b["arch"])
    validate(model)
    b["parts"] = len(model.parts)
    v, f, c, g = weld([(p.mesh, p.color, lighting.surface_code(model, p)) for p in model.parts.values()])
    return v + b["o"], f, c, g


def fit(scene, buffers, decks, walks, save):
    records = list(lots(scene, buffers))
    obstacles = shapely.STRtree([r[1] for r in records])
    candidates = set()
    for b, site, low, high in records:
        if not ordinary(b):
            continue
        ids = decks.nearby(site, low, high)
        if len(ids) and site.intersection(decks.union(ids)).area > 0.3:
            candidates.add(b["id"])
    specs = {
        s["id"]: s
        for group in (bank_infill.specs(), liziba.WestDistrict(Ground()).buildings())
        for s in group
        if s["id"] in candidates
    }
    stats = dict(setbacks=0, split=0, canopies=0)
    changed = []
    samples = []
    pending = []
    for i, (b, site, low, high) in enumerate(records):
        key = b["id"]
        if key not in candidates:
            continue
        spec = specs.get(key) or json.loads((ROOT / "buildings" / key / "spec.json").read_bytes())
        # Leave independently raised upper zones over their drives.
        if any(z["base"] > 0 for z in spec["massing"]):
            continue
        search = site.buffer(17)
        ids = decks.nearby(search, low, high)
        roads = decks.union(ids)
        if any(item["tags"].get("building") == "roof" for item in spec.get("osm", [])) or (
            b["arch"] == "transport" and "加油站" in (b.get("zh") or "")
        ):
            below = decks.nearby(site, low, high)
            parts = canopy(site, roads, max(b["o"][2], decks.high[below].max()), low - 0.25)
            if parts:
                b.update(streetFit="canopy", detailed=True, parts=len(parts))
                save(b, *weld(parts))
                stats["canopies"] += 1
            continue
        adjacent = None
        if key.startswith("cbmf-"):
            neighbors = [records[j][1] for j in obstacles.query(search) if j != i]
            neighbors.extend(q for q in changed if q.intersects(search))
            # A moved wing must not cover a neighbouring path or stairs.
            foot = walks.nearby(search, low, high)
            if len(foot):
                neighbors.append(walks.union(foot))
            adjacent = shapely.union_all(neighbors)
        if len(spec["massing"]) > 1:
            sections = podium(spec, roads, b["o"][:2])
        else:
            sections = [(spec["massing"][0], q) for q in adjust(site, roads, adjacent, b["lv"])]
        if not sections:
            print("No usable remainder", key)
            continue
        shape = shapely.union_all([p for _, p in sections])
        changed.append(shape)
        v, f, c, g = refit(b, spec, sections)
        xy = shapely.get_coordinates(shapely.segmentize(shape, 2.0))
        samples.append(xy)
        pending.append((b, v, f, c, g, low, i, shape))
        stats["setbacks"] += 1
        split = len(sections) > len(spec["massing"])
        stats["split"] += int(split)
        b["streetFit"] = "split" if split else "setback"

    if samples:
        terrain = relief.ground_height(scene, buffers, np.vstack(samples))
        for (b, v, f, c, g, low, i, shape), z in zip(
            pending, np.split(terrain, np.cumsum(list(map(len, samples)))[:-1])
        ):
            z = z[np.isfinite(z)]
            if len(z):
                lift = max(0.0, float(np.percentile(z, 95)) + 1.65 - v[:, 2].max())
                if lift > 0:
                    b["gradeLift"] = round(b.get("gradeLift", 0) + float(lift), 3)
                    b["o"][2] = round(b["o"][2] + float(lift), 3)
                    v[:, 2] += lift
                low = min(low, float(z.min()) - 0.20)
            if low < v[:, 2].min() - 0.1:
                rgba = np.clip(np.column_stack((c, g)) * 255, 0, 255).astype("u1")
                v, f, rgba = relief.foundation(v, f, rgba, low)
                c, g = (rgba[:, :3] + 0.5) / 255, (rgba[:, 3] + 0.5) / 255
                b["parts"] += 1
            save(b, v, f, c, g)
            records[i] = (b, shape, v[:, 2].min(), v[:, 2].max())
    scene["stats"]["streetFit"] = stats
    return records


def finish(scene, folder):
    start = scene["chunks"]
    buffers = [np.memmap(folder / f"scene-{i}.bin", mode="r", dtype="u1") for i in range(start)]
    store = Bin()

    def pack(*args):
        mesh = pack_mesh(store, *args)
        for key in ("pos", "col", "idx"):
            mesh[key][0] += start
        return mesh

    def save(b, v, f, c, g):
        m = pack(v, f, c, g)
        b.update(mesh=m, tris=m["nt"], h=round(float(v[:, 2].max() - b["o"][2]), 1))

    decks = Decks.streets(scene, buffers)
    walks = Decks.walks(scene, buffers)
    records = fit(scene, buffers, decks, walks, save)

    edges = footways(
        scene, buffers, material(scene, buffers, "roads", (road_details.CURB,)), decks, records, walks
    )

    girders, rgba = supports(scene, buffers, folder, decks, walks, records)
    edges += girders
    if rgba is not None:
        ref = store.add(rgba)
        ref[0] += start
        scene["terrain"]["col"] = ref
    if edges:
        scene["streetEdges"] = pack(*weld(edges))
    scene["tris"] = sum(b["tris"] for b in scene["buildings"])
    for i, data in enumerate(store.chunks, start):
        (folder / f"scene-{i}.bin").write_bytes(data)
    scene["chunks"] += len(store.chunks)
