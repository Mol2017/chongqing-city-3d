"""Estimated finishes on mapped elevated buildings. All elevations in site metres."""

import math
import numpy as np
from .. import sdk
from .district import _panels

TOWERS = ("r12814137", "r12814138", "r12814139")
PODIUM = "w951637956"
WALKWAY = "w1432254169"


def tower(spec, deck):
    """Keep each roof datum, seat the lowest occupied floor on the shared slab."""
    b = sdk.Building(spec)
    z = b.zone("main")
    base = deck - spec["site"]["ground_z"]
    pitch = (z.top - base - 0.65) / len(z.storeys)
    levels = base + np.arange(len(z.storeys)) * pitch
    b.facade_levels = (base, pitch)
    b.add("porcelain", sdk.extrude(z.polygon, z.top - base - 0.36, base), sdk.hex_color("#c9bca2"))
    b.add(
        "coping",
        sdk.extrude(z.polygon.buffer(0.19, join_style=2), 0.36, z.top - 0.36),
        sdk.hex_color("#88796a"),
        "roof",
    )
    glazing, fins, trim, slabs, grilles, shades = [], [], [], [], [], []
    for e in z.edges(min_length=1.9, simplify=0):
        w = e.length
        bays = max(1, int(round(w / 2.9)))
        centres = (np.arange(bays) + 0.5) * w / bays
        half = 0.36 * w / bays
        # Keep the square stair lights distinct from the wider living rooms.
        if w < 3.4:
            glazing.append(_panels(e, [0.32 * w], [0.68 * w], levels + 1.15, levels + 2.12, 0.07))
            continue
        glazing.append(
            _panels(e, centres - half, centres + half, levels + 0.72, levels + pitch - 0.38, 0.075)
        )
        trim.append(
            _panels(e, centres - 0.046, centres + 0.046, levels + 0.72, levels + pitch - 0.38, 0.11)
        )
        if w >= 6.5:
            fins.extend(sdk.wall_slab(e, x, x + 0.25, base, z.top - 0.36, 0.26) for x in (0.08, w - 0.33))
            slabs.append(_panels(e, [0.27], [w - 0.27], levels + 0.05, levels + 0.29, 0.18))
            # Projecting enclosed balcony, dark metal base and horizontal louvres.
            a, c = centres[0] - half, centres[0] + half
            for f in levels:
                slabs.append(sdk.wall_slab(e, a - 0.09, c + 0.09, f + 0.16, f + 0.34, 0.63))
            shades.append(_panels(e, [a], [c], levels + 0.34, levels + 1.06, 0.615))
            trim.append(
                _panels(e, [a - 0.06, c - 0.04], [a + 0.04, c + 0.06], levels + 0.33, levels + 1.12, 0.63)
            )
            if bays > 1:
                grilles.append(
                    _panels(
                        e, [centres[-1] - 0.55], [centres[-1] + 0.55], levels + 0.14, levels + 0.64, 0.135
                    )
                )
                for h in (0.23, 0.36, 0.49):
                    trim.append(
                        _panels(
                            e,
                            [centres[-1] - 0.55],
                            [centres[-1] + 0.55],
                            levels + h,
                            levels + h + 0.035,
                            0.15,
                        )
                    )
        elif w > 4.2:
            fins.append(sdk.wall_slab(e, 0.08, 0.45, base, z.top - 0.36, 0.14))
    for name, parts, col, kind in [
        ("windows", glazing, "#507280", "window"),
        ("piers", fins, "#9b654d", "wall"),
        ("metal", trim, "#ede0c2", "structure"),
        ("balconies", slabs, "#a48d77", "balcony"),
        ("vents", grilles, "#675b50", "equipment"),
        ("rails", shades, "#486061", "balcony"),
    ]:
        if parts:
            b.add(name, parts, sdk.hex_color(col), kind)
    for i, (x, y) in enumerate([(-5, 2), (4, -3)]):
        b.add(
            f"lift_{i}",
            sdk.box(4.3, 4.0, 2.2, (x, y, z.top + 1.08)),
            sdk.hex_color("#b0a18d"),
            "equipment",
        )
        b.add(f"cap_{i}", sdk.box(4.6, 4.3, 0.22, (x, y, z.top + 2.2)), sdk.hex_color("#70685c"), "roof")
    return b


