"""江北嘴德肋撒堂 | grey masonry, recessed Romanesque porch and one clock."""

import numpy as np
from cityagent.sdk import (
    Building,
    Zone,
    Polygon,
    extrude,
    hip_roof,
    mesh_from,
    wall_panel,
    wall_slab,
    place_on_wall,
    sphere,
    cylinder,
    cone,
    beam,
)
from cityagent.skills.trad_gate import shape_arch_panel, shape_arch_trim, shape_arcade_bay
from cityagent.skills.modern_crowns import add_clock_face

BRICK = (137, 135, 126)
STONE = (203, 197, 177)
TILE = (84, 88, 87)
WINDOW = (69, 75, 72)


# Raster outlines of the four gold characters above the entrance, in Noto Serif CJK SC.
# Each 24-bit row is turned into runs of coplanar quads so signage also survives GLB export.
TABLET = (
    "000000 060300 0e0218 0dfffc 180600 300600 46fff8 06cd98 0ccd98 0ccd98 1ccd98 3cfff8 2cc018 4dfffc 0c0000 0c3600 0cb330 0cb318 0cb12c 0db02c 0d3064 0c1fe0 080000",  # 德
    "000300 218600 3f8600 318600 318600 318600 31bffc 3f8618 318618 318618 318618 318618 318618 3f8418 318c18 318c18 318818 219810 219030 21b030 4fa1f0 4340e0 000000",  # 肋
    "000000 0c4cc0 0848c0 084ec0 09fec0 0b4898 7fc8fc 084f98 09ff18 080198 0bfe98 0c8c90 788cb0 78fc70 088c70 088c60 088c60 08fc70 088cf0 088c98 188d0c 388e0c 108800",  # 撒
    "000000 001840 0610c0 031080 111108 1ffffc 100018 300010 67ffc0 0600c0 0600c0 0600c0 07ffc0 061080 001000 001060 0fffe0 001000 001000 001000 001018 3ffff8 000000",  # 堂
)


def tablet_text(edge, mid):
    panels = []
    for k, glyph in enumerate(TABLET):
        x0 = mid - 2.24 + k * 1.17
        for row, mask in enumerate(glyph.split()):
            bits = int(mask, 16)
            start = None
            for col in range(25):
                ink = col < 24 and bits & (1 << (23 - col))
                if ink and start is None:
                    start = col
                if not ink and start is not None:
                    z = 7.85 - (row + 1) * 0.039
                    panels.append(wall_panel(edge, x0 + start * 0.039, x0 + col * 0.039, z, z + 0.039, 0.25))
                    start = None
    return panels


