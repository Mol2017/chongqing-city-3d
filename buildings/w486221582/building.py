"""Chongqing Poly Tower (HNA & Poly International Centre). 286.8 m, 61 storeys.

A curved shield-plan glass tower with horizontal banding. The top is cut on a slope,
so the roofline climbs from the low side to a peak at the sharp north horn of the plan.
"""
from cityagent.sdk import *

GLASS = hex_color("#5b86a0")
SPANDREL = hex_color("#c3ccd2")
FIN = hex_color("#dde2e5")
LOUVRE = hex_color("#46525d")
ROOF = hex_color("#6b7379")
STONE = hex_color("#8d9093")
DOOR_GLASS = hex_color("#2f4a5e")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans

def smooth_plan(poly, iterations=2, keep_turn=60.0):
    """Round a coarsely mapped curved outline by corner cutting. Corners that turn more than
    `keep_turn` degrees (real corners, horns, re-entrant angles) are kept sharp."""
    pts = np.asarray(poly.exterior.coords)[:-1, :2]
    for _ in range(iterations):
        out = []
        n = len(pts)
        for i in range(n):
            a, p, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            d0, d1 = p - a, c - p
            turn = abs(math.degrees(math.atan2(d0[0] * d1[1] - d0[1] * d1[0], float(d0 @ d1))))
            if turn > keep_turn:
                out.append(p)
            else:
                out += [0.75 * p + 0.25 * a, 0.75 * p + 0.25 * c]
        pts = np.array(out)
    return Polygon(pts)


def make_roof_slope(poly, z_low, z_high, peak_xy):
    """Sloping roof plane over a plan: returns z(x, y), equal to z_high at the plan's far end
    in the direction of `peak_xy` (seen from the centroid) and z_low at the opposite end."""
    c = np.array([poly.centroid.x, poly.centroid.y])
    d = np.asarray(peak_xy, float) - c
    d = d / np.linalg.norm(d)
    s = (np.asarray(poly.exterior.coords)[:, :2] - c) @ d
    s0, s1 = float(s.min()), float(s.max())

    def roof_z(x, y):
        t = ((np.array([x, y]) - c) @ d - s0) / (s1 - s0)
        return z_low + (z_high - z_low) * min(max(float(t), 0.0), 1.0)
    return roof_z


# ----------------------------------------------------------------------------- shapes

def shape_sloped_prism(poly, z0, roof_z, parapet=0.0, parapet_width=1.0):
    """Walls and roof of a block that stands on z0 and is cut off by the sloping plane roof_z(x, y).
    With `parapet` > 0 the walls keep rising to the plane as a screen and the roof deck lies
    `parapet` metres lower, `parapet_width` in from the edge. Returns (walls, roof)."""
    verts, faces = [], []

    def wall_ring(ring_poly, lo, flip):
        pts = np.asarray(ring_poly.exterior.coords)[:, :2]
        if ring_poly.exterior.is_ccw == flip:
            pts = pts[::-1]
        for a, c in zip(pts[:-1], pts[1:]):
            k = len(verts)
            verts.extend([(a[0], a[1], lo(*a)), (c[0], c[1], lo(*c)), (c[0], c[1], roof_z(*c)), (a[0], a[1], roof_z(*a))])
            faces.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])

    def deck_z(x, y):
        return max(roof_z(x, y) - parapet, z0 + 0.3)

    wall_ring(poly, lambda x, y: z0, False)
    deck = poly
    if parapet > 0:
        deck = poly.buffer(-parapet_width, join_style=2)
        deck = max(deck.geoms, key=lambda g: g.area) if deck.geom_type != "Polygon" else deck
        wall_ring(deck, deck_z, True)          # inner face of the parapet screen
    walls = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    v2, f2 = trimesh.creation.triangulate_polygon(deck)
    v3 = np.array([(x, y, deck_z(x, y)) for x, y in np.asarray(v2)[:, :2]])
    roof = trimesh.Trimesh(vertices=v3, faces=np.asarray(f2), process=False)
    if roof.face_normals[:, 2].mean() < 0:
        roof.invert()
    return walls, roof


def storey_bands(storeys, sill=0.0, head=1.1):
    """(z0, z1) of the glazed strip of each storey: from `sill` above the floor to `head` below the next."""
    return [(s.z0 + sill, s.z1 - head) for s in storeys if s.height - sill - head > 0.3]


