"""Regression checks for the former missing road segments, stacked crossings and tunnel mouths."""

import unittest
from types import SimpleNamespace

import numpy as np

from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph
from cityagent.road_traffic import join_lanes, simplify_lane


class RoadConnectionsTest(unittest.TestCase):
    def graph(self, nodes, ways, bridges=None):
        axis = np.arange(-100.0, 121.0, 20.0)
        x, y = np.meshgrid(axis, axis)
        ground = SimpleNamespace(
            gx=axis, gy=axis, Z=180.0 + 0.08 * x + 0.09 * y, level=140.0
        )
        source = {"nodes": nodes, "ways": ways, "controls": []}
        return RoadGraph(ground, bridges or Bridges(), source=source)

    def test_interior_junction_and_two_metre_link_share_the_rendered_grade(self):
        graph = self.graph(
            [(1, -80, 0), (2, 0, 0), (3, 80, 0), (4, 0, 2), (5, 50, 45)],
            [
                (11, {"highway": "primary", "lanes": "4"}, [1, 2, 3]),
                (12, {"highway": "service"}, [2, 4]),
                (13, {"highway": "residential"}, [4, 5]),
            ],
        )
        self.assertEqual(graph.stats["short_links"], 1)
        self.assertEqual(graph.stats["intersections"], 1)
        self.assertEqual(graph.stats["max_join_gap_m"], 0.0)
        for node in (2, 4):
            ends = [np.r_[p.xy[k], p.z[k]] for p, k in graph.members[node]]
            np.testing.assert_allclose(ends[0], ends[1], atol=1e-7)

    def test_overpass_at_coincident_coordinates_has_independent_connected_levels(self):
        graph = self.graph(
            [(1, -85, 0), (2, 0, 0), (3, 85, 0), (4, 0, -75), (5, 0, 0), (6, 0, 75)],
            [
                (11, {"highway": "primary", "bridge": "yes", "layer": "1"}, [1, 2, 3]),
                (12, {"highway": "secondary"}, [4, 5, 6]),
            ],
        )
        self.assertEqual(graph.stats["graded_crossings"], 1)
        self.assertFalse(graph.junctions)
        hi, i = graph.members[2][0]
        lo, j = graph.members[5][0]
        self.assertGreater(hi.z[i] - lo.z[j], 4.65)

    def test_street_under_fixed_bridge_keeps_clearance_through_nearby_junction(self):
        class FixedDeck:
            def fit(self, p):
                if p.way["id"] == 11:
                    p.z[:] = 182.0
                    p.built[:] = True

        graph = self.graph(
            [(1, -75, 0), (2, 75, 0), (3, 0, -80), (4, 0, 3), (5, 0, 86), (6, 54, 20)],
            [
                (11, {"highway": "trunk", "bridge": "yes", "layer": "2"}, [1, 2]),
                (12, {"highway": "primary"}, [3, 4, 5]),
                (13, {"highway": "residential"}, [4, 6]),
            ],
            FixedDeck(),
        )
        high, low, _ = graph.profiles
        np.testing.assert_allclose(high.z, 182.0)
        self.assertGreaterEqual(182.0 - np.interp(80.0, low.along, low.z), 4.899)
        self.assertLess(max(abs(np.diff(low.z)) / np.diff(low.along)), 0.126)
        self.assertEqual(graph.stats["max_join_gap_m"], 0.0)

    def test_pedestrian_ramp_stays_below_road_deck_even_when_parallel(self):
        class StackedWalk:
            def fit(self, p):
                if p.way["id"] == 11:
                    p.z[:] = 185.0
                    p.built[:] = True
                else:
                    p.ceilings.update({i: 181.4 for i in range(len(p.z))})

        net = self.graph(
            [(1, -75, 0), (2, 75, 0), (3, -75, 1), (4, 75, 1)],
            [
                (11, {"highway": "primary", "bridge": "yes", "layer": "4"}, [1, 2]),
                (12, {"highway": "footway", "bridge": "yes", "layer": "3"}, [3, 4]),
            ],
            StackedWalk(),
        )
        self.assertLessEqual(net.profiles[1].z.max(), 181.40001)
        np.testing.assert_allclose(net.profiles[0].z, 185.0)

    def test_tunnel_portals_only_at_surface_transitions_and_boundary_is_open(self):
        graph = self.graph(
            [(1, -130, 0), (2, -50, 0), (3, 0, 0), (4, 55, 0), (5, 160, 0)],
            [
                (11, {"highway": "primary"}, [1, 2]),
                (12, {"highway": "primary", "tunnel": "yes"}, [2, 3]),
                (13, {"highway": "primary", "tunnel": "yes"}, [3, 4]),
                (14, {"highway": "primary"}, [4, 5]),
            ],
        )
        self.assertEqual({n for n, p, k in graph.portals}, {2, 4})
        self.assertEqual(graph.stats["boundary_exits"], 2)
        self.assertEqual(len(graph.terminals), 0)
        for n in (2, 3, 4):
            self.assertLess(np.ptp([p.z[k] for p, k in graph.members[n]]), 1e-7)

    def test_straight_lane_drop_merges_forward_at_the_approach_grade(self):
        approach = np.array([[-20.0, 0.0, 178.0], [0.0, 0.0, 180.0]])
        exit_lane = np.array([[0.0, 2.0, 180.0], [20.0, 2.0, 182.0]])
        lane = simplify_lane(join_lanes([approach, exit_lane]))
        np.testing.assert_allclose(lane[[0, -1]], [approach[0], exit_lane[-1]])
        self.assertTrue(np.all(np.diff(lane[:, 0]) > 0.0))
        self.assertLess(max(abs(np.diff(lane[:, 1]) / np.diff(lane[:, 0]))), 0.5)
        np.testing.assert_allclose(lane[:, 2], 180.0 + 0.1 * lane[:, 0])


if __name__ == "__main__":
    unittest.main()
