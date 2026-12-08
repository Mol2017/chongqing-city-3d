"""Yingli International Finance Centre (Yingli Tower), Chongqing. 288 m, 58 storeys.

A stepped glass shaft: the corners retreat twice as the tower rises, each setback
closed by a curved glass shoulder, and the top curves inward to a single pinnacle
wrapped in a diamond lattice.
"""
from cityagent.sdk import *

GLASS = hex_color("#4d7693")
GLASS_CROWN = hex_color("#3f6682")
SPANDREL = hex_color("#7d98ab")
FIN = hex_color("#d6dce0")
STONE = hex_color("#8a8e92")
LATTICE = hex_color("#e3e7ea")
DOOR_GLASS = hex_color("#2f4a5e")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans

def rect_plan(length, width, angle=0.0, center=(0.0, 0.0)):
    """Rectangle `length` x `width`, long side turned `angle` degrees from east."""
    p = Polygon([(-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2)])
    return affinity.translate(affinity.rotate(p, angle, origin=(0, 0)), center[0], center[1])


def shape_stepped_corner_plan(length, width, notch, corner_radius, angle=0.0, center=(0.0, 0.0), arc_segments=6):
    """Tower plan with retreating corners: a rectangle whose four corners are notched back
    by `notch` metres, each notch refilled by a convex round of `corner_radius`.
    notch=0 gives a plain rounded rectangle. Returns a shapely polygon."""
    r = min(corner_radius, length / 2 - 0.5, width / 2 - 0.5)
    core = rect_plan(length - 2 * r, width - 2 * r).buffer(r, resolution=arc_segments)
    if notch > 0:
        core = unary_union([core, rect_plan(length - 2 * notch, width), rect_plan(length, width - 2 * notch)])
    return affinity.translate(affinity.rotate(core, angle, origin=(0, 0)), center[0], center[1])


def radial_ring(poly, n=64, center=None):
    """n boundary points of a star-shaped plan, one per equal angle step seen from `center`.
    Rings of different plans made this way line up point for point, so they can be lofted."""
    c = np.array(center if center is not None else (poly.centroid.x, poly.centroid.y), dtype=float)
    pts = np.asarray(poly.exterior.coords)[:, :2]
    a, e = pts[:-1], pts[1:] - pts[:-1]
    w = a - c
    out = []
    for th in np.linspace(0, 2 * math.pi, n, endpoint=False):
        d = np.array([math.cos(th), math.sin(th)])
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        t = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den
        s = (w[:, 0] * d[1] - w[:, 1] * d[0]) / den
        ok = (t > 0) & (s >= -1e-9) & (s <= 1 + 1e-9)
        out.append(c + d * t[ok].max())
    return np.array(out)


# ----------------------------------------------------------------------------- shapes

def shape_curved_cap(ring_low, ring_high, z0, height, steps=6, profile="shoulder", power=2.4):
    """Curved glass cap lofted from `ring_low` at z0 to `ring_high` at z0+height (matching rings).
    profile 'shoulder': quarter ellipse, vertical at the foot and flat at the top (setback cap).
    profile 'ogive': stays near the foot plan then sweeps in (`power` > 1) - a bullet-shaped crown."""
    a, c = np.asarray(ring_low, float), np.asarray(ring_high, float)
    sections = []
    for k in range(steps + 1):
        t = k / steps
        if profile == "shoulder":
            s = t * math.pi / 2
            f, g = 1 - math.cos(s), math.sin(s)
        else:
            f, g = t ** power, t
        sections.append((a + (c - a) * f, z0 + height * g))
    return loft(sections), sections


def shape_diagrid(sections, width=0.35):
    """Diamond lattice of bars laid over a lofted surface. `sections` is [(ring, z), ...] with
    matching rings; bars join every other point of one ring to its two neighbours on the next."""
    bars = []
    for k in range(len(sections) - 1):
        (r0, z0), (r1, z1) = sections[k], sections[k + 1]
        n = len(r0)
        for i in range(n):
            if (i + k) % 2:
                continue
            p0 = (r0[i][0], r0[i][1], z0)
            for j in ((i + 1) % n, (i - 1) % n):
                p1 = (r1[j][0], r1[j][1], z1)
                if math.dist(p0, p1) > 0.4:
                    bars.append(beam(p0, p1, width))
    return merge(bars)


