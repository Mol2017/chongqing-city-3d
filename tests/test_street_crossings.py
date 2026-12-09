"""Mapped pedestrian paths, divided roads and their approaching traffic share one grade."""

import unittest
from types import SimpleNamespace

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point

from cityagent import liziba, road_details, street_crossings
from cityagent.road_bridges import Bridges
from cityagent.road_graph import Profile, RoadGraph, frame, stations
from cityagent.road_traffic import Traffic, arrow_shape, lane_turns


class StreetCrossingTest(unittest.TestCase):
    def make_graph(self, unmarked=False):
        axis = np.arange(-80.0, 81.0, 20.0)
        x, y = np.meshgrid(axis, axis)
        ground = SimpleNamespace(
            gx=axis, gy=axis, Z=185 + 0.48 * y + 0.08 * x, level=130.0
        )
        # Two independent carriageways; crossing points and sidewalk ends are
        # deliberately staggered. The steep DEM must not become a wall between them.
        nodes = [
            (1, -65, -4),
            (2, 0, -4),
            (3, 65, -4),
            (4, 65, 4),
            (5, 6, 4),
            (6, -65, 4),
            (7, -10, -18),
            (8, 16, 18),
            (9, -45, -18),
            (10, 45, 18),
        ]
        street = {"highway": "secondary", "lanes": "2", "oneway": "yes"}
        crossing = {"highway": "footway", "footway": "crossing"}
        if unmarked:
            crossing["crossing:markings"] = "no"
        ways = [
            (101, street, [1, 2, 3]),
            (102, street, [4, 5, 6]),
            (103, crossing, [7, 2, 5, 8]),
            (104, {"highway": "footway", "footway": "sidewalk"}, [9, 7]),
            (105, {"highway": "footway", "footway": "sidewalk"}, [8, 10]),
        ]
        controls = [
            (n, {"highway": "crossing", "crossing": "traffic_signals"}) for n in (2, 5)
        ]
        return RoadGraph(
            ground,
            Bridges(),
            source={"nodes": nodes, "ways": ways, "controls": controls},
        )

    def test_skew_follows_two_kerbs_and_the_middle_of_a_divided_road(self):
        graph = self.make_graph()
        crossings = street_crossings.prepare(graph, STRtree([]))
        self.assertEqual(len(crossings), 2)
        for c in crossings:
            self.assertTrue(c.marked and c.mapped)
            self.assertGreater(np.ptp(c.edges), 4)
            self.assertEqual([r.side for r in c.landings], [1])
            walk, k = next((w, k) for w, k in graph.members[c.node] if not w.motor)
            for side in (-1, 1):
                xy = c.road.point(
                    c.station(side * c.road.width / 2), side * c.road.width / 2
                )
                self.assertLess(LineString(walk.xy).distance(Point(xy[:2])), 0.025)
            self.assertGreater(c.edges.min() - c.half - c.stop(1), 2.0)
            ramp = c.landings[0]
            ss, lip, _ = street_crossings.kerb(c.road, 1)
            self.assertAlmostEqual(np.interp(ramp.center, ss, lip), 0.022)
            self.assertAlmostEqual(
                np.interp(ramp.center + ramp.half + 0.9, ss, lip), 0.17
            )
            self.assertTrue(walk.apron_cuts)
        levels = []
        for c in crossings:
            path = LineString(c.road.xy)
            levels.append(c.road.point(path.project(Point(3, 0)))[2])
        self.assertLess(abs(levels[0] - levels[1]), 0.35)
        self.assertEqual(graph.stats["max_join_gap_m"], 0)

    def test_unmarked_path_stays_open_and_retains_its_traffic_signal(self):
        graph = self.make_graph(unmarked=True)
        t = Traffic()
        t.configure(graph, STRtree([]))
        for p in graph.profiles:
            if p.motor:
                t.add(p, graph)
        for c in t.crosswalks:
            bits = road_details.Batch()
            street_crossings.paint(bits, c)
            self.assertEqual(bits.parts(), [])
        t.crossings(STRtree([]))
        self.assertEqual(len(t.signals), 2)
        self.assertEqual(len(set(h["phase"] for h in t.signals)), 1)
        self.assertEqual(t.stats["unmarked_crossings"], 2)
        self.assertEqual(t.stats["warning_diamonds"], 0)
        self.assertTrue(all(lane["gates"] for lane in t.lanes()))

    def test_paint_follows_a_convex_crest_in_both_directions(self):
        xy = np.array([[-12.0, 0], [-1, 0], [0, 0], [1, 0], [12, 0]])
        z = np.array([181.4, 182.0, 182.22, 182.0, 181.6])
        ss = stations(xy)
        road = Profile(
            {"oneway": False}, xy, z, frame(xy), ss, 7.0, [], np.zeros(len(xy), bool)
        )
        c = street_crossings.Crossing(
            1, road, 12.0, np.array([11.0, 12.0, 13.0]), 1.8, True, False, True
        )
        parts = road_details.Batch()
        street_crossings.paint(parts, c)
        mesh, _, _ = parts.parts()[0]
        v = np.asarray(mesh.vertices)
        for tri in v[mesh.faces]:
            middle = tri.mean(axis=0)
            self.assertAlmostEqual(
                middle[2] - np.interp(middle[0], xy[:, 0], z), 0.071, places=6
            )
        self.assertTrue(np.any(np.isclose(v[:, 0], 0)))

    def test_crossing_light_shares_the_post_and_respects_existing_lights_and_clearance(
        self,
    ):
        graph = self.make_graph()
        traffic = Traffic()
        traffic.configure(graph, STRtree([]))
        c = traffic.crosswalks[0]
        base = c.road.point(c.center - 5, c.road.width / 2 + 0.8)
        batch = road_details.Batch()
        posts = [(c, 1, base, 2.85, batch)]
        lamps = []
        self.assertEqual(
            traffic.light_crossings(posts, lamps, lambda xy, r: base[2] + 3), 0
        )
        self.assertEqual(traffic.light_crossings(posts, lamps, None), 1)
        self.assertEqual(traffic.light_crossings(posts, lamps, None), 0)
        self.assertEqual(len(lamps), 1)
        self.assertGreater(lamps[0][2], base[2] + 5)
        self.assertLess(np.linalg.norm(np.asarray(lamps[0][:2]) - base[:2]), 2.1)
        self.assertTrue(batch.parts())

    def test_western_one_way_dividers_are_white_and_have_metric_dash_lengths(self):
        xy = np.array([[0.0, 0.0], [8.0, 0.0], [23.0, 0.0], [31.0, 0.0]])
        normal = -frame(xy)
        z = np.zeros(len(xy))
        for lanes in (0, 1, 3):
            batch = road_details.Batch()
            liziba.paint_road(batch, xy, normal, z, z, 5.0, stations(xy), False, lanes)
            colors = {color for _, color, _ in batch.parts()}
            self.assertEqual((0.81, 0.65, 0.35) in colors, lanes == 0)
            self.assertEqual((0.86, 0.85, 0.79) in colors, lanes > 1)
            if lanes == 3:
                mesh, _, _ = next(
                    part for part in batch.parts() if part[1] == (0.86, 0.85, 0.79)
                )
                used = mesh.vertices[np.unique(mesh.faces)]
                self.assertTrue(np.any(np.isclose(used[:, 0], 3.5)))
                self.assertTrue(np.any(np.isclose(used[:, 0], 10.5)))

    def test_lane_order_and_handedness_for_combined_and_opposing_turns(self):
        one = {"oneway": True, "tags": {"turn:lanes": "left;through|through|right"}}
        self.assertEqual(
            lane_turns(one, 3), {0: ("left", "through"), 1: ("through",), 2: ("right",)}
        )
        two = {"oneway": False, "tags": {"turn:lanes:backward": "left|right"}}
        self.assertEqual(lane_turns(two, 4), {1: ("left",), 0: ("right",)})
        self.assertFalse(lane_turns(one, 2))
        left, _ = arrow_shape(("left",))
        right, _ = arrow_shape(("right",))
        self.assertGreater(max(right[:, 1]), 1.3)
        self.assertLess(min(left[:, 1]), -1.3)
        combo, _ = arrow_shape(("left", "through"))
        self.assertGreater(max(combo[:, 0]), 2.5)
        self.assertLess(min(combo[:, 1]), -1.3)
