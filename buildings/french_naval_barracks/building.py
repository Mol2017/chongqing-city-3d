"""弹子石法国水师兵营旧址 | hillside courtyard, masonry galleries and Chinese gate."""

import math
import numpy as np
from cityagent.sdk import (
    Building,
    Zone,
    Polygon,
    extrude,
    hip_roof,
    wall_slab,
    tube,
    mesh_from,
    place_on_wall,
    beam,
)
from cityagent.skills.trad_gate import shape_arcade_bay, shape_arch_trim, shape_arch_panel

BRICK = (183, 162, 117)
TRIM = (200, 178, 135)
WOOD = (100, 76, 54)
SLATE = (90, 96, 94)


def gallery(b, z, depth):
    name = z.name
    core = z.inset(depth)
    b.add(name + "_core", extrude(core, z.height, z.base), (157, 140, 106))
    floors, bays, hoods, windows, rails, posts = [], [], [], [], [], []
    for s in z.storeys:
        floors.append(extrude(z.polygon.buffer(0.16, join_style=2), 0.19, s.z0))
        for e in z.edges(simplify=0):
            n = max(1, round(e.length / 3.20))
            pitch = e.length / n
            width = pitch * 0.73
            head = s.height - 0.54
            for i in range(n):
                u = (i + 0.5) * pitch
                bays.append(
                    place_on_wall(
                        shape_arcade_bay(pitch, s.height - 0.18, width, head, 0.40, pointed=0.44),
                        e,
                        u,
                        s.z0 + 0.18,
                        -0.39,
                    )
                )
                hoods.append(
                    place_on_wall(shape_arch_trim(width, head, 0.105, 0.12, pointed=0.44), e, u, s.z0 + 0.18, 0.02)
                )
                if s is not z.storeys[0]:
                    for h in (0.43, 1.10):
                        rails.append(
                            wall_slab(e, u - width / 2, u + width / 2, s.z0 + h, s.z0 + h + 0.095, 0.015, 0.11)
                        )
                    for offset in np.linspace(-width * 0.42, width * 0.42, max(3, round(width / 0.40))):
                        posts.append(
                            wall_slab(e, u + offset - 0.035, u + offset + 0.035, s.z0 + 0.24, s.z0 + 1.11, 0, 0.07)
                        )
        for e in Zone("inner", core, s.z0, s.z1).edges(min_length=1.8, simplify=0):
            for u in np.linspace(0.85, e.length - 0.85, max(1, round(e.length / 3.0))):
                windows.append(
                    place_on_wall(shape_arch_panel(0.93, 1.7, 0.055, pointed=0.31), e, u, s.z0 + 0.57, 0.02)
                )
    b.add(name + "_arcades", bays, BRICK)
    b.add(name + "_arch_trim", hoods, TRIM, "ornament")
    b.add(name + "_gallery_floors", floors, (145, 133, 111), "floor")
    b.add(name + "_inner_windows", windows, (79, 83, 70), "window")
    b.add(name + "_handrails", rails, WOOD, "balcony")
    b.add(name + "_balusters", posts, WOOD, "balcony")
    b.add(name + "_cornice", extrude(z.polygon.buffer(0.31, join_style=2), 0.29, z.top - 0.15), TRIM, "ornament")


