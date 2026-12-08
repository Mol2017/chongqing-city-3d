"""w704026253: unnamed 11-storey commercial / office block in the Jiefangbei core.

Exemplar for 1990s Chongqing mid-rise commercial blocks: tile walls with ribbon windows and
piers, a glass curtain wall on the rounded end, shop storeys that follow the sloping street,
AC units, roof plant and rooftop signs. Bay widths, mullion counts and densities are parameters.
"""
import math

import numpy as np

from cityagent.sdk import *

TILE_WALL = hex_color("#d2cec0")
PIER = hex_color("#c1bcad")
GLASS = hex_color("#48646f")
CURTAIN = hex_color("#3f6a7d")
ALU = hex_color("#a9afb1")
BASE = hex_color("#6e6964")
SHOP_GLASS = hex_color("#2f4148")
SIGNS = [hex_color("#c0392b"), hex_color("#1f5fa8"), hex_color("#e2b33c"), hex_color("#2e8b57"), hex_color("#e8e4d8")]
SIGN_TEXT = hex_color("#f3eedd")
ROOF = hex_color("#5c5f60")
AC = hex_color("#c8c8c2")
BILLBOARD = hex_color("#b8322a")
STEEL = hex_color("#4d5154")

# Outside ground level (m above the building's z = 0) along each wall, by edge index; sampled from
# the project terrain grid (20 m cells), so good to a storey at best.
GRADE = {0: 10.9, 1: 10.9, 2: 7.7, 3: 7.7, 4: 2.0, 5: 0.0, 6: 1.5, 7: 4.5, 8: 6.5, 9: 8.5, 10: 8.5, 11: 9.5, 12: 10.9}


# ------------------------------------------------------------------ small helpers

def bays(length, bay, margin=0.0):
    """Split a wall `length` long into equal bays close to `bay` wide -> [(u0, u1), ...]."""
    n = max(1, int(round((length - 2 * margin) / bay)))
    w = (length - 2 * margin) / n
    return [(margin + k * w, margin + (k + 1) * w) for k in range(n)]


def edge_box(edge, u0, u1, z0, z1, out0, out1):
    """Box on a wall: u0..u1 along it, z0..z1 high, from out0 to out1 metres outward."""
    m = rotate_z(box(u1 - u0, out1 - out0, z1 - z0), edge.angle)
    m.apply_translation(edge.point((u0 + u1) / 2, (z0 + z1) / 2, (out0 + out1) / 2))
    return m


def add_mass_matching_edges(b, zone_name, color, simplify=0.4, semantic="wall", name=None):
    """Solid block for a zone, built from the same simplified outline that zone.edges() walks, so flat
    facade panels never sink into the small jogs of a mapped polygon. Use instead of b.mass() on
    irregular footprints."""
    z = b.zone(zone_name)
    return b.add(name or f"mass_{zone_name}", extrude(z.polygon.simplify(simplify), z.height, z.base), color, semantic)


def grade_storey(zone, z_grade, tol=1.5):
    """Index of the storey at street level: the first one whose floor is at most `tol` below the ground."""
    for i, s in enumerate(zone.storeys):
        if s.z0 >= z_grade - tol:
            return i
    return len(zone.storeys) - 1


def point_in_ring(ring, x, y):
    """Ray-casting point-in-polygon test for a list of (x, y) vertices."""
    inside = False
    n = len(ring)
    for i in range(n):
        x0, y0 = ring[i][0], ring[i][1]
        x1, y1 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def roof_spots(zone, fractions, margin=2.0, keep_out=(), step=0.5):
    """Places to stand things on the roof of an irregular zone: one point per fraction (0..1) along its
    long axis, centred on the widest clear run across the roof at that station (`margin` from the edge and
    outside every `keep_out` ring). Returns [(x, y, clear_width, axis_angle_degrees), ...]."""
    (cx, cy), L, W, ang = oriented_box(zone.polygon)
    a = math.radians(ang)
    ax, ay = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    ring = list(zone.inset(margin).exterior.coords)[:-1]
    out = []
    for f in fractions:
        base = np.array([cx, cy]) + ax * (f - 0.5) * L
        runs, cur = [], []
        for t in np.arange(-W / 2, W / 2 + step, step):
            p = base + ay * t
            if point_in_ring(ring, p[0], p[1]) and not any(point_in_ring(k, p[0], p[1]) for k in keep_out):
                cur.append(t)
            elif cur:
                runs.append(cur)
                cur = []
        if cur:
            runs.append(cur)
        if runs:
            r = max(runs, key=len)
            p = base + ay * (r[0] + r[-1]) / 2
            out.append((float(p[0]), float(p[1]), float(r[-1] - r[0]), ang))
    return out


