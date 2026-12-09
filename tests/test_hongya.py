"""Regressions visible from the Jiabin Road and Qiansimen Bridge cameras."""

import unittest

import numpy as np
from shapely.geometry import Point

from cityagent.compile import compile_building
from cityagent.compose import Ground
from cityagent.ground import ROOT
from cityagent.lighting import surface_code
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph
from cityagent.skills import hongya_frontage as site


class HongyaTest(unittest.TestCase):
    def test_walkways_and_carriageways_share_the_viaduct_grade(self):
        nodes, ways = [], []
        for way, v, kind in [
            (672167672, 45, "primary"),
            (831047009, 53, "primary"),
            (1416968845, 40, "footway"),
            (1416968869, 59, "footway"),
        ]:
            indices = []
            for u in (-110.0, 0.0, 110.0):
                i = len(nodes) + 1
                nodes.append((i, *site.xy(u, v)))
                indices.append(i)
            ways.append((way, {"highway": kind, "bridge": "yes", "layer": "1"}, indices))
        g = RoadGraph(Ground(), Bridges(), source={"nodes": nodes, "ways": ways, "controls": []})
        for p in g.profiles:
            station = (p.xy - site.ORIGIN) @ site.U
            front = abs(station) < 95
            expected = site.LANDMARK_DATUM + site.street_height(station[front]) + (0 if p.motor else 0.18)
            np.testing.assert_allclose(p.z[front], expected, atol=0.015)
            self.assertFalse(
                p.built.any()
            )  # The connected road renderer still owns the asphalt and paving.

    def test_rock_rim_meets_the_ground_and_water_runs_downhill(self):
        g = Ground()
        hole, rock, details, water = site.ravine(g)
        self.assertTrue(hole.is_valid)
        self.assertTrue(hole.contains(Point(site.xy(-120.89, -4.47))))
        for x, y in hole.exterior.coords:
            near = np.linalg.norm(rock[0][:, :2] - [x, y], axis=1) < 1.0e-6
            self.assertAlmostEqual(float(rock[0][near, 2].max()), float(g.z(x, y)[0]), places=3)
        self.assertTrue(all(hole.covers(Point(p)) for p in water[0][:, :2]))
        self.assertGreater(np.ptp(water[0][:, 2]), 18.0)
        self.assertTrue(details)
        self.assertGreater(len(water[1]), 100)

    def test_cutting_beside_the_waterfall_remains_sealed_after_road_grading(self):
        g = Ground()
        corners = np.asarray(
            [site.xy(-160.0, -30.0), site.xy(-85.0, -30.0), site.xy(-85.0, 50.0), site.xy(-160.0, 50.0)]
        )

        def lowered(q):
            return 218.0 + (q - site.xy(-121.0, 20.0)) @ (site.V * -0.49)

        vertices = np.column_stack([corners, lowered(corners)])
        terrain = vertices, np.array([[0, 1, 2], [0, 2, 3]])
        polygon, rock, _, _ = site.ravine(g, terrain)
        for x, y in polygon.exterior.coords:
            at = np.linalg.norm(rock[0][:, :2] - [x, y], axis=1) < 1.0e-6
            self.assertAlmostEqual(rock[0][at, 2].max(), float(lowered([x, y])), places=4)
            self.assertLess(rock[0][at, 2].min(), lowered([x, y]) - 8.0)

    def test_signs_and_roof_lamps_remain_separate_from_the_timber(self):
        report, model = compile_building(ROOT / "buildings" / "w939578294", write=False)
        self.assertEqual(report["status"], "ok", report.get("errors"))
        codes = {
            name: round(255 * surface_code(model, model.parts[name]))
            for name in (
                "eave_lights",
                "sign_red",
                "gallery_posts",
                "roof_tiles",
                "roof_ribs",
                "lift_glass",
                "lift_mullions",
            )
        }
        self.assertEqual(codes["sign_red"], 217)
        self.assertEqual(
            len({codes[k] for k in ("eave_lights", "gallery_posts", "roof_tiles", "roof_ribs")}), 4
        )
        self.assertNotEqual(codes["lift_glass"], codes["lift_mullions"])
        self.assertEqual(len(model.terrain_openings), 2)
        self.assertEqual(len(model.joints), 2)
