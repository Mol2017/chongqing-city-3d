"""Haike Yingzhou's three river-facing apartment towers, following their individual map outlines.

The recessed balconies, glazed wings, duplex terraces and drum above the lift core
follow the site photograph and drawings discussed in Guangdong Landscape Architecture
(2024, no. 3, fig. 11). The lighting arrangement is a design for this scene.
"""

import numpy as np
from shapely.geometry import Point, Polygon

from cityagent import sdk
from cityagent.sdk import hex_color

# The shared garden is the roof of mapped podium w748940001 (ground 190.30 m + 11.10 m).
PODIUM_DECK_ELEVATION = 201.40


def _quad(edge, start, end, z0, out0, z1, out1):
    return sdk.mesh_from(
        [
            edge.point(start, z0, out0),
            edge.point(end, z0, out0),
            edge.point(end, z1, out1),
            edge.point(start, z1, out1),
        ],
        [(0, 1, 2), (0, 2, 3)],
    )


def _envelope(building, footprint, bottom, top, storeys, name):
    edges = sdk.Zone(name, footprint, bottom, top).edges(simplify=0)
    glass, doors, piers, balconies, guards, lights = [], [], [], [], [], []
    for edge in edges:
        length = edge.length
        mid = edge.point(length / 2, 0)
        cut_face = name == "penthouses" and abs(mid[1] - (0.14 * mid[0] - 4)) < 0.12
        gallery = length > 8 and (abs(edge.normal[1]) > 0.4 or cut_face)
        bay_count = max(1, round(length / (4.1 if gallery else 3.25)))
        width = length / bay_count
        for bay in range(bay_count):
            margin = 0.20 if length > 5 else 0.09
            pane = sdk.wall_panel(
                edge, bay * width + margin, (bay + 1) * width - margin, bottom + 0.12, top - 0.20, 0.075
            )
            # Carry window-local coordinates through the welded district mesh. A curved
            # wing has facets too narrow to infer a stable room ID from screen derivatives.
            room = (1024 if name == "penthouses" else 0) + edge.index * 16 + bay
            sashes = max(1, min(4, round((width - 2 * margin) / 1.25)))
            for vertex in pane.vertices:
                right = int(np.dot(vertex[:2] - edge.origin, edge.direction) > (bay + 0.5) * width)
                building.window_bays[tuple(vertex.round(3))] = (right, room, sashes)
            (doors if gallery else glass).append(pane)
        if length > 6:
            piers.append(sdk.wall_slab(edge, 0.08, 0.46, bottom, top, 0.29))
            # A few shielded vertical slots accent the wing tips, with a dark break at each joint.
            if edge.normal[0] > 0.3 and not cut_face:
                for low, high in (
                    (bottom + 1.1, bottom + (top - bottom) * 0.55),
                    (bottom + (top - bottom) * 0.55 + 1.3, top - 0.9),
                ):
                    lights.append(sdk.wall_panel(edge, 0.14, 0.36, low, high, 0.306))
        if gallery:
            for i, floor in enumerate(storeys):
                z = floor.z0
                if z < bottom + 0.1 or z > top - 0.9:
                    continue
                start, end = 0.26, length - 0.26
                depth = 0.94 if mid[0] > 0 else 0.68
                # Tread, fascia, and the open-sided balcony's recessed balustrade.
                balconies.extend(
                    (
                        _quad(edge, start, end, z + 0.10, -0.04, z + 0.10, depth),
                        _quad(edge, start, end, z - 0.15, depth, z + 0.10, depth),
                    )
                )
                guards.append(_quad(edge, start, end, z + 0.10, depth - 0.08, z + 0.91, depth - 0.08))
                if i % 2 == 0 or name == "penthouses":
                    balconies.append(_quad(edge, start, end, z + 0.91, depth - 0.08, z + 0.99, depth - 0.08))
    building.add(name + "_bay_windows", glass, hex_color("#799794"), "window")
    if doors:
        building.add(name + "_balcony_doors", doors, hex_color("#586f70"), "glass")
    building.add(name + "_piers", piers, hex_color("#c5c2af"), "column")
    if balconies:
        building.add(name + "_slabs", balconies, hex_color("#c4c5b7"), "balcony")
        building.add(name + "_rails", guards, hex_color("#69837f"), "balcony")
    if lights:
        building.add(name + "_pier_slots", lights, hex_color("#ad9775"), "sign")


