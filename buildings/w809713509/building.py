"""The limewashed house group immediately west of Dicui Falls, seen from Jiabin Road."""

import math

import numpy as np
from cityagent import sdk
from cityagent.skills import hongya_frontage as site


# Station increases east towards the falls. Setbacks are measured from the long
# downhill edge of the OSM parcel. Several ridges overlap in depth in the river view.
WINGS = [
    # use, west, east, back, front, first floor, storeys, storey height, ridge towards river
    ("west_return", -206.0, -195.8, -14.0, -3.4, 5.6, 3, 3.15, False),
    ("west_gable", -195.8, -186.6, -15.0, -2.7, 6.0, 5, 3.48, True),
    ("link", -186.6, -180.7, -15.0, -3.8, 6.0, 5, 3.36, False),
    ("high_house", -180.7, -169.1, -16.0, -0.32, 6.6, 6, 3.30, True),
    ("upper_house", -169.1, -156.3, -23.0, -6.10, 7.9, 4, 3.12, True),
    ("gallery", -169.1, -156.3, -6.10, 0.10, 1.4, 3, 3.06, True),
    ("east_ridge", -156.3, -144.8, -21.0, -4.42, 2.6, 3, 3.14, False),
    ("east_gable", -144.8, -134.5, -22.0, -4.10, 1.1, 4, 3.03, True),
]
PLASTER = ("#e3d9c4", "#e6e0d1", "#ded6c6")
TIMBER = "#665147"
SAND = "#bea484"


def pieces(g):
    return (
        [g]
        if g.geom_type == "Polygon"
        else [p for p in g.geoms if p.geom_type == "Polygon" and p.area > 0.005]
    )


def rectangle(left, back, right, front):
    return sdk.Polygon([(left, back), (right, back), (right, front), (left, front)])