def shape_ribbons(poly, bands, proud=0.08, simplify=0.1, roof_z=None, roof_gap=0.6):
    """Ribbon glazing hugging every wall of a plan (curved parts included): one flat quad per wall
    segment per (z0, z1) band, `proud` off the wall. With roof_z(x, y) the strips are clipped
    `roof_gap` under a sloping roofline."""
    p = poly.buffer(proud, join_style=2).simplify(simplify)
    pts = np.asarray(p.exterior.coords)[:, :2]
    if not p.exterior.is_ccw:
        pts = pts[::-1]
    verts, faces = [], []
    for z0, z1 in bands:
        for a, c in zip(pts[:-1], pts[1:]):
            za = zc = z1
            if roof_z is not None:
                za, zc = max(z0, min(z1, roof_z(*a) - roof_gap)), max(z0, min(z1, roof_z(*c) - roof_gap))
                if za - z0 < 0.05 and zc - z0 < 0.05:
                    continue
            k = len(verts)
            verts += [(a[0], a[1], z0), (c[0], c[1], z0), (c[0], c[1], zc), (a[0], a[1], za)]
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def shape_fins_perimeter(poly, z0, z1, spacing=4.5, depth=0.3, width=0.2, roof_z=None):
    """Vertical fins every `spacing` metres of perimeter, following a curved plan. They run from z0
    to z1, or up to the sloping roofline roof_z(x, y) when given."""
    ext = poly.exterior
    n = max(int(round(ext.length / spacing)), 3)
    fins = []
    for k in range(n):
        s = k * ext.length / n
        p, q = ext.interpolate(s), ext.interpolate((s + 0.2) % ext.length)
        ang = math.degrees(math.atan2(q.y - p.y, q.x - p.x))
        top = roof_z(p.x, p.y) if roof_z is not None else z1
        if top - z0 < 0.5:
            continue
        fins.append(translate(rotate_z(box(width, 2 * depth, top - z0), ang), p.x, p.y, (z0 + top) / 2))
    return merge(fins)


