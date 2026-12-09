"""Hongyadong's Jiabin Road viaduct and the Hongya Dicui ravine, in local metres."""

import numpy as np
import trimesh
from shapely import STRtree, points, polygons
from shapely.affinity import affine_transform
from shapely.geometry import Polygon

from .. import sdk
from . import hongya_dicui

# The long axis follows the OSM footprint towards Qiansimen Bridge. v increases riverwards.
ORIGIN = np.array([-357.35232, 444.75831])
U = np.array([0.94021185, 0.34059020])
V = np.array([-U[1], U[0]])
LANDMARK_DATUM = 197.87
CARRIAGEWAYS = {672167672, 831047009, 831047010, 176330516}
PAVEMENTS = {1416968840, 1416968841, 1416968842, 1416968845, 1416968869}
UPPER_STATIONS = np.array([-104, -75, -50, -24, 0, 32, 50, 78, 101])


def xy(u, v):
    return ORIGIN + np.asarray(u)[..., None] * U + np.asarray(v)[..., None] * V


def street_height(u):
    """Relative height of the inner kerb along the modelled, sloping frontage."""
    return 6.32 - 0.082 * u


def upper_street(u):
    """Cangbai Road profile, relative to the landmark datum, sampled along the upper kerb."""
    return np.interp(
        u,
        UPPER_STATIONS,
        [60.2, 58.4, 57.5, 54.8, 52.1, 50.7, 51.0, 52.9, 52.4],
    )


def bearing_height(u, v):
    """The rear of each gallery bears on rock; the riverward bays bridge the falling slope."""
    u, v = np.broadcast_arrays(u, v)
    street = street_height(u)
    benches = [-40, -31, -25, -22, -17, -12, -9, -5, -1, 2, 5, 8, 11, 14, 17, 30]
    levels = [
        46.5,
        46.2,
        45.8,
        38.7,
        37.4,
        31.5,
        31.1,
        23.6,
        23.2,
        19.5,
        19.0,
        13.8,
        13.35,
        7.2,
        6.7,
        4.2,
    ]
    ripple = 0.35 * np.sin(u * 0.19) + 0.22 * np.sin(u * 0.41 + v * 0.10)
    crest = (upper_street(u) - 47.1) * np.clip((-v - 13) / 13, 0, 1)
    toe = (street - 6.32) * np.clip((v - 5) / 11, 0, 1)
    return (
        np.interp(v + ripple, benches, levels)
        + crest
        + toe
        + 0.30 * np.sin(u * 0.23 + v * 0.07)
    )


def grade_dicui_walk(profiles, members):
    """Lay the access sidewalk on Jiabin Road's solved grade through the courtyard entrance."""
    main = next((p for p in profiles if p.way["id"] == 831047039), None)
    walk = next((p for p in profiles if p.way["id"] == 1416968844), None)
    if main is None or walk is None:
        return
    u = (walk.xy - ORIGIN) @ U
    station = (main.xy - ORIGIN) @ U
    order = np.argsort(station)
    kerb = np.interp(u, station[order], main.z[order]) + 0.175
    blend = np.clip(np.minimum((u + 225) / 18, (-113 - u) / 7), 0, 1)
    level = walk.z * (1 - blend) + kerb * blend
    for node, i in walk.refs:
        others = [p.z[j] for p, j in members.get(node, ()) if p is not walk]
        if others:
            level[i] = min(others)
    walk.z[blend > 0] = level[blend > 0]


def constrain_viaduct(p):
    """Both carriageways and mapped footways occupy one physical deck above the bank."""
    way = p.way["id"]
    if way in (59146722, 1416968847):
        u = (p.xy - ORIGIN) @ U
        within = np.flatnonzero((u >= -100) & (u <= 101))
        deck = LANDMARK_DATUM + upper_street(u) + (0.16 if way == 1416968847 else 0.0)
        p.deck_grades.update((int(i), float(deck[i])) for i in within)
        return
    if way not in CARRIAGEWAYS | PAVEMENTS:
        return
    station = (p.xy - ORIGIN) @ U
    # The west end of the lower forecourt meets the service road under the viaduct.
    # Leave the descending approach to the graph's crossing and shared-node constraints.
    west = -76 if way == 1416968840 else -100
    within = np.flatnonzero((station >= west) & (station <= 102))
    height = LANDMARK_DATUM + street_height(station)
    if way in PAVEMENTS:
        height += 0.18
    p.deck_grades.update((int(i), float(height[i])) for i in within)


