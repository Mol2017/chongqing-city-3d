"""People's Square, from the museum terraces through the paifang to the auditorium."""

import json
import math
from itertools import pairwise

import numpy as np
import shapely
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from . import sdk, theatre
from .ground import CELL, DATA
from .skills.trad_roofs import shape_tile_roof

# These mapped pedestrian surfaces and short walking axes are rendered as steps or paving here.
# Motor roads (including the underpasses) retain their original graph and profiles.
REPLACED = {
    176115053,
    960053919,
    960057274,
    960057275,
    960057278,
    960057279,
    960057280,
    960057281,
    1430305284,
    1467212868,
    1467212869,
}
SQUARE, UPPER, HALL, MUSEUM = 215.40, 220.20, 221.59, 221.40
STONE, PALE, INLAY = "#969491", "#bab7aa", "#505a5c"
GARNET, BRONZE, LENS = "#956d62", "#72674e", "#f4e5c6"


class Layout:
    def __init__(self):
        data = json.loads((DATA / "peoples_square.json").read_text())
        self.origin = np.array(data["axis"]["origin"])
        self.angle = data["axis"]["angle_degrees"]
        a = math.radians(self.angle)
        self.axes = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
        self.shapes = {
            k: Polygon(self.local(v["outer"])) for k, v in data["features"].items()
        }

    def local(self, xy):
        return (np.asarray(xy) - self.origin) @ self.axes.T

    def world(self, xy):
        return np.asarray(xy) @ self.axes + self.origin

    def local_shape(self, shape):
        return affinity.rotate(
            affinity.translate(shape, *-self.origin), -self.angle, origin=(0, 0)
        )

    def limit_tunnels(self, profile):
        """Leave room for vehicles and the slab at the mapped roads beneath the pedestrian deck."""
        if profile.way["id"] not in (59161369, 464522008, 176115054):
            return
        covers = [
            (self.shapes[k], SQUARE)
            for k in ("square", "museum_north_steps", "museum_south_steps")
        ]
        covers += [
            (self.shapes["museum_landing"], MUSEUM),
            (box(-105, -8, -81, 8), SQUARE),
        ]
        for delta in (-0.5, 0, 0.5):
            uv = self.local(profile.xy + profile.right * (delta * profile.width))
            for shape, surface in covers:
                within = shapely.intersects_xy(shape.buffer(0.6), *uv.T)
                for index in np.flatnonzero(within):
                    profile.ceilings[index] = min(
                        profile.ceilings.get(index, math.inf), surface - 5.1
                    )

    def grade(self, g):
        """Cut steps into the coarse elevation grid, retaining the hillside beyond both ends."""
        surface = unary_union(
            [
                self.shapes[k]
                for k in (
                    "square",
                    "museum_north_steps",
                    "museum_south_steps",
                    "museum_landing",
                )
            ]
            + [box(68, -25, 158, 26), box(135, -68, 161, 69), box(154, -28, 231, 29)]
        )
        museum = self.local_shape(theatre.footprint(theatre.spec("w230584222")))
        area = surface.union(museum)
        X, Y = np.meshgrid(g.gx, g.gy)
        pick = (X > -3250) & (X < -2670) & (Y > 200) & (Y < 580)
        uv = self.local(np.stack([X[pick], Y[pick]], axis=-1))
        d = shapely.distance(shapely.points(uv), area)
        # The short carriageway crosses the upper terrace. Its surface is 0.32 m above its subgrade.
        u = uv[:, 0]
        centre = np.interp(
            u,
            [-106, -82, 71.5, 101, 123, 137],
            [MUSEUM, SQUARE, SQUARE, UPPER, UPPER, HALL],
        )
        centre = np.where(shapely.intersects_xy(museum, *uv.T), MUSEUM, centre)
        mix = np.clip((24 - d) / 15, 0, 1)
        g.Z[pick] += (centre - 0.38 - g.Z[pick]) * mix
        self.seat(g, self.shapes["square"], level(SQUARE))
        self.seat(g, self.shapes["museum_landing"], level(MUSEUM))
        for key in ("museum_north_steps", "museum_south_steps"):
            fan = self.shapes[key]
            y, low, high = fan_edges(fan)

            def fan_height(xy, y=y, high=high, low=low):
                east = np.interp(xy[:, 1], y, high)
                width = np.maximum(east - np.interp(xy[:, 1], y, low), 0.05)
                return SQUARE + (MUSEUM - SQUARE) * np.clip(
                    (east - xy[:, 0]) / width, 0, 1
                )

            self.seat(g, fan, fan_height)
        self.seat(
            g,
            box(-104.5, -6.8, -81.2, 7.2),
            lambda q: SQUARE + 2 * np.clip(np.floor((-81.4 - q[:, 0]) / 7.67), 0, 2),
        )
        self.seat(
            g,
            box(71.5, -22.5, 101.25, 25),
            lambda q: (
                SQUARE + (UPPER - SQUARE) * np.clip((q[:, 0] - 71.6) / 29.7, 0, 1)
            ),
        )
        self.seat(g, box(136.7, -15, 142, 18), level(HALL))

    def seat(self, g, patch, surface):
        """Lower only the DEM triangles that would protrude through a built terrace."""
        x, y, X, Y = patch.bounds
        xx, yy = np.meshgrid(np.arange(x, X, 1.5), np.arange(y, Y, 1.5))
        uv = np.column_stack([xx.ravel(), yy.ravel()])
        uv = np.vstack(
            [
                uv[shapely.contains_xy(patch, *uv.T)],
                shapely.get_coordinates(patch.segmentize(0.8).boundary),
            ]
        )
        xy = self.world(uv)
        excess = theatre.ground_height(g, xy) - surface(uv) + 0.22
        positive = excess > 0
        xy, excess = xy[positive], excess[positive]
        ij = (xy - [g.gx[0], g.gy[0]]) / CELL
        j, i = ij.astype(int).T
        # Both terrain faces share their SW–NE diagonal.
        du, dv = (ij - np.floor(ij)).T
        correction = np.zeros_like(g.Z)
        for ii, jj in ((i, j), (i + 1, j + 1), (i + (dv > du), j + (du >= dv))):
            np.maximum.at(correction, (ii, jj), excess)
        g.Z -= correction


