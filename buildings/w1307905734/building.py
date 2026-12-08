"""觉林寺报恩塔 | nine receding white masonry stages, shallow eaves and a finial."""

import math
import numpy as np
from cityagent.sdk import Building, Zone, Polygon, extrude, loft, revolve, wall_slab, place_on_wall, mesh_from
from cityagent.skills.trad_gate import shape_arcade_bay, shape_arch_panel

LIME = (207, 202, 182)
LIP = (132, 130, 115)


def octagon(radius):
    return Polygon(
        [
            (radius * math.cos(i * math.pi / 4 + math.pi / 8), radius * math.sin(i * math.pi / 4 + math.pi / 8))
            for i in range(8)
        ]
    )


def build_building(spec):
    b = Building(spec)
    stages = b.zone("main").storeys
    b.add("base", extrude(b.footprint, 1.35, -0.7), (147, 145, 129), "ground")
    b.add(
        "plinth_courses",
        [extrude(octagon(r), h, z) for r, h, z in ((6.75, 0.26, 0.64), (6.58, 0.34, 0.90), (6.32, 0.18, 1.24))],
        (174, 169, 149),
        "structure",
    )
    walls, margins, shadows, eaves, stringers, curled = [], [], [], [], [], []
    for i, s in enumerate(stages):
        r = 6.10 - 0.435 * i
        p = octagon(r)
        chest = s.z0 if i else 1.41
        top = s.z1 - 0.42
        # Alternating masonry openings give the stair light. Recess into the face at real depth.
        open_faces = {(6 + 2 * i) % 8} if i < 6 else set(range(i % 2, 8, 2))
        walls.append(extrude(p.buffer(-0.47, join_style=2), top - chest, chest))
        for e in Zone("tier", p, chest, top).edges(min_length=0.1, simplify=0):
            if e.index in open_faces:
                w = 0.92 if i < 4 else 0.59
                head = min(2.18, 0.72 * (top - chest))
                margins.append(
                    place_on_wall(
                        shape_arcade_bay(e.length, top - chest, w, head, 0.52), e, e.length / 2, chest, -0.50
                    )
                )
                shadows.append(place_on_wall(shape_arch_panel(w, head, 0.035), e, e.length / 2, chest, -0.43))
            else:
                margins.append(wall_slab(e, 0, e.length, chest, top, depth=0.012, inset=0.5))
        outer = 0.46 if i < 6 else 0.30
        eaves.append(
            loft(
                [
                    (octagon(r - 0.03), top - 0.05),
                    (octagon(r + outer * 0.48), top + 0.06),
                    (octagon(r + outer), top + 0.22),
                    (octagon(r + outer - 0.11), s.z1 - 0.025),
                ]
            )
        )
        stringers.append(extrude(octagon(r + 0.09), 0.11, top - 0.23))
        for xy in list(p.exterior.coords)[:-1]:
            ray = np.asarray(xy) / r
            side = np.array([-ray[1], ray[0]])
            root = ray * (r + outer - 0.24)
            tip = ray * (r + outer + 0.28)
            verts = [
                (*(root - side * 0.25), top + 0.12),
                (*(root + side * 0.25), top + 0.12),
                (*(root + ray * 0.18), top + 0.30),
                (*tip, top + 0.57),
            ]
            curled.append(mesh_from(verts, [(0, 1, 2), (1, 3, 2), (0, 2, 3), (0, 3, 1)]))
    b.add("limewashed_tiers", walls, LIME)
    b.add("masonry_faces", margins, LIME)
    b.add("recessed_openings", shadows, (55, 56, 49), "ornament")
    b.add("masonry_eaves", eaves, LIP, "roof")
    b.add("drip_courses", stringers, (178, 174, 150), "ornament")
    b.add("eave_tips", curled, (129, 125, 102), "roof")
    b.add_zone("spire", octagon(2.72), 40.48, 45, levels=1)
    cap = [
        (0, 0),
        (2.70, 0),
        (2.74, 0.17),
        (2.39, 0.32),
        (2.1, 0.84),
        (1.56, 1.51),
        (0.87, 1.96),
        (0.5, 2.04),
        (0, 2.04),
    ]
    b.add("octagonal_cap", revolve(cap, 8, (0, 0, 40.48)), (118, 122, 112), "roof")
    finial = [
        (0, 0),
        (0.43, 0),
        (0.43, 0.17),
        (0.24, 0.29),
        (0.39, 0.48),
        (0.45, 0.68),
        (0.33, 0.89),
        (0.18, 1.02),
        (0.28, 1.18),
        (0.30, 1.31),
        (0.15, 1.49),
        (0.09, 1.58),
        (0.055, 2.16),
        (0, 2.49),
    ]
    b.add("finial", revolve(finial, 12, (0, 0, 42.51)), (118, 112, 88), "ornament")
    return b


def run_tests(b):
    assert len(b.zone("main").storeys) == 9 and len(octagon(1).exterior.coords) - 1 == 8
    assert abs(b.parts["finial"].mesh.bounds[1, 2] - 45) < 0.01
    assert len(b.parts["recessed_openings"].mesh.split(only_watertight=False)) == 18
    assert b.parts["masonry_eaves"].mesh.bounds[1, 2] < b.parts["octagonal_cap"].mesh.bounds[1, 2]
