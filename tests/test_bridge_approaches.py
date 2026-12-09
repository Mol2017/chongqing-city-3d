"""Regressions at deck splits, flyover junctions, rail portals, and the western river crossings."""

import json
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import shapely
from shapely.geometry import LineString, box

from cityagent import bridge_approaches as heads
from cityagent import liziba, road_graph
from cityagent.compose import Ground

ROOT = Path(__file__).resolve().parents[1]


class BridgeApproaches(unittest.TestCase):
    def test_section_preserves_the_open_gap_between_parallel_decks(self):
        axis = LineString([(0, 0), (100, 0)])
        bands = shapely.union_all([box(0, -20, 100, -4), box(0, 4, 100, 20)])
        surface = SimpleNamespace(outline=bands)
        for pos, d in ((3, 1), (97, -1)):
            origin, _, n, ranges = heads.section(axis, pos, d, surface)
            self.assertEqual(ranges, [[-20, -4], [4, 20]])
            for a, b in ranges:
                self.assertTrue(
                    surface.outline.covers(LineString([origin + a * n, origin + b * n]))
                )
            self.assertFalse(surface.outline.contains(shapely.Point(origin)))

    def test_furniture_yields_at_a_merging_road_but_runs_above_an_underpass(self):
        def profile(points, z):
            xy = np.array(points, dtype=float)
            return SimpleNamespace(
                xy=xy,
                z=np.full(len(xy), z),
                width=7.0,
                along=road_graph.stations(xy),
                way={"tunnel": False},
            )

        main = profile([[-10, 0], [10, 0]], 210)
        other = profile([[0, -18], [0, 18]], 210)
        near = heads.Neighbours([main, other])
        points = np.array([[-9.0, 3.7], [0.0, 3.7], [9.0, 3.7]])
        np.testing.assert_array_equal(
            near.free_edge(main, points, np.full(3, 210)), [True, False, True]
        )
        other.z[:] = 203
        self.assertTrue(near.free_edge(main, points, np.full(3, 210)).all())

    def test_the_western_span_and_all_landing_legs_share_the_surface(self):
        from cityagent.rail_transit import LineTwo
        from shapely.geometry import Point

        district = json.loads((ROOT / "data/district.json").read_bytes())
        ways = {w["id"]: w for w in district["ways"] if w["kind"] == "rail"}
        west = liziba.WestDistrict(Ground())
        train = LineTwo(ways, west.gx[0], west.data["tracks"])
        west.clear_track(train)
        _, profiles = west.streets(train)
        spans = [p for p in profiles if p.way["id"] in liziba.RIVER_SPANS]
        self.assertEqual(len(spans), 2)
        for span in spans:
            self.assertLess(np.max(abs(np.diff(span.z) / np.diff(span.along))), 0.05)
            line = LineString(span.xy)
            cross = line.intersection(train.reference)
            self.assertIsInstance(cross, Point)
            height = np.interp(line.project(cross), span.along, span.z)
            top = np.interp(train.reference.project(cross), train.axis, train.z)
            self.assertGreater(height - 1.50 - top, 6.0)
            for i in (0, -1):
                shared = [
                    (p, j)
                    for p in profiles
                    if p is not span
                    for j in (0, -1)
                    if np.linalg.norm(p.xy[j] - span.xy[i]) < 0.03
                ]
                self.assertTrue(shared)
                for p, j in shared:
                    self.assertAlmostEqual(p.left_z[j], span.z[i], places=4)
                    self.assertAlmostEqual(p.right_z[j], span.z[i], places=4)

        # Guardrail posts belong on the outer footway, not in the four traffic lanes.
        neighbours = heads.Neighbours(profiles)
        for span in spans:
            line = LineString(span.xy)
            for end in (0, 1):
                site, _ = heads.west_bank(span, end, neighbours, west)
                verts = np.vstack([m.vertices for m, c, code in site.parts()])
                pts = shapely.points(verts[:, :2])
                dist = shapely.distance(line, pts)
                station = shapely.line_locate_point(line, pts)
                height = verts[:, 2] - (np.interp(station, span.along, span.z) + 0.21)
                interior = (
                    (station > 7)
                    & (station < span.along[-1] - 7)
                    & (dist < span.width / 2 - 0.45)
                )
                self.assertFalse(np.any(interior & (height > 0.39) & (height < 3.9)))
        # Both directions of Jiabin Road pass beneath the Niujiaotuo landing.
        by_id = {p.way["id"]: p for p in profiles}
        for wid, connections in liziba.BINJIANG_TUNNELS.items():
            p = by_id[wid]
            self.assertTrue(p.way["tunnel"])
            self.assertGreater(p.along[-1], 48)
            for k, (incoming, j) in zip((0, -1), connections):
                np.testing.assert_allclose(p.xy[k], by_id[incoming].xy[j], atol=0.001)
                self.assertAlmostEqual(p.z[k], by_id[incoming].z[j], places=4)
                self.assertGreater(by_id[40541141].z[0] - p.z[k], 6.4)

    def test_the_four_rail_mouths_keep_train_clearance_and_meet_the_mapped_tracks(self):
        spec = json.loads((ROOT / "buildings/nanjimen_bridge/spec.json").read_bytes())[
            "site"
        ]
        district = json.loads((ROOT / "data/district.json").read_bytes())
        ways = {w["id"]: w for w in district["ways"] if w["kind"] == "rail"}
        path = np.asarray(spec["path"])
        ground = Ground()
        for end, ids in enumerate(((534924936, 1134456891), (878019565, 1134456895))):
            site, _, cuts = heads.rail_bank(spec, end, ways, ground)
            o = np.asarray(spec["origin"]) + path[[0, -1][end], :2]
            z = spec["ground_z"] + path[[0, -1][end], 2]
            inward = road_graph.unit(path[-1, :2] - path[0, :2]) * (1 - 2 * end)
            left = np.array([-inward[1], inward[0]])
            triangles = np.concatenate([m.triangles for m, c, g in site.parts()])
            n = np.cross(
                triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
            )
            tri = triangles[abs(n[:, 2]) > 0.00001]
            normals = n[abs(n[:, 2]) > 0.00001]
            tree = shapely.STRtree(shapely.polygons(tri[:, :, :2]))
            for wid in ids:
                way = ways[wid]
                raw = np.array(way["pts"])
                nearest = min((raw[0], raw[-1]), key=lambda q: np.linalg.norm(q - o))
                start = o + np.sign((nearest - o) @ left) * 5.3 * left
                s, xy = heads.bore_track(way, o, start, inward)
                np.testing.assert_allclose(xy[0], start, atol=0.001)
                self.assertLess(LineString(raw).distance(shapely.Point(xy[-1])), 0.001)
                for j in (1, 3, 6, 8, 10):
                    for offset in (-1.4, 0, 1.4):
                        probe = xy[j] + offset * road_graph.frame(xy)[j]
                        self.assertTrue(cuts[0].covers(shapely.Point(probe)))
                        hit = tree.query(shapely.Point(probe), predicate="intersects")
                        heights = (
                            tri[hit, 0, 2]
                            - ((probe - tri[hit, 0, :2]) * normals[hit, :2]).sum(axis=1)
                            / normals[hit, 2]
                        )
                        clear = heights - (z + 0.018 * s[j])
                        self.assertFalse(
                            np.any((clear > 0.61) & (clear < 4.74)),
                            (end, wid, j, offset, clear),
                        )
