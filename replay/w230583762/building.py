"""REPLAY with skills from cityagent.skills (arcade, balustrade with lamps, paving pattern). Original docstring follows.

Chaotianmen Square (朝天门广场), Chongqing: the ship-prow terraces at the tip of the peninsula.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
"""
from cityagent.sdk import *
from cityagent.skills import add_arcade, add_balustrade, add_paving_pattern
import math
import numpy as np

WALL, COURSE, OPENING = hex_color("#a39a8a"), hex_color("#857d70"), hex_color("#44474a")
PAVING, PAVING_BAND, STEP, RAIL = hex_color("#cfc8b8"), hex_color("#b0a48f"), hex_color("#8f8779"), hex_color("#e6e1d6")
RING_RED, RING_PALE, BRONZE = hex_color("#8c5a3c"), hex_color("#d6cfc0"), hex_color("#9a7b3c")
STELE, GOLD = hex_color("#8e3b2e"), hex_color("#d8ad3c")
LAMP_POST, LAMP_GLOBE, MAST, FLAG = hex_color("#3a3d40"), hex_color("#f2e6b8"), hex_color("#c9ced2"), hex_color("#c9342a")


def pieces(geom, min_area=0.5):
    """Polygons of any shapely result, small slivers dropped."""
    return [p for p in getattr(geom, "geoms", [geom]) if p.geom_type == "Polygon" and p.area > min_area]


def ground_outside(edge, zones, skip, probe=1.0):
    """Top height of the terrace lying just outside a wall (0 if there is open ground).
    `zones` are the candidate neighbours, `skip` the zone the wall belongs to."""
    p = edge.point(edge.length / 2, 0.0, probe)[:2]
    spot = Polygon([p + (-0.1, -0.1), p + (0.1, -0.1), p + (0.1, 0.1), p + (-0.1, 0.1)])
    return max([z.top for z in zones if z is not skip and z.polygon.intersects(spot)], default=0.0)




def add_terrace_steps(b, name, upper_poly, z_top, z_bottom, region, color, tread=0.6, riser=0.3):
    """Broad steps wrapping the edge of a terrace like contour lines: bands `tread` wide that
    fall by `riser` each, from z_top at the terrace edge down to z_bottom, wherever `region`
    (the lower terrace, or open ground) allows. Returns the number of risers."""
    n = int(round((z_top - z_bottom) / riser))
    ms = []
    for i in range(1, n):
        band = upper_poly.buffer(i * tread, resolution=2).intersection(region)
        for p in pieces(band):
            ms.append(extrude(p, z_top - i * (z_top - z_bottom) / n - z_bottom, z_bottom))
    if ms:
        b.add(name, merge(ms), color, "floor")
    return n










def prow_tip(outline, high_poly, low_poly):
    """(tip point, unit direction) of a stepped prow: the direction runs from the centroid of
    the highest terrace to that of the lowest, the tip is the outline vertex furthest along it."""
    a, c = np.asarray(high_poly.centroid.coords[0]), np.asarray(low_poly.centroid.coords[0])
    bow = (c - a) / np.linalg.norm(c - a)
    pts = np.asarray(outline.exterior.coords)[:, :2]
    return pts[np.argmax(pts @ bow)], bow


def rename_part(b, old, new):
    """Replay only: give a part made by a skill (<name>_<role>) the name the original program and
    facts.json use, so that the declared facts can be checked unchanged."""
    if old not in b.parts or new in b.parts:
        return
    p = b.parts.pop(old)
    p.name = new
    b.parts[new] = p
    for q in b.parts.values():
        if q.parent == old:
            q.parent = new
    for j in b.joints.values():
        if j.child == old:
            j.child = new
        if j.parent == old:
            j.parent = new
    if b.root == old:
        b.root = new


