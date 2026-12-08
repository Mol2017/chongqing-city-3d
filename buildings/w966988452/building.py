"""Dongshuimen (东水门), Chongqing: the surviving Ming stone city gate with one arched passage.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
"""
from cityagent.sdk import *
import math
import numpy as np

STONE, COURSE, RING = hex_color("#8e8474"), hex_color("#6f675a"), hex_color("#a39986")
TABLET, TABLET_FIELD, PAVING = hex_color("#b7ae9b"), hex_color("#5c4a3a"), hex_color("#77705f")
PLINTH, WALK = hex_color("#6d6a5c"), hex_color("#9d9584")


def arch_profile(width, height, n=12):
    """Outline of a round-headed arch standing on y=0: `width` wide, `height` to the crown
    (semicircle of radius width/2 on straight jambs). Points in the (x, y-up) plane."""
    r = width / 2
    spring = height - r
    pts = [(-r, 0.0), (r, 0.0)]
    pts += [(r * math.cos(a), spring + r * math.sin(a)) for a in np.linspace(0, math.pi, n + 1)]
    return pts


def lay_along(profile_poly, length, centre, direction):
    """Extrude a profile drawn in the (x, up) plane horizontally: `length` long, centred on
    `centre` (xy), running along `direction` (xy unit vector)."""
    m = extrude(profile_poly, length)                       # along +z
    m = rotate(m, 90, (1, 0, 0))                            # up becomes z, run becomes -y
    m = translate(m, 0, length / 2, 0)
    ang = math.degrees(math.atan2(direction[1], direction[0])) - 90
    return translate(rotate_z(m, ang), centre[0], centre[1], 0)


def shape_arch_tunnel(width, height, length, centre, direction):
    """Solid in the shape of an arched passage (use it as a boolean cutter)."""
    return lay_along(Polygon(arch_profile(width, height)), length, centre, direction)


def shape_arch_ring(width, height, band, thickness, centre, direction):
    """Voussoir ring: the band of stone `band` wide round an arch, `thickness` deep, centred on
    `centre` and facing along `direction`."""
    outer = [(-width / 2 - band, 0.0), (width / 2 + band, 0.0)] + arch_profile(width + 2 * band, height + band)[2:]
    return lay_along(Polygon(outer).difference(Polygon(arch_profile(width, height))), thickness, centre, direction)


def add_stone_courses(b, zone_name, z0, z1, course=0.45, color=COURSE, openings=None, name="stone_courses"):
    """Horizontal joint lines of coursed ashlar on every wall of a zone, as thin flat strips.
    openings: {edge index: (u0, u1, z_top)} leaves a gap for an arch on that wall."""
    ms = []
    for e in b.zone(zone_name).edges(min_length=1.0):
        gap = (openings or {}).get(e.index)
        z = z0 + course
        while z < z1 - 0.05:
            spans = [(0.0, e.length)]
            if gap and z < gap[2]:
                spans = [(0.0, gap[0]), (gap[1], e.length)]
            ms += [wall_panel(e, u0, u1, z - 0.025, z + 0.025, 0.02) for u0, u1 in spans if u1 - u0 > 0.2]
            z += course
        k = 0
        z = z0
        while z < z1 - 0.05:   # staggered vertical joints, a few per course
            step = 1.3
            u = (0.65 if k % 2 else 0.0) + 0.3
            while u < e.length - 0.2:
                if not (gap and z < gap[2] and gap[0] - 0.05 < u < gap[1] + 0.05):
                    ms.append(wall_panel(e, u - 0.02, u + 0.02, z, min(z + course, z1), 0.02))
                u += step
            z += course
            k += 1
    b.add(name, merge(ms), color, "wall")


def add_plinth(b, zone_name, height=0.7, proud=0.1, color=PLINTH, openings=None, name="plinth"):
    """Projecting, darker (damp, mossy) base course round a zone, broken at any openings
    ({edge index: (u0, u1, z_top)})."""
    ms = []
    for e in b.zone(zone_name).edges(min_length=1.0):
        gap = (openings or {}).get(e.index)
        spans = [(0.0, gap[0]), (gap[1], e.length)] if gap else [(0.0, e.length)]
        ms += [wall_slab(e, u0, u1, 0.0, height, proud) for u0, u1 in spans if u1 - u0 > 0.2]
    b.add(name, merge(ms), color, "wall")


