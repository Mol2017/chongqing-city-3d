"""Georeferenced western strip of the Jialing valley adjoining the original terrain."""

import json
from types import SimpleNamespace
from collections import defaultdict

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.ops import unary_union

from . import rail_transit as rail
from . import sdk
from .bank_infill import _archetype
from .ground import DATA, build_terrain, num, poly_json
from .road_details import Batch, xyz

AXIS = np.array([0.639, 0.769])
AXIS /= np.linalg.norm(AXIS)
RIVER = np.array([-AXIS[1], AXIS[0]])
ORIGIN = np.array(rail.WEST_STOPS[1][2:])
STREET_Z = 205.0
PAVING = (0.64, 0.62, 0.58)
WALL = (0.57, 0.56, 0.50)
METAL = (0.31, 0.35, 0.34)
BARK = (0.37, 0.31, 0.24)


def world(s, n):
    return ORIGIN + s * AXIS + n * RIVER


def paint_road(roads, xy, normal, zl, zr, half, at, bridge, one_way_lanes=0):
    def edge(side, h):
        u = (side / half + 1) / 2
        return np.column_stack([xy + side * normal, zr * (1 - u) + zl * u + h])

    roads.band(edge(-half, 0.21), edge(half, 0.21), (0.29, 0.295, 0.295))
    if bridge:
        for side in [-half, half]:
            roads.band(edge(side, -0.83), edge(side, 0.36), WALL)
    if half >= 3.1:
        for side in [-half + 0.2, half - 0.2]:
            roads.band(
                edge(side - 0.06, 0.24), edge(side + 0.06, 0.24), (0.74, 0.72, 0.64)
            )

        def dashes(offset, period, length, color):
            starts = np.arange(0, at[-1], period)
            ss = np.unique(np.minimum(np.r_[at, starts, starts + length], at[-1]))
            take = ((ss[:-1] + ss[1:]) / 2) % period < length

            def ribbon(lateral):
                return np.column_stack(
                    [np.interp(ss, at, c) for c in edge(lateral, 0.265).T]
                )

            roads.band(ribbon(offset-.075), ribbon(offset+.075), color, keep=take)
        if one_way_lanes:
            for offset in np.linspace(-half, half, one_way_lanes + 1)[1:-1]:
                dashes(offset, 10.5, 3.5, (0.86, 0.85, 0.79))
        else:
            dashes(0.0, 12.0, 5.0, (0.81, 0.65, 0.35))


# Principal river spans in the mapped western strip.
RIVER_SPANS = {40541136: "渝澳大桥", 40541141: "牛角沱嘉陵江大桥"}


def match_seat(road, end, seat, reach):
    distance = road.along if end == 0 else road.along[-1] - road.along
    blend = 1 - np.minimum(distance / min(reach, road.along[-1]), 1.0)
    blend = blend**2 * (3 - 2 * blend)
    for edge in (road.left_z, road.right_z):
        edge += (seat - edge[end]) * blend
    road.z = (road.left_z + road.right_z) / 2


def seat_river_decks(profiles):
    """Seat the two full spans on their approach roads instead of following the riverbed DEM."""
    ends = defaultdict(list)
    for p in profiles:
        for k in (0, -1):
            ends[tuple(p.xy[k].round(2))].append((p, k))
    # Shared western map vertices are the only legal bridge/ground transitions.
    # Give short urban flyovers the adjacent street's cross section as well.
    for incident in ends.values():
        bridge_ends = [(p, k) for p, k in incident if p.way["bridge"]]
        street_ends = [(p, k) for p, k in incident if not p.way["bridge"]]
        if not (bridge_ends and street_ends) or any(
            p.way["id"] in RIVER_SPANS for p, k in bridge_ends
        ):
            continue
        preferred, j = max(street_ends, key=lambda v: v[0].width)
        seat = preferred.z[j]
        for road, k in incident:
            match_seat(road, k, seat, 55.0)
    for span in (p for p in profiles if p.way["id"] in RIVER_SPANS):
        levels = []
        for k in (0, -1):
            incident = [
                (p, j) for p, j in ends[tuple(span.xy[k].round(2))] if p is not span
            ]
            # The through roadway is the best surveyed seat. At a fork the other
            # incoming legs must meet the same seat even if their DEM samples differ.
            best = sorted(incident, key=lambda v: (-v[0].width, v[0].way["bridge"]))
            seat = float(best[0][0].z[best[0][1]]) if best else float(span.z[k])
            levels.append(seat)
            for p, j in incident:
                match_seat(p, j, seat, 85.0)
        t = span.along / span.along[-1]
        span.z = levels[0] * (1 - t) + levels[1] * t + 2.8 * t * (1 - t)
        span.left_z = span.z.copy()
        span.right_z = span.z.copy()


