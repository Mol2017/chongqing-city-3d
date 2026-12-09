"""People's Liberation Monument (解放碑), Chongqing: octagonal clock tower, 27.5 m.

The mapped polygon is the foot of the stepped platform; the massing is refined in code into
platform / pedestal / shaft / clock stage / lantern.
"""
import math

import numpy as np

from cityagent.sdk import *

RENDER = hex_color("#e9e0c8")
PANEL = hex_color("#e5d9c3")
TILE = hex_color("#d3b8a4")
STONE = hex_color("#b7ae9a")
BLUESTONE = hex_color("#7d888b")
PAVING = hex_color("#9aa1a0")
TABLET = hex_color("#4a4640")
GOLD = hex_color("#9c7640")
DIAL = hex_color("#f3efe2")
METAL = hex_color("#23262b")
LATTICE = hex_color("#39424a")
RELIEF = hex_color("#cbbd9c")
RELIEF_FIG = hex_color("#b3a27c")
CAP = hex_color("#98a093")
PLANT = hex_color("#4f7f3a")
FLOWER = hex_color("#b8352c")
DOOR = hex_color("#6b4a2b")
LAMP = hex_color("#f2e9b8")

GRID_DEG = 54.0          # direction of Minzu Road seen from the monument (from the street map)
FRONT_DEG = GRID_DEG      # front faces north-east along Minzu Road


# ----------------------------------------------------------------------------- shapes

def shape_ngon(sides, across_flats, face_deg=0.0, center=(0.0, 0.0)):
    """Regular polygon (list of xy) with `sides` faces, `across_flats` wide, one face looking at `face_deg`."""
    r = across_flats / 2.0 / math.cos(math.pi / sides)
    out = []
    for k in range(sides):
        a = math.radians(face_deg) + math.pi / sides + k * 2 * math.pi / sides
        out.append((center[0] + r * math.cos(a), center[1] + r * math.sin(a)))
    return out


def shape_annular_sector(r_in, r_out, deg0, deg1, height, z=0.0, steps=8):
    """Curved block: the part of a ring between two radii and two bearings (degrees, from +x)."""
    a = np.radians(np.linspace(deg0, deg1, steps + 1))
    outer = [(r_out * math.cos(t), r_out * math.sin(t)) for t in a]
    inner = [(r_in * math.cos(t), r_in * math.sin(t)) for t in a[::-1]]
    return extrude(outer + inner, height, z)


def shape_helmet_cap(sides, across_flats, height, z=0.0, face_deg=0.0, bulge=0.35, levels=6):
    """Helmet roof (盔顶): polygonal dome whose profile bulges out before closing to a point."""
    secs = []
    for i in range(levels + 1):
        t = i / levels
        s = (1 - t) ** (1 - bulge) * (1 + bulge * math.sin(math.pi * t) * 0.35)
        s = max(s, 0.04)
        secs.append((shape_ngon(sides, across_flats * s, face_deg), z + height * t))
    return loft(secs)


def face_edge(zone, bearing_deg):
    """The wall of a zone whose outward normal is closest to `bearing_deg` (degrees from +x)."""
    n = np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
    return max(zone.edges(min_length=0.3, simplify=0), key=lambda e: float(e.normal @ n))


# ----------------------------------------------------------------------------- elements

def add_stepped_base(b, zone_name, steps, tread, color, top_color=None, name="base_steps"):
    """Concentric flight of `steps` risers climbing from the zone outline to the zone top;
    every riser steps in by `tread`. The top landing is a separate floor part."""
    z = b.zone(zone_name)
    rise = z.height / steps
    ms = [extrude(z.inset(k * tread), rise, z.base + k * rise) for k in range(steps)]
    b.add(name, merge(ms), color, "ground")
    if top_color is not None:
        b.add(name + "_landing", extrude(z.inset((steps - 1) * tread + 0.25), 0.04, z.top), top_color, "floor")
    return z.inset((steps - 1) * tread)