def level(z):
    return lambda xy: np.full(len(xy), z)


def floor(site, shape, height, color, spacing=4, lift=0):
    for p in sdk._as_polys(shape):
        if p.area > 0.04:
            site.add(
                color,
                theatre.paved(p, lambda xy: height(xy) + lift, spacing),
                "pavement",
            )


def granite(site, square):
    stripe = square.intersection(box(-150, -13, 80, 13))
    floor(site, square.difference(stripe), level(SQUARE), STONE)
    floor(site, stripe, level(SQUARE), GARNET)
    # Rectangular dark granite border courses are part of the plaza, including the red axial field.
    bands = []
    for u in np.arange(-80, 74, 9.5):
        bands.append(box(u - 0.17, -100, u + 0.17, 100))
    for v in np.arange(-60.5, 72, 9.5):
        bands.append(box(-130, v - 0.18, 100, v + 0.18))
    for v in (-13.05, 13.05):
        bands.append(box(-130, v - 0.29, 100, v + 0.29))
    floor(site, square.intersection(unary_union(bands)), level(SQUARE), INLAY, 5, 0.022)
    for u in np.arange(-65, 67, 9.5):
        for v in (-8.35, 8.35):
            if not square.contains(Point(u, v)):
                continue
            site.add(
                "#726c61",
                sdk.cylinder(0.25, 0.035, 20, (u, v, SQUARE + 0.024)),
                "pavement",
            )
            site.add(
                "#b4a48c",
                sdk.tube(
                    [(*p, SQUARE + 0.064) for p in sdk.ring(0.175, n=18, center=(u, v))]
                    + [(u + 0.175, v, SQUARE + 0.064)],
                    0.023,
                    5,
                ),
                "pavement",
            )
            site.stats["flush_fountain_nozzles"] += 1


