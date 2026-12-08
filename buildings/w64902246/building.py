"""World Trade Centre Chongqing (WTCC): 60 storeys, 262 m crown, 283.1 m to the spire tip.

The mapped block is split into a six-storey retail podium and the tower, whose plate (a triangle
with cut corners) is the second mapped outline inside the block.
"""
import math

import numpy as np

from cityagent.sdk import *

BODY = hex_color("#2b4f63")
GLASS = hex_color("#4f839c")
CROWN_GLASS = hex_color("#6a9bb2")
METAL = hex_color("#c9cfd2")
STONE = hex_color("#bdb6a8")
PIER = hex_color("#a39c8e")
SHOP_GLASS = hex_color("#3a5a6c")
SCREEN = hex_color("#18222e")
ROOF = hex_color("#6f7478")
SPIRE = hex_color("#d8dcdf")
BEACON = hex_color("#c8372d")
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


def add_media_screen(b, name, edge, u0, u1, z0, z1, frame_color, screen_color, depth=0.5, border=0.4):
    """Large LED media wall hung on a facade: framed box with a dark screen face."""
    b.add(f"{name}_frame", wall_slab(edge, u0, u1, z0, z1, depth), frame_color, "structure")
    b.add(name, wall_panel(edge, u0 + border, u1 - border, z0 + border, z1 - border, depth + 0.04), screen_color, "sign")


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


# ----------------------------------------------------------------------------- building

# Tower plate: OSM way 1430534886, in this building's frame (metres).
TOWER_PLATE = [(-1.84, 13.75), (30.06, -1.88), (30.88, -17.19), (1.63, -35.37), (-11.99, -26.69), (-11.98, 8.83)]
PODIUM_LEVELS = 6
TOWER_TOP_LEVEL = 54
CROWN_SCALES = (0.84, 0.66, 0.48)
BELT_EVERY = 12
SPIRE_TIP = 283.1
SERVICE_YARD = [(-30.0, -8.0), (-18.0, -8.0), (-18.0, 26.0), (-27.0, 26.0)]   # plant enclosure on the podium roof, west of the tower
STREET_BEARING = 62.0        # the face of the block on Zourong Road (north-east)


def build_building(spec):
    b = Building(spec)
    st = b.zone("main").storeys

    # L1
    add_setback_tier(b, "podium", b.footprint, st[:PODIUM_LEVELS])
    add_setback_tier(b, "tower", TOWER_PLATE, st[PODIUM_LEVELS:TOWER_TOP_LEVEL])
    groups = [st[TOWER_TOP_LEVEL + 2 * k:TOWER_TOP_LEVEL + 2 * k + 2] for k in range(3)]
    crown = add_stepped_crown(b, "tower", groups, CROWN_SCALES)
    b.add_zone("podium_plant", SERVICE_YARD, st[PODIUM_LEVELS - 1].z1, st[PODIUM_LEVELS - 1].z1 + 3.0, levels=1,
               kind="plant")

    # podium
    pod = b.zone("podium")
    add_podium_facade(b, "podium", STONE, SHOP_GLASS, PIER, shop_levels=1, pier_spacing=8.5)
    add_roof_deck(b, "podium", ROOF)
    front = face_edge(pod, STREET_BEARING, min_length=20)
    add_media_screen(b, "screen_main", front, front.length * 0.56, front.length * 0.92, st[1].z1 + 0.5,
                     st[4].z1 + 1.0, DARK, SCREEN)
    add_entrance_canopy(b, "canopy_main", front, front.length * 0.30, 18.0, st[0].z1 + 0.2, 5.0, 0.4, METAL, METAL, rods=6)
    add_revolving_door(b, "door_main", front, front.length * 0.30, 0.0, 3.4, 2.9, METAL, SHOP_GLASS)

    # tower
    tw = b.zone("tower")
    add_curtain_wall(b, "tower", BODY, GLASS, METAL, fin_spacing=2.9, fin_depth=0.4, fin_width=0.3)
    add_corner_pylons(b, "tower", 20.0, 0.8, METAL, GLASS, rise=6.0)
    lines = [st[i - 1].z1 for i in range(PODIUM_LEVELS + BELT_EVERY, TOWER_TOP_LEVEL + 1, BELT_EVERY)]
    add_belt_bands(b, ["tower"], lines, 1.2, 0.45, METAL)

    # crown and spire
    for nm in crown:
        add_curtain_wall(b, nm, BODY, CROWN_GLASS, METAL, fin_spacing=2.9, fin_depth=0.4, fin_width=0.3)
        add_parapet(b, nm, 1.0, 0.5, METAL)
        add_roof_deck(b, nm, ROOF, inset=0.5, thickness=0.2)
    add_roof_deck(b, "tower", ROOF, inset=0.5, thickness=0.2)
    b.mass("podium_plant", DARK, semantic="equipment", name="podium_plant")
    b.mullions("podium_plant", METAL, spacing=1.2, depth=0.15, width=0.2, name="podium_plant_louvres")
    add_belt_bands(b, ["tower"] + crown, [tw.top + 0.5] + [b.zone(n).top + 0.5 for n in crown[:-1]], 1.0, 0.5,
                   METAL, name="crown_copings")
    top = b.zone(crown[-1])
    c = top.polygon.centroid
    b.add("spire_base", cylinder(3.2, 2.2, 12, (c.x, c.y, top.top)), METAL, "structure")
    add_spire(b, (c.x, c.y), top.top + 2.0, SPIRE_TIP - top.top - 2.0, 1.5, 0.2, 3, SPIRE, BEACON)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 283.1) < 0.7, "spire tip should be at 283.1 m"
    assert abs(b.zone("crown3").top - 262.0) < 0.1, "crown top should be at 262 m"
    assert sum(len(b.zone(z).storeys) for z in ("podium", "tower", "crown1", "crown2", "crown3")) == 60
    # podium / tower split: the tower plate is well under a third of the block
    assert b.zone("tower").polygon.area < 0.33 * b.zone("podium").polygon.area
    assert b.zone("podium").polygon.buffer(1.0).contains(b.zone("tower").polygon)
    # the tower plate is a cut-corner triangle: three long and three short faces
    L = sorted(e.length for e in b.zone("tower").edges(min_length=1.0, simplify=0))
    assert len(L) == 6 and L[2] < 20 < L[3]
    # crown steps in
    a = [b.zone(z).polygon.area for z in ("tower", "crown1", "crown2", "crown3")]
    assert a[0] > a[1] > a[2] > a[3]
    assert "door_main_spin" in b.joints
