"""The two drops, pavilions and sculpture seen from the first-floor Dicui Square."""

from itertools import pairwise

import numpy as np

from .. import sdk
from . import hongya_frontage as site


def point(u, v, z):
    return np.r_[site.xy(u, v), z]


def stone_profile(rows, crest, court):
    uv = (rows[:, :, :2] - site.ORIGIN) @ np.column_stack([site.U, site.V])
    u, v = uv[:, :, 0], uv[:, :, 1]
    floor = court.floor
    # Two nearly vertical faces separated by the dry shelf carrying the sculpture.
    # Preserve the surveyed rim on every side and the return stairs to the west.
    shelf = min(floor + 6.35, court.levels[-1] - 8.0)
    heights = [
        crest + 0.6,
        crest + 0.2,
        crest,
        crest - 0.7,
        crest - 1.2,
        floor + 13.8,
        floor + 12.7,
        floor + 9.1,
        shelf + 1.05,
        shelf + 0.40,
        shelf + 0.03,
        shelf,
        shelf - 0.55,
        floor + 0.35,
        court.pool - 0.45,
        court.pool - 0.58,
    ]
    stations = [-8, -5, -3.6, -2.2, -0.8, 0.75, 2.4, 3.5, 5.2, 6.5, 7.9, 8.9, 9.55, 11.15, 12.8, 15.5]
    seam = 0.28 * np.sin(u * 1.16) + 0.22 * np.cos(u * 0.72)
    elevation = np.interp(v + seam, stations, heights)
    elevation += 0.18 * np.sin(u * 2.4 + np.floor(v * 1.5) * 0.35)
    width = np.minimum((u + 129.4) / 2.9, (-111.5 - u) / 3.2)
    ratio = np.clip(np.minimum.reduce([width, (v + 10) / 3, (16 - v) / 2.3]), 0, 1)
    rows[:, :, 2] += ratio * (elevation - rows[:, :, 2])


def waterfall(surface, pool):
    """Sample both edges of every ribbon on the final triangles, including the lower apron."""
    vertices, faces, colors = [], [], []

    def curtain(u0, v0, v1, start_width, end_width, n, plunge):
        v = np.linspace(v0, v1, 78)
        t = (v - v0) / (v1 - v0)
        for j in range(n):
            s = (j + 0.5) / n - 0.5
            width = start_width * (1 - t) + end_width * t
            flow = u0 + s * width + (0.19 * np.sin(t * 5.1 + j * 0.13) + 0.10 * np.sin(v * 1.6 + j * 0.23))
            # Only the splash fan flares out beyond the rock lip.
            drift = 0.27 + (0.38 if plunge else 0.22) * np.sin(np.pi * t)
            half = (width / n) * (0.48 + 0.08 * np.sin(v * 0.75 + j))
            edges = []
            for direction in (-1, 1):
                uv = site.xy(flow + half * direction, v)
                z = np.maximum(pool + 0.048, surface(uv) + 0.16)
                pts = np.column_stack([uv + drift[:, None] * site.V, z])
                if plunge:
                    pts[-1] = point(
                        flow[-1] + direction * half[-1], 14.38 + 0.34 * np.sin(j * 1.32), pool + 0.035
                    )
                edges.append(pts)
            idx = len(vertices)
            verts = np.stack(edges, axis=1).reshape(-1, 3)
            vertices.extend(verts)
            tone = 0.68 + 0.28 * (0.5 + 0.5 * np.sin(j * 2.71))
            colors.extend([[tone * 0.88, tone * 0.97, tone]] * len(verts))
            for k in range(0, len(verts) - 2, 2):
                a = idx + k
                faces.extend([(a, a + 1, a + 3), (a, a + 3, a + 2)])

    curtain(-120.65, -4.6, 8.55, 3.5, 3.9, 23, False)
    curtain(-120.82, 8.95, 14.38, 8.85, 9.5, 37, True)
    return vertices, faces, colors


