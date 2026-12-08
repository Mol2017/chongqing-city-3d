"""Evergrande Liberation Monument Centre Tower 1, Chongqing. 223 m, 46 storeys (map tags).

Only the tags are sourced: glass, flat roof, rounded-square plan. Modelled as a rounded-corner
glass shaft with a fin curtain wall, three louvre bands and an open glass screen round the roof.
"""
from cityagent.sdk import *

GLASS = hex_color("#486f84")
SPANDREL = hex_color("#6d8b9a")
FIN = hex_color("#cfd6d9")
LOUVRE = hex_color("#3f4a54")
SCREEN_GLASS = hex_color("#4f788d")
ROOF = hex_color("#6a7175")
PLANT = hex_color("#8b9296")
STONE = hex_color("#6f6f6c")
BMU = hex_color("#c9a23c")
DOOR_GLASS = hex_color("#27404d")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- shapes

def storey_bands(storeys, sill=0.0, head=1.1):
    """(z0, z1) of the glazed strip of each storey: from `sill` above the floor to `head` below the next."""
    return [(s.z0 + sill, s.z1 - head) for s in storeys if s.height - sill - head > 0.3]


def shape_ribbons(poly, bands, proud=0.08, simplify=0.05):
    """Ribbon glazing hugging every wall of a plan (round corners included): one flat quad per wall
    segment per (z0, z1) band, standing `proud` off the wall. 2 triangles per quad."""
    p = poly.buffer(proud, join_style=2).simplify(simplify)
    pts = np.asarray(p.exterior.coords)[:, :2]
    if not p.exterior.is_ccw:
        pts = pts[::-1]
    verts, faces = [], []
    for z0, z1 in bands:
        for a, c in zip(pts[:-1], pts[1:]):
            k = len(verts)
            verts += [(a[0], a[1], z0), (c[0], c[1], z0), (c[0], c[1], z1), (a[0], a[1], z1)]
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def shape_fins_perimeter(poly, z0, z1, spacing=1.5, depth=0.3, width=0.18):
    """Vertical fins every `spacing` metres of perimeter, turning with the wall (works round corners)."""
    ext = poly.exterior
    n = max(int(round(ext.length / spacing)), 3)
    fins = []
    for k in range(n):
        s = k * ext.length / n
        p, q = ext.interpolate(s), ext.interpolate((s + 0.2) % ext.length)
        ang = math.degrees(math.atan2(q.y - p.y, q.x - p.x))
        fins.append(translate(rotate_z(box(width, 2 * depth, z1 - z0), ang), p.x, p.y, (z0 + z1) / 2))
    return merge(fins)


def shape_wall_ring(poly, thickness, z0, height):
    """Hollow ring wall following a plan outline, `thickness` deep, from z0 up `height` (parapets, screens)."""
    inner = poly.buffer(-thickness, join_style=2)
    return extrude(poly.difference(inner), height, z0)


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

def add_perimeter_curtain_wall(b, zone_name, storeys, glass, louvre, fin_color, mech_storeys=(), spandrel=0.9,
                               fin_spacing=1.5, fin_depth=0.3, prefix="tower"):
    """Unitised curtain wall wrapping a whole zone, round corners included: a glass ribbon per storey
    (the mass colour shows as a `spandrel` strip at each slab), dark louvre bands on the storeys in
    `mech_storeys` (1-based within `storeys`), fins every `fin_spacing` of perimeter.
    Parts: <prefix>_glass, <prefix>_louvres, <prefix>_fins."""
    z = b.zone(zone_name)
    office = [s for i, s in enumerate(storeys) if (i + 1) not in mech_storeys]
    mech = [s for i, s in enumerate(storeys) if (i + 1) in mech_storeys]
    b.add(f"{prefix}_glass", shape_ribbons(z.polygon, storey_bands(office, 0.0, spandrel)), glass, "glass")
    if mech:
        b.add(f"{prefix}_louvres", shape_ribbons(z.polygon, [(s.z0 + 0.2, s.z1 - 0.2) for s in mech], proud=0.12), louvre, "equipment")
    b.add(f"{prefix}_fins", shape_fins_perimeter(z.polygon, storeys[0].z0, storeys[-1].z1, fin_spacing, fin_depth), fin_color, "structure")


