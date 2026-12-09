"""Chongqing Times Square: six-level mall podium filling the mapped block and a 195 m tower
(Times Palace offices / flats) on its Qingnian Road side.

The tower's position, plate and appearance are inferred, and the 195 m map tag is unverified:
see facts.json.
"""
import math

import numpy as np

from cityagent.sdk import *

WALL = hex_color("#d5d3ca")
GLASS = hex_color("#4c7f8e")
TOWER_PIER = hex_color("#c2c0b6")
STONE = hex_color("#c9c2b3")
PIER = hex_color("#a8a195")
SHOP_GLASS = hex_color("#35586a")
ATRIUM_GLASS = hex_color("#5a8ea6")
SCREEN = hex_color("#18222e")
SIGN = hex_color("#c7a23a")
METAL = hex_color("#cfd4d8")
ROOF = hex_color("#6f7478")
DARK = hex_color("#3b4046")


# ----------------------------------------------------------------------------- shapes

def shape_chamfered_rect(length, width, chamfer, angle_deg=0.0, center=(0.0, 0.0)):
    """Rectangle `length` x `width` with 45-degree corner cuts of `chamfer`, turned by `angle_deg`.
    Always 8 points, counter-clockwise, so rings of different chamfer loft onto each other."""
    hx, hy, c = length / 2.0, width / 2.0, max(chamfer, 0.01)
    pts = [(hx - c, -hy), (hx, -hy + c), (hx, hy - c), (hx - c, hy),
           (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy)]
    ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    return [(center[0] + x * ca - y * sa, center[1] + x * sa + y * ca) for x, y in pts]


def shape_annular_sector(r_in, r_out, deg0, deg1, height, z=0.0, center=(0.0, 0.0), steps=8):
    """Curved block: the part of a ring between two radii and two bearings (degrees, from +x)."""
    a = np.radians(np.linspace(deg0, deg1, steps + 1))
    outer = [(center[0] + r_out * math.cos(t), center[1] + r_out * math.sin(t)) for t in a]
    inner = [(center[0] + r_in * math.cos(t), center[1] + r_in * math.sin(t)) for t in a[::-1]]
    return extrude(outer + inner, height, z)


def face_edge(zone, bearing_deg, min_length=3.0):
    """The wall of a zone whose outward normal is closest to `bearing_deg` (degrees from +x)."""
    n = np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
    return max(zone.edges(min_length=min_length, simplify=0), key=lambda e: float(e.normal @ n))


# ----------------------------------------------------------------------------- L1 helper

def add_setback_tier(b, name, polygon, storeys):
    """New zone with its own outline that covers the given run of storeys of another zone and keeps
    exactly their floor lines (so facade bands line up across setbacks)."""
    z = b.add_zone(name, polygon, storeys[0].z0, storeys[-1].z1, levels=len(storeys))
    z.storeys = list(storeys)
    return z


# ----------------------------------------------------------------------------- L3 facade

def add_curtain_wall(b, zone_name, body_color, glass_color, fin_color, fin_spacing=3.0, fin_depth=0.35,
                     fin_width=0.25, sill=1.0, head=0.25, margin=0.3, storeys=None, fins_from=None):
    """Unitised curtain wall on a zone: spandrel-coloured body, one ribbon of vision glass per storey per
    wall, vertical fins at `fin_spacing`. `storeys` limits the ribbons, `fins_from` raises the fin feet."""
    z = b.zone(zone_name)
    b.mass(zone_name, body_color, semantic="glass")
    b.window_bands(zone_name, glass_color, sill=sill, head=head, margin=margin, storeys=storeys)
    b.mullions(zone_name, fin_color, spacing=fin_spacing, depth=fin_depth, width=fin_width,
               name=f"fins_{zone_name}", z0=z.base if fins_from is None else fins_from)


