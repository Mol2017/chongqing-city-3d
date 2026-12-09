"""The outer glass and folded returns must be independently hideable at night."""
import json
import unittest
from pathlib import Path

import numpy as np

from cityagent import lighting

VIEWER = Path(__file__).resolve().parents[1] / "viewer"


def finish_codes(mesh):
    chunk, offset, length = mesh["col"]
    with (VIEWER / f"scene-{chunk}.bin").open("rb") as stream:
        stream.seek(offset)
        rgba = np.frombuffer(stream.read(length), dtype=np.uint8).reshape(-1, 4)
    return set(rgba[:, 3])


class RafflesDaylightTest(unittest.TestCase):
    def test_day_envelope_is_separate_from_the_night_frame(self):
        scene = json.loads((VIEWER / "scene.json").read_text())
        site = next(b for b in scene["buildings"] if b["id"] == "raffles_city")
        envelope = site["daylightMesh"]
        self.assertEqual(finish_codes(envelope), {lighting.CRYSTAL_FOLD, lighting.CRYSTAL_CANOPY})
        core = finish_codes(site["mesh"])
        self.assertNotIn(lighting.CRYSTAL_FOLD, core)
        self.assertTrue({lighting.CRYSTAL_FRAME, lighting.SAIL_FINS, lighting.CHAMPAGNE_EDGE} <= core)
        self.assertGreater(site["transparentMesh"]["nt"], 80)
        triangles = site["mesh"]["nt"] + envelope["nt"] + site["transparentMesh"]["nt"] + sum(j["mesh"]["nt"] for j in site["moving"])
        self.assertEqual(triangles, site["tris"])
