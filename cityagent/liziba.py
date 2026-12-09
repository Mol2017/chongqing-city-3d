"""Georeferenced western strip of the Jialing valley adjoining the original terrain."""

import json
from types import SimpleNamespace

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from . import rail_transit as rail
from . import sdk
from .bank_infill import _archetype
from .ground import DATA, build_terrain, num, poly_json
from .road_details import Batch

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


def paint_road(roads, xy, normal, zl, zr, half, at, bridge):
    def edge(side, h):
        u = (side / half + 1) / 2
        return np.column_stack([xy + side * normal, zr * (1 - u) + zl * u + h])

    roads.band(edge(-half, 0.21), edge(half, 0.21), (0.29, 0.295, 0.295))
    if bridge:
        for side in [-half, half]:
            roads.band(edge(side, -0.83), edge(side, 0.36), WALL)
    if half >= 3.1:
        for side in [-half + 0.2, half - 0.2]:
            roads.band(edge(side - 0.06, 0.24), edge(side + 0.06, 0.24), (0.74, 0.72, 0.64))
        roads.band(edge(-0.075, 0.26), edge(0.075, 0.26), (0.81, 0.65, 0.35), keep=np.mod(at[:-1], 18) < 9)


class WestDistrict:
    def __init__(self, core):
        self.data = json.loads((DATA / "liziba.json").read_text())
        self.core = core
        self.bounds = self.data["bounds"]
        self.wet = unary_union([Polygon(p["outer"], p["inners"]) for p in self.data["water"]])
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
        w = np.clip((175 - abs(s - 18)) / 35, 0, 1) * np.clip((70 - abs(n - 8)) / 24, 0, 1)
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

            paint_road(roads, xy, normal, zl, zr, half, at, bridge)
            profiles.append(
                SimpleNamespace(
                    xy=xy,
                    along=at,
                    z=(zl + zr) / 2,
                    width=half * 2,
                    motor=True,
                    way={"id": row["id"], "tunnel": False, "zh": row["name"]},
                )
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