def globe_lamp(site, u, v, z, tall=True):
    h = 5.35 if tall else 3.35
    for radius, base, height in (
        (0.30, 0, 0.22),
        (0.19, 0.20, 0.35),
        (0.095, 0.50, h - 0.55),
    ):
        site.add(BRONZE, sdk.cylinder(radius, height, 10, (u, v, z + base)))
    for k in range(5 if tall else 3):
        if k == 0:
            x, y, cap = u, v, z + h + 0.30
        else:
            a = (k - 1) * (math.pi / 2 if tall else math.pi)
            x, y, cap = u + 0.71 * math.cos(a), v + 0.71 * math.sin(a), z + h - 0.16
            site.add(
                BRONZE,
                sdk.tube(
                    [
                        (u, v, z + h - 0.78),
                        ((u + x) / 2, (v + y) / 2, z + h - 0.77),
                        (x, y, cap - 0.20),
                    ],
                    0.052,
                    6,
                ),
            )
        site.add(BRONZE, sdk.cylinder(0.16, 0.18, 10, (x, y, cap - 0.19)))
        bulb = sdk.scale(sdk.sphere(1, subdivisions=2), 0.235, 0.235, 0.26)
        site.add(LENS, sdk.translate(bulb, x, y, cap + 0.04), 0.79)
    site.lights.append((u, v, z, 13.5 if tall else 9.5))
    site.stats["globe_lamps"] += 1


def flight(site, shape, height0, height1, axis, count):
    """Build treads and risers from successive contours, including the curved museum stair fans."""
    distances = np.linspace(0, 1, count + 1)
    for i, (a, b) in enumerate(pairwise(distances)):
        slice_poly = axis(a, b)
        patch = shape.intersection(slice_poly)
        if patch.area < 0.02:
            continue
        top = height0 + (height1 - height0) * (i + 1) / count
        for p in sdk._as_polys(patch):
            if p.area < 0.02:
                continue
            site.add(
                "#a49d8e",
                sdk.extrude(p, top - height0 + 0.36, height0 - 0.36),
                "pavement",
            )
            floor(
                site,
                p,
                level(top),
                PALE if i in (0, count - 1) else "#b6ada0",
                3,
                0.012,
            )
    site.stats["stair_flights"] += 1


def fan_edges(fan):
    """East (low) and west (high) rim at each ordinate of a surveyed stair fan."""
    ys = np.unique(
        np.r_[
            np.linspace(fan.bounds[1], fan.bounds[3], 56),
            np.asarray(fan.exterior.coords)[:, 1],
        ]
    )
    rim = []
    for y in ys:
        cut = fan.intersection(LineString([(-160, y), (0, y)]))
        if not cut.is_empty:
            lo, _, hi, _ = cut.bounds
            rim.append((y, lo, hi))
    return np.asarray(rim).T