def add_glass_crown_screen(b, zone_name, deck_lift, glass, fin_color, roof_color, thickness=0.4, fin_spacing=1.5,
                           transom_spacing=2.5):
    """Flat-roof crown: the facade carries on above the last floor as an open glass screen wall the full
    height of the zone, round a roof deck `deck_lift` above the zone base. The screen is divided by fins
    and by a transom rail every `transom_spacing`, and capped by a coping.
    Parts: crown_screen, crown_screen_fins (fins, transoms, coping), crown_roof."""
    z = b.zone(zone_name)
    b.add("crown_screen", shape_wall_ring(z.polygon, thickness, z.base, z.height), glass, "glass")
    n = max(int(round(z.height / transom_spacing)), 1)
    rails = [(z.base + k * z.height / n - 0.15, z.base + k * z.height / n + 0.15) for k in range(n)]
    frame = [shape_fins_perimeter(z.polygon, z.base, z.top, fin_spacing), shape_ribbons(z.polygon, rails, proud=0.1),
             shape_wall_ring(z.polygon.buffer(0.15, join_style=1), thickness + 0.3, z.top - 0.4, 0.4)]
    b.add("crown_screen_fins", merge(frame), fin_color, "structure")
    b.add("crown_roof", extrude(z.inset(thickness * 0.5), deck_lift, z.base), roof_color, "roof")
    return z.base + deck_lift


def add_roof_plant(b, zone_name, roof_z, length, width, height, color, angle=0.0, offset=(0.0, 0.0), name="roof_plant"):
    """Plant / lift-overrun box standing on a roof, centred on the zone plus `offset`, turned `angle` degrees."""
    c = b.zone(zone_name).polygon.centroid
    m = rotate_z(box(length, width, height, center=(0, 0, height / 2)), angle)
    b.add(name, translate(m, c.x + offset[0], c.y + offset[1], roof_z), color, "equipment")


def add_bmu_crane(b, xy, roof_z, mast_height, jib_length, color, name="bmu"):
    """Window-cleaning crane (building maintenance unit): a fixed base on the roof and a mast + jib that
    slews about the vertical axis. Parts: <name>_base, <name>_crane; continuous joint <name>_slew."""
    x, y = xy
    b.add(f"{name}_base", box(2.4, 2.4, 0.8, center=(x, y, roof_z + 0.4)), color, "equipment")
    top = roof_z + 0.8 + mast_height
    crane = [cylinder(0.45, mast_height, 12, base=(x, y, roof_z + 0.8)),
             beam((x - jib_length * 0.25, y, top), (x + jib_length * 0.75, y, top), 0.6, 0.7),
             box(1.6, 1.4, 1.2, center=(x - jib_length * 0.25, y, top))]
    b.add(f"{name}_crane", merge(crane), color, "equipment")
    b.joint(f"{name}_slew", "continuous", f"{name}_crane", (x, y, roof_z + 0.8), (0, 0, 1))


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


def add_revolving_door(b, edge, u, radius, height, frame_color, glass_color, name="door_main"):
    """Revolving door standing against a wall: a fixed drum (floor ring, roof disc, two posts) named
    <name>_drum and four glass wings <name> that spin about the vertical axis (continuous joint <name>_spin)."""
    c = edge.point(u, 0.0, radius + 0.05)
    drum = [cylinder(radius, 0.3, 20, base=(c[0], c[1], height)), cylinder(radius, 0.08, 20, base=(c[0], c[1], 0.0))]
    for s in (-1, 1):
        drum.append(cylinder(0.08, height, 8, base=tuple(edge.point(u + s * radius, 0.0, radius + 0.05))))
    b.add(f"{name}_drum", merge(drum), frame_color, "structure")
    wings = merge([rotate_z(box(2 * radius - 0.1, 0.06, height - 0.1, center=(0, 0, height / 2)), a) for a in (edge.angle + 45, edge.angle + 135)])
    b.add(name, translate(wings, c[0], c[1], 0.0), glass_color, "door")
    b.joint(f"{name}_spin", "continuous", name, (c[0], c[1], 0.0), (0, 0, 1))


