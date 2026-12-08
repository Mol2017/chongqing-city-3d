"""Xinhua International Building, Chongqing. 239 m office slab, 56 storeys (estimate).

Only height, use and the mapped slab plan are sourced. Modelled as a plain slab office tower:
glazed long faces between solid end walls, ends stepping in near the top, louvre screen and helipad.
"""
from cityagent.sdk import *

GLASS = hex_color("#3f6b7a")
SPANDREL = hex_color("#8fa3a8")
FIN = hex_color("#c5ccce")
END_WALL = hex_color("#d6d9d4")
JOINT = hex_color("#70797c")
LOUVRE = hex_color("#46525d")
STONE = hex_color("#77706a")
SCREEN = hex_color("#b4bbbd")
DECK = hex_color("#5f6668")
MARK = hex_color("#d9c979")
DOOR_GLASS = hex_color("#27404d")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans

def rect_plan(length, width, angle=0.0, center=(0.0, 0.0)):
    """Rectangle `length` x `width`, long side turned `angle` degrees from east."""
    p = Polygon([(-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2)])
    return affinity.translate(affinity.rotate(p, angle, origin=(0, 0)), center[0], center[1])


def long_short_edges(zone, ratio=1.5):
    """Split the walls of a slab-like zone into (long faces, short ends)."""
    es = zone.edges(min_length=2.0)
    cut = max(e.length for e in es) / ratio
    return [e for e in es if e.length >= cut], [e for e in es if e.length < cut]


# ----------------------------------------------------------------------------- L1

def add_end_setback_tiers(b, base_zone, storeys, steps, angle, center, length, width, prefix="tier"):
    """Slab whose two ends step in toward the top. `steps` is [(first_storey_index, end_cut_m), ...] in
    rising order; each tier runs from its first storey to the next tier (or the last storey given) and
    is `end_cut_m` shorter at each end than the full slab. Adds zones <prefix>_1, <prefix>_2, ... and
    returns [(zone_name, storeys_of_tier)]."""
    out = []
    for k, (first, cut) in enumerate(steps):
        last = steps[k + 1][0] if k + 1 < len(steps) else len(storeys)
        st = storeys[first:last]
        name = f"{prefix}_{k + 1}"
        b.add_zone(name, rect_plan(length - 2 * cut, width, angle, center), st[0].z0, st[-1].z1, len(st))
        out.append((name, st))
    return out


# ----------------------------------------------------------------------------- L3

def add_slab_facade(b, zone_name, tag, storeys, glass, fin_color, end_color, wrap=2.5, end_depth=0.5,
                    fin_spacing=1.4, fin_depth=0.3, spandrel=0.9, slot_width=4.5, joint_every=4, joint_color=None):
    """Facade of a slab block: on the long faces a curtain wall (glass ribbon per storey, vertical fins at
    `fin_spacing`), on the short ends a solid 'bookend' wall that wraps `wrap` metres round each corner,
    split by a central vertical glass slot `slot_width` wide and scored by a dark horizontal joint every
    `joint_every` storeys. Parts: tower_glass_<tag>, tower_fins_<tag>, end_wall_<tag>, end_slot_<tag>,
    end_joints_<tag>."""
    z = b.zone(zone_name)
    z0, z1 = storeys[0].z0, storeys[-1].z1
    long_e, short_e = long_short_edges(z)
    glass_m, fins, ends, slots, joints = [], [], [], [], []
    for e in long_e:
        for s in storeys:
            glass_m.append(wall_panel(e, wrap, e.length - wrap, s.z0, s.z1 - spandrel, 0.08))
        n = max(int(round((e.length - 2 * wrap) / fin_spacing)), 1)
        for k in range(1, n):
            u = wrap + k * (e.length - 2 * wrap) / n
            fins.append(wall_slab(e, u - 0.1, u + 0.1, z0, z1, fin_depth))
        ends += [wall_slab(e, 0.0, wrap, z0, z1, end_depth), wall_slab(e, e.length - wrap, e.length, z0, z1, end_depth)]
    for e in short_e:
        ends.append(wall_slab(e, -end_depth, e.length + end_depth, z0, z1, end_depth))
        slots.append(wall_panel(e, (e.length - slot_width) / 2, (e.length + slot_width) / 2, z0 + 0.6, z1 - 0.6, end_depth + 0.06))
        for s in storeys[joint_every - 1:-1:joint_every]:
            for u0, u1 in ((-end_depth, (e.length - slot_width) / 2), ((e.length + slot_width) / 2, e.length + end_depth)):
                joints.append(wall_panel(e, u0, u1, s.z1 - 0.2, s.z1 + 0.2, end_depth + 0.05))
    b.add(f"tower_glass_{tag}", merge(glass_m), glass, "glass")
    b.add(f"tower_fins_{tag}", merge(fins), fin_color, "structure")
    b.add(f"end_wall_{tag}", merge(ends), end_color, "wall")
    b.add(f"end_slot_{tag}", merge(slots), glass, "glass")
    if joints and joint_color is not None:
        b.add(f"end_joints_{tag}", merge(joints), joint_color, "wall")