def build_building(spec):
    b = Building(spec)
    site = b.zone("main")
    front = max((e for e in site.edges() if e.facing == "S"), key=lambda e: e.length)
    mid = front.length / 2

    def at(x, y, z=0):
        return front.point(mid + x, z, -y)

    def plan(x0, x1, y0, y1):
        return Polygon([at(x0, y0)[:2], at(x1, y0)[:2], at(x1, y1)[:2], at(x0, y1)[:2]])

    def roof_plane(x0, x1, y0, y1, h0, h1):
        verts = [at(x0, y0, h0), at(x1, y0, h1), at(x1, y1, h1), at(x0, y1, h0)]
        return mesh_from(verts, [(0, 1, 2), (0, 2, 3)])

    def arch_on(mesh, x, z, out=0):
        return place_on_wall(mesh, front, mid + x, z, out)

    b.add("terrace", extrude(site.polygon, 6.1, -5.9), (143, 139, 126), "ground")
    # The nave starts behind the open entrance porch; it never blocks its three openings.
    b.add("nave", extrude(plan(-6.15, 6.15, 2.25, 34.7), 11.9, 0.2), BRICK)
    b.add("aisles", [extrude(plan(a, c, 0, 34.7), 6.65, 0.2) for a, c in ((-11.55, -6.1), (6.1, 11.55))], BRICK)
    annex = site.polygon.difference(plan(-11.85, 11.85, -1, 36))
    if annex.geom_type == "MultiPolygon":
        annex = max(annex.geoms, key=lambda piece: piece.area)
    b.add("annex", extrude(annex, 6.3, 0.2), BRICK)
    b.add("annex_roof", hip_roof(annex, 1.7, 6.5, 0.22), TILE, "roof")

    # Long nave ridge and two separately pitched aisle roofs.
    b.add(
        "nave_roof",
        [roof_plane(-6.46, 0, -0.32, 35.0, 12.05, 15.0), roof_plane(0, 6.46, -0.32, 35.0, 15.0, 12.05)],
        TILE,
        "roof",
    )
    b.add(
        "aisle_roofs",
        [roof_plane(-11.85, -6.0, -0.25, 35.0, 7.05, 9.3), roof_plane(6.0, 11.85, -0.25, 35.0, 9.3, 7.05)],
        TILE,
        "roof",
    )
    gables, verges = [], []
    for y in (0, 34.71):
        gables.append(mesh_from([at(-6.16, y, 12.1), at(6.16, y, 12.1), at(0, y, 15.0)], [(0, 1, 2)]))
        for x0, x1, z0, z1 in (
            (-6.42, 0, 12.1, 15.04),
            (0, 6.42, 15.04, 12.1),
            (-11.75, -6.1, 7.05, 9.3),
            (6.1, 11.75, 9.3, 7.05),
        ):
            verges.append(beam(at(x0, y - 0.06, z0), at(x1, y - 0.06, z1), 0.28, 0.30))
        for x0, x1, z0, z1 in ((-11.57, -6.1, 7.0, 9.28), (6.1, 11.57, 9.28, 7.0)):
            gables.append(
                mesh_from([at(x0, y, 6.75), at(x1, y, 6.75), at(x1, y, z1), at(x0, y, z0)], [(0, 1, 2), (0, 2, 3)])
            )
    b.add("gables", gables, BRICK)
    b.add("stone_verges", verges, STONE, "ornament")
    porch, rims, doors = [], [], []
    for x, w, h in ((-4.06, 2.5, 4.95), (0, 2.96, 5.45), (4.06, 2.5, 4.95)):
        porch.append(arch_on(shape_arcade_bay(4.12, 6.1, w, h, 0.72), x, 0.2, -0.55))
        rims.append(arch_on(shape_arch_trim(w, h, 0.18, 0.22), x, 0.2, 0.17))
        doors.append(arch_on(shape_arch_panel(w - 0.16, h - 0.16, 0.08), x, 0.2, -2.16))
    b.add("portal_arcade", porch, BRICK)
    b.add("portal_surrounds", rims, STONE, "ornament")
    b.add("recessed_doors", doors, (69, 65, 55), "door")
    b.add("porch_upper_wall", extrude(plan(-6.15, 6.15, 0.05, 2.36), 5.85, 6.1), BRICK)
    # The local ground drops from west to east. Solid risers carry the stairs down to the sloping forecourt.
    steps = []
    for i in range(15):
        edge_y = -0.48 * i
        cap = 0.22 - 0.175 * i
        steps.append(extrude(plan(-6.35, 6.35, edge_y - 0.49, edge_y + 0.02), cap + 4.0, -4.0))
    b.add("steps", steps, (172, 164, 147), "floor")
    b.add(
        "stair_nosings",
        [extrude(plan(-6.37, 6.37, -0.48 * i - 0.51, -0.48 * i - 0.42), 0.06, 0.18 - 0.175 * i) for i in range(15)],
        (198, 189, 168),
        "ornament",
    )
    b.add(
        "entry_landing",
        extrude(plan(-6.36, 6.36, -0.48 * 15 - 1.4, -0.48 * 14), 1.65, -4.0),
        (153, 147, 132),
        "ground",
    )
    pillars = [
        wall_slab(front, mid + x - 0.24, mid + x + 0.24, 0.15, top, 0.30)
        for x, top in ((-11.32, 7), (-6.04, 11.8), (6.04, 11.8), (11.32, 7))
    ]
    b.add("pilasters", pillars, STONE, "column")
    b.add(
        "string_courses",
        [wall_slab(front, mid - 6.12, mid + 6.12, h, h + 0.19, 0.28) for h in (6.09, 8.48, 11.54)],
        STONE,
        "ornament",
    )

    niches, trim, statues = [], [], []
    for x in (-3.65, 0, 3.65):
        niches.append(arch_on(shape_arch_panel(1.7, 2.4, 0.09), x, 8.85, 0.04))
        trim.append(arch_on(shape_arch_trim(1.7, 2.4, 0.16, 0.18), x, 8.85, 0.11))
        pos = at(x, -0.35, 8.87)
        statues += [cone(0.34, 1.16, 10, pos), sphere(0.21, tuple(pos + [0, 0, 1.32]), 1)]
    b.add("saint_niches", niches, (86, 85, 77), "ornament")
    b.add("niche_archivolts", trim, STONE, "ornament")
    b.add("saint_figures", statues, (213, 208, 189), "ornament")
    b.add("name_tablet", wall_slab(front, mid - 2.7, mid + 2.7, 6.78, 7.99, 0.22), (78, 79, 69), "ornament")
    b.add("tablet_letters", tablet_text(front, mid), (206, 174, 97), "ornament")
    # Small cornice dentils catch grazing light, as on the entrance photograph.
    b.add(
        "dentils",
        [
            wall_slab(front, mid + x - 0.10, mid + x + 0.10, h, h + 0.21, 0.24)
            for x in np.arange(-5.94, 5.98, 0.40)
            for h in (6.34, 8.71)
        ],
        STONE,
        "ornament",
    )
    windows = []
    surrounds = []
    for e in Zone("aisles", plan(-11.55, 11.55, 0, 34.7), 0, 7).edges():
        stations = np.linspace(3.3, e.length - 3.3, 6) if e.facing in ("E", "W") else (2.65, e.length - 2.65)
        for u in stations:
            windows.append(place_on_wall(shape_arch_panel(1.40, 3.45, 0.08), e, u, 1.65, 0.04))
            surrounds.append(place_on_wall(shape_arch_trim(1.40, 3.45, 0.16, 0.12), e, u, 1.65, 0.13))
    b.add("aisle_windows", windows, WINDOW, "window")
    b.add("window_surrounds", surrounds, STONE, "ornament")

    bell = b.add_zone("clock_tower", plan(-2.8, 2.8, 0.0, 5.65), 13.1, 22.15, levels=1)
    b.mass(bell.name, BRICK, name="belfry")
    b.add(
        "bell_trim",
        [extrude(bell.polygon.buffer(0.20, join_style=2), 0.24, h) for h in (15.8, 17.0, 21.85)],
        STONE,
        "ornament",
    )
    b.add(
        "bell_pilasters",
        [
            wall_slab(e, u - 0.18, u + 0.18, 16.05, 21.9, 0.14)
            for e in bell.edges()
            for u in (0.46, e.length - 0.46)
        ],
        STONE,
        "column",
    )
    add_clock_face(
        b,
        bell.name,
        facing="S",
        diameter=3.18,
        level=0.72,
        dial_color=(95, 96, 85),
        rim_color=STONE,
        hand_color=(227, 217, 188),
        name="clock",
    )
    b.add("bell_roof", hip_roof(bell.polygon, 2.65, 22.15, 0.52), TILE, "roof")
    centre = np.asarray(bell.polygon.centroid.coords[0])
    b.add(
        "cross",
        [
            cylinder(0.09, 2.23, 8, (*centre, 24.77)),
            beam((*(centre - front.direction * 0.54), 26.24), (*(centre + front.direction * 0.54), 26.24), 0.15),
        ],
        (111, 111, 94),
        "ornament",
    )
    return b


def run_tests(b):
    assert abs(b.parts["cross"].mesh.bounds[1, 2] - 27) < 0.001
    assert len(b.joints) == 2 and b.parts["belfry"].mesh.bounds[0, 2] < 15
    assert len(b.parts["portal_arcade"].mesh.split(only_watertight=False)) >= 3
    assert b.parts["aisle_roofs"].mesh.bounds[1, 2] < b.parts["nave_roof"].mesh.bounds[1, 2]