def museum_terrace(site, features):
    # The two mapped stair fans and landing share the same arc. The short centre way hosts the cascade.
    north, south = features["museum_north_steps"], features["museum_south_steps"]
    landing = features["museum_landing"]
    site.add(
        "#ad9f89",
        sdk.extrude(landing, MUSEUM - SQUARE + 0.52, SQUARE - 0.53),
        "pavement",
    )
    floor(site, landing, level(MUSEUM + 0.02), PALE)
    # Work in north/south sections using the surveyed rising and lower edges at each ordinate.
    for fan in (north, south):
        ys, west, east = fan_edges(fan)

        def radial(a, b, east=east, west=west, ys=ys):
            lower = np.stack([east + (west - east) * a, ys], axis=1)
            upper = np.stack([east + (west - east) * b, ys], axis=1)
            return Polygon(np.vstack([lower, upper[::-1]])).buffer(0)

        flight(site, fan, SQUARE, MUSEUM, radial, 32)
    # Three shallow reflecting trays occupy the strip between the stair fans.
    middle = Polygon(
        [(-104.54, 7.22), (-81.24, 7.60), (-81.25, -5.56), (-103.98, -6.83)]
    )
    for i in range(3):
        f = (i + 0.5) / 3
        u = -81.4 - 23.0 * f
        z = SQUARE + 2.0 * i
        tray = middle.intersection(box(u - 3.87, -8, u + 3.87, 8))
        site.add(
            "#c3c0ac", sdk.extrude(tray, z - SQUARE + 0.66, SQUARE - 0.10), "pavement"
        )
        pool = tray.buffer(-0.35)
        site.add("#728e8b", sdk.extrude(pool, 0.045, z + 0.552), "pavement")
        for side in (-1, 1):
            rail_v = 0.30 + side * 6.1
            site.add(
                "#d5cec0", sdk.box(7.65, 0.33, 1.99, (u, rail_v, z + 1.01)), "pavement"
            )
        for j in range(7):
            site.add(
                "#9eaaa2",
                sdk.box(0.045, 9.2, 0.025, (u - 2.4 + j * 0.53, 0.34, z + 0.609)),
                "pavement",
            )
        # Slender weir face with fine broken streaks of water on each riser.
        if i:
            x = u + 3.80
            site.add(
                "#8fa7a1",
                sdk.box(0.13, 11.72, 1.94, (x + 0.04, 0.40, z - 0.39)),
                "pavement",
            )
            for j in range(19):
                site.add(
                    "#c1ccc0",
                    sdk.box(0.09, 0.055, 1.74, (x + 0.12, -5.22 + j * 0.61, z - 0.40)),
                    "pavement",
                )
    # The upper terrace needs a finished edge where it overlooks the steps.
    for side in (-1, 1):
        xy = np.array(
            [
                [-105.15, side * 8],
                [-103, side * 18],
                [-101, side * 25],
                [-95.4, side * 38],
            ]
        )
        site.rail(xy, np.full(len(xy), MUSEUM + 0.04), 0.88)

    for fan in (north, south):
        ys, west, east = fan_edges(fan)
        for v in np.arange(math.ceil(ys[0] / 8) * 8, ys[-1] - 1, 8):
            x = np.interp(v, ys, west) + 0.34
            site.add("#817a68", sdk.box(0.30, 0.78, 0.15, (x, v, MUSEUM + 0.06)))
            site.add(
                "#ead7b4", sdk.box(0.32, 0.57, 0.05, (x + 0.02, v, MUSEUM + 0.10)), 0.76
            )
            site.lights.append((x, v, MUSEUM, 8.4))
            site.stats["step_lamps"] += 1


