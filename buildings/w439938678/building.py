"""金渝大厦 (Jinyu Building), Chongqing. Mapped at 228 m; the height tag is doubtful and nothing else is known.

Built as a generic podium-and-tower of the mapped size: granite podium, tile-clad tower with
chamfered glass corners and punched windows, two setbacks and a plant box at the top.
"""
from cityagent.sdk import *

TILE = hex_color("#c8c2b4")
WINDOW = hex_color("#3d5562")
CHAMFER_GLASS = hex_color("#486674")
TRIM = hex_color("#ddd8cc")
GRANITE = hex_color("#8c8478")
SHOP_GLASS = hex_color("#2c3f49")
PLANT = hex_color("#9a9d9c")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans

def shape_chamfered_rect(length, width, chamfer, angle=0.0, center=(0.0, 0.0)):
    """Rectangle `length` x `width` with its four corners cut at 45 degrees by `chamfer` metres
    (an elongated octagon), long side turned `angle` degrees from east."""
    l, w, c = length / 2, width / 2, min(chamfer, length / 2 - 0.5, width / 2 - 0.5)
    p = Polygon([(-l + c, -w), (l - c, -w), (l, -w + c), (l, w - c), (l - c, w), (-l + c, w), (-l, w - c), (-l, -w + c)])
    return affinity.translate(affinity.rotate(p, angle, origin=(0, 0)), center[0], center[1])


def main_and_chamfer_edges(zone, chamfer):
    """Split the walls of a chamfered-rectangle zone into (main faces, chamfer faces)."""
    es = zone.edges(min_length=1.0, simplify=0.05)
    cut = chamfer * 1.6
    return [e for e in es if e.length > cut], [e for e in es if e.length <= cut]


# ----------------------------------------------------------------------------- L1

def add_chamfered_tiers(b, storeys, steps, length, width, chamfer, angle, center, names):
    """Stack of concentric chamfered-rectangle zones. `steps` is [(first_storey_index, inset_m), ...] in
    rising order: each tier runs from its first storey up to the next tier's first storey (the last one
    to the end of `storeys`) and is `inset_m` smaller on every side. Returns [(name, storeys, chamfer)]."""
    out = []
    for k, (first, inset) in enumerate(steps):
        last = steps[k + 1][0] if k + 1 < len(steps) else len(storeys)
        st = storeys[first:last]
        ch = max(chamfer - inset * 0.3, 1.5)
        b.add_zone(names[k], shape_chamfered_rect(length - 2 * inset, width - 2 * inset, ch, angle, center), st[0].z0, st[-1].z1, len(st))
        out.append((names[k], st, ch))
    return out


# ----------------------------------------------------------------------------- L3

def add_punched_tower_facade(b, zone_name, tag, storeys, chamfer, window, chamfer_glass, pier_color,
                             bay=3.6, window_width=2.2, sill=0.9, head=0.6, pier_width=1.2, pier_depth=0.4):
    """Masonry tower facade on a chamfered-rectangle zone: punched windows on a `bay` grid on the main
    faces, a vertical glass strip (one pane per storey) on each chamfer face, and a pier at both ends of
    every main face. Parts: tower_windows_<tag>, chamfer_glass_<tag>, tower_piers_<tag>."""
    z = b.zone(zone_name)
    main_e, cham_e = main_and_chamfer_edges(z, chamfer)
    b.window_grid(zone_name, window, bay=bay, width=window_width, name=f"tower_windows_{tag}", sill=sill, head=head,
                  proud=0.1, storeys=storeys, edges=main_e, margin=pier_width + 0.4)
    panes = [wall_panel(e, 0.5, e.length - 0.5, s.z0 + 0.4, s.z1 - 0.5, 0.08) for e in cham_e for s in storeys]
    b.add(f"chamfer_glass_{tag}", merge(panes), chamfer_glass, "glass")
    z0, z1 = storeys[0].z0, storeys[-1].z1
    piers = []
    for e in main_e:
        piers += [wall_slab(e, 0.0, pier_width, z0, z1, pier_depth), wall_slab(e, e.length - pier_width, e.length, z0, z1, pier_depth)]
    b.add(f"tower_piers_{tag}", merge(piers), pier_color, "structure")


def add_cornice(b, name, poly, z, height, proud, color):
    """Projecting band round a plan outline at height z (podium top, under a setback, roof edge)."""
    outer = poly.buffer(proud, join_style=2)
    b.add(name, extrude(outer.difference(poly.buffer(-0.3, join_style=2)), height, z), color, "ornament")


