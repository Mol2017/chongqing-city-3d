"""Chaotianmen Square (朝天门广场), Chongqing: the ship-prow terraces at the tip of the peninsula.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
"""
from cityagent.sdk import *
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


def shape_balustrade(length, height=1.1, post_spacing=3.0, post=0.3, panel=0.16):
    """Stone balustrade: square posts with caps every `post_spacing`, a top rail and a solid
    panel between. Along x, centred on 0, standing on z=0, centred on y=0."""
    n = max(1, int(round(length / post_spacing)))
    ms = [box(length, panel, height * 0.62, (0, 0, height * 0.31)), box(length, panel * 1.6, 0.14, (0, 0, height * 0.8))]
    for k in range(n + 1):
        x = -length / 2 + k * length / n
        ms.append(box(post, post, height + 0.12, (x, 0, (height + 0.12) / 2)))
    return merge(ms)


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


def add_arcades(b, zones, name="arcades", bay=6.0, width=4.2, color=OPENING, course_color=COURSE):
    """Arcade openings (dark flat panels) and string courses on every terrace wall that shows:
    for each wall, only the storeys above the terrace lying outside it."""
    panels, courses = [], []
    for z in zones:
        for e in z.edges(min_length=bay, simplify=0.6):
            g = ground_outside(e, zones, z)
            if g >= z.top - 0.5:
                continue
            n = int((e.length - 1.5) // bay)
            start = (e.length - n * bay) / 2
            for s in z.storeys:
                if s.z0 < g - 0.1:
                    continue
                courses.append(wall_slab(e, 0, e.length, s.z1 - 0.45, s.z1, 0.15))
                for k in range(n):
                    u = start + k * bay + (bay - width) / 2
                    panels.append(wall_panel(e, u, u + width, s.z0 + 0.25, s.z1 - 0.9, 0.06))
    b.add(name, merge(panels), color, "window")
    b.add("string_courses", merge(courses), course_color, "wall")


def add_rim_railings(b, zones, stairs, outline, height=1.1, lamp_spacing=24.0, lamp_height=4.0):
    """Stone balustrade along every deck edge that drops to a lower level, except where steps
    leave the deck. `stairs` is a set of (zone name, lower zone name or None for open ground)
    pairs that have steps. Lamp posts stand along the rail every `lamp_spacing` metres."""
    rails, posts, globes = [], [], []
    run = 0.0
    for z in zones:
        for e in z.edges(min_length=1.2, simplify=0.5):
            g = ground_outside(e, zones, z)
            if g >= z.top - 0.5:
                continue
            below = next((o.name for o in zones if o is not z and abs(o.top - g) < 0.01 and g > 0), None)
            if (z.name, below) in stairs:
                continue
            rails.append(place_on_wall(shape_balustrade(e.length, height), e, e.length / 2, z.top, -0.25))
            run += e.length
            if run >= lamp_spacing and e.length > 2.0:
                run = 0.0
                p = e.point(e.length / 2, z.top, -0.9)
                posts.append(cylinder(0.1, lamp_height, 6, p))
                posts.append(cylinder(0.3, 0.3, 6, p))
                globes.append(cylinder(0.32, 0.5, 6, (p[0], p[1], p[2] + lamp_height)))
    b.add("railings", merge(rails), RAIL, "balcony")
    b.add("lamp_posts", merge(posts), LAMP_POST, "equipment")
    b.add("lamp_globes", merge(globes), LAMP_GLOBE, "sign")


def add_plaza_rings(b, centre, z, radii, colors, name="plaza_rings"):
    """Concentric paving rings flush on a deck (the zero-kilometre marker): discs of the given
    radii, largest first, each a hair above the one below."""
    for i, (r, c) in enumerate(zip(radii, colors)):
        b.add(f"{name}_{i}", cylinder(r, 0.04, 32, (centre[0], centre[1], z + 0.03 * i)), c, "floor")


def add_paving_pattern(b, deck_poly, centre, z, bow, ring_radii, ring_width=0.8, axis_width=5.0, color=PAVING_BAND):
    """Paving pattern flush on a deck: thin concentric bands round `centre` and an axial band
    running from the centre towards the bow, all clipped to the deck."""
    ms = []
    disc = lambda r: Polygon(ring(r, r, 48, centre))
    for r in ring_radii:
        for p in pieces(disc(r + ring_width / 2).difference(disc(r - ring_width / 2)).intersection(deck_poly)):
            ms.append(extrude(p, 0.03, z))
    side = np.array([-bow[1], bow[0]]) * axis_width / 2
    far = centre + bow * 400.0
    for p in pieces(Polygon([centre - side, far - side, far + side, centre + side]).intersection(deck_poly.buffer(-1.5))):
        ms.append(extrude(p, 0.02, z))
    b.add("paving_bands", merge(ms), color, "floor")


def prow_tip(outline, high_poly, low_poly):
    """(tip point, unit direction) of a stepped prow: the direction runs from the centroid of
    the highest terrace to that of the lowest, the tip is the outline vertex furthest along it."""
    a, c = np.asarray(high_poly.centroid.coords[0]), np.asarray(low_poly.centroid.coords[0])
    bow = (c - a) / np.linalg.norm(c - a)
    pts = np.asarray(outline.exterior.coords)[:, :2]
    return pts[np.argmax(pts @ bow)], bow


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

    add_arcades(b, zones)
    add_rim_railings(b, zones, {("part1", "part2"), ("part2", "fill2"), ("fill2", None)}, b.footprint)

    # zero-kilometre marker on the central deck, stele towards the bow, mast at the tip
    c = np.asarray(deck.polygon.centroid.coords[0])
    add_paving_pattern(b, deck.polygon, c, deck.top + 0.1, bow, (20.0, 32.0, 44.0))
    add_plaza_rings(b, c, deck.top + 0.13, (11.0, 8.0, 2.5), (RING_RED, RING_PALE, BRONZE))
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