def storey_bands(storeys, sill=0.0, head=1.1):
    """(z0, z1) of the glazed strip of each storey: from `sill` above the floor to `head` below the next."""
    return [(s.z0 + sill, s.z1 - head) for s in storeys if s.height - sill - head > 0.3]


def shape_ribbons(poly, bands, proud=0.08, simplify=0.1):
    """Ribbon glazing hugging every wall of a plan (curved parts included): one flat quad per
    wall segment per (z0, z1) band, standing `proud` off the wall. 2 triangles per quad."""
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


def shape_fins(poly, z0, z1, spacing=1.6, depth=0.35, width=0.2, min_edge=3.0):
    """Vertical fins on every straight wall of a plan longer than `min_edge`, from z0 to z1."""
    fins = []
    for e in Zone("_", poly, z0, z1).edges(min_length=min_edge, simplify=0.1):
        n = max(int(round(e.length / spacing)), 1)
        for k in range(n + 1):
            m = rotate_z(box(width, depth + 0.1, z1 - z0), e.angle)
            fins.append(translate(m, *e.point(k * e.length / n, (z0 + z1) / 2, depth / 2 - 0.05)))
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

def add_curtain_wall(b, zone_name, tag, storeys, glass, fin_color, fin_spacing=1.6, fin_depth=0.25,
                     spandrel=0.8, sill=0.0):
    """Glass curtain wall on a zone: ribbon glazing per storey (a `spandrel` strip of the mass colour
    is left at every slab) plus vertical fins at `fin_spacing`. Parts: tower_glass_<tag>, tower_fins_<tag>."""
    z = b.zone(zone_name)
    b.add(f"tower_glass_{tag}", shape_ribbons(z.polygon, storey_bands(storeys, sill, spandrel)), glass, "glass")
    b.add(f"tower_fins_{tag}", shape_fins(z.polygon, storeys[0].z0, storeys[-1].z1, fin_spacing, fin_depth), fin_color, "structure")


def add_setback_shoulder(b, name, lower_zone, upper_zone, height, color, n=72, steps=6):
    """Curved glass shoulder closing a setback: lofts from the plan of `lower_zone` at its top
    to the plan of `upper_zone`, `height` metres higher."""
    lo, up = b.zone(lower_zone), b.zone(upper_zone)
    c = (up.polygon.centroid.x, up.polygon.centroid.y)
    mesh, _ = shape_curved_cap(radial_ring(lo.polygon, n, c), radial_ring(up.polygon, n, c), lo.top, height, steps)
    b.add(name, mesh, color, "glass")


def add_ogive_crown(b, zone_name, tip_z, tip_radius, glass, lattice, pinnacle_height=2.0, n=40, steps=10,
                    power=2.4, bar=0.35):
    """Glazed crown that curves inward from the plan of `zone_name` at its base to a small ring at
    `tip_z`, wrapped in a diamond lattice, with a finial of `pinnacle_height` on top.
    Parts: crown_glass, crown_diagrid, crown_pinnacle."""
    z = b.zone(zone_name)
    c = (z.polygon.centroid.x, z.polygon.centroid.y)
    foot = radial_ring(z.polygon, n, c)
    tip = radial_ring(Polygon(ring(tip_radius, n=n, center=c)), n, c)
    mesh, sections = shape_curved_cap(foot, tip, z.base, tip_z - z.base, steps, "ogive", power)
    b.add("crown_glass", mesh, glass, "glass")
    b.add("crown_diagrid", shape_diagrid(sections, bar), lattice, "structure")
    b.add("crown_pinnacle", cone(tip_radius, pinnacle_height, 12, base=(c[0], c[1], tip_z - 0.05)), lattice, "ornament")


def add_pilasters(b, name, zone_name, inset, z0, z1, width, depth, color, min_edge=8.0):
    """Pair of full-height vertical strips on every long wall of a zone, each `inset` metres in from
    the wall's ends: frames a central shaft on each face."""
    ms = []
    for e in b.zone(zone_name).edges(min_length=min_edge, simplify=0.3):
        for u in (inset, e.length - inset):
            ms.append(wall_slab(e, u - width / 2, u + width / 2, z0, z1, depth))
    b.add(name, merge(ms), color, "structure")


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