def _terrace(building, deck, z, name, fixture_positions):
    rails, caps, lamps, posts = [], [], [], []
    edges = sdk.Zone(name, deck, z, z + 1.12).edges(simplify=0)
    for edge in edges:
        length = edge.length
        rails.append(sdk.wall_panel(edge, 0, length, z + 0.10, z + 0.99, -0.12))
        caps.append(sdk.wall_panel(edge, 0, length, z + 0.99, z + 1.10, -0.12))
        posts.append(sdk.wall_slab(edge, 0, 0.13, z, z + 1.09, 0.04, 0.20))
        # Integrated rail lights are interrupted at the posts; only the outward bays are fitted.
        if edge.normal[0] > 0.22 and length > 2:
            lamps.append(sdk.wall_panel(edge, 0.24, length - 0.24, z + 0.17, z + 0.32, -0.10))
    building.add(name + "_balustrade", rails, hex_color("#718480"), "balcony")
    building.add(name + "_handrails", caps + posts, hex_color("#bec1b1"), "structure")
    if lamps:
        building.add(name + "_rail_lamps", lamps, hex_color("#e2c29a"), "sign")
    beds, shrubs = [], []
    for x, y in fixture_positions:
        if not deck.contains(Point(x, y).buffer(1.35)):
            continue
        beds.append(sdk.box(2.3, 1.7, 0.48, (x, y, z + 0.24)))
        shrubs.append(sdk.scale(sdk.sphere(1.0, (x, y, z + 1.0), 1), 1.02, 0.79, 0.70, about=(x, y, z + 1.0)))
    if beds:
        building.add(name + "_planters", beds, hex_color("#867f6f"), "balcony")
        building.add(name + "_shrubs", shrubs, hex_color("#536956"), "ornament")


def _entrance(building, z):
    edge = sdk.Edge(np.array([17.2, -3.8]), np.array([0.0, 1.0]), np.array([1.0, 0.0]), 7.6, 0)
    building.add("garden_landing", sdk.box(6.6, 10, 0.34, (18.4, 0, z - 0.14)), hex_color("#ada693"), "floor")
    building.add(
        "garden_step", sdk.box(1.15, 9.5, 0.15, (22.16, 0, z - 0.145)), hex_color("#b3ab99"), "floor"
    )
    building.add("entrance_recess", sdk.box(3.8, 8.1, 4.15, (15.34, 0, z + 2.06)), hex_color("#766f60"))
    building.add(
        "entrance_glazing",
        sdk.wall_panel(edge, 0.36, 7.24, z + 0.14, z + 3.76, 0.08),
        hex_color("#718582"),
        "glass",
    )
    metal = [
        sdk.wall_slab(edge, u - 0.055, u + 0.055, z + 0.09, z + 3.94, 0.16)
        for u in (0.32, 2.45, 3.8, 5.15, 7.28)
    ]
    metal += [sdk.wall_slab(edge, 0.27, 7.33, z + 2.70, z + 2.82, 0.16)]
    building.add("entrance_frames", metal, hex_color("#777b72"), "structure")
    canopy_z = z + 4.18
    building.add(
        "entrance_canopy", sdk.box(4.6, 9.1, 0.35, (18.75, 0, canopy_z)), hex_color("#b3ab98"), "roof"
    )
    lights = []
    for y in (-2.65, 0, 2.65):
        lights.append(sdk.cylinder(0.18, 0.065, 12, (19.93, y, canopy_z - 0.22)))
        building.facade_lamps.append((19.93, y, canopy_z - 0.23, 8.5))
    building.add("entrance_downlights", lights, hex_color("#f4e1c2"), "sign")


