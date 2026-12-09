"""Grade continuity, headroom and visibility at the four pedestrian approaches."""

import json
import unittest

import numpy as np
import shapely
from shapely.geometry import Point
from shapely.strtree import STRtree

from cityagent import jiefangbei, sdk, theatre
from cityagent.compile import compile_building
from cityagent.compose import Ground
from cityagent.ground import DATA, ROOT
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph
from cityagent.skills.district import recipe_district
from cityagent.stamp import recipe_seed


class JiefangbeiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Ground()
        ways = json.loads((DATA / "district.json").read_text())["ways"]
        cls.square = jiefangbei.Layout(cls.g, ways)
        cls.square.grade(cls.g)
        cls.graph = RoadGraph(cls.g, Bridges(), tunnel_cover=cls.square.limit_tunnels)
        parcels = [
            theatre.footprint(theatre.spec(k))
            for k in [jiefangbei.MONUMENT, *jiefangbei.SHOPS]
        ]
        cls.square.fit(cls.graph, STRtree(parcels))

    def test_steps_and_street_mouths_share_a_walkable_surface(self):
        square = self.square
        base = theatre.spec(jiefangbei.MONUMENT)["site"]["ground_z"]
        for line in square.paths.values():
            self.assertTrue(square.domain.covers(Point(line.coords[0])))
        angle = np.linspace(0, 2 * np.pi, 72)
        ring = square.origin + 12 * np.column_stack([np.cos(angle), np.sin(angle)])
        self.assertTrue(np.allclose(base - square.height(ring), 0.025))
        self.assertGreater(
            (square.height(ring) - theatre.ground_height(self.g, ring)).min(), 0.1
        )
        self.assertTrue(square.domain.covers(square.footprint))
        self.assertEqual(
            {p.way["id"] for *_, p in square.joins},
            jiefangbei.WALKS - {jiefangbei.SQUARE},
        )
        for tip, axis, station, sense, p in square.joins:
            offsets = np.linspace(-p.width / 2, p.width / 2, 7)
            cross_section = tip + np.outer(offsets, [-axis[1], axis[0]])
            delta = square.height(cross_section) - np.interp(station, p.along, p.z)
            self.assertLess(abs(delta).max(), 0.055)

    def test_underground_service_roads_keep_clearance_under_plaza(self):
        covered = set()
        for p in self.graph.profiles:
            if p.way["id"] not in {1206032653, 1206032656}:
                continue
            for side in (-0.5, 0, 0.5):
                xy = p.xy + p.width * side * p.right
                inside = shapely.intersects_xy(self.square.domain, *xy.T)
                if np.any(inside):
                    covered.add(p.way["id"])
                    self.assertGreaterEqual(
                        (self.square.height(xy[inside]) - p.z[inside]).min(), 5.09
                    )
        self.assertEqual(covered, {1206032653, 1206032656})

    def test_five_posters_fit_their_modelled_frames_and_texture_files_exist(self):
        layout = jiefangbei.Layout(
            Ground(), json.loads((DATA / "district.json").read_text())["ways"]
        )
        report, mall = compile_building(ROOT / "buildings" / "w412612144", write=False)
        self.assertEqual(report["status"], "ok", report["errors"])
        signs = [(mall, ["screen_square", "screen_minzu"])]
        for key in jiefangbei.SHOPS:
            b = sdk.Building(theatre.spec(key))
            recipe_district(b, recipe_seed(key), "mall_podium")
            jiefangbei.dress_frontage(b, layout)
            self.assertLess(b.triangle_count(), 6000)
            signs.append((b, ["retail_screen"]))
        for building, names in signs:
            self.assertEqual(len(names), len(building.displays))
            for name, display in zip(names, building.displays, strict=True):
                vertices = building.parts[name].mesh.vertices
                at, normal = np.asarray(display["at"]), np.asarray(display["normal"])
                self.assertTrue(
                    (ROOT / "viewer" / f"jiefangbei-{display['art']}.jpg").is_file()
                )
                offset = (at[:2] - vertices[:, :2]) @ normal
                self.assertTrue(np.all((offset > 0.015) & (offset < 0.08)))
                self.assertAlmostEqual(
                    display["height"], np.ptp(vertices[:, 2]), places=2
                )
                self.assertAlmostEqual(
                    display["width"],
                    np.ptp(vertices[:, :2] @ [-normal[1], normal[0]]),
                    places=2,
                )
