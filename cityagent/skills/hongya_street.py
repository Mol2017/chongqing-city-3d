"""Pedestrian street edges beneath the Hongyadong west frontage on Jiabin Road."""

from itertools import pairwise

import numpy as np
from shapely.geometry import Polygon

from .. import sdk
from . import hongya_frontage as site


def kerb(profile, side):
    # Normals follow travel direction; select the river or cliff side in site coordinates.
    outward = profile.right * np.sign(profile.right @ site.V)[:, None]
    edge = profile.xy + side * outward * (profile.width / 2)
    uv = (edge - site.ORIGIN) @ np.column_stack([site.U, site.V])
    order = np.argsort(uv[:, 0])
    return uv[order, 0], uv[order, 1], profile.z[order]


def build(batch, paths, surface):
    by_id = {p.way["id"]: p for p in paths}
    street = by_id[831047039]
    driveway = by_id[809713506]
    main = kerb(street, -1)
    inner = kerb(driveway, -1)
    outer = kerb(driveway, 1)
    spur = kerb(by_id[1416968843], 1)
    cuts = []
    lights = []
    trees = []
    shops = []
    angle = np.degrees(np.arctan2(site.U[1], site.U[0]))

    def xyz(u, v, z):
        q = site.xy(u, v)
        return np.concatenate([q, np.broadcast_to(z, q.shape[:-1])[..., None]], axis=-1)

    def add(mesh, c, g=0.14):
        batch.add(mesh.vertices, mesh.faces, sdk.hex_color(c), g)

    def block(u, v, z, w, d, h, c, g=0.14):
        m = sdk.rotate_z(sdk.box(w, d, h), angle)
        add(sdk.translate(m, *xyz(u, v, z + h / 2)), c, g)

    def ellipsoid(u, v, z, scale, c, g):
        m = sdk.sphere(1, subdivisions=1)
        m.apply_scale(scale)
        add(sdk.translate(sdk.rotate_z(m, angle), *xyz(u, v, z)), c, g)

    def path_edge(edge, u):
        return np.interp(u, edge[0], edge[1]), np.interp(u, edge[0], edge[2])

    def paving(us, back, front, low, high, hillside=False):
        back_row = xyz(us, back, low)
        front_row = xyz(us, front, high)
        domain = Polygon([*back_row[:, :2], *front_row[::-1, :2]])
        cuts.append(domain)
        # Crossfall follows the adjoining road. Narrow long slabs, broad coping and
        # joints have actual width, so the foreground remains legible in grazing light.
        shades = ("#aba79a", "#acaa9e", "#a6a496", "#b1aca1")
        weights = (0, 0.065, 0.31, 0.55, 0.79, 0.94, 1)
        for n, (l, r) in enumerate(pairwise(weights)):
            a = back_row * (1 - l) + front_row * l
            b = back_row * (1 - r) + front_row * r
            batch.band(b, a, sdk.hex_color(shades[n % 4]), 0.19)
            if 0 < n < 5:
                batch.band(
                    b + [0, 0, 0.008], b + (a - b) * 0.024 + [0, 0, 0.008], sdk.hex_color("#938f83"), 0.14
                )
        for i in range(0, len(us) - 1, 2):
            a = back_row[i]
            b = front_row[i]
            delta = (back_row[i + 1] - a) * 0.015
            batch.band(
                np.array([a, b]) + [0, 0, 0.009],
                np.array([a + delta, b + delta]) + [0, 0, 0.009],
                sdk.hex_color("#938f83"),
                0.14,
            )
        # Return faces close the excavated terrace against the cliff and the adjoining DEM.
        perimeter = np.vstack([back_row, front_row[::-1], back_row[:1]])
        terrain = surface(perimeter[:, :2])
        bottom = perimeter.copy()
        bottom[:, 2] = np.minimum(terrain - 0.35, perimeter[:, 2] - 0.32)
        top = perimeter.copy()
        if hillside:
            n = len(us)
            top[:n, 2] = np.maximum(terrain[:n] + 0.025, perimeter[:n, 2])
            top[-1] = top[0]
            # Individual exposed courses tie the short retaining wall into the shop bays.
            for h in np.arange(0.48, 8.0, 0.57):
                left, right = back_row.copy(), back_row.copy()
                left[:, 2] = np.minimum(top[:n, 2], back_row[:, 2] + h)
                right[:, 2] = np.minimum(top[:n, 2], back_row[:, 2] + h + 0.046)
                keep = (right[1:, 2] - left[1:, 2] > 0.01) | (right[:-1, 2] - left[:-1, 2] > 0.01)
                offset = np.r_[site.V * 0.018, 0.0]
                batch.band(left + offset, right + offset, sdk.hex_color("#756e60"), 0.135, keep)
        # At a road kerb only a narrow stone fascia should be exposed.
        street_side = slice(len(us), 2 * len(us))
        top[street_side, 2] = perimeter[street_side, 2]
        batch.band(bottom, top, sdk.hex_color("#8c8374"), 0.13)

    def canopy(u, v, z, size, seed):
        rng = np.random.default_rng(seed)
        block(u, v, z - 0.035, 2.05, 1.65, 0.10, "#888574")
        block(u, v, z + 0.065, 1.75, 1.36, 0.06, "#655f49")
        p0 = xyz(u, v, z + 0.04)
        fork = xyz(u + 0.28, v - 0.12, z + size * 0.65)
        add(sdk.tube([p0, xyz(u + 0.07, v - 0.05, z + size * 0.34), fork], size * 0.060, 10), "#827e68")
        shades = ("#4f7744", "#608748", "#638d51", "#507340", "#718d4c")
        for i in range(7):
            a = 2 * np.pi * i / 7 + 0.26
            radius = size * (0.28 if i == 0 else rng.uniform(0.32, 0.59))
            dx, dy = radius * np.cos(a), radius * np.sin(a)
            crown = z + size * (1.04 + 0.21 * rng.random())
            tip = xyz(u + dx, v + dy, crown)
            elbow = xyz(u + dx * 0.65, v + dy * 0.65, z + size * (0.70 + 0.14 * (i % 3)))
            add(sdk.tube([fork, elbow, tip], size * (0.034 if i % 2 else 0.043), 8), "#89816c")
            m = sdk.sphere(1, subdivisions=2)
            m.vertices *= rng.uniform(0.87, 1.12, (len(m.vertices), 1))
            m.apply_scale([size * 0.47, size * 0.48, size * (0.30 + 0.06 * (i % 2))])
            add(sdk.translate(m, *tip), shades[i % 5], 0.085)
            for k in range(3):
                jitter = rng.uniform(-1, 1, 3) * size * 0.32
                ellipsoid(
                    u + dx + jitter[0],
                    v + dy + jitter[1],
                    crown + jitter[2],
                    (size * 0.30, size * 0.25, size * 0.23),
                    shades[(i + k + 1) % 5],
                    0.08,
                )
            if i in (1, 3, 5):
                add(sdk.tube([elbow, elbow + [0.03, -0.04, -size * 0.27]], 0.031, 6), "#928366")
        trees.append(xyz(u, v, z).tolist())

    def person(u, v, z, shirt, i):
        for dx in (-0.10, 0.10):
            add(sdk.tube([xyz(u + dx, v, z + 0.05), xyz(u + dx * 0.65, v, z + 0.78)], 0.073, 7), "#535854")
        ellipsoid(u, v, z + 1.03, (0.25, 0.15, 0.36), shirt, 0.18)
        ellipsoid(u, v, z + 1.52, (0.136, 0.126, 0.17), "#c69571", 0.16)
        ellipsoid(u, v - 0.012, z + 1.63, (0.138, 0.128, 0.103), ("#514638", "#4a423d")[i % 2], 0.10)

    # Between the houses and the landward edge of the upper carriageway. Leave
    # the turnout mouth open throughout its full swept width (u around -145 m).
    us = np.linspace(-205, -151.1, 55)
    edge, z = path_edge(main, us)
    near = edge - 0.14
    back = near - 9.25
    paving(us, back, near, z + 0.29, z + 0.145, hillside=True)
    modules = [
        (-199.6, 5.0, "#645e55"),
        (-193.2, 5.5, "#676e65"),
        (-184.6, 6.1, "#727b80"),
        (-176.8, 5.4, "#887064"),
        (-167.1, 6.3, "#6e7875"),
        (-157.2, 4.8, "#72645d"),
    ]
    for i, (u, w, cloth) in enumerate(modules):
        f, road_z = path_edge(main, u)
        v = f - 8.12
        z = road_z + 0.29
        block(u, v - 0.68, z, w, 1.64, 2.91, "#7d7363")
        block(u, v + 0.22, z + 0.25, w - 0.48, 0.16, 2.23, "#423f37", 0.25)
        block(u, v + 0.33, z + 0.84, w * 0.73, 0.11, 1.25, ("#917149", "#8a8b73", "#9c7853")[i % 3], 0.49)
        for x in (u - w * 0.44, u + w * 0.44, u + w * 0.12):
            block(x, v + 0.41, z + 0.09, 0.105, 0.16, 2.51, "#685e4d")
        for h in (0.72, 1.77):
            block(u, v + 0.46, z + h, w * 0.76, 0.30, 0.075, "#9b8162", 0.27)
        block(u, v + 0.41, z + 2.47, w, 0.31, 0.36, ("#845b48", "#4f6c78", "#817358")[i % 3], 0.36)
        block(u, v + 0.59, z + 2.53, w * 0.61, 0.05, 0.063, "#dfc08a", 0.71)
        L = 1.45 if i % 2 else 1.82
        qt = [
            xyz(u + dx, v + y, z + h)
            for dx, y, h in [
                (-w * 0.53, 0.32, 3.05),
                (w * 0.53, 0.32, 3.05),
                (w * 0.53, L, 2.68),
                (-w * 0.53, L, 2.68),
            ]
        ]
        add(sdk.mesh_from(qt, [(0, 1, 2), (0, 2, 3), (0, 2, 1), (0, 3, 2)]), cloth, 0.18)
        block(u, v + L, z + 2.54, w * 1.06, 0.075, 0.15, cloth, 0.22)
        for dx in (-w * 0.43, w * 0.43):
            add(
                sdk.beam(xyz(u + dx, v + 0.25, z + 2.21), xyz(u + dx, v + L, z + 2.69), 0.042, 0.06),
                "#635e51",
            )
        lights.append(xyz(u, v + 1.0, z + 2.46).tolist())
        shops.append([*xyz(u, v, z), w])
    for i, (u, size) in enumerate([(-201.9, 5.7), (-189.1, 6.3), (-173.1, 6.85), (-155.2, 5.2)]):
        f, z = path_edge(main, u)
        canopy(u, f - 4.8, z + 0.24, size, 149 + i)

    # The small square already meets the service road at its kerb. Continue that
    # sidewalk around its uphill corner, away from the central view of the falls.
    us = np.linspace(-142.1, -133.75, 13)
    f, z = path_edge(inner, us)
    back = np.interp(us, [-142.1, -133.75], [27.1, 22.62])
    paving(us, back, f - 0.08, z + 0.21, z + 0.11, hillside=True)
    # A short planted rock return seals the cut behind this corner. Its top
    # follows the surveyed hillside and its toe reaches the entrance pavement.
    top = surface(site.xy(us, back))
    foot = z + 0.22
    relief = np.minimum(np.maximum(top - foot, 0) * 0.24, 1.55)
    ledge = foot + np.maximum(0, top - foot) * 0.53
    lower = xyz(us, back + relief, foot)
    bench = xyz(us, back + relief * 0.54, ledge)
    rear = xyz(us, back + 0.03, top)
    batch.band(bench, lower, sdk.hex_color("#968c76"), 0.14)
    batch.band(rear, bench, sdk.hex_color("#928a71"), 0.12)
    for i in range(1, len(us) - 1):
        if top[i] - foot[i] < 1.5:
            continue
        for j in range(3):
            height = ledge[i] + 0.20 * np.sin(i * 2.5 + j)
            ellipsoid(
                us[i] + (j - 1) * 0.23,
                back[i] + relief[i] * 0.57,
                height,
                (0.60, 0.36, 0.31 + 0.10 * (j % 2)),
                ("#64784e", "#6f8053", "#566e49")[(i + j) % 3],
                0.12,
            )
    f, z = path_edge(inner, -138.8)
    canopy(-138.8, f - 4.1, z + 0.17, 5.55, 248)
    # Keep the mapped pedestrian path through the tapered island. A paved perimeter
    # connects the two road edges without adding a kerb across either carriageway.
    us = np.linspace(-139.8, -107.0, 39)
    drive, z0 = path_edge(outer, us)
    f, z1 = path_edge(main, us)
    spur_edge, spur_z = path_edge(spur, us)
    start = np.maximum(drive, spur_edge)
    land_z = np.where(spur_edge > drive, spur_z, z0)
    paving(us, start + 0.14, f - 0.12, land_z + 0.09, z1 + 0.10)
    # The taper between the service lane and main road is a small paved island.
    # Use the actual road heights on both sides for the sloping inlaid setts.
    rear, front = start + 0.14, f - 0.12
    inside, outside = land_z + 0.09, z1 + 0.10

    def stone_edge(fraction):
        return xyz(us, rear + fraction * (front - rear), inside + fraction * (outside - inside) + 0.028)

    for row in range(6):
        left = 0.12 + row * 0.125
        right = left + 0.121
        left_edge, right_edge = stone_edge(left), stone_edge(right)
        for j in range(row % 2, len(us) - 2, 2):
            a, b = left_edge[j : j + 3].copy(), right_edge[j : j + 3].copy()
            # Inset the ends so the original joint bed shows through.
            for edge in (a, b):
                edge[0] += 0.022 * (edge[1] - edge[0])
                edge[-1] += 0.022 * (edge[-2] - edge[-1])
            color = ("#a39e90", "#b5ad99", "#a6a394", "#aea58e")[(row + j // 2) % 4]
            batch.band(b, a, sdk.hex_color(color), 0.25)
    # Between the turnout and its short service spur, the central triangle
    # used to expose ungraded hillside. Border both lanes at their own levels.
    us = np.linspace(-134.5, -105.5, 65)
    back, z_back = path_edge(outer, us)
    front, z_front = path_edge(kerb(by_id[1416968843], -1), us)
    valid = front - back > 1.25
    us, back, front = us[valid], back[valid] + 0.17, front[valid] - 0.17
    z_back, z_front = z_back[valid] + 0.12, z_front[valid] + 0.12
    paving(us, back, front, z_back, z_front)
    width = front - back
    walk = np.minimum(1.35, 0.28 * width)
    fractions = walk / width
    # A low stone rim retains a planted strip while the two paths continue to
    # either end of the island. Interpolate the crossfall to each kerb.
    bed_rear = xyz(us, back + walk, z_back + fractions * (z_front - z_back))
    bed_front = xyz(us, front - walk, z_front + fractions * (z_back - z_front))
    for row in (bed_rear, bed_front):
        batch.band(row, row + [0, 0, 0.24], sdk.hex_color("#8d887b"), 0.23)
    batch.band(bed_front + [0, 0, 0.24], bed_rear + [0, 0, 0.24], sdk.hex_color("#77745a"), 0.20)
    rng = np.random.default_rng(809713506)
    for j in range(2, len(us) - 2, 2):
        t = rng.uniform(0.25, 0.75)
        center = (1 - t) * bed_front[j] + t * bed_rear[j]
        radius = min(0.60, (width[j] - 2 * walk[j]) * 0.27)
        clump = sdk.sphere(1, subdivisions=1)
        clump.apply_scale([radius, radius * 0.84, radius * 0.58])
        add(
            sdk.translate(clump, *(center + [0, 0, 0.28])),
            ("#899459", "#707d54", "#a4a576")[j // 2 % 3],
            0.29,
        )
    for j in range(5, len(us) - 4, 10):
        v = back[j] + walk[j] - 0.09
        z = bed_rear[j, 2] + 0.17
        block(us[j], v, z, 0.49, 0.13, 0.055, "#efda9e", 0.82)
        lights.append(xyz(us[j], v, z + 0.055).tolist())
    # Slot drain just inside the driveway edge along the foot of the steps.
    us = np.linspace(-132.8, -107.2, 48)
    curb, z = path_edge(inner, us)
    lip = xyz(us, curb + 0.20, z + 0.023)
    batch.band(lip, xyz(us, curb + 0.46, z + 0.023), sdk.hex_color("#545c58"), 0.21)
    for i in range(len(us) - 1):
        for t in (0.15, 0.47, 0.79):
            a = lip[i] * (1 - t) + lip[i + 1] * t + [0, 0, 0.018]
            b = a + [*(site.V * 0.24), 0]
            bar = np.array([a, b])
            batch.band(bar,bar+[*(site.U*.042),0],sdk.hex_color("#9a9c8e"),.24)
    # The upper and lower Jiabin lanes continue at different elevations. Close the
    # cut between them, including the span below the entrance junction at the top.
    lower = kerb(by_id[672167671], -1)
    us = np.linspace(-206.0, -118.5, 81)
    up_v, up_z = path_edge(kerb(street, 1), us)
    low_v, low_z = path_edge(lower, us)
    face_v = np.minimum(up_v + 0.24, low_v - 0.12)
    face = xyz(us, face_v, up_z - 0.12)
    foot = xyz(us, face_v, low_z - 0.16)
    batch.band(foot, face, sdk.hex_color("#918a78"), 0.12)
    for h in np.arange(0.45, 7.0, 0.62):
        base = np.minimum(low_z + h, up_z - 0.16)
        top = np.minimum(base + 0.037, up_z - 0.15)
        batch.band(
            xyz(us, face_v + 0.021, base), xyz(us, face_v + 0.021, top), sdk.hex_color("#7a7365"), 0.13
        )
    for k in range(1, len(us) - 1, 5):
        half = 0.041
        x, n, z = us[k], face_v[k] + 0.024, low_z[k]
        block(x, n, z, half * 2, 0.05, up_z[k] - z - 0.13, "#797366")
        if k % 3 == 0:
            block(x + 0.95, n + 0.04, z + 1.35, 1.32, 0.09, 0.59, "#545951")
            for h in (1.47, 1.62, 1.77):
                block(x + 0.95, n + 0.09, z + h, 1.23, 0.05, 0.046, "#767a6e")
    batch.band(face, xyz(us, up_v - 0.65, up_z - 0.12), sdk.hex_color("#a49e8f"), 0.14)
    for i, (u, v_gap) in enumerate([(-196.2, 2.2), (-185.5, 2.6), (-177.9, 2.1), (-167.1, 2), (-154.6, 2.8)]):
        f, z = path_edge(main, u)
        person(u, f - v_gap, z + 0.21, ("#93775c", "#b35d4e", "#69858c", "#84855e", "#536d7c")[i], i)
    for i, (u, offset) in enumerate([(-136.2, 1.7), (-135.0, 2.1), (-140.3, 1.42)]):
        f, z = path_edge(inner, u)
        person(u, f - offset, z + 0.15, ("#a19e78", "#875c53", "#637c86")[i], i)
    return (
        cuts,
        lights,
        {
            "shops": shops,
            "trees": trees,
            "mainRoad": 831047039,
            "squareAccess": 809713506,
            "serviceSpur": 1416968843,
        },
    )
