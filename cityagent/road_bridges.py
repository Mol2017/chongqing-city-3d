"""Register mapped carriageways against the asphalt faces of the five modelled road bridges."""

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from .bridge_lamps import arm_tips
from .road_graph import MAJOR, frame, lines, stations, unit
from .skills import qiansimen_landing

# The third entry is the lower, road/metro level of Chaotianmen.
BRIDGES = {
    "qiansimen_bridge": ("千厮门", ("road_surface",), ()),
    "dongshuimen_bridge": ("东水门", ("road_surface",), ()),
    "huanghuayuan_bridge": ("黄花园", ("deck_asphalt",), ()),
    "shibanpo_bridge": ("重庆长江大桥", ("deck_asphalt",), ()),
    "chaotianmen_bridge": (
        "朝天门大桥",
        ("approach_asphalt", "deck_upper"),
        ("approach_deck_lower", "deck_lower"),
    ),
}


class Surface:
    def __init__(self, meshes, off):
        triangles = (
            np.concatenate([m.triangles[m.face_normals[:, 2] > 0.70] for m in meshes])
            + off
        )
        self.tri = triangles
        self.faces = np.asarray([Polygon(t[:, :2]) for t in triangles], dtype=object)
        self.tree = shapely.STRtree(self.faces)
        self.outline = shapely.union_all(self.faces)

    def height(self, xy):
        pt = Point(xy)
        hit = self.tree.query(pt, predicate="intersects")
        i = hit[0] if len(hit) else self.tree.nearest(pt)
        a, b, c = self.tri[i]
        normal = np.cross(b - a, c - a)
        return a[2] - np.dot(normal[:2], xy - a[:2]) / normal[2]


