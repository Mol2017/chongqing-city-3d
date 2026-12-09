"""Check physical connections where the balcony, two streets and two bridge decks stack."""

import unittest
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point

from cityagent import theatre
from cityagent.compile import compile_building
from cityagent.compose import Ground, weld
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph
from cityagent.skills import qiansimen_landing as landing


class QiansimenLandingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = theatre.spec("qiansimen_bridge")
        report, cls.model = compile_building(
            Path(__file__).resolve().parents[1] / "buildings/qiansimen_bridge", write=False
        )
        assert report["status"] == "ok", report
        registry = Bridges()
        registry.add(cls.model, spec)
        cls.crossing = registry.items[0]
        cls.ground = Ground()
        cls.net = RoadGraph(cls.ground, registry)
        cls.layout = landing.Layout(cls.net)
        cls.profiles = {p.way["id"]: p for p in cls.net.profiles}
        cls.origin = np.r_[spec["site"]["origin"], spec["site"]["ground_z"]]

    def test_treads_start_on_bridge_and_end_on_upper_pavement(self):
        l = self.layout
        for s, u in [(1.65, 11.69), (0.08, -10.15 - landing.apron_width(0))]:
            foot = landing.point(s, u, l.walk_z(s))
            self.assertLess(self.crossing.walk.outline.distance(Point(foot[:2])), 0.04)
            self.assertAlmostEqual(foot[2], self.crossing.walk.height(foot[:2]), places=2)
        # The lower run crosses the outside rail here. The return to the rail at 3.30 m is intact.
        mesh = self.model.parts["railings"].mesh
        su = landing.local(np.asarray(mesh.triangles)[:, :, :2] + self.origin[:2])
        covers = lambda s: (su[:, :, 0].min(1) < s) & (su[:, :, 0].max(1) > s) & (su[:, :, 1].min(1) > 11.5)
        self.assertFalse(covers(1.65).any())
        self.assertTrue(covers(4.4).any())
        street = self.profiles[landing.UPPER_WALK]
        a, b = landing.upper_indices(street)
        retained = landing.original_pavement(street)
        self.assertTrue(retained[a - 1] and retained[b])
        self.assertFalse(retained[a:b].any())
        for end, (_, z) in zip(l.limits, l.ends):
            self.assertAlmostEqual(l.pavement(end)[2], z, places=5)

    def test_spill_lane_and_named_carriageways_stay_on_asphalt(self):
        slip = self.profiles[landing.ENTRY_RAMP]
        main = self.profiles[804790928]
        for p in (slip, main):
            s, _ = landing.local(p.xy).T
            run = (s > 1) & (s < 52)
            self.assertTrue(run.any() and p.built[run].all())
            actual = [self.crossing.upper.height(q) for q in p.xy[run]]
            np.testing.assert_allclose(p.z[run], actual, atol=0.12)
        offsets = []
        for p in (slip, main):
            s, u = landing.local(p.xy).T
            offsets.append(u[np.argmin(abs(s - 8))])
        self.assertGreater(abs(offsets[0] - offsets[1]), 5.0)
        grade = np.diff(self.layout.deck) / np.diff(self.layout.stations)
        self.assertLess(np.max(abs(grade)), 0.035)

    def test_supports_clear_traffic_and_lower_deck_has_an_open_bore(self):
        l = self.layout
        nearby = [
            p for p in self.net.profiles if p.motor and np.linalg.norm(p.xy - landing.ORIGIN, axis=1).min() < 90
        ]
        for u in landing.BALCONY_SUPPORTS:
            c = Point(landing.point(l.back(u) + 2.55, u, 0)[:2])
            self.assertGreater(min(LineString(p.xy).distance(c) - p.width / 2 for p in nearby), 0.8)
        tri = np.asarray(self.model.parts["abutments"].mesh.triangles) + self.origin
        # The train envelope on both tracks must pass between the piers and below the lintel.
        su = landing.local(tri[:, :, :2])
        for centre in (-2.5, 2.5):
            block = (su[:, :, 0].min(1) < 5) & (su[:, :, 0].max(1) > 0)
            block &= (su[:, :, 1].min(1) < centre + 1.6) & (su[:, :, 1].max(1) > centre - 1.6)
            block &= (tri[:, :, 2].min(1) < l.walk_z(2) - 7.7) & (tri[:, :, 2].max(1) > l.walk_z(2) - 12.2)
            self.assertFalse(block.any())

    def test_three_replaced_mouths_share_the_recessed_abutment(self):
        removed = [p.way["id"] for _, p, k in self.net.portals if landing.replaces_portal(p.way["id"], p.xy[k])]
        self.assertCountEqual(removed, [804790931, 1499800767, 672164472])
        # The entry ramp has an independent, inland portal on its far end.
        self.assertFalse(landing.replaces_portal(672164472, self.profiles[672164472].xy[0]))
        for s in (-22.6, -16.0, -11.3):
            inbound, outbound = [landing.bore_section(g, s) for g in self.layout.bores]
            self.assertLess(inbound[1], outbound[0])
            for a, b, z in (inbound, outbound):
                self.assertGreater(b - a, 7.0)
                self.assertLess(abs(a) + abs(b), 40.0)
                self.assertGreater(self.layout.upper((a + b) * 0.5) - z, 5.1)

    def test_published_dimensions_and_worksite_stage(self):
        parts, glass, cuts, stats, signs, fixtures = landing.build(self.ground, None, self.net)
        self.assertAlmostEqual(stats["balcony_m2"], 480, delta=4)
        self.assertEqual((stats["west_flight_run_m"], stats["transfer_m2"]), (12, 30))
        self.assertEqual(
            (stats["worksite_levels"], stats["worksite_columns"], stats["installed_trusses"]), (6, 12, 4)
        )
        self.assertAlmostEqual(stats["worksite_rise_m"], 40, delta=3)
        self.assertTrue(cuts.covers(Point(landing.point(29, -29, 0)[:2])))
        self.assertTrue(cuts.covers(Point(landing.point(7, 0, 0)[:2])))
        self.assertFalse(cuts.covers(Point(landing.point(29, 30, 0)[:2])))
        vertices, faces, _, glow = weld(parts)
        self.assertTrue(np.isfinite(vertices).all() and np.isfinite(glow).all())
        self.assertLess(faces.max(), len(vertices))
        self.assertGreater(np.count_nonzero(glow > 0.75), 50)
        self.assertTrue(any(p[3] < 0 for p in fixtures) and any(p[3] > 0 for p in fixtures))
        self.assertEqual([s["name"] for s in signs], ["千厮门隧道"] * 2)
        self.assertEqual(len(glass[0][0].faces), 2 * stats["acoustic_bays"])
