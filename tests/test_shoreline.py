"""Regressions for grid-shaped waterlines and gaps around fixed embankments."""

import json
import unittest

import numpy as np
import shapely
from scipy.spatial import cKDTree

from cityagent import chaotianmen, harbour
from cityagent.compose import Ground, terrain_mesh
from cityagent.ground import DATA
from cityagent.shoreline import Banks


def turns(points):
    segments = np.diff(points, axis=0)
    a, b = segments[:-1], segments[1:]
    cross = a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]
    return np.abs(np.arctan2(cross, (a * b).sum(axis=1)))


class ShorelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Ground()
        cls.district = json.loads((DATA / "district.json").read_text())
        cls.banks = Banks(cls.g, cls.district)

    def test_short_bends_are_softer_on_each_mainland_bank(self):
        curve = self.banks.curve
        for bank, p, _, good in self.banks.rows:
            delta = curve.offset(p)
            if bank == "江心洲":
                np.testing.assert_array_equal(delta, 0.)
                continue
            with self.subTest(bank=bank):
                shift = np.linalg.norm(delta, axis=1)
                self.assertLessEqual(shift.max(), 3.)
                sample = good[:-2] & good[1:-1] & good[2:] & (shift[1:-1] > .03)
                self.assertGreater(sample.sum(), 500)
                old = np.quantile(turns(p)[sample], .9)
                self.assertLess(np.quantile(turns(p + delta)[sample], .9), old * .90)

    def test_quays_bridge_footprints_and_crop_edges_stay_registered(self):
        b, g = self.banks, self.g
        quay = b.xy[shapely.intersects_xy(b.protected, *b.xy.T)]
        self.assertGreater(len(quay), 100)
        bridge_edges = [shapely.get_coordinates(shapely.LineString(w["pts"]).segmentize(4))
                        for w in self.district["ways"] if w["kind"] == "bridge_area"]
        edge = np.column_stack([g.gx, np.full(len(g.gx), g.gy[-1])])
        np.testing.assert_array_equal(b.curve.offset(np.vstack([quay, edge, *bridge_edges])), 0.)

    def test_berthed_hulls_stand_clear_of_their_pontoon(self):
        shore, normal, stations = chaotianmen.shore_samples(self.g, self.district)
        _, boats = harbour.plan(shore, normal, stations, self.district, self.g.level)
        self.assertEqual(len(boats), 3)
        for berth in boats.values():
            hull = harbour.build(berth).parts["displacement_hull"].mesh
            origin = np.asarray(berth.spec["site"]["origin"])
            ring = shapely.MultiPoint(hull.vertices[:, :2] + origin).convex_hull
            self.assertTrue(self.banks.water.covers(ring))
            cross = (hull.vertices[:, :2] + origin - berth.float_point) @ berth.inland
            # Floating landing has a 7.7 m beam and the boarding plate spans the fenders.
            self.assertGreater(-cross.max() - 3.85, 0.45)
            self.assertLess(-cross.max() - 3.85, 0.9)

    def test_ground_stays_oriented_and_meets_coarse_cells(self):
        class NoLamps:
            def sample(self, p):
                return np.zeros(len(p))

        b = self.banks
        v, faces, _, _ = b.terrain(NoLamps(), *terrain_mesh(self.g, [], []))
        a, c = v[faces[:, 1], :2] - v[faces[:, 0], :2], v[faces[:, 2], :2] - v[faces[:, 0], :2]
        self.assertGreater(np.min(a[:, 0] * c[:, 1] - a[:, 1] * c[:, 0]), .2 * b.curve.step**2)

        # At a refinement boundary every fine vertex must still lie on the coarse edge.
        cells = b.curve.refine.reshape(len(self.g.gy) - 1, len(self.g.gx) - 1)
        for axis, sides in [(0, cells[1:, :] != cells[:-1, :]), (1, cells[:, 1:] != cells[:, :-1])]:
            i, j = np.nonzero(sides)
            edge = np.column_stack([self.g.gx[j + (axis == 1)], self.g.gy[i + (axis == 0)]])
            for t in np.linspace(0, 1, 9):
                along = np.array([axis == 0, axis == 1]) * t * (self.g.gx[1] - self.g.gx[0])
                np.testing.assert_array_equal(b.curve.offset(edge + along), 0.)

    def test_bank_lighting_meets_coarse_terrain_on_each_shared_edge(self):
        class Lamps:
            def sample(self, points):
                return 0.12 + 0.05 * np.cos(points[:, 0] / 11)

        original = terrain_mesh(self.g, [], [])
        n = len(original[0])
        vertices, faces, _, light = self.banks.terrain(Lamps(), *original)
        coarse = faces[faces[:, 0] < n]
        edges = np.concatenate([coarse[:, [0, 1]], coarse[:, [1, 2]], coarse[:, [2, 0]]])
        edges, count = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
        a, b = edges[count == 1].T
        fine = cKDTree(vertices[n:, :2])
        for fraction in (0.25, 0.5, 0.75):
            distance, j = fine.query((1 - fraction) * vertices[a, :2] + fraction * vertices[b, :2])
            shared = distance < 0.001
            self.assertGreater(shared.sum(), 100)
            expected = (1 - fraction) * light[a] + fraction * light[b]
            np.testing.assert_allclose(light[n + j[shared]], expected[shared], atol=1.e-6)
