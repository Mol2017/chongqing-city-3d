"""日月光中心广场 (SML Center): shopping-mall podium at Jiaochangkou. The towers on it are separate buildings.

Exemplar for large commercial podiums: panel-rhythm facade, street-level shopfronts that follow
a sloping site, entrance portals with canopies, media screens, brand signs, skylight roof with
garden and plant. Panel widths, mullion counts, sign spacing and densities are all parameters.
"""
import math

import numpy as np

from cityagent.sdk import *

CLAD = hex_color("#d9d2c2")
ACCENT = hex_color("#a89f92")
BASE = hex_color("#5b534c")
GLASS = hex_color("#3e5c66")
JOINT = hex_color("#8c867b")
MULLION = hex_color("#9aa3a8")
PORTAL = hex_color("#3a3c40")
CANOPY = hex_color("#9aa3a8")
SHOP_FRAME = hex_color("#7d8387")
SHOP_GLASS = hex_color("#2c3d44")
SIGNS = [hex_color(c) for c in ("#c0392b", "#1f5fa8", "#e2b33c", "#2e8b57", "#e8e4d8", "#7b3fa0")]
SIGN_TEXT = hex_color("#f5f1e6")
PIXELS = [hex_color(c) for c in ("#e04a3a", "#2a7fd4", "#f2c14e", "#36b37e", "#f5f1e6")]
NAME_GOLD = hex_color("#e8c36a")
ROOF = hex_color("#606466")
SKY_GLASS = hex_color("#6f97a6")
GARDEN = hex_color("#5d7f4a")
SHRUB = hex_color("#3f6b3a")
COOLING = hex_color("#b9bdbd")
P_BLUE = hex_color("#1f5fa8")
BARRIER = hex_color("#e2b33c")

# Outside ground level (m above z = 0) along each wall, by edge index of zone.edges(); sampled from the
# project terrain grid (20 m cells): the site climbs from the east end to Jiaochangkou in the north-west.
GRADE = {0: 20.5, 1: 21.4, 2: 22.2, 3: 20.5, 4: 19.1, 5: 17.5, 6: 16.0, 7: 13.5, 8: 12.6, 9: 12.0, 10: 11.0,
         11: 8.5, 12: 5.5, 13: 3.5, 14: 4.0, 15: 4.4, 16: 3.5, 17: 2.5, 18: 1.5, 19: 0.4, 20: 0.3, 21: 0.0,
         22: 0.0, 23: 0.2, 24: 0.3, 25: 0.9, 26: 0.6, 27: 0.9, 28: 1.2, 29: 3.5, 30: 4.5, 31: 6.6, 32: 9.0,
         33: 11.0, 34: 11.7, 35: 16.5}

# Outlines of the three towers standing on the podium (podium frame, from their own map polygons).
TOWERS = [[(47.4, 20.6), (63.7, 37.0), (88.1, 13.3), (71.8, -3.2)],
          [(-50.9, 55.0), (-29.8, 71.1), (-11.6, 47.7), (-32.7, 31.5)],
          [(-91.6, 10.4), (-63.3, 25.2), (-46.9, -5.8), (-75.3, -20.6)]]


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


def grow_ring(ring, d):
    """Push every vertex of a ring `d` metres away from its centroid (a cheap outward offset)."""
    pts = np.asarray(ring, float)
    c = pts.mean(axis=0)
    v = pts - c
    return [tuple(p) for p in c + v * (1 + d / np.linalg.norm(v, axis=1, keepdims=True))]


def tent_strip(p0, p1, half_width, up):
    """Open ridge-shaped strip from p0 to p1 (4 triangles): a cheap raised rib for glazing bars and seams.
    `half_width` and `up` are 3D offsets: sideways to each foot and up to the crest."""
    p0, p1, hw, up = (np.asarray(v, float) for v in (p0, p1, half_width, up))
    v = [p0 - hw, p0 + hw, p0 + up, p1 - hw, p1 + hw, p1 + up]
    return mesh_from(v, [(0, 2, 5), (0, 5, 3), (2, 1, 4), (2, 4, 5)])