def add_louvre_bands(b, zone_name, storeys, color, margin=2.5, name="tower_louvres"):
    """Dark full-height louvre bands on the long faces of a slab zone for the given storeys
    (mechanical / refuge floors)."""
    long_e, _ = long_short_edges(b.zone(zone_name))
    ms = [wall_panel(e, margin, e.length - margin, s.z0 + 0.15, s.z1 - 0.15, 0.36) for e in long_e for s in storeys]
    b.add(name, merge(ms), color, "equipment")


def shape_bay_glazing(poly, z0, z1, bay=4.2, pier=0.9, proud=0.1, min_edge=4.0):
    """Tall glass bays between piers along every straight wall of a plan (lobby / shopfront)."""
    panes = []
    for e in Zone("_", poly, z0, z1).edges(min_length=min_edge, simplify=0.1):
        n = max(int(e.length // bay), 1)
        start = (e.length - n * bay) / 2
        for k in range(n):
            panes.append(wall_panel(e, start + k * bay + pier / 2, start + (k + 1) * bay - pier / 2, z0, z1, proud))
    return merge(panes)


def add_plinth(b, zone_name, top, proud, wall_color, glass_color, bay=4.5, pier=1.1, name="podium"):
    """Stone plinth wrapped round the foot of a zone up to `top`, `proud` metres outside the tower wall,
    with tall glazed bays. Parts: <name>_wall, <name>_glass. Returns the plinth as a Zone."""
    poly = b.zone(zone_name).polygon.buffer(proud, join_style=2)
    b.add(f"{name}_wall", extrude(poly, top), wall_color, "wall")
    b.add(f"{name}_glass", shape_bay_glazing(poly, 0.6, top - 1.4, bay, pier), glass_color, "glass")
    return Zone(name, poly, 0.0, top)


# ----------------------------------------------------------------------------- L4

def add_roof_screen(b, zone_name, z0, height, color, inset=0.6, post_spacing=3.0, rails=5, name="crown_screen"):
    """Open louvre screen round a roof: posts every `post_spacing` and `rails` horizontal blades, standing
    `inset` metres in from the edge of the zone, from z0 up `height`."""
    z = b.zone(zone_name)
    ring_zone = Zone("_", z.inset(inset), z0, z0 + height)
    ms = []
    for e in ring_zone.edges(min_length=1.0):
        n = max(int(round(e.length / post_spacing)), 1)
        for k in range(n + 1):
            ms.append(translate(box(0.3, 0.3, height), *e.point(k * e.length / n, z0 + height / 2, -0.15)))
        for r in range(rails):
            zr = z0 + (r + 1) * height / rails
            ms.append(wall_slab(e, 0.0, e.length, zr - 0.35, zr, 0.15, inset=0.3))
    b.add(name, merge(ms), color, "equipment")


def add_helipad(b, zone_name, roof_z, radius, lift, deck_color, mark_color, name="helipad"):
    """Round helipad deck on a drum, centred over a zone, its surface `lift` metres above roof_z.
    Parts: <name> (deck + drum), <name>_marking (ring and H)."""
    c = b.zone(zone_name).polygon.centroid
    deck = [cylinder(radius, 0.4, 32, base=(c.x, c.y, roof_z + lift - 0.4)), cylinder(radius * 0.45, lift, 16, base=(c.x, c.y, roof_z))]
    b.add(name, merge(deck), deck_color, "equipment")
    top = roof_z + lift
    mark = [revolve([(radius * 0.8, 0.0), (radius * 0.9, 0.0), (radius * 0.9, 0.06), (radius * 0.8, 0.06), (radius * 0.8, 0.0)], 32, base=(c.x, c.y, top - 0.01))]
    h = radius * 0.45
    for dx in (-h / 2, h / 2):
        mark.append(box(0.5, h * 1.3, 0.06, center=(c.x + dx, c.y, top + 0.02)))
    mark.append(box(h, 0.5, 0.06, center=(c.x, c.y, top + 0.02)))
    b.add(f"{name}_marking", merge(mark), mark_color, "sign")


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

BODY_STOREYS = 48                    # full-length slab
TIER_STEPS = [(48, 5.0), (52, 10.0)]  # (first storey index, metres cut off each end)
PODIUM_STOREYS = 3
MECH_STOREYS = (18, 34)              # louvred refuge / plant floors (assumed positions)
HELIPAD_RADIUS = 8.0


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), L, W, ang = oriented_box(main.polygon)
    st = main.storeys
    roof_st = st[:-1]                 # the last storey is the open crown: screen and helipad
    roof_z = roof_st[-1].z1

    b.add_zone("body", main.polygon, 0.0, st[BODY_STOREYS - 1].z1, BODY_STOREYS)
    tiers = add_end_setback_tiers(b, "body", roof_st, TIER_STEPS, ang, (cx, cy), L, W)
    b.add_zone("crown", b.zone(tiers[-1][0]).polygon, roof_z, main.top, 1, kind="crown")

    b.mass("body", SPANDREL)
    add_slab_facade(b, "body", "body", st[PODIUM_STOREYS:BODY_STOREYS], GLASS, FIN, END_WALL, joint_color=JOINT)
    add_louvre_bands(b, "body", [st[m - 1] for m in MECH_STOREYS], LOUVRE)
    for name, tst in tiers:
        b.mass(name, SPANDREL)
        add_slab_facade(b, name, name, tst, GLASS, FIN, END_WALL, joint_color=JOINT, joint_every=2)

    add_roof_screen(b, "crown", roof_z, main.top - roof_z - 0.4, SCREEN)
    add_helipad(b, "crown", roof_z, HELIPAD_RADIUS, main.top - roof_z, DECK, MARK)

    plinth = add_plinth(b, "body", st[PODIUM_STOREYS - 1].z1, 0.6, STONE, DOOR_GLASS)
    door_edge = pick_edge(plinth, facing=("SE", "S", "E"))
    add_entrance_canopy(b, door_edge, door_edge.length / 2, 14.0, 5.0, 5.6, FIN, STEEL)
    add_revolving_door(b, door_edge, door_edge.length / 2, 1.6, 3.0, STEEL, DOOR_GLASS)
    return b


def run_tests(b):
    for name in ("mass_body", "mass_tier_1", "mass_tier_2", "tower_glass_body", "end_wall_body", "end_slot_tier_2", "end_joints_body", "tower_louvres",
                 "crown_screen", "helipad", "helipad_marking", "podium_wall", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 239.0) < 0.5, f"top is {hi[2]:.1f}, expected 239"
    assert len(b.zone("main").storeys) == 56
    # the ends step in: each tier is shorter than the one below, same width
    lens = [oriented_box(b.zone(n).polygon)[1] for n in ("body", "tier_1", "tier_2")]
    assert lens[0] > lens[1] > lens[2], lens
    # helipad fits on the top roof
    assert 2 * HELIPAD_RADIUS < oriented_box(b.zone("tier_2").polygon)[2]
    assert "door_main_spin" in b.joints
    assert b.triangle_count() < 120000