# Each covered reach has exactly two OSM nodes. Use the ends of the original
# ways for both mouths, in the same order as the mapped tunnel below Niujiaotuo.
BINJIANG_TUNNELS = {
    176512371: ((247039108, -1), (176512359, 0)),
    176512373: ((583110816, -1), (176512361, 0)),
}


def binjiang_underpasses(profiles, roads):
    by_id = {p.way["id"]: p for p in profiles}
    roof_limit = by_id[40541141].z[0] - 6.65
    for way_id, connections in BINJIANG_TUNNELS.items():
        mouths = []
        levels = []
        for way, k in connections:
            p = by_id[way]
            seat = min(p.z[k], roof_limit)
            match_seat(p, k, seat, 62.0)
            mouths.append(p.xy[k])
            levels.append(seat)
        delta = mouths[1] - mouths[0]
        length = np.linalg.norm(delta)
        at = rail.grid(0, length, 2.6)
        tangent = delta / length
        normal = np.array([tangent[1], -tangent[0]])
        xy = mouths[0] + at[:, None] * tangent
        z = np.interp(at, [0, length], levels)
        n = np.tile(normal, (len(xy), 1))
        deck = z + 0.21
        # Two clear lanes in each bore and chamfered shoulders below the upper road.
        half = 4.85
        section = (
            (-half, -0.08),
            (-half, 4.40),
            (-half + 0.71, 5.13),
            (half - 0.71, 5.13),
            (half, 4.40),
            (half, -0.08),
        )

        def edge(u, h):
            return xyz(xy + normal * u, deck + h)

        for (a, h), (b, j) in zip(section, section[1:]):
            roads.band(edge(a, h), edge(b, j), (0.36, 0.38, 0.375), 0.12)
        roads.band(edge(-half - 0.53, 5.84), edge(half + 0.53, 5.84), WALL)
        for side in (-1, 1):
            roads.band(
                edge(side * (half + 0.53), -0.2), edge(side * (half + 0.53), 5.84), WALL
            )
            roads.band(
                edge(side * (half - 0.04), 1.05),
                edge(side * (half - 0.04), 1.18),
                (0.71, 0.68, 0.53),
                0.23,
            )
            roads.band(
                edge(side * (half - 0.10), 3.83),
                edge(side * (half - 0.10), 3.97),
                (0.88, 0.82, 0.66),
                0.78,
                keep=(at[:-1] % 9) < 3.1,
            )
        for k in (0, -1):

            def ring(enlarge):
                return np.array(
                    [
                        np.r_[
                            xy[k] + normal * (u + np.sign(u) * enlarge),
                            deck[k] + h + (enlarge if h > 1 else 0),
                        ]
                        for u, h in section
                    ]
                )

            inside = ring(0)
            outside = ring(0.55)
            roads.band(inside, outside, (0.64, 0.64, 0.59), 0.18)
            # Line the short concrete throat and join its two outside shoulders to the incoming road.
            landward = tangent * (-1 if k == 0 else 1)
            incoming, _ = connections[k]
            h = by_id[incoming].width / 2
            for side in (-1, 1):
                door = xy[k] + side * normal * half
                edge_out = xy[k] + side * normal * h
                tri = np.array([door, edge_out, door - landward * 4.0])
                roads.add(xyz(tri, deck[k] + 0.018), [[0, 1, 2]], (0.29, 0.295, 0.295))
        # Emit normal pavement and retain the underlying connected profile for clearance checks.
        profiles.append(
            SimpleNamespace(
                xy=xy,
                along=at,
                z=z,
                left_z=z.copy(),
                right_z=z.copy(),
                right=n,
                width=half * 2,
                motor=True,
                way={
                    "id": way_id,
                    "tunnel": True,
                    "bridge": False,
                    "class": "primary",
                    "zh": "嘉陵江滨江路",
                    "oneway": True,
                    "lanes": 2,
                },
            )
        )