# ------------------------------------------------------------------ L3 facade systems

def add_mall_facade_panels(b, zone_name, accent_color, glass_color, joint_color, mullion_color, edges=None,
                           storeys_of=None, panel_w=8.0, rhythm="ABAG", rhythm_of=None, joints=True,
                           mullions_per_panel=3, name="facade"):
    """Mall facade of large cladding panels in a rhythm along the walls. `rhythm` is read panel by panel
    and runs on around corners: 'A' = main cladding (the mass shows), 'B' = accent panel, 'G' = glazed
    panel with `mullions_per_panel` mullions and a line at each floor. rhythm_of(edge) -> str overrides
    it for a wall (e.g. "G" for an all-glass corner). `joints` draws a line at every panel edge and floor.
    storeys_of(edge) -> [Storey, ...] sets the storeys covered on each wall. Flat panels only:
    about 2 triangles per solid panel, 2 * (1 + mullions + floors) per glazed one."""
    z = b.zone(zone_name)
    accents, glass, lines, mull = [], [], [], []
    k0 = 0
    for e in (edges if edges is not None else z.edges(min_length=3.0)):
        sts = storeys_of(e) if storeys_of else z.storeys
        if not sts:
            continue
        z0, z1 = sts[0].z0 + 0.25, sts[-1].z1
        pattern = (rhythm_of(e) if rhythm_of else None) or rhythm
        bs = bays(e.length, panel_w)
        for k, (u0, u1) in enumerate(bs):
            kind = pattern[(k0 + k) % len(pattern)]
            if kind == "B":
                accents.append(wall_panel(e, u0 + 0.06, u1 - 0.06, z0, z1, 0.05))
            elif kind == "G":
                glass.append(wall_panel(e, u0 + 0.25, u1 - 0.25, z0, z1 - 0.5, 0.06))
                for j in range(mullions_per_panel):
                    um = u0 + (j + 1) * (u1 - u0) / (mullions_per_panel + 1)
                    mull.append(wall_panel(e, um - 0.06, um + 0.06, z0, z1 - 0.5, 0.09))
                for s in sts[1:]:
                    mull.append(wall_panel(e, u0 + 0.25, u1 - 0.25, s.z0 - 0.2, s.z0 + 0.2, 0.09))
            if joints and k > 0:
                lines.append(wall_panel(e, u0 - 0.05, u0 + 0.05, z0, z1, 0.07))
        if joints:
            for s in sts[1:]:
                lines.append(wall_panel(e, 0, e.length, s.z0 - 0.06, s.z0 + 0.06, 0.07))
        k0 += len(bs)
    if accents:
        b.add(name + "_accent", merge(accents), accent_color, "wall")
    if glass:
        b.add(name + "_glass", merge(glass), glass_color, "glass")
        b.add(name + "_mullions", merge(mull), mullion_color, "structure")
    if lines:
        b.add(name + "_joints", merge(lines), joint_color, "wall")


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

