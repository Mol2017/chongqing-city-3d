"""The four-pier ceremonial gate between the two halves of People's Square."""

import math

import numpy as np

from cityagent import sdk
from cityagent.skills.trad_roofs import shape_tile_roof


def build_building(spec):
    b = sdk.Building(spec)
    angle = spec["site"]["axis_degrees"]
    parts = {}

    def put(name, color, mesh, kind="ornament"):
        parts.setdefault((name, color, kind), []).append(mesh)

    def block(name, color, x, y, z, depth, width, height, kind="ornament"):
        put(name, color, sdk.box(depth, width, height, (x, y, z + height / 2)), kind)

    red, blue, teal, gold = "#a23d31", "#285379", "#47877d", "#dfb85e"
    cream, stone, tile = "#e5d9b3", "#aca597", "#276e65"
    for y in (-16.4, -7.15, 7.15, 16.4):
        inner = abs(y) < 10
        width = 3.25 if inner else 2.75
        for z, extra, h, color in (
            (0, 0.72, 0.38, stone),
            (0.38, 0.48, 0.32, "#c3b9a3"),
            (0.70, 0.62, 0.16, stone),
        ):
            block(
                "plinth_courses",
                color,
                0,
                y,
                z,
                3.65 + extra,
                width + extra,
                h,
                "structure",
            )
        block("pier_bodies", red, 0, y, 0.82, 3.46, width, 7.58, "column")
        # Projecting vertical members give the red piers the paired post profile in the photographs.
        for side in (-1, 1):
            for edge in (-1, 1):
                block(
                    "pier_stiles",
                    "#ae4632",
                    side * 1.73,
                    y + edge * (width / 2 - 0.16),
                    0.83,
                    0.26,
                    0.29,
                    7.55,
                )

    def painted_band(y, width, bottom, height):
        block("painted_beams", blue, 0, y, bottom, 3.60, width, height)
        for side in (-1, 1):
            xx = side * 1.812
            for z in (bottom + 0.045, bottom + height - 0.095):
                block("gilded_borders", gold, xx, y, z, 0.075, width, 0.07)
            count = max(3, round(width / 1.48))
            span = width / count
            for j in range(count):
                cy = y + (j + (1 - count) / 2) * span
                cz = bottom + height / 2
                dx = 0.40 * span
                dz = height * 0.31
                for scale, col, key in (
                    (1, cream, "painted_lozenges"),
                    (0.61, teal, "cloud_panels"),
                ):
                    corners = [
                        (xx + side * 0.039, cy + v * scale, cz + h * scale)
                        for v, h in ((-dx, 0), (0, dz), (dx, 0), (0, -dz), (-dx, 0))
                    ]
                    put(key, col, sdk.tube(corners, 0.052 if scale == 1 else 0.043, 5))
                block(
                    "gilded_borders",
                    gold,
                    xx + side * 0.042,
                    cy,
                    cz - 0.064,
                    0.09,
                    0.14,
                    0.13,
                )

    painted_band(0, 36.1, 7.42, 0.98)
    painted_band(0, 17.6, 8.82, 0.67)
    for y in (-11.8, 11.8):
        painted_band(y, 8.2, 8.47, 0.65)
    # Raised centre inscription flanked by two smaller square panels; all three openings are clear below.
    block("central_plaque", "#87382c", 0, 0, 9.36, 3.13, 15.35, 2.38)
    for side in (-1, 1):
        for yy in (-7.36, 7.36):
            block("gilded_borders", gold, side * 1.60, yy, 9.42, 0.09, 0.12, 2.23)
        for z in (9.44, 11.54):
            block("gilded_borders", gold, side * 1.60, 0, z, 0.09, 14.84, 0.10)
    for y in (-12.0, 12.0):
        block("side_tablets", red, 0, y, 9.08, 3.05, 4.40, 1.95)
        for side in (-1, 1):
            for rad, col in ((0.79, gold), (0.59, red), (0.31, gold)):
                circle = sdk.cylinder(rad, 0.065, 12)
                circle.apply_transform(
                    sdk.trimesh.transformations.rotation_matrix(math.pi / 2, [0, 1, 0])
                )
                put(
                    "side_medallions",
                    col,
                    sdk.translate(circle, side * (1.58 + (1 - rad) * 0.13), y, 10.05),
                )

    # Gilded petalled bosses and wave scrolls in the two wide, painted panels.
    for sign in (-1, 1):
        for cy in (-12.0, 12.0):
            for k in range(8):
                a = math.tau * k / 8
                petal = sdk.scale(sdk.sphere(1, subdivisions=1), 0.060, 0.114, 0.083)
                put(
                    "gilded_petals",
                    gold,
                    sdk.translate(
                        petal,
                        sign * 1.74,
                        cy + 0.46 * math.cos(a),
                        10.05 + 0.46 * math.sin(a),
                    ),
                )
        for cy in (-5.6, -2.8, 0.0, 2.8, 5.6):
            t = np.linspace(-1, 1, 17)
            line = [
                (sign * 1.851, cy + k * 0.62, 9.15 + 0.12 * math.sin(math.pi * k))
                for k in t
            ]
            put("painted_scrolls", cream, sdk.tube(line, 0.041, 6))
    for y in (-16.4, -7.15, 7.15, 16.4):
        for sign in (-1, 1):
            block(
                "grazing_lamp_cases", "#514c40", sign * 2.04, y, 0.37, 0.31, 0.55, 0.15
            )
            block(
                "grazing_lamp_faces",
                "#ecd4a6",
                sign * 2.06,
                y,
                0.52,
                0.22,
                0.39,
                0.035,
                "sign",
            )

    for y, width, level, rise in (
        (0, 16.6, 12.28, 2.45),
        (-12, 5.25, 11.38, 1.40),
        (12, 5.25, 11.38, 1.40),
        (-17, 3.4, 9.32, 1.06),
        (17, 3.4, 9.32, 1.06),
        (-8.95, 2.75, 9.00, 0.76),
        (8.95, 2.75, 9.00, 0.76),
    ):
        block("eave_fascia", teal, 0, y, level - 0.57, 3.68, width, 0.60)
        for cy in np.arange(y - width / 2 + 0.34, y + width / 2, 0.82):
            for side in (-1, 1):
                for step in range(3):
                    block(
                        "corbel_steps",
                        cream if step == 1 else blue,
                        side * (1.59 + step * 0.13),
                        cy,
                        level - 0.50 + step * 0.13,
                        0.68 + step * 0.14,
                        0.28 + step * 0.14,
                        0.14,
                    )
        roof = sdk.rotate_z(
            shape_tile_roof(
                width,
                3.9,
                rise,
                form="hip",
                overhang=0.86,
                upturn=0.62,
                detail=2,
                ridge_size=0.17,
            ),
            90,
        )
        put("roof_tiles", tile, sdk.translate(roof, 0, y, level), "roof")
        put(
            "lit_ridge",
            "#b7bba0",
            sdk.box(0.18, max(0.75, width - 3.5), 0.14, (0, y, level + rise + 0.08)),
            "roof",
        )

    # Preserve the differing shades within multi-colour batches in the building and interchange exports.
    for (name, color, kind), meshes in parts.items():
        key = name if name not in b.parts else name + "_" + color[1:]
        b.add(key, sdk.rotate_z(sdk.merge(meshes), angle), sdk.hex_color(color), kind)
    east = np.array([math.cos(math.radians(angle)), math.sin(math.radians(angle))])
    north = np.array([-east[1], east[0]])
    b.facade_lamps = [
        [*(side * 2.4 * east + y * north), 0.64, 41]
        for side in (-1, 1)
        for y in (-16.4, -7.15, 7.15, 16.4)
    ]
    b.lettering = [
        {
            "text": "重庆市人民大礼堂",
            "at": [*(side * 1.65 * east), 10.53],
            "normal": (side * east).tolist(),
            "width": 13.7,
            "height": 1.81,
            "ink": "#f4d58b",
            "typeface": "serif",
            "inkGlow": 0.71,
        }
        for side in (-1, 1)
    ]
    return b


def run_tests(b):
    assert len(b.lettering) == 2 and 14 < b.bounds()[1][2] < 16
    assert b.parts["painted_beams"].mesh.bounds[0, 2] > 7