# ------------------------------------------------------------------ L3 facade systems

def add_strip_window_facade(b, zone_name, glass_color, pier_color, mullion_color, edges=None, storeys_of=None,
                            bay=3.8, pier_w=0.5, sill=0.9, head=0.6, mullions_per_bay=1, margin=0.3, name="strip"):
    """Ribbon-window facade: one glass strip per storey per wall (2 triangles), a flat pier on every bay
    line running the height of the glazed storeys, and `mullions_per_bay` slim vertical mullions per bay
    (0 = none). storeys_of(edge) -> [Storey, ...] limits the storeys per wall (sloping sites, shop floors)."""
    z = b.zone(zone_name)
    glass, piers, mull = [], [], []
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        sts = storeys_of(e) if storeys_of else z.storeys
        if not sts or e.length < 2 * margin + 1.5:
            continue
        for s in sts:
            if s.height - sill - head > 0.3:
                glass.append(wall_panel(e, margin, e.length - margin, s.z0 + sill, s.z1 - head, 0.05))
        z0, z1 = sts[0].z0 + sill - 0.25, sts[-1].z1 - head + 0.25
        bs = bays(e.length, bay)
        for u0, u1 in bs:
            piers.append(wall_panel(e, max(u0 - pier_w / 2, 0), u0 + pier_w / 2, z0, z1, 0.12))
            for j in range(mullions_per_bay):
                um = u0 + (j + 1) * (u1 - u0) / (mullions_per_bay + 1)
                mull.append(wall_panel(e, um - 0.04, um + 0.04, z0 + 0.25, z1 - 0.25, 0.07))
        piers.append(wall_panel(e, e.length - pier_w / 2, e.length, z0, z1, 0.12))
    b.add(name + "_glass", merge(glass), glass_color, "glass")
    b.add(name + "_piers", merge(piers), pier_color, "wall")
    if mull:
        b.add(name + "_mullions", merge(mull), mullion_color, "structure")


def add_curtain_wall(b, zone_name, glass_color, mullion_color, edges=None, storeys_of=None, mullion_spacing=1.5,
                     spandrel_h=0.5, name="curtain"):
    """Glass curtain wall on the given walls: one glass sheet per wall over its storeys, a spandrel line
    at each floor and a vertical mullion every `mullion_spacing` metres (all flat panels)."""
    z = b.zone(zone_name)
    glass, lines = [], []
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        sts = storeys_of(e) if storeys_of else z.storeys
        if not sts:
            continue
        z0, z1 = sts[0].z0, sts[-1].z1 - 0.2
        glass.append(wall_panel(e, 0.05, e.length - 0.05, z0, z1, 0.06))
        for s in sts[1:]:
            lines.append(wall_panel(e, 0.05, e.length - 0.05, s.z0 - spandrel_h / 2, s.z0 + spandrel_h / 2, 0.09))
        n = max(1, int(round(e.length / mullion_spacing)))
        for i in range(n + 1):
            u = min(max(i * e.length / n, 0.05), e.length - 0.05)
            lines.append(wall_panel(e, u - 0.05, u + 0.05, z0, z1, 0.1))
    if glass:
        b.add(name + "_glass", merge(glass), glass_color, "glass")
        b.add(name + "_mullions", merge(lines), mullion_color, "structure")


