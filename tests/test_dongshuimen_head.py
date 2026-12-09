"""Keep the two levels of the bridgehead connected as terrain and building data evolve."""

import unittest

import numpy as np
from shapely import affinity
from shapely.geometry import Point, Polygon

from cityagent import bank_infill, dongshuimen_head as gate, theatre
from cityagent.compose import Ground
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph


class DongshuimenHeadTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ground = Ground()
        cls.network = RoadGraph(cls.ground, Bridges())
        cls.walks = gate.walks(cls.network)
        cls.joins = gate.entrances(cls.walks)

    def test_switchback_climbs_continuously_and_links_the_mapped_paths(self):
        ramp = self.walks[gate.RAMP]
        self.assertGreater(ramp.length, 300)
        self.assertGreater(ramp.z[-1] - ramp.z[0], 20)
        self.assertTrue(np.all(np.diff(ramp.z) >= 0))
        profiles = [p for p in self.network.profiles if p.way["id"] in gate.WALKS]
        shared = {}
        for p in profiles:
            for node, k in p.refs:
                walk = self.walks[p.way["id"]]
                shared.setdefault(node, []).append(walk.at(p.along[k])[0])
        joins = [entries for entries in shared.values() if len(entries) > 1]
        self.assertGreaterEqual(len(joins), 8)
        for entries in joins:
            for other in entries[1:]:
                np.testing.assert_allclose(entries[0], other, atol=0.025)

    def test_escalator_transfers_are_level_and_open_on_the_joining_side(self):
        flight = self.walks[gate.ESCALATOR]
        openings = self.joins[gate.ESCALATOR]
        self.assertEqual(len(openings), 2)
        self.assertGreater(flight.length, 60)
        for s, side in openings:
            self.assertLess(np.ptp(flight.at(s + np.array([-0.9, 0, 0.9]))[:, 2]), 0.01)
            for check, covered in ((side, False), (-side, True)):
                intervals = gate.railing_runs(flight.s, check, openings)
                self.assertEqual(any(flight.s[i][0] <= s <= flight.s[i][-1] for i in intervals), covered)

    def test_turns_leave_a_continuous_deck_between_uncrossed_rails(self):
        for key, walk in self.walks.items():
            left, right = walk.edges[-1], walk.edges[1]
            with self.subTest(way=key):
                self.assertTrue(Polygon(np.vstack([left, right[::-1]])).is_valid)
                for a, b, c, d in zip(left[:-1], left[1:], right[1:], right[:-1]):
                    self.assertTrue(Polygon([a, b, c, d]).is_valid)

    def test_entrance_apron_meets_the_back_of_the_sidewalk(self):
        street = next(p for p in self.network.profiles if p.way["id"] == 832123487)
        site = theatre.Site(self.ground)

        def terrain(q):
            return theatre.ground_height(self.ground, q)

        sidewalk, back = gate.bridgehead_pavement(site, street, terrain)
        well = gate.station(site, terrain, back)
        self.assertTrue(well.covers(Point(gate.survey()["station_xy"])))
        self.assertLess(well.intersection(sidewalk).area, 0.01)
        self.assertGreater(well.boundary.intersection(sidewalk.buffer(0.005)).length, 8.0)
        self.assertEqual([s["exit"] for s in site.signs if s.get("station")], ["8"])

    def test_corrected_building_edges_leave_the_steps_and_turns_clear(self):
        outlines = gate.survey()["outlines"]
        actual = {s["id"]: s for s in bank_infill.specs() if s["id"] in outlines}
        self.assertEqual(set(actual), {k for k, v in outlines.items() if v})
        for spec in actual.values():
            site = spec["site"]
            fp = site["footprint"]
            footprint = affinity.translate(Polygon(fp["outer"], fp["inners"]), *site["origin"])
            for walk in self.walks.values():
                self.assertGreater(footprint.distance(walk.line), walk.half)
