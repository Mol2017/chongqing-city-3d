"""Keep the pedestrian terraces visible and the traffic under the square underground."""

import unittest

import numpy as np
import shapely
from shapely.geometry import Point

from cityagent import peoples_square as square
from cityagent import theatre
from cityagent.compose import Ground
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph


class PeoplesSquareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.site = square.Layout()
        cls.ground = Ground()
        cls.site.grade(cls.ground)

    def test_paved_court_clears_the_terrain_at_the_edges_and_centre(self):
        court = self.site.shapes["square"]
        x, y, X, Y = court.bounds
        xx, yy = np.meshgrid(np.arange(x, X, 1.5), np.arange(y, Y, 1.5))
        samples = np.column_stack([xx.ravel(), yy.ravel()])
        samples = np.vstack(
            [
                samples[shapely.contains_xy(court, *samples.T)],
                shapely.get_coordinates(court.boundary.segmentize(1)),
            ]
        )
        z = theatre.ground_height(self.ground, self.site.world(samples))
        self.assertLess(z.max(), square.SQUARE - 0.12)
        gate = theatre.spec("renmin_pailou")["site"]
        self.assertTrue(court.contains(Point(self.site.local(gate["origin"]))))
        self.assertAlmostEqual(gate["ground_z"], square.SQUARE, places=3)

    def test_museum_stair_fans_meet_court_and_upper_landing(self):
        shapes = self.site.shapes
        self.assertAlmostEqual(
            theatre.spec("w230584222")["site"]["ground_z"], square.MUSEUM
        )
        for key in ("museum_north_steps", "museum_south_steps"):
            fan = shapes[key]
            self.assertGreater(
                fan.boundary.intersection(shapes["square"].boundary).length, 20
            )
            self.assertGreater(
                fan.boundary.intersection(shapes["museum_landing"].boundary).length, 20
            )
            y, west, east = square.fan_edges(fan)
            valid = east - west > 6
            xyz = np.stack([(east[valid] + west[valid]) * 0.5, y[valid]], axis=-1)
            stacked = theatre.ground_height(self.ground, self.site.world(xyz))
            self.assertLess(stacked.max(), (square.SQUARE + square.MUSEUM) / 2 - 0.05)

    def test_finished_tunnel_profiles_clear_the_whole_pedestrian_deck(self):
        graph = RoadGraph(self.ground, Bridges(), tunnel_cover=self.site.limit_tunnels)
        court = self.site.shapes["square"]
        covered = set()
        for road in graph.profiles:
            if road.way["id"] not in (59161369, 464522008, 176115054):
                continue
            for offset in (-0.5, 0, 0.5):
                uv = self.site.local(road.xy + offset * road.width * road.right)
                inside = shapely.contains_xy(court, *uv.T)
                if inside.any():
                    self.assertGreaterEqual(square.SQUARE - road.z[inside].max(), 5.09)
                self.assertTrue(
                    all(road.z[k] <= z + 0.002 for k, z in road.ceilings.items())
                )
            if road.ceilings:
                covered.add(road.way["id"])
        self.assertEqual(covered, {59161369, 464522008, 176115054})