def add_planter_ring(b, count, r_in, r_out, z0, height, sweep_deg, start_deg, wall_color, plant_color,
                     flower_color=None, name="planters"):
    """`count` curved planting beds on a circle: stone kerb block with soil/planting on top."""
    kerbs, beds = [], []
    blossoms = [[], [], []]
    foliage, stems, pots = [], [], []
    rng = np.random.default_rng(1949)
    clump = sphere(1, subdivisions=0)
    for k in range(count):
        mid = start_deg + k * 360.0 / count
        a0, a1 = mid - sweep_deg / 2, mid + sweep_deg / 2
        kerbs.append(shape_annular_sector(r_in, r_out, a0, a1, height, z0))
        beds.append(shape_annular_sector(r_in + .12, r_out - .12, a0+.7, a1-.7, .14, z0+height))
        for row, r in enumerate(np.linspace(r_in+.36, r_out-.36, 4)):
            for j, a in enumerate(np.linspace(a0+2,a1-2,13)):
                ang = math.radians(a+rng.uniform(-.45,.45))
                radius = r+rng.uniform(-.095,.095)
                pos = [radius*math.cos(ang),radius*math.sin(ang)]
                crown = scale(clump, .29, .29, rng.uniform(.11,.20))
                shade = 2 if row==0 or (row==1 and j>7) else int(rng.integers(2))
                blossoms[shade].append(translate(crown,*pos,z0+height+.18+rng.uniform(0,.045)))
        if k%2==0:
            angle=math.radians(mid)
            x,y=(r_in-2.1)*np.array([math.cos(angle),math.sin(angle)])
            pots.append(revolve([(.38,0),(.54,.55),(.58,.66),(.47,.70)],12,(x,y,1.62)))
            stems.append(cylinder(.08,1.5,8,(x,y,2.21)))
            for dx,dy,h,r in [(0,0,.48,.68),(.27,-.13,1.02,.42),(-.08,.04,1.48,.33)]:
                foliage.append(translate(scale(sphere(1,subdivisions=1),r,r*.88,r*.77),x+dx,y+dy,2.38+h))
    b.add(name,merge(kerbs),wall_color,"ground")
    b.add(name+"_planting",merge(beds),plant_color,"ornament")
    for i,col in enumerate((flower_color,hex_color("#d1564e"),hex_color("#d7aa40"))):
        b.add(name+("_flowers" if i==0 else "_flowers_"+str(i)),merge(blossoms[i]),col,"ornament")
    b.add(name+"_urns",merge(pots),hex_color("#a08f79"),"ornament")
    b.add(name+"_stems",merge(stems),hex_color("#75664b"),"ornament")
    b.add(name+"_topiary",merge(foliage),hex_color("#456342"),"ornament")


def add_corner_ribs(b, zone_name, width, proud, color, z0=None, z1=None, name=None):
    """Pilaster strip wrapped round every corner of a polygonal zone (tile-faced corner ribs)."""
    z = b.zone(zone_name)
    z0 = z.base if z0 is None else z0
    z1 = z.top if z1 is None else z1
    ms = []
    for e in z.edges(min_length=0.3, simplify=0):
        ms.append(wall_slab(e, 0.0, width, z0, z1, proud))
        ms.append(wall_slab(e, e.length - width, e.length, z0, z1, proud))
    return b.add(name or f"{zone_name}_ribs", merge(ms), color, "structure")


def add_face_panels(b, zone_name, margin, z0, z1, color, name, bearings=None, proud=0.03, semantic="wall"):
    """One flat inset-looking panel per face of a zone, `margin` in from the corners."""
    z = b.zone(zone_name)
    edges = z.edges(min_length=0.3, simplify=0) if bearings is None else [face_edge(z, a) for a in bearings]
    ms = [wall_panel(e, margin, e.length - margin, z0, z1, proud) for e in edges]
    return b.add(name, merge(ms), color, semantic)