def viaduct_supports(g):
    """Transverse concrete pier caps, paired riverward legs and the deck soffit."""
    concrete = (0.54, 0.54, 0.505)
    dark = (0.41, 0.42, 0.40)
    parts = []
    for u in np.arange(-95.0, 98.0, 17.5):
        top = LANDMARK_DATUM + street_height(u) - 1.28
        a, b = xy(u, 39.4), xy(u, 58.6)
        parts.append(
            (sdk.beam((*a, top - 0.46), (*b, top - 0.46), 1.46, 0.96), concrete, 0)
        )
        for v in (42.3, 56.5):
            point = xy(u, v)
            base = float(g.z(*point)[0]) - 0.65
            if top - base < 1.6:
                continue
            parts.append(
                (sdk.cylinder(0.79, top - base, 12, (*point, base)), concrete, 0)
            )
            pad = sdk.rotate_z(sdk.box(2.30, 2.24, 0.75), 19.91)
            parts.append((sdk.translate(pad, *point, base + 0.50), dark, 0))
    for a, b in zip((-98.0, 0.0), (0.0, 98.0)):
        levels = [LANDMARK_DATUM + street_height(u) - 1.27 for u in (a, b)]
        vertices = [
            (*xy(u, v), h) for u, h in zip((a, b), levels) for v in (39.6, 58.3)
        ]
        mesh = trimesh.Trimesh(
            vertices=vertices, faces=[(0, 1, 3), (0, 3, 2)], process=False
        )
        parts.append((mesh, dark, 0))
    return parts


def graded_rim(g, terrain, bounds=None):
    """Sample the actual graded DEM triangles on the small Hongya site, including the approach cuttings."""
    if terrain is None:
        return lambda q: g.z(*np.atleast_2d(q).T)
    vertices, faces = terrain[:2]
    if bounds is None:
        centre = xy(-120.0, 12.0)
        bounds = np.r_[centre - 55, centre + 55]
    triangles = vertices[faces]
    around = np.all(triangles[:, :, :2].min(axis=1) <= bounds[2:], axis=1)
    around &= np.all(triangles[:, :, :2].max(axis=1) >= bounds[:2], axis=1)
    nearby = triangles[around]
    normals = np.cross(nearby[:, 1] - nearby[:, 0], nearby[:, 2] - nearby[:, 0])
    valid = abs(normals[:, 2]) > 1.0e-7
    nearby, normals = nearby[valid], normals[valid]
    index = STRtree(polygons(nearby[:, :, :2]))

    def sample(q):
        q = np.atleast_2d(q)
        z = g.z(*q.T)
        at, face = index.query(points(q), predicate="intersects")
        origin, n = nearby[face, 0], normals[face]
        z[at] = (
            origin[:, 2] - np.sum((q[at] - origin[:, :2]) * n[:, :2], axis=1) / n[:, 2]
        )
        return z

    return sample


