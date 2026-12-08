"""Chongqing World Financial Center (WFC): 72 storeys, 311 m roof line, 338.9 m to the spire tip.

The mapped polygon is the tower plate only. The shaft keeps that plate with chamfered corners,
two shallow tiers narrow the top, a faceted glass crown and a mast finish it.
"""
import math

import numpy as np

from cityagent.sdk import *

BODY = hex_color("#2c4763")        # spandrel glass
GLASS = hex_color("#4d7396")       # vision glass
CROWN_GLASS = hex_color("#6c93b3")
FIN = hex_color("#c3cad0")
RAIL = hex_color("#d5dadd")
GRANITE = hex_color("#8f9498")
LOBBY_GLASS = hex_color("#35556f")
CANOPY = hex_color("#d9dde0")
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


# ----------------------------------------------------------------------------- building

SHAFT_LEVELS = 63
TIER1_LEVELS = 5
BELT_EVERY = 9
BASE_LEVELS = 4
CROWN_TOP = 327.0
ENTRANCE_BEARING = 135.0     # north-west: the long face the mapped podium leaves free
TIP = 338.9


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), length, width, ang = oriented_box(b.footprint)
    st = main.storeys

    # L1: shaft + two tiers, each keeping the storey lines of the spec
    add_setback_tier(b, "shaft", shape_chamfered_rect(length, width, 4.0, ang, (cx, cy)), st[:SHAFT_LEVELS])
    add_setback_tier(b, "tier1", shape_chamfered_rect(length - 2.6, width - 2.6, 7.0, ang, (cx, cy)),
                     st[SHAFT_LEVELS:SHAFT_LEVELS + TIER1_LEVELS])
    add_setback_tier(b, "tier2", shape_chamfered_rect(length - 5.2, width - 5.2, 10.0, ang, (cx, cy)),
                     st[SHAFT_LEVELS + TIER1_LEVELS:])

    # L3
    base_top = st[BASE_LEVELS - 1].z1
    add_curtain_wall(b, "shaft", BODY, GLASS, FIN, fin_spacing=3.1, storeys=st[BASE_LEVELS:SHAFT_LEVELS],
                     fins_from=base_top)
    add_curtain_wall(b, "tier1", BODY, GLASS, FIN, fin_spacing=3.1)
    add_curtain_wall(b, "tier2", BODY, GLASS, FIN, fin_spacing=3.1)
    for zn in ("shaft", "tier1", "tier2"):
        add_corner_rails(b, zn, 0.45, 0.4, RAIL, z0=base_top if zn == "shaft" else None)
    lines = [st[i - 1].z1 for i in range(BELT_EVERY, len(st) + 1, BELT_EVERY)]
    add_belt_bands(b, ["shaft", "tier1", "tier2"], lines, 1.3, 0.4, FIN)
    add_pier_base(b, "shaft", st[:BASE_LEVELS], 7.7, 1.1, 0.5, 1.6, GRANITE, LOBBY_GLASS)

    # L4: crown and spire
    t2 = b.zone("tier2")
    add_roof_plant(b, "tier2", 1.2, 1.2, DARK, "crown_plinth")
    ring0 = shape_chamfered_rect(length - 7.6, width - 7.6, 9.2, ang, (cx, cy))
    add_faceted_crown(b, ring0, t2.top + 1.2, CROWN_TOP, 0.38, CROWN_GLASS, RAIL, ring_beams=3, rib=0.45)
    add_spire(b, (cx, cy), CROWN_TOP, TIP - CROWN_TOP, 1.7, 0.22, 3, SPIRE, BEACON)

    # L4: street entrance on the face that the mapped podium leaves free (north-west)
    nw = face_edge(b.zone("shaft"), ENTRANCE_BEARING)
    add_entrance_canopy(b, "canopy_main", nw, nw.length / 2, 16.0, 5.2, 4.5, 0.35, CANOPY, FIN, rods=5)
    add_revolving_door(b, "door_main", nw, nw.length / 2, 0.0, 3.2, 2.8, FIN, LOBBY_GLASS)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 338.9) < 0.6, "spire tip should be at 338.9 m"
    assert abs(b.zone("tier2").top - 311.0) < 0.1
    # storey lines are continuous across the setbacks
    n = sum(len(b.zone(z).storeys) for z in ("shaft", "tier1", "tier2"))
    assert n == 72
    # the top narrows: each tier is smaller in plan than the one below, the crown smaller again
    a = [b.zone(z).polygon.area for z in ("shaft", "tier1", "tier2")]
    assert a[0] > a[1] > a[2]
    cw = b.parts["crown_glass"].mesh.bounds
    assert (cw[1][0] - cw[0][0]) < (b.parts["mass_tier2"].mesh.bounds[1][0] - b.parts["mass_tier2"].mesh.bounds[0][0])
    # eight belts -> eight segments (the last belt is the roof line)
    assert len(b.parts["belt_bands"].mesh.split(only_watertight=False)) == 8
    # slender: height to width about 6.7
    assert 6.0 < 311.0 / max(hi[0] - lo[0], hi[1] - lo[1]) * 1.25 < 9.5
    assert b.joints["door_main_spin"].kind == "continuous"