def add_shopfront_row(b, zone_name, frame_color, glass_color, sign_colors, edges=None, storey_index=0, bay=4.0,
                      pier=0.6, base=0.45, sign_h=0.7, transom=0.6, door_every=2, door_w=1.4, door_color=None,
                      transom_color=None, sign_text_color=None, skip=None, storeys_of=None, name="shopfront",
                      sign_name="sign_shop"):
    """Row of shopfronts on one storey of the given walls. Per bay: a frame panel, glazing (with a door
    leaf every `door_every` bays; 0 = no doors), a transom light and a name board above whose colour
    cycles through `sign_colors` (semantic sign, so it lights at night). Flat panels only, about
    14 triangles per bay. skip(edge, bay_index) leaves a bay blank. `base` is the stall riser / plinth
    height. On sloping sites pass storeys_of(edge) -> [storey indices] to put the shops at street level
    of each wall instead of `storey_index`."""
    z = b.zone(zone_name)
    frames, glass, transoms, doors, texts = [], [], [], [], []
    signs = [[] for _ in sign_colors]
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        for si in (storeys_of(e) if storeys_of else [storey_index]):
            s = z.storeys[si]
            zb = s.z0 + base
            z_sign1 = s.z1 - 0.3
            z_sign0 = z_sign1 - sign_h
            head = z_sign0 - 0.12
            zt = head - transom
            for k, (u0, u1) in enumerate(bays(e.length, bay)):
                if skip and skip(e, k):
                    continue
                ua, ub = u0 + pier / 2 + 0.05, u1 - pier / 2 - 0.05
                if ub - ua < 1.0:
                    continue
                uc = (ua + ub) / 2
                frames.append(wall_panel(e, ua, ub, zb, head + 0.06, 0.05))
                if door_every and k % door_every == door_every - 1:
                    doors.append(wall_panel(e, uc - door_w / 2, uc + door_w / 2, zb, zt - 0.08, 0.08))
                    glass.append(wall_panel(e, ua + 0.12, uc - door_w / 2 - 0.12, zb + 0.35, zt - 0.08, 0.08))
                    glass.append(wall_panel(e, uc + door_w / 2 + 0.12, ub - 0.12, zb + 0.35, zt - 0.08, 0.08))
                else:
                    glass.append(wall_panel(e, ua + 0.12, uc - 0.06, zb + 0.35, zt - 0.08, 0.08))
                    glass.append(wall_panel(e, uc + 0.06, ub - 0.12, zb + 0.35, zt - 0.08, 0.08))
                if transom > 0.2:
                    transoms.append(wall_panel(e, ua + 0.12, ub - 0.12, zt + 0.04, head - 0.06, 0.08))
                ci = (e.index * 3 + k + si) % len(sign_colors)
                signs[ci].append(wall_panel(e, ua + 0.1, ub - 0.1, z_sign0, z_sign1, 0.16))
                if sign_text_color is not None:
                    w = (ub - ua) * (0.5 + 0.12 * ((k * 7 + e.index) % 3))
                    texts.append(wall_panel(e, uc - w / 2, uc + w / 2, z_sign0 + sign_h * 0.28, z_sign1 - sign_h * 0.28, 0.18))
    if not frames:
        return
    b.add(name + "_frames", merge(frames), frame_color, "structure")
    b.add(name + "_glass", merge(glass), glass_color, "glass")
    if transoms:
        b.add(name + "_transoms", merge(transoms), transom_color or glass_color, "window")
    if doors:
        b.add(name + "_doors", merge(doors), door_color or frame_color, "door")
    for ci, ms in enumerate(signs):
        if ms:
            b.add(f"{sign_name}_{ci}", merge(ms), sign_colors[ci], "sign")
    if texts:
        b.add(f"{sign_name}_text", merge(texts), sign_text_color, "sign")


def add_double_door(b, edge, u, z0, width, height, frame_color, leaf_color, swing=1.4, name="door_main"):
    """Two-leaf hinged door in a timber frame at wall position `u`, sill at `z0`.
    Adds <name>_frame, <name>_left, <name>_right and a revolute hinge for each leaf."""
    t = 0.18
    b.add(name + "_frame", merge(wall_slab(edge, u - width / 2 - t, u - width / 2, z0, z0 + height + t, 0.16),
                                 wall_slab(edge, u + width / 2, u + width / 2 + t, z0, z0 + height + t, 0.16),
                                 wall_slab(edge, u - width / 2, u + width / 2, z0 + height, z0 + height + t, 0.16)),
          frame_color, "structure")
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u + min(0, sgn) * width / 2, u + max(0, sgn) * width / 2, z0, z0 + height, 0.1)
        b.add(f"{name}_{side}", leaf, leaf_color, "door")
        lo, hi = (-swing, 0.0) if sgn < 0 else (0.0, swing)
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", edge.point(u + sgn * width / 2, z0, 0.1), (0, 0, 1), lo, hi)


# ------------------------------------------------------------------ L4 elements

def add_ac_units(b, zone_name, color, density=0.1, bay=3.8, edges=None, storeys_of=None, size=(0.9, 0.35, 0.6),
                 drop=0.05, name="ac_units"):
    """Split-AC outdoor units hung under the windows of a fraction `density` of the bays (deterministic
    scatter), one box each. storeys_of(edge) limits the storeys per wall."""
    z = b.zone(zone_name)
    ms = []
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        sts = storeys_of(e) if storeys_of else z.storeys
        for si, s in enumerate(sts):
            for k, (u0, u1) in enumerate(bays(e.length, bay)):
                h = (k * 7919 + si * 104729 + e.index * 1299709) % 1000 / 1000.0
                if h < density and u1 - u0 > size[0] + 0.8:
                    u = u0 + 0.5 + (u1 - u0 - size[0] - 1.0) * ((h * 37) % 1.0)
                    ms.append(edge_box(e, u, u + size[0], s.z0 + drop, s.z0 + drop + size[2], 0.0, size[1]))
    if ms:
        b.add(name, merge(ms), color, "equipment")