def add_entrance_portal(b, zone_name, edge, u, storey_index, frame_color, glass_color, mullion_color, canopy_color,
                        sign_color, text_color, width=14.0, storeys_high=2, depth=1.6, pylon=1.4, lintel=1.6,
                        canopy_out=2.4, mullion_spacing=2.2, door_w=2.4, name="portal"):
    """Big framed mall entrance on a wall at position `u`, standing on storey `storey_index` and
    `storeys_high` storeys tall: two pylons and a lintel `depth` proud, glass infill with mullions,
    a canopy at door-head height, a sign on the lintel and a hinged double door.
    Adds <name>_frame, _glass, _mullions, _canopy, _sign, _door_left/_right (+ hinges)."""
    z = b.zone(zone_name)
    sts = z.storeys[storey_index:storey_index + storeys_high]
    z0, z1 = sts[0].z0, sts[-1].z1
    ua, ub = u - width / 2, u + width / 2
    b.add(name + "_frame", merge(wall_slab(edge, ua, ua + pylon, z0, z1, depth), wall_slab(edge, ub - pylon, ub, z0, z1, depth),
                                 wall_slab(edge, ua, ub, z1 - lintel, z1, depth)), frame_color, "structure")
    b.add(name + "_glass", wall_panel(edge, ua + pylon, ub - pylon, z0, z1 - lintel, 0.3), glass_color, "glass")
    head = z0 + 3.3
    ms = [wall_panel(edge, ua + pylon, ub - pylon, head - 0.1, head + 0.1, 0.34)]
    n = max(2, int(round((width - 2 * pylon) / mullion_spacing)))
    for i in range(1, n):
        um = ua + pylon + i * (width - 2 * pylon) / n
        ms.append(wall_panel(edge, um - 0.06, um + 0.06, z0, z1 - lintel, 0.34))
    b.add(name + "_mullions", merge(ms), mullion_color, "structure")
    b.add(name + "_canopy", edge_box(edge, ua + pylon * 0.5, ub - pylon * 0.5, head + 0.15, head + 0.45, 0.0, depth + canopy_out),
          canopy_color, "structure")
    b.add(name + "_sign", wall_panel(edge, u - width * 0.3, u + width * 0.3, z1 - lintel + 0.25, z1 - 0.25, depth + 0.03), sign_color, "sign")
    b.add(name + "_sign_text", wall_panel(edge, u - width * 0.2, u + width * 0.2, z1 - lintel + 0.55, z1 - 0.55, depth + 0.06), text_color, "sign")
    add_double_door(b, edge, u, z0, door_w, 2.8, frame_color, glass_color, name=name + "_door")


def add_media_screen(b, edge, u, z0, width, height, frame_color, pixel_colors, tiles=(6, 4), depth=0.5, name="screen"):
    """LED media screen on a wall: a frame box `depth` proud and a screen face made of `tiles` =
    (columns, rows) flat colour tiles in a fixed pseudo-image pattern (semantic sign, lit at night).
    Fewer tiles = cheaper. Adds <name>_frame and <name>_px<i> per colour."""
    b.add(name + "_frame", wall_slab(edge, u - width / 2 - 0.4, u + width / 2 + 0.4, z0 - 0.4, z0 + height + 0.4, depth), frame_color, "structure")
    cols, rows = tiles
    px = [[] for _ in pixel_colors]
    for i in range(cols):
        for j in range(rows):
            ci = (i * i + 3 * j + (i * j) % 2) % len(pixel_colors)
            px[ci].append(wall_panel(edge, u - width / 2 + i * width / cols, u - width / 2 + (i + 1) * width / cols,
                                     z0 + j * height / rows, z0 + (j + 1) * height / rows, depth + 0.03))
    for ci, ms in enumerate(px):
        if ms:
            b.add(f"{name}_px{ci}", merge(ms), pixel_colors[ci], "sign")


