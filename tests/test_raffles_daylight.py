"""Dimensions, terminal arches, and the continuous roof in the published city."""
import json
import unittest
from pathlib import Path

import numpy as np

from cityagent import lighting
from cityagent.compile import load_module

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "viewer"


def finish_codes(mesh):
    chunk, offset, length = mesh["col"]
    with (VIEWER / f"scene-{chunk}.bin").open("rb") as stream:
        stream.seek(offset)
        rgba = np.frombuffer(stream.read(length), dtype=np.uint8).reshape(-1, 4)
    return set(rgba[:, 3])


class CrystalGeometryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = ROOT / "buildings" / "raffles_city"
        model = load_module(folder / "building.py")
        cls.building = model.build_building(json.loads((folder / "spec.json").read_bytes()))
        cls.arc = model.CrystalArc(cls.building.zone("the_crystal"))

    def test_both_end_arches_keep_the_full_section(self):
        arc = self.arc
        verts = self.building.parts["crystal_ribs"].mesh.vertices
        for s in (0., arc.shell_length / 2, arc.shell_length):
            delta = verts[:, :2] - arc.at(s, 0.)[:2]
            on_cut = abs(delta @ arc.tangent(s)) < .35
            width = np.ptp(delta[on_cut] @ arc.normal(s))
            height = np.ptp(verts[on_cut, 2])
            self.assertAlmostEqual(width, 32.5, delta=.3)
            self.assertAlmostEqual(height, 26.5, delta=.3)

    def test_cantilevers_and_mapped_bow(self):
        arc = self.arc
        for s, sign, part in [(0., -1., "crystal_viewing_deck"),
                              (arc.shell_length, 1., "crystal_viewing_deck_east")]:
            vertices = self.building.parts[part].mesh.vertices
            projected = sign * ((vertices[:, :2] - arc.at(s, 0.)[:2]) @ arc.tangent(s))
            self.assertAlmostEqual(projected.max(), arc.lip_radius, delta=.03)
            self.assertGreaterEqual(projected.min(), -.01)
            self.assertIn(part, self.building.transparent_parts)
        self.assertAlmostEqual(arc.shell_length + 2 * arc.lip_radius, 300., delta=.2)
        centre = arc.at(arc.shell_length / 2, 0.)
        chord_mid = (arc.at(0., 0.) + arc.at(arc.shell_length, 0.)) / 2
        bow = (centre - chord_mid)[:2] @ arc.normal(arc.shell_length / 2)
        self.assertGreater(bow, 19.)
        self.assertLess(bow, 22.)
        # The bearing heads intersect the actual roofs of the four shorter towers.
        saddle = self.building.parts["crystal_bearing_saddles"].mesh.vertices
        for tag in ("t2", "t3s", "t4s", "t5"):
            roof = self.building.parts["tower_roof_" + tag].mesh
            near = np.linalg.norm(saddle[:, :2] - roof.bounds.mean(axis=0)[:2],axis=1) < 22.
            self.assertTrue(near.any())
            self.assertLess(saddle[near,2].min(), roof.bounds[1,2])
            self.assertGreater(saddle[near,2].max(), roof.bounds[1,2] + 4.)

    def test_folded_bays_meet_at_recessed_valleys(self):
        arc = self.arc
        metal = self.building.parts["crystal_folded_returns"].mesh.vertices
        glazing = self.building.parts["crystal_glass"].mesh.vertices
        shared = set(map(tuple, metal.round(4))) & set(map(tuple, glazing.round(4)))
        verts = np.asarray(list(shared))
        # At the crown y-offset from the axis is zero. Each sheet meets
        # glazing twice per bay, at two distinct physical roof heights.
        crown = abs(np.linalg.norm(verts[:, :2] - arc.centre, axis=1) - arc.radius) < .01
        z = sorted(set(verts[crown, 2].round(2)))
        self.assertEqual(len(z), 2)
        self.assertGreater(z[1] - z[0], 1.)
        self.assertGreater(crown.sum(), 90)

    def test_city_keeps_the_structural_envelope_visible_in_both_modes(self):
        scene = json.loads((VIEWER / "scene.json").read_text())
        site = next(b for b in scene["buildings"] if b["id"] == "raffles_city")
        core = finish_codes(site["mesh"])
        self.assertTrue({lighting.CRYSTAL_FOLD, lighting.CRYSTAL_CANOPY, lighting.CRYSTAL_FRAME,
                         lighting.SAIL_FINS, lighting.CHAMPAGNE_EDGE} <= core)
        self.assertGreater(site["transparentMesh"]["nt"], 100)
        triangles = site["mesh"]["nt"] + site["transparentMesh"]["nt"] + sum(j["mesh"]["nt"] for j in site["moving"])
        self.assertEqual(triangles, site["tris"])