def walkway(spec, traffic):
    """Follow the four corners of the mapped crossing, including the flared end."""
    b = sdk.Building(spec)
    zone = b.zone("main")
    a, c, d, e = np.array(zone.polygon.exterior.coords)[:4]
    # Identify opposite ends irrespective of winding and of the first vertex.
    if np.linalg.norm(a - c) < np.linalg.norm(c - d):
        a, c, d, e = c, d, e, a
    # The original ground datum is on the lower bank. Use the highest lane
    # under the footprint (with a margin for the spacing between samples).
    footprint = zone.polygon.buffer(3)
    ox, oy = spec["site"]["origin"]
    from shapely.geometry import Point

    lane_z = max(
        (
            p[2]
            for route in traffic
            for p in route["points"]
            if abs(p[0] - ox) < 35
            and abs(p[1] - oy) < 18
            and footprint.covers(Point(p[0] - ox, p[1] - oy))
        ),
        default=spec["site"]["terrain_range"][1],
    )
    rise = lane_z - spec["site"]["ground_z"]
    base, top = zone.base + rise, zone.top + rise
    b.deck_z = lane_z + zone.base + 0.46

    def point(t, f, z):
        p = (1 - f) * ((1 - t) * a + t * c) + f * ((1 - t) * e + t * d)
        return [*p, z]

    def bar(t1, f1, h1, t2, f2, h2, width, depth=None):
        return sdk.beam(point(t1, f1, h1), point(t2, f2, h2), width, depth)

    for name, z, h, color in [("soffit", base, 0.46, "#796d5d"), ("roof", top - 0.18, 0.18, "#687679")]:
        b.add(name, sdk.extrude(zone.polygon, h, z), sdk.hex_color(color), "structure")
    ribs, frames, panes, rails, lights, piers = [], [], [], [], [], []
    for t in np.linspace(0, 1, 17):
        ribs.append(bar(t, 0, base + 0.09, t, 1, base + 0.09, 0.24, 0.33))
        for f in (0, 1):
            frames.append(bar(t, f, base + 0.38, t, f, top, 0.145))
    for side in (0, 1):
        for z in (base + 0.51, base + 1.34, top - 0.37):
            rails.append(bar(0, side, z, 1, side, z, 0.19, 0.21))
        for i in range(8):
            x, y = i / 8, (i + 1) / 8
            u, v = (base + 0.55, top - 0.33) if i % 2 == 0 else (top - 0.33, base + 0.55)
            frames.append(bar(x, side, u, y, side, v, 0.18))
            f = 0.015 if side == 0 else 0.985
            panes.append(
                sdk.mesh_from(
                    np.array(
                        [
                            point(t, f, z)
                            for t, z in [
                                (x, base + 0.42),
                                (y, base + 0.42),
                                (y, top - 0.16),
                                (x, top - 0.16),
                            ]
                        ]
                    ),
                    np.array([[0, 1, 2], [0, 2, 3]]),
                )
            )
            lights.append(bar(x + 0.015, side, top - 0.54, y - 0.015, side, top - 0.54, 0.058))
    for t in (0.035, 0.965):
        for f in (0.16, 0.84):
            piers.append(bar(t, f, -1.0, t, f, base + 0.20, 0.9))
        piers.append(bar(t, 0, base - 0.15, t, 1, base - 0.15, 0.74, 0.52))
    for name, parts, col, semantic in [
        ("piers", piers, "#a3937e", "column"),
        ("ribs", ribs, "#554e44", "structure"),
        ("bronze", frames, "#a85432", "structure"),
        ("trim", rails, "#e2c08d", "structure"),
        ("glazing", panes, "#446d77", "glass"),
        ("canopy_lights", lights, "#ffd491", "sign"),
    ]:
        b.add(name, parts, sdk.hex_color(col), semantic)
    return b


