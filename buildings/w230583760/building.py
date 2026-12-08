"""Hyatt Regency Liberation Square (Metropolitan Chongqing; formerly Harbour Plaza), Chongqing. 137 m, 37 floors.

A hotel slab on the Metropolitan Plaza podium: 8 podium floors, a guest-room slab with one
punched window per room bay, two glazed sky floors, a roof plant box and a sign.
The facade materials are not sourced.
"""
from cityagent.sdk import *

STONE = hex_color("#d2ccbf")
WINDOW = hex_color("#3b5a5e")
CORNER_GLASS = hex_color("#4a7376")
PODIUM_STONE = hex_color("#9a9186")
SHOP_GLASS = hex_color("#26393d")
SKY_GLASS = hex_color("#4f7f86")
TRIM = hex_color("#e6e1d6")
PLANT = hex_color("#94989a")
SIGN = hex_color("#e8e6df")
STEEL = hex_color("#9aa3aa")


def long_short_edges(zone, ratio=1.5):
    """Split the walls of a slab-like zone into (long faces, short ends)."""
    es = zone.edges(min_length=2.0)
    cut = max(e.length for e in es) / ratio
    return [e for e in es if e.length >= cut], [e for e in es if e.length < cut]


# ----------------------------------------------------------------------------- L1

def add_inset_tiers(b, base_zone, storeys, steps, names):
    """Stack of zones that follow the outline of `base_zone`, each pulled in on every side.
    `steps` = [(first_storey_index, inset_m), ...] rising; a tier runs up to the next tier's first storey
    (the last one to the end of `storeys`). Returns [(name, storeys_of_tier)]."""
    base = b.zone(base_zone)
    out = []
    for k, (first, inset) in enumerate(steps):
        last = steps[k + 1][0] if k + 1 < len(steps) else len(storeys)
        st = storeys[first:last]
        b.add_zone(names[k], base.inset(inset) if inset > 0 else base.polygon, st[0].z0, st[-1].z1, len(st))
        out.append((names[k], st))
    return out


# ----------------------------------------------------------------------------- L3

def add_hotel_room_facade(b, zone_name, storeys, window, corner_glass, course_color, bay=4.0, window_width=2.4,
                          sill=0.8, head=0.5, corner_strip=3.0, prefix="tower"):
    """Hotel guest-room facade on a slab zone: one punched window per `bay` on every face, a vertical glass
    strip `corner_strip` wide at both ends of each long face, and a thin string course at every floor line
    on the long faces. Parts: <prefix>_windows, corner_glass, <prefix>_courses."""
    z = b.zone(zone_name)
    long_e, short_e = long_short_edges(z)
    b.window_grid(zone_name, window, bay=bay, width=window_width, name=f"{prefix}_windows", sill=sill, head=head,
                  proud=0.1, storeys=storeys, edges=long_e, margin=corner_strip + 1.0)
    b.window_grid(zone_name, window, bay=bay, width=window_width, name=f"{prefix}_windows_ends", sill=sill, head=head,
                  proud=0.1, storeys=storeys, edges=short_e, margin=1.5)
    strips = []
    for e in long_e:
        for s in storeys:
            strips += [wall_panel(e, 0.4, corner_strip, s.z0 + 0.3, s.z1 - 0.4, 0.1),
                       wall_panel(e, e.length - corner_strip, e.length - 0.4, s.z0 + 0.3, s.z1 - 0.4, 0.1)]
    b.add("corner_glass", merge(strips), corner_glass, "glass")
    b.spandrels(zone_name, course_color, height=0.4, proud=0.18, name=f"{prefix}_courses", storeys=storeys, edges=long_e,
                semantic="ornament")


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