def add_roof_plant(b, zone_name, wall_color, roof_color, tank_color, parapet_h=1.2, parapet_t=0.25,
                   stations=(0.3, 0.5, 0.7), machine_room=(7.0, 5.0, 3.8), stair_head=(4.5, 3.2, 2.8),
                   tank_r=1.5, tank_h=2.4, keep_out=(), name="roof"):
    """Flat-roof kit for a commercial block: waterproofing slab, parapet ring, and along the long axis at
    `stations` a lift machine room, a water tank on a stand and a stair head. Sizes are (length, width,
    height); boxes shrink to the clear roof width. Adds <name>_slab, <name>_parapet, <name>_plant, <name>_tank."""
    z = b.zone(zone_name)
    b.add(name + "_slab", extrude(z.inset(parapet_t), 0.06, z.top), roof_color, "roof")
    b.add(name + "_parapet", extrude(z.polygon.difference(z.inset(parapet_t)), parapet_h, z.top), wall_color, "wall")
    spots = roof_spots(z, stations, margin=2.0, keep_out=keep_out)
    plant, tank = [], []
    kinds = ["machine", "tank", "stair"]
    for (x, y, w, ang), kind in zip(spots, kinds):
        if kind == "tank":
            r = min(tank_r, w / 2 - 0.3)
            if r > 0.5:
                plant.append(translate(rotate_z(box(2 * r, 2 * r, 0.8, (0, 0, 0.4)), ang), x, y, z.top))
                tank.append(cylinder(r, tank_h, sections=10, base=(x, y, z.top + 0.8)))
        else:
            L, W, H = machine_room if kind == "machine" else stair_head
            W = min(W, w - 0.5)
            if W > 1.5:
                plant.append(translate(rotate_z(box(L, W, H, (0, 0, H / 2)), ang), x, y, z.top))
                plant.append(translate(rotate_z(box(L + 0.4, W + 0.4, 0.2, (0, 0, H + 0.1)), ang), x, y, z.top))
    if plant:
        b.add(name + "_plant", merge(plant), wall_color, "structure")
    if tank:
        b.add(name + "_tank", merge(tank), tank_color, "equipment")


def add_rooftop_billboard(b, zone_name, edge, u0, u1, height, sign_color, text_color, frame_color, lift=1.6,
                          setback=0.6, leg_spacing=4.0, name="sign_rooftop"):
    """Billboard standing on the roof along wall `edge` between u0 and u1: a sign panel `height` tall
    lifted `lift` above the roof on steel legs with back braces every `leg_spacing` metres."""
    z = b.zone(zone_name)
    za, zb = z.top + lift, z.top + lift + height
    b.add(name, edge_box(edge, u0, u1, za, zb, -setback - 0.15, -setback), sign_color, "sign")
    b.add(name + "_text", wall_panel(edge, u0 + (u1 - u0) * 0.12, u1 - (u1 - u0) * 0.12, za + height * 0.3, zb - height * 0.3, -setback + 0.03),
          text_color, "sign")
    legs = []
    n = max(1, int(round((u1 - u0) / leg_spacing)))
    for i in range(n + 1):
        u = u0 + 0.15 + i * (u1 - u0 - 0.3) / n
        legs.append(edge_box(edge, u - 0.08, u + 0.08, z.top, zb, -setback - 0.3, -setback - 0.15))
        legs.append(beam(edge.point(u, z.top, -setback - 2.4), edge.point(u, zb - 0.4, -setback - 0.25), 0.1))
    b.add(name + "_frame", merge(legs), frame_color, "structure")


def add_blade_sign(b, edge, u, z0, z1, sign_color, text_color, width=1.3, name="sign_blade"):
    """Vertical blade sign projecting at right angles from a wall at position `u`, from z0 to z1."""
    b.add(name, edge_box(edge, u - 0.12, u + 0.12, z0, z1, 0.0, width + 0.15), sign_color, "sign")
    n = max(2, int((z1 - z0) / 1.6))
    chars = []
    for i in range(n):                      # one light square per character, on both faces
        zc = z0 + (i + 0.5) * (z1 - z0) / n
        chars.append(edge_box(edge, u - 0.14, u + 0.14, zc - 0.45, zc + 0.45, 0.3, width))
    b.add(name + "_text", merge(chars), text_color, "sign")