def podium(spec, deck):
    """Expose shop levels on the downhill face and meet the uphill lane at the roof."""
    b = sdk.Building(spec)
    z = b.zone("main")
    h = deck - spec["site"]["ground_z"]
    b.add("retaining", sdk.extrude(z.polygon, h - 0.4, -0.28), sdk.hex_color("#93745b"))
    b.add(
        "terrace",
        sdk.extrude(z.polygon.buffer(0.24, join_style=2), 0.71, h - 0.71),
        sdk.hex_color("#aaa18a"),
        "roof",
    )
    glazing, fins, lintels, shops = [], [], [], []
    for e in z.edges(simplify=0):
        n = round(e.length / 4.3)
        pitch = e.length / n
        u = np.arange(n) * pitch
        floors = np.linspace(0.0, h - 0.75, 6)
        glazing.append(
            _panels(e, u + 0.36, u + pitch - 0.36, floors[1:-1] + 0.85, floors[2:] - 0.6, 0.08)
        )
        shops.append(_panels(e, u + 0.36, u + pitch - 0.36, [0.1], [floors[1] - 0.68], 0.08))
        for t in u:
            fins.append(sdk.wall_slab(e, t, t + 0.32, 0, h - 0.22, 0.37))
        for f in floors[1:]:
            lintels.append(sdk.wall_slab(e, 0, e.length, f - 0.4, f, 0.67))
        lintels.append(sdk.wall_slab(e, 0, e.length, floors[1] - 0.5, floors[1] - 0.32, 1.58))
        parapet = sdk.wall_slab(e, 0, e.length, h, h + 0.77, 0.12)
        b.add(f"parapet_{e.index}", parapet, sdk.hex_color("#ada18e"), "structure")
    for name, parts, stone, kind in [
        ("shops_storefront", shops, "#4c6568", "glass"),
        ("windows", glazing, "#405360", "window"),
        ("columns", fins, "#ac8e6c", "column"),
        ("bands", lintels, "#d8c6a4", "structure"),
    ]:
        b.add(name, parts, sdk.hex_color(stone), kind)
    return b


