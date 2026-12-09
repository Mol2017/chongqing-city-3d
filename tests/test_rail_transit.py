"""The mapped tracks, terrain cut and bridge grades share one coordinate frame."""

import json
import unittest

import numpy as np
import shapely
from shapely.geometry import LineString, Point

from cityagent import rail_transit as rail
from cityagent.compose import Ground
from cityagent.ground import DATA, ROOT


class RailTransitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ways = json.loads((DATA / "district.json").read_text())["ways"]
        cls.ways = {way["id"]: way for way in ways}
        cls.ground = Ground()
        cls.layout = rail.LineTwo(cls.ways, cls.ground.gx[0])
        cls.six = rail.line_six(cls.ways)

    def test_stations_follow_both_guideways(self):
        a, b = self.layout.tracks
        pts = a.point(rail.grid(*a.visible[-1], 7.0))
        gaps = np.array([b.line.distance(Point(pt[:2])) for pt in pts])
        self.assertGreater(gaps.min(), 2.91)
        self.assertLess(gaps.max(), 4.85)
        for t in (a, b):
            self.assertGreater(t.s[-1] - t.visible[-1][1], 120)
            self.assertAlmostEqual(t.point(t.visible[-1][1])[0, 0], self.ground.gx[0], places=3)
            valid = (t.s > t.visible[-1][0] + 10) & (t.s < t.visible[-1][1])
            grade = np.diff(t.p[valid, 2]) / np.diff(t.s[valid])
            self.assertLess(np.max(abs(grade)), 0.061)
            for (_, stop), (_, _, x, y) in zip(t.stops, rail.STOPS):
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
        self.assertEqual({s["name"] for s in sc["railTransit"]["signs"]}, {s[0] for s in rail.STOPS})
        meshes = sc["railTransit"]["meshes"]
        self.assertEqual(len(meshes), 6)
        self.assertGreaterEqual(min(m["lo"][0] for m in meshes), self.ground.gx[0])
        for station in meshes[1:4]:
            self.assertLess(max(station["span"]) / 65535.0, 0.003)


if __name__ == "__main__":
    unittest.main()