def add_relief_panels(b, zone_name, bearings, z0, z1, margin, figures, ground_color, figure_color,
                      name="relief_panels"):
    """Sculpted relief on each listed face: a sunk ground with `figures` standing figure blocks
    (body and head) in low relief."""
    z = b.zone(zone_name)
    grounds, figs = [], []
    for a in bearings:
        e = face_edge(z, a)
        w = e.length - 2 * margin
        grounds.append(wall_panel(e, margin, e.length - margin, z0, z1, 0.03))
        fw = w / (figures * 1.6)
        for k in range(figures):
            uc = margin + (k + 0.5) * w / figures
            h = (z1 - z0) * (0.62 + 0.08 * ((k * 2) % 3))
            figs.append(wall_slab(e, uc - fw / 2, uc + fw / 2, z0 + 0.05, z0 + 0.05 + h * 0.8, 0.07))
            figs.append(wall_slab(e, uc - fw / 4, uc + fw / 4, z0 + 0.05 + h * 0.8, z0 + 0.05 + h, 0.07))
    b.add(name, merge(grounds), ground_color, "ornament")
    b.add(name + "_figures", merge(figs), figure_color, "ornament")


def add_string_course(b, zone_name, z, height, proud, color, name):
    """Moulding band running round a zone at height z."""
    zn = b.zone(zone_name)
    return b.add(name, extrude(zn.polygon.buffer(proud, join_style=2), height, z), color, "ornament")


def add_inscription_column(b, zone_name, bearing_deg, text, z0, z1, glyph_width, color):
    """Raised, individually outlined characters, readable in the viewer and the exported model."""
    e = face_edge(b.zone(zone_name), bearing_deg)
    pitch = (z1-z0)/len(text)
    centres = [(e.length/2, z1-(i+.5)*pitch) for i in range(len(text))]
    relief = wall_lettering(e, text, b.spec["site"]["inscription_outlines"], centres, glyph_width, .043)
    b.add("inscription", relief, color, "sign")


def add_floodlights(b, count, radius, z0, start_deg, color, lens_color, size=0.45, name="floodlights"):
    """Ring of `count` ground floodlights aimed at the centre: tilted box on a short post."""
    bodies, lenses = [], []
    for k in range(count):
        a = start_deg + k * 360.0 / count
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        p = (radius * ca, radius * sa)
        bodies.append(cylinder(size * 0.18, size * 0.9, 6, (p[0], p[1], z0)))
        head = rotate(box(size, size * 0.8, size * 0.7), -35, (0, 1, 0))
        bodies.append(translate(rotate_z(head, a + 180), p[0], p[1], z0 + size * 1.1))
        lens = rotate(box(0.03, size * 0.66, size * 0.56, (size / 2 + 0.015, 0, 0)), -35, (0, 1, 0))
        lenses.append(translate(rotate_z(lens, a + 180), p[0], p[1], z0 + size * 1.1))
    b.facade_lamps = [[*np.mean(m.bounds,axis=0),12.] for m in lenses]
    b.add(name, merge(bodies), color, "equipment")
    b.add(name + "_lens", merge(lenses), lens_color, "equipment")


def add_lattice_windows(b, zone_name, bearings, storeys, width, height, sill, glass_color, bar_color,
                        bars_x=2, bars_z=3, name="shaft_windows"):
    """Small concrete-lattice windows (花窗): one per storey on each listed face."""
    z = b.zone(zone_name)
    glass, bars = [], []
    for a in bearings:
        e = face_edge(z, a)
        u0, u1 = e.length / 2 - width / 2, e.length / 2 + width / 2
        for s in storeys:
            z0 = s.z0 + sill
            if z0 + height > s.z1 - 0.2:
                continue
            glass.append(wall_panel(e, u0, u1, z0, z0 + height, 0.04))
            bars.append(wall_slab(e, u0 - 0.08, u1 + 0.08, z0 - 0.08, z0, 0.08))
            bars.append(wall_slab(e, u0 - 0.08, u1 + 0.08, z0 + height, z0 + height + 0.08, 0.08))
            for i in range(1, bars_x + 1):
                u = u0 + i * width / (bars_x + 1)
                bars.append(wall_slab(e, u - 0.025, u + 0.025, z0, z0 + height, 0.06))
            for j in range(1, bars_z + 1):
                zz = z0 + j * height / (bars_z + 1)
                bars.append(wall_slab(e, u0, u1, zz - 0.025, zz + 0.025, 0.06))
    b.add(name, merge(glass), glass_color, "window")
    b.add(name + "_lattice", merge(bars), bar_color, "structure")