def dress_western_junctions(ground, roads, profiles):
    """Close seams and cut the hillside only where a landing or a joining ramp occupies it."""
    centers = np.vstack([p.xy[[0, -1]] for p in profiles if p.way["id"] in RIVER_SPANS])
    nodes = defaultdict(list)
    cuts = []
    for p in profiles:
        radius = np.min(np.linalg.norm(p.xy[:, None, :] - centers, axis=2), axis=1)
        if radius.min() > 144:
            continue
        for k in (0, -1):
            if radius[k] < 144:
                nodes[tuple(p.xy[k].round(2))].append((p, k))
        side = p.right * (p.width / 2)
        left, right = p.xy - side, p.xy + side
        zl, zr = p.left_z + 0.21, p.right_z + 0.21
        # A sloping road spans the coarse DEM triangles. Clip along its true edge
        # where the hillside can emerge through it, including the verge of an underpass.
        buried = (radius < 144) & (
            (ground.z(*p.xy.T) > p.z - 0.65)
            | (ground.z(*left.T) > zl - 0.65)
            | (ground.z(*right.T) > zr - 0.65)
        )
        runs = np.flatnonzero(np.diff(np.r_[False, buried[:-1] | buried[1:], False]))
        for a, b in runs.reshape(-1, 2):
            j = slice(a, b + 1)
            poly = Polygon(np.vstack([left[j], right[j][::-1]])).buffer(0)
            if poly.is_empty:
                continue
            cuts.extend(shapely.get_parts(poly))
            for edge, level in ((left, zl), (right, zr)):
                g = ground.z(*edge[j].T)
                # A stone cut face joins high ground, a short return seats the fill side.
                roads.band(xyz(edge[j], level[j] - 0.04), xyz(edge[j], g - 0.35), WALL)
    for items in nodes.values():
        if len(items) < 2:
            continue
        p, k = items[0]
        z = p.z[k] + 0.21
        same = [(v, j) for v, j in items if abs(v.z[j] + 0.21 - z) < 0.36]
        if len(same) < 2:
            continue
        sides = [
            v.xy[j] + sign * v.right[j] * (v.width / 2)
            for v, j in same
            for sign in (-1, 1)
        ]
        hull = MultiPoint(sides).convex_hull
        if hull.geom_type == "Polygon" and hull.area > 0.02:
            ring = np.asarray(hull.exterior.coords)[:-1]
            roads.fan(
                np.r_[p.xy[k], z + 0.009], xyz(ring, z + 0.009), (0.29, 0.295, 0.295)
            )
    return cuts