class CliffHouses:
    def __init__(self, spec):
        self.b = sdk.Building(spec)
        self.origin = np.array(spec["site"]["origin"])
        self.parts = {}
        self.lamps = []
        ring = (np.asarray(self.b.footprint.exterior.coords) + self.origin - site.ORIGIN) @ np.column_stack(
            [site.U, site.V]
        )
        ring[:, 1] -= self.front(ring[:, 0])
        self.lot = sdk.Polygon(ring)

    @staticmethod
    def front(s):
        return 33.79 - 0.13 * (s + 160.0)

    def p(self, station, setback, z):
        return np.r_[site.xy(station, self.front(station) + setback) - self.origin, z]

    def plan(self, poly):
        return sdk.Polygon([self.p(s, y, 0)[:2] for s, y in poly.exterior.coords])

    def put(self, name, mesh, color, role="structure"):
        self.parts.setdefault((name, color, role), []).append(mesh)

    def quad(self, name, a, b, c, d, color, role="structure"):
        self.put(name, sdk.mesh_from([a, b, c, d], [(0, 1, 2), (0, 2, 3)]), color, role)

    def rod(self, name, a, b, width, color, depth=None):
        self.put(name, sdk.beam(a, b, width, depth), color)

    def upright(self, name, foot, top, width, color):
        # Posts disappear into a rail or slab at each end.
        x = np.r_[site.U * width * 0.5, 0.0]
        y = np.r_[site.V * width * 0.5, 0.0]
        ring = np.array([-x - y, x - y, x + y, -x + y])
        faces = [
            f for j in range(4) for f in [(j, (j + 1) % 4, 4 + (j + 1) % 4), (j, 4 + (j + 1) % 4, 4 + j)]
        ]
        self.put(name, sdk.mesh_from(np.vstack([foot + ring, top + ring]), faces), color)

    def lanterns(self, at, x, z):
        for k in range(2):
            centre = at(x, 0.32, z - 0.56 * k)
            shell = sdk.loft(
                [
                    (sdk.ring(r, r, 8), h)
                    for r, h in [(0.12, -0.27), (0.23, -0.10), (0.23, 0.10), (0.12, 0.27)]
                ]
            )
            self.put("porch_lanterns", sdk.translate(shell, *centre), "#b84531", "sign")
            self.rod("lantern_fittings", centre + [0, 0, -0.39], centre + [0, 0, -0.24], 0.062, "#a9814b")
        self.lamps.append([*(at(x, 0.76, z - 0.2)), 4.4])

    def wall(self, a, b, base, storeys, step, wing, tint, front, side, serial):
        """A punched wall. Each pane sits behind four actual reveals on its own face plane."""
        start, end = self.p(*a, 0), self.p(*b, 0)
        d = end - start
        length = np.linalg.norm(d)
        along = d / length
        outside = np.array([along[1], -along[0], 0.0])  # counter-clockwise parcel edge

        def at(x, y, z):
            return start + x * along + y * outside + [0.0, 0.0, z]

        def rect(name, x0, x1, z0, z1, y, color, role="structure"):
            self.quad(name, at(x0, y, z0), at(x1, y, z0), at(x1, y, z1), at(x0, y, z1), color, role)

        eave = base + storeys * step
        paint = PLASTER[tint]
        if not (front or side) or length < 2.15:
            rect("limewash_" + str(tint), 0, length, base, eave, 0, paint, "wall")
            return
        count = max(1, round(length / (3.25 if front else 4.3)))
        pitch = length / count
        wide = wing in ("link", "east_ridge", "gallery")
        w = pitch * (0.74 if wide else 0.61)
        for level in range(storeys):
            z = base + level * step
            bottom, top = z + 0.69, z + step - 0.53
            rect("limewash_" + str(tint), 0, length, z, bottom, 0, paint, "wall")
            rect("limewash_" + str(tint), 0, length, top, z + step, 0, paint, "wall")
            rect(
                "ochre_floor_bands",
                0,
                length,
                z + 0.11,
                z + (0.55 if wing in ("west_gable", "high_house") else 0.35),
                0.027,
                SAND,
            )
            rect("timber_floor_beams", 0, length, top + 0.075, top + 0.17, 0.035, TIMBER)
            for j in range(count):
                x = (j + 0.5) * pitch
                left, right = x - w / 2, x + w / 2
                if j == 0:
                    rect("limewash_" + str(tint), 0, left, bottom, top, 0, paint, "wall")
                next_jamb = right + pitch - w if j + 1 < count else length
                rect("limewash_" + str(tint), right, next_jamb, bottom, top, 0, paint, "wall")
                recessed = -0.24 if front else -0.18
                for zz in (bottom, top):
                    self.quad(
                        "window_reveals",
                        at(left, 0, zz),
                        at(right, 0, zz),
                        at(right, recessed, zz),
                        at(left, recessed, zz),
                        "#9b8c76",
                    )
                for xx in (left, right):
                    self.quad(
                        "window_reveals",
                        at(xx, 0, bottom),
                        at(xx, recessed, bottom),
                        at(xx, recessed, top),
                        at(xx, 0, top),
                        "#9b8c76",
                    )
                turn = (serial * 7 + j * 17 + level * 13) % 11
                glass = 0 if turn in (0, 3, 7) else 1 if turn in (2, 4, 5, 8) else 2
                rect(
                    "sash_glass_" + str(glass),
                    left,
                    right,
                    bottom,
                    top,
                    recessed,
                    ("#a99576", "#889190", "#555e60")[glass],
                    "window",
                )
                rect("window_stiles", x - 0.037, x + 0.037, bottom, top, recessed + 0.043, TIMBER)
                rect("window_stiles", left, right, top - 0.41, top - 0.34, recessed + 0.043, TIMBER)
                # Ochre blinds and red panels fill individual lower sashes in the photograph.
                if turn in (4, 9) and front:
                    rect(
                        "closed_blinds",
                        left + 0.08,
                        x - 0.07,
                        bottom + 0.11,
                        bottom + 0.74,
                        recessed + 0.061,
                        "#ae8263",
                    )
        if not front:
            return
        for j in range(count + 1):
            x = np.clip(j * pitch, 0.08, length - 0.08)
            rect("timber_uprights", x - 0.07, x + 0.07, base, eave, 0.041, TIMBER)
        if wing == "high_house" and length > 7:
            # Narrow, full-height ornamental spine beside the stacked projecting windows.
            x = length - 0.65
            rect("plaster_spine", x - 0.58, x + 0.58, base, eave, 0.085, "#e8dfc9")
            for k in range(1, storeys):
                z = base + k * step + 0.52
                poly = [
                    at(x + 0.40 * np.cos(t), 0.103, z + 0.45 * np.sin(t)) for t in np.arange(8) * np.pi / 4
                ]
                self.put(
                    "octagonal_plaques",
                    sdk.mesh_from([at(x, 0.14, z), *poly], [(0, j + 1, 1 + (j + 1) % 8) for j in range(8)]),
                    "#ae816f",
                )
        if wing == "west_gable" and length > 6:
            x0, x1 = length * 0.32, length * 0.91
            z = base + 2 * step
            self.quad(
                "oriel_apron",
                at(x0, -0.09, z),
                at(x1, -0.09, z),
                at(x1, 1.20, z + 0.22),
                at(x0, 1.20, z + 0.22),
                "#9c8267",
            )
            rect("oriel_apron", x0, x1, z + 0.22, z + 0.77, 1.20, "#9c8267")
            rect("sash_glass_1", x0, x1, z + 0.77, z + step - 0.25, 1.17, "#889190", "window")
            for x in np.linspace(x0 + 0.06, x1 - 0.06, 4):
                rect("timber_uprights", x - 0.06, x + 0.06, z + 0.73, z + step - 0.18, 1.22, TIMBER)
            for x in (x0, x1):
                self.quad(
                    "oriel_cheeks",
                    at(x, 0, z),
                    at(x, 1.2, z + 0.22),
                    at(x, 1.2, z + step - 0.13),
                    at(x, 0, z + step + 0.48),
                    "#d3c5ab",
                    "wall",
                )
            self.quad(
                "gallery_pent_roofs",
                at(x0 - 0.24, -0.10, z + step + 0.56),
                at(x1 + 0.24, -0.10, z + step + 0.56),
                at(x1 + 0.24, 1.54, z + step - 0.13),
                at(x0 - 0.24, 1.54, z + step - 0.13),
                "#6c695f",
                "roof",
            )
        if wing in ("gallery", "east_ridge", "west_gable") and length > 5:
            self.gallery(at, length, base + step, step)
        if wing in ("high_house", "east_gable", "gallery") and length > 5:
            self.lanterns(at, min(1.0, length * 0.15), eave - 0.70)

    def gallery(self, at, length, z, step):
        start, end = 0.30, length - 0.27
        deck = [at(start, -0.12, z), at(end, -0.12, z), at(end, 1.22, z), at(start, 1.22, z)]
        self.quad("timber_balconies", *deck, "#9a8872", "floor")
        self.quad(
            "balcony_aprons", deck[2], deck[3], deck[3] - [0, 0, 0.28], deck[2] - [0, 0, 0.28], "#947a60"
        )
        for h in (0.48, 0.99):
            self.rod("gallery_rails", at(start, 1.13, z + h), at(end, 1.13, z + h), 0.075, TIMBER)
        n = max(3, round(length / 1.45))
        for i, x in enumerate(np.linspace(start, end, n + 1)):
            h = step - 0.22 if i in (0, n) or i % 3 == 0 else 0.94
            self.upright("gallery_posts", at(x, 1.13, z + 0.03), at(x, 1.13, z + h), 0.095, TIMBER)
        self.quad(
            "gallery_pent_roofs",
            at(start - 0.15, -0.10, z + step + 0.24),
            at(end + 0.15, -0.10, z + step + 0.24),
            at(end + 0.15, 1.51, z + step - 0.32),
            at(start - 0.15, 1.51, z + step - 0.32),
            "#6c695f",
            "roof",
        )

    def roof(self, patch, axis, base):
        outer = patch.buffer(0.34, join_style=2)
        lo = patch.bounds[axis]
        hi = patch.bounds[axis + 2]
        ridge = (lo + hi) * 0.5
        half = (hi - lo) * 0.5
        rise = min(2.95, max(1.15, half * 0.47))

        def z(q):
            return base + rise * (1.0 - abs(q[axis] - ridge) / half)

        for sign in (-1, 1):
            l, r = (-350, ridge) if sign == -1 else (ridge, 350)
            clip = rectangle(l, -350, r, 350) if axis == 0 else rectangle(-350, l, 350, r)
            for poly in pieces(outer.intersection(clip)):
                top = sdk.extrude(self.plan(poly), 0.20, base - 0.05)
                for pt in top.vertices:
                    uv = (pt[:2] + self.origin - site.ORIGIN) @ np.column_stack([site.U, site.V])
                    uv[1] -= self.front(uv[0])
                    pt[2] += z(uv) - base
                self.put("fired_tiles", top, "#736e61", "roof")
            # Gable infill follows each pitch down to the eave.
            for poly in pieces(patch.intersection(clip)):
                ring = np.array(poly.exterior.coords)
                for a, b in zip(ring, ring[1:]):
                    if abs(a[axis] - ridge) < 0.001 and abs(b[axis] - ridge) < 0.001:
                        continue
                    if max(z(a), z(b)) <= base + 0.012:
                        continue
                    self.quad(
                        "plaster_gables",
                        self.p(*a, base),
                        self.p(*b, base),
                        self.p(*b, z(b)),
                        self.p(*a, z(a)),
                        "#e2d9c4",
                        "wall",
                    )
                    if (a[1] + b[1]) * 0.5 >= patch.centroid.y:
                        self.rod(
                            "bargeboards", self.p(*a, z(a) + 0.015), self.p(*b, z(b) + 0.015), 0.13, TIMBER
                        )
        cross = outer.intersection(
            rectangle(ridge - 0.002, -350, ridge + 0.002, 350)
            if axis == 0
            else rectangle(-350, ridge - 0.002, 350, ridge + 0.002)
        )
        a, y, c, d = cross.bounds
        ends = ((ridge, y), (ridge, d)) if axis == 0 else ((a, ridge), (c, ridge))
        self.rod(
            "ridge_caps",
            self.p(*ends[0], base + rise + 0.23),
            self.p(*ends[1], base + rise + 0.23),
            0.23,
            "#898074",
            0.21,
        )
        if axis == 0:
            # The dark ties on the river-facing plaster gables are pegged into the roof edge.
            # Fit them to the real downhill boundary, including the irregular eastern gable.
            roof_edge = np.array(patch.exterior.coords)
            for a, b in zip(roof_edge, roof_edge[1:]):
                if abs(a[0] - b[0]) < 0.6 or (a[1] + b[1]) / 2 < patch.centroid.y:
                    continue
                a, b = sorted((a, b), key=lambda q: q[0])

                def face(x, h):
                    return self.p(x, np.interp(x, [a[0], b[0]], [a[1], b[1]]) + 0.082, h)

                for x in np.linspace(a[0] + 0.16, b[0] - 0.16, 5):
                    h = z(np.array([x, 0]))
                    if h - base < 0.23:
                        continue
                    self.quad(
                        "gable_trusses",
                        face(x - 0.075, base + 0.035),
                        face(x + 0.075, base + 0.035),
                        face(x + 0.075, h - 0.06),
                        face(x - 0.075, h - 0.06),
                        TIMBER,
                    )
                for fraction in (0.065, 0.48):
                    h = base + fraction * rise
                    left, right = (
                        max(a[0], ridge - half * (1 - fraction)),
                        min(b[0], ridge + half * (1 - fraction)),
                    )
                    if right - left > 0.20:
                        self.quad(
                            "gable_trusses",
                            face(left, h),
                            face(right, h),
                            face(right, h + 0.14),
                            face(left, h + 0.14),
                            TIMBER,
                        )

    def wings(self):
        self.put("stone_footing", sdk.extrude(self.plan(self.lot), 1.25, -1.02), "#948571", "wall")
        for i, (name, lo, hi, back, front, base, levels, step, cross_gable) in enumerate(WINGS):
            patch = self.lot.intersection(rectangle(lo, back, hi, front))
            rim = np.array(patch.exterior.coords)
            if not patch.exterior.is_ccw:
                rim = rim[::-1]
            ymax = patch.bounds[3]
            if base > 2.0:
                rear = patch.intersection(rectangle(lo, back - 1, hi, ymax - 2.15))
                self.put(
                    "recessed_storey", sdk.extrude(self.plan(rear), base - 0.17, 0.18), "#a99c85", "wall"
                )
                # Masonry bays behind the open piers follow the clipped rear wall.
                for a, b in zip(rear.exterior.coords, list(rear.exterior.coords)[1:]):
                    if abs(a[1] - (ymax - 2.15)) > 0.03 or abs(b[1] - (ymax - 2.15)) > 0.03:
                        continue
                    start, end = sorted((a[0], b[0]))
                    if end - start < 3.8:
                        continue
                    y = ymax - 2.15 + 0.044
                    for x in np.linspace(start + 1.25, end - 1.25, max(2, round((end - start) / 3.3))):
                        height = min(2.34, base - 0.48)
                        self.quad(
                            "undercroft_doors",
                            self.p(x - 0.62, y, 0.24),
                            self.p(x + 0.62, y, 0.24),
                            self.p(x + 0.62, y, height),
                            self.p(x - 0.62, y, height),
                            "#624f43",
                        )
                        self.quad(
                            "stone_lintels",
                            self.p(x - 0.80, y + 0.025, height),
                            self.p(x + 0.80, y + 0.025, height),
                            self.p(x + 0.80, y + 0.025, height + 0.24),
                            self.p(x - 0.80, y + 0.025, height + 0.24),
                            "#b5a68c",
                        )
            floor = sdk.extrude(self.plan(patch), 0.27, base - 0.25)
            self.put("terrace_floors", floor, "#ab9982", "floor")
            for serial, (a, c) in enumerate(zip(rim, rim[1:])):
                diff = c - a
                length = np.linalg.norm(diff)
                if length < 0.04:
                    continue
                facing = -diff[0] / length
                riverward = facing > 0.72
                side = abs(facing) < 0.4 and (
                    (c[1] > a[1] and name in ("east_gable", "gallery"))
                    or (c[1] < a[1] and name in ("west_gable", "west_return"))
                )
                self.wall(a, c, base, levels, step, name, i % 3, riverward, side, i * 8 + serial)
                if riverward:
                    for t in np.linspace(0.07, 0.93, max(2, round(length / 3.1))):
                        station, depth = a + t * diff
                        self.upright(
                            "open_undercroft",
                            self.p(station, depth - 0.24, 0.16),
                            self.p(station, depth - 0.24, base),
                            0.36,
                            "#88796a",
                        )
            self.roof(patch, 0 if cross_gable else 1, base + levels * step)

    def stair(self):
        # From the lower veranda, one red diagonal reaches a level gallery;
        # the second climbs beside the outer end house into its uphill doorway.
        nodes = [(-183.8, -2.70, 3.41), (-190.4, -0.78, 7.58), (-197.1, -0.02, 7.58), (-203.9, -2.44, 11.90)]
        for a, c in zip(nodes, nodes[1:]):
            p, q = self.p(*a), self.p(*c)
            side = q[:2] - p[:2]
            side = np.r_[-side[1], side[0], 0.0] / np.linalg.norm(side)
            steps = max(1, math.ceil(abs(q[2] - p[2]) / 0.183))
            for j in range(steps):
                left = p + (q - p) * j / steps
                right = p + (q - p) * (j + 1) / steps
                last = left.copy()
                last[2] = right[2]
                self.quad(
                    "outside_stair",
                    last - side * 0.62,
                    right - side * 0.62,
                    right + side * 0.62,
                    last + side * 0.62,
                    "#ac9985",
                    "floor",
                )
                if steps > 1:
                    self.quad(
                        "outside_stair_risers",
                        left - side * 0.62,
                        left + side * 0.62,
                        last + side * 0.62,
                        last - side * 0.62,
                        "#967a67",
                        "floor",
                    )
            for edge in (-1, 1):
                offset = side * edge * 0.65
                self.rod("red_stair_stringer", p + offset, q + offset, 0.18, "#a9473c", 0.25)
                self.rod(
                    "red_stair_rail", p + offset + [0, 0, 0.97], q + offset + [0, 0, 0.97], 0.09, "#b44c43"
                )
                self.quad(
                    "red_stair_apron",
                    p + offset + [0, 0, 0.12],
                    q + offset + [0, 0, 0.12],
                    q + offset + [0, 0, 0.46],
                    p + offset + [0, 0, 0.46],
                    "#a4443d",
                )
                for t in np.linspace(0.02, 0.98, max(3, round(np.linalg.norm((q - p)[:2]) / 0.84))):
                    foot = p + (q - p) * t + offset
                    self.upright(
                        "red_stair_balusters", foot + [0, 0, 0.4], foot + [0, 0, 0.98], 0.06, "#8d4940"
                    )
        # Flush end platforms connect the stair to the footprint at both doorways.
        for node, wall_depth in ((nodes[0], -3.8 - 2.15), (nodes[-1], -3.4)):
            s, y, z = node
            self.quad(
                "end_landings",
                self.p(s - 0.71, wall_depth - 0.10, z),
                self.p(s + 0.71, wall_depth - 0.10, z),
                self.p(s + 0.71, y + 0.18, z),
                self.p(s - 0.71, y + 0.18, z),
                "#a99580",
                "floor",
            )
            self.quad(
                "stair_doors",
                self.p(s - 0.49, wall_depth + 0.053, z),
                self.p(s + 0.49, wall_depth + 0.053, z),
                self.p(s + 0.49, wall_depth + 0.053, z + 2.10),
                self.p(s - 0.49, wall_depth + 0.053, z + 2.10),
                "#67574b",
                "wall",
            )
        for s, y, z in (nodes[1], nodes[-1]):
            self.upright(
                "landing_lamp_posts", self.p(s, y + 0.57, z), self.p(s, y + 0.57, z + 1.26), 0.084, "#796958"
            )
            self.put(
                "landing_lenses",
                sdk.translate(sdk.box(0.18, 0.14, 0.15), *self.p(s, y + 0.57, z + 1.33)),
                "#ebc895",
                "sign",
            )
            self.lamps.append([*self.p(s, y + 1.02, z + 1.46), 5.6])
        for s, y, z in (nodes[0], nodes[1], nodes[-1]):
            for d in (-0.5, 0.5):
                self.upright(
                    "bridge_columns", self.p(s, y + d, 0.10), self.p(s, y + d, z - 0.10), 0.23, "#847464"
                )

    def finish(self):
        self.wings()
        self.stair()
        for (name, color, role), meshes in self.parts.items():
            self.b.add(name, sdk.merge(meshes), sdk.hex_color(color), role)
        self.b.facade_lamps = np.array(self.lamps)
        return self.b


def build_building(spec):
    return CliffHouses(spec).finish()


def run_tests(b):
    assert b.storey_count == 6 and 28.0 < b.bounds()[1][2] < 31.5
    assert b.parts["ridge_caps"].mesh.extents[2] > 12.0
    assert b.parts["red_stair_rail"].mesh.extents[2] > 8.0
    assert len(b.facade_lamps) >= 3
