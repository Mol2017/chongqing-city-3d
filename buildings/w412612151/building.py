"""The Westin Chongqing Liberation Square (Forebase Financial Plaza): 54 storeys, helipad at 245.3 m.

The mapped plot is split into a five-storey podium and a rounded glass slab tower. The tower's
position and plan are inferred (not mapped): see facts.json.
"""
import math

import numpy as np

from cityagent.sdk import *

BODY = hex_color("#2e4860")
GLASS = hex_color("#54809f")
LOBBY_GLASS = hex_color("#7fa6bf")
FIN = hex_color("#cfd4d8")
DARK = hex_color("#3b4046")
STONE = hex_color("#aaa69c")
PIER = hex_color("#8f8b82")
SHOP_GLASS = hex_color("#38566b")
ROOF = hex_color("#6f7478")
PAD = hex_color("#5d6266")
PAD_MARK = hex_color("#e8d24a")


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


# ----------------------------------------------------------------------------- curved-plan facade

def shape_rounded_slab(half_length, half_width, facets, center=(0.0, 0.0), angle_deg=0.0, power=4.0):
    """Slab plan with rounded ends (superellipse) cut into `facets` equal-length facets, so that a facet
    is one curtain-wall bay. Returns xy points, counter-clockwise."""
    fine = ring(half_length, half_width, 4 * facets, center=center, rotation=math.radians(angle_deg), power=power)
    return resample_ring(Polygon(fine), facets)


def add_faceted_curtain_wall(b, zone_name, body_color, glass_color, fin_color, fin_depth=0.4, fin_width=0.25,
                             sill=1.0, head=0.25, storeys=None, fin_every=1):
    """Curtain wall for a curved (many-sided) plan: spandrel body, a vision ribbon on every facet of every
    storey, and one fin on every `fin_every`-th facet joint pointing along the corner bisector."""
    z = b.zone(zone_name)
    edges = z.edges(min_length=0.5, simplify=0)
    b.mass(zone_name, body_color, semantic="glass")
    b.window_bands(zone_name, glass_color, sill=sill, head=head, margin=0.0, storeys=storeys, edges=edges)
    fins = []
    for k, e in enumerate(edges):
        if k % fin_every:
            continue
        prev = edges[k - 1]
        n = prev.normal + e.normal
        n = n / np.linalg.norm(n)
        ang = math.degrees(math.atan2(n[1], n[0]))
        m = rotate_z(box(fin_depth, fin_width, z.height), ang)
        p = e.origin + n * fin_depth / 2
        fins.append(translate(m, p[0], p[1], z.base + z.height / 2))
    b.add(f"fins_{zone_name}", merge(fins), fin_color, "structure")
    return edges


def add_louvre_belt(b, zone_name, storey, louvre_color, trim_color, proud=0.12, name=None):
    """Mechanical / refuge floor: a dark louvre band over one storey with a metal trim above and below."""
    z = b.zone(zone_name)
    band = z.polygon.buffer(proud, join_style=1)
    trim = z.polygon.buffer(proud + 0.25, join_style=1)
    name = name or f"belt_{storey.name}"
    b.add(name, extrude(band, storey.height - 0.6, storey.z0 + 0.3), louvre_color, "equipment")
    b.add(f"{name}_trim", merge(extrude(trim, 0.3, storey.z0), extrude(trim, 0.3, storey.z1 - 0.3)), trim_color, "ornament")


def add_tall_glass_band(b, zone_name, storeys, glass_color, trim_color, proud=0.15, name="sky_lobby"):
    """Double-height clear glazing (sky lobby) spanning the given storeys, with a trim line at its head."""
    z = b.zone(zone_name)
    z0, z1 = storeys[0].z0 + 0.3, storeys[-1].z1 - 0.3
    ms = [wall_panel(e, 0.0, e.length, z0, z1, proud) for e in z.edges(min_length=0.5, simplify=0)]
    b.add(f"{name}_glass", merge(ms), glass_color, "glass")
    b.add(f"{name}_trim", extrude(z.polygon.buffer(proud + 0.2, join_style=1), 0.3, z1), trim_color, "ornament")


def add_crown_fins(b, zone_name, height, every, fin_depth, fin_width, color, ring_beams=2, name="crown_fins"):
    """Open crown: the facade fins carried `height` above the roof on every `every`-th facet joint, tied by
    `ring_beams` horizontal rings."""
    z = b.zone(zone_name)
    edges = z.edges(min_length=0.5, simplify=0)
    ms, pts = [], []
    for k, e in enumerate(edges):
        pts.append((e.origin[0], e.origin[1]))
        if k % every:
            continue
        prev = edges[k - 1]
        n = prev.normal + e.normal
        n = n / np.linalg.norm(n)
        m = rotate_z(box(fin_depth, fin_width, height), math.degrees(math.atan2(n[1], n[0])))
        p = e.origin + n * (fin_depth / 2 - 0.1)
        ms.append(translate(m, p[0], p[1], z.top + height / 2))
    for j in range(1, ring_beams + 1):
        zz = z.top + height * j / ring_beams - 0.15
        for p, q in zip(pts, pts[1:] + pts[:1]):
            ms.append(beam((p[0], p[1], zz), (q[0], q[1], zz), 0.3))
    return b.add(name, merge(ms), color, "structure")