class WestDistrict:
    def __init__(self, core):
        self.data = json.loads((DATA / "liziba.json").read_text())
        self.core = core
        self.bounds = self.data["bounds"]
        self.wet = unary_union(
            [Polygon(p["outer"], p["inners"]) for p in self.data["water"]]
        )
        coarse, self.level = build_terrain(self.wet, self.bounds)
        self.cell = 10.0
        self.gx = np.arange(coarse.gx[0], coarse.gx[-1] + 1, self.cell)
        self.gy = np.arange(coarse.gy[0], coarse.gy[-1] + 1, self.cell)
        x, y = np.meshgrid(self.gx, self.gy)
        self.Z = coarse.at(x, y)
        # Match the existing surveyed edge exactly, including its shoreline elevations.
        weight = np.clip((x[-1, -1] - x) / 60, 0, 1)
        edge = core.z(np.full(len(self.gy), self.gx[-1]), self.gy)
        self.Z[:] = self.Z * weight + edge[:, None] * (1 - weight)
        s = (x - ORIGIN[0]) * AXIS[0] + (y - ORIGIN[1]) * AXIS[1]
        n = (x - ORIGIN[0]) * RIVER[0] + (y - ORIGIN[1]) * RIVER[1]
        # The coarse DSM contains the station roof. Restore the lower street terrace
        # on the river side and the rising slope behind the residential wings.
        w = np.clip((175 - abs(s - 18)) / 35, 0, 1) * np.clip(
            (70 - abs(n - 8)) / 24, 0, 1
        )
        street = STREET_Z - 0.45 + np.clip(-n - 9, 0, 65) * 0.53
        self.Z[:] += w * (street - self.Z)

    def clear_track(self, layout):
        x, y = np.meshgrid(self.gx, self.gy)
        points = shapely.points(x, y)
        distance = shapely.distance(layout.reference, points)
        s = shapely.line_locate_point(layout.reference, points)
        rail_z = np.interp(s, layout.axis, layout.z)
        terrain_weight = np.clip((32 - distance) / 18, 0, 1)
        self.Z[:] -= np.maximum(self.Z - (rail_z - 6.5), 0) * terrain_weight
        # Retain level sidewalks and grade the exposed slopes into the western roadbeds.
        # Viaducts span the terrain independently, including the lower riverside expressway.
        delta = np.zeros_like(x)
        weights = np.zeros_like(x)
        self.road_heights = {}
        for row in self.data["streets"]:
            line = LineString(row["pts"])
            if row["bridge"] or line.length < 3:
                continue
            at = rail.grid(0, line.length, 6.0)
            xy = shapely.get_coordinates(shapely.line_interpolate_point(line, at))
            raw = self.z(*xy.T)
            grade = gaussian_filter1d(raw, 2.0, mode="nearest")
            if row["name"] == "桂花园路":
                local = (xy - ORIGIN) @ AXIS
                blend = np.clip((215 - abs(local)) / 90, 0, 1)
                grade += blend * (rail.LIZIBA_RAIL_Z + 1.3 - grade)
            limit = (0.11 if row["width"] >= 6.5 else 0.17) * np.diff(at)
            for j in range(1, len(at)):
                grade[j] = min(grade[j], grade[j - 1] + limit[j - 1])
            for j in range(len(at) - 2, -1, -1):
                grade[j] = min(grade[j], grade[j + 1] + limit[j])
            self.road_heights[(row["id"], tuple(row["pts"][0]))] = grade
            reach = row["width"] / 2 + 17.0
            x0, y0, x1, y1 = line.bounds
            region = (x >= x0 - reach) & (x <= x1 + reach) & (y >= y0 - reach) & (y <= y1 + reach)
            pts = points[region]
            distance = shapely.distance(line, pts)
            weight = np.clip((reach - distance) / 15.0, 0, 1) ** 2
            target = np.interp(shapely.line_locate_point(line, pts), at, grade)
            delta[region] += weight * (target - self.Z[region])
            weights[region] += weight
        self.Z += delta / np.maximum(weights, 1.0) * np.clip((self.gx[-1] - x) / 35.0, 0, 1)

    def z(self, x, y):
        x, y = np.broadcast_arrays(np.atleast_1d(x), np.atleast_1d(y))
        z = map_coordinates(
            self.Z, [(y - self.gy[0]) / self.cell, (x - self.gx[0]) / self.cell], order=1, mode="nearest"
        )
        return np.where(x < self.gx[-1], z, self.core.z(x, y))

    def tint_slopes(self, terrain):
        v, faces, color, glow = terrain
        x, y = np.meshgrid(self.gx, self.gy)
        s = (x - ORIGIN[0]) * AXIS[0] + (y - ORIGIN[1]) * AXIS[1]
        n = (x - ORIGIN[0]) * RIVER[0] + (y - ORIGIN[1]) * RIVER[1]
        green = (
            np.clip((760 - abs(s)) / 135, 0, 1)
            * np.clip((-n + 5) / 32, 0, 1)
            * np.clip((n + 710) / 135, 0, 1)
        )
        parks = unary_union([Polygon(p["outer"]).buffer(0) for p in self.data["parks"]])
        green = np.maximum(green, shapely.contains_xy(parks, x, y))
        variation = gaussian_filter(np.random.default_rng(508).normal(size=x.shape), 1.3)
        canopy = np.array([0.34, 0.43, 0.31]) + variation[..., None] * 0.115
        amount = (green * 0.86 * np.clip((self.Z - self.level) / 9, 0, 1)).ravel()[:, None]
        return v, faces, color * (1 - amount) + canopy.reshape(-1, 3) * amount, glow

    def buildings(self):
        for row in self.data["buildings"]:
            p = Polygon(row["outer"])
            x, y = p.centroid.coords[0]
            heights = self.z(*np.array(p.exterior.coords).T)
            height = num(row.get("height"))
            levels = num(row.get("levels"))
            source = "cbmf" if row["id"].startswith("cbmf-") or row.get("cbmf") else "tag:height"
            if not height:
                source = "tag:levels" if levels else "default"
                levels = levels or (4 + int(row["id"][1:]) % 6)
                height = levels * 3.15 + 0.7
            height = max(4.0, min(270.0, height))
            levels = int(levels or max(1, round(height / 3.25)))
            use = row.get("use", "")
            shape = poly_json(p, x, y)
            yield {
                "id": row["id"],
                "tier": "base",
                "name_zh": row.get("name", ""),
                "archetype": _archetype(
                    "Residential" if use in ("apartments", "residential", "yes") else use, height
                ),
                "site": {
                    "origin": [round(x, 2), round(y, 2)],
                    "ground_z": round(float(heights.min()), 2),
                    "footprint": shape,
                },
                "massing": [
                    {
                        "name": "main",
                        "kind": "mass",
                        "polygon": shape,
                        "base": 0.0,
                        "top": height,
                        "height_source": source,
                        "storeys": sdk.storeys_for(0.0, height, levels),
                    }
                ],
            }

    def streets(self, layout):
        roads = Batch()
        profiles = []
        for row in self.data["streets"]:
            line = LineString(row["pts"])
            if line.length < 3:
                continue
            at = rail.grid(0, line.length, 6.0)
            xy = shapely.get_coordinates(shapely.line_interpolate_point(line, at))
            delta = np.gradient(xy, axis=0)
            normal = np.column_stack([-delta[:, 1], delta[:, 0]]) / np.maximum(
                np.linalg.norm(delta, axis=1)[:, None], 0.001
            )
            half = row["width"] / 2
            left, right = xy + half * normal, xy - half * normal
            zl, zr = self.z(*left.T), self.z(*right.T)
            z = self.z(*xy.T)
            bridge = bool(row["bridge"])
            if bridge:
                bed = np.maximum(z, self.level + 9)
                z = gaussian_filter1d(bed, 3.0, mode="nearest") + 4.5
                near = shapely.distance(layout.reference, shapely.points(xy)) < half + 3
                s = shapely.line_locate_point(layout.reference, shapely.points(xy[near]))
                z[near] = np.minimum(z[near], np.interp(s, layout.axis, layout.z) - 5.7)
                zl = zr = z
            else:
                grade = self.road_heights[(row["id"], tuple(row["pts"][0]))]
                # Close the shoulder to the hillside on cut and fill sections.
                zl = np.maximum(grade + 0.12, zl + 0.04)
                zr = np.maximum(grade + 0.12, zr + 0.04)

            profiles.append(
                SimpleNamespace(
                    xy=xy,
                    along=at,
                    z=(zl + zr) / 2,
                    left_z=zl.copy(),
                    right_z=zr.copy(),
                    right=-normal,
                    width=2 * half,
                    motor=True,
                    way={
                        "id": row["id"],
                        "tunnel": False,
                        "bridge": bridge,
                        "class": row["road"],
                        "zh": row["name"],
                        "oneway": row.get("oneway", row["id"] in RIVER_SPANS),
                        "lanes": row.get(
                            "lanes", 4 if row["id"] in RIVER_SPANS else None
                        ),
                    },
                )
            )
        seat_river_decks(profiles)
        binjiang_underpasses(profiles, roads)
        self.approach_cuts = dress_western_junctions(self, roads, profiles)
        for p in profiles:
            paint_road(
                roads,
                p.xy,
                -p.right,
                p.left_z,
                p.right_z,
                p.width / 2,
                p.along,
                p.way["bridge"],
                one_way_lanes=(p.way.get("lanes") or 1)
                if p.way.get("oneway") or p.way["tunnel"]
                else 0,
            )
        return roads, profiles

    def surroundings(self, layout):
        batch = Batch()
        rng = np.random.default_rng(482)
        viewpoint = np.array(self.data["station"]["viewpoint"])
        # The mapped viewpoint sits near the inner rail of a longitudinal riverside terrace.
        v_s, v_n = (viewpoint - ORIGIN) @ AXIS, (viewpoint - ORIGIN) @ RIVER
        pad_track = rail.Track(
            [list(world(v_s - 41, v_n + 5)) + [STREET_Z], list(world(v_s + 35, v_n + 5)) + [STREET_Z]]
        )
        deck = pad_track.point([0, 76])
        rail.slab(batch, pad_track, [0, 76], -7.0, 7.0, -3.5, 3.56, WALL)
        rail.slab(batch, pad_track, [0, 76], -7.05, 7.05, 0.06, 0.14, PAVING)
        for at in np.arange(0.25, 76, 2.15):
            rail.slab(batch, pad_track, [at, at + 0.095], 6.63, 6.74, 0.18, 1.16, METAL)
        for top in (0.68, 1.27):
            rail.slab(batch, pad_track, [0.23, 75.8], 6.62, 6.76, top, 0.09, METAL)
        for at in np.arange(0.25, 76, 3.8):
            rail.slab(batch, pad_track, [at, at + 0.035], -6.98, 7.0, 0.201, 0.01, (0.51, 0.49, 0.45))
        for at in (4.0, 27.0, 53.0, 71.0):
            rail.slab(batch, pad_track, [at, at + 2.4], 4.34, 4.92, 0.52, 0.14, (0.51, 0.39, 0.27))
            for off in (0.2, 1.98):
                rail.slab(batch, pad_track, [at + off, at + off + 0.17], 4.36, 4.90, 0.19, 0.35, METAL)
        for at in (8.0, 37.0, 68.0):
            foot = pad_track.point(at, 5.84, 0.20)[0]
            rail.rod(batch, foot, foot + [0, 0, 4.10], 0.071, METAL)
            rail.slab(
                batch, pad_track, [at - 0.33, at + 0.33], 5.65, 6.00, 4.20, 0.13, (0.97, 0.86, 0.67), 0.81
            )
        # Wooded slopes form the backdrop to the portal. Clear streets, mapped buildings and train gauge.
        masks = [Polygon(b["outer"]).buffer(2.0) for b in self.data["buildings"]]
        masks += [LineString(r["pts"]).buffer(r["width"] / 2 + 1) for r in self.data["streets"]]
        masks += [
            Polygon(self.data["station"]["footprint"]).buffer(6.5),
            layout.reference.buffer(9),
            self.wet.buffer(3),
            Polygon(
                np.vstack(
                    [
                        deck[0, :2] + RIVER * 8,
                        deck[1, :2] + RIVER * 8,
                        deck[1, :2] - RIVER * 8,
                        deck[0, :2] - RIVER * 8,
                    ]
                )
            ),
        ]
        tree = shapely.STRtree(masks)
        parks = unary_union([Polygon(row["outer"]).buffer(0) for row in self.data["parks"]])
        seeds = rng.uniform(self.bounds[:2], self.bounds[2:], (8500, 2))
        dist = np.linalg.norm(seeds - ORIGIN, axis=1)
        along = (seeds - ORIGIN) @ AXIS
        lateral = (seeds - ORIGIN) @ RIVER
        hillside = (abs(along) < 410) & (lateral < 0) & (lateral > -295)
        seeds = seeds[(shapely.contains_xy(parks, *seeds.T) & (dist < 1500)) | hillside]
        # Dense broadleaf planting on Eling's river-facing hillside frames the station portals.
        a, b = np.meshgrid(np.arange(-390, 300, 7.8), np.arange(-210, -9, 7.8))
        undergrowth = ORIGIN + a.ravel()[:, None] * AXIS + b.ravel()[:, None] * RIVER
        seeds = np.vstack([seeds, undergrowth + rng.uniform(-2.4, 2.4, undergrowth.shape)])
        crown = sdk.sphere(1, subdivisions=1)
        for xy in seeds:
            if len(tree.query(Point(xy), predicate="intersects")):
                continue
            z = self.z(*xy)[0]
            radius = rng.uniform(2.3, 5.5)
            foot = np.r_[xy, z - 0.15]
            rail.rod(batch, foot, foot + [0, 0, radius * 1.2], radius * 0.077, BARK)
            for k, color in enumerate([(0.25, 0.38, 0.26), (0.34, 0.45, 0.30), (0.40, 0.49, 0.31)]):
                heading = k * 2.4 + rng.uniform(-0.4, 0.4)
                center = foot + [
                    np.cos(heading) * radius * 0.45,
                    np.sin(heading) * radius * 0.45,
                    radius * (1.2 + 0.25 * k),
                ]
                batch.add(
                    crown.vertices * [radius * 0.79, radius * 0.78, radius * 0.80] + center,
                    crown.faces,
                    color,
                )
        return batch
