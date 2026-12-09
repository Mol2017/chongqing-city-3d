import json
import unittest

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import Polygon

from cityagent import bank_infill, jiangbei, road_details
from cityagent.compile import compile_building
from cityagent.ground import ROOT


class JiangbeiBlocks(unittest.TestCase):
    def test_measured_buildings_leave_the_plaza_and_tower_parcel_clear(self):
        extract = jiangbei.survey()
        boundary = Polygon(extract["boundary"])
        rows = extract["buildings"]
        ids = {r["id"] for r in rows}
        imported = [s["id"] for s in bank_infill.specs()]
        self.assertEqual(len(rows), len(ids))
        self.assertEqual(sum(i in ids for i in imported), len(ids))
        self.assertTrue(set(extract["replaced_cbmf"]).isdisjoint(imported))
        polygons = []
        for row in rows:
            fp = row["footprint"]
            poly = affinity.translate(Polygon(fp["outer"], fp["inners"]), *row["origin"])
            self.assertTrue(poly.is_valid and boundary.covers(poly.centroid))
            polygons.append(poly)
        built = shapely.union_all(polygons)
        self.assertAlmostEqual(built.area, sum(p.area for p in polygons), places=3)
        self.assertLess(built.intersection(jiangbei.park_outlines()).area, .02)
        report, towers = compile_building(ROOT / "buildings/jiangbeizui_financial_city_3", write=False)
        self.assertEqual(report["status"], "ok")
        self.assertEqual(max(z.top for z in towers.zones.values()), 188)
        self.assertLess(built.intersection(affinity.translate(towers.footprint, *towers.spec["site"]["origin"])).area, .02)

    def test_theatre_infill_keeps_footprint_and_height_provenance_separate(self):
        extract = json.loads((ROOT / "data/jiangbei_theatre_buildings.json").read_text())
        rows = {r["id"]: r for r in extract["buildings"]}
        imported = {s["id"]: s for s in bank_infill.specs()}
        self.assertTrue(set(extract["replaced_cbmf"]).isdisjoint(imported))
        for bid, row in rows.items():
            spec = imported[bid]
            if row.get("outline_source") == "east_asia":
                self.assertEqual(spec["outline_source"], "east_asia")
                expected = "cbmf" if row.get("height_match") else "estimated"
                self.assertEqual(spec["massing"][0]["height_source"], expected)
        buildings = [affinity.translate(Polygon(r["footprint"]["outer"], r["footprint"]["inners"]), *r["origin"])
                     for r in rows.values()]
        grounds = json.loads((ROOT / "data/theatre_grounds.json").read_text())["features"]
        open_areas = shapely.union_all([Polygon(r["outer"], r.get("inners", [])) for r in grounds.values()])
        footprint = shapely.union_all(buildings)
        self.assertTrue(footprint.disjoint(open_areas))
        self.assertAlmostEqual(footprint.area, sum(p.area for p in buildings), places=3)

    def test_sidewalks_yield_to_driveways_paths_and_buildings(self):
        left = road_details.xyz(np.c_[np.arange(5), np.zeros(5)], 0)
        right = left + [0, 2, 0]
        own = shapely.box(-1, -.1, 5, .1)
        entrance = shapely.box(1.1, -1, 1.9, 1)
        building = shapely.STRtree([shapely.box(3.1, 1.8, 3.9, 3)])
        rights = shapely.STRtree([own, entrance]), np.array([12, 34])
        self.assertEqual(jiangbei.clear_paving(left, right, 12, rights, building).tolist(),
                         [True, False, True, False])
