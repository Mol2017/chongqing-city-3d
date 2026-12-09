"""The pale, concave street façade directly above the Hongya Dicui waterfall."""

import numpy as np

from cityagent import sdk
from cityagent.skills import hongya_frontage as site


def build_building(spec):
    b = sdk.Building(spec)
    origin = np.asarray(spec["site"]["origin"])

    def pt(u, v, z):
        return np.r_[site.xy(u, v) - origin, z]

    def front(u):
        return -19.85 + 0.0067 * (u + 99.0) ** 2 + 0.025 * (u + 99.0)

    us = np.linspace(-128.3, -78.9, 11)
    uv = (np.array(b.footprint.exterior.coords) + origin - site.ORIGIN) @ np.column_stack([site.U, site.V])
    # Only replace the river-facing edge; retain the landward returns of the OSM polygon.
    backs = uv[[1, 2, 3, 4, 5, 6]]
    front_pts = np.array([(x, front(x)) for x in us])
    plan = sdk.Polygon([pt(*q, 0)[:2] for q in [*backs, *front_pts[::-1]]])
    top = 23.1
    b.add("rear_masonry", sdk.extrude(plan, top, 0), sdk.hex_color("#d2c7b5"), "wall")
    stone = []
    bands = []
    glass = []
    mullions = []
    vents = []

    def strip(a, c, z, h, depth, offset, group):
        x0, x1 = us[a], us[c]
        polygon = sdk.Polygon(
            [
                pt(x, front(x) + d, 0)[:2]
                for x, d in [(x0, offset - depth), (x1, offset - depth), (x1, offset), (x0, offset)]
            ]
        )
        group.append(sdk.extrude(polygon, h, z))

    slabs = np.array([0, 3.65, 6.82, 9.99, 13.16, 16.33, 19.50, top])
    for i in range(len(us) - 1):
        x0, x1 = us[i : i + 2]
        for j, z in enumerate(slabs[:-1]):
            ceil = slabs[j + 1]
            strip(i, i + 1, z + 0.32, ceil - z - 0.43, 0.14, 0.16, glass)
            strip(i, i + 1, z, 0.38, 0.52, 0.39, bands)
            for k in (1, 2, 3):
                t = k / 4
                u = x0 + (x1 - x0) * t
                v = (1 - t) * front(x0) + t * front(x1)
                mullions.append(
                    sdk.beam(pt(u, v + 0.23, z + 0.34), pt(u, v + 0.23, ceil - 0.11), 0.071, 0.082)
                )
                if (i * 3 + j + k) % 11 == 0:
                    p = [
                        pt(u + dx, v + 0.25, z + d)
                        for dx, d in [(-0.46, 1.54), (0.46, 1.54), (0.46, 2.03), (-0.46, 2.03)]
                    ]
                    vents.append(sdk.mesh_from(p, [(0, 2, 1), (0, 3, 2)]))
            strip(i, i + 1, z + 1.55, 0.064, 0.12, 0.234, mullions)
        strip(i, i + 1, top - 0.10, 0.38, 0.67, 0.55, bands)
    for x in us:
        v = front(x)
        angle = np.degrees(np.arctan2(site.U[1], site.U[0]))
        for z, w, d, h, dy in [
            (0, 0.66, 0.76, top + 0.16, 0.30),
            (0, 0.20, 0.16, top + 0.14, 0.74),
            (top, 0.91, 1.02, 0.40, 0.34),
        ]:
            stone.append(sdk.translate(sdk.rotate_z(sdk.box(w, d, h), angle), *pt(x, v + dy, z + h / 2)))
    for name, meshes, color, sem in [
        ("pale_pilasters", stone, "#ebe5d8", "wall"),
        ("floor_spandrels", bands, "#d7d0c2", "wall"),
        ("reflecting_windows", glass, "#96adb7", "glass"),
        ("sash_grid", mullions, "#a89d89", "structure"),
        ("opening_lights", vents, "#627d8b", "glass"),
    ]:
        b.add(name, sdk.merge(meshes), sdk.hex_color(color), sem)
    b.add(
        "parapet_lid",
        sdk.extrude(plan.buffer(0.22, join_style=2), 0.22, top + 0.04),
        sdk.hex_color("#d8d3c7"),
        "roof",
    )
    return b


def run_tests(b):
    assert b.storey_count == 7
    assert b.parts["pale_pilasters"].mesh.extents[2] > 22
    assert 23 < b.bounds()[1][2] < 25
