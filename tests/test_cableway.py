"""Keep the tram attached from its individual panes all the way to the two mapped stations."""

import json
import unittest
from pathlib import Path
from xml.etree import ElementTree

import numpy as np
import trimesh

from cityagent import lighting
from cityagent.compile import compile_building, load_module
from cityagent.compose import Bin, cable_assemblies, pack_cableway

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "buildings" / "yangtze_cableway"


class CablewayAssemblyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        report, cls.b = compile_building(FOLDER, write=False)
        if report["status"] != "ok":
            raise ValueError(report["errors"])
        cls.model = load_module(FOLDER / "building.py")

    def test_line_follows_the_catenary_and_meets_both_platforms(self):
        b, m = self.b, self.model
        path = np.array(b.cableway["path"])
        line = m.Centreline(b.spec["site"]["path"])
        rope = m.rope_line(line)
        s = (path[:, 1:3] - line.start) @ line.direction
        for a in np.linspace(s[0], s[-1], 501):
            self.assertLess(abs(rope.z(a) - np.interp(a, s, path[:, 3])), 0.001)
        for row, station, stop in [
            (0, "w584370214", "xinhua"),
            (-1, "w584370215", "shangxin"),
        ]:
            folder = ROOT / "buildings" / station
            spec = json.loads((folder / "spec.json").read_text())
            module = load_module(folder / "building.py")
            # Compare in city coordinates, across two independent model frames.
            platform = (
                spec["massing"][0]["storeys"][module.PLATFORM_STOREY - 1]["z0"]
                + spec["site"]["ground_z"]
            )
            self.assertAlmostEqual(
                path[row, 3] + b.spec["site"]["ground_z"] - m.ROPE_OVER_FLOOR,
                platform,
                delta=0.025,
            )
            expected = (
                np.array(spec["site"]["origin"])
                + module.CABLE_ENTRY
                + np.array(module.CABLE_DIR) * m.S_DOCK[stop]
            )
            np.testing.assert_allclose(
                path[row, 1:3] + b.spec["site"]["origin"], expected, atol=0.08
            )
            self.assertLess(m.CAR_W / 2 + 0.11, module.PIT_HALF_WIDTH)

    def test_packed_cars_have_no_detached_hardware_or_stationary_windows(self):
        groups, owners = cable_assemblies(self.b)
        self.assertEqual(
            {p for p in self.b.parts if p.startswith("cabin_")}, set(owners)
        )
        entry = {"moving": []}
        off = np.array(
            [*self.b.spec["site"]["origin"], self.b.spec["site"]["ground_z"]]
        )
        pack_cableway(self.b, entry, groups, Bin(), off)
        count = sum(
            len(p.mesh.faces) for name, p in self.b.parts.items() if name not in owners
        )
        for car in entry["moving"]:
            name = car["name"]
            pieces = car["pieces"]
            count += car["mesh"]["nt"] + sum(p["mesh"]["nt"] for p in pieces)
            self.assertEqual(owners[name + "_glazing"], (name, name))
            self.assertEqual(owners[name + "_maintenance"], (name, name + "_bogie"))
            self.assertEqual(
                sorted((p["role"], p["glass"]) for p in pieces),
                [
                    ("body", True),
                    ("bogie", False),
                    ("door", False),
                    ("door", False),
                    ("door", True),
                    ("door", True),
                ],
            )
            np.testing.assert_allclose(
                sorted(
                    p["travel"] for p in pieces if p["role"] == "door" and p["glass"]
                ),
                [-0.77, 0.77],
            )
        self.assertEqual(count, self.b.triangle_count())

    def test_cabin_lenses_travel_with_their_panels_and_clear_the_boarding_opening(self):
        b, m = self.b, self.model
        _, owners = cable_assemblies(b)
        direction = np.array(b.cableway["direction"])
        across = np.array([-direction[1], direction[0]])
        glb = trimesh.load_scene(FOLDER / "model.glb")
        for name, car in b.cableway["cars"].items():
            origin = np.asarray(b.joints[name + "_run"].origin)
            inside = -np.sign(car["lateral"])
            for suffix, code in lighting.CABIN_LENSES.items():
                part = b.parts[name + suffix]
                self.assertEqual(owners[part.name], (name, name))
                self.assertEqual(round(255 * lighting.surface_code(b, part)), code)
                np.testing.assert_allclose(glb.geometry[part.name].visual.material.emissiveFactor,
                                           lighting.CABIN_LAMP_RGB[code])

            # Test the triangles, including their edges: no fixed sill light spans an open door.
            triangles = b.parts[name + "_outline_lights"].mesh.triangles - origin
            bottom = triangles[:, :, 2].max(axis=1) + m.ROPE_OVER_FLOOR < .25
            door_side = (inside * (triangles[:, :, :2] @ across)).min(axis=1) > m.CAR_W/2
            along = triangles[bottom & door_side, :, :2] @ direction
            self.assertTrue(len(along))
            self.assertTrue(np.all((along.max(axis=1) <= -m.DOOR_HALF + 1e-6) |
                                   (along.min(axis=1) >= m.DOOR_HALF - 1e-6)))
            for leaf in ("_door_left", "_door_right"):
                group = name + leaf
                part = b.parts[group + "_outline_lights"]
                self.assertEqual(owners[part.name], (name, group))
                self.assertEqual(round(255 * lighting.surface_code(b, part)), lighting.CABIN_OUTLINE)
                x = (part.mesh.vertices[:, :2] - origin[:2]) @ direction
                self.assertLessEqual(max(abs(x)), m.DOOR_HALF)
                self.assertGreater(min(abs(x + car["groups"][group]["travel"])), m.DOOR_HALF)

    def test_exported_robot_visuals_reassemble_in_the_authored_frame(self):
        doc = ElementTree.parse(FOLDER / "model.urdf")
        links = {l.get("name"): l for l in doc.findall("link")}
        joints = {j.find("child").get("link"): j for j in doc.findall("joint")}

        def origin(el):
            return (
                np.fromstring(el.get("xyz"), sep=" ") if el is not None else np.zeros(3)
            )

        def model_frame(name):
            if name not in joints:
                return np.zeros(3)
            j = joints[name]
            return model_frame(j.find("parent").get("link")) + origin(j.find("origin"))

        for name, link in links.items():
            np.testing.assert_allclose(
                model_frame(name) + origin(link.find("visual/origin")), 0.0, atol=1e-8
            )
        for name in ("cabin_a_glazing", "cabin_b_door_left_pane"):
            alpha = float(
                links[name].find("visual/material/color").get("rgba").split()[-1]
            )
            self.assertLess(alpha, 0.4)


if __name__ == "__main__":
    unittest.main()