def build_building(spec):
    b = Building(spec)
    deck, mid, low, back = b.zone("part1"), b.zone("part2"), b.zone("fill2"), b.zone("fill1")
    zones = [deck, mid, low, back]
    for z in zones:
        b.mass(z.name, WALL)
    b.add("paving", merge([extrude(p, 0.1, z.top) for z in zones for p in pieces(z.polygon.buffer(-0.35))]), PAVING, "floor")

    # steps wrapping the prow, level by level, and down to the river bank
    add_terrace_steps(b, "steps_part1", deck.polygon, deck.top, mid.top, mid.polygon, STEP)
    add_terrace_steps(b, "steps_part2", mid.polygon, mid.top, low.top, low.polygon, STEP)
    tip, bow = prow_tip(b.footprint, deck.polygon, low.polygon)
    built = unary_union([z.polygon.buffer(0.05) for z in zones])
    add_terrace_steps(b, "steps_river", low.polygon, low.top, 0.0, low.polygon.buffer(12.0).difference(built), STEP)

    # arcade openings on every terrace wall (those against a higher terrace are buried in it)   [skill: add_arcade]
    for z in zones:
        add_arcade(b, z.name, bay=6.0, width=4.2, sill=0.25, head=0.9, last_level=None, opening=OPENING, name="arcades")
    courses = []
    for z in zones:
        for e in z.edges(min_length=6.0, simplify=0.6):
            g = ground_outside(e, zones, z)
            courses += [wall_slab(e, 0, e.length, s.z1 - 0.45, s.z1, 0.15) for s in z.storeys if g < z.top - 0.5 and s.z0 >= g - 0.1]
    b.add("string_courses", merge(courses), COURSE, "wall")
    # balustrades on the deck edges that drop, not where steps leave the deck   [skill: add_balustrade(skip_zones)]
    for name, skip in (("part1", ["part2"]), ("part2", ["part1", "fill2"]), ("fill1", ["part1", "part2", "fill2"])):
        add_balustrade(b, name, inset=0.15, height=1.1, post_spacing=3.0, skip_zones=skip, lamp_spacing=24.0, lamp_height=4.0,
                       color=RAIL, lamp_color=LAMP_POST, globe_color=LAMP_GLOBE, name="railings")

    # zero-kilometre marker on the central deck, stele towards the bow, mast at the tip   [skill: add_paving_pattern]
    c = np.asarray(deck.polygon.centroid.coords[0])
    add_paving_pattern(b, "part1", rings=3, ring_width=0.8, spacing=12.0, first_radius=20.0, axis_width=5.0, centre_radius=11.0,
                       axis_bearing=math.degrees(math.atan2(bow[1], bow[0])), z=deck.top + 0.1, color=PAVING_BAND, centre_color=RING_RED, name="paving")
    rename_part(b, "paving_centre", "plaza_rings")
    b.add("plaza_rings_inner", merge([cylinder(8.0, 0.04, 32, (c[0], c[1], deck.top + 0.17)), ]), RING_PALE, "floor")
    b.add("plaza_rings_core", cylinder(2.5, 0.04, 32, (c[0], c[1], deck.top + 0.2)), BRONZE, "floor")
    ang = math.degrees(math.atan2(bow[1], bow[0]))
    s = c + bow * 30.0
    b.add("stele", translate(rotate_z(box(1.0, 9.0, 3.2, (0, 0, 1.6)), ang), s[0], s[1], deck.top + 0.1), STELE, "ornament")
    b.add("stele_gold", translate(rotate_z(box(0.06, 6.5, 1.6, (-0.52, 0, 1.8)), ang), s[0], s[1], deck.top + 0.1), GOLD, "sign")
    m = tip - bow * 5.0
    b.add("prow_mast", merge([cylinder(0.14, 10.0, 8, (m[0], m[1], low.top)), cylinder(0.5, 0.4, 8, (m[0], m[1], low.top))]), MAST, "equipment")
    b.add("prow_flag", translate(rotate_z(box(2.4, 0.05, 1.5, (1.3, 0, 0)), ang + 90), m[0], m[1], low.top + 9.0), FLAG, "ornament")
    b.bow = bow
    return b


def run_tests(b):
    for name in ("mass_part1", "mass_part2", "steps_part1", "steps_part2", "steps_river", "railings", "paving", "prow_mast"):
        assert name in b.parts, name
    assert b.storey_count == 3
    # the terraces fall towards the bow: 11.1 -> 7.8 -> 4.5 -> river
    tops = [b.zone(n).top for n in ("part1", "part2", "fill2")]
    assert tops == sorted(tops, reverse=True)
    cents = [np.asarray(b.zone(n).polygon.centroid.coords[0]) @ b.bow for n in ("part1", "part2", "fill2")]
    assert cents == sorted(cents), "lower terraces must lie further towards the bow"
    # river steps reach the ground
    assert b.parts["steps_river"].mesh.bounds[0][2] < 0.01
    top = b.bounds()[1][2]
    assert 13.0 < top < 16.5, top
    assert b.triangle_count() < 120000 and len(b.joints) == 0