def garden_lights(decor, surface):
    """Aim recessed luminaires at three broadleaf trees on the ravine shoulders."""
    lamps = []
    for k, (u, v, height) in enumerate([(-111.8, 1.4, 4.6), (-109.9, 10.2, 3.7), (-131.7, -1.8, 4.3)]):
        z = float(surface(site.xy(u, v))[0])
        foot = point(u, v, z - 0.12)
        fork = foot + [0, 0, height * 0.53]
        decor.append((sdk.tube([foot, fork], 0.115, 9), sdk.hex_color("#776551"), 0.12))
        for j in range(5):
            angle = j * 2.40 + k * 0.78
            tip = fork + [1.18 * np.cos(angle), 1.18 * np.sin(angle), height * (0.38 + 0.11 * np.sin(angle))]
            decor.append((sdk.tube([fork, tip], 0.067, 7), sdk.hex_color("#79664e"), 0.14))
            crown = sdk.sphere(1, subdivisions=2)
            crown.vertices *= (1 + 0.10 * np.sin(crown.vertices @ [17, 8, 11] + j))[:, None]
            crown.apply_scale([1.31, 1.24, 1.06])
            decor.append(
                (sdk.translate(crown, *tip), sdk.hex_color(("#597948", "#678653", "#507148")[j % 3]), 0.16)
            )
        lamp_xy = site.xy(u + 0.20, v + 1.42)
        centre = np.r_[lamp_xy, surface(lamp_xy)[0] + 0.10]
        target = fork + [0, 0, 1.2]
        direction = target - centre
        direction /= np.linalg.norm(direction)
        decor.append(
            (
                sdk.tube([centre - 0.10 * direction, centre + 0.14 * direction], 0.17, 12),
                sdk.hex_color("#574f41"),
                0.15,
            )
        )
        lens = centre + 0.16 * direction
        decor.append((sdk.tube([lens, lens + 0.018 * direction], 0.125, 12), sdk.hex_color("#ffe4b4"), 0.88))
        lamps.append({"at": lens.round(3).tolist(), "aim": target.round(3).tolist()})
    return lamps


