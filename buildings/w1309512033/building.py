"""复星国际中心 (Fosun International Center), Chongqing. 213 m by the map, 44 storeys.

A low commercial podium that steps back in planted terraces toward Luohan Temple, and a
faceted ("polyhedral") glass office tower whose corner chamfers swap sides with height.
"""
from cityagent.sdk import *

GLASS = hex_color("#557f93")
SPANDREL = hex_color("#89a3b0")
RIDGE = hex_color("#e1e6e8")
STONE = hex_color("#b9b2a6")
PODIUM_GLASS = hex_color("#3e5a66")
SHOP_GLASS = hex_color("#2b3d47")
DECK = hex_color("#8d9a7c")
RAIL = hex_color("#a9c4cb")
PLANT = hex_color("#8b9296")
ROOF = hex_color("#6a7175")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans

def shape_octagon(length, width, chamfers, angle=0.0, center=(0.0, 0.0)):
    """Rectangle with an individual 45-degree chamfer on each corner, as 8 points, counter-clockwise.
    `chamfers` = (south-east, north-east, north-west, south-west) in the rectangle's own frame."""
    l, w = length / 2, width / 2
    c0, c1, c2, c3 = [max(c, 0.6) for c in chamfers]
    pts = np.array([(l - c0, -w), (l, -w + c0), (l, w - c1), (l - c1, w), (-l + c2, w), (-l, w - c2), (-l, -w + c3), (-l + c3, -w)])
    a = math.radians(angle)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return pts @ rot.T + np.asarray(center, float)


def ring_at(sections, z):
    """Ring of a faceted tower at height z: linear blend between the two key sections around it.
    `sections` is [(ring, z), ...] with matching rings, rising."""
    for (r0, z0), (r1, z1) in zip(sections[:-1], sections[1:]):
        if z <= z1 or (r1 is sections[-1][0]):
            t = min(max((z - z0) / (z1 - z0), 0.0), 1.0)
            return (1 - t) * np.asarray(r0) + t * np.asarray(r1)
    return np.asarray(sections[-1][0])


def faceted_sections(length, width, keys, z0, z1, angle, center):
    """Key sections of a faceted tower. `keys` = [(height_fraction, scale, chamfers), ...]; each gives an
    octagon of `length*scale` x `width*scale` at z0 + fraction * (z1 - z0)."""
    return [(shape_octagon(length * s, width * s, ch, angle, center), z0 + f * (z1 - z0)) for f, s, ch in keys]


def cut_back_from(poly, direction, distance, keep=None):
    """Plan with a strip `distance` deep removed from every side that faces `direction` (a terrace step
    toward a view). `keep` is a polygon that is never cut (a tower foot). Returns the largest piece."""
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    p = poly.intersection(affinity.translate(poly, -d[0] * distance, -d[1] * distance))
    if keep is not None:
        p = unary_union([p, keep.intersection(poly)])
    p = p.buffer(-0.5).buffer(0.5, join_style=2)
    return max(p.geoms, key=lambda g: g.area) if p.geom_type != "Polygon" else p


# ----------------------------------------------------------------------------- shapes

def shape_faceted_body(sections, levels):
    """Closed solid of a faceted tower: one ring per level in `levels` (rising z), blended from the key sections."""
    return loft([(ring_at(sections, z), z) for z in levels])


