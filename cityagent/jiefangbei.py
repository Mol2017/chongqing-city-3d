"""Jiefangbei's pedestrian crossing, four shopping streets and their shopfronts."""

from collections import defaultdict
from copy import copy

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import substring, unary_union

from . import sdk, theatre

MONUMENT = "w589752618"
SQUARE = 1358370847
# Radial pedestrian ways, in order around the tower. Distances start at the square.
ARMS = {
    59146772: ("民族路", "Minzu Rd", 104.0, 13.5),
    589450449: ("邹容路", "Zourong Rd", 62.0, 11.5),
    59146776: ("民权路", "Minquan Rd", 106.0, 14.0),
    59146715: ("邹容路", "Zourong Rd", 98.0, 12.5),
}
WALKS = {SQUARE, *ARMS, 804790937, 804790938}
# The department store is named in the map. The other two parcels are unnamed.
SHOPS = {
    "w412612153": ("department", "#b7a076"),
    "w412612145": ("river", "#65767b"),
    "w923829979": ("cable", "#9b7964"),
}


def smooth(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class Layout:
    def __init__(self, ground, ways):
        spec = theatre.spec(MONUMENT)
        self.origin = np.array(spec["site"]["origin"])
        self.level = spec["site"]["ground_z"] - 0.025
        self.original = copy(ground)
        self.original.Z = ground.Z.copy()
        ways = {w["id"]: w["pts"] for w in ways if w["id"] in WALKS}
        ring = Polygon(ways[SQUARE])
        self.paths = {}
        pieces = [ring.buffer(27, quad_segs=10)]
        for wid, (_, _, reach, width) in ARMS.items():
            coords = np.array(ways[wid])
            if np.linalg.norm(coords[-1] - self.origin) < np.linalg.norm(
                coords[0] - self.origin
            ):
                coords = coords[::-1]
            full = LineString(coords)
            line = substring(full, 0.0, min(full.length - 0.2, reach))
            self.paths[wid] = line
            # Narrow back to the mapped walking strip at the far end.
            stem = substring(line, 0, line.length - 19)
            end = np.array(line.coords[-1])
            axis = end - line.coords[-2]
            normal = np.array([-axis[1], axis[0]]) / np.linalg.norm(axis)
            tip = LineString([end - 3.5 * normal, end + 3.5 * normal])
            shoulder = Point(stem.coords[-1]).buffer(width)
            pieces += [stem.buffer(width), unary_union([shoulder, tip]).convex_hull]
        self.domain = unary_union(pieces)
        self.footprint = theatre.footprint(spec)
        self.joins = []
        self.shop_lamps = []

    def height(self, xy):
        xy = np.atleast_2d(xy)
        d = np.linalg.norm(xy - self.origin, axis=1)
        raw = theatre.ground_height(self.original, xy)
        z = self.level + smooth((d - 22) / 75) * (raw + 0.17 - self.level)
        # Meet the height of each original street ribbon at the end of the new paving.
        for tip, axis, station, sense, profile in self.joins:
            rel = xy - tip
            u = rel @ axis
            w = smooth((u + 17) / 16) * (
                1.0 - smooth((np.abs(rel @ [-axis[1], axis[0]]) - 3.0) / 10)
            )
            w *= u < 5
            z += w * (np.interp(station + u * sense, profile.along, profile.z) - z)
        return z

    def grade(self, g):
        x, y = np.meshgrid(g.gx, g.gy)
        mask = np.hypot(x - self.origin[0], y - self.origin[1]) < 107
        xy = np.column_stack([x[mask], y[mask]])
        d = np.linalg.norm(xy - self.origin, axis=1)
        g.Z[mask] += (1 - smooth((d - 75) / 32)) * (self.height(xy) - 0.65 - g.Z[mask])

    def limit_tunnels(self, p):
        if p.way["id"] not in (1206032653, 1206032656):
            return
        for side in (-0.5, 0, 0.5):
            xy = p.xy + side * p.width * p.right
            for k in np.flatnonzero(shapely.intersects_xy(self.domain, *xy.T)):
                p.ceilings[k] = min(
                    p.ceilings.get(k, np.inf), self.height(xy[k])[0] - 5.1
                )

    def fit(self, network, obstacles):
        touching = [
            obstacles.geometries[i]
            for i in obstacles.query(self.domain, predicate="intersects")
            if not obstacles.geometries[i].equals(self.footprint)
        ]
        if touching:
            self.domain = self.domain.difference(unary_union(touching))
        for p in network.profiles:
            if p.way["id"] not in WALKS or p.way["id"] == SQUARE:
                continue
            line = LineString(p.xy)
            for point in shapely.get_parts(line.intersection(self.domain.boundary)):
                if point.geom_type != "Point":
                    continue
                station = line.project(point)
                after = line.interpolate(min(station + 0.75, line.length))
                before = line.interpolate(max(0, station - 0.75))
                if self.domain.covers(after) == self.domain.covers(before):
                    continue
                sense = -1 if self.domain.covers(after) else 1
                axis = np.array(after.coords[0]) - before.coords[0]
                axis *= sense / np.linalg.norm(axis)
                self.joins.append((np.array(point.coords[0]), axis, station, sense, p))


def stone(site, shape, layout, color, lift=0.0, spacing=3.2):
    if shape.area > 0.06:
        site.add(
            color,
            theatre.paved(shape, lambda xy: layout.height(xy) + lift, spacing),
            "pavement",
        )


def lantern(site, xy, z, axis, plaza=False):
    """Three opal globes on swept cast-metal arms, with a taller centre globe."""
    h = 5.15 if plaza else 4.45
    bronze, trim = "#50483d", "#968262"
    site.add(
        bronze,
        sdk.revolve(
            [
                (0, 0),
                (0.25, 0),
                (0.25, 0.13),
                (0.17, 0.25),
                (0.15, 0.73),
                (0.092, 0.87),
                (0.073, h - 0.38),
                (0.13, h - 0.33),
                (0, h - 0.33),
            ],
            sections=12,
            base=(*xy, z),
        ),
    )
    for side in (-1, 0, 1):
        mid = xy + side * 0.66 * axis
        top = z + h + (0.45 if not side else 0)
        path = [
            (*xy, z + h - 0.88),
            (*(xy + side * 0.22 * axis), z + h - 0.73),
            (*(xy + side * 0.54 * axis), z + h - 0.68),
            (*mid, z + h - 0.47),
            (*mid, top - 0.22),
        ]
        site.add(bronze, sdk.tube(path, 0.046, 8))
        site.add(trim, sdk.cylinder(0.15, 0.09, 12, (*mid, top - 0.25)))
        globe = sdk.scale(sdk.sphere(1, subdivisions=2), 0.205, 0.205, 0.255)
        site.add("#f1e6cf", sdk.translate(globe, *mid, top), 0.80)
    site.lights.append((*xy, z, 11.5 if plaza else 10.0))
    site.stats["globe_lamps"] += 1


def grate(site, xy, z, axis):
    slab = theatre.oriented_box
    n = np.array([-axis[1], axis[0]])
    site.add("#777770", slab((2.35, 2.35, 0.11), xy, z + 0.012, axis))
    for offset in (-0.95, -0.72, -0.49, 0.49, 0.72, 0.95):
        site.add(
            "#464b47", slab((2.10, 0.065, 0.024), xy + n * offset, z + 0.076, axis)
        )


def build(g, layout, network, obstacles):
    layout.fit(network, obstacles)
    site = theatre.Site(g, default_glow="pavement")
    site.lights.extend(layout.shop_lamps)
    site.rng = np.random.default_rng(19471010)
    c, domain = layout.origin, layout.domain
    stone(site, domain, layout, "#a9a39c")
    # Stone facing joins the finished walking deck to the coarser hillside on its margins.
    for poly in shapely.get_parts(domain):
        for ring in (poly.exterior, *poly.interiors):
            xy = np.asarray(LineString(ring.coords).segmentize(2.5).coords)
            top = layout.height(xy)
            base = np.minimum(theatre.ground_height(g, xy) - 0.55, top - 0.28)
            pair = np.arange(len(xy) - 1)
            n = len(xy)
            vertices = np.vstack(
                [np.column_stack([xy, top]), np.column_stack([xy, base])]
            )
            faces = np.vstack(
                [
                    np.column_stack([pair, pair + n, pair + 1]),
                    np.column_stack([pair + 1, pair + n, pair + n + 1]),
                ]
            )
            site.add("#8e8880", sdk.mesh_from(vertices, faces), "pavement")
    centre = Point(c)
    for rad, width, col in [
        (12.8, 0.24, "#676560"),
        (15.4, 0.10, "#8c7a64"),
        (17.0, 0.36, "#787773"),
        (18.0, 0.09, "#74716c"),
    ]:
        band = centre.buffer(rad, quad_segs=60).difference(
            centre.buffer(rad - width, quad_segs=60)
        )
        stone(site, band, layout, col, 0.035)
    # Insets and drainage strips follow the map around bends; the open middle stays clear.
    people = []
    clear = domain.buffer(-0.50)
    for i, (wid, line) in enumerate(layout.paths.items()):
        name, en, _, width = ARMS[wid]

        def frame(s):
            q = np.array(line.interpolate(s).coords[0])
            d = (
                np.array(line.interpolate(min(line.length, s + 1)).coords[0])
                - line.interpolate(max(0.0, s - 1)).coords[0]
            )
            d /= np.linalg.norm(d)
            return q, d, np.array([-d[1], d[0]])

        inner = LineString([c, *line.coords])
        for side in (-1, 1):
            for offset, strip, col in [
                (6.65, 0.20, "#797771"),
                (7.13, 0.12, "#c4b291"),
            ]:
                pattern = inner.offset_curve(side * offset).buffer(
                    strip / 2, cap_style="flat"
                )
                stone(
                    site,
                    pattern.intersection(domain).difference(centre.buffer(18)),
                    layout,
                    col,
                    0.045,
                )
        for s in np.arange(6, line.length - 15, 17.5):
            q, along, normal = frame(s)
            for side in (-1, 1):
                tree = q + side * (width - 3.75) * normal
                if clear.covers(Point(tree).buffer(2.65)):
                    z = layout.height(tree)[0]
                    grate(site, tree, z, along)
                    site.tree(
                        tree,
                        z + 0.06,
                        2.05 + 0.32 * site.rng.random(),
                        (i + int(s)) % 3,
                    )
                    pos = tree - 3.6 * along
                    if clear.covers(Point(pos).buffer(1.55)):
                        site.bench(pos, layout.height(pos)[0], along)
                if int(round((s - 6) / 17.5)) % 2 == (1 if side < 0 else 0):
                    p = q + side * (width - 4.0) * normal + 3.6 * along
                    if clear.covers(Point(p).buffer(0.95)):
                        lantern(site, p, layout.height(p)[0], normal)
        q, along, normal = frame(2.0)
        p = q + normal * 6.8
        if clear.covers(Point(p).buffer(1.0)):
            site.sign(p, layout.height(p)[0], -along, name, en)
            face = dict(
                site.signs[-1],
                name="解放碑",
                en="Jiefangbei",
                xy=(p + along * 0.119).round(3).tolist(),
                front=along.round(5).tolist(),
            )
            site.signs.append(face)
        # Sightseers in pairs or loose groups, with gaps where the four streets meet.
        for s in np.arange(-11, line.length - 8, 8.4):
            q, d, n = frame(max(0.1, s))
            if s < 0:
                q += d * s
            group = (
                q + site.rng.uniform(-5.4, 5.4) * n + site.rng.uniform(-2.0, 2.0) * d
            )
            for shift in range(int(site.rng.integers(1, 4))):
                p = group + shift * (0.59 * d + 0.46 * n)
                if clear.covers(Point(p)) and np.linalg.norm(p - c) > 15.6:
                    people.append(p)
    for a in np.deg2rad([13, 102, 190, 278]):
        d = np.array([np.cos(a), np.sin(a)])
        xy = c + d * 21.0
        lantern(site, xy, layout.height(xy)[0], np.array([-d[1], d[0]]), True)
    theatre.visitors(site, people, layout.height)
    site.stats.update(
        {"pedestrian_arms": len(layout.paths), "paving_m2": round(domain.area)}
    )
    return site.finish()


def dress_frontage(b, layout):
    """Put glazed bays at sidewalk height, retaining each mapped building's upper mass."""
    artwork, tint = SHOPS[b.id]
    o = np.array(b.spec["site"]["origin"])
    gz = b.spec["site"]["ground_z"]
    zone = min(b.zones.values(), key=lambda z: z.base)
    edges = []
    for e in zone.edges(min_length=9.0, simplify=0):
        mid = o + e.point(e.length / 2, 0)[:2]
        to_plaza = layout.origin - mid
        if (
            np.dot(e.normal, to_plaza) > np.linalg.norm(to_plaza) * 0.29
            and np.linalg.norm(to_plaza) < 92
        ):
            edges.append(e)

    def exposure(e):
        to_plaza = layout.origin - o - e.point(e.length / 2, 0)[:2]
        return e.length * np.dot(e.normal, to_plaza) / np.linalg.norm(to_plaza)

    poster_edge = max(edges, key=exposure, default=None)
    groups = defaultdict(list)
    displays = []
    for e in edges:
        bays = max(2, int(round(e.length / 4.35)))
        width = e.length / bays
        heights = (
            layout.height(
                o + e.origin + np.outer((np.arange(bays) + 0.5) * width, e.direction)
            )
            - gz
        )
        canopy = max(heights) + 4.85
        lintel = min(zone.top - 0.65, canopy + 7.4)
        for j, z in enumerate(heights):
            u, v = j * width, (j + 1) * width
            groups["plinth"].append(
                sdk.wall_slab(e, u, v, min(z - 0.64, -0.4), z + 0.38, 0.47)
            )
            groups["glass"].append(
                sdk.wall_panel(e, u + 0.10, v - 0.10, z + 0.36, canopy - 0.17, 0.49)
            )
            groups["frame"].append(
                sdk.wall_slab(e, u + 0.04, u + 0.17, z + 0.30, canopy, 0.55)
            )
            groups["frame"].append(
                sdk.wall_slab(e, u + 0.10, v - 0.10, z + 3.04, z + 3.14, 0.56)
            )
            groups["frame"].append(
                sdk.wall_slab(
                    e,
                    u + 0.56 * width,
                    u + 0.56 * width + 0.065,
                    z + 0.36,
                    z + 3.06,
                    0.55,
                )
            )
            # Recessed displays and doors sit below the canopy on each shop's own threshold.
            if j % 3 == 1:
                for u0 in (u + 0.45 * width, u + 0.55 * width):
                    groups["brass"].append(
                        sdk.wall_slab(e, u0, u0 + 0.052, z + 1.05, z + 1.64, 0.68)
                    )
                p = o + e.point((u + v) / 2, 0, 1.75)[:2]
                layout.shop_lamps.append((*p, layout.height(p)[0], 6.8))
            else:
                for h in (0.83, 1.62):
                    groups["shelves"].append(
                        sdk.wall_slab(
                            e, u + 0.32, v - 0.35, z + h, z + h + 0.075, 0.595
                        )
                    )
                    for k in range(5):
                        a = u + 0.47 + k * (width - 0.98) / 5
                        w = 0.22 + 0.12 * ((k + j) % 3)
                        high = 0.21 + 0.14 * ((2 * k + j) % 3)
                        groups[("ochre", "linen", "teal")[(k + 2 * j) % 3]].append(
                            sdk.wall_panel(
                                e, a, a + w, z + h + 0.08, z + h + 0.08 + high, 0.59
                            )
                        )
            groups["canopy"].append(sdk.wall_slab(e, u, v, canopy, canopy + 0.38, 1.62))
            groups["lamps"].append(
                sdk.wall_panel(
                    e, u + 0.15, v - 0.15, canopy + 0.09, canopy + 0.145, 1.64
                )
            )
            if lintel > canopy + 1:
                groups["upper"].append(
                    sdk.wall_panel(e, u + 0.12, v - 0.12, canopy + 0.38, lintel, 0.35)
                )
                for step in (1, 2):
                    u0 = u + step * width / 3
                    groups["frame"].append(
                        sdk.wall_panel(e, u0, u0 + 0.060, canopy + 0.38, lintel, 0.40)
                    )
                groups["piers"].append(
                    sdk.wall_slab(e, u, u + 0.27, canopy + 0.36, lintel + 0.25, 0.59)
                )
                groups["frame"].append(
                    sdk.wall_slab(e, u, v, canopy + 3.75, canopy + 3.90, 0.42)
                )
        if e is poster_edge:
            # An original city poster, scaled to the actual front and flanked by upper-floor glazing.
            low, high = canopy + 1.05, min(zone.top - 0.85, canopy + 14.1)
            w = min(e.length * 0.80, (high - low) * 1.50)
            if high - low > 3:
                u = e.length / 2
                groups["surround"].append(
                    sdk.wall_slab(
                        e,
                        u - w / 2 - 0.45,
                        u + w / 2 + 0.45,
                        low - 0.48,
                        high + 0.48,
                        0.86,
                    )
                )
                groups["screen"].append(
                    sdk.wall_panel(e, u - w / 2, u + w / 2, low, high, 0.90)
                )
                displays.append(
                    dict(
                        art=artwork,
                        at=e.point(u, (high + low) / 2, 0.93).tolist(),
                        normal=e.normal.tolist(),
                        width=round(w, 3),
                        height=round(high - low, 3),
                    )
                )
    palette = {
        "plinth": ("#827d75", "wall"),
        "glass": ("#46666a", "glass"),
        "upper": ("#567079", "glass"),
        "frame": ("#484a49", "structure"),
        "brass": ("#b9a077", "structure"),
        "shelves": ("#896b4e", "structure"),
        "ochre": ("#bc6852", "ornament"),
        "linen": ("#cfbca0", "ornament"),
        "teal": ("#6d9c98", "ornament"),
        "piers": (tint, "structure"),
        "canopy": (tint, "structure"),
        "lamps": ("#f0dfb8", "equipment"),
        "surround": (tint, "structure"),
        "screen": ("#45484a", "sign"),
    }
    for key, meshes in groups.items():
        color, role = palette[key]
        b.add("retail_" + key, sdk.merge(meshes), sdk.hex_color(color), role)
    b.displays = displays
