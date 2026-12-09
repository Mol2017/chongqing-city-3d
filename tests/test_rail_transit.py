"""The mapped tracks, terrain cut and bridge grades share one coordinate frame."""

import json
import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Point

from cityagent import liziba
from cityagent import rail_transit as rail
from cityagent.compose import Ground
from cityagent.ground import DATA, ROOT


class RailTransitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ways = json.loads((DATA / "district.json").read_text())["ways"]
        cls.ways = {way["id"]: way for way in ways}
        cls.ground = Ground()
        cls.west = liziba.WestDistrict(cls.ground)
        cls.layout = rail.LineTwo(cls.ways, cls.west.gx[0], cls.west.data["tracks"])
        cls.six = rail.line_six(cls.ways)

    def test_stations_follow_both_guideways(self):
        a, b = self.layout.tracks
        pts = a.point(rail.grid(*a.visible[-1], 7.0))
        gaps = np.array([b.line.distance(Point(pt[:2])) for pt in pts])
        self.assertGreater(gaps.min(), 2.91)
        self.assertLess(gaps[pts[:, 0] >= self.ground.gx[0]].max(), 4.85)
        # The mapped beams diverge at the western interchange.
        self.assertLess(gaps.max(), 12.5)
        for t in (a, b):
            self.assertGreater(t.s[-1] - t.visible[-1][1], 120)
            self.assertAlmostEqual(t.point(t.visible[-1][1])[0, 0], self.west.gx[0], places=3)
            valid = (t.s > t.visible[-1][0] + 10) & (t.s < t.visible[-1][1])
            grade = np.diff(t.p[valid, 2]) / np.diff(t.s[valid])
            self.assertLess(np.max(abs(grade)), 0.061)
            for (_, stop), (_, _, x, y) in zip(t.stops, self.layout.stations, strict=True):
                self.assertLess(np.linalg.norm(t.point(stop)[0, :2] - [x, y]), 5.2)
                platform = t.point(rail.grid(stop - 45, stop + 45))
                self.assertLess(np.ptp(platform[:, 2]), 0.055)

    def test_metro_uses_both_bridge_trackbeds_and_the_hidden_connector(self):
        for t in self.six:
            self.assertEqual([s[0] for s in t.stops], ["大剧院", "小什字", "上新街"])
            north, south = t.visible
            self.assertLess(north[1], t.stops[1][1])
            self.assertLess(t.stops[1][1], south[0])
            for bridge, span in zip(("qiansimen_bridge", "dongshuimen_bridge"), t.visible):
                site = json.loads((ROOT / "buildings" / bridge / "spec.json").read_text())["site"]
                p = np.asarray(site["path"])[:, :3] + [*site["origin"], site["ground_z"]]
                path, axis = LineString(p[:, :2]), rail.cumulative(p)
                for row in t.point(rail.grid(*span, 12.0)):
                    xy = Point(row[:2])
                    self.assertAlmostEqual(path.distance(xy), 2.5, delta=0.03)
                    road = np.interp(path.project(xy), axis, p[:, 2])
                    self.assertAlmostEqual(road - row[2], 11.77, delta=0.035)

    def test_train_body_clears_the_ramp_trees_and_lamp_heads(self):
        sc = json.loads((ROOT / "viewer/scene.json").read_text())
        # Former intersections at the east tunnel mouth and below the west exit ramp.
        sections = np.r_[np.arange(477.0, 527.0, 0.75), np.arange(832.0, 858.0, 0.75)]
        points = np.vstack([t.point(sections, u) for t in self.layout.tracks for u in (-1.34, 0, 1.34)])
        lo, hi = points.min(axis=0), points.max(axis=0)

        def array(mesh, key, dtype):
            k, offset, n = mesh[key]
            return np.memmap(
                ROOT / "viewer" / f"scene-{k}.bin", mode="r", offset=offset, dtype=dtype, shape=(n,)
            )

        for key in ("terrain", "roads", "streetDetails"):
            mesh = sc[key]
            v = np.asarray(mesh["lo"]) + array(mesh, "pos", "<u2").reshape(-1, 3) * (
                np.array(mesh["span"]) / 65535.0
            )
            f = array(mesh, "idx", "<u4" if mesh["i32"] else "<u2").reshape(-1, 3)
            keep = (
                (v[:, 0] > lo[0] - 50)
                & (v[:, 0] < hi[0] + 50)
                & (v[:, 1] > lo[1] - 35)
                & (v[:, 1] < hi[1] + 35)
            )
            triangles = v[f[keep[f].any(axis=1)]]
            normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
            valid = abs(normals[:, 2]) > 0.001
            triangles, normals = triangles[valid], normals[valid]
            tree = shapely.STRtree(shapely.polygons(triangles[:, :, :2]))
            pi, ti = tree.query(shapely.points(points[:, :2]), predicate="intersects")
            dt = points[pi] - triangles[ti, 0]
            height = -dt[:, 2] - (dt[:, :2] * normals[ti, :2]).sum(axis=1) / normals[ti, 2]
            self.assertFalse(np.any((height > -0.52) & (height < 4.12)), key)

    def test_composed_scene_replaces_the_isolated_bridge_shuttles(self):
        sc = json.loads((ROOT / "viewer/scene.json").read_text())
        for b in sc["buildings"]:
            if b["id"] in rail.BRIDGES:
                self.assertFalse(any(j["name"] == "metro_train" for j in b["moving"]))
        self.assertEqual({l["id"] for l in sc["railTransit"]["lines"]}, {"2", "6"})
        self.assertEqual(
            {s["name"] for s in sc["railTransit"]["signs"]}, {s[0] for s in self.layout.stations}
        )
        meshes = sc["railTransit"]["meshes"]
        self.assertEqual(len(meshes), 8)
        self.assertGreaterEqual(min(m["lo"][0] for m in meshes), self.west.gx[0])
        for station in meshes[1:4]:
            self.assertLess(max(station["span"]) / 65535.0, 0.003)

    def test_liziba_has_two_clear_through_bores_and_level_side_platforms(self):
        sc = json.loads((ROOT / "viewer/scene.json").read_text())
        desc = next(b["mesh"] for b in sc["buildings"] if b["id"] == "w481835399")

        def unpack(key, dtype):
            c, offset, n = desc[key]
            return np.memmap(
                ROOT / "viewer" / f"scene-{c}.bin", dtype=dtype, mode="r", offset=offset, shape=(n,)
            )

        v = np.array(desc["lo"]) + unpack("pos", "<u2").reshape(-1, 3) * np.array(desc["span"]) / 65535
        f = unpack("idx", "<u4" if desc["i32"] else "<u2").reshape(-1, 3)
        # Slice all faces through the full train envelope, including vertical end walls.
        # The roofs and support slabs are outside this height range on both tracks.
        profile = np.array(self.west.data["station"]["footprint"])
        footprint = shapely.Polygon(profile)
        for track in self.layout.tracks:
            at = dict(track.stops)["李子坝"]
            sweep = LineString(track.point(rail.grid(at - 67, at + 67))[:, :2]).buffer(
                1.46, cap_style="flat"
            )
            self.assertGreater(track.line.intersection(footprint).length, 119)
            z = track.point(at)[0, 2]
            triangles = v[f]
            for h in (z - 0.45, z + 1.04, z + 2.64, z + 4.08):
                tri = triangles[(triangles[:, :, 2].min(1) < h) & (triangles[:, :, 2].max(1) > h)]
                next_v = np.roll(tri, -1, axis=1)
                through = (tri[:, :, 2] < h) != (next_v[:, :, 2] < h)
                a, b = tri[through], next_v[through]
                cut = a[:, :2] + (b - a)[:, :2] * ((h - a[:, 2]) / (b[:, 2] - a[:, 2]))[:, None]
                self.assertFalse(
                    shapely.intersects(shapely.linestrings(cut.reshape(-1, 2, 2)), sweep).any(), h
                )
        for p in self.west.data["station"]["platforms"].values():
            self.assertTrue(footprint.buffer(0.15).covers(shapely.Polygon(p)))
        self.assertAlmostEqual(
            sc["lizibaTerrain"]["lo"][0] + sc["lizibaTerrain"]["span"][0], self.ground.gx[0], places=2
        )


if __name__ == "__main__":
    unittest.main()