class DicuiSquare:
    """The level entrance court, plunge pool and return stair share the same rock cutting."""

    # Each reversal climbs inland to the next shelf, instead of stacking flights at the same toe.
    turns = np.array([[-132.8, 23.5], [-126.1, 20.3], [-132.8, 16.4], [-126.2, 12.7], [-131.25, 9.5]])
    width = 1.82

    def __init__(self, rim, upper, road):
        if road is None:
            self.kerb = np.array(
                [
                    [-135, 35.3],
                    [-131, 32.5],
                    [-127.6, 30.1],
                    [-123.4, 27.4],
                    [-120.3, 25.1],
                    [-117.3, 24.7],
                    [-114.4, 24.3],
                    [-110.4, 26.0],
                    [-106, 27.8],
                ]
            )
            self.street_z = rim(xy(*self.kerb.T)) + 0.09
        else:
            side = np.sign(road.right @ V)
            edge = road.xy - road.right * (side * road.width / 2)[:, None]
            uv = (edge - ORIGIN) @ np.column_stack([U, V])
            near = (uv[:, 0] > -152) & (uv[:, 0] < -94) & (uv[:, 1] > 17) & (uv[:, 1] < 42)
            index = np.flatnonzero(near)
            index = index[np.argsort(uv[index, 0])]
            self.kerb, self.street_z = uv[index], road.z[index] + 0.09
        self.floor = np.interp(-131.0, self.kerb[:, 0], self.street_z) + 0.065
        self.levels = np.linspace(self.floor, upper, len(self.turns))
        self.pool = self.floor - 0.47

    def grade(self, rows):
        uv = (rows[:, :, :2] - ORIGIN) @ np.column_stack([U, V])
        u, v = uv[:, :, 0], uv[:, :, 1]
        height = rows[:, :, 2]

        def cut(target, weight):
            height[:] += np.minimum(0, target - height) * np.clip(weight, 0, 1)

        edge = np.minimum((u + 135.0) / 1.2, (-105.0 - u) / 2.5)
        apron = np.minimum.reduce([edge, (v - 11.8) / 4.0, (33.2 - v) / 1.5])
        # Keep the natural shoulder beneath the stairs west of the catch basin.
        shoulder = np.clip((u + 128.0) / 2.0, 0, 1) + np.clip((v - 20.0) / 3.0, 0, 1)
        cut(self.floor - 0.32, np.minimum(apron, shoulder))
        basin = np.minimum.reduce(
            [(u + 127.3) / 1.5, (-113.8 - u) / 1.5, (v - 7.4) / 3.3, (21.5 - v) / 2.5]
        )
        cut(self.pool - 0.77, basin)
        # The platform bridges the water rather than resting on the tiled apron.
        inlet = np.minimum.reduce([(u + 125.1) / 0.7, (-114.8 - u) / 0.65,
                                   (v - 15.0) / 1.2, (23.15 - v) / 0.8])
        cut(self.pool - 0.60, inlet)
        # The cliff grid must also clear the curved, descending service lane.
        kerb = np.interp(u, self.kerb[:, 0], self.kerb[:, 1])
        road = np.interp(u, self.kerb[:, 0], self.street_z)
        # Cap terrain at the underside of every approach tread, including the
        # long east flight where the street lies well below the level court.
        run = np.maximum(1.0, abs(self.floor - road) * 2.0 + 0.46)
        progress = np.clip((v - kerb + run + .055) / run, 0, 1)
        apron_z = self.floor + 0.042 + (road - self.floor - 0.042) * progress
        curb_cut = np.minimum.reduce([edge, (v - kerb + run + .75) / .62, (33.2 - v) / 1.2])
        cut(apron_z - 0.36, curb_cut)
        lane = np.minimum.reduce([edge, (v - kerb + 0.65) / 0.60,
                                  (kerb + 4.8 - v), (33.2 - v) / 1.2])
        cut(road - 0.34, lane)
        for i, (a, b) in enumerate(zip(self.turns, self.turns[1:])):
            d = b - a
            t = np.clip(((uv - a) @ d) / (d @ d), 0, 1)
            distance = np.linalg.norm(uv - a - t[..., None] * d, axis=2)
            level = self.levels[i] + t * (self.levels[i + 1] - self.levels[i])
            bearing = np.clip((2.15 - distance) / 0.95, 0, 1) * np.clip(edge, 0, 1)
            rough = 0.10 * np.sin(u * 2.6 + v * 0.37)
            height[:] += bearing * (level - 0.38 + rough - height)

    def build(self, decor, water, metadata):
        floor, pool = self.floor, self.pool
        neutral = ("#9d9e97", "#939892", "#a4a69d", "#91948d", "#9b9c94")
        angle = np.degrees(np.arctan2(U[1], U[0]))

        def add(mesh, color, glow=0.13):
            decor.append((mesh, sdk.hex_color(color), glow))

        def block(u, v, w, d, bottom, top, color, glow=0.13):
            unit = sdk.rotate_z(sdk.box(w, d, top - bottom), angle)
            add(sdk.translate(unit, *xy(u, v), (top + bottom) / 2), color, glow)

        # The southern edge of OSM way 809713506 curves into the cliff. Size the
        # turnout from the solved kerb and join it along its entire frontage.
        us = np.linspace(-133.75, -106.8, 32)
        near_v = np.interp(us, self.kerb[:, 0], self.kerb[:, 1]) - 0.055
        road_z = np.interp(us, self.kerb[:, 0], self.street_z)
        transition = np.maximum(1.0, np.abs(floor - road_z) * 2.0 + 0.46)
        rear = [
            (-133.75, 22.6),
            (-132.4, 22.6),
            (-126.2, 18.65),
            (-125.7, 18.6),
            (-116.3, 18.6),
            (-114.4, 16.8),
            (-109.1, 16.8),
            (-106.8, 19.6),
        ]
        back_v = np.interp(us, *np.asarray(rear).T)
        transition = np.minimum(transition, np.maximum(0.45, near_v - back_v - 0.65))
        inner_v = near_v - transition
        boundary = [*rear, *zip(us[::-1], inner_v[::-1])]
        cove = Polygon([(-124.48, 15), (-115.4, 15), (-115.4, 22.65), (-124.48, 22.65)])
        # Keep a clear walking strip even when a standalone preview derives the kerb from the DEM.
        inside_walk = Polygon([(us[0], -40), (us[-1], -40), *zip(us[::-1], inner_v[::-1] - 1.15)])
        pavement = Polygon(boundary).difference(cove.intersection(inside_walk))
        to_world = [U[0], V[0], U[1], V[1], *ORIGIN]
        foundation_z = min(floor - 3.0, road_z.min() - 1.0)
        add(
            sdk.extrude(affine_transform(pavement, to_world), floor + 0.005 - foundation_z, foundation_z),
            "#807c70",
        )
        # Stagger the paving to avoid a regular grid of uninterrupted seams.
        lower, upper = pavement.bounds[1::2]
        light_uv = np.array([*hongya_dicui.PLATFORM_LIGHTS, [-127.6, 26.0], [-108.3, 21.3]])
        for k, y in enumerate(np.arange(lower, upper, 0.98)):
            for j, x in enumerate(np.arange(-136.0 + (k % 2) * 0.93, -105, 1.86)):
                slab = Polygon(
                    [
                        (x + 0.026, y + 0.020),
                        (x + 1.834, y + 0.020),
                        (x + 1.834, y + 0.960),
                        (x + 0.026, y + 0.960),
                    ]
                ).intersection(pavement)
                if slab.area > 0.05:
                    distance = np.min(np.sum((light_uv - [x + 0.93, y + 0.48]) ** 2, axis=1))
                    spill = 0.17 + 0.32 * np.exp(-distance / 10.5)
                    add(sdk.extrude(affine_transform(slab, to_world), 0.042, floor), neutral[(j * 7 + k * 3) % 5], spill)

        def front_row(t, z):
            q = xy(us, (1 - t) * inner_v + t * near_v)
            return np.column_stack([q, np.broadcast_to(z, len(us))])

        def band(a, b, color):
            n = len(a)
            j = np.arange(n - 1)
            f = np.vstack(
                [np.column_stack([j, j + 1, n + j + 1]), np.column_stack([j, n + j + 1, n + j])]
            )
            add(sdk.mesh_from(np.vstack([a, b]), f), color)

        # Shallow stone treads run out into an almost level entry at the west end.
        for j in range(10):
            t, tt = j / 10, (j + 1) / 10
            z0 = (1 - t) * (floor + 0.042) + t * road_z
            z1 = (1 - tt) * (floor + 0.042) + tt * road_z
            band(front_row(t, z0), front_row(tt, z0), "#a29e90")
            band(front_row(tt, z0), front_row(tt, z1), "#918c7c")
            # A narrow pale nosing and staggered joints distinguish individual
            # sandstone treads from the darker wet approach below the falls.
            band(front_row(tt - 0.017, z0 + 0.012), front_row(tt - 0.004, z0 + 0.012), "#c2bba5")
            tread_back, tread_front = front_row(t, z0 + 0.013), front_row(tt, z0 + 0.013)
            for i in range(1 + (j % 2), len(us) - 1, 2):
                edge = np.vstack([tread_back[i], tread_front[i]])
                band(edge, edge + [*(U*.030),0], "#827e70")
        # A flush stone drain traces the last tread and leaves the street-level entrance clear.
        lower_tread = 0.1 * (floor + 0.042) + 0.9 * road_z + 0.016
        band(front_row(0.924, lower_tread), front_row(0.962, lower_tread), "#666b65")
        for i in (0, -1):
            a = xy(us[i], inner_v[i])
            b = xy(us[i], near_v[i])
            band(
                np.array([[*a, floor], [*b, road_z[i]]]),
                np.array([[*a, foundation_z], [*b, foundation_z]]),
                "#8d897c",
            )
        for u, v in light_uv:
            block(u, v, 0.44, 0.30, floor + 0.044, floor + 0.13, "#66685c")
            block(u, v, 0.33, 0.21, floor + 0.13, floor + 0.155, "#f1cb85", 0.86)
        entrance = np.argmin(abs(us + 131))
        # Waterfalls meet this shallow catch basin. The water plane is distinct from the apron.
        lip = [
            (-126.05, 19.7),
            (-125.2, 16.25),
            (-122.25, 15.1),
            (-118.6, 15.5),
            (-115.5, 16.95),
            (-114.7, 20.45),
            (-116.5, 26.1),
            (-124.45, 26.1),
        ]
        lip = [(u, v - 4) for u, v in lip]
        ring = np.array([xy(*p) for p in lip])
        add(sdk.extrude(Polygon(ring), 0.62, pool - 0.83), "#535f56", 0.10)
        centre = np.r_[xy(-120.6, 15.1), pool]
        first = len(water[0])
        water[0].extend([centre, *[np.r_[p, pool] for p in ring]])
        water[2].extend([[0.39, 0.54, 0.49]] * (len(ring) + 1))
        for k in range(len(ring)):
            water[1].append([first, first + k + 1, first + 1 + (k + 1) % len(ring)])
        for a, b in zip(lip[4:], lip[5:]):
            add(sdk.beam((*xy(*a), pool + 0.14), (*xy(*b), pool + 0.14), 0.21, 0.24), "#827f71")
        # Treads lie on the sculpted rock. Short turn landings follow the hill towards the lookout.
        for i, (a, b) in enumerate(zip(self.turns, self.turns[1:])):
            lo, hi = self.levels[i : i + 2]
            length = np.linalg.norm(b - a)
            direction = (b - a) / length
            side = np.array([-direction[1], direction[0]])
            # The low side of each flight faces the river.
            if side[1] < 0:
                side = -side
            inset = 0.69
            start, end = a + direction * inset, b - direction * inset
            steps = int(np.ceil((hi - lo) / 0.172))
            chain = np.linspace(start, end, steps + 1)

            def edge(point, offset):
                return xy(*(point + side * offset))

            for j, (c, d) in enumerate(zip(chain, chain[1:])):
                z = lo + (j + 1) * (hi - lo) / steps
                ring = Polygon(
                    [
                        edge(c, -self.width / 2),
                        edge(d, -self.width / 2),
                        edge(d, self.width / 2),
                        edge(c, self.width / 2),
                    ]
                )
                add(sdk.extrude(ring, 0.69, z - 0.69), "#8b8476", 0.15)
                add(
                    sdk.extrude(ring.buffer(0.032, join_style=2), 0.10, z - 0.095),
                    neutral[(j + i) % 5],
                    0.17,
                )
            for t in np.linspace(0, 1, 5):
                pt = edge(start * (1 - t) + end * t, self.width * 0.47)
                add(sdk.cylinder(0.056, 0.91, 8, (*pt, lo + t * (hi - lo))), "#6a695c")
            add(
                sdk.beam(
                    (*edge(start, self.width * 0.47), lo + 0.91),
                    (*edge(end, self.width * 0.47), hi + 0.91),
                    0.097,
                    0.089,
                ),
                "#796f58",
            )
        for point, z in zip(self.turns, self.levels):
            block(*point, 2.03, 1.84, z - 0.72, z, "#9b9789", 0.16)
            block(*point, 0.27, 0.23, z + 0.012, z + 0.044, "#e3bf85", 0.76)
        forecourt = hongya_dicui.forecourt(decor, self)
        if metadata is not None:
            metadata["courtLamps"] = [[*xy(u, v), floor + 0.17] for u, v in light_uv]
            metadata["square"] = {
                "name": "滴翠广场",
                "forecourt": forecourt,
                "area": round(pavement.union(Polygon(hongya_dicui.PLATFORM_OUTLINE)).area, 1),
                "floor": floor,
                "pool": pool,
                "upperLanding": float(self.levels[-1]),
                "entrance": [*xy(us[entrance], near_v[entrance]), road_z[entrance]],
                "inlet": [*xy(-120.7, 14.38), pool],
            }


