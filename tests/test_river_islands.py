"""Regressions for drowned small reefs, stranded shore lamps, and misplaced shallow water."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import shapely
from PIL import Image
from shapely.geometry import Point, Polygon

from cityagent import river_islands
from cityagent.compose import Ground
from cityagent.ground import DATA, xy


class RiverIslandsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ground = Ground()
        district = json.loads((DATA / "district.json").read_text())
        cls.islands, cls.mark = river_islands.load(cls.ground, district)
        water = max(
            (Polygon(r["outer"], r["inners"]) for r in district["water"]),
            key=lambda p: p.area,
        )
        cls.channel = Polygon(water.exterior)

    def test_all_five_shores_cross_the_existing_water_datum(self):
        self.assertEqual(len(self.islands), 5)
        for i in self.islands:
            with self.subTest(island=i.way):
                outside = shapely.get_coordinates(i.land.buffer(1.4).boundary.segmentize(1))
                inside = shapely.get_coordinates(i.land.buffer(-1.4).boundary.segmentize(1))
                self.assertLess(i.height(outside).max(), i.level - 0.55)
                self.assertGreater(i.height(inside).min(), i.level + 0.03)
                self.assertTrue(np.isfinite(i.vertices).all())

    def test_dem_is_lowered_on_islands_and_preserved_on_the_mainland(self):
        g = self.ground
        xx, yy = np.meshgrid(g.gx, g.gy)
        verts = np.column_stack([xx.ravel(), yy.ravel(), g.Z.ravel()])
        (result,) = river_islands.cover_old_dem((verts,), self.islands, self.channel)
        mainland = ~shapely.intersects_xy(self.channel, *verts[:, :2].T)
        np.testing.assert_array_equal(verts[mainland], result[mainland])
        for i in self.islands:
            dry = shapely.contains_xy(i.land, *verts[:, :2].T)
            if dry.any():
                self.assertLessEqual(result[dry, 2].max(), g.level - 2.59)
        site = next(i for i in self.islands if i.way == self.mark["island"])
        foot = xy(self.mark["lat"], self.mark["lon"])
        self.assertTrue(site.land.contains(Point(foot)))
        self.assertGreater(float(site.height([foot])[0]), g.level + 1)

    def test_shallow_water_atlas_has_registered_scale_and_tile_order(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "islands.png"
            info = river_islands.bake_shallows(self.islands, path)
            atlas = np.asarray(Image.open(path)).astype(float) / 255
        tile = river_islands.ATLAS_TILE
        self.assertEqual(atlas.shape, (2 * tile, 3 * tile, 3))
        for k, (isle, rect) in enumerate(zip(self.islands, info["rects"], strict=True)):
            # Zero at the shore, deep water on the outside. PNG row zero faces south.
            y, x = np.mgrid[4:tile:12, 4:tile:12]
            samples = np.column_stack(
                [
                    rect[0] + (x.ravel() + 0.5) / tile * rect[2],
                    rect[1] + (y.ravel() + 0.5) / tile * rect[3],
                ]
            )
            expected = np.clip(-isle.signed_distance(samples) / river_islands.WATER_REACH, 0, 1)
            r, c = divmod(k, 3)
            measured = atlas[r * tile + y, c * tile + x, 0].ravel()
            np.testing.assert_allclose(measured, expected, atol=0.0021)