def add_porte_cochere(b, name, edge, u_center, width, depth, z, column_color, roof_color, columns=4):
    """Drop-off canopy: flat roof `depth` out from a wall at height z, carried on `columns` round columns
    along its outer edge."""
    u0, u1 = u_center - width / 2, u_center + width / 2
    b.add(name, wall_slab(edge, u0, u1, z, z + 0.5, depth), roof_color, "roof")
    cols = []
    for k in range(columns):
        p = edge.point(u0 + 0.6 + k * (width - 1.2) / (columns - 1), 0.0, depth - 0.6)
        cols.append(cylinder(0.3, z, 12, (p[0], p[1], 0.0)))
    b.add(f"{name}_columns", merge(cols), column_color, "column")


# ----------------------------------------------------------------------------- building

PODIUM_LEVELS = 5
TOWER_HALF = (28.0, 17.0)          # half length / half width of the tower slab
TOWER_CENTER = (23.2, -13.9)       # inferred: 5 m back from the Xinhua Road (south-east) edge
TOWER_FACETS = 56
MECH_LEVEL = 33                    # between office floors and the hotel (floors 34-55)
SKY_LOBBY = (50, 51)
CROWN_HEIGHT = 8.5
HELIPAD_Z = 245.3
STREET_BEARING = -35.0             # outward normal of the Xinhua Road face


def build_building(spec):
    b = Building(spec)
    st = b.zone("main").storeys
    street = face_edge(b.zone("main"), STREET_BEARING, min_length=20)

    # L1
    add_setback_tier(b, "podium", b.footprint, st[:PODIUM_LEVELS])
    plate = shape_rounded_slab(TOWER_HALF[0], TOWER_HALF[1], TOWER_FACETS, TOWER_CENTER, street.angle)
    add_setback_tier(b, "tower", plate, st[PODIUM_LEVELS:])
    tw = b.zone("tower")
    core = ring(8.0, 5.5, 16, center=TOWER_CENTER, rotation=math.radians(street.angle), power=6)
    b.add_zone("core_top", core, tw.top, HELIPAD_Z - 2.3, levels=2, kind="plant")

    # podium
    add_podium_facade(b, "podium", STONE, SHOP_GLASS, PIER, shop_levels=1, pier_spacing=8.4)
    add_roof_deck(b, "podium", ROOF)
    u_mid = street.length * 0.45
    add_porte_cochere(b, "canopy_main", street, u_mid, 22.0, 7.5, st[0].z1 + 0.4, FIN, FIN, columns=4)
    add_revolving_door(b, "door_main", street, u_mid, 0.0, 3.4, 2.9, FIN, SHOP_GLASS)

    # tower
    office = [s for i, s in enumerate(st, 1) if PODIUM_LEVELS < i and i != MECH_LEVEL and i not in SKY_LOBBY]
    add_faceted_curtain_wall(b, "tower", BODY, GLASS, FIN, storeys=office, fin_every=1)
    add_louvre_belt(b, "tower", st[MECH_LEVEL - 1], DARK, FIN, name="belt_mech")
    add_tall_glass_band(b, "tower", [st[i - 1] for i in SKY_LOBBY], LOBBY_GLASS, FIN)

    # roof, crown, helipad
    add_roof_deck(b, "tower", ROOF, inset=0.6, thickness=0.2)
    add_crown_fins(b, "tower", CROWN_HEIGHT, 1, 0.5, 0.25, FIN, ring_beams=2)
    b.mass("core_top", DARK, semantic="equipment", name="core_top")
    b.mullions("core_top", FIN, spacing=1.5, depth=0.15, width=0.2, name="core_top_louvres",
               edges=b.zone("core_top").edges(min_length=0.5, simplify=0))
    add_helipad(b, TOWER_CENTER, HELIPAD_Z, 11.0, PAD, PAD_MARK, legs=8, drop=2.3)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 245.3) < 0.5, "helipad should top out at 245.3 m"
    assert abs(b.zone("tower").top - 233.5) < 0.1
    assert len(b.zone("podium").storeys) + len(b.zone("tower").storeys) == 54
    # podium / tower split: tower plate inside the plot and under a third of it
    assert b.zone("podium").polygon.contains(b.zone("tower").polygon)
    assert 1500 < b.zone("tower").polygon.area < 0.33 * b.zone("podium").polygon.area
    # sky lobby band sits on floors 50-51, above 200 m
    g = b.parts["sky_lobby_glass"].mesh.bounds
    assert g[0][2] > 200 and (g[1][2] - g[0][2]) > 7.5
    # helipad is the highest thing and sits over the tower
    hp = b.parts["helipad"].mesh.bounds
    assert abs(hp[1][2] - 245.3) < 0.1 and b.zone("tower").polygon.contains(Polygon(
        [(hp[0][0], hp[0][1]), (hp[1][0], hp[0][1]), (hp[1][0], hp[1][1]), (hp[0][0], hp[1][1])]).centroid)
    assert "door_main_spin" in b.joints
