"""Shangxin Street station of the Yangtze River Cableway (长江索道上新街站), south bank.

A nine-storey concrete-frame station tower on the slope above the river. The ropes of the cableway (modelled
separately in buildings/yangtze_cableway) arrive in an open hall on the L7 floor of the river-facing front;
the street entrance is on the uphill side at the L3 floor.
"""
from cityagent.sdk import *
from cityagent.skills.rope_platform import platform
import math
import numpy as np

WALL = hex_color("#c2beb3")
TRIM = hex_color("#d9d5ca")
GLASS = hex_color("#3b5261")
HALL = hex_color("#77736b")
RED = hex_color("#b8322a")
STEEL = hex_color("#8a8f94")
DOOR = hex_color("#51606b")
PAVING = hex_color("#9d9a92")

# ---- interface with buildings/yangtze_cableway (same numbers there) ------------------------------
CABLE_ENTRY = (-2.65, -1.19)     # end point of the cableway path, in this building's frame
CABLE_DIR = (-0.8775, 0.4795)    # unit vector from that point out towards the river
PLATFORM_STOREY = 7              # the cabins dock on the L7 floor (23.25 m above the ground line)
TRACK_U = 3.6                    # the two tracks run this far either side of the centre line
HALL_HALF_WIDTH = 9.6
HALL_BACK = 3.0                  # the hall reaches this far behind the end of the path
HALL_HEIGHT = 9.9
PIT_HALF_WIDTH = 1.65            # slots in the platform the cabins hang in
PIT_DEPTH = 1.2
PIT_BACK = 1.0
STREET_STOREY = 3                # street entrance on the uphill (ESE) side: L3 floor, 8.25 m
COLUMN_BAY = 4.2                 # exposed frame: column spacing


# ------------------------------------------------------------------------------- helpers

def ray_hit(zone, origin, direction):
    """First wall of a zone hit by a ray from `origin` (xy) along `direction` (unit xy).
    Returns (edge, u along the edge, distance along the ray)."""
    o, d = np.asarray(origin, float), np.asarray(direction, float)
    best = None
    for e in zone.edges(min_length=1.0):
        A = np.array([[d[0], -e.direction[0]], [d[1], -e.direction[1]]])
        if abs(np.linalg.det(A)) < 1e-9:
            continue
        t, u = np.linalg.solve(A, np.asarray(e.origin, float) - o)
        if t > 1e-6 and -1e-6 <= u <= e.length + 1e-6 and (best is None or t < best[2]):
            best = (e, float(u), float(t))
    return best


def oriented_block(origin, direction, s0, s1, u0, u1, z0, z1):
    """Box in a local frame: s along `direction` from `origin`, u to its left, between the given limits."""
    d = np.asarray(direction, float)
    n = np.array([-d[1], d[0]])
    c = np.asarray(origin, float) + d * (s0 + s1) / 2 + n * (u0 + u1) / 2
    m = rotate_z(box(s1 - s0, u1 - u0, z1 - z0), math.degrees(math.atan2(d[1], d[0])))
    return translate(m, c[0], c[1], (z0 + z1) / 2)


def cable_hall_cutters(origin, direction, back, front, half_width, z_floor, height,
                       track_u, pit_half_width, pit_depth, pit_back):
    """Solids to subtract from a station block: the open rope hall (from `back` behind the path end to
    `front` beyond the wall) and one pit per track for the cabins to hang in."""
    hall = oriented_block(origin, direction, -back, front, -half_width, half_width, z_floor, z_floor + height)
    pits = [oriented_block(origin, direction, -pit_back, front, side * track_u - pit_half_width,
                           side * track_u + pit_half_width, z_floor - pit_depth, z_floor + 0.5) for side in (-1, 1)]
    return [hall] + pits


def shape_hall_lining(origin, direction, back, front, half_width, z_floor, height, track_u, pit_half_width,
                      pit_depth, pit_back, skin=0.08):
    """Thin dark panels on the back wall, side walls, ceiling and pit floors of a rope hall."""
    w, t = half_width, skin
    ms = [oriented_block(origin, direction, -back, -back + t, -w, w, z_floor, z_floor + height),
          oriented_block(origin, direction, -back, front, -w, -w + t, z_floor, z_floor + height),
          oriented_block(origin, direction, -back, front, w - t, w, z_floor, z_floor + height),
          oriented_block(origin, direction, -back, front, -w, w, z_floor + height - t, z_floor + height)]
    for side in (-1, 1):
        ms.append(oriented_block(origin, direction, -pit_back, front, side * track_u - pit_half_width,
                                 side * track_u + pit_half_width, z_floor - pit_depth, z_floor - pit_depth + t))
    return merge(ms)


