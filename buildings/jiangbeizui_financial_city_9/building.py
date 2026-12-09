"""Four B01 riverfront towers, including the hotel's open sky terrace and folded crown."""

import numpy as np

from cityagent import sdk


def add_podium(b):
    z = b.zone("podium")
    foot = b.spec["site"]["foundation"]
    b.add(
        "terrace_plinth",
        sdk.extrude(z.polygon, z.top - foot, foot),
        sdk.hex_color("#817c73"),
        "wall",
    )
    bays, ledges, deck = [], [], []
    for edge in z.edges(6):
        divisions = np.linspace(
            0.3, edge.length - 0.3, max(2, round(edge.length / 6) + 1)
        )
        for a, c in zip(divisions[:-1], divisions[1:]):
            bays.append(
                sdk.wall_panel(
                    edge, a + 0.22, c - 0.22, z.top - 4.35, z.top - 0.72, 0.09
                )
            )
        ledges.append(
            sdk.wall_slab(edge, 0, edge.length, z.top - 0.63, z.top - 0.33, 0.65)
        )
        deck.append(sdk.wall_slab(edge, 0, edge.length, z.top, z.top + 0.76, 0.22))
    b.add("retail_storefront", bays, sdk.hex_color("#54676b"), "glass")
    b.add("shopfront_lintels", ledges, sdk.hex_color("#b4aa92"), "wall")
    b.add("terrace_parapets", deck, sdk.hex_color("#aaa49a"), "wall")


def add_tower(b, name, hotel=False):
    z = b.zone(name)
    base = b.zone("podium").top - 0.1
    roof = z.top - (24.2 if hotel else 2.5)
    b.add(
        name + "_glass",
        sdk.extrude(z.polygon, roof - base, base),
        sdk.hex_color("#4e646b" if hotel else "#657a83"),
        "glass",
    )
    fins, spandrels = [], []
    for edge in z.edges(1):
        divisions = max(2, round(edge.length / (3.05 if hotel else 3.5)))
        for u in np.linspace(0.24, edge.length - 0.24, divisions + 1):
            fins.append(sdk.wall_slab(edge, u - 0.12, u + 0.12, base, roof, 0.29))
        for floor in z.storeys:
            if base + 0.6 < floor.z1 < roof:
                spandrels.append(
                    sdk.wall_slab(
                        edge, 0.01, edge.length - 0.01, floor.z1 - 0.36, floor.z1, 0.18
                    )
                )
    b.add(name + "_fins", fins, sdk.hex_color("#9caeb1"), "ornament")
    b.add(name + "_floor_edges", spandrels, sdk.hex_color("#708186"), "wall")
    if not hotel:
        top = z.polygon.difference(z.inset(0.65))
        b.add(
            name + "_roof_screen",
            sdk.extrude(top, z.top - roof, roof),
            sdk.hex_color("#a6afb1"),
            "structure",
        )
        b.add(
            name + "_plantroom",
            sdk.extrude(z.inset(4.5), 1.75, roof),
            sdk.hex_color("#828c8d"),
            "equipment",
        )


def add_hotel_crown(b):
    hotel = b.zone("hotel")
    deck = hotel.top - 24.2
    b.add(
        "sky_terrace",
        sdk.extrude(hotel.polygon, 0.45, deck),
        sdk.hex_color("#b1a895"),
        "roof",
    )
    inset = hotel.inset(4.8)
    b.add(
        "terrace_lounge",
        sdk.extrude(inset, 5.9, deck + 0.35),
        sdk.hex_color("#556268"),
        "glass",
    )
    # Draw the crown inward at terrace level, then flare outward to the bevelled roof.
    # Matching rings keep the eight corner bevels aligned up the faceted envelope.
    outer = np.asarray(hotel.polygon.exterior.coords)[:-1, :2]
    centre = np.asarray(hotel.polygon.centroid.coords[0])
    inner = centre + (outer - centre) * [0.77, 0.77]
    rim = hotel.top - 5.4
    b.add(
        "crown_lantern_glass",
        sdk.loft([(inner, deck + 5.8), (outer, rim)]),
        sdk.hex_color("#85999e"),
        "glass",
    )
    structure, mullions, handrails = [], [], []
    for i, a in enumerate(outer):
        j = (i + 1) % len(outer)
        end = outer[j]
        count = max(1, round(np.linalg.norm(end - a) / 11))
        for t in np.arange(count) / count:
            high = a + (end - a) * t
            low = inner[i] + (inner[j] - inner[i]) * (t + 0.5 / count)
            high_end = high + (end - a) / count
            structure.extend(
                [
                    sdk.beam([*low, deck + 5.8], [*high, rim], 0.32),
                    sdk.beam([*low, deck + 5.8], [*high_end, rim], 0.32),
                ]
            )
            mullions.append(sdk.beam([*low, deck + 0.32], [*low, deck + 5.82], 0.24))
        handrails.append(sdk.beam([*a, deck + 1.21], [*end, deck + 1.21], 0.16))
        count = max(1, round(np.linalg.norm(end - a) / 3.2))
        for t in np.arange(count) / count:
            q = a + (end - a) * t
            mullions.append(sdk.beam([*q, deck + 0.38], [*q, deck + 1.24], 0.11))
    b.add("diagonal_crown_steel", structure, sdk.hex_color("#c1c9c7"), "structure")
    b.add("terrace_posts", mullions, sdk.hex_color("#919a98"), "structure")
    b.add("terrace_handrails", handrails, sdk.hex_color("#c0bbb0"), "ornament")
    # Individual hipped roof lights follow the contractor's roof view. Clip the
    # perimeter cells at the chamfers to keep the fold line inside the tower outline.
    xmin, ymin, xmax, ymax = hotel.polygon.bounds
    xs, ys = np.linspace(xmin, xmax, 6), np.linspace(ymin, ymax, 5)
    panels, ridges = [], []
    for x0, x1 in zip(xs[:-1], xs[1:]):
        for y0, y1 in zip(ys[:-1], ys[1:]):
            cell = sdk.Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]).intersection(
                hotel.polygon
            )
            ring = np.asarray(cell.exterior.coords)[:-1]
            peak = np.array([*cell.centroid.coords[0], hotel.top])
            n = len(ring)
            vertices = np.vstack((np.column_stack((ring, np.full(n, rim))), peak))
            panels.append(
                sdk.mesh_from(vertices, [(k, (k + 1) % n, n) for k in range(n)])
            )
            ridge_tip = peak - [0, 0, .09]
            ridges.extend(sdk.beam([*p, rim], ridge_tip, .16) for p in ring)
    b.add("diamond_roof", panels, sdk.hex_color("#a7b6b7"), "glass")
    b.add("roof_ribs", ridges, sdk.hex_color("#c8cbc4"), "ornament")


def build_building(spec):
    b = sdk.Building(spec)
    add_podium(b)
    for name in ("t1", "t2", "t3", "hotel"):
        add_tower(b, name, name == "hotel")
    add_hotel_crown(b)
    return b


def run_tests(b):
    for name, height, count in [
        ("t1", 93.55, 19),
        ("t2", 93.55, 19),
        ("t3", 137.65, 29),
        ("hotel", 199.95, 44),
    ]:
        z = b.zone(name)
        assert len(z.storeys) == count and abs(z.top - height) < 0.02
        assert b.zone("podium").polygon.covers(z.polygon)
    assert abs(b.parts["diamond_roof"].mesh.bounds[1, 2] - 199.95) < 0.01
