"""Chaotianmen Square (朝天门广场), Chongqing: the ship-prow terraces at the tip of the peninsula.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
"""

from cityagent.sdk import *
import math
import numpy as np

WALL, COURSE, OPENING = hex_color("#a39a8a"), hex_color("#857d70"), hex_color("#44474a")
PAVING, STEP, RAIL = hex_color("#cfc8b8"), hex_color("#8f8779"), hex_color("#e6e1d6")
JADE, BRONZE = hex_color("#446e63"), hex_color("#a57c40")
LAMP_POST, LAMP_GLOBE, MAST, FLAG = (
    hex_color("#3a3d40"),
    hex_color("#f2e6b8"),
    hex_color("#c9ced2"),
    hex_color("#c9342a"),
)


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
    ms = [
        box(length, panel, height * 0.62, (0, 0, height * 0.31)),
        box(length, panel * 1.6, 0.14, (0, 0, height * 0.8)),
    ]
    for k in range(n + 1):
        x = -length / 2 + k * length / n
        ms.append(box(post, post, height + 0.12, (x, 0, (height + 0.12) / 2)))
    return merge(ms)


def add_terrace_steps(b, name, upper_poly, z_top, z_bottom, region, color, tread=0.6, riser=0.3):
    """Broad steps wrapping the edge of a terrace like contour lines: bands `tread` wide that
    fall by `riser` each, from z_top at the terrace edge down to z_bottom, wherever `region`
    (the lower terrace, or open ground) allows. Returns the number of risers."""
    n = max(2, int(round((z_top - z_bottom) / riser)))
    step_h = (z_top - z_bottom) / n
    ms = []
    outline = upper_poly.simplify(0.08)
    inner = outline
    for i in range(1, n + 1):
        outer = outline.buffer(i * tread, resolution=2)
        band = outer.difference(inner).intersection(region)
        for p in pieces(band, 0.12):
            ms.append(extrude(p, step_h, z_top - i * step_h))
        inner = outer
    if ms:
        b.add(name, merge(ms), color, "floor")
    return n