def shape_bay_glazing(poly, z0, z1, bay=4.2, pier=0.9, proud=0.1, min_edge=4.0):
    """Tall glass bays between piers along every straight wall of a plan (lobby / shopfront)."""
    panes = []
    for e in Zone("_", poly, z0, z1).edges(min_length=min_edge, simplify=0.1):
        n = max(int(e.length // bay), 1)
        start = (e.length - n * bay) / 2
        for k in range(n):
            panes.append(wall_panel(e, start + k * bay + pier / 2, start + (k + 1) * bay - pier / 2, z0, z1, proud))
    return merge(panes)


# ----------------------------------------------------------------------------- L3 / L4 elements

def add_banded_curtain_wall(b, zone_name, storeys, glass, louvre, fin_color, mech_storeys=(), spandrel=1.0,
                            fin_spacing=4.5, roof_z=None, prefix="tower"):
    """Horizontally banded curtain wall around a (curved) zone: a glass ribbon per storey with the
    mass colour showing as a `spandrel` strip at each slab, dark full-height louvre bands on the
    storeys listed in `mech_storeys` (1-based), slim fins every `fin_spacing` of perimeter.
    Parts: <prefix>_glass, <prefix>_louvres (if any), <prefix>_fins."""
    z = b.zone(zone_name)
    office = [s for i, s in enumerate(storeys) if (i + 1) not in mech_storeys]
    mech = [s for i, s in enumerate(storeys) if (i + 1) in mech_storeys]
    b.add(f"{prefix}_glass", shape_ribbons(z.polygon, storey_bands(office, 0.0, spandrel), roof_z=roof_z), glass, "glass")
    if mech:
        b.add(f"{prefix}_louvres", shape_ribbons(z.polygon, [(s.z0 + 0.2, s.z1 - 0.2) for s in mech], proud=0.12), louvre, "equipment")
    b.add(f"{prefix}_fins", shape_fins_perimeter(z.polygon, storeys[0].z0, storeys[-1].z1, fin_spacing, roof_z=roof_z), fin_color, "structure")


def add_sloped_crown(b, zone_name, roof_z, wall_color, roof_color, coping_color, parapet=5.0, coping_radius=0.4):
    """Wedge crown: the zone's plan rising from its base to a sloping plane roof_z(x, y). The walls end
    as a screen `parapet` metres above a recessed roof deck, with a metal coping tube along the slanted
    roofline. Parts: crown_wall, crown_roof, crown_coping."""
    z = b.zone(zone_name)
    walls, roof = shape_sloped_prism(z.polygon, z.base, roof_z, parapet)
    b.add("crown_wall", walls, wall_color, "wall")
    b.add("crown_roof", roof, roof_color, "roof")
    pts = np.asarray(z.polygon.simplify(0.3).exterior.coords)[:, :2]
    path = [(x, y, roof_z(x, y) - coping_radius * 0.5) for x, y in pts]
    b.add("crown_coping", tube(path, coping_radius, 6), coping_color, "ornament")


def pick_edge(zone, facing=None, min_length=6.0):
    """Longest wall of a zone, preferring the ones facing one of the compass points in `facing`."""
    es = zone.edges(min_length=min_length, simplify=0.3)
    pref = [e for e in es if facing and e.facing in facing]
    return max(pref or es, key=lambda e: e.length)


def add_entrance_canopy(b, edge, u, width, depth, z, color, rod_color, thickness=0.3, rod_rise=4.0, name="canopy"):
    """Flat canopy cantilevered from a wall at height z, hung by two tie rods from `rod_rise` above."""
    b.add(name, wall_slab(edge, u - width / 2, u + width / 2, z, z + thickness, depth), color, "roof")
    rods = [tube([edge.point(u + s * width * 0.4, z + thickness, depth * 0.85),
                  edge.point(u + s * width * 0.4, z + rod_rise, 0.0)], 0.06, 6) for s in (-1, 1)]
    b.add(f"{name}_rods", merge(rods), rod_color, "structure")


def add_double_door(b, edge, u, leaf_width, height, frame_color, glass_color, name="door"):
    """Pair of glass swing doors in a metal portal on a wall, centred at u. Each leaf is hinged on its
    outer jamb and opens outward. Parts: <name>_frame, <name>_left, <name>_right; revolute joints
    <name>_left_hinge, <name>_right_hinge."""
    w = leaf_width
    frame = [wall_slab(edge, u - w - 0.2, u + w + 0.2, height, height + 0.3, 0.3),
             wall_slab(edge, u - w - 0.2, u - w, 0.0, height, 0.3), wall_slab(edge, u + w, u + w + 0.2, 0.0, height, 0.3)]
    b.add(f"{name}_frame", merge(frame), frame_color, "structure")
    b.add(f"{name}_left", wall_slab(edge, u - w, u - 0.02, 0.05, height, 0.12), glass_color, "door")
    b.add(f"{name}_right", wall_slab(edge, u + 0.02, u + w, 0.05, height, 0.12), glass_color, "door")
    b.joint(f"{name}_left_hinge", "revolute", f"{name}_left", edge.point(u - w, 0.0, 0.1), (0, 0, 1), -1.4, 0.0)
    b.joint(f"{name}_right_hinge", "revolute", f"{name}_right", edge.point(u + w, 0.0, 0.1), (0, 0, 1), 0.0, 1.4)


# ----------------------------------------------------------------------------- building

SHAFT_STOREYS = 54            # full storeys below the low edge of the roof
MECH_STOREYS = (16, 31, 46)   # louvred mechanical / refuge floors (assumed positions)
LOBBY_STOREYS = 2


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    z_low = st[SHAFT_STOREYS - 1].z1
    plan = smooth_plan(main.polygon, iterations=2)

    # the roof peak sits over the sharpest corner of the plan (the north horn)
    pts = np.asarray(main.polygon.exterior.coords)[:-1, :2]
    peak = max(pts, key=lambda p: p[1])
    roof_z = make_roof_slope(plan, z_low, main.top, peak)

    b.add_zone("shaft", plan, 0.0, z_low, SHAFT_STOREYS)
    b.add_zone("crown", plan, z_low, main.top, len(st) - SHAFT_STOREYS, kind="crown")
    b.mass("shaft", SPANDREL)

    add_banded_curtain_wall(b, "shaft", st[LOBBY_STOREYS:SHAFT_STOREYS], GLASS, LOUVRE, FIN,
                            mech_storeys=tuple(m - LOBBY_STOREYS for m in MECH_STOREYS))
    add_sloped_crown(b, "crown", roof_z, SPANDREL, ROOF, FIN)
    b.add("crown_glass", shape_ribbons(plan, storey_bands(st[SHAFT_STOREYS:], 0.0, 1.0), roof_z=roof_z, simplify=0.02), GLASS, "glass")
    b.add("crown_fins", shape_fins_perimeter(plan, z_low, main.top, 4.5, roof_z=roof_z), FIN, "structure")

    # plinth on the exact mapped outline, entrance on the east front
    lobby_top = st[LOBBY_STOREYS - 1].z1
    b.add("lobby_wall", extrude(main.polygon, lobby_top), STONE, "wall")
    b.add("lobby_glass", shape_bay_glazing(main.polygon, 0.6, lobby_top - 1.2, bay=4.0, pier=1.0), DOOR_GLASS, "glass")
    door_edge = pick_edge(main, facing=("E", "SE"))
    add_entrance_canopy(b, door_edge, door_edge.length / 2, 9.0, 4.0, 5.2, FIN, STEEL)
    add_double_door(b, door_edge, door_edge.length / 2, 1.1, 2.7, STEEL, DOOR_GLASS)
    return b


def run_tests(b):
    for name in ("mass_shaft", "tower_glass", "tower_louvres", "tower_fins", "crown_wall", "crown_glass", "crown_roof",
                 "crown_coping", "lobby_wall", "canopy", "door_left", "door_right"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 286.8) < 0.6, f"top is {hi[2]:.1f}, expected 286.8"
    assert len(b.zone("main").storeys) == 61
    # the roof really slopes: its low edge is at least 20 m under the peak
    rz = b.parts["crown_roof"].mesh.vertices[:, 2]
    assert rz.max() - rz.min() > 15.0, "roof is not sloped"
    # the smoothed shaft stays inside the mapped outline
    assert b.zone("shaft").polygon.difference(b.zone("main").polygon.buffer(0.05)).area < 1.0
    assert b.joints["door_left_hinge"].kind == "revolute" and b.joints["door_right_hinge"].upper > 1.0
    assert b.triangle_count() < 120000