def add_corner_rails(b, zone_name, width, proud, color, z0=None, z1=None, name=None):
    """Metal strip wrapped round every corner of a zone, full height."""
    z = b.zone(zone_name)
    z0 = z.base if z0 is None else z0
    z1 = z.top if z1 is None else z1
    ms = []
    for e in z.edges(min_length=1.0, simplify=0):
        ms.append(wall_slab(e, 0.0, width, z0, z1, proud))
        ms.append(wall_slab(e, e.length - width, e.length, z0, z1, proud))
    return b.add(name or f"rails_{zone_name}", merge(ms), color, "structure")


def add_belt_bands(b, zone_names, floor_lines, height, proud, color, name="belt_bands"):
    """Projecting metal belt round the tower at each listed height; the belt follows the outline of
    whichever of `zone_names` contains that height."""
    ms = []
    for zl in floor_lines:
        for zn in zone_names:
            z = b.zone(zn)
            if z.base - 1e-6 <= zl - height / 2 and zl <= z.top + 1e-6:
                ms.append(extrude(z.polygon.buffer(proud, join_style=2), height, zl - height / 2))
                break
    return b.add(name, merge(ms), color, "ornament")


def add_pier_base(b, zone_name, storeys, pier_spacing, pier_width, pier_depth, fascia_height, stone_color,
                  glass_color, min_edge=6.0, name="base"):
    """Street-level base over the given storeys: full-height lobby glazing between stone piers under a
    stone fascia."""
    z = b.zone(zone_name)
    z0, z1 = storeys[0].z0, storeys[-1].z1
    glass, piers, fascia = [], [], []
    for e in z.edges(min_length=1.0, simplify=0):
        fascia.append(wall_slab(e, 0, e.length, z1 - fascia_height, z1, pier_depth))
        if e.length < min_edge:
            piers.append(wall_slab(e, 0, e.length, z0, z1 - fascia_height, pier_depth * 0.6))
            continue
        glass.append(wall_panel(e, 0.2, e.length - 0.2, z0 + 0.3, z1 - fascia_height, 0.10))
        n = max(int(round(e.length / pier_spacing)), 1)
        for k in range(n + 1):
            u = min(max(k * e.length / n - pier_width / 2, 0), e.length - pier_width)
            piers.append(wall_slab(e, u, u + pier_width, z0, z1 - fascia_height, pier_depth))
        for s in storeys[1:]:
            fascia.append(wall_slab(e, 0, e.length, s.z0 - 0.15, s.z0 + 0.15, pier_depth * 0.5))
    b.add(f"{name}_glass", merge(glass), glass_color, "glass")
    b.add(f"{name}_piers", merge(piers), stone_color, "column")
    b.add(f"{name}_fascia", merge(fascia), stone_color, "wall")


# ----------------------------------------------------------------------------- L4 elements

def add_faceted_crown(b, base_ring, z0, z1, top_scale, glass_color, rib_color, ring_beams=2, rib=0.4,
                      name="crown"):
    """Tapered glass crown: lofts `base_ring` at z0 to the same ring scaled by `top_scale` at z1, with a
    rib on every hip, `ring_beams` horizontal beams and a flat cap. Returns the top ring."""
    base = np.asarray(base_ring, float)
    c = base.mean(axis=0)
    top = c + (base - c) * top_scale
    b.add(f"{name}_glass", loft([(base, z0), (top, z1)]), glass_color, "glass")
    ribs = []
    for p, q in zip(base, top):
        ribs.append(beam((p[0], p[1], z0), (q[0], q[1], z1), rib))
    for k in range(1, ring_beams + 1):
        t = k / (ring_beams + 1)
        r = base + (top - base) * t
        zz = z0 + (z1 - z0) * t
        for p, q in zip(r, np.roll(r, -1, axis=0)):
            ribs.append(beam((p[0], p[1], zz), (q[0], q[1], zz), rib * 0.7))
    ribs.append(extrude([tuple(p) for p in c + (base - c) * 1.01], rib, z0 - rib / 2))
    ribs.append(extrude([tuple(p) for p in c + (top - c) * 1.03], rib * 1.5, z1 - rib * 0.5))
    b.add(f"{name}_ribs", merge(ribs), rib_color, "structure")
    return [tuple(p) for p in top]