def bank_garden(model, xy_grade):
    """Small stepped public terrace east of the Taichang Road crossing.

    The two landings follow the estimated bridge floor and hillside surface.
    Planting and furniture are illustrative, not additional map footprints.
    """
    from collections import defaultdict

    origin = np.array([*model.spec["site"]["origin"], model.spec["site"]["ground_z"]])
    parts = defaultdict(list)

    def add(color, mesh, kind="structure"):
        parts[color, kind].append(mesh.apply_translation(-origin))

    def box(x, y, top, l, w, height, color, kind="structure"):
        add(color, sdk.box(l, w, height, (x, y, top - height / 2)), kind)

    def beam(a, b, d, color):
        add(color, sdk.beam(a, b, d))

    def handrail(a, b):
        a, b = np.array(a), np.array(b)
        for dz in (0.5, 1.02):
            beam(a + [0, 0, dz], b + [0, 0, dz], 0.083, "#423e32")
        for p in np.linspace(a, b, max(2, math.ceil(np.linalg.norm(b - a) / 1.25) + 1)):
            beam(p - [0, 0, 0.22], p + [0, 0, 1.04], 0.072, "#494b3f")

    # An enclosed lift at the west end connects down to the shopping podium.
    datum = model.deck_z
    box(380.4, 2304.6, datum + 4.1, 5.6, 6.2, 15, "#8c745b")
    box(380.4, 2304.6, datum + 4.3, 6.0, 6.6, 0.25, "#68594b")
    for side in (-1, 1):
        for j in range(3):
            box(378.8 + j * 1.57, 2304.6 + side * 3.12, datum + 3.3, 1.32, 0.12, 9.65, "#355563", "glass")
    box(382.7, 2305.5, datum, 4.8, 4.2, 1, "#847660")
    box(383.23, 2305.65, datum + 2.75, 0.14, 2.25, 2.75, "#726f64")
    # Climb the east bank, with a level landing between flights.
    x, start_y = 421.6, 2290.0
    start_z = xy_grade(x, start_y) + 0.34
    # A paved approach follows the contour and turns down to the pavement.
    for row in range(9):
        for column in range(5):
            pale = ("#b4a790", "#ac9e88", "#b0a28c")[(row * 3 + column * 7 + row // 2) % 3]
            box(x + (column - 2) * 0.76, 2289.45 - 1.1 * row, start_z, 0.752, 1.09, 2.1, pale)
    for i in range(8):
        box(419.45 - i * 0.58, 2283.4, start_z - (i + 1) * 0.126, 0.582, 3.8, 3.0, "#a59885")
    box(420.95, 2310.5, datum, 6.1, 5.0, 6.2, "#877665")
    handrail([423.42, 2308, datum], [423.42, 2312.85, datum])
    handrail([423.42, 2312.85, datum], [418.7, 2312.85, datum])
    riser = (datum - start_z) / 21
    for flight in range(3):
        y0 = start_y + 6 * flight
        z0 = start_z + flight * 7 * riser
        for i in range(7):
            y = y0 + 0.55 * (i + 0.5)
            z = z0 + riser * (i + 1)
            box(x, y, z, 3.8, 0.552, 6.0, "#aa9980")
            box(x, y - 0.23, z + 0.008, 3.8, 0.083, 0.035, "#e4cea5")
        z1 = z0 + 7 * riser
        box(x, y0 + 4.925, z1, 3.8, 2.15, 6.0, "#a59885")
        for side in (-1, 1):
            sx = x + side * 1.81
            handrail([sx, y0, z0], [sx, y0 + 3.85, z1])
            handrail([sx, y0 + 3.85, z1], [sx, y0 + 6, z1])
            # Shallow terraced beds, dressed with a projecting stone lip.
            sx = x + side * 2.55
            box(sx, y0 + 2.93, z1 - 0.32, 1.28, 5.82, 5.5, "#85745f")
            box(sx, y0 + 2.93, z1 - 0.24, 1.31, 5.84, 0.12, "#bcab8b")
            box(sx, y0 + 2.93, z1 - 0.14, 1.06, 5.56, 0.11, "#57703a")
            for k in range(7):
                shrub = sdk.sphere(1, subdivisions=1)
                shrub.apply_scale([0.53, 0.63, 0.37 + 0.09 * math.sin(k)])
                add(
                    ("#5d793b", "#749043", "#567437")[k % 3],
                    shrub.apply_translation([sx, y0 + 0.5 + k * 0.8, z1 - 0.1]),
                )
    # Broad, layered ficus crowns, branching above head height.
    rng = np.random.default_rng(114)
    shade = ("#415b38", "#516b3c", "#355335", "#667845", "#4b6438")
    for k, (x, y, r) in enumerate(
        [
            (415, 2277, 3.1),
            (415, 2285, 3.5),
            (427, 2296, 4.3),
            (434, 2302, 4.0),
            (440, 2294, 3.5),
            (425, 2317, 3.9),
            (433, 2321, 4.1),
            (420, 2330, 3.3),
            (413, 2328, 3.4),
        ]
    ):
        ground = xy_grade(x, y)
        box(x, y, ground + 0.39, 3.1, 3.1, 1.6, "#806950")
        box(x, y, ground + 0.49, 3.21, 3.21, 0.15, "#baad91")
        box(x, y, ground + 0.51, 2.95, 2.95, 0.04, "#586a3c")
        add("#5d4a34", sdk.cylinder(0.31, 3.5, 8, (x, y, ground + 0.42)))
        for i in range(7):
            a = k + i * 2.4
            xy = np.array([math.cos(a), math.sin(a)]) * (0 if not i else r * 0.57)
            centre = np.array([x + xy[0], y + xy[1], ground + (6.2 if not i else rng.uniform(4.3, 5.6))])
            beam(np.array([x, y, ground + 2.43]), centre, 0.21, "#5d4a34")
            m = sdk.sphere(1, subdivisions=1)
            m.vertices *= rng.uniform(0.83, 1.13, (len(m.vertices), 1))
            m.apply_scale([0.63 * r, 0.58 * r, 0.42 * r])
            add(shade[(i + k) % len(shade)], m.apply_translation(centre))
    model.lamps = []
    for i in range(4):
        x, y = 423.73, start_y + i * 6
        z = start_z + (datum - start_z) * i / 3
        add("#574a38", sdk.cylinder(0.095, 8, 8, (x, y, z - 5.05)))
        model.lamps.append([x, y, round(z + 2.73, 3), 5.5])
        box(x, y, z + 2.98, 0.40, 0.40, 0.54, "#ffcb70", "sign")
        box(x, y, z + 3.11, 0.58, 0.58, 0.15, "#493826")
    for i, ((color, kind), members) in enumerate(parts.items()):
        model.add(f"garden_{i}", members, sdk.hex_color(color), kind)
