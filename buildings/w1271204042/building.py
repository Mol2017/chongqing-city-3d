"""Baoding Gate. The surveyed wall turns just east of the double-faced stone arch."""

import math

import numpy as np

from cityagent import sdk
from cityagent.skills.trad_gate import shape_arcade_bay

STONES = ("#8d8071", "#9b8f7d", "#aa9983", "#a19281", "#837e70", "#a89e89")
SPAN, HEAD, DEPTH = 2.5, 3.85, 3.95
SPRING = HEAD - SPAN / 2


def elevation_slab(points, depth, y):
    mesh = sdk.rotate(sdk.extrude(points, depth), 90, (1, 0, 0))
    return sdk.translate(mesh, 0, y + depth / 2, 0)


def build_building(spec):
    b = sdk.Building(spec)
    axis = np.array(spec["site"]["wall_axis"])
    rng = np.random.default_rng(4042)
    joint = sdk.hex_color("#615d50")
    faces = [[] for shade in STONES]
    core, caps, rings, jambs = [], [], [], []
    end = axis[-1, 0]
    stations = [axis[0, 0], -14.5, -7.3, -3.3, 3.3, axis[2, 0], 14.6, 23.9, 32.4, end]
    courses = [10, 11, 12, 13, 12, 12, 11, 10, 9]
    pitch = 0.46
    angles = np.linspace(0, math.pi, 19)
    r = SPAN / 2
    arc = sdk.Polygon(
        [(-r - 0.49, -0.1), (r + 0.49, -0.1)]
        + [((r + 0.49) * math.cos(a), SPRING + (r + 0.49) * math.sin(a)) for a in angles]
    )
    for x0, x1, rows in zip(stations, stations[1:], courses):
        y0, y1 = np.interp([x0, x1], axis[:, 0], axis[:, 1])
        ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
        length = math.hypot(x1 - x0, y1 - y0)
        centre = (x0 + x1) / 2, (y0 + y1) / 2

        def place(m, ang=ang, centre=centre):
            return sdk.translate(sdk.rotate_z(m, ang), *centre)

        portal = x0 < 0 < x1
        height = rows * pitch
        if portal:
            core.append(place(sdk.translate(shape_arcade_bay(length, height, SPAN, HEAD, DEPTH), 0, DEPTH / 2)))
            for side in (-1, 1):
                yp = side * (DEPTH / 2 + 0.11)
                for k in range(len(angles) - 1):
                    a0, a1 = angles[k : k + 2]
                    a0 += 0.006
                    a1 -= 0.006
                    keystone = abs((a0 + a1) / 2 - math.pi / 2) < 0.18
                    r1 = r + (0.58 if keystone else 0.47)
                    p = [
                        (rr * math.cos(a), SPRING + rr * math.sin(a))
                        for rr, a in [(r, a0), (r1, a0), (r1, a1), (r, a1)]
                    ]
                    rings.append(place(elevation_slab(p, 0.29, yp)))
                for row in range(5):
                    for sign in (-1, 1):
                        jambs.append(
                            place(
                                sdk.box(
                                    0.47,
                                    0.28,
                                    SPRING / 5 - 0.018,
                                    (sign * (r + 0.235), yp, SPRING * (row + 0.5) / 5),
                                )
                            )
                        )
        else:
            core.append(place(sdk.box(length + 0.025, DEPTH, height, (0, 0, height / 2))))
        for row in range(rows):
            x = -length / 2
            while x < length / 2 - 0.04:
                block = min(rng.uniform(1.12, 1.92) * (0.62 if x == -length / 2 and row % 2 else 1), length / 2 - x)
                if block < 0.046:
                    break
                z = row * pitch + 0.014
                for side in (-1, 1):
                    yp = side * (DEPTH / 2 + 0.035)
                    shape = sdk.Polygon(
                        [
                            (x + 0.012, z),
                            (x + block - 0.012, z),
                            (x + block - 0.012, z + pitch - 0.028),
                            (x + 0.012, z + pitch - 0.028),
                        ]
                    )
                    if portal:
                        shape = shape.difference(arc)
                    for face in sdk._as_polys(shape):
                        faces[rng.integers(len(faces))].append(place(elevation_slab(face, 0.105, yp)))
                x += block
        for k in range(max(1, round(length / 1.65))):
            w = length / max(1, round(length / 1.65))
            cap = sdk.box(w - 0.025, DEPTH + 0.29, 0.26, (-length / 2 + (k + 0.5) * w, 0, height + 0.13))
            caps.append(place(cap))
    b.add("wall_core", core, joint)
    for i, stones in enumerate(faces):
        b.add(f"face_ashlar_{i}", stones, sdk.hex_color(STONES[i]), "wall")
    b.add("arch_stones", rings, sdk.hex_color("#b19e83"), "structure")
    b.add("jamb_stones", jambs, sdk.hex_color("#a99379"), "structure")
    b.add("stone_cap", caps, sdk.hex_color("#948a75"), "roof")
    angle = math.degrees(math.atan2(axis[2, 1], axis[2, 0]))
    b.add(
        "gate_tablet",
        sdk.rotate_z(sdk.box(1.94, 0.19, 0.50, (0, -2.08, 4.86)), angle),
        sdk.hex_color("#beb09a"),
        "ornament",
    )
    b.add(
        "gate_paving",
        sdk.rotate_z(sdk.box(2.48, 4.07, 0.075, (0, 0, 0.025)), angle),
        sdk.hex_color("#a39884"),
        "floor",
    )
    return b


def run_tests(b):
    assert 6.2 < b.bounds()[1][2] < 6.35
    assert b.triangle_count() < 30000
    mesh = b.parts["wall_core"].mesh
    # The ray through the whole wall must be clear below the vault and hit stone above.
    for x, z, clear in [(0, 3.70, True), (0.9, 2.5, True), (0, 4.1, False), (2.6, 1.3, False)]:
        projected = mesh.triangles[:, :, [0, 2]]
        probe = sdk.Polygon([(x - 0.002, z - 0.002), (x + 0.002, z - 0.002), (x, z + 0.002)])
        hits = any(sdk.Polygon(p).area > 0.001 and sdk.Polygon(p).intersects(probe) for p in projected)
        assert hits != clear, (x, z)