def add_entrance_canopy(b, edge, u, z, width, depth, color, hanger_color, name="canopy_main"):
    """Flat entrance canopy at height `z`, `width` along the wall and `depth` out, held by two tie rods."""
    ms = [edge_box(edge, u - width / 2, u + width / 2, z, z + 0.3, 0.0, depth)]
    rods = [beam(edge.point(u + s * (width / 2 - 0.4), z + 2.2, 0.05), edge.point(u + s * (width / 2 - 0.4), z + 0.3, depth - 0.3), 0.08) for s in (-1, 1)]
    b.add(name, merge(ms), color, "structure")
    b.add(name + "_rods", merge(rods), hanger_color, "structure")


# ------------------------------------------------------------------ building

OFFICE_BAY = 3.8
SHOP_BAY = 4.2


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    es = z.edges(min_length=3.0)
    g = {e.index: grade_storey(z, GRADE.get(e.index, 0.0)) for e in es}

    def shops(e):                            # shop storey indices of a wall: two levels at the low end
        return [0, 1] if g[e.index] == 0 else [g[e.index]]

    def offices(e):                          # office storeys above the shops
        return z.storeys[shops(e)[-1] + 1:]

    tip = [e for e in es if e.index in (0, 1, 11, 12)]             # the rounded north-west end
    straight = [e for e in es if e.index not in (0, 1, 11, 12)]
    long_wall = max(es, key=lambda e: e.length)                    # south-west street wall
    low_end = min(es, key=lambda e: GRADE.get(e.index, 0.0))       # south-east end wall

    add_mass_matching_edges(b, "main", TILE_WALL)
    b.add("base_wall", merge([wall_panel(e, 0, e.length, 0, z.storeys[shops(e)[-1]].z1, 0.03) for e in es]), BASE, "wall")
    add_strip_window_facade(b, "main", GLASS, PIER, ALU, edges=straight, storeys_of=offices, bay=OFFICE_BAY,
                            pier_w=0.5, mullions_per_bay=1)
    add_curtain_wall(b, "main", CURTAIN, ALU, edges=tip, storeys_of=offices, mullion_spacing=1.5)
    add_shopfront_row(b, "main", ALU, SHOP_GLASS, SIGNS, storeys_of=shops, bay=SHOP_BAY, pier=0.5, base=0.15,
                      sign_h=0.9, transom=0.0, door_every=2, door_w=1.6, door_color=SHOP_GLASS, sign_text_color=SIGN_TEXT)
    b.add("shop_ledge", merge([wall_slab(e, -0.3, e.length + 0.3, z.storeys[shops(e)[-1]].z1 - 0.15,
                                         z.storeys[shops(e)[-1]].z1 + 0.15, 0.7) for e in es]), PIER, "structure")
    add_ac_units(b, "main", AC, density=0.1, bay=OFFICE_BAY, edges=straight, storeys_of=offices)
    add_roof_plant(b, "main", TILE_WALL, ROOF, ALU, parapet_h=1.2, stations=(0.3, 0.5, 0.68))
    add_rooftop_billboard(b, "main", long_wall, long_wall.length - 22.0, long_wall.length - 2.0, 3.6, BILLBOARD,
                          SIGN_TEXT, STEEL)
    add_blade_sign(b, low_end, low_end.length / 2, z.storeys[2].z0 + 0.6, z.storeys[8].z1, BILLBOARD, SIGN_TEXT)
    u_door = long_wall.length - 2.5 * SHOP_BAY * long_wall.length / (len(bays(long_wall.length, SHOP_BAY)) * SHOP_BAY)
    add_entrance_canopy(b, long_wall, u_door, 3.3, 5.0, 2.4, PIER, STEEL)
    add_double_door(b, long_wall, u_door, 0.15, 2.0, 2.6, ALU, SHOP_GLASS)
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 11
    top = b.bounds()[1][2]
    assert z.top + 3.0 < top < z.top + 6.5, top                    # plant and billboard above the roof line
    for name in ("strip_glass", "strip_piers", "curtain_glass", "shopfront_glass", "roof_parapet", "roof_plant", "sign_rooftop", "ac_units"):
        assert name in b.parts, name
    assert len(b.parts["strip_glass"].mesh.faces) >= 2 * 7 * 8     # at least 7 office storeys on every straight wall
    assert sum(1 for p in b.parts.values() if p.semantic == "sign") >= 6
    assert len(b.joints) == 2
    assert b.triangle_count() < 6000, b.triangle_count()