def add_battlements(b, zone_name, facing, z, merlon=0.9, gap=0.55, height=1.0, base=0.4, thickness=0.5,
                    color=STONE):
    """Crenellated parapet on the walls of a zone that face one of `facing`; a plain parapet
    of the base height on the others. Standing on z."""
    merlons, plain = [], []
    for e in b.zone(zone_name).edges(min_length=1.0):
        low = place_on_wall(box(e.length, thickness, base, (0, thickness / 2, base / 2)), e, e.length / 2, z)
        if e.facing in facing:
            merlons.append(low)
            n = max(1, int((e.length + gap) // (merlon + gap)))
            pitch = e.length / n
            for k in range(n):
                merlons.append(place_on_wall(box(pitch - gap, thickness, height - base, (0, thickness / 2, base + (height - base) / 2)),
                                             e, (k + 0.5) * pitch, z))
        else:
            plain.append(low)
    b.add("battlements", merge(merlons), color, "structure")
    if plain:
        b.add("parapet", merge(plain), color, "structure")


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    walk = main.top - 1.0                       # wall-walk level; battlements make up the rest
    arch_w, arch_h = 3.1, 4.5
    edges = main.edges(min_length=1.0)
    north = max((e for e in edges if e.facing in ("N", "NE", "NW")), key=lambda e: e.length)
    south = max((e for e in edges if e.facing in ("S", "SE", "SW")), key=lambda e: e.length)
    pn, ps = north.point(north.length / 2)[:2], south.point(south.length / 2)[:2]
    centre, axis = (pn + ps) / 2, (pn - ps) / np.linalg.norm(pn - ps)

    block = extrude(main.polygon, walk - main.base, main.base)
    gate = difference(block, shape_arch_tunnel(arch_w, arch_h, 14.0, centre, axis))
    b.add("gate_stone", gate, STONE, "wall")

    openings = {}
    rings = []
    for e in (north, south):
        uc = float(np.dot(centre - e.origin, e.direction))
        openings[e.index] = (uc - arch_w / 2 - 0.45, uc + arch_w / 2 + 0.45, arch_h + 0.45)
        face = e.point(uc)[:2]
        rings.append(shape_arch_ring(arch_w, arch_h, 0.45, 0.3, face, axis))
    add_stone_courses(b, "main", main.base, walk, openings=openings)
    b.add("arch_ring", merge(rings), RING, "ornament")
    add_plinth(b, "main", openings=openings)
    b.add("walk_paving", extrude(main.inset(0.5), 0.06, walk), WALK, "floor")

    uc = float(np.dot(centre - north.origin, north.direction))
    b.add("name_tablet", wall_slab(north, uc - 1.1, uc + 1.1, arch_h + 0.7, arch_h + 1.5, 0.12), TABLET, "sign")
    b.add("name_tablet_field", wall_panel(north, uc - 0.9, uc + 0.9, arch_h + 0.82, arch_h + 1.38, 0.14), TABLET_FIELD, "sign")
    add_battlements(b, "main", ("N", "NE", "E"), walk)
    b.add("passage_paving", lay_along(Polygon([(-arch_w / 2, 0), (arch_w / 2, 0), (arch_w / 2, 0.08), (-arch_w / 2, 0.08)]),
                                      8.4, centre, axis), PAVING, "floor")
    b.arch = (arch_w, arch_h)
    return b


def run_tests(b):
    for name in ("gate_stone", "arch_ring", "battlements", "name_tablet", "stone_courses"):
        assert name in b.parts, name
    assert b.storey_count == 1
    top = b.bounds()[1][2]
    assert abs(top - b.height) < 0.3, top
    # the passage is really cut through: the stone has lost about the tunnel's volume
    solid = b.footprint.area * (b.height - 1.0)
    w, h = b.arch
    tunnel = (w * (h - w / 2) + math.pi * (w / 2) ** 2 / 2) * 6.0
    vol = abs(b.parts["gate_stone"].mesh.volume)
    assert solid - 1.4 * tunnel < vol < solid - 0.8 * tunnel, (vol, solid, tunnel)
    assert b.triangle_count() < 20000 and len(b.joints) == 0