def add_clock_face(b, tag, edge, z_center, diameter, dial_color, rim_color, hand_color,
                   hour=10.0, minute=9.0, depth=0.10, joints=True):
    """Round clock on a wall: dial, raised rim, 12 hour markers, hour and minute hands.
    The hands are separate parts on continuous joints about the wall normal (clockwise positive)."""
    r = diameter / 2.0
    u = edge.length / 2.0

    def put(mesh):
        return place_on_wall(mesh, edge, u, z_center)

    def disc(radius, y0, y1, sections=32):
        m = rotate(cylinder(radius, y1 - y0, sections), 90, (1, 0, 0))    # axis z -> -y
        return translate(m, 0, -y0, 0)

    dial = disc(r, 0.0, depth)
    rim = difference(disc(r * 1.10, 0.0, depth + 0.05), disc(r * 0.96, -0.1, depth + 0.2))
    marks = []
    for k in range(12):
        long_mark = k % 3 == 0
        m = box(r * (0.07 if long_mark else 0.04), 0.03, r * (0.20 if long_mark else 0.12),
                (0, -depth - 0.015, r * (0.78 if long_mark else 0.82)))
        marks.append(rotate(m, k * 30.0, (0, 1, 0)))
    b.add(f"clock_dial_{tag}", put(dial), dial_color, "ornament")
    b.add(f"clock_rim_{tag}", put(rim), rim_color, "ornament")
    b.add(f"clock_marks_{tag}", put(merge(marks)), hand_color, "ornament")

    def hand(length, width, clock_deg, y):
        m = box(width, 0.03, length * 1.15, (0, y, length * 1.15 / 2 - length * 0.15))
        return rotate(m, clock_deg, (0, 1, 0))

    h_ang = (hour % 12 + minute / 60.0) * 30.0
    m_ang = minute * 6.0
    hub = disc(r * 0.07, depth, depth + 0.09, 12)
    origin = edge.point(u, z_center, depth)
    axis = (-edge.normal[0], -edge.normal[1], 0.0)
    b.add(f"clock_hand_hour_{tag}", put(merge(hand(r * 0.50, r * 0.09, h_ang, -depth - 0.045), hub)), hand_color, "ornament")
    b.add(f"clock_hand_minute_{tag}", put(hand(r * 0.78, r * 0.06, m_ang, -depth - 0.08)), hand_color, "ornament")
    if joints:
        b.joint(f"clock_hour_{tag}", "continuous", f"clock_hand_hour_{tag}", origin, axis)
        b.joint(f"clock_minute_{tag}", "continuous", f"clock_hand_minute_{tag}", origin, axis)


def add_balcony_ring(b, zone_name, overhang, slab, rail_height, posts_per_side, color, rail_color,
                     corbels_per_side=3, name="deck"):
    """Projecting lookout round the top of a zone: corbelled slab, posts and two rails."""
    z = b.zone(zone_name)
    outer = z.polygon.buffer(overhang, join_style=2)
    b.add(f"{name}_slab", extrude(outer, slab, z.top - slab), color, "floor")
    corbels = []
    for e in z.edges(min_length=0.3, simplify=0):
        for k in range(corbels_per_side):
            uu = (k + 0.5) * e.length / corbels_per_side
            corbels.append(wall_slab(e, uu - 0.12, uu + 0.12, z.top - slab - 0.35, z.top - slab, overhang * 0.8))
    b.add(f"{name}_corbels", merge(corbels), color, "ornament")
    rail_zone = Zone("rail", outer.buffer(-0.12, join_style=2), z.top, z.top + rail_height)
    posts, rails = [], []
    for e in rail_zone.edges(min_length=0.3, simplify=0):
        for k in range(posts_per_side + 1):
            p = e.point(k * e.length / posts_per_side, z.top + rail_height / 2)
            posts.append(box(0.09, 0.09, rail_height, p))
        for zz in (z.top + rail_height - 0.05, z.top + rail_height * 0.5):
            rails.append(beam(e.point(0, zz), e.point(e.length, zz), 0.07, 0.07))
    b.add(f"{name}_railing", merge(posts + rails), rail_color, "structure")