def add_spire(b, center, z0, height, base_radius, tip_radius, collars, color, beacon_color, name="spire"):
    """Tapered mast standing at `center` from z0, with `collars` ring platforms and a beacon on the tip."""
    m = [revolve([(0, 0), (base_radius, 0), (tip_radius, height), (0, height)], 12, (center[0], center[1], z0))]
    for k in range(1, collars + 1):
        t = k / (collars + 1)
        r = base_radius + (tip_radius - base_radius) * t
        m.append(cylinder(r * 1.7, 0.35, 12, (center[0], center[1], z0 + height * t)))
    b.add(name, merge(m), color, "structure")
    b.add(f"{name}_beacon", sphere(max(tip_radius * 2.2, 0.3), (center[0], center[1], z0 + height - 0.1), 1),
          beacon_color, "equipment")
    return z0 + height


def add_entrance_canopy(b, name, edge, u_center, width, z, depth, thickness, color, rod_color, rods=4,
                        rod_rise=3.5):
    """Flat canopy projecting `depth` from a wall at height z, hung on `rods` tie rods."""
    u0, u1 = u_center - width / 2, u_center + width / 2
    b.add(name, wall_slab(edge, u0, u1, z, z + thickness, depth), color, "roof")
    rs = []
    for k in range(rods):
        u = u0 + (k + 0.5) * width / rods
        rs.append(tube([edge.point(u, z + rod_rise, 0.0), edge.point(u, z + thickness, depth * 0.85)], 0.06, 6))
    b.add(f"{name}_rods", merge(rs), rod_color, "structure")


def add_revolving_door(b, name, edge, u, z0, diameter, height, frame_color, glass_color, wings=4):
    """Revolving door half-recessed in a wall: two curved drum shells, a round head and a rotor of
    `wings` leaves. The rotor is its own part on a continuous vertical joint."""
    r = diameter / 2.0
    c = edge.point(u, z0, r * 0.35)
    shells = [shape_annular_sector(r - 0.07, r, edge.angle + s - 52, edge.angle + s + 52, height, z0, (c[0], c[1]))
              for s in (0, 180)]
    b.add(f"{name}_drum", merge(shells), glass_color, "glass")
    b.add(f"{name}_head", cylinder(r + 0.12, 0.3, 24, (c[0], c[1], z0 + height)), frame_color, "structure")
    rot = [cylinder(0.08, height, 8, (c[0], c[1], z0))]
    for k in range(wings):
        w = box(r - 0.12, 0.05, height - 0.1, ((r - 0.12) / 2, 0, z0 + height / 2))
        rot.append(translate(rotate_z(w, edge.angle + 45 + k * 360.0 / wings), c[0], c[1], 0))
    b.add(name, merge(rot), frame_color, "door")
    b.joint(f"{name}_spin", "continuous", name, (c[0], c[1], z0), (0, 0, 1))


def add_roof_plant(b, zone_name, inset, height, color, name="roof_plant"):
    """Louvred plant screen set back `inset` from the roof edge of a zone."""
    z = b.zone(zone_name)
    return b.add(name, extrude(z.inset(inset), height, z.top), color, "equipment")


def add_parapet(b, zone_name, height, thickness, color, name=None):
    """Upstand wall round the roof edge of a zone."""
    z = b.zone(zone_name)
    ring = z.polygon.difference(z.inset(thickness))
    return b.add(name or f"parapet_{zone_name}", extrude(ring, height, z.top), color, "wall")