class Crossing:
    def __init__(self, spec, parts):
        self.key = spec["id"]
        self.name, high, low = BRIDGES[self.key]
        off = np.r_[spec["site"]["origin"], spec["site"]["ground_z"]]
        path = np.asarray(spec["site"]["path"])[:, :2] + off[:2]
        self.axis = LineString(path)
        self.lamp_heads = arm_tips(parts["lamps"].mesh,off)
        self.upper = Surface([parts[k].mesh for k in high], off)
        walk = ("deck_upper_walk", "approach_walk") if self.key == "chaotianmen_bridge" else ("sidewalks",)
        self.walk = Surface([parts[k].mesh for k in walk], off)
        self.lower = Surface([parts[k].mesh for k in low], off) if low else None
        self.zone = self.axis.buffer(67)
        self.layer = {
            "qiansimen_bridge": 4,
            "dongshuimen_bridge": 3,
            "huanghuayuan_bridge": 3,
            "shibanpo_bridge": 2,
            "chaotianmen_bridge": 2,
        }[self.key]

    def fit_entry_lane(self, p):
        """Keep the separately mapped Yuzhong slip lane on the widened east side until it merges."""
        station, offset = qiansimen_landing.local(p.xy).T
        take = (station >= -.01) & (station <= 78)
        for i in np.flatnonzero(take):
            t = np.clip(station[i] / 73., 0., 1.)
            lateral = -4.0 - 6.45*(1-t)**2*(1+2*t)
            p.xy[i] += (lateral-offset[i])*qiansimen_landing.WEST
            p.z[i] = self.upper.height(p.xy[i])
            p.built[i] = True
        if np.any(take):
            p.way["deck_model"] = self.key
            p.right, p.along = frame(p.xy), stations(p.xy)

    def fit(self, p):
        lower = self.lower and ("下层" in p.way["zh"] or p.way["layer"] == 1)
        is_walk = not p.motor
        surface = self.walk if is_walk else self.lower if lower else self.upper
        road = LineString(p.xy)
        if not self.zone.intersects(road):
            return
        corrected = {}
        widths = []
        for k, (pt, r) in enumerate(zip(p.xy, p.right)):
            here = Point(pt)
            s = self.axis.project(here)
            axis_xy = np.asarray(self.axis.interpolate(s).coords[0])
            local = [
                self.axis.interpolate(max(0.0, s - 0.5)),
                self.axis.interpolate(min(self.axis.length, s + 0.5)),
            ]
            along = unit(np.diff([a.coords[0] for a in local], axis=0)[0])
            overrun = np.dot(pt - axis_xy, along)
            if abs(overrun) > 6.0 or np.linalg.norm(pt - axis_xy) > 60:
                continue
            right = np.array([along[1], -along[0]])
            direction = np.sign(r @ right)
            if abs(r @ right) < 0.70:
                continue
            lateral = right * direction
            # Sample a complete cross-section inboard of the oblique abutment cap.
            # At the cap itself a lateral transect can hit just one sliver of asphalt.
            sample_s = np.clip(s, 6.0, self.axis.length - 6.0)
            origin = np.asarray(self.axis.interpolate(sample_s).coords[0])
            section = LineString([origin - 65 * lateral, origin + 65 * lateral])
            bands = sorted(
                [
                    sorted((np.asarray(s.coords)[[0, -1]] - origin) @ lateral)
                    for s in lines(surface.outline.intersection(section))
                ],
                key=lambda a: a[0],
            )
            # Some asphalt meshes meet edge-to-edge. Collapse precision seams,
            # retaining the real median where the two concrete decks are separate.
            merged = []
            for a, b in bands:
                if merged and a - merged[-1][1] < 0.3:
                    merged[-1][1] = max(merged[-1][1], b)
                else:
                    merged.append([a, b])
            if not merged:
                continue
            if is_walk:
                source_offset = (pt - axis_xy) @ lateral
                a, b = min(
                    merged,
                    key=lambda center: abs(
                        source_offset - (center[0] + center[1]) * 0.5
                    ),
                )
            elif self.key == "qiansimen_bridge" and s < 73.0:
                # The flare on the east is reserved for the separately mapped entry lane.
                a, b = 0.0, 8.0
            elif len(merged) > 1:
                a, b = max(merged, key=lambda ab: (ab[0] + ab[1]) * 0.5)
            else:
                a, b = merged[0]
                a = (a + b) / 2
            if lower and not is_walk:
                # Metro tracks occupy the central 9.2 m of the lower deck.
                a += min(4.6, (b - a) * 0.40)
            if b - a < 2.2:
                continue
            dest = axis_xy + along * overrun + lateral * ((a + b) * 0.5)
            p.built[k] = surface.outline.distance(Point(dest)) < 0.14
            corrected[k] = np.r_[dest - pt, surface.height(dest) - p.z[k]]
            widths.append(b - a)
        if not corrected:
            return
        p.smooth_to(corrected, 45.0)
        p.way["deck_model"] = self.key
        p.width = min(p.width, float(np.percentile(widths, 20)))
        p.right = frame(p.xy)
        p.along = stations(p.xy)


class Bridges:
    def __init__(self):
        self.items = []

    def add(self, building, spec):
        if spec["id"] in BRIDGES:
            self.items.append(Crossing(spec, building.parts))

    def fit(self, p):
        if p.way["tunnel"] or (
            p.way["class"] not in MAJOR and p.way["id"] != qiansimen_landing.ENTRY_RAMP
            and not (p.way["bridge"] and not p.motor)
        ):
            return
        for bridge in self.items:
            if p.way["id"] == qiansimen_landing.ENTRY_RAMP and bridge.key == "qiansimen_bridge":
                bridge.fit_entry_lane(p)
            elif bridge.name in p.way["zh"] or (
                bridge.key == "chaotianmen_bridge"
                and p.way["id"] in (137406458, 137432989)
            ):
                # The upper slab extends 28 m beyond the OSM bridge ways onto Wuhong Road.
                bridge.fit(p)
            elif not p.motor and p.way["bridge"] and 0 < p.way["layer"] < bridge.layer:
                # Public stairs and pedestrian ramps wind beneath the upper carriageway
                # at several bridgeheads. Keep each mapped level below its actual soffit.
                if not bridge.zone.intersects(LineString(p.xy)):
                    continue
                points = shapely.points(p.xy)
                overlap = shapely.dwithin(
                    bridge.upper.outline, points, p.width / 2 + 0.6
                )
                gap = 0.75 + 2.85 * (bridge.layer - p.way["layer"])
                for i in np.flatnonzero(overlap):
                    p.ceilings[i] = bridge.upper.height(p.xy[i]) - gap
