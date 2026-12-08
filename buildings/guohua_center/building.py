"""国华金融中心 | Woods Bagot's unequal riverfront towers and low glass link."""

import numpy as np
from cityagent.sdk import Building, Zone, Polygon, extrude, wall_slab, wall_panel
from cityagent.skills.modern_facades import add_curtain_wall

GLASS = (107, 141, 159)
METAL = (135, 148, 151)
STONE = (170, 163, 146)


def build_building(spec):
    b = Building(spec)
    hull = b.footprint
    b.add("plinth", extrude(hull, 2.5, -1.8), (109, 111, 104), "ground")
    # Upper terraces recede landward. The two lobbies remain visible across the gap.
    ymin = hull.bounds[1]
    for i, (setback, z0, z1) in enumerate(((0, 0.7, 5.2), (6, 5.2, 9.1), (13, 9.1, 12.7))):
        clip = Polygon([(-200, ymin + setback), (200, ymin + setback), (200, 200), (-200, 200)])
        p = hull.intersection(clip)
        b.add(f"podium_steps_{i}", extrude(p, z1 - z0, z0), STONE)
        edge_bands = [
            wall_panel(e, 0.4, e.length - 0.4, z0 + 0.6, z1 - 0.55, 0.12)
            for e in Zone("terrace", p, z0, z1).edges(min_length=6)
        ]
        b.add(f"podium_shopfront_{i}", edge_bands, (84, 110, 113), "glass")
        b.add(f"terrace_lip_{i}", extrude(p.buffer(0.33, join_style=2), 0.25, z1 - 0.2), (173, 172, 155), "floor")

    for z in list(b.zones.values()):
        name = z.name
        screen_base = z.top - 5.0
        b.add(name + "_body", extrude(z.polygon, screen_base), (77, 99, 112))
        # The two discrete stone blades at each end frame the glass, never filling an entire facade.
        add_curtain_wall(
            b,
            name,
            GLASS,
            (113, 126, 133),
            fin_spacing=2.35,
            fin_depth=0.29,
            fin_width=0.13,
            spandrel=0.40,
            first_storey=2,
            last_storey=-1,
        )
        blades, lamps, slots, pillars = [], [], [], []
        for e in z.edges():
            if e.length < 46:
                w = min(2.6, 0.10 * e.length)
                for u in (0, e.length - w):
                    blades.append(wall_slab(e, u, u + w, 11.5, z.top - 0.65, 0.32))
            if e.normal[1] < 0:
                lamps.append(wall_slab(e, 0.15, e.length - 0.15, z.top - 0.65, z.top - 0.34, 0.25))
            slots.append(wall_panel(e, 0.12, e.length - 0.12, 5.3, 12.9, 0.14))
            for u in np.linspace(0.35, e.length - 0.35, max(3, round(e.length / 2.2))):
                pillars.append(wall_slab(e, u - 0.14, u + 0.14, screen_base - 0.25, z.top - 0.22, 0.16, 0.22))
        b.add("stone_blades_" + name, blades, STONE)
        b.add("cornice_light_" + name, lamps, (176, 181, 173), "ornament")
        b.add("lobby_glass_" + name, slots, (75, 104, 112), "glass")
        b.add("roof_screen_" + name, pillars, (110, 125, 133), "structure")
        inside = z.inset(3.2)
        b.add("roof_plant_" + name, extrude(inside, 2.6, screen_base), (85, 98, 103), "equipment")
        rim = z.polygon.buffer(0.22, join_style=2).difference(z.inset(0.45))
        b.add("coping_" + name, extrude(rim, 0.45, z.top - 0.45), (119, 131, 134), "roof")

    # Both ends enter the mapped towers. Give the underside and the mullioned glass sides their own depth.
    a, c = [np.array(z.polygon.centroid.coords[0]) for z in b.zones.values()]
    direction = (c - a) / np.linalg.norm(c - a)
    across = np.array([-direction[1], direction[0]]) * 4.6
    link = Polygon([a + across, c + across, c - across, a - across])
    b.add("link_soffit", extrude(link, 0.74, 33.0), (167, 161, 142), "structure")
    b.add("link_glazing", extrude(link, 5.5, 33.74), (82, 113, 126), "glass")
    b.add("link_roof", extrude(link, 0.57, 39.24), (112, 127, 131), "roof")
    frames = []
    for e in Zone("link", link, 33, 40).edges(min_length=15):
        for u in np.arange(1.2, e.length, 2.9):
            frames.append(wall_slab(e, u - 0.09, u + 0.09, 33.7, 39.25, 0.16))
    b.add("link_mullions", frames, (128, 145, 151), "structure")
    return b


def run_tests(b):
    a, c = b.zone("tower_a"), b.zone("tower_b")
    assert a.polygon.disjoint(c.polygon) and 24 < a.top - c.top < 28
    assert [len(a.storeys), len(c.storeys)] == [31, 26]
    link = b.parts["link_glazing"].mesh
    assert link.bounds[0, 2] > 2 * b.parts["podium_steps_2"].mesh.bounds[1, 2]
    for zone in (a, c):
        assert Polygon(link.vertices[:, :2]).convex_hull.intersection(zone.polygon).area > 20