def add_roof_deck(b, zone_name, color, inset=0.5, thickness=0.15, name=None):
    """Roof finish slab just inside the parapet line of a zone."""
    z = b.zone(zone_name)
    return b.add(name or f"roof_{zone_name}", extrude(z.inset(inset), thickness, z.top), color, "roof")


def add_podium_facade(b, zone_name, wall_color, glass_color, pier_color, shop_levels=1, pier_spacing=8.0,
                      pier_width=0.9, sill=1.1, head=0.9, band_color=None, parapet=1.2):
    """Retail podium: clad body, shopfront glazing between piers on the lowest `shop_levels` storeys,
    ribbon windows above, a projecting band at each floor line and a parapet."""
    z = b.zone(zone_name)
    b.mass(zone_name, wall_color)
    shop = z.storeys[:shop_levels]
    add_pier_base(b, zone_name, shop, pier_spacing, pier_width, 0.35, 0.9, pier_color, glass_color,
                  name=f"shopfront_{zone_name}")
    if len(z.storeys) > shop_levels:
        b.window_bands(zone_name, glass_color, sill=sill, head=head, margin=1.2, storeys=z.storeys[shop_levels:])
        b.spandrels(zone_name, band_color or pier_color, height=0.35, proud=0.2, storeys=z.storeys[shop_levels:-1])
    if parapet:
        add_parapet(b, zone_name, parapet, 0.4, wall_color)


def add_media_screen(b, name, edge, u0, u1, z0, z1, frame_color, screen_color, art, depth=0.5, border=0.4):
    """Large LED media wall hung on a facade: framed box with a dark screen face."""
    b.add(f"{name}_frame", wall_slab(edge, u0, u1, z0, z1, depth), frame_color, "structure")
    b.add(name, wall_panel(edge, u0 + border, u1 - border, z0 + border, z1 - border, depth + 0.04), screen_color, "sign")
    b.displays.append(dict(art=art, at=edge.point((u0+u1)/2,(z0+z1)/2,depth+.08).tolist(),
                           normal=edge.normal.tolist(), width=u1-u0-2*border, height=z1-z0-2*border))


def add_corner_pylons(b, zone_name, max_face, proud, color, glass_color, rise=0.0, strip=2.4, z0=None,
                      name=None):
    """Clad every short face (shorter than `max_face`) of a zone as a solid pylon standing `proud` of the
    glass, with one vertical window strip, running `rise` above the roof."""
    z = b.zone(zone_name)
    z0 = z.base if z0 is None else z0
    solid, glass = [], []
    for e in z.edges(min_length=1.0, simplify=0):
        if e.length >= max_face:
            continue
        solid.append(wall_slab(e, 0, e.length, z0, z.top + rise, proud))
        if e.length > strip + 2:
            glass.append(wall_panel(e, e.length / 2 - strip / 2, e.length / 2 + strip / 2, z0 + 1.0, z.top - 1.0, proud + 0.05))
    name = name or f"pylons_{zone_name}"
    b.add(name, merge(solid), color, "wall")
    if glass:
        b.add(f"{name}_glass", merge(glass), glass_color, "glass")


def add_stepped_crown(b, base_zone_name, storey_groups, scales, prefix="crown", about=None):
    """Setback crown: one zone per group of storeys, each the outline of `base_zone_name` scaled by the
    matching entry of `scales` about `about` (default: its centroid). Returns the zone names."""
    base = b.zone(base_zone_name).polygon
    c = base.centroid if about is None else about
    names = []
    for k, (group, s) in enumerate(zip(storey_groups, scales)):
        nm = f"{prefix}{k + 1}"
        add_setback_tier(b, nm, affinity.scale(base, s, s, origin=(c.x, c.y) if hasattr(c, "x") else c), group)
        names.append(nm)
    return names


