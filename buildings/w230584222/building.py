"""Sandstone exhibition wings, the bowed glass entrance and circular roof lantern."""

import math

import numpy as np

from cityagent import sdk
from cityagent.sdk import Polygon


def build_building(spec):
    b = sdk.Building(spec)
    site = spec["site"]
    footprint = b.zone("main").polygon
    angle = math.radians(site["axis_degrees"])
    east = np.array([math.cos(angle), math.sin(angle)])
    north = np.array([-east[1], east[0]])
    front = np.asarray(site["entrance_front"])
    lateral = front @ north
    depth = front @ east

    def entry(t):
        return east * np.interp(t, lateral, depth) + north * t

    # Inset the stone shell behind the entrance glass, following the surveyed concave plan.
    glass_band = Polygon(np.vstack([front + east * 0.75, front[::-1] - east * 9.3]))
    core = footprint.difference(glass_band).buffer(0)
    b.add("sandstone_wings", sdk.extrude(core, 24.2), sdk.hex_color("#c7b396"), "wall")
    b.add(
        "entrance_slab", sdk.extrude(footprint, 0.32), sdk.hex_color("#a89e8c"), "floor"
    )
    roof = sdk._as_polys(core.buffer(-0.38))
    b.add(
        "stone_coping", sdk.extrude(core, 0.43, 24.14), sdk.hex_color("#d6c5aa"), "roof"
    )
    b.add(
        "roof_surface",
        sdk.merge([sdk.extrude(s, 0.10, 24.51) for s in roof]),
        sdk.hex_color("#a49f8c"),
        "roof",
    )
    # Stone panel joints run up the public-facing exhibition wall.
    t_values = np.linspace(lateral[0], lateral[-1], 43)
    centre = (lateral[0] + lateral[-1]) / 2
    half = (lateral[-1] - lateral[0]) / 2

    def crown(t):
        return 5.8 + 14.5 * max(0, 1 - ((t - centre) / half) ** 2) ** 0.83

    def pane(t, s):
        q = entry(t) - east * (0.28 + 8.92 * s)
        return np.array([*q, 4.30 + (crown(t) - 4.30) * s])

    panes = [[], [], []]
    rafters = []
    rails = []
    sills = []
    joints = []
    columns = []
    doors = []
    frames = []
    for k, t in enumerate(t_values):
        q = entry(t)
        rafters.append(sdk.beam(pane(t, 0), pane(t, 1), 0.145, 0.16))
        rails.append(sdk.beam([*(q - east * 0.28), 0.31], pane(t, 0), 0.105, 0.11))
        if k % 3 == 0:
            p = q - east * 8.5
            columns.append(sdk.cylinder(0.23, crown(t) - 0.42, 12, (*p, 0.30)))
            joints.append(
                sdk.beam(
                    [*(q - east * 9.22), crown(t)],
                    [*(q - east * 9.22), 24.13],
                    0.13,
                    0.08,
                )
            )
        if k == 0:
            continue
        prev = t_values[k - 1]
        for j in range(6):
            lo, hi = j / 6, (j + 1) / 6
            quad = [pane(prev, lo), pane(t, lo), pane(t, hi), pane(prev, hi)]
            panes[(k // 3 + j) % 3].append(sdk.mesh_from(quad, [[0, 1, 2], [0, 2, 3]]))
            if j < 5:
                rails.append(sdk.beam(pane(prev, hi), pane(t, hi), 0.074, 0.09))
        sills.append(sdk.beam(pane(prev, 0), pane(t, 0), 0.15, 0.18))
        p0, p1 = entry(prev) - east * 0.35, q - east * 0.35
        foot = [[*p0, 0.30], [*p1, 0.30], [*p1, 4.30], [*p0, 4.30]]
        doors.append(sdk.mesh_from(foot, [[0, 1, 2], [0, 2, 3]]))
        if abs(t - centre) < 16:
            mid = (p0 + p1) / 2
            frames.extend(
                (
                    sdk.beam([*mid, 0.32], [*mid, 3.2], 0.08, 0.09),
                    sdk.beam([*p0, 3.2], [*p1, 3.2], 0.10, 0.10),
                )
            )
    for i, (color, ms) in enumerate(zip(("#54858b", "#52828b", "#5a8d91"), panes)):
        b.add(
            ("atrium_glazing", "atrium_glazing_mid", "atrium_glazing_high")[i],
            sdk.merge(ms),
            sdk.hex_color(color),
            "glass",
        )
    for name, items, color in (
        ("atrium_mullions", rafters + rails, "#a4b8ba"),
        ("glazed_sill", sills, "#a8baba"),
        ("foyer_columns", columns, "#a8aca0"),
        ("stone_reveals", joints, "#a3937e"),
        ("door_frames", frames, "#91a5a0"),
    ):
        b.add(name, sdk.merge(items), sdk.hex_color(color), "structure")
    b.add("entrance_doors", sdk.merge(doors), sdk.hex_color("#40615f"), "glass")

    centre_xy = entry(centre) - east * 32.0

    def roof_ring(r, z):
        return np.array(sdk.ring(r, n=56, center=centre_xy)), z

    b.add(
        "lantern_drum",
        sdk.translate(sdk.cylinder(13.0, 2.55, 56), *centre_xy, 24.4),
        sdk.hex_color("#698887"),
        "wall",
    )
    circles = [
        roof_ring(r, z)
        for r, z in (
            (13.20, 26.75),
            (12.1, 27.9),
            (9.4, 29.15),
            (5.4, 30.16),
            (0.55, 30.55),
        )
    ]
    b.add("oculus_glass", sdk.loft(circles), sdk.hex_color("#528991"), "glass")
    ribs = []
    for k in range(0, 56, 2):
        ribs.append(sdk.tube([[*ring[k], z + 0.06] for ring, z in circles], 0.082, 6))
    for ring, z in circles[:-1]:
        ribs.append(
            sdk.tube([[*q, z + 0.055] for q in np.vstack([ring, ring[0]])], 0.096, 6)
        )
    b.add("lantern_ribs", sdk.merge(ribs), sdk.hex_color("#859f9e"), "ornament")
    # Narrow exhibition-wing glazing is recessed visually behind pale stone jambs.
    sides = []
    bands = []
    for edge in b.zone("main").edges():
        if (
            edge.length < 14
            or np.linalg.norm(front - edge.point(edge.length / 2)[:2], axis=1).min()
            < 12
        ):
            continue
        for z in (5.4, 11.4, 17.4):
            for u in np.arange(2, edge.length - 2, 4):
                sides.append(sdk.wall_panel(edge, u, u + 1.8, z, z + 2.5, 0.055))
            bands.append(sdk.wall_slab(edge, 0, edge.length, z - 0.50, z - 0.32, 0.09))
    if sides:
        b.add("gallery_windows", sdk.merge(sides), sdk.hex_color("#5d7373"), "window")
        b.add("stone_courses", sdk.merge(bands), sdk.hex_color("#b4a68e"), "ornament")
    q = entry(centre) - east * 0.16
    b.lettering = [
        {
            "text": "重庆中国三峡博物馆",
            "at": [*q, 3.78],
            "normal": east.tolist(),
            "width": 14.8,
            "height": 0.96,
            "ink": "#e6e8d7",
        }
    ]
    return b


def run_tests(b):
    assert b.bounds()[1][2] > 30 and b.parts["entrance_doors"].mesh.bounds[1, 2] < 5
    assert len(b.parts["atrium_glazing"].mesh.faces) > 120
