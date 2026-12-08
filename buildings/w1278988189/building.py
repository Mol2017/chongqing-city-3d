"""Chongqing IFS, a retail plinth supporting the five individually mapped towers."""

import numpy as np

from cityagent import sdk
from cityagent.skills.district import _panels


def build_building(spec):
    b = sdk.Building(spec)
    for z in b.zones.values():
        tower = z.top > 80
        big = z.top > 200

        def add(name, meshes, tint, role, prefix=z.name):
            if isinstance(meshes, list) and not meshes:
                return
            b.add(name + "_" + prefix, meshes, sdk.hex_color(tint), role)

        if not tower:
            add("podium", sdk.extrude(z.polygon, z.height, z.base), "#ad9e8b", "wall")
            glass, joints, canopies = [], [], []
            for e in z.edges(3):
                n = max(1, round(e.length / 4.7))
                w = e.length / n
                for f in z.storeys:
                    glass.append(
                        _panels(
                            e,
                            (np.arange(n) + 0.04) * w,
                            (np.arange(n) + 0.96) * w,
                            [f.z0 + 0.25],
                            [f.z1 - 0.47],
                            0.12,
                        )
                    )
                joints.append(sdk.wall_slab(e, 0, e.length, z.top - 0.38, z.top, 0.28))
                if z.base == 0 and e.length > 21:
                    canopies.append(
                        sdk.wall_slab(
                            e, e.length * 0.12, e.length * 0.86, 4.0, 4.22, 1.5
                        )
                    )
            add("shop_glass", glass, "#697a79", "glass")
            add("podium_trim", joints, "#c3b7a5", "ornament")
            add("entrance_canopy", canopies, "#8a8b83", "structure")
            continue
        crown_h = 9.2 if big else 4.3
        add(
            "core",
            sdk.extrude(z.polygon, z.height, z.base),
            "#566d7a" if big else "#687f86",
            "wall",
        )
        windows, ribs, plant, crown, rim = [], [], [], [], []
        for e in z.edges(1.8, 0.2):
            n = max(1, round(e.length / (3.15 if big else 3.8)))
            w = e.length / n
            rows = [r for r in z.storeys if r.z1 <= z.top - crown_h]
            if rows:
                windows.append(
                    _panels(
                        e,
                        (np.arange(n) + 0.027) * w,
                        (np.arange(n) + 0.973) * w,
                        [r.z0 + 0.24 for r in rows],
                        [r.z1 - 0.31 for r in rows],
                        0.092,
                    )
                )
            for u in np.linspace(0.16, e.length - 0.16, n + 1):
                ribs.append(
                    sdk.wall_slab(e, u - 0.068, u + 0.068, z.base, z.top - 0.15, 0.23)
                )
            for f in rows[11::13]:
                plant.append(
                    sdk.wall_panel(e, 0, e.length, f.z0 + 0.14, f.z0 + 0.83, 0.21)
                )
            crown.append(
                sdk.wall_panel(
                    e, 0.1, e.length - 0.1, z.top - crown_h, z.top - 0.39, 0.12
                )
            )
            for h in np.arange(z.top - crown_h + 0.55, z.top - 0.4, 1.05):
                plant.append(sdk.wall_panel(e, 0, e.length, h, h + 0.12, 0.23))
            rim.append(sdk.wall_slab(e, 0, e.length, z.top - 0.25, z.top, 0.27))
        add(
            "office_glass" if not big else "hotel_glass",
            windows,
            "#51727e" if not big else "#496a82",
            "window",
        )
        add("silver_fins", ribs, "#a6adae", "structure")
        add("plant_louvres", plant, "#616e75", "structure")
        add("crown_glazing", crown, "#8497a1", "glass")
        add("crown_rim", rim, "#adb3b2", "ornament")
    return b


def run_tests(b):
    shafts = [z for z in b.zones.values() if z.top > 80]
    assert sorted(z.top for z in shafts) == [100, 100, 150, 150, 300]
    assert all("crown_rim_" + z.name in b.parts for z in shafts)
    assert len(b.zones["part5"].storeys) == 62
    assert abs(b.bounds()[1][2] - 300) < 0.1