def add_helipad(b, center, z, radius, deck_color, mark_color, legs=6, drop=2.5, name="helipad"):
    """Round helicopter deck standing `drop` above a roof on `legs` struts, with a ring and an H mark."""
    cx, cy = center
    b.add(name, cylinder(radius, 0.35, 32, (cx, cy, z - 0.35)), deck_color, "roof")
    ls = []
    for k in range(legs):
        a = 2 * math.pi * k / legs
        ls.append(beam((cx + radius * 0.8 * math.cos(a), cy + radius * 0.8 * math.sin(a), z - 0.3),
                       (cx + radius * 0.55 * math.cos(a), cy + radius * 0.55 * math.sin(a), z - drop - 0.2), 0.35))
    b.add(f"{name}_struts", merge(ls), deck_color, "structure")
    ring_pts = [(cx + radius * 0.72 * math.cos(t), cy + radius * 0.72 * math.sin(t), z + 0.03)
                for t in np.linspace(0, 2 * math.pi, 33)]
    marks = [tube(ring_pts, 0.12, 4)]
    w = radius * 0.22
    for dx in (-w, w):
        marks.append(box(0.3, radius * 0.6, 0.06, (cx + dx, cy, z + 0.03)))
    marks.append(box(2 * w, 0.3, 0.06, (cx, cy, z + 0.03)))
    b.add(f"{name}_mark", merge(marks), mark_color, "sign")


# ----------------------------------------------------------------------------- facade systems

def add_ribbon_facade(b, zone_name, wall_color, glass_color, pier_color, pier_spacing=7.5, pier_width=0.8,
                      sill=1.05, head=0.45, solid_below=6.0):
    """Banded facade: pale spandrel body, one ribbon window per storey per wall, solid piers at
    `pier_spacing` cutting the ribbons into bays; walls shorter than `solid_below` stay solid."""
    z = b.zone(zone_name)
    b.mass(zone_name, wall_color)
    edges = [e for e in z.edges(min_length=1.0, simplify=0) if e.length >= solid_below]
    b.window_bands(zone_name, glass_color, sill=sill, head=head, margin=0.5, edges=edges)
    piers = []
    for e in edges:
        n = max(int(round(e.length / pier_spacing)), 1)
        for k in range(n + 1):
            u = min(max(k * e.length / n - pier_width / 2, 0), e.length - pier_width)
            piers.append(wall_slab(e, u, u + pier_width, z.base, z.top, 0.25))
    b.add(f"piers_{zone_name}", merge(piers), pier_color, "structure")


def add_atrium_front(b, name, edge, u0, u1, z0, z1, glass_color, frame_color, bay=3.0, transoms=4, depth=0.6):
    """Glazed atrium front standing proud of a podium wall: one tall glass plane in a frame with mullions
    every `bay` and `transoms` horizontal bars."""
    b.add(f"{name}_glass", wall_panel(edge, u0, u1, z0, z1, depth + 0.05), glass_color, "glass")
    fr = [wall_slab(edge, u0 - 0.4, u0, z0, z1 + 0.4, depth + 0.1), wall_slab(edge, u1, u1 + 0.4, z0, z1 + 0.4, depth + 0.1),
          wall_slab(edge, u0 - 0.4, u1 + 0.4, z1, z1 + 0.4, depth + 0.1)]
    n = max(int(round((u1 - u0) / bay)), 1)
    for k in range(1, n):
        u = u0 + k * (u1 - u0) / n
        fr.append(wall_slab(edge, u - 0.08, u + 0.08, z0, z1, depth + 0.12))
    for j in range(1, transoms + 1):
        zz = z0 + j * (z1 - z0) / (transoms + 1)
        fr.append(wall_slab(edge, u0, u1, zz - 0.08, zz + 0.08, depth + 0.12))
    b.add(f"{name}_frame", merge(fr), frame_color, "structure")