def add_signboards(b, zone_name, colors, text_color, edges=None, z_center=None, spacing=14.0, size=(6.0, 1.8),
                   density=1.0, min_wall=10.0, skip=None, name="sign_brand"):
    """Row of brand light boxes high on the walls: one per `spacing` metres of wall on a fraction
    `density` of the slots, widths varying around size[0], colours cycling through `colors`
    (semantic sign). z_center defaults to 2.6 m under the zone top. skip(edge, slot) leaves a slot empty."""
    z = b.zone(zone_name)
    zc = z.top - 2.6 if z_center is None else z_center
    boards = [[] for _ in colors]
    texts = []
    for e in (edges if edges is not None else z.edges(min_length=min_wall)):
        if e.length < min_wall:
            continue
        for k, (u0, u1) in enumerate(bays(e.length, spacing)):
            h = (k * 7919 + e.index * 104729) % 1000 / 1000.0
            if h >= density or (skip and skip(e, k)):
                continue
            w = min(size[0] * (0.7 + 0.5 * ((h * 13) % 1.0)), u1 - u0 - 1.0)
            uc = (u0 + u1) / 2
            ci = (e.index + 2 * k) % len(colors)
            boards[ci].append(wall_panel(e, uc - w / 2, uc + w / 2, zc - size[1] / 2, zc + size[1] / 2, 0.14))
            texts.append(wall_panel(e, uc - w * 0.32, uc + w * 0.32, zc - size[1] * 0.2, zc + size[1] * 0.2, 0.17))
    for ci, ms in enumerate(boards):
        if ms:
            b.add(f"{name}_{ci}", merge(ms), colors[ci], "sign")
    if texts:
        b.add(f"{name}_text", merge(texts), text_color, "sign")


def add_letter_sign(b, edge, u, z0, chars, char_size, color, gap=0.35, proud=0.25, name="sign_name"):
    """Building name as `chars` separate square letters of `char_size`, centred on wall position `u`."""
    total = chars * char_size + (chars - 1) * gap * char_size
    ms = []
    for i in range(chars):
        ua = u - total / 2 + i * char_size * (1 + gap)
        ms.append(wall_panel(edge, ua, ua + char_size, z0, z0 + char_size, proud))
    b.add(name, merge(ms), color, "sign")


def add_carpark_entry(b, edge, u, z0, frame_color, void_color, sign_color, barrier_color, width=7.0, height=3.4,
                      name="carpark_entry"):
    """Vehicle entrance to a basement car park: dark opening, frame, a blue P sign above and a
    barrier arm on a post with a revolute joint (the arm lifts)."""
    ua, ub = u - width / 2, u + width / 2
    b.add(name, wall_panel(edge, ua, ub, z0, z0 + height, 0.05), void_color, "door")
    b.add(name + "_frame", merge(wall_slab(edge, ua - 0.5, ua, z0, z0 + height + 0.5, 0.4), wall_slab(edge, ub, ub + 0.5, z0, z0 + height + 0.5, 0.4),
                                 wall_slab(edge, ua, ub, z0 + height, z0 + height + 0.5, 0.4)), frame_color, "structure")
    b.add(name + "_sign", wall_panel(edge, u - 0.9, u + 0.9, z0 + height + 0.7, z0 + height + 2.5, 0.12), sign_color, "sign")
    b.add("carpark_post", edge_box(edge, ua + 0.2, ua + 0.5, z0, z0 + 1.1, 1.0, 1.3), frame_color, "structure")
    b.add("carpark_barrier", edge_box(edge, ua + 0.35, ub - 0.6, z0 + 0.95, z0 + 1.07, 1.1, 1.2), barrier_color, "equipment")
    n = edge.normal
    b.joint("carpark_barrier_hinge", "revolute", "carpark_barrier", edge.point(ua + 0.35, z0 + 1.0, 1.15), (n[0], n[1], 0), 0.0, 1.45)