def shape_platform_rails(origin, direction, at, half_width, track_u, pit_half_width, z_floor, height=1.1, bar=0.08):
    """Guard rails across the open end of the platforms (not across the cabin pits), at distance `at`."""
    spans = [(-half_width + 0.3, -track_u - pit_half_width - 0.1), (-track_u + pit_half_width + 0.1, track_u - pit_half_width - 0.1),
             (track_u + pit_half_width + 0.1, half_width - 0.3)]
    ms = []
    for u0, u1 in spans:
        for z in (z_floor + height, z_floor + height * 0.5):
            ms.append(oriented_block(origin, direction, at - bar, at, u0, u1, z - bar, z))
        for u in np.linspace(u0, u1, max(int((u1 - u0) / 1.5), 1) + 1):
            ms.append(oriented_block(origin, direction, at - bar, at, u - bar / 2, u + bar / 2, z_floor, z_floor + height))
    return merge(ms)


def shape_wall_bands(edge, spans, storeys, sill=1.0, head=0.7, proud=0.06):
    """Ribbon glazing on one wall, only inside the given (u0, u1) spans, one strip per storey."""
    ms = []
    for u0, u1 in spans:
        if u1 - u0 < 1.0:
            continue
        for s in storeys:
            if s.height - sill - head > 0.3:
                ms.append(wall_panel(edge, u0, u1, s.z0 + sill, s.z1 - head, proud))
    return merge(ms)


def shape_opening_frame(edge, u0, u1, z0, z1, member=0.8, depth=0.5):
    """Raised surround (jambs, lintel, sill) around a wall opening."""
    return merge(wall_slab(edge, u0 - member, u0, z0 - member, z1 + member, depth),
                 wall_slab(edge, u1, u1 + member, z0 - member, z1 + member, depth),
                 wall_slab(edge, u0, u1, z1, z1 + member, depth),
                 wall_slab(edge, u0, u1, z0 - member, z0, depth))


def shape_roof_sign(edge, u0, u1, z_roof, height, setback=0.6, legs=0.9, thickness=0.25, post=0.2):
    """Sign board standing on posts at a roof edge. Returns (board, posts)."""
    def at(u, z, sx, sy, sz):
        return translate(rotate_z(box(sx, sy, sz), edge.angle), *edge.point(u, z, -setback))
    board = at((u0 + u1) / 2, z_roof + legs + height / 2, u1 - u0, thickness, height)
    n = max(int((u1 - u0) / 3.0), 1)
    posts = [at(u0 + (u1 - u0) * k / n, z_roof + (legs + height * 0.5) / 2, post, post, legs + height * 0.5)
             for k in range(n + 1)]
    return board, merge(posts)


def add_parapet(b, zone_name, height, thickness, color, name=None):
    """Upstand around the roof edge of a zone."""
    z = b.zone(zone_name)
    ring_poly = z.polygon.difference(z.inset(thickness))
    b.add(name or "parapet_" + zone_name, extrude(ring_poly, height, z.top), color, "wall")