def add_sign_letters(b, name, edge, u0, u1, z, height, text, color):
    """Bronze letters on a narrow stone fascia above the square-facing screen."""
    pitch = (u1-u0)/len(text)
    centres = [(u0+(i+.5)*pitch, z+height/2) for i in range(len(text))]
    b.add(name+"_fascia", wall_slab(edge,u0-.34,u1+.34,z-.22,z+height+.22,.31), DARK, "wall")
    letters = wall_lettering(edge, text, b.spec["site"]["inscription_outlines"], centres, min(pitch*.83,height), .32)
    return b.add(name,letters,color,"sign")


def add_edge_fins(b, zone_name, height, spacing, fin_depth, fin_width, color, name="crown_fins"):
    """Open crown of vertical fins rising `height` above the roof edge of a zone, tied by a top rail."""
    z = b.zone(zone_name)
    ms = []
    for e in z.edges(min_length=1.0, simplify=0):
        n = max(int(round(e.length / spacing)), 1)
        for k in range(n + 1):
            p = e.point(k * e.length / n, z.top + height / 2, -fin_depth / 2)
            ms.append(translate(rotate_z(box(fin_width, fin_depth, height), e.angle), *p))
        ms.append(beam(e.point(0, z.top + height - 0.15, -fin_depth / 2), e.point(e.length, z.top + height - 0.15, -fin_depth / 2), 0.3))
    return b.add(name, merge(ms), color, "structure")


# ----------------------------------------------------------------------------- building

PODIUM_LEVELS, PODIUM_STOREY = 6, 5.0
TOWER_LEVELS = 45
TOWER_TOP = 181.0
CROWN_TOP = 191.5
TOP = 195.0
TOWER_SIZE = (44.0, 30.0, 3.5)       # length, width, corner chamfer
TOWER_SETBACK = 5.0                  # from the Qingnian Road edge
TOWER_SHIFT = 16.0                   # along that edge from its middle, towards the north
ROAD_BEARING = 146.0                 # outward normal of the Qingnian Road (north-west) face
SQUARE_BEARING = -82.0               # face on Jiefangbei square (south)
MINZU_BEARING = -34.0                # face on Minzu Road (south-east)
PLANT_SIZE, PLANT_CENTER = (20.0, 9.0), (22.0, 8.0)   # cooling plant enclosure on the mall roof


