"""Keep the two promenade extensions joined to the quay and the mapped river roads."""

import json
import unittest
from types import SimpleNamespace

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from cityagent import chaotianmen, peninsula_banks
from cityagent.compose import Ground, ROOT
from cityagent.road_bridges import Bridges
from cityagent.road_graph import RoadGraph


class PeninsulaBanksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g = Ground()
        district = json.loads((ROOT / "data/district.json").read_text())
        cls.shore, cls.normal, _ = chaotianmen.shore_samples(cls.g, district)
        cls.level = chaotianmen.upper_walk(cls.g, cls.shore, cls.normal)
        cls.reaches = peninsula_banks.layout(cls.g, district)
        access = []
        plaza = json.loads((ROOT / "buildings/w230583762/spec.json").read_text())
        chaotianmen.build(cls.g, district, plaza, road_access=access)
        network = RoadGraph(cls.g, Bridges(), port_access=access)
        cls.roads = {p.way["id"]: p for p in network.profiles}

    def test_upper_and_lower_walks_share_each_old_quay_end(self):
        for key, i in (("xinyi", 0), ("changbin", -1)):
            reach = self.reaches[key]
            outer, inner, low, front, rim, high, *_ = peninsula_banks.profile(self.g, reach, self.roads, key)
            with self.subTest(bank=key):
                np.testing.assert_allclose(reach.xy[0], self.shore[i])
                np.testing.assert_allclose(reach.n[0], self.normal[i])
                beyond = Point(reach.xy[-1] + 4 * reach.t[-1])
                self.assertFalse(reach.protected.covers(beyond))
                np.testing.assert_allclose([outer[0], inner[0], front[0], rim[0]], [8, 8, 29.5, 35.5])
                np.testing.assert_allclose([low[0], high[0]], [self.g.level + 4.9, self.level[i]])

    def test_curving_walks_do_not_fold_or_dip_below_the_lane(self):
        for key, reach in self.reaches.items():
            outer, inner, low, front, rim, high, back, _ = peninsula_banks.profile(
                self.g, reach, self.roads, key
            )
            with self.subTest(bank=key):
                np.testing.assert_array_less(inner, front)
                np.testing.assert_array_less(front, rim)
                self.assertTrue(np.all(high >= low - 1e-7))
                self.assertLess(max(abs(np.diff(high)) / np.diff(reach.s)), 0.076)
                tangent = (reach.t[:-1] + reach.t[1:]) / 2
                for offset in (outer, inner, front, rim, back):
                    along = (np.diff(reach.line(offset), axis=0) * tangent).sum(axis=1)
                    self.assertGreater(along.min(), 0.05)

    def test_xinyi_meets_the_mapped_ramp_at_both_elevations(self):
        reach = self.reaches["xinyi"]
        outer, _, low, front, rim, high, *_ = peninsula_banks.profile(self.g, reach, self.roads, "xinyi")
        for way, offset, surface in ((1430569099, outer - 3.1, low), (1430569101, (front + rim) / 2, high)):
            p = self.roads[way]
            path = LineString(np.c_[p.xy, p.z])
            center = Point(reach.line(offset)[-1])
            meeting = path.interpolate(path.project(center))
            self.assertLess(center.distance(meeting), p.width / 2)
            self.assertLess(abs(meeting.z - surface[-1]), 0.10)

    def test_changbin_follows_the_mapped_maintenance_lane(self):
        reach = self.reaches["changbin"]
        outer, inner, low, _, rim, *_ = peninsula_banks.profile(self.g, reach, self.roads, "changbin")
        left, right, z = reach.edge_of_way(self.roads, 1499726166)
        check = np.isfinite(z) & (reach.s > 22) & (reach.s < 290)
        self.assertGreater(check.sum(), 90)
        np.testing.assert_allclose(outer[check], left[check], atol=0.01)
        np.testing.assert_allclose(inner[check], right[check], atol=0.01)
        np.testing.assert_allclose(low[check], z[check], atol=0.01)
        curb, _, _ = reach.edge_of_way(self.roads, 754858721)
        self.assertGreater(np.nanmin(curb - rim), 2.0)
        footway = self.roads[59146752]
        far_edge = LineString(footway.xy + footway.right * footway.width / 2)
        near_edge = LineString(footway.xy - footway.right * footway.width / 2)
        exit_point = Point(reach.line(rim)[-1])
        self.assertLess(min(far_edge.distance(exit_point), near_edge.distance(exit_point)), 0.55)

    def test_stair_cheeks_fill_both_exposed_sides_of_the_landing(self):
        reach = SimpleNamespace(xy=np.array([[0.0, 0.0]]), n=np.array([[1.0, 0.0]]))
        for starts in (True, False):
            parts = []
            site = SimpleNamespace(add=lambda color, mesh, glow: parts.append(mesh))
            peninsula_banks.stair_cheek(
                site,
                reach,
                0,
                [0.0, 5.0, 5.0, 9.0, 9.0, 12.0],
                [166.0, 166.0, 174.0, 174.0, 182.0, 182.0],
                starts,
            )
            projected = unary_union([Polygon(m.vertices[f][:, [0, 2]]) for m in parts for f in m.faces])
            # At the bottom the full-height return is behind the first tread.
            # At the top the exposed face looks the other way, towards the terrace.
            self.assertEqual(projected.covers(Point(4.5, 179.0)), starts)
            self.assertEqual(projected.covers(Point(6.5, 170.0)), not starts)
            self.assertFalse(projected.covers(Point(1.0, 170.0)))