def add_skylight_roof(b, zone_name, roof_color, parapet_color, glass_color, frame_color, parapet_h=1.5, parapet_t=0.4,
                      stations=(0.3, 0.5, 0.7), unit=(24.0, 10.0, 3.0), kerb=0.8, rib_spacing=3.0, keep_out=(),
                      simplify=0.4, name="roof"):
    """Flat mall roof with atrium skylights: roof slab, parapet ring and, at each `station` along the
    long axis, a ridge skylight `unit` = (length, width, rise) on a kerb, centred on the clear roof
    there and shortened until it fits inside the outline and outside `keep_out` rings (towers).
    `rib_spacing` sets the glazing bars (0 = none). Adds <name>_slab, <name>_parapet, skylight_glass,
    skylight_frame. Returns the spots used [(x, y, clear_width, angle)]."""
    z = b.zone(zone_name)
    outline = z.polygon.simplify(simplify)
    inner = z.inset(parapet_t)
    b.add(name + "_slab", extrude(inner, 0.06, z.top), roof_color, "roof")
    b.add(name + "_parapet", extrude(outline.difference(inner), parapet_h, z.top), parapet_color, "wall")
    ring = list(z.inset(2.0).exterior.coords)[:-1]
    spots = roof_spots(z, stations, margin=2.0, keep_out=keep_out)
    glass, frames = [], []
    for x, y, w, ang in spots:
        L, W, rise = unit
        W = min(W, w - 4.0)
        if W < 4.0:
            continue
        a = math.radians(ang)
        ax, ay = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])

        def fits(length):
            for sx in (-1, 1):
                for sy in (-1, 1):
                    p = np.array([x, y]) + ax * sx * length / 2 + ay * sy * W / 2
                    if not point_in_ring(ring, p[0], p[1]) or any(point_in_ring(k, p[0], p[1]) for k in keep_out):
                        return False
            return True

        while L > 6.0 and not fits(L):
            L *= 0.8
        if L <= 6.0:
            continue
        v = [(-L / 2, -W / 2, 0), (-L / 2, W / 2, 0), (-L / 2, 0, rise), (L / 2, -W / 2, 0), (L / 2, W / 2, 0), (L / 2, 0, rise)]
        prism = mesh_from(v, [(0, 2, 1), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)])
        prism.fix_normals()
        parts = [box(L + 0.6, W + 0.6, kerb, (0, 0, kerb / 2 - 0.0))]
        ribs = [tent_strip((-L / 2, 0, rise), (L / 2, 0, rise), (0, 0.12, 0), (0, 0, 0.15))]
        if rib_spacing > 0:
            n = max(1, int(round(L / rib_spacing)))
            for i in range(n + 1):
                xr = -L / 2 + i * L / n
                for sy in (-1, 1):
                    ribs.append(tent_strip((xr, 0, rise), (xr, sy * W / 2, 0), (0.08, 0, 0), (0, sy * 0.05, 0.1)))
        place = lambda m, dz: translate(rotate_z(m, ang), x, y, z.top + dz)
        glass.append(place(prism, kerb))
        frames.append(place(merge(parts), 0.0))
        frames.append(place(merge(ribs), kerb))
    if glass:
        b.add("skylight_glass", merge(glass), glass_color, "glass")
        b.add("skylight_frame", merge(frames), frame_color, "structure")
    return spots


def add_roof_garden(b, zone_name, bed_color, shrub_color, stations=(0.2,), bed=(18.0, 10.0), shrubs=4, keep_out=(),
                    name="roof_garden"):
    """Roof garden beds: at each station along the long axis a planted bed `bed` = (length, width)
    sized down to the clear roof, with `shrubs` conical shrubs on it."""
    z = b.zone(zone_name)
    beds, cones = [], []
    for x, y, w, ang in roof_spots(z, stations, margin=3.0, keep_out=keep_out):
        L, W = bed[0], min(bed[1], w - 2.0)
        if W < 3.0:
            continue
        beds.append(translate(rotate_z(box(L, W, 0.45, (0, 0, 0.225)), ang), x, y, z.top))
        a = math.radians(ang)
        for i in range(shrubs):
            t = (i + 0.5) / shrubs - 0.5
            off = (W * 0.25) * (1 if i % 2 == 0 else -1)
            px, py = x + math.cos(a) * t * L * 0.85 - math.sin(a) * off, y + math.sin(a) * t * L * 0.85 + math.cos(a) * off
            cones.append(cone(1.5, 3.2, sections=6, base=(px, py, z.top + 0.4)))
    if beds:
        b.add(name, merge(beds), bed_color, "ground")
        if cones:
            b.add("roof_shrubs", merge(cones), shrub_color, "ornament")