def add_lantern(b, zone_name, columns_radius, column_width, cap_across, cap_height, wall_color, opening_color,
                cap_color, face_deg=0.0, name="lantern"):
    """Top pavilion: polygonal core with dark openings, a column outside every corner, eaves slab
    and a helmet cap of `cap_height`."""
    z = b.zone(zone_name)
    b.add(f"{name}_core", extrude(z.polygon, z.height, z.base), wall_color, "wall")
    opens = [wall_panel(e, e.length * 0.22, e.length * 0.78, z.base + 0.25, z.top - 0.45, 0.03)
             for e in z.edges(min_length=0.3, simplify=0)]
    b.add(f"{name}_openings", merge(opens), opening_color, "window")
    n = len(opens)
    cols = []
    for k in range(n):
        a = math.radians(face_deg) + math.pi / n + k * 2 * math.pi / n
        cols.append(box(column_width, column_width, z.height,
                        (columns_radius * math.cos(a), columns_radius * math.sin(a), z.base + z.height / 2)))
    b.add(f"{name}_columns", merge(cols), wall_color, "column")
    eaves = extrude(shape_ngon(n, cap_across, face_deg), 0.18, z.top - 0.02)
    cap = shape_helmet_cap(n, cap_across * 0.94, cap_height - 0.16, z.top + 0.16, face_deg)
    b.add(f"{name}_eaves", eaves, wall_color, "ornament")
    b.add(f"{name}_roof", cap, cap_color, "roof")
    return z.top + cap_height


def add_instrument_mast(b, z0, height, color, vane_color, arm=0.7, name="mast"):
    """Weather mast: pole, compass cross with end balls, anemometer cups and a wind vane that spins."""
    parts = [cylinder(0.05, height, 8, (0, 0, z0))]
    zc = z0 + height * 0.42
    for a in (0, 90):
        parts.append(rotate_z(box(2 * arm, 0.04, 0.04, (0, 0, zc)), a))
    for a in range(0, 360, 90):
        parts.append(sphere(0.07, (arm * math.cos(math.radians(a)), arm * math.sin(math.radians(a)), zc), 1))
    za = z0 + height * 0.70
    for a in range(0, 360, 120):
        ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a))
        parts.append(beam((0, 0, za), (0.32 * ca, 0.32 * sa, za), 0.025))
        parts.append(sphere(0.07, (0.36 * ca, 0.36 * sa, za), 1))
    b.add(name, merge(parts), color, "equipment")
    zv = z0 + height - 0.12
    # tail fin (drawn in xy, stood up) and arrow head pointing +x
    fin = rotate(extrude([(-0.62, 0), (-0.38, 0), (-0.38, 0.24), (-0.62, 0.30)], 0.02), 90, (1, 0, 0))
    head = translate(rotate(cone(0.07, 0.22, 8), 90, (0, 1, 0)), 0.55, 0, zv)
    vane = merge(box(1.0, 0.03, 0.04, (0.05, 0, zv)), translate(fin, 0, 0.01, zv - 0.14), head)
    b.add("wind_vane", vane, vane_color, "equipment")
    b.joint("wind_vane_spin", "continuous", "wind_vane", (0, 0, zv), (0, 0, 1))
    return z0 + height


