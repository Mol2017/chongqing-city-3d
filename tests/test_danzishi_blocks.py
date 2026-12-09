"""The infill should follow its mapped parcels, with different roofs for homes and production halls."""

import json
import unittest

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from cityagent import bank_infill, quarters, road_graph, sdk
from cityagent.compile import connectivity, validate
from cityagent.compose import Ground
from cityagent.ground import DATA
from cityagent.skills.river_quarters import build_frontage
from cityagent.stamp import recipe_seed
from cityagent.theatre import ground_height


class DanzishiBlocksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        extract = json.loads((DATA / "danzishi_blocks.json").read_text())
        cls.area = Polygon(extract["ground_boundary"])
        cls.open_ground = extract["protected_ground"]
        ids = {row["id"] for row in extract["buildings"]}
        cls.specs = {s["id"]: s for s in bank_infill.specs() if s["id"] in ids}
        if len(cls.specs) != len(extract["buildings"]):
            raise ValueError("Missing or duplicate building in the Danzishi extract")

    def test_buildings_bear_on_terrain_and_leave_streets_clear(self):
        ground = Ground()
        polygons = []
        for spec in self.specs.values():
            site = spec["site"]
            rings = site["footprint"]
            p = affinity.translate(Polygon(rings["outer"], rings["inners"]), *site["origin"])
            with self.subTest(building=spec["id"]):
                self.assertTrue(p.is_valid and self.area.covers(p.centroid))
                boundary = np.asarray(p.segmentize(2.5).exterior.coords)
                floor = site["ground_z"] - site["footing_depth"]
                self.assertLessEqual(floor, ground_height(ground, boundary).min() + 0.02)
            polygons.append(p)

        built = unary_union(polygons)
        self.assertAlmostEqual(built.area, sum(p.area for p in polygons), places=3)
        ways = json.loads((DATA / "district.json").read_text())["ways"]
        for way in ways:
            if way["kind"] != "road" or way.get("tunnel") or len(way["pts"]) < 2:
                continue
            line = LineString(way["pts"])
            if not line.intersects(self.area):
                continue
            with self.subTest(road=way["id"]):
                width = road_graph.WIDTH.get(way["class"], 3.5)
                self.assertTrue(built.disjoint(line.buffer(width / 2, cap_style="flat")))
        for site in self.open_ground:
            with self.subTest(open_ground=site["name"]):
                self.assertTrue(built.disjoint(Polygon(site["outer"])))

    def test_estate_tower_and_production_hall_use_different_building_programs(self):
        for bid, quarter, archetype, part in (
            ("cbmf-1975809", "富力现代广场", "residential_tower", "main_balconies_belts"),
            ("cbmf-1973756", "重庆卷烟厂", "industrial", "clerestories"),
        ):
            spec = self.specs[bid]
            style, locality = quarters.frontage(spec, spec["archetype"])
            self.assertEqual((locality, spec["archetype"]), (quarter, archetype))
            model = sdk.Building(spec)
            build_frontage(model, recipe_seed(bid), style)
            validate(model)
            connectivity(model)
            self.assertIn(part, model.parts)
            self.assertLessEqual(model.triangle_count(), 6000)
            if style == "factory_hall":
                self.assertIn("loading_doors", model.parts)
                self.assertEqual(model.parts["closed_bays"].semantic, "structure")
                for xy in model.parts["roof_lights"].mesh.vertices[:, :2]:
                    self.assertTrue(model.footprint.covers(Point(xy)))