def add_cooling_plant(b, zone_name, color, base_color, station=0.85, count=4, radius=2.0, height=3.6, keep_out=(),
                      name="cooling_towers"):
    """Row of `count` round cooling towers on a plinth, along the long axis at `station`."""
    z = b.zone(zone_name)
    spots = roof_spots(z, (station,), margin=3.0, keep_out=keep_out)
    if not spots:
        return
    x, y, w, ang = spots[0]
    r = min(radius, w / 2 - 1.0)
    if r < 0.8:
        return
    a = math.radians(ang)
    span = count * 2 * r * 1.25
    towers = []
    for i in range(count):
        t = (i + 0.5) / count - 0.5
        px, py = x + math.cos(a) * t * span, y + math.sin(a) * t * span
        towers.append(cylinder(r, height, sections=8, base=(px, py, z.top + 0.5)))
        towers.append(cylinder(r * 0.7, 0.5, sections=8, base=(px, py, z.top + 0.5 + height)))
    b.add("cooling_base", translate(rotate_z(box(span + 1.0, 2 * r + 1.0, 0.5, (0, 0, 0.25)), ang), x, y, z.top), base_color, "structure")
    b.add(name, merge(towers), color, "equipment")


def add_roof_units(b, zone_name, color, stations=(0.3, 0.5, 0.7), size=(6.0, 3.0, 2.4), offset=0.3, keep_out=(),
                   name="roof_units"):
    """Air-handling units on a flat roof: at each station along the long axis one box on either side of
    the centre line, `offset` (fraction of the clear roof width) away from it; boxes that would leave the
    roof or land in a `keep_out` ring are dropped."""
    z = b.zone(zone_name)
    ring = list(z.inset(3.0).exterior.coords)[:-1]
    ms = []
    for x, y, w, ang in roof_spots(z, stations, margin=3.0, keep_out=keep_out):
        a = math.radians(ang)
        for side in (-1, 1):
            px, py = x - math.sin(a) * side * offset * w, y + math.cos(a) * side * offset * w
            if point_in_ring(ring, px, py) and not any(point_in_ring(k, px, py) for k in keep_out):
                ms.append(translate(rotate_z(box(size[0], size[1], size[2], (0, 0, size[2] / 2)), ang), px, py, z.top))
    if ms:
        b.add(name, merge(ms), color, "equipment")


# ------------------------------------------------------------------ building

PANEL_W = 8.0
# (name, edge index, position along the wall as a fraction, width, storeys high): entrances
PORTALS = [("portal_west", 7, 0.36, 14.0, 2), ("portal_south", 12, 0.5, 12.0, 2),
           ("portal_east", 28, 0.38, 14.0, 2), ("portal_north", 31, 0.5, 10.0, 2)]