def shape_bay_glazing(poly, z0, z1, bay=4.2, pier=0.9, proud=0.1, min_edge=4.0):
    """Tall glass bays between piers along every straight wall of a plan (lobby / shopfront)."""
    panes = []
    for e in Zone("_", poly, z0, z1).edges(min_length=min_edge, simplify=0.1):
        n = max(int(e.length // bay), 1)
        start = (e.length - n * bay) / 2
        for k in range(n):
            panes.append(wall_panel(e, start + k * bay + pier / 2, start + (k + 1) * bay - pier / 2, z0, z1, proud))
    return merge(panes)


def add_podium(b, zone_name, shop_storeys, wall_color, shop_glass, band_glass, bay=6.0, pier=1.4):
    """Commercial podium on a zone: solid block, shopfront bays `shop_storeys` high at street level and
    ribbon windows on the floors above. Parts: podium_wall, podium_glass, podium_bands."""
    z = b.zone(zone_name)
    b.mass(zone_name, wall_color, name="podium_wall")
    shop_top = z.storeys[shop_storeys - 1].z1
    b.add("podium_glass", shape_bay_glazing(z.polygon, 0.5, shop_top - 0.9, bay, pier), shop_glass, "glass")
    b.window_bands(zone_name, band_glass, name="podium_bands", sill=1.0, head=0.7, margin=1.5, storeys=z.storeys[shop_storeys:])


# ----------------------------------------------------------------------------- L4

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

PODIUM_STOREYS = 6
TOWER_LENGTH, TOWER_WIDTH, TOWER_CHAMFER = 50.0, 33.0, 5.0
TIER_STEPS = [(PODIUM_STOREYS, 0.0), (58, 3.0), (64, 6.0)]   # (first storey index, inset per side)
TIER_NAMES = ["tower", "tier_1", "tier_2"]
CORNICE_H = 0.8


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), L, W, ang = oriented_box(main.polygon)
    st = main.storeys
    occupied = st[:-1]            # the last storey is the roof plant

    b.add_zone("podium", main.polygon, 0.0, st[PODIUM_STOREYS - 1].z1, PODIUM_STOREYS)
    tiers = add_chamfered_tiers(b, occupied, TIER_STEPS, TOWER_LENGTH, TOWER_WIDTH, TOWER_CHAMFER, ang, (cx, cy), TIER_NAMES)
    top_zone = b.zone(TIER_NAMES[-1])
    b.add_zone("crown", top_zone.inset(4.0), top_zone.top, main.top, 1, kind="crown")

    add_podium(b, "podium", 2, GRANITE, SHOP_GLASS, WINDOW)
    add_cornice(b, "cornice_podium", main.polygon, b.zone("podium").top - CORNICE_H, CORNICE_H, 0.5, TRIM)
    for name, tst, ch in tiers:
        b.mass(name, TILE, name=f"tower_wall_{name}")
        add_punched_tower_facade(b, name, name, tst, ch, WINDOW, CHAMFER_GLASS, TRIM)
        add_cornice(b, f"cornice_{name}", b.zone(name).polygon, b.zone(name).top - CORNICE_H, CORNICE_H, 0.5, TRIM)

    crown = b.zone("crown")
    _, cl, cw, _ = oriented_box(crown.polygon)
    add_roof_plant(b, "crown", crown.base, cl * 0.8, cw * 0.8, crown.height, PLANT, ang)

    door_edge = pick_edge(b.zone("podium"), facing=("SW", "S", "W"))
    add_entrance_canopy(b, door_edge, door_edge.length / 2, 14.0, 5.0, 5.2, TRIM, STEEL)
    add_double_door(b, door_edge, door_edge.length / 2, 1.2, 2.8, STEEL, SHOP_GLASS)
    return b


def run_tests(b):
    for name in ("podium_wall", "podium_glass", "tower_wall_tower", "tower_windows_tower", "chamfer_glass_tier_2",
                 "tower_piers_tier_1", "cornice_podium", "cornice_tier_2", "roof_plant", "canopy", "door_left", "door_right"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 228.0) < 0.5, f"top is {hi[2]:.1f}, expected 228"
    assert len(b.zone("main").storeys) == 69
    # podium is the whole mapped footprint, the tower is a smaller plate inside it
    assert b.zone("podium").polygon.equals(b.zone("main").polygon)
    assert b.zone("main").polygon.buffer(0.01).contains(b.zone("tower").polygon)
    assert b.zone("tower").polygon.area < 0.75 * b.zone("main").polygon.area
    # tiers nest
    assert b.zone("tower").polygon.contains(b.zone("tier_1").polygon) and b.zone("tier_1").polygon.contains(b.zone("tier_2").polygon)
    assert len(b.zone("tower").polygon.exterior.coords) - 1 == 8, "tower plan should be a chamfered rectangle"
    assert b.joints["door_left_hinge"].kind == "revolute"
    assert b.triangle_count() < 120000
