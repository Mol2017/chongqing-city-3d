"""Limewashed hillside houses above the Dicui Square entrance, inside the mapped parcel."""

import numpy as np

from cityagent import sdk
from cityagent.skills import hongya_frontage as site


def build_building(spec):
    b = sdk.Building(spec)
    origin = np.array(spec["site"]["origin"])
    basis = np.column_stack([site.U, site.V])
    ring = (np.array(b.footprint.exterior.coords) + origin - site.ORIGIN) @ basis
    lot = sdk.Polygon(ring)
    materials = {}
    angle = np.degrees(np.arctan2(site.U[1], site.U[0]))

    def xy(u, v):
        return site.xy(u, v) - origin

    def p(u, v, z):
        return np.r_[xy(u, v), z]

    def add(name, mesh, color, semantic):
        materials.setdefault((name, color, semantic), []).append(mesh)

    def block(name, u, v, z, w, d, h, color, semantic="structure"):
        mesh = sdk.rotate_z(sdk.box(w, d, h), angle)
        add(name, sdk.translate(mesh, *p(u, v, z + h / 2)), color, semantic)

    def post(name, u, v, z, w, d, h, color):
        # Two crossed strips retain the silhouette of narrow timber/stair uprights.
        pts = [
            p(u + dx, v + dy, z + ht)
            for dx, dy in [(-w / 2, 0), (w / 2, 0), (0, -d / 2), (0, d / 2)]
            for ht in (0, h)
        ]
        add(name, sdk.mesh_from(pts, [(0, 1, 2), (2, 1, 3), (4, 6, 5), (5, 6, 7)]), color, "structure")

    def front_wall(patch, u):
        strip = patch.intersection(
            sdk.Polygon([(u - 0.001, -40), (u + 0.001, -40), (u + 0.001, 55), (u - 0.001, 55)])
        )
        return strip.bounds[3]

    def bar(a, c, width, shade="#6c5547"):
        add("timber_trim", sdk.beam(p(*a), p(*c), width), shade, "structure")

    # u decreases uphill to the west. The taller white house is set above its
    # eastern neighbours, while the last, lower wing exposes a side stair.
    wings = [
        (-207, -193, 3.7, 4, False),
        (-193, -179, 7.5, 6, True),
        (-179, -169, 4.8, 5, True),
        (-169, -158.7, 3.8, 3, False),
        (-158.7, -150.7, 2.6, 4, True),
        (-150.7, -142.9, 1.5, 3, False),
        (-142.9, -134, 0.4, 3, True),
    ]
    for i, (lo, hi, floor, levels, cross_gable) in enumerate(wings):
        patch = lot.intersection(sdk.Polygon([(lo, -40), (hi, -40), (hi, 55), (lo, 55)]))
        xmin, _, xmax, _ = patch.bounds
        plan = sdk.Polygon([xy(*q) for q in patch.exterior.coords])
        putty = ("#e3dece", "#ece4d5", "#e7e1d4", "#d6c8ad")[i % 4]
        eave = floor + levels * 3.05
        add("rock_plinth", sdk.extrude(plan, floor + 1.5, -1.5), "#897967", "wall")
        add("limewash_" + str(i % 4), sdk.extrude(plan, eave - floor, floor), putty, "wall")

        # Two planar roof pitches meet on a real ridge. Run alternate ridges
        # riverward to expose the triangular plaster gables in the photograph.
        axis = 0 if cross_gable else 1
        ridge = (patch.bounds[axis] + patch.bounds[axis + 2]) / 2
        half = (patch.bounds[axis + 2] - patch.bounds[axis]) / 2 + 0.45
        rise = min(3.75, half * 0.54)

        def roof_height(a, eave=eave, rise=rise, ridge=ridge, half=half):
            return eave + rise * np.maximum(0, 1 - np.abs(a - ridge) / half)

        for side in (0, 1):
            if axis == 0:
                rectangle = (
                    [(-260, -45), (ridge, -45), (ridge, 70), (-260, 70)]
                    if side == 0
                    else [(ridge, -45), (-60, -45), (-60, 70), (ridge, 70)]
                )
            else:
                rectangle = (
                    [(-260, -45), (-60, -45), (-60, ridge), (-260, ridge)]
                    if side == 0
                    else [(-260, ridge), (-60, ridge), (-60, 70), (-260, 70)]
                )
            clip = sdk.Polygon(rectangle)
            for is_roof, face in [
                (False, patch.intersection(clip)),
                (True, patch.buffer(0.47, join_style=2).intersection(clip)),
            ]:
                plane = sdk.Polygon([xy(*q) for q in face.exterior.coords])
                mesh = sdk.extrude(plane, 0.21, eave)
                coord = ((mesh.vertices[:, :2] + origin - site.ORIGIN) @ basis)[:, axis]
                lift = roof_height(coord) - eave
                if is_roof:
                    mesh.vertices[:, 2] += lift
                    add("fired_tile_" + str(i % 3), mesh, ("#676762", "#6d695f", "#5d625e")[i % 3], "roof")
                else:
                    roofline = mesh.vertices[:, 2] > eave + 0.1
                    mesh.vertices[roofline, 2] += lift[roofline] - 0.16
                    add("gable_render", mesh, putty, "wall")
        ridge_strip = patch.buffer(0.42, join_style=2).intersection(
            sdk.Polygon(
                [(ridge - 0.015, -45), (ridge + 0.015, -45), (ridge + 0.015, 60), (ridge - 0.015, 60)]
            )
            if axis == 0
            else sdk.Polygon(
                [(-250, ridge - 0.015), (-65, ridge - 0.015), (-65, ridge + 0.015), (-250, ridge + 0.015)]
            )
        )
        a, bx, c, d = ridge_strip.bounds
        ends = [(ridge, bx), (ridge, d)] if cross_gable else [(a, ridge), (c, ridge)]
        add(
            "ridge_caps",
            sdk.beam(p(*ends[0], eave + rise + 0.23), p(*ends[1], eave + rise + 0.23), 0.23, 0.26),
            "#867d6e",
            "roof",
        )
        # A slender bargeboard follows each edge of the visible gable/long eave.
        corners = [
            x
            for x, y in patch.exterior.coords
            if xmin + 0.2 < x < xmax - 0.2 and abs(y - front_wall(patch, x)) < 0.12
        ]
        ridge_stations = [ridge] if cross_gable else []
        stations = np.unique([xmin + 0.06, *corners, *ridge_stations, xmax - 0.06])
        near = np.array([front_wall(patch, s) for s in stations])
        line = np.column_stack([stations, near + 0.39, roof_height(stations if cross_gable else near) + 0.12])
        for k, start in enumerate(line[:-1]):
            bar(start, line[k + 1], 0.20)
        for level in range(levels):
            z = floor + level * 3.05
            for k in range(len(stations) - 1):
                bar(
                    (stations[k], near[k] + 0.08, z + 0.20),
                    (stations[k + 1], near[k + 1] + 0.08, z + 0.20),
                    0.16,
                )
        count = max(2, round((xmax - xmin) / 3.1))
        for j in range(count):
            x = xmin + (j + 0.5) * (xmax - xmin) / count
            n = front_wall(patch, x)
            w = (xmax - xmin) / count
            post("frame_posts", x - w * 0.41, n + 0.08, floor, 0.16, 0.23, eave - floor, "#86715d")
            if floor > 2.2:
                block(
                    "basement_doors",
                    x,
                    n + 0.09,
                    0.19,
                    w * 0.53,
                    0.19,
                    min(2.3, floor - 0.35),
                    "#594e42",
                    "wall",
                )
            for level in range(levels):
                z = floor + level * 3.05
                color = ("#64706e", "#889594", "#495854")[(i + j * 2 + level) % 3]
                # Planar panes and mullions give the timber bays a readable scale.
                face = [
                    p(x + dx, n + 0.23 - 0.122 * dx, z + dz)
                    for dx, dz in [(-w * 0.29, 0.86), (w * 0.29, 0.86), (w * 0.29, 2.28), (-w * 0.29, 2.28)]
                ]
                add(
                    "sash_glass_" + str((i + j * 2 + level) % 3),
                    sdk.mesh_from(face, [(0, 2, 1), (0, 3, 2)]),
                    color,
                    "window",
                )
                sill = [
                    p(x + dx, n - 0.122 * dx + dy, z + dz)
                    for dx in (-w * 0.34, w * 0.34)
                    for dy, dz in [(0.32, 0.76), (0.32, 0.89), (0.04, 0.89)]
                ]
                add(
                    "sash_sills",
                    sdk.mesh_from(sill, [(0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4)]),
                    "#8d7f6e",
                    "structure",
                )
                if (i + level) % 3 == 0:
                    post("window_stiles", x, n + 0.29, z + 0.84, 0.07, 0.095, 1.45, "#6f6557")
        # Some river-facing rooms open onto roofed timber galleries. They occupy
        # individual bays, with a clear setback and projecting eave between wings.
        for j in range(count):
            x = xmin + (j + 0.5) * (xmax - xmin) / count
            n = front_wall(patch, x)
            w = (xmax - xmin) / count
            if (i in (0, 2, 3, 5) and j != count - 1) or (i == 1 and j == 0):
                z = floor + 3.05 * (1 if i in (1, 2) else 0)
                block("gallery_deck", x, n + 0.54, z + 0.045, w + 0.04, 1.37, 0.18, "#a39781", "floor")
                for side in (-1, 1):
                    if j == 0 or side == 1:
                        block(
                            "gallery_columns",
                            x + side * w * 0.46,
                            n + 1.13,
                            z + 0.22,
                            0.105,
                            0.125,
                            2.44,
                            "#7e6653",
                        )
                block("gallery_rails", x, n + 1.18, z + 0.97, w, 0.084, 0.12, "#806957")
                for off in (-0.32, -0.10, 0.12, 0.34):
                    post("gallery_balusters", x + w * off, n + 1.18, z + 0.24, 0.06, 0.073, 0.74, "#87725d")
                brim = [
                    p(x + dx, n + dy, z + dz)
                    for dx, dy, dz in [
                        (-w * 0.52, -0.08, 2.99),
                        (w * 0.52, -0.08, 2.99),
                        (w * 0.52, 1.41, 2.60),
                        (-w * 0.52, 1.41, 2.60),
                    ]
                ]
                add("gallery_tile_canopies", sdk.mesh_from(brim, [(0, 1, 2), (0, 2, 3)]), "#655f54", "roof")
                block("gallery_fascia", x, n + 1.41, z + 2.49, w * 1.04, 0.105, 0.12, "#796d5a")
            if i in (1, 4, 6) and j in (0, count - 1):
                for dz in (0, 0.38):
                    lantern = sdk.sphere(1, subdivisions=0)
                    lantern.apply_scale([0.22, 0.19, 0.22])
                    add(
                        "vermilion_lanterns",
                        sdk.translate(lantern, *p(x, n + 0.36, eave - 0.49 - dz)),
                        "#a63c30",
                        "structure",
                    )
        for h in np.arange(0.65, floor - 0.2, 0.84):
            for k, start in enumerate(stations[:-1]):
                end = stations[k + 1]
                face = [
                    p(s, n + 0.16, h + dh)
                    for s, n in [(start, near[k]), (end, near[k + 1])]
                    for dh in (0, 0.045)
                ]
                add("stone_joints", sdk.mesh_from(face, [(0, 1, 3), (0, 3, 2)]), "#726a59", "wall")
        if cross_gable:
            n = front_wall(patch, ridge)
            bar((ridge, n + 0.1, eave + 0.09), (ridge, n + 0.1, eave + rise - 0.3), 0.18)
            for sign in (-1, 1):
                d = sign * 0.26 * (xmax - xmin)
                bar(
                    (ridge + d, n - 0.122 * d + 0.11, eave + 0.12),
                    (ridge, n + 0.11, eave + rise - 0.42),
                    0.14,
                )
    # External red return stair at the exposed west side of the tall house.
    for k in range(3):
        xa, xb = (-199.2, -193.5) if k % 2 == 0 else (-193.5, -199.2)
        v = 39.35 - k * 0.91
        bottom = 2.55 + k * 3.05
        for j in range(19):
            t = (j + 0.5) / 19
            block(
                "outside_stair",
                xa + (xb - xa) * t,
                v,
                bottom + 3.05 * (j + 1) / 19 - 0.23,
                abs(xb - xa) / 19 + 0.01,
                1.05,
                0.23,
                "#998e7c",
                "floor",
            )
        for dy in (-0.52, 0.52):
            a = (xa, v + dy, bottom)
            c = (xb, v + dy, bottom + 3.05)
            add("red_stair_stringer", sdk.beam(p(*a), p(*c), 0.21, 0.24), "#9c493b", "structure")
            add(
                "red_stair_rail",
                sdk.beam(p(a[0], a[1], a[2] + 1.0), p(c[0], c[1], c[2] + 1.0), 0.095, 0.12),
                "#b04d40",
                "structure",
            )
            for t in np.linspace(0, 1, 8):
                post(
                    "red_stair_posts",
                    xa + (xb - xa) * t,
                    v + dy,
                    bottom + t * 3.05,
                    0.048,
                    0.065,
                    1.0,
                    "#a95345",
                )
        block("stair_landings", xb, v - 0.45, bottom + 2.83, 1.22, 1.99, 0.22, "#a2937e", "floor")

    for (name, color, semantic), meshes in materials.items():
        # Plaster gables on different wings share a part only when their finish matches.
        label = name + "_" + color[1:] if name == "gable_render" else name
        b.add(label, sdk.merge(meshes), sdk.hex_color(color), semantic)
    return b


def run_tests(b):
    assert b.storey_count == 6
    assert 28 < b.bounds()[1][2] < 32
    assert b.parts["ridge_caps"].mesh.extents[2] > 12
    assert b.parts["red_stair_rail"].mesh.extents[2] > 8