def shape_facet_ribbons(sections, bands, proud=0.1):
    """Glass ribbons on a faceted tower: for each (z0, z1) band one quad per facet, pushed `proud` off the wall."""
    verts, faces = [], []
    for z0, z1 in bands:
        lo, hi = ring_at(sections, z0), ring_at(sections, z1)
        n = len(lo)
        for i in range(n):
            j = (i + 1) % n
            e = lo[j] - lo[i]
            L = np.linalg.norm(e)
            if L < 0.3:
                continue
            nrm = np.array([e[1], -e[0]]) / L * proud
            k = len(verts)
            verts += [(*(lo[i] + nrm), z0), (*(lo[j] + nrm), z0), (*(hi[j] + nrm), z1), (*(hi[i] + nrm), z1)]
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def shape_facet_lines(sections, spacing=None, width=0.3, proud=0.2):
    """Straight bars lying on a faceted tower between consecutive key sections, pushed `proud` outward so
    they stand clear of the glass. spacing=None: one bar on each facet edge (the ridges). With a spacing:
    bars about every `spacing` metres across each facet."""
    bars = []
    for (r0, z0), (r1, z1) in zip(sections[:-1], sections[1:]):
        r0, r1 = np.asarray(r0), np.asarray(r1)
        c0, c1 = r0.mean(axis=0), r1.mean(axis=0)
        r0 = r0 + (r0 - c0) / np.linalg.norm(r0 - c0, axis=1, keepdims=True) * proud
        r1 = r1 + (r1 - c1) / np.linalg.norm(r1 - c1, axis=1, keepdims=True) * proud
        n = len(r0)
        for i in range(n):
            j = (i + 1) % n
            if spacing is None:
                fr = [0.0]
            else:
                m = int(max(np.linalg.norm(r0[j] - r0[i]), np.linalg.norm(r1[j] - r1[i])) // spacing)
                fr = [k / (m + 1) for k in range(1, m + 1)]
            for f in fr:
                p0 = (1 - f) * r0[i] + f * r0[j]
                p1 = (1 - f) * r1[i] + f * r1[j]
                bars.append(beam((p0[0], p0[1], z0), (p1[0], p1[1], z1), width))
    return merge(bars)


def shape_wall_ring(poly, thickness, z0, height):
    """Hollow ring wall following a plan outline, `thickness` deep, from z0 up `height` (parapets, screens)."""
    return extrude(poly.difference(poly.buffer(-thickness, join_style=2)), height, z0)


def shape_bay_glazing(poly, z0, z1, bay=4.2, pier=0.9, proud=0.1, min_edge=4.0):
    """Tall glass bays between piers along every straight wall of a plan (lobby / shopfront)."""
    panes = []
    for e in Zone("_", poly, z0, z1).edges(min_length=min_edge, simplify=0.1):
        n = max(int(e.length // bay), 1)
        start = (e.length - n * bay) / 2
        for k in range(n):
            panes.append(wall_panel(e, start + k * bay + pier / 2, start + (k + 1) * bay - pier / 2, z0, z1, proud))
    return merge(panes)


# ----------------------------------------------------------------------------- L1 / L3 / L4 elements

def add_terraced_podium(b, base_zone, storeys, steps, view_direction, keep, wall_color, band_glass, deck_color,
                        rail_color, rail_height=1.2, prefix="podium"):
    """Podium that steps back in terraces toward a view. `steps` = [(first_storey_index, cut_m), ...] rising:
    each tier is the mapped outline with `cut_m` removed from the sides facing `view_direction`.
    Every step gets a planted deck and a glass balustrade. Adds zones <prefix>_1.. and parts
    <prefix>_wall_k, <prefix>_bands_k, terrace_deck_k, terrace_rail_k. Returns the zone names."""
    base = b.zone(base_zone).polygon
    names, prev = [], None
    for k, (first, cut) in enumerate(steps):
        last = steps[k + 1][0] if k + 1 < len(steps) else len(storeys)
        st = storeys[first:last]
        poly = base if cut <= 0 else cut_back_from(base, view_direction, cut, keep)
        name = f"{prefix}_{k + 1}"
        z = b.add_zone(name, poly, st[0].z0, st[-1].z1, len(st))
        b.mass(name, wall_color, name=f"{prefix}_wall_{k + 1}")
        b.window_bands(name, band_glass, name=f"{prefix}_bands_{k + 1}", sill=1.0, head=0.8, margin=1.2,
                       storeys=st if k else st[1:], edges=z.edges(min_length=5.0))
        if prev is not None:
            step = prev.polygon.difference(poly.buffer(0.01))
            if step.area > 5:
                b.add(f"terrace_deck_{k}", extrude(step, 0.25, prev.top), deck_color, "floor")
                rail = extrude(step.difference(step.buffer(-0.12, join_style=2)).difference(poly.buffer(0.3)), rail_height, prev.top)
                b.add(f"terrace_rail_{k}", rail, rail_color, "balcony")
        names.append(name)
        prev = z
    return names


def add_faceted_tower(b, zone_name, sections, storeys, glass, spandrel_color, ridge_color, spandrel=1.0,
                      fin_spacing=4.5, prefix="tower"):
    """Faceted ('polyhedral') glass tower lofted through key octagon sections. The body shows as the
    spandrel colour between glass ribbons; facet edges get metal ridge bars and each facet slim fins.
    Parts: <prefix>_body, <prefix>_glass, <prefix>_ridges, <prefix>_fins."""
    levels = [storeys[0].z0] + [s.z1 for s in storeys]
    b.add(f"{prefix}_body", shape_faceted_body(sections, levels), spandrel_color, "wall")
    b.add(f"{prefix}_glass", shape_facet_ribbons(sections, [(s.z0, s.z1 - spandrel) for s in storeys]), glass, "glass")
    b.add(f"{prefix}_ridges", shape_facet_lines(sections, None, 0.45), ridge_color, "structure")
    b.add(f"{prefix}_fins", shape_facet_lines(sections, fin_spacing, 0.22), ridge_color, "structure")


def add_roof_plant(b, zone_name, roof_z, length, width, height, color, angle=0.0, offset=(0.0, 0.0), name="roof_plant"):
    """Plant / lift-overrun box standing on a roof, centred on the zone plus `offset`, turned `angle` degrees."""
    c = b.zone(zone_name).polygon.centroid
    m = rotate_z(box(length, width, height, center=(0, 0, height / 2)), angle)
    b.add(name, translate(m, c.x + offset[0], c.y + offset[1], roof_z), color, "equipment")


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

TOWER_CENTER = (11.0, 37.0)          # centre of the north lobe (largest inscribed circle of the outline)
TOWER_LENGTH, TOWER_WIDTH, TOWER_ANGLE = 39.0, 36.0, 28.0   # long side parallel to the lobe's south-east edge
# (height fraction, scale, chamfers SE/NE/NW/SW): the big chamfers swap corners twice on the way up
TOWER_KEYS = [(0.00, 1.00, (11.0, 3.0, 11.0, 3.0)),
              (0.45, 1.00, (3.0, 12.0, 3.0, 12.0)),
              (0.85, 0.96, (12.0, 3.5, 12.0, 3.5)),
              (1.00, 0.90, (8.0, 8.0, 8.0, 8.0))]
PODIUM_STEPS = [(0, 0.0), (2, 9.0), (4, 18.0)]   # (first storey index, strip cut toward the temple)
PODIUM_STOREYS = 5
TEMPLE_DIRECTION = (46.0, -49.5)     # from this building's origin to the Luohan Temple hall (map)


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    tower_st = st[:-1]                       # the last storey is the crown parapet
    roof_z = tower_st[-1].z1

    sections = faceted_sections(TOWER_LENGTH, TOWER_WIDTH, TOWER_KEYS, 0.0, roof_z, TOWER_ANGLE, TOWER_CENTER)
    foot = Polygon(sections[0][0])
    b.add_zone("tower", foot, 0.0, roof_z, len(tower_st))
    b.add_zone("crown", Polygon(sections[-1][0]), roof_z, main.top, 1, kind="crown")

    add_terraced_podium(b, "main", st[:PODIUM_STOREYS], PODIUM_STEPS, TEMPLE_DIRECTION, foot.buffer(3.0),
                        STONE, PODIUM_GLASS, DECK, RAIL)
    top_tier = b.zone(f"podium_{len(PODIUM_STEPS)}")
    b.add("podium_roof", extrude(top_tier.inset(0.6), 0.3, top_tier.top), ROOF, "roof")
    b.add("podium_glass", shape_bay_glazing(main.polygon, 0.5, st[0].z1 - 0.6, bay=6.0, pier=1.4, min_edge=8.0), SHOP_GLASS, "glass")

    add_faceted_tower(b, "tower", sections, tower_st, GLASS, SPANDREL, RIDGE)
    crown = b.zone("crown")
    b.add("crown_parapet", shape_wall_ring(crown.polygon, 0.5, roof_z, crown.height), GLASS, "glass")
    b.add("crown_roof", extrude(crown.inset(0.3), 0.3, roof_z), ROOF, "roof")
    add_roof_plant(b, "crown", roof_z + 0.3, 16.0, 12.0, 3.5, PLANT, TOWER_ANGLE)

    door_edge = pick_edge(b.zone("podium_1"), facing=("NW", "W", "N"))
    add_entrance_canopy(b, door_edge, door_edge.length / 2, 16.0, 5.0, 5.4, RIDGE, STEEL)
    add_revolving_door(b, door_edge, door_edge.length / 2, 1.8, 3.0, STEEL, SHOP_GLASS)
    return b


def run_tests(b):
    for name in ("podium_wall_1", "podium_wall_3", "podium_bands_2", "terrace_deck_1", "terrace_deck_2", "terrace_rail_1",
                 "tower_body", "tower_glass", "tower_ridges", "tower_fins", "crown_parapet", "roof_plant", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 213.0) < 0.5, f"top is {hi[2]:.1f}, expected 213"
    assert len(b.zone("main").storeys) == 44
    fp = b.zone("main").polygon
    # the tower plate is a fraction of the mapped outline and stands inside it
    assert b.zone("tower").polygon.area < 0.3 * fp.area
    assert b.zone("tower").polygon.difference(fp.buffer(0.5)).area < 1.0, "tower foot leaves the mapped outline"
    # the widest tower section anywhere up the shaft also stays over the podium outline
    body = b.parts["tower_body"].mesh.vertices
    assert sum(not fp.buffer(1.5).contains(Polygon([(x, y), (x + .01, y), (x, y + .01)]).centroid) for x, y, _ in body[::7]) == 0, \
        "tower body leans out past the mapped outline"
    # podium steps away from the temple: each tier is smaller and its centroid moves away
    a1, a2, a3 = (b.zone(f"podium_{k}").polygon for k in (1, 2, 3))
    assert a1.area > a2.area > a3.area
    d = np.array(TEMPLE_DIRECTION) / np.linalg.norm(TEMPLE_DIRECTION)
    assert (np.array(a3.centroid.coords[0]) - np.array(a1.centroid.coords[0])) @ d < 0
    # podium is low compared with the tower
    assert b.zone("podium_3").top < 0.15 * b.height
    assert "door_main_spin" in b.joints
    assert b.triangle_count() < 120000