def ravine(g, terrain=None, metadata=None, road=None):
    """Recessed rock, planted shelves and small wet channels below OSM waterfall node 4143911790."""
    rng = np.random.default_rng(4143911790)
    lip = np.array([-120.89, -4.47])
    u = np.linspace(-135.0, -105.0, 32)
    v = np.array(
        [
            -10.0,
            -6.0,
            -4.47,
            -3.5,
            -0.8,
            0.7,
            4.9,
            6.4,
            11.0,
            12.6,
            16.2,
            17.6,
            21.8,
            23.0,
            26.7,
            27.9,
            31.0,
            33.2,
        ]
    )
    drop = np.array(
        [
            -2.8,
            -0.65,
            0.0,
            0.60,
            1.25,
            6.1,
            6.55,
            11.0,
            11.8,
            15.65,
            16.1,
            18.9,
            19.3,
            21.45,
            21.85,
            23.6,
            23.72,
            25.5,
        ]
    )
    left = np.clip((u - u[0]) / 4.3, 0, 1)
    right = np.clip((u[-1] - u) / 4.3, 0, 1)
    weight = np.minimum(left, right)
    rim = graded_rim(g, terrain)
    crest = float(g.z(*xy(*lip))[0])
    toe = float(rim(xy(lip[0], 31.0))[0])
    drop *= (crest - toe - 0.36) / drop[-2]
    rows = []
    for i, (y, d) in enumerate(zip(v, drop)):
        bend = (
            1.22 * np.sin(u * 0.39 + i * 0.11)
            + 0.64 * np.sin(u * 0.66 - i * 0.12)
            + 0.39 * np.sin(u * 0.23 + i * 0.25)
        )
        # Keep shelf edges coherent across neighbouring columns and meet the DEM at the full rim.
        blend = weight * min(1.0, i / 2, (len(v) - 1 - i) / 2)
        q = xy(u, y + bend * blend)
        dem = rim(q)
        rough = 0.41 * np.sin(u * 0.71 + i * 0.5) + 0.32 * np.sin(u * 0.37 - i * 0.7)
        # Faulted sandstone follows the wet cleft; neighbouring shoulders break the shelf at different heights.
        fault = 0.85 * np.tanh((u + 128.0 + 0.85 * np.sin(i * 0.48)) * 1.95) - 0.73 * np.tanh(
            (u + 115.0 + 0.65 * np.cos(i * 0.33)) * 2.1
        )
        ledge = crest - d - 0.10 * (u - lip[0]) + rough + fault
        rows.append(np.column_stack([q, dem + blend * (ledge - dem)]))
    rows = np.asarray(rows)
    old_lookout = np.interp(-130.6, u, rows[8, :, 2]) + 0.59
    court = DicuiSquare(rim, old_lookout, road)
    # Refine between the existing ledges so the thin diagonal treads bear on continuous sandstone.
    divisions = 8
    t = np.arange(divisions) / divisions
    slices = rows[:-1, None] + t[None, :, None, None] * (rows[1:, None] - rows[:-1, None])
    stone_rows = np.concatenate([slices.reshape(-1, len(u), 3), rows[-1:]])
    court.grade(stone_rows)
    hongya_dicui.stone_profile(stone_rows, crest, court)
    rows = stone_rows[::divisions]
    boundary = np.vstack([rows[0, :, :2], rows[1:, -1, :2], rows[-1, -2::-1, :2], rows[-2:0:-1, 0, :2]])
    surface = []
    colors = []
    for i in range(len(stone_rows)-1):
        for j in range(len(u)-1):
            a,b,c,d=stone_rows[i,j],stone_rows[i,j+1],stone_rows[i+1,j+1],stone_rows[i+1,j]
            steep = abs(d[2]-a[2])/max(.10,np.linalg.norm(d[:2]-a[:2])) > 1.5
            damp = np.exp(-((u[j]-lip[0]-1.3*np.sin(i*.12))/4.1)**2)
            sandstone = np.array([0.57, 0.54, 0.485]) if steep else np.array([0.440, 0.446, 0.364])
            base = sandstone * (1 - 0.19 * damp)
            for tri in ((a, b, c), (a, c, d)):
                surface.extend(tri)
                colors.extend([base * rng.uniform(0.87, 1.095)] * 3)
    # A narrow buried return seals the detailed rock to the adjoining terrain even at an open road cutting.
    edge = np.vstack([rows[0], rows[1:, -1], rows[-1, -2::-1], rows[-2:0:-1, 0]])
    for a, b in zip(edge, np.roll(edge, -1, axis=0)):
        foot_a, foot_b = a.copy(), b.copy()
        foot_a[2] -= 9.0
        foot_b[2] -= 9.0
        surface.extend([a, b, foot_b, a, foot_b, foot_a])
        colors.extend([[0.414, 0.39, 0.341]] * 6)
    rock = [
        np.asarray(surface),
        np.arange(len(surface)).reshape(-1, 3),
        np.asarray(colors),
        np.full(len(surface), 0.075),
    ]

    def on_row(x, k):
        return np.array([np.interp(x, u, axis) for axis in rows[k].T])

    decor = []
    # Loose sandstone blocks and low shrubs collect beside the flow and on the wider benches.
    for k in (2, 6, 8, 10, 12, 14, 16):
        for j in range(14):
            x = rng.uniform(u[1] + 0.4, u[-2] - 0.4)
            if k >= 10 or (k >= 6 and x < -126.5):
                continue
            if abs(x - lip[0]) < (5.2 if k >= 6 else 3.0):
                continue
            p = on_row(x, k)
            shrub = j % 3 != 0
            size = rng.uniform(0.43, 0.96)
            piece = sdk.sphere(1, subdivisions=1)
            piece.vertices *= rng.uniform(0.80, 1.17, (len(piece.vertices), 1))
            piece.apply_scale([size * 1.13, size * 0.88, size * (0.78 if shrub else 0.51)])
            piece.apply_translation(p + [0, 0, 0.21 if shrub else 0.05])
            tone = rng.uniform(0.82, 1.10)
            color = np.array([0.295, 0.388, 0.224] if shrub else [0.405, 0.38, 0.323]) * tone
            decor.append((piece, color, 0.075 if shrub else 0.055))
    # Ferns and climbing foliage spill over the fractured shelves. One mesh holds the individual pointed leaflets.
    leaves, leaf_faces = [], []
    for k in (2, 4, 6, 8, 10, 12, 14):
        for j in range(12):
            x = rng.uniform(u[2], u[-3])
            if k >= 10 or (k >= 6 and x < -126.5) or abs(x - lip[0]) < (5.2 if k >= 6 else 3.0):
                continue
            base = on_row(x, k) + np.r_[V * 0.16, 0.10]
            for n in range(7):
                angle = rng.uniform(0, 2 * np.pi)
                tangent = U * np.cos(angle) + V * np.sin(angle)
                perp = np.r_[-tangent[1], tangent[0], 0.0]
                size = rng.uniform(0.35, 1.16)
                for level in range(1, 7):
                    t = level / 7.0
                    mid = base + np.r_[tangent * size * t, size * (0.45 * np.sin(t * np.pi) - 0.48 * t * t)]
                    for sign in (-1, 1):
                        tip = mid + sign * perp * size * 0.27 * (1 - 0.72 * t) + np.r_[tangent * 0.17, 0.07]
                        width = np.r_[tangent * 0.054, 0.0]
                        n0 = len(leaves)
                        leaves.extend([mid - width, mid + width, tip])
                        leaf_faces.append((n0, n0 + 1, n0 + 2))
    decor.append(
        (trimesh.Trimesh(vertices=leaves, faces=leaf_faces, process=False), (0.265, 0.375, 0.228), 0.17)
    )
    surface_at = graded_rim(g, rock)
    water_pos, water_faces, water_col = hongya_dicui.waterfall(surface_at, court.pool)
    court.build(decor, (water_pos, water_faces, water_col), metadata)
    hongya_dicui.landmarks(decor, rock, surface_at, court, metadata)
    water = [np.array(water_pos), np.array(water_faces), np.array(water_col), np.zeros(len(water_pos))]
    return Polygon(boundary), rock, decor, water