def terrace_gardens(site, features):
    centre = box(71.6, -5.8, 101.3, 10.35)

    def interval(a, b):
        return box(71.6 + 29.7 * a, -35, 71.6 + 29.7 * b, 35)

    flight(site, centre, SQUARE, UPPER, interval, 30)
    for name in ("north_parterre", "south_parterre"):
        bed = features[name]
        ctr = bed.centroid.y
        # Gently sloping formal beds and clipped scrolls flank the central stair.
        height = lambda xy: (
            SQUARE + 0.15 + (UPPER - SQUARE) * np.clip((xy[:, 0] - 71.6) / 29.7, 0, 1)
        )
        floor(site, bed, height, "#83905d", 2)
        floor(site, bed.difference(bed.buffer(-0.36)), height, PALE, 2, 0.05)
        floor(
            site,
            bed.buffer(-0.65).difference(bed.buffer(-1.28)),
            height,
            "#4e6a45",
            2,
            0.20,
        )
        for u in (78.6, 90.5):
            t = np.linspace(-0.83 * math.pi, 1.20 * math.pi, 39)
            line = LineString(
                np.stack([u + 3.65 * np.cos(t), ctr + 2.04 * np.sin(t)], axis=-1)
            )
            floor(site, line.buffer(0.52).intersection(bed), height, "#516c41", 2, 0.32)
            for j in range(15):
                xy = np.array(
                    [u + site.rng.uniform(-2, 2), ctr + site.rng.uniform(-0.72, 0.72)]
                )
                bloom = sdk.scale(sdk.sphere(1, subdivisions=0), 0.24, 0.22, 0.12)
                site.add(
                    ("#b07969", "#d9b67d", "#b75f61")[j % 3],
                    sdk.translate(bloom, *xy, height(xy[None])[0] + 0.18),
                )
        site.stats["formal_beds"] += 1

    # Recessed lamps in the stone edging graze the risers, leaving the centre free.
    for u in (73.3, 80.6, 88.5, 96.6, 100.25):
        z = SQUARE + (UPPER - SQUARE) * (u - 71.6) / 29.7
        for v in (-5.87, 10.49):
            site.add(BRONZE, sdk.box(0.81, 0.28, 0.16, (u, v, z + 0.23)))
            site.add("#f3d3a2", sdk.box(0.58, 0.29, 0.067, (u, v, z + 0.26)), 0.76)
            site.lights.append((u, v, z, 8.8))
            site.stats["step_lamps"] += 1
    for y in (-16.4, -7.15, 7.15, 16.4):
        for side in (-1, 1):
            site.lights.append((-5.2 + side * 2.38, y + 0.4, SQUARE, 5.8))


def garden_edges(site):
    """Seats and shallow flower borders at the edge of the apron, keeping the centre open."""
    for u, v, rot in ((-52, -39, 32), (-40, -33, 30), (-25, -28, 0), (-42, 44, 8)):
        axis = np.array([math.cos(math.radians(rot)), math.sin(math.radians(rot))])
        normal = np.array([-axis[1], axis[0]])
        q = np.array([u, v])
        bed = affinity.rotate(
            box(u - 4.9, v - 0.86, u + 4.9, v + 0.86), rot, origin=(u, v)
        )
        site.add("#aba697", sdk.extrude(bed, 0.47, SQUARE), "pavement")
        site.add("#75684e", sdk.extrude(bed.buffer(-0.18), 0.06, SQUARE + 0.44))
        for off in np.linspace(-4.15, 4.15, 11):
            pos = q + axis * off + normal * site.rng.uniform(-0.12, 0.12)
            bush = sdk.scale(sdk.sphere(1, subdivisions=1), 0.65, 0.53, 0.38)
            site.add("#5d754e", sdk.translate(bush, *pos, SQUARE + 0.70), "leaves")
            for j in (-1, 1):
                # Small drifts of seasonal colour among the evergreen foliage.
                f = pos + normal * j * 0.38
                blossom = sdk.scale(sdk.sphere(1, subdivisions=0), 0.27, 0.18, 0.15)
                site.add(
                    "#bc8170" if off < 0 else "#ceb88c",
                    sdk.translate(blossom, *f, SQUARE + 0.83),
                )
        site.stats["planted_borders"] += 1
    for u, v in ((-3, -27.6), (-9, 26.2)):
        site.add("#b8af99", sdk.box(5.5, 4.7, 0.67, (u, v, SQUARE - 0.255)), "pavement")
        for dx in (-2.22, 2.22):
            for dy in (-1.65, 1.65):
                site.add(
                    "#914c36",
                    sdk.cylinder(0.145, 2.63, 12, (u + dx, v + dy, SQUARE + 0.07)),
                )
        site.add("#607566", sdk.box(4.92, 3.82, 0.32, (u, v, SQUARE + 2.63)))
        site.add(
            "#396e61",
            sdk.translate(
                shape_tile_roof(
                    4.85,
                    3.80,
                    1.03,
                    form="hip",
                    overhang=0.45,
                    upturn=0.31,
                    detail=1,
                    ridge_size=0.12,
                ),
                u,
                v,
                SQUARE + 2.83,
            ),
        )
        site.bench(np.array([u, v]), SQUARE + 0.10, (1, 0))
        site.add(LENS, sdk.cylinder(0.17, 0.07, 10, (u, v, SQUARE + 2.44)), 0.78)
        site.lights.append((u, v, SQUARE + 0.1, 5.5))
        site.stats["garden_shelters"] += 1