TIER_B_FROM = 27      # storeys in tier a
TIER_C_FROM = 39      # storeys in tiers a + b
CROWN_FROM = 49       # storeys below the crown
SHOULDER_H = 9.0
NOTCH_B, ROUND_B = 5.0, 11.0     # corner retreat of tier b: notch depth, radius of the round refill
NOTCH_C, ROUND_C = 9.0, 15.0
SPIRE_H = 9.0
ROUND_A = 3.0                    # corner radius of the full plan (tier a)


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), L, W, ang = oriented_box(main.polygon)
    st = main.storeys
    z_b, z_c, z_crown = st[TIER_B_FROM - 1].z1, st[TIER_C_FROM - 1].z1, st[CROWN_FROM - 1].z1

    # L1 refinement: three tiers with retreating corners, then the crown
    b.add_zone("tier_a", shape_stepped_corner_plan(L, W, 0.0, ROUND_A, ang, (cx, cy)), 0.0, z_b, TIER_B_FROM)
    b.add_zone("tier_b", shape_stepped_corner_plan(L, W, NOTCH_B, ROUND_B, ang, (cx, cy)), z_b, z_c, TIER_C_FROM - TIER_B_FROM)
    b.add_zone("tier_c", shape_stepped_corner_plan(L, W, NOTCH_C, ROUND_C, ang, (cx, cy)), z_c, z_crown, CROWN_FROM - TIER_C_FROM)
    b.add_zone("crown", b.zone("tier_c").polygon, z_crown, main.top, len(st) - CROWN_FROM, kind="crown")

    for tag in "abc":
        b.mass(f"tier_{tag}", SPANDREL)

    # L3 curtain wall
    add_curtain_wall(b, "tier_a", "a", st[2:TIER_B_FROM], GLASS, FIN)
    add_curtain_wall(b, "tier_b", "b", st[TIER_B_FROM:TIER_C_FROM], GLASS, FIN)
    add_curtain_wall(b, "tier_c", "c", st[TIER_C_FROM:CROWN_FROM], GLASS, FIN)

    # L4 setback shoulders and crown
    add_setback_shoulder(b, "shoulder_b", "tier_a", "tier_b", SHOULDER_H, GLASS)
    add_setback_shoulder(b, "shoulder_c", "tier_b", "tier_c", SHOULDER_H, GLASS)
    add_ogive_crown(b, "crown", main.top - SPIRE_H, 0.9, GLASS_CROWN, LATTICE, pinnacle_height=SPIRE_H, power=1.35, steps=12)
    # the central shaft of each face reads through all tiers: pilasters on the lines where tier c's arms end
    add_pilasters(b, "tower_pilasters", "tier_a", NOTCH_C - ROUND_A, st[2].z0, z_crown, 0.9, 0.6, FIN)

    # lobby, canopy, door
    ta = b.zone("tier_a")
    lobby_top = st[1].z1
    b.add("lobby_wall", extrude(ta.polygon.buffer(0.3, join_style=1), lobby_top), STONE, "wall")
    b.add("lobby_glass", shape_bay_glazing(ta.polygon.buffer(0.3, join_style=1), 0.6, lobby_top - 1.2, bay=4.2, pier=1.0), DOOR_GLASS, "glass")
    lobby_zone = Zone("lobby", ta.polygon.buffer(0.3, join_style=1), 0.0, lobby_top)
    door_edge = pick_edge(lobby_zone, facing=("S", "SW"))
    add_entrance_canopy(b, door_edge, door_edge.length / 2, 12.0, 4.5, 5.4, FIN, STEEL)
    add_revolving_door(b, door_edge, door_edge.length / 2, 1.6, 3.0, STEEL, DOOR_GLASS)
    return b


def run_tests(b):
    for name in ("mass_tier_a", "tower_glass_a", "tower_fins_c", "shoulder_b", "shoulder_c", "crown_glass",
                 "crown_diagrid", "crown_pinnacle", "tower_pilasters", "lobby_glass", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 288.0) < 1.0, f"top is {hi[2]:.1f}, expected 288"
    assert len(b.zone("main").storeys) == 58
    # the shaft must narrow upward: tier c plan is smaller than tier a
    assert b.zone("tier_c").polygon.area < 0.85 * b.zone("tier_a").polygon.area
    # crown starts where the last office storey ends
    assert abs(b.zone("crown").base - b.zone("tier_c").top) < 1e-6
    assert "door_main_spin" in b.joints and b.joints["door_main_spin"].kind == "continuous"
    assert b.triangle_count() < 120000