def build_tower(spec):
    building = sdk.Building(spec)
    zone = building.zone("main")
    floors, shape = zone.storeys, zone.polygon
    base, top = zone.base, zone.top
    shoulder, high_roof = floors[-8].z0, floors[-3].z0
    # The south wing stops first. Its exposed roof is the garden of the upper duplexes.
    north = Polygon([(-60, -12.4), (60, 4.4), (60, 65), (-60, 65)])
    upper = shape.intersection(north)
    terrace = shape.difference(north)
    building.facade_levels = (base, floors[0].height)
    building.facade_lamps = []
    building.window_bays = {}
    building.add(
        "transfer_base", sdk.extrude(zone.inset(1.45), base + 0.16), hex_color("#91887a"), "structure"
    )
    building.add("apartment_shell", sdk.extrude(shape, shoulder - base, base), hex_color("#adb1a6"))
    building.add("duplex_shell", sdk.extrude(upper, high_roof - shoulder, shoulder), hex_color("#aeb5a9"))
    _envelope(building, shape, base + 0.16, shoulder, floors, "apartments")
    _envelope(building, upper, shoulder, high_roof, floors, "penthouses")

    _terrace(
        building, terrace, shoulder, "duplex_garden", [(-12, -18), (-9, -14), (10, -16), (14, -13), (6, -9)]
    )
    _terrace(building, upper, high_roof, "roof_garden", [(-15, 19), (13, 13), (17, 10), (-13, 11)])
    # The pale lift drum emerges behind the last glazed storey in the riverside elevation.
    cx, cy = -4.0, 5.25
    drum = Polygon(sdk.ring(6.85, 5.20, n=32, center=(cx, cy)))
    building.add("drum_base", sdk.extrude(drum.buffer(0.35), 0.60, high_roof), hex_color("#a1aaa3"), "roof")
    building.add(
        "rooftop_lantern",
        sdk.extrude(drum, top - high_roof - 0.72, high_roof + 0.60),
        hex_color("#c7c8b8"),
        "equipment",
    )
    building.add(
        "drum_coping", sdk.extrude(drum.buffer(0.16), 0.26, top - 0.26), hex_color("#c6c7b9"), "roof"
    )
    joints, rim, grilles = [], [], []
    for edge in sdk.Zone("screen", drum, high_roof, top).edges(simplify=0):
        if edge.index % 2 == 0:
            joints.append(sdk.wall_panel(edge, 0, 0.10, high_roof + 0.68, top - 0.26, 0.035))
        rim.append(sdk.wall_panel(edge, 0.04, edge.length - 0.04, top - 0.36, top - 0.21, 0.055))
        if edge.index % 8 in (0, 1, 2, 3):
            for level in (top - 2.0, top - 1.58, top - 1.16):
                grilles.append(sdk.wall_panel(edge, 0.03, edge.length - 0.03, level, level + 0.19, 0.045))
    building.add("screen_stiles", joints, hex_color("#969c93"), "structure")
    building.add("screen_vents", grilles, hex_color("#6d7875"), "equipment")
    building.add("lantern_lip", rim, hex_color("#d8c2a1"), "sign")
    for dx, dy in ((6.8, 1.8), (-5.9, 3.4), (-1.9, -5.1)):
        building.facade_lamps.append((cx + dx, cy + dy, high_roof + 0.78, 5.5))
    _entrance(building, PODIUM_DECK_ELEVATION - spec["site"]["ground_z"] + 0.22)
    return building


def verify_tower(building):
    zone = building.zone("main")
    assert building.parts["apartments_bay_windows"].mesh.bounds[0, 2] > zone.base
    assert (
        building.parts["duplex_garden_balustrade"].mesh.bounds[1, 2]
        < building.parts["roof_garden_balustrade"].mesh.bounds[0, 2]
    )
    assert building.parts["entrance_downlights"].mesh.bounds[0, 2] < zone.base + 4.2
    assert abs(building.bounds()[1][2] - zone.top) < 0.02
    assert len(building.facade_lamps) == 6
    assert building.triangle_count() <= 6000