def build_building(spec):
    b = Building(spec)
    b.displays = []
    main = b.zone("main")

    # L1: podium with mall storeys, tower set against the Qingnian Road edge
    pod = b.add_zone("podium", b.footprint, 0.0, PODIUM_LEVELS * PODIUM_STOREY, levels=PODIUM_LEVELS)
    pod.storeys = [Storey(f"L{i + 1}", i * PODIUM_STOREY, (i + 1) * PODIUM_STOREY) for i in range(PODIUM_LEVELS)]
    road = face_edge(main, ROAD_BEARING, min_length=30)
    north = 1.0 if road.direction[1] > 0 else -1.0
    c = road.point(road.length / 2 + north * TOWER_SHIFT, 0.0, -(TOWER_SETBACK + TOWER_SIZE[1] / 2))
    plate = shape_chamfered_rect(TOWER_SIZE[0], TOWER_SIZE[1], TOWER_SIZE[2], road.angle, (c[0], c[1]))
    tw = b.add_zone("tower", plate, pod.top, TOWER_TOP, levels=TOWER_LEVELS)
    h = (TOWER_TOP - pod.top) / TOWER_LEVELS
    tw.storeys = [Storey(f"L{PODIUM_LEVELS + i + 1}", pod.top + i * h, pod.top + (i + 1) * h) for i in range(TOWER_LEVELS)]
    ch = (CROWN_TOP - TOWER_TOP) / 3
    cs = [Storey(f"L{PODIUM_LEVELS + TOWER_LEVELS + i + 1}", TOWER_TOP + i * ch, TOWER_TOP + (i + 1) * ch) for i in range(3)]
    crown = add_stepped_crown(b, "tower", [cs[:2], cs[2:]], (0.86, 0.70))

    # podium
    add_podium_facade(b, "podium", STONE, SHOP_GLASS, PIER, shop_levels=1, pier_spacing=8.4, sill=1.6, head=1.4)
    add_roof_deck(b, "podium", ROOF)
    sq = face_edge(pod, SQUARE_BEARING, min_length=30)
    mz = face_edge(pod, MINZU_BEARING, min_length=15)
    add_atrium_front(b, "atrium_square", sq, sq.length * 0.08, sq.length * 0.46, 0.4, pod.top - 2.0, ATRIUM_GLASS, METAL)
    add_media_screen(b, "screen_square", sq, sq.length * 0.54, sq.length * 0.94, PODIUM_STOREY + 1.5, pod.top - 5.0, DARK, SCREEN, "times")
    add_sign_letters(b, "sign_main", sq, sq.length * 0.56, sq.length * 0.92, pod.top - 4.0, 2.4, "重庆时代广场", SIGN)
    add_entrance_canopy(b, "canopy_main", sq, sq.length * 0.27, 16.0, PODIUM_STOREY + 0.3, 4.5, 0.4, METAL, METAL, rods=5)
    add_revolving_door(b, "door_main", sq, sq.length * 0.27, 0.0, 3.4, 2.9, METAL, SHOP_GLASS)
    add_media_screen(b, "screen_minzu", mz, mz.length * 0.30, mz.length * 0.70, 2 * PODIUM_STOREY + 1.0, pod.top - 5.0, DARK, SCREEN, "river")
    add_entrance_canopy(b, "canopy_tower", road, road.length / 2 + north * TOWER_SHIFT, 10.0, PODIUM_STOREY + 0.3, 3.5, 0.35, METAL, METAL, rods=3)
    plant = b.add_zone("podium_plant", shape_chamfered_rect(PLANT_SIZE[0], PLANT_SIZE[1], 0.5, sq.angle, PLANT_CENTER), pod.top, pod.top + 3.5,
                       levels=1, kind="plant")
    b.mass("podium_plant", DARK, semantic="equipment", name="podium_plant")
    b.mullions("podium_plant", METAL, spacing=1.5, depth=0.15, width=0.2, name="podium_plant_louvres")

    # tower and crown
    add_ribbon_facade(b, "tower", WALL, GLASS, TOWER_PIER, pier_spacing=7.3)
    add_roof_deck(b, "tower", ROOF, inset=0.5, thickness=0.2)
    for nm in crown:
        add_ribbon_facade(b, nm, WALL, GLASS, TOWER_PIER, pier_spacing=7.3)
        add_parapet(b, nm, 0.9, 0.4, WALL)
        add_roof_deck(b, nm, ROOF, inset=0.5, thickness=0.2)
    add_belt_bands(b, ["tower"] + crown, [tw.top + 0.4, b.zone(crown[0]).top + 0.4], 0.8, 0.4, METAL, name="crown_copings")
    add_edge_fins(b, crown[-1], TOP - CROWN_TOP, 3.0, 0.6, 0.25, METAL)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 195.0) < 0.5, "top should be at the tagged 195 m"
    # podium / tower split
    pod, tw = b.zone("podium"), b.zone("tower")
    assert abs(pod.top - 30.0) < 0.1 and len(pod.storeys) == 6
    assert pod.polygon.contains(tw.polygon), "tower plate must sit inside the mapped block"
    assert 1100 < tw.polygon.area < 0.25 * pod.polygon.area
    assert len(pod.storeys) + len(tw.storeys) + len(b.zone("crown1").storeys) + len(b.zone("crown2").storeys) == 54
    # the tower stands on the Qingnian Road (north-west) half of the block
    c = tw.polygon.centroid
    assert c.x < 0 and c.y > 0
    # crown steps in
    assert tw.polygon.area > b.zone("crown1").polygon.area > b.zone("crown2").polygon.area
    assert "door_main_spin" in b.joints
