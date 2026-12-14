"""Geometry regressions against the city files actually shipped to the viewer."""

from pathlib import Path
import unittest

import numpy as np

from cityagent import relief, hill_stairs
from cityagent.skills import hillside_blocks as hill, shibati


class HillsideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene, cls.buffers = relief.files(Path(__file__).resolve().parents[1] / "viewer")
        cls.records = {b["id"]: b for b in cls.scene["buildings"]}

    def geometry(self, key):
        return relief.unpack(self.records[key]["mesh"], self.buffers)

    def test_podium_contact(self):
        self.assertFalse([b["id"] for b in self.records.values() if b["stage"] == "draft"])
        vertices, faces = self.geometry(hill.PODIUM)
        # The main terrace is a broad horizontal plane below the parapet.
        xyz = vertices[faces]
        normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
        above = np.ptp(xyz[:, :, 2], axis=1) < 0.002
        deck = max(xyz[above & (normals[:, 2] > 30), 0, 2])
        for key in hill.TOWERS:
            self.assertEqual(self.records[key]["host"], hill.PODIUM)
            points, _ = self.geometry(key)
            self.assertAlmostEqual(points[:, 2].min(), deck, delta=0.01)

    def test_bridge_passes_over_traffic(self):
        points, faces = self.geometry(hill.WALKWAY)
        deck = self.records[hill.WALKWAY]["deckHeight"]
        surface = points[faces]
        self.assertTrue(np.any(np.all(abs(surface[:, :, 2] - deck) < 0.01, axis=1)))
        lanes = [
            p[2]
            for route in self.scene["roadTraffic"]
            for p in route["points"]
            if 390 < p[0] < 409 and 2301 < p[1] < 2314
        ]
        self.assertGreaterEqual(len(lanes), 6)
        centre = points[(points[:, 0] > 391) & (points[:, 0] < 408)]
        self.assertGreater(centre[:, 2].min() - max(lanes), 5.0)
        self.assertGreater(deck, max(lanes) + 5.5)

    def test_baked_stairs_and_lane_clearance(self):
        routes = {way for way, _ in hill_stairs.stair_bands(self.scene, self.buffers)}
        self.assertTrue({shibati.STAIR, 734116594, 734031545} <= routes)
        counts = self.scene["stats"]["hillside"]
        self.assertEqual(len(routes), counts["stairWays"])
        v, f = relief.unpack(self.scene["hillStairs"], self.buffers)
        self.assertEqual(len(f), 6 * counts["steps"])
        self.assertEqual((np.ptp(v[f, 2], axis=1) < 0.01).sum(), 2 * counts["steps"])
        road = [
            q.mean(axis=0)
            for way, q in hill_stairs.stair_bands(self.scene, self.buffers)
            if way == shibati.STAIR and -651 < q[:, 1].mean() < -637
        ]
        self.assertTrue(road)
        points, triangles = self.geometry(shibati.SITE)
        # The centre of the public route passes between the two shopfronts.
        import shapely

        route = shapely.LineString(road).buffer(0.98)
        footprint = shapely.polygons(points[triangles, :2])
        overhead = points[triangles[shapely.intersects(route, footprint)]]
        grade = np.asarray(sorted(road, key=lambda point: point[1]))
        below = np.interp(overhead[:, :, 1], grade[:, 1], grade[:, 2])
        self.assertTrue(np.all(overhead[:, :, 2] - below > 2.7), "Blocked pedestrian route")

    def test_repaired_blocks_touch_grade(self):
        checked = 0
        for key, base, roof, z in relief.survey(self.scene, self.buffers):
            b = self.records[key]
            if b["stage"] != "base" or b.get("detailed") or key == "w923516022":
                continue
            self.assertLessEqual(base - z.max(), 0.35, key)
            self.assertGreater(roof - np.percentile(z, 95), 0, key)
            if b.get("gradeLift"):
                self.assertGreaterEqual(roof - np.percentile(z, 95), 1.48, key)
            checked += 1
        self.assertGreater(checked, 7400)