def build_building(spec):
    b = Building(spec)
    west, rear, south = [b.zone(i) for i in ("west", "rear", "south")]
    terrain = b.footprint
    court = terrain.difference(west.polygon.union(rear.polygon).union(south.polygon))
    b.add("courtyard", extrude(court, 1.03, -0.49), (146, 143, 122), "ground")
    # A small landing steps up from the riverward block to the two uphill wings.
    for i, x in enumerate((-6, -4.9, -3.8, -2.7, -1.6, -0.5, 0.6)):
        terrace = court.intersection(Polygon([(x, -40), (40, -40), (40, 40), (x, 40)]))
        b.add("court_step_" + str(i), extrude(terrace, 0.44, 0.51 + i * 0.41), (160, 151, 126), "floor")
    b.add("retaining_walls", [extrude(z.polygon, 3.65, -0.25) for z in (rear, south)], (142, 131, 108))
    gallery(b, west, 1.80)
    gallery(b, rear, 1.30)
    b.add("west_roof", hip_roof(west.polygon, 2.30, west.top, 0.43), SLATE, "roof")
    # The L has two roof ridges; split its two rectangular arms at their shared corner.
    pts = list(rear.polygon.exterior.coords)[:-1]
    # Use the inward corner and its opposite instead of a convex roof across the courtyard.
    rear_roofs = [Polygon([pts[j] for j in idx]) for idx in ((0, 1, 2, 5), (2, 3, 4, 5))]
    b.add("rear_roofs", [hip_roof(p, 1.95, rear.top, 0.32) for p in rear_roofs], SLATE, "roof")
    b.mass("south", (172, 151, 111), name="south_wing")
    b.add("south_roof", hip_roof(south.polygon, 1.42, south.top, 0.38), SLATE, "roof")
    b.window_grid("south", (77, 79, 67), bay=2.4, width=1.20, sill=0.72, head=0.71, name="south_windows")

    # Double eaves over the west entry, with solid cheeks and an open central passage.
    e = max((e for e in west.edges() if e.normal[0] < -0.7), key=lambda e: e.length)
    n = max(1, round(e.length / 3.20))
    u = (n // 2 + 0.5) * e.length / n

    def xy(x, y):
        return e.point(u + x, 0, y)[:2]

    def gate_plan(x, y, centre):
        return Polygon([xy(a, centre + k) for a, k in ((-x, -y), (x, -y), (x, y), (-x, y))])

    b.add("gate_sill", extrude(gate_plan(2.45, 1.45, 1.05), 0.33, 0.0), TRIM, "floor")
    b.add(
        "gate_cheeks",
        [
            extrude(
                Polygon([xy(x + dx, dy) for dx, dy in ((-0.27, -0.1), (0.27, -0.1), (0.27, 2.05), (-0.27, 2.05))]),
                3.16,
                0.30,
            )
            for x in (-1.85, 1.85)
        ],
        BRICK,
    )
    b.add("gate_lintel", wall_slab(e, u - 2.15, u + 2.15, 3.27, 3.78, 2.17), WOOD, "structure")
    b.add("gate_lower_eaves", hip_roof(gate_plan(2.48, 1.48, 1.10), 0.79, 3.70, 0.27), SLATE, "roof")
    b.add("gate_drum", extrude(gate_plan(1.68, 0.82, 1.1), 0.75, 4.28), TRIM)
    b.add("gate_upper_eaves", hip_roof(gate_plan(2.06, 1.18, 1.1), 0.93, 4.99, 0.25), SLATE, "roof")
    b.add("gate_ridge", beam((*xy(-1.0, 1.1), 5.90), (*xy(1.0, 1.1), 5.90), 0.15), (120, 124, 111), "ornament")

    # Localised Virginia creeper climbs the outside of selected piers, leaving open galleries in view.
    shoots, leaves = [], []
    for z in (west, rear):
        for edge in (e for e in z.edges() if e.normal[0] < -0.2 and e.length > 10):
            for k in (1, 3):
                count = max(1, round(edge.length / 3.2))
                if k >= count:
                    continue
                u = edge.length * k / count
                path = [edge.point(u + 0.17 * math.sin(j), z.base + j * 0.86, 0.24) for j in range(11)]
                shoots.append(tube(path, 0.038, 5))
                for j in range(3, 11):
                    for side in (-1, 1):
                        x = u + 0.20 * math.sin(j) + side * 0.34
                        h = z.base + 0.86 * j - 0.14
                        a = edge.point(x - 0.30, h + 0.28, 0.27)
                        c = edge.point(x + 0.32, h + 0.12, 0.29)
                        leaves.append(
                            mesh_from(
                                [a, c, edge.point(x + 0.10, h - 0.38, 0.31), edge.point(x - 0.09, h + 0.35, 0.30)],
                                [(0, 2, 1), (0, 1, 3)],
                            )
                        )
    b.add("creeper_stems", shoots, (95, 91, 67), "ornament")
    b.add("creeper_leaves", leaves, (107, 119, 72), "ornament")
    return b


def run_tests(b):
    west, rear, south = [b.zone(i) for i in ("west", "rear", "south")]
    assert [len(z.storeys) for z in (west, rear, south)] == [3, 3, 1]
    assert rear.base > west.base + 3 and south.top < rear.top - 5
    assert b.parts["gate_upper_eaves"].mesh.bounds[0, 2] > b.parts["gate_lower_eaves"].mesh.bounds[1, 2]
    assert b.parts["courtyard"].mesh.volume > 50
