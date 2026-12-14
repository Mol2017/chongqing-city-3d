"""Measure the mesh delivered to the browser, including quantisation."""

from pathlib import Path
import unittest

import numpy as np
import shapely

from cityagent import relief, street_fit, viaducts
from cityagent.street_edges import supported_runs


class StreetFitTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene, cls.buffers = relief.files(Path(__file__).resolve().parents[1] / "viewer")
        cls.decks = street_fit.Decks.streets(cls.scene, cls.buffers)

    def test_stacked_roads(self):
        # The same plan may contain a low street, a building, and a flyover.
        deck = np.array([[0, 0, 0], [6, 0, 0], [0, 6, 0]])
        layers = street_fit.Decks(np.stack([deck, deck + [0, 0, 10], deck + [0, 0, 24]]))
        site = shapely.box(0.5, 0.5, 2, 2)
        self.assertEqual(layers.nearby(site, 5, 18).tolist(), [1])
        self.assertFalse(len(layers.nearby(site, 15, 21)))

    def test_ordinary_blocks_clear_motor_decks(self):
        checked = changed = 0
        for b, p, low, high in street_fit.lots(self.scene, self.buffers):
            if not street_fit.ordinary(b):
                continue
            checked += 1
            ids = self.decks.nearby(p, low, high)
            if len(ids):
                area = p.intersection(self.decks.union(ids)).area
                # Allow only edge slivers at the 10 cm road quantisation.
                self.assertLessEqual(area, 0.3, b["id"])
            if not b.get("streetFit"):
                continue
            changed += 1
            # Include projecting balconies and glazing as well as wall bases.
            v, _ = relief.unpack(b["mesh"], self.buffers)
            ids = self.decks.nearby(p.buffer(1.5), low, high)
            if len(ids):
                self.assertFalse(
                    shapely.intersects_xy(self.decks.union(ids), v[:, 0], v[:, 1]).any(), b["id"]
                )
        self.assertGreater(checked, 7400)
        self.assertEqual(changed, self.scene["stats"]["streetFit"]["setbacks"])
        self.assertGreater(changed, 240)
        records = {b["id"]: b for b in self.scene["buildings"]}
        self.assertEqual(records["cbmf-1973256"]["streetFit"], "setback")
        self.assertEqual(records["cbmf-1973256"]["lv"], 8)

    def test_canopies_are_open(self):
        count = 0
        for b in self.scene["buildings"]:
            if b.get("streetFit") != "canopy":
                continue
            count += 1
            v, f = relief.unpack(b["mesh"], self.buffers)
            # A solid wall or a post within a lane would have a triangle
            # extending from the soffit all the way to ground level.
            i, j = self.decks.tree.query(shapely.polygons(v[f, :2]), predicate="intersects")
            self.assertTrue(len(i), b["id"])
            self.assertTrue(np.all(v[f[i], 2].min(axis=1) > self.decks.high[j] + 4.5), b["id"])
        self.assertGreaterEqual(count, 7)

    def test_viaducts(self):
        _, v = viaducts.pier_boxes(self.scene, self.buffers)
        self.assertGreater(len(v), 600)
        lo, hi = v.min(axis=1), v.max(axis=1)
        footprint = shapely.box(lo[:, 0], lo[:, 1], hi[:, 0], hi[:, 1])
        i, j = self.decks.tree.query(footprint, predicate="intersects")
        # The top of the pier meets its own deck. Only test the lower road.
        conflict = (self.decks.high[j] > lo[i, 2]) & (self.decks.low[j] < hi[i, 2] - 1.15)
        self.assertFalse(conflict.any(), np.unique(i[conflict]))
        z = relief.ground_height(self.scene, self.buffers, v.mean(axis=1)[:, :2])
        self.assertFalse((lo[:, 2] > z + 0.05).any())
        self.assertEqual(self.scene["stats"]["streetFit"]["unresolvedPiers"], 0)

    def test_no_footway_across_a_gap(self):
        links = np.array([[0, 1], [1, 2], [2, 3], [3, 4], [4, 5], [5, 6]])
        keep = supported_runs(links, [True, True, False, True, False, True], np.full(6, 5.0))
        self.assertEqual(keep.tolist(), [0, 1])
        self.assertFalse(len(supported_runs(links, [False] * 6, np.full(6, 5.0))))
        stats = self.scene["stats"]["streetFit"]
        self.assertGreater(stats["footwayMetres"], 100_000)
        self.assertLess(stats["retainingMetres"], stats["footwayMetres"])
        v, f = relief.unpack(self.scene["streetEdges"], self.buffers)
        self.assertTrue(np.isfinite(v).all())
        self.assertLess(f.max(), len(v))
        self.assertLess(np.ptp(v[f, :2], axis=1).max(), 35.0)
