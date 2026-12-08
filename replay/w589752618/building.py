"""People's Liberation Monument (解放碑), Chongqing: octagonal clock tower, 27.5 m.

The mapped polygon is the foot of the stepped platform; the massing is refined in code into
platform / pedestal / shaft / clock stage / lantern.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import (shape_annular_sector, add_stepped_base, add_corner_piers, add_belt_bands, add_sign_letters, add_clock_face, add_roof_terrace, add_roof_lantern, add_double_door)   # replay: evolved skills

RENDER = hex_color("#e9e0c8")
PANEL = hex_color("#ded3b6")
TILE = hex_color("#e2d09c")
STONE = hex_color("#b7ae9a")
BLUESTONE = hex_color("#7d888b")
PAVING = hex_color("#9aa1a0")
TABLET = hex_color("#4a4640")
GOLD = hex_color("#c9a227")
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
FRONT_DEG = GRID_DEG + 180.0   # inscription face (towards Minquan Road; not verified)


# ----------------------------------------------------------------------------- shapes

def shape_ngon(sides, across_flats, face_deg=0.0, center=(0.0, 0.0)):
    """Regular polygon (list of xy) with `sides` faces, `across_flats` wide, one face looking at `face_deg`."""
    r = across_flats / 2.0 / math.cos(math.pi / sides)
    out = []
    for k in range(sides):
        a = math.radians(face_deg) + math.pi / sides + k * 2 * math.pi / sides
        out.append((center[0] + r * math.cos(a), center[1] + r * math.sin(a)))
    return out






def face_edge(zone, bearing_deg):
    """The wall of a zone whose outward normal is closest to `bearing_deg` (degrees from +x)."""
    n = np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
    return max(zone.edges(min_length=0.3, simplify=0), key=lambda e: float(e.normal @ n))


# ----------------------------------------------------------------------------- elements



def add_planter_ring(b, count, r_in, r_out, z0, height, sweep_deg, start_deg, wall_color, plant_color,
                     flower_color=None, name="planters"):
    """`count` curved planting beds on a circle: stone kerb block with soil/planting on top."""
    kerbs, beds, flowers = [], [], []
    for k in range(count):
        mid = start_deg + k * 360.0 / count
        a0, a1 = mid - sweep_deg / 2, mid + sweep_deg / 2
        kerbs.append(shape_annular_sector(r_in, r_out, a0, a1, height, z0))
        beds.append(shape_annular_sector(r_in + 0.2, r_out - 0.2, a0 + 1, a1 - 1, 0.25, z0 + height))
        if flower_color is not None:
            flowers.append(shape_annular_sector((r_in + r_out) / 2 - 0.25, (r_in + r_out) / 2 + 0.25,
                                                a0 + 3, a1 - 3, 0.18, z0 + height + 0.25))
    b.add(name, merge(kerbs), wall_color, "ground")
    b.add(name + "_planting", merge(beds), plant_color, "ornament")
    if flowers:
        b.add(name + "_flowers", merge(flowers), flower_color, "ornament")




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
    landing = add_stepped_base(b, "platform", steps=8, tread=0.26, height=PLATFORM_TOP, outward=False, color=BLUESTONE,
                               landing_color=PAVING, name="base_steps")
    r_top = math.sqrt(landing.area / math.pi)
    add_planter_ring(b, 8, r_top - 0.4, r_top + 1.9, 0.0, 1.45, 24.0, GRID_DEG + 22.5, STONE, PLANT, FLOWER)
    add_floodlights(b, 8, r_top - 1.3, PLATFORM_TOP, GRID_DEG + 22.5, METAL, LAMP)

    # pedestal
    ped = b.zone("pedestal")
    b.mass("pedestal", STONE, name="pedestal")
    add_belt_bands(b, "pedestal", BLUESTONE, height=0.45, proud=0.22, at_top=False, at_base=True, name="pedestal_plinth")
    add_belt_bands(b, "pedestal", STONE, height=0.38, proud=0.20, at_top=True, name="pedestal_cornice")
    add_corner_piers(b, "pedestal", BLUESTONE, width=0.34, proud=0.16, min_wall=0.3, name="pedestal_pillars")
    back = FRONT_DEG + 180
    tablet_faces = [a for a in cardinal + diagonal if abs((a - back + 180) % 360 - 180) > 1]
    add_face_panels(b, "pedestal", 0.55, PLATFORM_TOP + 0.9, PEDESTAL_TOP - 0.85, TABLET, "pedestal_tablets",
                    bearings=tablet_faces, proud=0.05, semantic="sign")
    add_double_door(b, "pedestal", facing=90.0 - back, leaf_width=0.65, height=2.5, lift=0.45, frame_color=BLUESTONE,
                    leaf_color=DOOR, swing=1.4, name="door_main")

    # shaft
    sh = b.zone("shaft")
    b.mass("shaft", RENDER, name="shaft")
    add_corner_piers(b, "shaft", TILE, width=0.30, proud=0.10, min_wall=0.3, name="shaft_ribs")
    add_face_panels(b, "shaft", 0.42, PEDESTAL_TOP + 0.6, SHAFT_TOP - 0.5, PANEL, "shaft_panels")
    add_belt_bands(b, "shaft", RENDER, height=0.30, proud=0.14, at_top=False, at_base=True, name="shaft_base_course")
    add_sign_letters(b, "shaft", letters=9, height=1.1, facing=90.0 - FRONT_DEG, vertical=True, level=0.506, color=GOLD, depth=0.05,
                     name="inscription")
    add_lattice_windows(b, "shaft", diagonal, sh.storeys, 0.62, 1.25, 1.0, LATTICE, RENDER)

    # clock stage
    cs = b.zone("clock_stage")
    b.mass("clock_stage", RENDER, name="clock_stage")
    add_belt_bands(b, "clock_stage", TILE, height=0.22, proud=0.12, at_top=False, at_base=True, name="clock_stage_course")
    add_relief_panels(b, "clock_stage", diagonal, SHAFT_TOP + 0.45, DECK_Z - 0.55, 0.30, 3, RELIEF, RELIEF_FIG)
    add_clock_face(b, "clock_stage", facing=[90.0 - a for a in cardinal], diameter=1.55, level=(CLOCK_Z - SHAFT_TOP) / (DECK_Z - SHAFT_TOP),
                   dial_color=DIAL, rim_color=GOLD, hand_color=METAL, name="clock")

    # lookout, lantern, mast
    add_roof_terrace(b, "clock_stage", rail_height=1.05, overhang=0.55, slab=0.28, glass=False, post_spacing=0.6, corbels=3,
                     deck_color=RENDER, rail_color=METAL, name="deck")
    add_lamps(b, "clock_stage", 0.45, DECK_Z + 1.05, 0.13, LAMP)
    top = add_roof_lantern(b, "clock_stage", sides=8, width=2.5, height=LANTERN_TOP - DECK_Z, cap_height=CAP_TOP - LANTERN_TOP,
                           eaves=0.7, column_width=0.20, column_offset=0.27, facing=90.0 - GRID_DEG, wall_color=RENDER,
                           opening_color=LATTICE, cap_color=CAP, name="lantern")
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
    assert "door_main_left_hinge" in b.joints and "wind_vane_spin" in b.joints