def plant_grounds(site, layout, driveways, walks, obstacles):
    g = site.g
    shapes = layout.shapes
    main = shapes["square"]
    north = shapes["north_park"].intersection(box(-80, 24, 120, 118))
    south = Polygon(
        [
            (-78, -53),
            (-40, -89),
            (39, -87),
            (100, -66),
            (107, -24),
            (62, -22),
            (30, -30),
            (-33, -31),
        ]
    )
    museum = Polygon(
        [(-147, 71), (-97, 67), (-75, 58), (-66, 51), (-78, 31), (-110, 46), (-132, 55)]
    )
    shoulders = unary_union([north, south, museum])
    protected = unary_union(
        [
            main.buffer(0.30),
            shapes["north_parterre"],
            shapes["south_parterre"],
            driveways.buffer(1),
            walks.buffer(0.85),
            obstacles,
        ]
    )
    shelters = box(-12.4, 23.3, -5.6, 29.2).union(box(-6.4, -30.5, 0.4, -24.7))
    land = shoulders.difference(protected.union(shelters))

    def earth(xy):
        return theatre.ground_height(g, layout.world(xy)) + 0.085

    floor(site, land, earth, "#6e7957", 3)
    rng = site.rng
    stems = []
    for x in np.arange(-145, 112, 8.8):
        for y in np.arange(-86, 115, 9.0):
            q = np.array([x, y]) + rng.uniform(-2.5, 2.5, 2)
            radius = rng.uniform(3.15, 5.55)
            p = Point(q)
            if not land.contains(p) or land.boundary.distance(p) < radius * 0.56:
                continue
            if any(np.linalg.norm(q - old) < 6.4 for old in stems):
                continue
            stems.append(q)
            site.tree(q, earth(q[None])[0], radius, int(rng.integers(0, 3)))
    for j in range(100):
        q = rng.uniform([-75, -81], [106, 104])
        if land.buffer(-1.0).contains(Point(q)):
            site.planting(q, earth(q[None])[0], rng.uniform(1.15, 2.0))
    return land


def approaches(site, layout, road):
    """Match the actual upper road profile, then climb the last few risers to the existing hall stairs."""
    poly = Polygon(
        np.vstack(
            [
                layout.local(road.xy + road.right * road.width / 2),
                layout.local(road.xy - road.right * road.width / 2)[::-1],
            ]
        )
    ).buffer(0)
    coords = layout.local(road.xy)
    order = np.argsort(coords[:, 1])

    def road_z(v):
        return np.interp(v, coords[order, 1], road.z[order])

    def approach_z(xy):
        u, v = xy.T
        mix = np.clip((u - 101) / 9, 0, 1)
        return UPPER + (road_z(v) + 0.07 - UPPER) * mix

    apron = box(101, -22.2, 138, 24.7).difference(poly)
    # Stairs start at the eastern kerb, leaving room for the pavement and the crossing.
    start, end = 129.1, 137.9
    void = box(start, -14.6, end, 17)
    floor(site, apron.difference(void), approach_z, STONE, 2)

    def interval(a, b):
        return box(start + (end - start) * a, -15, start + (end - start) * b, 18)

    flight(site, void, float(road_z(0)) + 0.07, HALL - 0.008, interval, 9)
    # A flat sill gently overlaps the hall's existing lowest riser.
    floor(site, box(end - 0.03, -14.6, 140.1, 17), level(HALL - 0.008), PALE, 2)
    for d in (-1, 1):
        for v in (d * 13.2, d * 18.9):
            q = np.array([106, v])
            site.add(BRONZE, sdk.cylinder(0.105, 0.81, 8, (*q, approach_z(q[None])[0])))
    return poly