def add_arcades(b, zones, bay=12.0, width=3.6):
    """Stone-faced retaining walls with recessed arched bays and dressed stone surrounds."""
    dark, trim, courses, blocks = [], [], [], [[], [], []]
    for zone in zones:
        for e in zone.edges(min_length=4, simplify=0.6):
            bottom = ground_outside(e, zones, zone)
            if bottom > zone.top - 1.0:
                continue
            courses.append(wall_slab(e, 0, e.length, zone.top - 0.5, zone.top, 0.28))
            row = 0
            while zone.top - (row + 1) * 1.15 > bottom:
                z = zone.top - (row + 1) * 1.15
                # Stagger the stone joints. Larger stones are used at the exposed toe.
                start = -(row % 2) * 1.66
                for k in range(int(e.length / 3.32) + 2):
                    a, c = max(start + k * 3.32, 0), min(start + (k + 1) * 3.32 - 0.09, e.length)
                    if c - a > 0.2:
                        blocks[(row * 3 + k + k // 3) % 3].append(wall_panel(e, a, c, z, z + 1.05, 0.05))
                row += 1
            n = int(e.length // bay)
            if zone.top - bottom < 5.3 or n == 0:
                continue
            radius = width / 2
            spring = zone.top - 3.05
            sill = max(bottom, spring - 2.8)
            for k in range(n):
                u = (k + 0.5) * e.length / n
                angles = np.linspace(0, math.pi, 10)
                contour = [(u - radius, sill), (u + radius, sill)] + [
                    (u + radius * math.cos(a), spring + radius * math.sin(a)) for a in angles
                ]
                verts = [e.point(x, z, 0.09) for x, z in contour]
                dark.append(mesh_from(verts, [(0, i, i + 1) for i in range(1, len(verts) - 1)]))
                for a, c in zip(angles[:-1], angles[1:]):
                    v = [
                        e.point(u + r * math.cos(t), spring + r * math.sin(t), 0.14)
                        for r, t in (
                            (radius, a + 0.012),
                            (radius + 0.38, a + 0.012),
                            (radius + 0.38, c - 0.012),
                            (radius, c - 0.012),
                        )
                    ]
                    trim.append(mesh_from(v, [(0, 1, 2), (0, 2, 3)]))
                for direction in (-1, 1):
                    x = u + direction * (radius + 0.19)
                    trim.append(wall_slab(e, x - 0.19, x + 0.19, sill, spring, 0.15))
    b.add("arcades", merge(dark), OPENING, "door")
    b.add("arch_stones", merge(trim), hex_color("#c6b697"), "wall")
    b.add("string_courses", merge(courses), COURSE, "wall")
    for i, color in enumerate(("#a79c87", "#ab9f8a", "#a29680")):
        b.add(f"wall_ashlar_{i}", merge(blocks[i]), hex_color(color), "wall")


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


# Hand-drawn strokes in a ten-unit square, x right and y down.
LETTERING = {
    "朝": [
        "0,2 5.2,2",
        "2.6,.2 2.6,3.5",
        "1,3.4 1,6.6 4.5,6.6 4.5,3.4 1,3.4",
        "1.1,5 4.4,5",
        ".2,7.8 5.4,7.8",
        "2.6,6.6 2.6,9.8",
        "6.3,1.3 6.3,6.1 5.9,8.1 5.2,9.4",
        "6.3,1.3 9.2,1.3 9.2,9.1 8.7,9.6 7.7,9.1",
        "6.4,3.9 9.1,3.9",
        "6.4,6.1 9.1,6.1",
    ],
    "天": [
        "2.1,1.8 8.1,1.6",
        ".8,4.8 9.3,4.5",
        "5.3,1.7 5,4.6 4.2,6.5 2.7,8.1 .7,9.1",
        "5.1,4.8 6.1,6.5 7.4,8 9.4,9",
    ],
    "门": ["2.2,.5 3.4,2", "1.3,2.6 1.2,9.5", "4.2,1.6 8.7,1.4 8.7,9.3 8.2,9.6 6.8,9"],
    "古": [".4,3.4 9.5,3.1", "5.2,.3 5.1,5.7", "2,5.7 2,9.6", "2.1,5.7 8.2,5.6 8.1,9.5", "2.1,9 8,8.9"],
    "渝": [
        ".8,1 2,2",
        ".2,3.9 1.7,4.6",
        ".4,8.9 2.1,6",
        "3,3.6 4.6,2.3 6.2,.5 7.6,2 9.8,3.1",
        "4.6,3.5 7.9,3.5",
        "3.5,4.9 3.5,9.5",
        "3.5,5 6,4.9 6,9.3 5.1,9.2",
        "3.6,6.5 5.9,6.4",
        "3.6,7.9 5.9,7.8",
        "7.3,5 7.3,8",
        "9,4.3 9,9.2 8.6,9.6 7.7,9.3",
    ],
    "雄": [
        ".2,3 4.8,2.9",
        "2.7,.5 2.2,3.8 1.6,5.7 .3,7.6",
        "3.6,4.7 1.7,8.3 4.6,7.6",
        "3.9,6.5 5,8.3",
        "6.4,.4 5.5,2.7 4.5,4.2",
        "5.6,2.7 5.6,9.5",
        "7.3,.6 8.1,1.8",
        "5.8,2.8 9.6,2.6",
        "5.8,4.7 9.2,4.6",
        "5.8,6.8 9.2,6.7",
        "7.7,2.8 7.7,9",
        "5.6,9 9.8,8.9",
    ],
    "关": [
        "2.6,.6 3.8,2.1",
        "7.4,.4 6.2,2.3",
        "1.7,3.1 8.3,2.9",
        ".6,5.6 9.4,5.3",
        "5.1,3.1 4.9,5.5 4.3,7 3.1,8.2 1,9.4",
        "5.1,5.6 6.2,7.1 7.6,8.5 9.4,9.4",
    ],
}


def add_inscriptions(b, deck, letter_size=3.2):
    """Two documented place inscriptions, drawn into model space on schematic panels."""
    stones, strokes, lights = [], [], []
    for facing, text in (("E", "朝天门"), ("W", "古渝雄关")):
        wall = max((e for e in deck.edges(simplify=0.6) if e.facing == facing), key=lambda e: e.length)
        centre = wall.length / 2
        pitch = letter_size * 1.28
        half = (len(text) * pitch + 2.4) / 2
        stones.append(wall_slab(wall, centre - half, centre + half, deck.top - 5.25, deck.top - 0.8, 0.34))
        lights.append(
            wall_slab(wall, centre - half + 0.3, centre + half - 0.3, deck.top - 5.15, deck.top - 5.04, 0.37)
        )
        for i, char in enumerate(text):
            left = centre + (i - (len(text) - 1) / 2) * pitch - letter_size / 2
            for stroke in LETTERING[char]:
                points = np.array([[float(n) for n in point.split(",")] for point in stroke.split()])
                width = 0.46
                for a, c in zip(points[:-1], points[1:]):
                    d = c - a
                    side = width * np.array([-d[1], d[0]]) / np.linalg.norm(d) / 2
                    quad = np.array([a - side, c - side, c + side, a + side]) * letter_size / 10
                    v = [wall.point(left + x, deck.top - 1.38 - y, 0.36) for x, y in quad]
                    strokes.append(mesh_from(v, [(0, 1, 2), (0, 2, 3)]))
    b.add("inscription_tablets", merge(stones), hex_color("#dbcaac"), "wall")
    b.add("inscription_rubric", merge(strokes), hex_color("#892e21"), "ornament")
    b.add("inscription_grazers", merge(lights), hex_color("#bc9b67"), "sign")


def add_marker(b, centre, z, deck, bow):
    """Bronze road datum, green stone annulus and radial two-tone paving."""

    def disc(r):
        return Polygon(ring(r, r, 64, centre))

    def band(r, width):
        return extrude(disc(r + width / 2).difference(disc(r - width / 2)), 0.025, z)

    b.add("zero_marker", cylinder(0.6, 0.06, 48, (*centre, z)), BRONZE, "floor")
    b.add("marker_field", cylinder(3.75, 0.025, 64, (*centre, z - 0.01)), hex_color("#b7ac98"), "floor")
    b.add("marker_jade", band(5.2, 1.05), JADE, "floor")
    b.add("marker_keylines", merge([band(4.45, 0.16), band(5.97, 0.16), band(14.2, 0.25)]), BRONZE, "floor")
    light, dark, inlays = [], [], []
    for i in range(16):
        a = 2 * math.pi * i / 16 + math.atan2(bow[1], bow[0])
        u = np.array([math.cos(a), math.sin(a)])
        v = np.array([-u[1], u[0]])
        root = centre + 6.1 * u
        end = centre + (37 if i % 4 == 0 else 24 if i % 2 == 0 else 13.5) * u
        end_lamp = centre + u * (13.7 if i % 2 == 0 else 9.7)
        inlays.append(beam((*root, z + 0.048), (*end_lamp, z + 0.048), 0.15, 0.055))
        for side, meshes in ((-1, light), (1, dark)):
            for face in pieces(Polygon([root, root + side * v * 0.95, end]).intersection(deck)):
                meshes.append(extrude(face, 0.035, z))
    b.add("marker_lights", merge(inlays), hex_color("#bfa474"), "sign")
    b.add("radial_granite", merge(light), hex_color("#e2d9c5"), "floor")
    b.add("radial_slate", merge(dark), hex_color("#798a83"), "floor")


def add_gardens(b, deck, centre, z, bow):
    """Stone-edged planting beds and slatted seats flank the open observation axis."""
    side = np.array([-bow[1], bow[0]])
    angle = math.degrees(math.atan2(bow[1], bow[0]))
    stone, soil, timber, trunks, crowns = [], [], [], [], [[], []]
    for flank in (-1, 1):
        for j, along in enumerate((-44, -28, -12, 4, 20, 36)):
            c = centre + bow * along + side * flank * (33 if along < 20 else 30)

            def slab(l, w, h, x, y, dz):
                at = c + bow * x + side * y
                return translate(rotate_z(box(l, w, h), angle), *at, z + dz)

            bed = Polygon([c + u * bow + v * side for u, v in ((-6, -2.6), (6, -2.6), (6, 2.6), (-6, 2.6))])
            if not deck.contains(bed):
                continue
            stone.append(slab(12, 5.2, 0.48, 0, 0, 0.24))
            soil.append(slab(11.3, 4.5, 0.09, 0, 0, 0.50))
            for k in (-1, 1):
                timber.append(slab(7.8, 0.5, 0.12, 0, 2.38 * k, 0.53))
                at = c + bow * 3.1 * k
                trunks.append(cylinder(0.20, 3.4, 8, (*at, z + 0.54)))
                for off, radius, rise in ((-0.9, 1.72, 3.35), (0.8, 1.9, 3.55), (0.0, 1.68, 4.55)):
                    q = at + bow * off + side * (0.32 * k)
                    crowns[(k + j) % 2].append(
                        translate(scale(sphere(radius, subdivisions=1), 1.15, 1.0, 0.85), *q, z + rise)
                    )
    for name, group, color, role in (
        ("planter_stone", stone, "#a99e88", "wall"),
        ("planter_soil", soil, "#545b40", "ground"),
        ("seat_slats", timber, "#96744f", "ornament"),
        ("tree_trunks", trunks, "#675642", "column"),
        ("tree_canopies", crowns[0], "#587850", "ornament"),
        ("tree_canopies_light", crowns[1], "#718453", "ornament"),
    ):
        b.add(name, merge(group), hex_color(color), role)


def add_paver_courses(b, poly, centre, bow, z, spacing=4.8):
    """Set transverse joints into broad stone flags, with a wider border at the deck edge."""
    side = np.array([-bow[1], bow[0]])
    ms = []
    for i in range(-22, 23):
        c = centre + bow * i * spacing
        strip = Polygon(
            [c + a * bow + d * side for a, d in ((-0.09, -150), (0.09, -150), (0.09, 150), (-0.09, 150))]
        )
        for p in pieces(strip.intersection(poly.buffer(-1.2)), 0.15):
            ms.append(extrude(p, 0.022, z))
    edge = poly.buffer(-1.5).difference(poly.buffer(-2.2))
    ms.extend(extrude(p, 0.022, z) for p in pieces(edge))
    b.add("paving_courses", merge(ms), hex_color("#afa997"), "floor")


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
    b.add(
        "paving",
        merge([extrude(p, 0.1, z.top) for z in zones for p in pieces(z.polygon.buffer(-0.35))]),
        PAVING,
        "floor",
    )

    # steps wrapping the prow, level by level, and down to the river bank
    add_terrace_steps(b, "steps_part1", deck.polygon, deck.top, mid.top, mid.polygon, STEP, tread=0.46, riser=0.24)
    add_terrace_steps(b, "steps_part2", mid.polygon, mid.top, low.top, low.polygon, STEP, tread=0.46, riser=0.24)
    tip, bow = prow_tip(b.footprint, deck.polygon, low.polygon)
    built = unary_union([z.polygon.buffer(0.05) for z in zones])
    add_terrace_steps(
        b,
        "steps_river",
        low.polygon,
        low.top,
        0.0,
        low.polygon.buffer(24).difference(built),
        STEP,
        tread=0.48,
        riser=0.24,
    )

    add_arcades(b, zones)
    add_inscriptions(b, deck)
    add_rim_railings(b, zones, {("part1", "part2"), ("part2", "fill2"), ("fill2", None)}, b.footprint)

    c = np.asarray(deck.polygon.centroid.coords[0])
    add_paver_courses(b, unary_union([deck.polygon, back.polygon]), c, bow, deck.top + 0.1)
    add_marker(b, c, deck.top + 0.14, deck.polygon, bow)
    add_gardens(b, deck.polygon, c, deck.top + 0.1, bow)
    ang = math.degrees(math.atan2(bow[1], bow[0]))
    m = tip - bow * 5.0
    b.add(
        "prow_mast",
        merge([cylinder(0.14, 10.0, 8, (m[0], m[1], low.top)), cylinder(0.5, 0.4, 8, (m[0], m[1], low.top))]),
        MAST,
        "equipment",
    )
    b.add(
        "prow_flag",
        translate(rotate_z(box(2.4, 0.05, 1.5, (1.3, 0, 0)), ang + 90), m[0], m[1], low.top + 9.0),
        FLAG,
        "ornament",
    )
    b.bow = bow
    return b


def run_tests(b):
    for name in (
        "mass_part1",
        "mass_part2",
        "steps_part1",
        "steps_part2",
        "steps_river",
        "railings",
        "paving",
        "prow_mast",
    ):
        assert name in b.parts, name
    assert b.storey_count == 3
    # The published upper paving elevation is absolute; the tiers fall towards the prow.
    assert abs(b.zone("part1").top + b.spec["site"]["ground_z"] + 0.1 - 201.0) < 0.01
    tops = [b.zone(n).top for n in ("part1", "part2", "fill2")]
    assert tops == sorted(tops, reverse=True)
    cents = [np.asarray(b.zone(n).polygon.centroid.coords[0]) @ b.bow for n in ("part1", "part2", "fill2")]
    assert cents == sorted(cents), "lower terraces must lie further towards the bow"
    # river steps reach the ground
    assert b.parts["steps_river"].mesh.bounds[0][2] < 0.01
    top = b.bounds()[1][2]
    assert 28.0 < top < 31.0, top
    assert b.triangle_count() < 120000 and len(b.joints) == 0