def add_hinged_door(b, name, edge, width, height, z0, color, frame_color, leaves=2, swing=1.4):
    """Timber door in a stone frame, centred on a wall. Each leaf is a part on a revolute hinge."""
    u0 = edge.length / 2 - width / 2
    frame = [wall_slab(edge, u0 - 0.18, u0, z0, z0 + height + 0.2, 0.14),
             wall_slab(edge, u0 + width, u0 + width + 0.18, z0, z0 + height + 0.2, 0.14),
             wall_slab(edge, u0 - 0.18, u0 + width + 0.18, z0 + height, z0 + height + 0.25, 0.18)]
    b.add(f"{name}_frame", merge(frame), frame_color, "ornament")
    lw = width / leaves
    for k in range(leaves):
        ua = u0 + k * lw
        suffix = "" if k == 0 else f"_{k + 1}"
        b.add(f"{name}{suffix}", wall_slab(edge, ua + 0.02, ua + lw - 0.02, z0, z0 + height, 0.07), color, "door")
        hinge_u = ua if k == 0 else ua + lw
        sign = 1.0 if k == 0 else -1.0
        jn = f"{name}_hinge{suffix}"
        if sign > 0:
            b.joint(jn, "revolute", f"{name}{suffix}", edge.point(hinge_u, z0, 0.03), (0, 0, 1), 0.0, swing)
        else:
            b.joint(jn, "revolute", f"{name}{suffix}", edge.point(hinge_u, z0, 0.03), (0, 0, 1), -swing, 0.0)


def add_lamps(b, zone_name, radius_out, z, size, color, name="crown_lamps"):
    """One lamp outside each corner of a zone at height z (the eight lamps round the crown)."""
    zn = b.zone(zone_name)
    c = zn.polygon.centroid
    ms = []
    for x, y in list(zn.polygon.exterior.coords)[:-1]:
        d = np.array([x - c.x, y - c.y])
        d = d / np.linalg.norm(d)
        p = np.array([x, y]) + d * radius_out
        ms.append(sphere(size, (p[0], p[1], z + size), 1))
        ms.append(cylinder(size * 0.35, size, 6, (p[0], p[1], z - size * 0.2)))
    return b.add(name, merge(ms), color, "equipment")


# ----------------------------------------------------------------------------- building

PLATFORM_TOP = 1.6
PEDESTAL_TOP = 6.0
SHAFT_TOP = 21.6
DECK_Z = 24.0
LANTERN_TOP = 26.3
CAP_TOP = 27.5
CLOCK_Z = 23.0 - 0.1


