"""Metric shoreline texture and the two ends of a river boarding ramp."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

import numpy as np
from PIL import Image
from shapely.geometry import LineString

from cityagent import river_edge, river_landings, theatre


class RiverEdgeTest(unittest.TestCase):
    def test_level_intersection_accepts_vertical_masonry_and_ignores_flat_dry_faces(
        self,
    ):
        vertices = np.array(
            [[1.0, 0.0, -1.0], [4.0, 0.0, 2.0], [1.0, 0.0, 2.0], [1.0, 2.0, 2.0]]
        )
        edges, grades = river_edge.contact(
            vertices, np.array([[0, 1, 2], [1, 2, 3]]), 0.0
        )
        np.testing.assert_allclose(edges, [[[2.0, 0.0], [1.0, 0.0]]])
        np.testing.assert_allclose(grades, [1.5])

    def test_distance_is_in_world_metres_on_both_sides_without_synthetic_crop_edges(
        self,
    ):
        vertices = np.array(
            [
                [-80.0, -70.0, -7.0],
                [80.0, -70.0, -7.0],
                [80.0, 70.0, 7.0],
                [-80.0, 70.0, 7.0],
            ]
        )
        with TemporaryDirectory() as root:
            out = Path(root) / "edge.png"
            field = river_edge.bake(
                0.0, [(vertices, np.array([[0, 1, 2], [0, 2, 3]]))], out
            )
            with Image.open(out) as image:
                pixels = np.array(image)
        ny, nx = pixels.shape[:2]
        xs, ys = (
            start + (np.arange(n) + 0.5) * width / n
            for start, width, n in zip(field["origin"], field["size"], (nx, ny))
        )
        for x, y in [(0.0, 9.0), (0.0, -13.0), (115.0, 0.0)]:
            i, j = np.argmin(abs(ys - y)), np.argmin(abs(xs - x))
            expected = np.hypot(ys[i], max(0.0, abs(xs[j]) - 80))
            self.assertAlmostEqual(
                pixels[i, j, 0] * field["reach"] / 255, expected, delta=0.21
            )
            self.assertAlmostEqual(pixels[i, j, 1] * 1.5 / 255, 0.10, delta=0.004)

    def test_mapped_ramp_has_a_level_boarding_plate_and_a_dry_street_end(self):
        axis = np.arange(6, dtype=float) * 10
        g = SimpleNamespace(gx=axis, gy=axis, Z=np.full((6, 6), -2.0))
        site = theatre.Site(g, [])
        river_landings.access(
            site, LineString([(5, 6), (15, 6), (24, 11)]), 2.6, 4.0, 1.34, floating=True
        )
        v = site.groups[river_landings.DECK, 0][0].vertices
        xy = (v[: len(v) // 2, :2] + v[len(v) // 2 :, :2]) / 2
        np.testing.assert_allclose(xy[[0, -1]], [[5, 6], [24, 11]])
        np.testing.assert_allclose(v[[0, len(v) // 2 - 1], 2], [4.0, 1.34])
        np.testing.assert_allclose(v[len(v) // 2 - 2, 2], 1.34)
        self.assertAlmostEqual(np.linalg.norm(xy[-1] - xy[-2]), 1.30, places=5)
        self.assertGreaterEqual(v[:, 2].min(), 1.34)