def build(g, layout, network, obstacles):
    site = theatre.Site(g)
    site.rng = np.random.default_rng(195404)
    features = layout.shapes
    square = features["square"]
    granite(site, square)
    site.add("#a49b8b", sdk.extrude(square, 0.71, SQUARE - 0.716))
    museum_terrace(site, features)
    terrace_gardens(site, features)
    garden_edges(site)
    extent = box(-210, -118, 230, 134)
    block = Polygon(layout.world(extent.exterior.coords))
    roads = []
    paths = []
    upper_road = None
    for p in network.profiles:
        if p.way["tunnel"] or p.way["bridge"] or p.way["id"] in REPLACED:
            continue
        if not np.any(
            (p.xy[:, 0] > -3230)
            & (p.xy[:, 0] < -2690)
            & (p.xy[:, 1] > 220)
            & (p.xy[:, 1] < 560)
        ):
            continue
        line = LineString(layout.local(p.xy))
        (roads if p.motor else paths).append(line.buffer(p.width / 2, cap_style="flat"))
        if p.way["id"] == 59161401:
            upper_road = p
    approaches(site, layout, upper_road)
    built = unary_union(
        [layout.local_shape(obstacles.geometries[i]) for i in obstacles.query(block)]
    )
    drives = unary_union(roads)
    paths = unary_union(paths)
    plant_grounds(site, layout, drives, paths, built)

    # Furniture stays off the central sweep and the three openings of the gate.
    for u, v in [
        (-63, 26),
        (-63, -23),
        (-39, 36),
        (-41, -28),
        (-18, 19),
        (-18, -23),
        (10, 19),
        (11, -22),
        (36, 20),
        (35, -22),
        (61, 21),
        (61, -21),
    ]:
        globe_lamp(site, u, v, SQUARE)
        q = np.array([u + 2.3, v + (0.85 if v > 0 else -0.85)])
        site.bench(q, SQUARE, (1, 0))
    for v in (-31, 28):
        q = np.array([-110.0, v])
        globe_lamp(site, *q, MUSEUM, False)
    for v in (-19.4, 21.1):
        globe_lamp(site, 105, v, UPPER, False)
    site.sign(
        np.array([60.0, -18.5]),
        SQUARE,
        [-1.0, 0.0],
        "人民大礼堂",
        "PEOPLE’S AUDITORIUM",
    )
    site.sign(
        np.array([-62.0, 23.4]), SQUARE, [1.0, 0.0], "三峡博物馆", "THREE GORGES MUSEUM"
    )

    placements = []
    for u, v in (
        (-56, 9),
        (-47, -16),
        (-24, 8),
        (-11, 2),
        (2, 11),
        (19, -7),
        (46, 4),
        (62, -14),
        (-55, -28),
        (32, 26),
        (-29, 34),
    ):
        for j in range(int(site.rng.integers(2, 5))):
            q = np.array([u, v]) + site.rng.uniform(-1.8, 1.8, 2)
            if square.contains(Point(q)):
                placements.append(q)
    theatre.visitors(site, placements, level(SQUARE))
    theatre.visitors(
        site, [(-111, -17), (-112, -16), (-110, 13), (-112, 12)], level(MUSEUM + 0.04)
    )
    site.stats["mapped_square_m2"] = round(square.area)
    meshes, stats, lights, signs, _ = site.finish()
    for m, _, _ in meshes:
        verts = m.vertices.copy()
        verts[:, :2] = layout.world(verts[:, :2])
        m.vertices = verts
    for s in signs:
        s["xy"] = layout.world(s["xy"]).round(3).tolist()
        s["front"] = (np.asarray(s["front"]) @ layout.axes).round(5).tolist()
    return meshes, stats, layout.world(lights).round(2).tolist(), signs
