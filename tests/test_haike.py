"""Read the shipped mesh and check the tower floor datum and the locations of the lamps."""

import json
import unittest
from pathlib import Path

import numpy as np

from cityagent import lighting

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "viewer"
TOWERS = {"w486221620": "A", "w1466350771": "B", "w1466350770": "C"}


def attribute(descriptor, dtype):
    chunk, offset, count = descriptor
    with (VIEWER / f"scene-{chunk}.bin").open("rb") as stream:
        stream.seek(offset)
        return np.fromfile(stream, dtype=dtype, count=count)


class HaikeResidencesTest(unittest.TestCase):
    def test_rendered_storeys_and_fixtures_belong_to_each_tower(self):
        scene = json.loads((VIEWER / "scene.json").read_text())
        sites = {b["id"]: b for b in scene["buildings"] if b["id"] in TOWERS}
        self.assertEqual(sites.keys(), TOWERS.keys())
        podium = json.loads((ROOT / "buildings/w748940001/spec.json").read_text())
        deck_elevation = podium["site"]["ground_z"] + podium["massing"][0]["top"]
        for bid, ref in TOWERS.items():
            with self.subTest(ref=ref):
                site = sites[bid]
                mass = json.loads((ROOT / "buildings" / bid / "spec.json").read_text())["massing"][0]
                self.assertEqual(site["stage"], "base")
                self.assertIn(ref, site["zh"])
                first = mass["storeys"][0]
                np.testing.assert_allclose(site["facadeLevels"], [first["z0"], first["z1"] - first["z0"]])
                mesh = site["mesh"]
                finishes = attribute(mesh["col"], np.uint8).reshape(-1, 4)[:, 3]
                bays = attribute(site["windowBays"], "<u2").reshape(-1, 3)
                self.assertEqual(len(bays), mesh["nv"])
                glazing = bays[np.isin(finishes, [lighting.APARTMENT_BAY, lighting.BALCONY_DOOR])]
                self.assertTrue((glazing[:, 2] > 0).all())
                # Every lit window has an independent bay and two real jamb positions.
                for bay in np.unique(glazing[:, 1]):
                    self.assertEqual(set(glazing[glazing[:, 1] == bay, 0]), {0, 1})
                xyz = (
                    attribute(mesh["pos"], "<u2").reshape(-1, 3) * (np.array(mesh["span"]) / 65535)
                    + mesh["lo"]
                )
                heights = xyz[:, 2] - site["o"][2]
                self.assertTrue(
                    {
                        lighting.APARTMENT_BAY,
                        lighting.BALCONY_DOOR,
                        lighting.LOUVRED_LANTERN,
                        lighting.GARDEN_LOBBY,
                        lighting.RECESSED_STRIP,
                    }
                    <= set(finishes)
                )
                self.assertGreater(heights[finishes == lighting.APARTMENT_BAY].min(), mass["base"])
                self.assertGreater(heights[finishes == lighting.LOUVRED_LANTERN].min(), mass["top"] - 11)
                lamps = np.array(site["lamps"])[:, :3] - site["o"]
                self.assertEqual(len(lamps), 6)
                self.assertTrue(np.all(np.linalg.norm(lamps[:, :2], axis=1) < 24))
                entry_lamps = lamps[lamps[:, 2] < mass["base"] + 5, 2] + site["o"][2]
                self.assertEqual(len(entry_lamps), 3)
                np.testing.assert_allclose(entry_lamps, deck_elevation + 4.17, atol=0.015)
                self.assertEqual(sum(lamps[:, 2] > mass["top"] - 11), 3)