def add_roof_sign(b, edge, roof_z, width, height, lift, board_color, post_color, setback=1.0, name="roof_sign"):
    """Sign board standing on a roof along one wall: `width` x `height`, its foot `lift` above the roof,
    `setback` in from the edge, on posts. Parts: <name>, <name>_posts."""
    u0 = (edge.length - width) / 2
    b.add(name, wall_slab(edge, u0, u0 + width, roof_z + lift, roof_z + lift + height, 0.3, inset=0.0).apply_translation(
        np.r_[-edge.normal * (setback + 0.3), 0.0]), board_color, "sign")
    n = max(int(width // 4), 1)
    posts = [translate(box(0.25, 0.25, lift + height), *edge.point(u0 + k * width / n, roof_z + (lift + height) / 2, -setback - 0.45))
             for k in range(n + 1)]
    b.add(f"{name}_posts", merge(posts), post_color, "structure")


def add_porte_cochere(b, edge, u, width, depth, height, roof_color, column_color, thickness=0.5, column_radius=0.35,
                      name="porte_cochere"):
    """Hotel drop-off canopy: a roof slab `width` x `depth` at `height` against a wall, carried by a row of
    columns along its outer edge. Parts: <name>, <name>_columns."""
    b.add(name, wall_slab(edge, u - width / 2, u + width / 2, height, height + thickness, depth), roof_color, "roof")
    n = max(int(width // 6), 1)
    cols = [cylinder(column_radius, height, 12, base=tuple(edge.point(u - width / 2 + 0.6 + k * (width - 1.2) / n, 0.0, depth - 0.6)))
            for k in range(n + 1)]
    b.add(f"{name}_columns", merge(cols), column_color, "column")


def pick_edge(zone, facing=None, min_length=6.0):
    """Longest wall of a zone, preferring the ones facing one of the compass points in `facing`."""
    es = zone.edges(min_length=min_length, simplify=0.3)
    pref = [e for e in es if facing and e.facing in facing]
    return max(pref or es, key=lambda e: e.length)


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

PODIUM_STOREYS = 8                              # Metropolitan Plaza podium: 8 floors, about 33 m
TIER_STEPS = [(8, 2.5), (34, 5.0)]              # (first storey index, inset): guest-room slab, sky floors
TIER_NAMES = ["tower", "sky"]
CORNICE_H = 0.7


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    occupied = st[:-1]                           # floor 37 is the roof plant level
    _, _, _, ang = oriented_box(main.polygon)

    b.add_zone("podium", main.polygon, 0.0, st[PODIUM_STOREYS - 1].z1, PODIUM_STOREYS)
    (tower, tower_st), (sky, sky_st) = add_inset_tiers(b, "main", occupied, TIER_STEPS, TIER_NAMES)
    b.add_zone("crown", b.zone(sky).inset(3.0), occupied[-1].z1, main.top, 1, kind="crown")

    add_podium(b, "podium", 3, PODIUM_STONE, SHOP_GLASS, WINDOW)
    add_cornice(b, "cornice_podium", main.polygon, b.zone("podium").top - CORNICE_H, CORNICE_H, 0.5, TRIM)

    b.mass(tower, STONE, name="tower_wall")
    add_hotel_room_facade(b, tower, tower_st, WINDOW, CORNER_GLASS, TRIM)
    add_cornice(b, "cornice_tower", b.zone(tower).polygon, b.zone(tower).top - CORNICE_H, CORNICE_H, 0.5, TRIM)

    b.mass(sky, STONE, name="sky_wall")
    b.window_bands(sky, SKY_GLASS, name="sky_lounge_glass", sill=0.3, head=0.5, margin=0.8, storeys=sky_st)
    add_cornice(b, "cornice_sky", b.zone(sky).polygon, b.zone(sky).top - CORNICE_H * 0.7, CORNICE_H * 0.7, 0.4, TRIM)

    crown = b.zone("crown")
    _, cl, cw, _ = oriented_box(crown.polygon)
    add_roof_plant(b, "crown", crown.base, cl * 0.7, cw * 0.7, crown.height, PLANT, ang)
    sign_edge = pick_edge(b.zone(sky), facing=("S", "SW", "SE"))
    add_roof_sign(b, sign_edge, crown.base, 18.0, 2.6, 0.8, SIGN, STEEL)

    door_edge = pick_edge(b.zone("podium"), facing=("S", "SW", "SE"))
    add_porte_cochere(b, door_edge, door_edge.length / 2, 20.0, 8.0, 6.0, TRIM, PODIUM_STONE)
    add_double_door(b, door_edge, door_edge.length / 2, 1.3, 2.9, STEEL, SHOP_GLASS)
    return b


def run_tests(b):
    for name in ("podium_wall", "podium_glass", "tower_wall", "tower_windows", "corner_glass", "tower_courses", "sky_lounge_glass",
                 "cornice_podium", "roof_plant", "roof_sign", "porte_cochere", "porte_cochere_columns", "door_left", "door_right"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 137.0) < 0.5, f"top is {hi[2]:.1f}, expected 137"
    assert len(b.zone("main").storeys) == 37
    # podium about 33 m (8 floors), tower slab smaller than the podium, sky floors smaller again
    assert 27.0 < b.zone("podium").top < 35.0, b.zone("podium").top
    assert b.zone("main").polygon.area > b.zone("tower").polygon.area > b.zone("sky").polygon.area
    # one window per room bay on the long faces: at least 8 bays x 26 floors x 2 faces
    assert len(b.parts["tower_windows"].mesh.faces) // 2 >= 8 * 26 * 2
    # columns of the drop-off canopy reach the ground
    assert b.parts["porte_cochere_columns"].mesh.bounds[0][2] < 0.01
    assert b.joints["door_right_hinge"].kind == "revolute"
    assert b.triangle_count() < 120000