def add_entrance(b, name, edge, u, z, width=7.0, height=3.3, leaf_width=1.1, leaf_height=2.5, canopy=2.6,
                 landing_drop=3.0, fascia=1.1, frame_color=TRIM, glass_color=GLASS, door_color=DOOR,
                 paving_color=PAVING, sign_color=RED):
    """Glazed entrance on a wall at (u, z): shopfront, canopy with a sign fascia over it, a landing in front
    and a pair of hinged door leaves, each on a revolute joint about its outer edge (they open outwards)."""
    if fascia > 0:
        b.add(name + "_sign", wall_slab(edge, u - width / 2, u + width / 2, z + height + 0.45, z + height + 0.45 + fascia, 0.3),
              sign_color, "sign")
    b.add(name + "_glazing", wall_panel(edge, u - width / 2, u + width / 2, z, z + height, 0.07), glass_color, "glass")
    b.add(name + "_canopy", merge(wall_slab(edge, u - width / 2 - 0.6, u + width / 2 + 0.6, z + height + 0.05, z + height + 0.4, canopy),
                                  wall_slab(edge, u - width / 2 - 0.3, u - width / 2, z, z + height, 0.25),
                                  wall_slab(edge, u + width / 2, u + width / 2 + 0.3, z, z + height, 0.25)), frame_color, "structure")
    landing = translate(rotate_z(box(width + 2.0, canopy + 0.6, landing_drop), edge.angle),
                        *edge.point(u, z - landing_drop / 2, (canopy + 0.6) / 2 - 0.05))
    b.add(name + "_landing", landing, paving_color, "floor")
    for key, sign in (("left", -1), ("right", 1)):
        leaf = translate(rotate_z(box(leaf_width, 0.08, leaf_height), edge.angle),
                         *edge.point(u + sign * leaf_width / 2, z + leaf_height / 2, 0.14))
        part = "door_%s_%s" % (name, key)
        b.add(part, leaf, door_color, "door")
        hinge = edge.point(u + sign * leaf_width, z, 0.14)
        b.joint(part + "_swing", "revolute", part, hinge, (0, 0, 1),
                lower=-1.57 if sign < 0 else 0.0, upper=0.0 if sign < 0 else 1.57)


# ------------------------------------------------------------------------------- the station