def build_building(spec):
    b = Building(spec)
    cardinal = [GRID_DEG + 90 * k for k in range(4)]          # faces looking down the four roads
    diagonal = [GRID_DEG + 45 + 90 * k for k in range(4)]
    tags = {a: face_edge(Zone("t", Polygon(shape_ngon(8, 4.0, GRID_DEG)), 0, 1), a).facing for a in cardinal}

    # L1: refine the single mapped zone
    b.add_zone("platform", b.footprint, 0.0, PLATFORM_TOP, levels=1)
    b.add_zone("pedestal", shape_ngon(8, 2.55 * (1 + math.sqrt(2)), GRID_DEG), PLATFORM_TOP, PEDESTAL_TOP, levels=1)
    b.add_zone("shaft", shape_ngon(8, 4.6, GRID_DEG), PEDESTAL_TOP, SHAFT_TOP, levels=5)
    b.add_zone("clock_stage", shape_ngon(8, 4.9, GRID_DEG), SHAFT_TOP, DECK_Z, levels=1)
    b.add_zone("lantern", shape_ngon(8, 2.5, GRID_DEG), DECK_Z, LANTERN_TOP, levels=1)

    # platform: 8 risers, paved landing, 8 planting beds between the flights
    landing = add_stepped_base(b, "platform", 8, 0.26, BLUESTONE, PAVING)
    r_top = math.sqrt(landing.area / math.pi)
    add_planter_ring(b, 8, r_top - 0.4, r_top + 1.9, 0.0, 1.45, 24.0, GRID_DEG + 22.5, STONE, PLANT, FLOWER)
    add_floodlights(b, 8, r_top - 1.3, PLATFORM_TOP, GRID_DEG + 22.5, METAL, LAMP)

    # pedestal
    ped = b.zone("pedestal")
    b.mass("pedestal", STONE, name="pedestal")
    add_string_course(b, "pedestal", PLATFORM_TOP, 0.45, 0.22, BLUESTONE, "pedestal_plinth")
    add_string_course(b, "pedestal", PEDESTAL_TOP - 0.38, 0.38, 0.20, STONE, "pedestal_cornice")
    add_corner_ribs(b, "pedestal", 0.34, 0.16, BLUESTONE, PLATFORM_TOP + 0.45, PEDESTAL_TOP - 0.38, "pedestal_pillars")
    back = FRONT_DEG + 180
    tablet_faces = [a for a in cardinal + diagonal if abs((a - back + 180) % 360 - 180) > 1]
    add_face_panels(b, "pedestal", 0.55, PLATFORM_TOP + 0.9, PEDESTAL_TOP - 0.85, TABLET, "pedestal_tablets",
                    bearings=tablet_faces, proud=0.05, semantic="sign")
    add_hinged_door(b, "door_main", face_edge(ped, back), 1.3, 2.5, PLATFORM_TOP + 0.45, DOOR, BLUESTONE)

    # shaft
    sh = b.zone("shaft")
    b.mass("shaft", RENDER, name="shaft")
    add_corner_ribs(b, "shaft", 0.30, 0.10, TILE, name="shaft_ribs")
    add_face_panels(b, "shaft", 0.42, PEDESTAL_TOP + 0.6, SHAFT_TOP - 0.5, PANEL, "shaft_panels")
    add_string_course(b, "shaft", PEDESTAL_TOP, 0.30, 0.14, RENDER, "shaft_base_course")
    add_inscription_column(b, "shaft", FRONT_DEG, "人民解放纪念碑", PEDESTAL_TOP + 1.6, SHAFT_TOP - 1.4, 1.03, GOLD)
    add_lattice_windows(b, "shaft", diagonal, sh.storeys, 0.62, 1.25, 1.0, LATTICE, RENDER)

    # clock stage
    cs = b.zone("clock_stage")
    b.mass("clock_stage", RENDER, name="clock_stage")
    add_string_course(b, "clock_stage", SHAFT_TOP, 0.22, 0.12, TILE, "clock_stage_course")
    add_relief_panels(b, "clock_stage", diagonal, SHAFT_TOP + 0.45, DECK_Z - 0.55, 0.30, 3, RELIEF, RELIEF_FIG)
    for a in cardinal:
        add_clock_face(b, tags[a], face_edge(cs, a), CLOCK_Z, 1.55, DIAL, GOLD, METAL)

    # lookout, lantern, mast
    add_balcony_ring(b, "clock_stage", 0.55, 0.28, 1.05, 4, RENDER, METAL)
    add_lamps(b, "clock_stage", 0.45, DECK_Z + 1.05, 0.13, LAMP)
    top = add_lantern(b, "lantern", 1.62, 0.20, 3.9, CAP_TOP - LANTERN_TOP, RENDER, LATTICE, CAP, GRID_DEG)
    add_instrument_mast(b, top - 0.25, 2.0, METAL, GOLD)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    # the helmet cap, not the mast, is the 27.5 m datum
    assert abs(b.parts["lantern_roof"].mesh.bounds[1][2] - 27.5) < 0.15, "cap apex should be at 27.5 m"
    assert hi[2] < 29.5, "mast too tall"
    # the shaft is slender: about 1/6 of the height
    w = b.parts["shaft"].mesh.bounds
    assert 4.0 < (w[1][0] - w[0][0]) < 5.6
    # four clocks, each with two jointed hands, centred near 23 m
    dials = [p for p in b.parts if p.startswith("clock_dial_")]
    assert len(dials) == 4
    for d in dials:
        zc = b.parts[d].mesh.bounds.mean(axis=0)[2]
        assert abs(zc - 23.0) < 0.3
    assert sum(1 for j in b.joints if j.startswith("clock_")) == 8
    # stepped platform is as wide as the mapped footprint and 1.6 m high
    s = b.parts["base_steps"].mesh.bounds
    assert abs(s[1][2] - 1.6) < 0.05 and (s[1][0] - s[0][0]) > 22
    assert "door_main_hinge" in b.joints and "wind_vane_spin" in b.joints