def cliff_garden(decor, surface):
    """Clinging foliage descends the shoulders; the stream and the stone steps stay open."""
    rng = np.random.default_rng(1042)
    leaves = [[] for _ in range(5)]
    palette = ["#526e3e", "#597e46", "#709155", "#6a864c", "#486b43"]

    def leaf(start, mid, tip, half_width, tone):
        # A folded blade reads from either side and casts a fine broken shadow onto the rock.
        cross = site.U * half_width
        left, right = mid + np.r_[cross, 0], mid - np.r_[cross, 0]
        leaves[tone].append([start, left, mid + [0, 0, 0.07], right, tip])

    shoulders = [
        (-132.8, -0.9, 3.3),
        (-130.4, 2.0, 3.9),
        (-128.6, -3.7, 2.15),
        (-116.6, -4, 2.2),
        (-113.5, 0.2, 3.8),
        (-108.9, 3.7, 3.7),
        (-109.7, 14.9, 2.2),
        (-112.1, 13.8, 1.8),
    ]
    for u, v, size in shoulders:
        for j in range(6):
            dx, dy = rng.uniform(-0.55, 0.55, 2) * size
            ground = float(surface(site.xy(u + dx, v + dy))[0])
            crown = sdk.sphere(1, subdivisions=2)
            crown.vertices *= rng.uniform(0.86, 1.16, (len(crown.vertices), 1))
            crown.apply_scale([size * 0.46, size * 0.37, size * 0.38])
            decor.append(
                (
                    sdk.translate(crown, *point(u + dx, v + dy, ground + size * 0.32)),
                    sdk.hex_color(palette[j % 5]),
                    0.075,
                )
            )
        for j in range(23):
            x = u + rng.uniform(-0.75, 0.75) * size
            start = v + rng.uniform(-0.35, 0.25) * size
            length = rng.uniform(1.5, 4.8)
            ys = np.linspace(start, start + length, 14)
            xs = x + np.cumsum(rng.uniform(-0.10, 0.10, len(ys)))
            q = site.xy(xs, ys)
            line = np.column_stack([q + site.V * 0.13, surface(q) + 0.21])
            for k, c in enumerate(line[1:-1]):
                sign = 1 if k % 2 == 0 else -1
                tip = (
                    c
                    + np.r_[site.U * sign * rng.uniform(0.20, 0.46) + site.V * 0.10, -rng.uniform(0.08, 0.43)]
                )
                leaf(c, (c + tip) * 0.5 + [0, 0, 0.045], tip, rng.uniform(0.08, 0.16), (j + k // 3) % 5)
    # Palm rosettes flank the basin. Keep the southwest switchback and carved panel visible.
    for u, v, scale in [
        (-112.7, 14.4, 1.2),
        (-110.95, 13.85, 0.82),
        (-127.1, 6.45, 0.82),
        (-116.8, 5.4, 0.72),
    ]:
        z = float(surface(site.xy(u, v))[0])
        base = point(u, v, z + 1.12 * scale)
        decor.append(
            (
                sdk.cylinder(0.15 * scale, 1.2 * scale, 8, point(u, v, z - 0.02)),
                sdk.hex_color("#796e4e"),
                0.10,
            )
        )
        for i in range(12):
            a = 2 * np.pi * i / 12 + 0.21
            forward = np.r_[np.cos(a) * site.U + np.sin(a) * site.V, 0.0]
            side = np.array([-forward[1], forward[0], 0])
            ts = np.linspace(0, 1, 12)
            frond = (
                base
                + ts[:, None] * scale * 2.18 * forward
                + np.outer(np.sin(np.pi * ts) * 1.20 + ts * 0.30, [0, 0, scale])
            )
            decor.append((sdk.tube(frond, 0.022 * scale, 5), sdk.hex_color("#7c8a4a"), 0.12))
            for k, c in enumerate(frond[1:-1]):
                t = ts[k + 1]
                for sign in (-1, 1):
                    tip = (
                        c
                        + sign * side * scale * (0.15 + 0.48 * np.sin(t * np.pi))
                        + forward * scale * 0.25
                        - [0, 0, 0.20 * scale]
                    )
                    leaf(c, (c + tip) / 2 + [0, 0, 0.04], tip, 0.085 * scale, (i + k) % 4)
    faces = np.array([(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 4, 3)])
    for color, blades in zip(palette, leaves):
        if blades:
            indices = (np.arange(len(blades))[:, None, None] * 5 + faces).reshape(-1, 3)
            decor.append(
                (sdk.mesh_from(np.array(blades).reshape(-1, 3), indices), sdk.hex_color(color), 0.095)
            )


PLATFORM_LIGHTS = [(-125.45, 22.80), (-113.35, 21.10)]
PLATFORM_OUTLINE = [
    (-124.74, 18.32),
    (-124.1, 17.35),
    (-116.20, 17.35),
    (-114.9, 18.28),
    (-114.9, 21.42),
    (-124.74, 21.42),
]


def forecourt(decor, court):
    """The photographed stone platform, bell rack, drums and Han-style gate pier."""
    floor = court.floor
    deck = floor + 0.54
    angle = np.degrees(np.arctan2(site.U[1], site.U[0]))

    fixtures = np.array([point(u, v, floor + .16) for u, v in PLATFORM_LIGHTS])

    def put(mesh, color, glow=0.20):
        # Bake the two recessed forecourt floods onto the stone and performance setting.
        distance2 = ((mesh.vertices[:, None] - fixtures) ** 2).sum(axis=2)
        # Ground intensities above 0.5 are reserved for the luminous face of a lamp.
        incidence = np.exp(-distance2.min(axis=1) / 38.0)
        decor.append((mesh, sdk.hex_color(color), glow + (0.49 - glow) * incidence))

    def block(u, v, z, w, d, h, color, glow=0.20):
        put(sdk.translate(sdk.rotate_z(sdk.box(w, d, h), angle), *point(u, v, z + h / 2)), color, glow)

    def bar(a, b, w, color, glow=0.20, depth=None):
        put(sdk.beam(point(*a), point(*b), w, depth), color, glow)

    def slab(poly, z, h, color, glow=0.20):
        put(sdk.extrude(sdk.Polygon(site.xy(*np.array(poly).T)), h, z), color, glow)

    # A low slab bridges the front of the catch basin. The toe, open bays and
    # three steps on its east side are visible from the lower public approach.
    slab(PLATFORM_OUTLINE, deck - 0.30, 0.30, "#b7b4a4", 0.28)
    for u in (-124.0, -120.55, -116.1):
        block(u, 20.62, court.pool - 0.57, 0.59, 1.19, deck - 0.25 - (court.pool - 0.57), "#827d6e")
    for j, (u, w) in enumerate(
        [(-124.42, 1.52), (-122.9, 1.80), (-121.1, 1.78), (-119.32, 1.77), (-117.55, 1.82), (-115.73, 0.83)]
    ):
        block(u + w / 2, 21.41, deck - 0.24, w - 0.026, 0.13, 0.19, ("#a49f90", "#b7b4a4")[j % 2], 0.27)
    for j in range(3):
        block(-114.72 + j * 0.36, 20.14, floor + 0.045, 0.36, 1.76, 0.495 - 0.165 * j, "#b1ad9f", 0.27)
    # Abutments and broken horizontal beds are visible through the gap beneath the deck.
    rng = np.random.default_rng(713509)
    for u, v, rx, ry in [
        (-123.7, 21.80, 0.88, 0.54),
        (-122.3, 21.91, 0.95, 0.48),
        (-119.9, 21.75, 0.79, 0.55),
        (-118.45, 21.88, 1.03, 0.49),
        (-116.3, 21.65, 0.73, 0.46),
        (-125.4, 17.1, 0.67, 0.50),
        (-124.8, 16.5, 0.69, 0.47),
        (-124.6, 18.1, 0.41, 0.59),
        (-124.0, 19.1, 0.93, 0.50),
        (-122.3, 19.6, 0.72, 0.50),
        (-116.1, 19.5, 0.67, 0.52),
        (-115.1, 18.0, 0.75, 0.59),
        (-114.7, 16.65, 0.85, 0.64),
        (-115.2, 15.55, 0.66, 0.46),
    ]:
        theta = np.linspace(0, 2 * np.pi, 9, endpoint=False)
        edge = rng.uniform(0.80, 1.14, len(theta))
        z = court.pool - rng.uniform(0.15, 0.32)
        rings = []
        for k, f in enumerate((0.76, 1.0, 0.86, 0.64)):
            pts = site.xy(u + f * rx * edge * np.cos(theta) + k * 0.035, v + f * ry * edge * np.sin(theta))
            rings.append((pts, z + (0.0, 0.23, 0.49, 0.72)[k]))
        put(sdk.loft(rings), ("#827f73", "#959384", "#747b71")[rng.integers(3)], 0.19)
    # Posts stop short of the access stair. A pair of sagging chains hangs on their river face.
    posts = [
        (-124.45, 19.10),
        (-124.45, 21.13),
        (-122.2, 21.13),
        (-119.96, 21.13),
        (-117.67, 21.13),
        (-115.18, 21.13),
    ]
    for u, v in posts:
        block(u, v, deck, 0.36, 0.36, 0.13, "#8b877a")
        block(u, v, deck + 0.13, 0.25, 0.25, 0.44, "#a6a396", 0.24)
        block(u, v, deck + 0.57, 0.36, 0.34, 0.11, "#bab6a7", 0.28)
        put(
            sdk.loft(
                [
                    (
                        site.xy(
                            *np.array([(u - r, v - r), (u + r, v - r), (u + r, v + r), (u - r, v + r)]).T
                        ),
                        deck + h,
                    )
                    for r, h in ((0.17, 0.68), (0.09, 0.79))
                ]
            ),
            "#aaa698",
            0.26,
        )
    for a, b in pairwise(posts):
        for h in (0.45, 0.61):
            chain = [
                point(*(np.array(a) * (1 - t) + np.array(b) * t), deck + h - 0.14 * np.sin(t * np.pi))
                for t in np.linspace(0, 1, 8)
            ]
            put(sdk.tube(chain, 0.029, 6), "#4f534d", 0.17)

    # Two horizontal ranks of cast bells hang freely from a mortised dark timber rack.
    cu, cv = -120.1, 18.75
    for side in (-1, 1):
        u = cu + 1.77 * side
        block(u, cv, deck, 0.35, 0.80, 0.10, "#756547")
        block(u, cv, deck + 0.1, 0.13, 0.17, 2.04, "#694f39")
        bar((u, cv - 0.31, deck + 0.13), (u, cv, deck + 0.8), 0.075, "#76563a")
    for h in (1.20, 2.09):
        block(cu, cv, deck + h, 3.91, 0.17, 0.13, "#775a3a", 0.29)
        for side in (-1, 1):
            block(cu + side * 1.94, cv, deck + h + 0.02, 0.14, 0.23, 0.13, "#b39858", 0.38)
    for row, (count, rail) in enumerate(((6, 2.09), (4, 1.20))):
        for j, u in enumerate(np.linspace(cu - 1.40, cu + 1.40, count)):
            radius = (0.23 if row == 0 else 0.16) * (1 - 0.22 * j / (count - 1))
            h = radius * 2.45
            top = deck + rail - 0.15
            bell = [
                (
                    sdk.ring(radius * f, radius * 0.73 * f, 10, site.xy(u, cv), angle * np.pi / 180),
                    top - d * h,
                )
                for f, d in [(1.0, 1.0), (0.91, 0.84), (0.75, 0.22), (0.58, 0.0)]
            ]
            put(sdk.loft(bell), "#ae965b", 0.35)
            bar((u, cv, top), (u, cv, deck + rail + 0.025), 0.058, "#8f7950", 0.30)
    for u in (cu - 3.15, cu + 3.15):
        # Drum heads face the river. The shell, skin, studs and trestles remain distinct up close.
        v = cv + 0.25
        z = deck + 1.11
        radius = 0.73
        theta = np.arange(22) * 2 * np.pi / 22

        def circle(r, offset):
            return np.array([point(u + r * np.cos(t), v + offset, z + r * np.sin(t)) for t in theta])

        rings = [
            circle(radius * f, dy)
            for f, dy in ((0.95, -0.25), (1.0, -0.16), (1.03, 0), (1.0, 0.16), (0.95, 0.25))
        ]
        indices = [
            tri
            for k in range(4)
            for j in range(22)
            for tri in [
                (22 * k + j, 22 * k + (j + 1) % 22, 22 * (k + 1) + (j + 1) % 22),
                (22 * k + j, 22 * (k + 1) + (j + 1) % 22, 22 * (k + 1) + j),
            ]
        ]
        put(sdk.mesh_from(np.vstack(rings), indices), "#96483b", 0.33)
        for sign in (-1, 1):
            skin = circle(radius * 0.93, sign * 0.254)
            put(
                sdk.mesh_from(
                    np.vstack([point(u, v + sign * 0.254, z), skin]),
                    [(0, j + 1, (j + 1) % 22 + 1) for j in range(22)],
                ),
                "#cbcab8",
                0.27,
            )
            for i in range(2):
                us = u + sign * (0.63 if i == 0 else 0.44)
                bar((us, v - 0.05, deck + 0.04), (u + sign * 0.41, v - 0.05, z + 0.02), 0.10, "#765545")
        for t in theta[::2]:
            stud = point(u + radius * 0.95 * np.cos(t), v + 0.259, z + radius * 0.95 * np.sin(t))
            put(sdk.translate(sdk.sphere(0.032, subdivisions=0), *stud), "#b6a16b", 0.33)
    # The skin is recessed inside a narrow laced hoop. The clapper lip and shoulder
    # lines keep the silhouette of each bell legible against the moving white water.
    for u in (cu - 3.15, cu + 3.15):
        v, z = cv + 0.25, deck + 1.11
        for sign in (-1, 1):
            pts = [
                point(u + 0.69 * np.cos(t), v + sign * 0.256, z + 0.69 * np.sin(t))
                for t in np.linspace(0, 2 * np.pi, 25)
            ]
            put(sdk.tube(pts, 0.035, 6), "#996c4a", 0.35)
    for count, rail, radius in ((6, 2.09, 0.23), (4, 1.20, 0.16)):
        for j, u in enumerate(np.linspace(cu - 1.40, cu + 1.40, count)):
            r = radius * (1 - 0.22 * j / (count - 1))
            bottom = deck + rail - 0.15 - r * 2.45
            for dz, scale in ((0.035, 1.0), (0.21, 0.85)):
                band = sdk.loft(
                    [
                        (
                            sdk.ring(r * scale, r * 0.74 * scale, 10, site.xy(u, cv), np.radians(angle)),
                            bottom + dz + h,
                        )
                        for h in (0, 0.027)
                    ]
                )
                put(band, "#c4aa69", 0.41)
    # The four-legged bronze vessel stands slightly in front of the rack.
    vu, vv = cu + 1.06, cv + 1.07
    for dx in (-0.44, 0.44):
        for dy in (-0.23, 0.23):
            bar(
                (vu + dx * 1.09, vv + dy * 1.1, deck + 0.015),
                (vu + dx, vv + dy, deck + 0.38),
                0.11,
                "#977943",
                0.34,
            )
    block(vu, vv, deck + 0.34, 1.16, 0.69, 0.56, "#a78a4e", 0.35)
    block(vu, vv, deck + 0.88, 1.28, 0.78, 0.105, "#b39a60", 0.37)
    block(vu, vv, deck + 0.987, 1.02, 0.53, 0.018, "#5b5142", 0.19)
    for x in np.linspace(-0.44, 0.44, 5):
        for sign in (-1, 1):
            bar(
                (vu + x - 0.075, vv + 0.354, deck + 0.62),
                (vu + x, vv + 0.357, deck + 0.62 + sign * 0.09),
                0.036,
                "#c1a166",
                0.37,
            )
            bar(
                (vu + x + 0.075, vv + 0.354, deck + 0.62),
                (vu + x, vv + 0.357, deck + 0.62 + sign * 0.09),
                0.036,
                "#c1a166",
                0.37,
            )

    # A tall que and its lower companion stand east of the water, near the Jiabin Road entrance.
    def stone_que(u, v, height, width):
        sections = [
            (0, 1.1),
            (0.05, 1.1),
            (0.07, 0.92),
            (0.10, 0.78),
            (0.55, 0.72),
            (0.58, 0.84),
            (0.63, 0.84),
            (0.65, 0.96),
            (0.69, 0.88),
            (0.72, 0.94),
            (0.76, 0.89),
            (0.80, 1.08),
            (0.83, 1.24),
        ]
        for i, ((h0, r0), (h1, r1)) in enumerate(pairwise(sections)):
            levels = []
            for h, r in ((h0, r0), (h1, r1)):
                a = width * r / 2
                b = a * 0.77
                levels.append(
                    (
                        site.xy(
                            *np.array([(u - a, v - b), (u + a, v - b), (u + a, v + b), (u - a, v + b)]).T
                        ),
                        floor + 0.045 + h * height,
                    )
                )
            put(sdk.loft(levels), ("#aaa28e", "#b8ad94", "#a79d87")[i % 3], 0.24)
        a = width * 0.71
        depth = a * 0.84
        # Low stone hip with a short ridge and projecting tips under the stack of carved courses.
        verts = [
            point(u + sx * a, v + sy * depth, floor + 0.83 * height + 0.045)
            for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        verts.extend([point(u + sx * a * 0.45, v, floor + 0.98 * height + 0.045) for sx in (-1, 1)])
        put(
            sdk.mesh_from(
                verts,
                [(0, 1, 5), (0, 5, 4), (1, 2, 5), (2, 3, 4), (2, 4, 5), (3, 0, 4), (0, 2, 1), (0, 3, 2)],
            ),
            "#777563",
            0.23,
        )
        bar(
            (u - a * 0.54, v, floor + height * 0.98 + 0.035),
            (u + a * 0.54, v, floor + height * 0.98 + 0.035),
            0.13,
            "#9c957f",
            0.26,
        )
        for side in (-1, 1):
            block(
                u + side * width * 0.27,
                v + width * 0.287,
                floor + height * 0.13,
                0.089,
                0.051,
                0.365 * height,
                "#958e7b",
                0.23,
            )
        return [*point(u, v, floor + 0.045), height]

    pier = stone_que(-111.05, 20.00, 5.72, 1.42)
    stone_que(-112.50, 20.34, 2.80, 0.90)
    return {
        "platform": [*point(cu, 19.38, deck)],
        "platformArea": round(sdk.Polygon(PLATFORM_OUTLINE).area, 2),
        "stairFoot": point(-113.82, 20.14, floor + 0.045).tolist(),
        "gatePier": pier,
        "bells": 10,
        "drums": 2,
    }


def landmarks(decor, rock, surface, court, metadata):
    floor = court.floor
    angle = np.degrees(np.arctan2(site.U[1], site.U[0]))

    def add(mesh, color, glow=0.12):
        decor.append((mesh, sdk.hex_color(color), glow))

    def slab(u, v, z, w, d, h, color, glow=0.12):
        mesh = sdk.rotate_z(sdk.box(w, d, h), angle)
        add(sdk.translate(mesh, *point(u, v, z + h / 2)), color, glow)

    def rod(a, b, radius, color, glow=0.12):
        add(sdk.tube([point(*a), point(*b)], radius, 8), color, glow)

    def ellipsoid(u, v, z, radii, color, glow):
        mesh = sdk.sphere(1, subdivisions=2)
        mesh.apply_scale(radii)
        mesh = sdk.rotate_z(mesh, angle)
        add(sdk.translate(mesh, *point(u, v, z)), color, glow)

    def append_rock(mesh, color):
        rock[1] = np.vstack([rock[1], mesh.faces + len(rock[0])])
        rock[0] = np.vstack([rock[0], mesh.vertices])
        rock[2] = np.vstack([rock[2], np.tile(sdk.hex_color(color), (len(mesh.vertices), 1))])
        rock[3] = np.r_[rock[3], np.full(len(mesh.vertices), 0.13)]

    # A broken pale sandstone panel to the right of the upper curtain. Its central
    # facet is planar so the carved characters stay on the rock at oblique angles.
    ins_u, ins_v = -126.05, 3.65
    ins_z = floor + 20.9
    outline = [
        (-2.7, -1.9),
        (-2.15, -0.25),
        (-1.16, 0),
        (1.35, 0),
        (2.12, -0.6),
        (2.57, -2.2),
        (1.8, -4.8),
        (-1.65, -4.3),
    ]
    rings = []
    for dz, width, shift in [(floor + 4.8 - ins_z, 1.19, -0.36), (-4.3, 1.0, 0), (4.18, 1.0, 0), (5.07, 0.85, -0.64)]:
        rings.append(
            (np.array([site.xy(ins_u + a * width, ins_v + b + shift) for a, b in outline]), ins_z + dz)
        )
    stone = sdk.loft(rings)
    append_rock(stone, "#aa9e89")
    for u, v, z, w, d, h in [
        (-126.8, 1.5, floor + 21.2, 5.4, 4.4, 1.25),
        (-117.25, -2.8, floor + 27.9, 3.35, 3.9, 0.69),
        (-114.7, 2.1, floor + 16.1, 3.45, 3.1, 0.78),
        (-124.2, 7.7, floor + 7.3, 1.7, 2.2, 0.90),
    ]:
        stone = sdk.sphere(1, subdivisions=1)
        stone.apply_scale([w * 0.56, d * 0.6, h])
        append_rock(sdk.translate(sdk.rotate_z(stone, angle), *point(u, v, z)), "#8b8272")

    # The steps end on the western pavilion. Both decks open towards the suspended crossing.
    towers = [
        (-131.0, 9.75, float(court.levels[-1]), 4.62),
        (-110.45, 9.75, float(surface(site.xy(-110.45, 9.75))[0] + 0.58), 4.17),
    ]
    for u, v, z, size in towers:
        span = size * 0.5
        slab(u, v, z - 0.34, size, size * 0.83, 0.34, "#8c8172")
        for sx in (-1, 1):
            for sy in (-1, 1):
                x, y = u + sx * size * 0.36, v + sy * size * 0.29
                ground = float(surface(site.xy(x, y))[0])
                foot = min(ground - 0.24, z - 0.57)
                add(sdk.cylinder(0.22, z - foot, 9, point(x, y, foot)), "#827e72")
                add(sdk.cylinder(0.15, 2.75, 12, point(x, y, z)), "#8d422d", 0.23)
                add(sdk.cylinder(0.20, 0.22, 10, point(x, y, z)), "#c0b7a4")
                rod((x, y, z + 2.17), (x - sx * 0.55, y, z + 2.69), 0.082, "#714735")
                ellipsoid(x, y + sy * 0.32, z + 2.18, (0.21, 0.21, 0.235), "#bf4231", 0.62)
        for side in (-1, 1):
            for height in (0.42, 0.85, 2.68):
                slab(u, v + side * size * 0.29, z + height, size * 0.75, 0.125, 0.13, "#885239", 0.22)
            for dx in np.linspace(-size * 0.32, size * 0.32, 7):
                slab(u + dx, v + side * size * 0.29, z + 0.12, 0.072, 0.09, 0.71, "#975937", 0.16)
        # Hip rafters bend up at the corners. Eave and central ridge have independent silhouettes.
        outline = [(-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]
        levels = []
        for extent, depth, dz, turn in [
            (1.18, 1.03, 2.65, 0.35),
            (0.73, 0.65, 2.87, 0.17),
            (0.32, 0.035, 4.15, 0.04),
        ]:
            levels.append(
                [
                    point(u + a * span * extent, v + b * span * depth, z + dz + turn * abs(a * b))
                    for a, b in outline
                ]
            )
        for low, high in pairwise(levels):
            face = []
            for i in range(8):
                j = (i + 1) % 8
                face.extend([(i, j, 8 + j), (i, 8 + j, 8 + i)])
            add(sdk.mesh_from(np.vstack([low, high]), face), "#5f615e", 0.15)
        for i in range(8):
            add(sdk.beam(levels[0][i], levels[0][(i + 1) % 8], 0.10, 0.13), "#aa906b", 0.36)
            if i % 2 == 0:
                add(sdk.tube([r[i] for r in levels], 0.094, 8), "#a89d8b", 0.20)
        rod((u - span * 0.40, v, z + 4.23), (u + span * 0.40, v, z + 4.23), 0.13, "#978e7e", 0.27)

    left, right = towers
    a = left[0] + left[3] / 2
    b = right[0] - right[3] / 2

    def deck(t):
        return (1 - t) * left[2] + t * right[2] - 0.91 * np.sin(t * np.pi)

    for t in (np.arange(36) + 0.5) / 36:
        slab(a + (b - a) * t, 9.75, deck(t) - 0.16, (b - a) / 36 + 0.002, 1.38, 0.16, "#765746", 0.19)
    for sign in (-1, 1):
        y = 9.75 + sign * 0.68
        for level, thickness in [(0, 0.085), (0.48, 0.035), (1.10, 0.063)]:
            line = [point(a + (b - a) * t, y, deck(t) + level) for t in np.linspace(0, 1, 37)]
            add(sdk.tube(line, thickness, 7), "#503c32", 0.19)
        for t in np.linspace(0, 1, 25):
            x = a + (b - a) * t
            rod((x, y, deck(t)), (x, y, deck(t) + 1.12), 0.026, "#665247", 0.26)
        for t in (0.18, 0.38, 0.62, 0.82):
            x = a + (b - a) * t
            z = deck(t) + 0.59
            ring = [
                point(x, y, z + 0.33),
                point(x + 0.28, y, z),
                point(x, y, z - 0.33),
                point(x - 0.28, y, z),
            ]
            add(sdk.mesh_from(ring, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)]), "#b44432", 0.41)

    cliff_garden(decor, surface)
    uplights = garden_lights(decor, surface)
    if metadata is not None:
        metadata["gardenLights"] = uplights
    # The foreground figure has a raised arm and a narrow standard. The separate
    # public pipa sculpture is catalogued by the operator on the first-floor plaza.
    # Use the photographed silhouette of the rock-shelf display here.
    su, sv = -120.8, 8.28
    base = float(surface(site.xy(su, sv))[0] + 0.22)
    shelf = [
        (-4.7, -1.3),
        (-2.7, -1.8),
        (2.5, -1.64),
        (4.55, -0.78),
        (4.08, 1.0),
        (1.6, 1.47),
        (-2.9, 1.24),
        (-4.55, 0.58),
    ]
    rings = [
        (np.array([site.xy(su + x * k, sv + y * k) for x, y in shelf]), base + z)
        for k, z in [(1.07, -1.6), (1.0, 0.06), (0.86, 0.51)]
    ]
    append_rock(sdk.loft(rings), "#978977")
    gold, shade, glint = "#dcae52", "#bd863b", "#efcb78"
    for j, (offset, scale, direction) in enumerate(
        [(-2.52, 1.17, -1), (-0.58, 0.84, 1), (1.64, 1.1, 1), (2.75, 1.38, 1)]
    ):
        ts = np.linspace(-0.8 * np.pi, 1.43 * np.pi, 32)
        radius = scale * np.linspace(1, 0.13, len(ts))
        curve = [
            point(
                su + offset + direction * r * np.cos(t),
                sv + 0.47 + j * 0.05,
                base + 0.53 + scale * 0.81 + r * np.sin(t),
            )
            for t, r in zip(ts, radius)
        ]
        add(sdk.tube(curve, 0.18 if j != 3 else 0.23, 9), gold, 0.48)
    figure = base + 1.03
    robe = []
    angles = np.linspace(0, 2 * np.pi, 21)[:-1]
    for z, w, d, drift in [
        (0, 1.01, 0.46, 0.10),
        (0.32, 0.87, 0.38, 0.16),
        (1.15, 0.51, 0.27, 0.03),
        (1.70, 0.33, 0.24, -0.09),
        (2.15, 0.53, 0.27, -0.14),
        (2.31, 0.28, 0.19, -0.15),
    ]:
        ripple = 1 + 0.13 * np.sin(angles * 6 + z * 0.9)
        robe.append(
            (site.xy(su + drift + w * np.cos(angles) * ripple, sv + d * np.sin(angles) * ripple), figure + z)
        )
    add(sdk.loft(robe), gold, 0.42)
    ellipsoid(su - 0.16, sv + 0.02, figure + 2.58, (0.25, 0.205, 0.32), glint, 0.45)
    ellipsoid(su - 0.20, sv - 0.09, figure + 2.86, (0.18, 0.16, 0.15), shade, 0.39)
    for arm in [
        [(-0.34, 0.03, 2.08), (-0.60, 0.12, 2.46), (-0.70, 0.18, 2.79)],
        [(0.42, 0.04, 2.10), (0.77, 0.17, 1.74), (0.95, 0.21, 1.66)],
    ]:
        add(sdk.tube([point(su + x, sv + y, figure + z) for x, y, z in arm], 0.14, 10), gold, 0.49)
    rod((su - 0.66, sv + 0.17, figure + 0.27), (su - 0.76, sv + 0.18, figure + 4.17), 0.050, glint, 0.43)
    flag = [
        point(su + x, sv + y, figure + z)
        for x, y, z in [(-0.76, 0.18, 4.15), (-1.23, 0.12, 4.0), (-1.12, 0.15, 3.46), (-0.75, 0.18, 3.59)]
    ]
    add(sdk.mesh_from(flag, [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)]), gold, 0.48)

    if metadata is not None:
        metadata["lettering"] = [
            {
                "text": "洪崖滴翠",
                "vertical": True,
                "typeface": "serif",
                "ink": "#b94638",
                "inkGlow": 0.56,
                "normal": site.V.tolist(),
                "at": point(ins_u, ins_v + 0.065, ins_z).tolist(),
                "width": 1.69,
                "height": 6.75,
            }
        ]
        metadata["square"]["crossing"] = {
            "decks": [point(a, 9.75, left[2]).tolist(), point(b, 9.75, right[2]).tolist()],
            "sag": 0.91,
            "width": 1.38,
        }
        metadata["square"]["sculpture"] = point(su, sv, base).tolist()
        metadata["courtLamps"].extend(
            [point(ins_u, ins_v + 1.3, ins_z - 3.1).tolist(), point(su, sv + 2.0, base + 1.15).tolist()]
        )