def hall_geometry(b):
    """(cable wall edge, u where the centre line crosses it, distance from the path end to that wall, platform z)."""
    edge, u, dist = ray_hit(b.zone("main"), CABLE_ENTRY, CABLE_DIR)
    return edge, u, dist, b.zone("main").storeys[PLATFORM_STOREY - 1].z0


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    front, u_c, dist, z_plat = hall_geometry(b)
    hall = dict(back=HALL_BACK, front=dist + 1.5, half_width=HALL_HALF_WIDTH, z_floor=z_plat, height=HALL_HEIGHT,
                track_u=TRACK_U, pit_half_width=PIT_HALF_WIDTH, pit_depth=PIT_DEPTH, pit_back=PIT_BACK)

    # --- L1 mass with the rope hall cut out of the top of the river front (the one boolean of this building)
    block = extrude(z.polygon, z.height, z.base)
    b.add("mass_main", difference(block, *cable_hall_cutters(CABLE_ENTRY, CABLE_DIR, **hall)), WALL, "wall")
    lining = dict(hall, front=dist - 0.3)
    b.add("hall_lining", shape_hall_lining(CABLE_ENTRY, CABLE_DIR, **lining), HALL, "wall")
    b.add("hall_rails", shape_platform_rails(CABLE_ENTRY, CABLE_DIR, dist - 0.4, HALL_HALF_WIDTH, TRACK_U,
                                             PIT_HALF_WIDTH, z_plat), STEEL, "structure")

    # --- L3 facade: exposed concrete frame (columns + floor beams) with glazed infill
    edges = z.edges(min_length=3.0)
    plain = [e for e in edges if e.index != front.index]
    b.window_bands("main", GLASS, sill=1.0, head=0.6, margin=0.8, edges=plain)
    b.spandrels("main", TRIM, height=0.7, proud=0.18, edges=plain)
    b.mullions("main", TRIM, spacing=COLUMN_BAY, depth=0.45, width=0.6, edges=plain)
    # river front: frame and glazing below the hall, a narrow glazed flank beside it
    u0, u1 = u_c - HALL_HALF_WIDTH, u_c + HALL_HALF_WIDTH
    below = z.storeys[:PLATFORM_STOREY - 1]
    beside = z.storeys[PLATFORM_STOREY - 1:]
    b.add("bands_front", merge(shape_wall_bands(front, [(0.8, front.length - 0.8)], below[:-1], head=0.6),
                               shape_wall_bands(front, [(0.8, front.length - 0.8)], below[-1:], head=1.7),
                               shape_wall_bands(front, [(0.8, u0 - 1.6), (u1 + 1.6, front.length - 0.8)], beside, head=0.6)),
          GLASS, "glass")
    b.add("spandrels_front", merge([wall_slab(front, 0, front.length, s.z1 - 0.35, s.z1 + 0.35, 0.18) for s in below[:-1]]
                                   + [wall_slab(front, a, c, s.z1 - 0.35, s.z1 + 0.35, 0.18)
                                      for s in beside[:-1] for a, c in ((0, u0 - 0.8), (u1 + 0.8, front.length)) if c - a > 0.5]),
          TRIM, "wall")
    b.mullions("main", TRIM, spacing=COLUMN_BAY, depth=0.45, width=0.6, z0=z.base, z1=z_plat - 0.8, edges=[front],
               name="columns_front")
    b.add("hall_frame", shape_opening_frame(front, u0, min(u1, front.length - 0.9), z_plat, z_plat + HALL_HEIGHT), TRIM, "structure")

    # --- L4: parapet, lift overrun, roof sign over the hall, street entrance on the uphill side
    add_parapet(b, "main", 1.0, 0.3, TRIM)
    back = max(plain, key=lambda e: -float(np.dot(e.normal, CABLE_DIR)))      # the wall facing away from the river
    core_c = back.point(back.length * 0.5, 0, -4.5)
    core = b.add_zone("core", [tuple(oriented_xy(core_c, back, du, dv)) for du, dv in
                                       ((-3.5, -2.5), (3.5, -2.5), (3.5, 2.5), (-3.5, 2.5))], z.top, z.top + 3.4, levels=1)
    b.mass("core", WALL)
    b.add("core_cap", extrude(core.polygon.buffer(0.3, join_style=2), 0.25, core.top), TRIM, "roof")
    board, posts = shape_roof_sign(front, u_c - 7.0, u_c + 7.0, z.top + 1.0, 2.2)
    b.add("sign_river", board, RED, "sign")
    b.add("sign_posts", posts, STEEL, "structure")
    bay = back.length / max(int(back.length // COLUMN_BAY), 1)   # same bay as the columns: sit between two of them
    add_entrance(b, "street", back, 1.5 * bay, z.storeys[STREET_STOREY - 1].z0, width=bay - 0.9, height=3.0,
                 landing_drop=3.5, fascia=0.9)
    platform(b, CABLE_ENTRY, CABLE_DIR, dist, z_plat, HALL_HEIGHT, 7.4, "上新街站", front, u_c, 14.0)
    return b


def oriented_xy(centre, edge, du, dv):
    """xy point offset du along a wall and dv outwards from a centre point."""
    return (centre[0] + du * edge.direction[0] + dv * edge.normal[0], centre[1] + du * edge.direction[1] + dv * edge.normal[1])


def run_tests(b):
    z = b.zone("main")
    front, u_c, dist, z_plat = hall_geometry(b)
    assert len(z.storeys) == 9 and abs(z.top - 34.5) < 0.01
    assert abs(z_plat - 23.25) < 0.01, "platform must be the L7 floor the cableway model docks at"
    assert front.facing in ("W", "NW"), "the rope hall must face the river, got " + front.facing
    assert 8.0 < dist < 16.0 and HALL_HALF_WIDTH < u_c and u_c + HALL_HALF_WIDTH < front.length - 1.0, "hall must fit in the river front"
    assert z_plat + HALL_HEIGHT < z.top - 1.0, "hall needs a roof over it"
    # the hall really is cut out: the block has lost the volume of the hall and of the two cabin pits
    m = b.parts["mass_main"].mesh
    removed = z.polygon.area * z.height - m.volume
    expect = (dist + HALL_BACK) * 2 * HALL_HALF_WIDTH * HALL_HEIGHT + 2 * (dist + PIT_BACK) * 2 * PIT_HALF_WIDTH * PIT_DEPTH
    assert abs(removed - expect) / expect < 0.04, "hall cut %.0f m3, expected %.0f" % (removed, expect)
    floor = m.vertices[np.abs(m.vertices[:, 2] - z_plat) < 1e-3]
    pit = m.vertices[np.abs(m.vertices[:, 2] - (z_plat - PIT_DEPTH)) < 1e-3]
    assert len(floor) >= 8 and len(pit) >= 8, "platform floor and cabin pits must exist"
    assert abs(m.bounds[0][2]) < 0.01
    for name in ("door_street_left_swing", "door_street_right_swing"):
        assert b.joints[name].kind == "revolute"
    assert "sign_river" in b.parts and b.parts["sign_river"].mesh.bounds[1][2] < z.top + 4.5
    assert b.triangle_count() < 120000