# ----------------------------------------------------------------------------- building

CROWN_STOREYS = 2             # top storeys taken by the open screen
LOBBY_STOREYS = 2
MECH_STOREYS = (12, 24, 36)   # refuge / plant floors (assumed positions)
DECK_LIFT = 2.0


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    n_shaft = len(st) - CROWN_STOREYS
    z_shaft = st[n_shaft - 1].z1
    _, _, _, ang = oriented_box(main.polygon)

    b.add_zone("shaft", main.polygon, 0.0, z_shaft, n_shaft)
    b.add_zone("crown", main.polygon, z_shaft, main.top, CROWN_STOREYS, kind="crown")
    b.mass("shaft", SPANDREL)

    add_perimeter_curtain_wall(b, "shaft", st[LOBBY_STOREYS:n_shaft], GLASS, LOUVRE, FIN,
                               mech_storeys=tuple(m - LOBBY_STOREYS for m in MECH_STOREYS))
    roof_z = add_glass_crown_screen(b, "crown", DECK_LIFT, SCREEN_GLASS, FIN, ROOF)
    add_roof_plant(b, "crown", roof_z, 16.0, 12.0, 5.0, PLANT, ang)
    c = main.polygon.centroid
    r = math.radians(ang + 45)
    add_bmu_crane(b, (c.x + 13.0 * math.cos(r) * 1.25, c.y + 13.0 * math.sin(r) * 1.25), roof_z, 6.5, 9.0, BMU)

    lobby_top = st[LOBBY_STOREYS - 1].z1
    lobby_poly = main.polygon.buffer(0.3, join_style=1)
    b.add("lobby_wall", extrude(lobby_poly, lobby_top), STONE, "wall")
    b.add("lobby_glass", shape_bay_glazing(lobby_poly, 0.5, lobby_top - 1.0, bay=4.5, pier=0.8), DOOR_GLASS, "glass")
    door_edge = pick_edge(Zone("lobby", lobby_poly, 0.0, lobby_top), facing=("SW", "S", "W"))
    add_entrance_canopy(b, door_edge, door_edge.length / 2, 11.0, 4.5, 5.6, FIN, STEEL)
    add_revolving_door(b, door_edge, door_edge.length / 2, 1.6, 3.0, STEEL, DOOR_GLASS)
    return b


def run_tests(b):
    for name in ("mass_shaft", "tower_glass", "tower_louvres", "tower_fins", "crown_screen", "crown_roof", "roof_plant",
                 "bmu_crane", "lobby_glass", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 223.0) < 2.5, f"top is {hi[2]:.1f}, expected about 223"
    assert len(b.zone("main").storeys) == 46
    # flat roof: the deck is level and below the screen top
    rz = b.parts["crown_roof"].mesh.vertices[:, 2]
    assert rz.max() < b.zone("crown").top - 5.0
    # roof equipment stands on the deck, inside the screen
    for name in ("roof_plant", "bmu_base"):
        m = b.parts[name].mesh
        assert abs(m.bounds[0][2] - rz.max()) < 0.05, name
        assert all(b.zone("crown").polygon.contains(Polygon([(x, y) for x, y, _ in m.vertices]).convex_hull.centroid) for _ in (0,))
    assert b.joints["bmu_slew"].kind == "continuous" and "door_main_spin" in b.joints
    assert b.triangle_count() < 120000