def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    es = z.edges(min_length=3.0)
    by_index = {e.index: e for e in es}
    g = {e.index: grade_storey(z, GRADE.get(e.index, 0.0), tol=3.0) for e in es}
    keep_out = [grow_ring(t, 3.0) for t in TOWERS]

    def street(e):                           # the shop storey of a wall
        return [g[e.index]]

    def upper(e):                            # storeys above the shops
        return z.storeys[g[e.index] + 1:]

    portal_span = {}                         # edge index -> (u0, u1) taken by a portal
    for name, ei, f, w, n in PORTALS:
        e = by_index[ei]
        portal_span[ei] = (f * e.length - w / 2, f * e.length + w / 2)

    def at_portal(e, k, bay=PANEL_W):
        if e.index not in portal_span:
            return False
        u0, u1 = bays(e.length, bay)[k]
        p0, p1 = portal_span[e.index]
        return u1 > p0 + 0.5 and u0 < p1 - 0.5

    add_mass_matching_edges(b, "main", CLAD)
    b.add("base_wall", merge([wall_panel(e, 0, e.length, 0, z.storeys[g[e.index]].z0 + 0.25, 0.03) for e in es if g[e.index] > 0]),
          BASE, "wall")
    add_mall_facade_panels(b, "main", ACCENT, GLASS, JOINT, MULLION, storeys_of=upper, panel_w=PANEL_W, rhythm="ABAG",
                           rhythm_of=lambda e: "G" if e.index in (3, 4, 5, 6) else None, mullions_per_panel=3)
    add_shopfront_row(b, "main", SHOP_FRAME, SHOP_GLASS, SIGNS, storeys_of=street, bay=PANEL_W, pier=0.9, base=0.2,
                      sign_h=1.2, transom=0.0, door_every=3, door_w=2.2, door_color=SHOP_GLASS, sign_text_color=SIGN_TEXT,
                      skip=at_portal)
    b.add("shop_ledge", merge([wall_slab(e, -0.2, e.length + 0.2, z.storeys[g[e.index]].z1 - 0.05, z.storeys[g[e.index]].z1 + 0.3, 1.1)
                               for e in es]), JOINT, "structure")
    for name, ei, f, w, n in PORTALS:
        e = by_index[ei]
        n = min(n, len(z.storeys) - g[ei])
        add_entrance_portal(b, "main", e, f * e.length, g[ei], PORTAL, SHOP_GLASS, MULLION, CANOPY, SIGNS[0], SIGN_TEXT,
                            width=w, storeys_high=n, name=name)
    west, east = by_index[7], by_index[28]
    add_media_screen(b, west, west.length * 0.78, z.storeys[4].z0 + 1.2, 13.0, 7.5, PORTAL, PIXELS, tiles=(6, 4), name="screen_west")
    add_media_screen(b, east, east.length * 0.72, z.storeys[2].z0 + 1.5, 18.0, 9.0, PORTAL, PIXELS, tiles=(8, 4), name="screen_east")
    add_letter_sign(b, west, west.length * 0.36, z.top - 3.6, 7, 1.7, NAME_GOLD)
    add_signboards(b, "main", SIGNS, SIGN_TEXT, spacing=16.0, size=(6.5, 1.9), density=0.75,
                   skip=lambda e, k: e.index in (3, 4, 5, 6, 7))
    low = by_index[18]
    add_carpark_entry(b, low, low.length * 0.75, 0.0, PORTAL, hex_color("#26282b"), P_BLUE, BARRIER)
    add_skylight_roof(b, "main", ROOF, CLAD, SKY_GLASS, MULLION, parapet_h=1.5, stations=(0.2, 0.34, 0.48, 0.62),
                      unit=(26.0, 11.0, 3.2), keep_out=keep_out)
    add_roof_garden(b, "main", GARDEN, SHRUB, stations=(0.1, 0.76), bed=(20.0, 12.0), shrubs=5, keep_out=keep_out)
    add_cooling_plant(b, "main", COOLING, ROOF, station=0.9, count=4, keep_out=keep_out)
    add_roof_units(b, "main", COOLING, stations=(0.15, 0.27, 0.41, 0.55, 0.69, 0.83), keep_out=keep_out)
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 6
    top = b.bounds()[1][2]
    assert z.top + 1.4 < top < z.top + 6.0, top
    for name in ("facade_accent", "facade_glass", "shopfront_glass", "portal_west_frame", "screen_west_frame",
                 "roof_parapet", "skylight_glass", "roof_garden", "cooling_towers", "carpark_barrier"):
        assert name in b.parts, name
    assert sum(1 for p in b.parts.values() if p.semantic == "sign") >= 12
    # roof elements must stay off the three tower footprints
    for name in ("skylight_glass", "roof_garden", "cooling_towers", "roof_units"):
        m = b.parts[name].mesh
        for v in m.vertices[::7]:
            assert not any(point_in_ring(t, v[0], v[1]) for t in TOWERS), name
    assert len(b.joints) == 9
    assert b.triangle_count() < 10000, b.triangle_count()
