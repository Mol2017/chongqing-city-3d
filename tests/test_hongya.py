"""Hongyadong's two street levels, galleries and inhabited cliff."""

import json
import unittest
from unittest.mock import Mock

import numpy as np
import trimesh
from shapely.geometry import Point

from cityagent.compile import compile_building
from cityagent.compose import Ground
from cityagent.ground import ROOT
from cityagent.lighting import surface_code
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph
from cityagent.skills import hongya_frontage as site


class HongyaTest(unittest.TestCase):
    def test_upper_street_and_sidewalk_reach_the_roof_above_jiabin(self):
        nodes, ways = [], []
        for way, v, kind in [
            (59146722, -45, "secondary"),
            (1416968847, -35, "footway"),
            (672167672, 45, "primary"),
        ]:
            indices = []
            for u in (-105, -45, 0, 45, 105):
                i = len(nodes) + 1
                nodes.append((i, *site.xy(u, v)))
                indices.append(i)
            ways.append((way, {"highway": kind}, indices))
        graph = RoadGraph(Ground(), Bridges(), source={"nodes": nodes, "ways": ways, "controls": []})
        centre = {}
        for profile in graph.profiles:
            way = profile.way["id"]
            u = (profile.xy - site.ORIGIN) @ site.U
            middle = abs(u) < 90
            self.assertTrue(middle.any())
            expected = site.street_height(u[middle]) if way == 672167672 else site.upper_street(u[middle])
            if way == 1416968847:
                expected += 0.16
            np.testing.assert_allclose(profile.z[middle], site.LANDMARK_DATUM + expected, atol=0.025)
            centre[way] = np.interp(0, u, profile.z)
        self.assertGreater(centre[59146722] - centre[672167672], 40)
        self.assertLess(centre[1416968847] - centre[59146722], 0.19)
        landmark = ROOT / "buildings/w939578294"
        info = json.loads((landmark / "spec.json").read_text())["site"]
        terrace = trimesh.load_mesh(landmark / "meshes/terrace_paving.obj")
        world = terrace.vertices + np.r_[info["origin"], info["ground_z"]]
        uv = (world[:, :2] - site.ORIGIN) @ np.column_stack([site.U, site.V])
        seam = (abs(uv[:, 1] + 28) < 0.06) & (abs(uv[:, 0]) < 90)
        delta = world[seam, 2] - (site.LANDMARK_DATUM + site.upper_street(uv[seam, 0]))
        top = delta > 0
        self.assertGreater(np.ptp(uv[seam, 0][top]), 130)
        # The apron meets the slab at +0.32 and the sidewalk at its own +0.16 kerb.
        np.testing.assert_allclose(delta[top], 0.32, atol=0.025)

    def test_gallery_post_shoes_bear_on_the_exported_sandstone(self):
        viewer = ROOT / "viewer"
        scene = json.loads((viewer / "scene.json").read_text())
        cliff = scene["hongyaRavine"]["hillside"]

        def attribute(key, dtype):
            chunk, offset, count = cliff[key]
            return np.memmap(
                viewer / f"scene-{chunk}.bin", mode="r", offset=offset, dtype=dtype, shape=(count,)
            )

        vertices = cliff["lo"] + attribute("pos", "<u2").reshape(-1, 3) * (np.asarray(cliff["span"]) / 65535)
        faces = attribute("idx", "<u4" if cliff["i32"] else "<u2").reshape(-1, 3)
        # Missing hillside triangles should fail here even if the old DEM is higher.
        missing = Mock()
        missing.z.side_effect = lambda x, y: np.full(np.shape(x), np.nan)
        extent = np.r_[vertices[:, :2].min(axis=0), vertices[:, :2].max(axis=0)]
        surface = site.graded_rim(missing, (vertices, faces), extent)
        self.assertGreater(surface(site.xy(0, -25))[0] - surface(site.xy(0, 12))[0], 28)

        origin = next(b["o"] for b in scene["buildings"] if b["id"] == "w939578294")
        stone = trimesh.load_mesh(ROOT / "buildings/w939578294/meshes/base_stone.obj")
        checked = 0
        for part in stone.split(only_watertight=False, repair=False):
            world = part.vertices + origin
            local = (world[:, :2] - site.ORIGIN) @ np.column_stack([site.U, site.V])
            if np.allclose(np.ptp(local, axis=0), [0.97, 0.93], atol=0.02):
                rock = surface(world[:, :2].mean(axis=0))[0]
                self.assertLess(world[:, 2].min(), rock, f"unsupported stone shoe at {local.mean(axis=0)}")
                checked += 1
        self.assertGreater(checked, 70)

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
            self.assertFalse(p.built.any())  # The connected road renderer still owns the asphalt and paving.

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

    def test_dicui_water_reaches_the_basin_below_the_paved_court(self):
        metadata = {}
        _, _, _, water = site.ravine(Ground(), metadata=metadata)
        square = metadata["square"]
        self.assertGreater(square["area"], 140)
        self.assertGreater(square["upperLanding"] - square["floor"], 8)
        self.assertGreater(square["floor"] - square["pool"], 0.3)
        self.assertGreaterEqual(np.count_nonzero(np.isclose(water[0][:, 2], square["pool"])), 8)
        self.assertGreaterEqual(np.count_nonzero(np.isclose(water[0][:, 2], square["pool"] + 0.035)), 20)
        # Coarse spans formerly cut behind the convex rock halfway down the waterfall.
        z = water[0][water[1], 2]
        mid_fall = (z.mean(axis=1) > square["floor"] + 4) & (z.mean(axis=1) < square["upperLanding"])
        self.assertTrue(mid_fall.any())
        self.assertLess(np.ptp(z[mid_fall], axis=1).max(), 7.0)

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
                "terrace_paving",
                "sign_red",
                "gallery_posts",
                "roof_tiles",
                "roof_ribs",
                "lift_glass",
                "lift_mullions",
            )
        }
        self.assertEqual(codes["sign_red"], 217)
        self.assertEqual(codes["terrace_paving"], 205)
        self.assertEqual(
            len({codes[k] for k in ("eave_lights", "gallery_posts", "roof_tiles", "roof_ribs")}), 4
        )
        self.assertNotEqual(codes["lift_glass"], codes["lift_mullions"])
        self.assertEqual(len(model.terrain_openings), 2)
        self.assertEqual(len(model.joints), 2)
