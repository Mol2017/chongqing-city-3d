"""Stepped, tiled houses immediately west of Hongya Dicui, using the mapped plot."""

import numpy as np

from cityagent.sdk import (
    Building,
    Polygon,
    box,
    extrude,
    hex_color,
    hip_roof,
    merge,
    rotate_z,
    translate,
)
from cityagent.skills import hongya_frontage as site


def build_building(spec):
    b = Building(spec)
    origin = np.array(spec["site"]["origin"])
    matrix = np.column_stack([site.U, site.V])
    outline = b.footprint
    uv = (np.array(outline.exterior.coords) + origin - site.ORIGIN) @ matrix

    def xy(s, v):
        return site.xy(s, v) - origin

    parts = {}

    def add(label, mesh, color, semantic):
        parts.setdefault((label, color, semantic), []).append(mesh)

    for j, (lo, hi, floor, levels) in enumerate(
        [
            (-207, -188, 1.2, 3),
            (-188, -172, 0.5, 3),
            (-172, -159, 1.2, 3),
            (-159, -148, 2.15, 4),
            (-148, -134, 3.2, 3),
        ]
    ):
        patch = Polygon(uv).intersection(
            Polygon([(lo, 8), (hi, 8), (hi, 45), (lo, 45)])
        )
        plan = Polygon([xy(x, y) for x, y in patch.exterior.coords])
        top = floor + levels * 2.95
        stone = "#837c6c"
        timber = "#504138"
        add("sandstone_footings", extrude(plan, floor + 3.0, -3.0), stone, "wall")
        add(
            f"limewashed_wing_{j % 3}",
            extrude(plan, top - floor, floor),
            ("#e2daca", "#d6c8aa", "#e7ded1")[j % 3],
            "wall",
        )
        roof = hip_roof(plan.buffer(0.42, join_style="mitre"), 2.15, top)
        add("grey_tile_roofs", roof, "#565854", "roof")
        add(
            "fascia",
            extrude(plan.buffer(0.34, join_style="mitre"), 0.18, top - 0.12),
            timber,
            "structure",
        )
        us = np.arange(
            max(lo, uv[:, 0].min()) + 1.3, min(hi, uv[:, 0].max()) - 0.70, 2.65
        )
        for s in us:
            crossing = patch.intersection(
                Polygon(
                    [(s - 0.001, 4), (s + 0.001, 4), (s + 0.001, 50), (s - 0.001, 50)]
                )
            )
            near = crossing.bounds[3]
            if not np.isfinite(near):
                continue

            def box_at(y, z, w, d, h, s=s):
                mesh = rotate_z(
                    box(w, d, h), np.degrees(np.arctan2(site.U[1], site.U[0]))
                )
                return translate(mesh, *xy(s, y), z + h / 2)

            for level in range(levels):
                z = floor + level * 2.95
                add(
                    "timber_bays",
                    box_at(near + 0.07, z, 2.69, 0.24, 0.22),
                    timber,
                    "structure",
                )
                add(
                    "timber_bays",
                    box_at(near + 0.13, z, 0.15, 0.30, 2.96),
                    timber,
                    "structure",
                )
                add(
                    "recessed_windows",
                    box_at(near + 0.19, z + 0.82, 1.65, 0.19, 1.44),
                    "#777f79",
                    "window",
                )
                if level == levels - 1:
                    add(
                        "gallery_walk",
                        box_at(near + 0.40, z + 0.12, 2.69, 1.03, 0.18),
                        "#71604b",
                        "floor",
                    )
                    add(
                        "timber_bays",
                        box_at(near + 0.86, z + 0.94, 2.69, 0.11, 0.13),
                        timber,
                        "structure",
                    )
                    add(
                        "timber_bays",
                        box_at(near + 0.86, z + 0.18, 0.10, 0.11, 0.84),
                        timber,
                        "structure",
                    )
    for (label, color, semantic), meshes in parts.items():
        b.add(label, merge(meshes), hex_color(color), semantic)
    return b


def run_tests(b):
    assert (
        b.storey_count == 4 and b.triangle_count() < 6000 and 15 < b.bounds()[1][2] < 19
    )
