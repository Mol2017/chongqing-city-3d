"""Public waterfront paths and tidal margins in the city's terrain coordinate system."""

from collections import defaultdict

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, unary_union
from shapely.strtree import STRtree

from . import chaotianmen, river_landings, road_graph, sdk, theatre
from .ground import CELL
from .theatre import ground_height, linear_parts, oriented_box, xyz

WALKS = {"footway", "pedestrian", "cycleway", "steps", "path"}
STONE, COPING, STEEL, SEAT, LENS = "#8e8573", "#c1b6a0", "#565c56", "#967757", "#ffe2ae"
SUBDIVISIONS = 4


def runs(mask):
    bounds = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return zip(bounds[::2], bounds[1::2])


class BankCurve:
    """A bounded horizontal adjustment of the mainland's terrain/water intersection."""

    MAX_SHIFT = 3.0
    REACH = 20.0

    def __init__(self, g, rows, fixed):
        self.origin = np.array([g.gx[0], g.gy[0]])
        self.step = CELL / SUBDIVISIONS
        nr, nc = np.array(g.Z.shape) - 1
        self.field = np.zeros((nr * SUBDIVISIONS + 1, nc * SUBDIVISIONS + 1, 2), np.float32)
        self.refine = np.zeros(nr * nc, bool)
        stations, offsets = [], []
        for bank, xy, normal, found in rows:
            if bank == "江心洲":
                continue
            for a, b in runs(found):
                if b - a < 5:
                    continue
                p, n = xy[a:b], normal[a:b]
                # Samples are spaced 4 m along the mapped bank. Filter across roughly
                # half a DEM cell, retaining only motion normal to the original bank.
                target = gaussian_filter1d(p, 3.0, axis=0, mode="nearest")
                shift = np.clip(((target - p) * n).sum(axis=1), -self.MAX_SHIFT, self.MAX_SHIFT)
                ends = np.minimum(np.arange(len(p)), np.arange(len(p))[::-1])
                stations.append(p)
                offsets.append(n * (shift * np.minimum(ends / 3, 1))[:, None])
        if not stations:
            return

        tree = cKDTree(np.vstack(stations))
        x, y = np.meshgrid(g.gx[:-1] + CELL / 2, g.gy[:-1] + CELL / 2)
        centres = np.column_stack([x.ravel(), y.ravel()])
        cells = np.flatnonzero(tree.query(centres)[0] <= self.REACH + CELL / np.sqrt(2))
        row, col = np.divmod(cells, nc)
        stride = self.field.shape[1]
        base = (row * stride + col) * SUBDIVISIONS
        stencil = np.arange(SUBDIVISIONS + 1)
        nodes = base[:, None] + (stencil[:, None] * stride + stencil).ravel()
        ids = np.unique(nodes)
        row, col = np.divmod(ids, stride)
        points = self.origin + self.step * np.column_stack([col, row])
        d, near = tree.query(points, k=5)
        weights = (1 + (d / 2.5) ** 2) ** -2
        shift = (weights[:, :, None] * np.vstack(offsets)[near]).sum(axis=1) / weights.sum(axis=1)[:, None]
        strength = np.clip((self.REACH - d[:, 0]) / (self.REACH - self.step), 0, 1)
        flat = self.field.reshape(-1, 2)
        flat[ids] = shift
        # Blend neighbouring estimates before pinning the margins. Abrupt reversals
        # in single-cell gravel notches would otherwise pinch the intervening triangle.
        smooth = gaussian_filter(self.field, (0.6, 0.6, 0), radius=1, mode="constant")

        # One full fine-cell diagonal pins every triangle intersecting a quay,
        # road, bridge landing, island or the crop boundary. Ease away from it.
        pin = self.step * np.sqrt(2)
        match, dist = STRtree(fixed).query_nearest(
            shapely.points(points), max_distance=pin + 10, return_distance=True, all_matches=False
        )
        strength[match[0]] *= np.clip((dist - pin) / 10, 0, 1)
        strength = strength**2 * (3 - 2 * strength)
        flat[ids] = smooth.reshape(-1, 2)[ids] * strength[:, None]
        # Refine *both* neighbours of a moving edge, including submerged cells.
        self.refine[cells] = np.any(flat[nodes] != 0, axis=(1, 2))

    def offset(self, xy):
        """Barycentric transport on the same SW–NE triangles as the visible ground."""
        nr, nc = self.field.shape[:2]
        q = np.clip((xy - self.origin) / self.step, 0, [nc - 1, nr - 1])
        ij = np.minimum(q.astype(int), [nc - 2, nr - 2])
        j, i = ij.T
        u, v = np.hsplit(q - ij, 2)
        return (
            (1 - np.maximum(u, v)) * self.field[i, j] + np.maximum(u - v, 0) * self.field[i, j + 1]
            + np.minimum(u, v) * self.field[i + 1, j + 1] + np.maximum(v - u, 0) * self.field[i + 1, j]
        )


class Banks:
    def __init__(self, g, district, footprints=(), promenades=()):
        self.g = g
        self.water = max((Polygon(p["outer"], p["inners"]) for p in district["water"]), key=lambda p: p.area)
        self.channel = Polygon(self.water.exterior)
        domain = box(g.gx[0], g.gy[0], g.gx[-1], g.gy[-1])
        quay = LineString(chaotianmen.shore_samples(g, district)[0]).buffer(67)
        self.graded = unary_union([quay, theatre.WINDOW])
        self.protected = unary_union([self.graded, *promenades])
        self.lights = []
        self.landing_ways = set()
        self.revetments = []
        self.groups = defaultdict(list)
        self.stats = {
            "bank_m": defaultdict(int),
            "walk_m": defaultdict(int),
            "lookouts": 0,
            "lamps": 0,
            "stone_groups": 0,
            "sedge_groups": 0,
            "stair_nosings": 0,
            "walk_drains": 0,
            "stair_handrail_m": 0,
        }
        self.rows = []
        lines = []
        for land in domain.difference(self.water).geoms:
            if land.contains(Point(-600, 0)):
                bank = "渝中"
            elif land.contains(Point(-900, 2600)):
                bank = "江北"
            elif land.contains(Point(1800, -1200)):
                bank = "南岸"
            else:
                bank = "江心洲"
            # For an oriented land polygon, the normal to the left points inland.
            ring = orient(land, sign=1).exterior
            clipped = ring.intersection(domain.buffer(-3))
            if clipped.geom_type == "MultiLineString":
                clipped = linemerge(clipped, directed=True)
            for line in linear_parts(clipped):
                if line.length < 12:
                    continue
                lines.append(line)
                xy, _, _ = theatre.sample(line, 4.0)
                xy = gaussian_filter1d(xy, 1.15, axis=0, mode="wrap" if line.is_ring else "nearest")
                tangent = np.gradient(xy, axis=0)
                tangent /= np.maximum(0.001, np.linalg.norm(tangent, axis=1, keepdims=True))
                inland = np.column_stack([-tangent[:, 1], tangent[:, 0]])
                # The wet edge of the rendered 20 m DEM can lie either side of the OSM line.
                distances = np.arange(-33.0, 34.0, 3.0)
                cross = xy[:, None] + inland[:, None] * distances[None, :, None]
                height = ground_height(g, cross.reshape(-1, 2)).reshape(cross.shape[:2]) - g.level
                crosses = (height[:, :-1] <= 0) & (height[:, 1:] > 0)
                idx = np.argmin(np.where(crosses, np.abs(distances[:-1] + 1.5), 1000.0), axis=1)
                ix = np.arange(len(xy))
                offset = distances[idx] - 3 * height[ix, idx] / np.maximum(
                    0.001, height[ix, idx + 1] - height[ix, idx]
                )
                xy += inland * np.where(crosses.any(axis=1), offset, 0.0)[:, None]
                self.rows.append((bank, xy, inland, crosses.any(axis=1)))
                self.stats["bank_m"][bank] += round(line.length)
        self.xy = np.vstack([row[1] for row in self.rows])
        self.inland = np.vstack([row[2] for row in self.rows])
        self.names = np.concatenate([np.repeat(row[0], len(row[1])) for row in self.rows])
        self.tree = cKDTree(self.xy)
        # The original island DEM extends into the collar under each modelled reef.
        fixed = [
            self.protected, domain.boundary, *(Polygon(r).buffer(CELL) for r in self.water.interiors), *footprints
        ]
        for w in district["ways"]:
            if w["tunnel"] or w["kind"] not in ("road", "rail", "bridge_area"):
                continue
            if w["kind"] == "bridge_area" and len(w["pts"]) >= 3:
                fixed.append(Polygon(w["pts"]).buffer(0))
            else:
                width = max(road_graph.WIDTH.get(w["class"], 4), 3.35 * (w.get("lanes") or 1))
                fixed.append(LineString(w["pts"]).buffer(width / 2 + 1.5, quad_segs=2))
        self.curve = BankCurve(g, self.rows, fixed)
        self.walk_zone = (
            unary_union(lines).buffer(82).difference(self.water.buffer(0.3)).difference(self.protected)
        )
        shapely.prepare(self.walk_zone)
        ends = [
            q
            for w in district["ways"]
            if w["kind"] == "road" and not w["tunnel"]
            for q in (w["pts"][0], w["pts"][-1])
        ]
        self.junctions = cKDTree(ends)

    def add(self, color, mesh, glow=0):
        self.groups[color, glow].append(mesh)

    def theatre_foreshore(self, xy, inland, clear, instances, paths, buildings):
        """Bedded sandstone and seasonal shingle exposed below Jiangbeizui's park promenade."""
        rng = np.random.default_rng(964676427)
        # Follow the exposed eastern bend past the theatre towards the park.
        bend = ((xy[:, 0] - 120) / 140) ** 2 + ((xy[:, 1] - 1340) / 205) ** 2
        park = ((xy[:, 0] + 85) / 225) ** 2 + ((xy[:, 1] - 1785) / 285) ** 2
        reach = np.minimum(bend, park)
        for a, b in runs(clear & (reach < 1)):
            if b - a < 4:
                continue
            bank = xy[a:b]
            normals = inland[a:b]
            along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(bank, axis=0), axis=1))]
            # Narrow bedding planes project into the water in overlapping, tapering noses.
            for k, centre in enumerate(np.arange(10, along[-1], 25.0)):
                radius = 10.5 + 2.2 * np.sin(k * 1.63)
                middle = abs(along - centre) < radius
                if middle.sum() < 3:
                    continue
                t = np.clip((along[middle] - centre) / radius, -1, 1)
                envelope = 1 - t * t
                for band, colour in enumerate(("#696e64", "#918575", "#a5967f")):
                    if (k + band * 3) % 5 == 0:
                        continue
                    across = -1.6 + band * 2.8 + 1.8 * t + 1.25 * np.sin(t * 2.1 + k * 0.82)
                    rear = bank[middle] + normals[middle] * across[:, None]
                    broken = 0.75 + 0.4 * np.sin(t * 6.7 + k) + 0.20 * np.cos(t * 13.0 + band)
                    nose = rear - normals[middle] * (envelope * broken * (2.4 + band * 0.46))[:, None]
                    z_back = ground_height(self.g, rear) + 0.16 + envelope * 0.28
                    z_land = ground_height(self.g, nose)
                    z_front = np.maximum(z_land + 0.06, z_back - 0.12 - envelope * 0.16)
                    if np.max(z_front) < self.g.level - 0.08:
                        continue
                    z_front = z_land + np.clip(z_front - z_land, 0.045, 0.64 + 0.3 * envelope)
                    front = xyz(nose, z_front)
                    self.add(colour, chaotianmen.strip(xyz(rear, z_back), front))
                    joint = xyz(nose + normals[middle] * 0.06, z_front - 0.19)
                    self.add("#686659", chaotianmen.strip(front, joint))
                    self.add(
                        "#837867",
                        chaotianmen.strip(
                            joint,
                            xyz(nose + normals[middle] * 0.18, np.minimum(z_front - 0.22, z_land - 0.12)),
                        ),
                    )
                    self.stats["theatre_shelves"] += 1
            for i in range(0, len(bank), 2):
                n = normals[i]
                tangent = np.array([n[1], -n[0]])
                direction = np.arctan2(tangent[1], tangent[0])
                for _ in range(19):
                    q = bank[i] + tangent * rng.normal(0, 2.9) + n * rng.uniform(-2.4, 6.7)
                    z = ground_height(self.g, q)[0]
                    if not self.g.level - 0.75 < z < self.g.level + 4.8:
                        continue
                    size = rng.uniform(0.2, 1.05)
                    wet = z < self.g.level + 0.55
                    colours = (
                        ("#62665c", "#757266", "#666959") if wet else ("#a09178", "#b2a089", "#958978")
                    )
                    instances["rock", rng.choice(colours)].append(
                        (
                            *q,
                            z - 0.04,
                            direction + rng.normal(0, 0.45),
                            size * 1.25,
                            size * 0.76,
                            size * 0.64,
                        )
                    )
                    self.stats["theatre_shingle"] += 1
                # On the northern shoulder, broken flood deposits reach upslope
                # almost to the parallel park path. Leave its access stairs clear.
                if np.linalg.norm(bank[i] - [-128, 1890]) < 160:
                    for j in range(12):
                        q = bank[i] + tangent * rng.normal(0, 3.0) + n * rng.uniform(8, 32)
                        z = ground_height(self.g, q)[0]
                        clearance = Point(q).buffer(1.6)
                        if (
                            z < self.g.level + 2
                            or paths.query(clearance, predicate="intersects").size
                            or buildings.query(clearance, predicate="intersects").size
                        ):
                            continue
                        size = rng.uniform(0.72, 2.4)
                        if j % 3 == 0:
                            instances["rock", rng.choice(("#897b65", "#ac987d", "#998973"))].append(
                                (*q, z - 0.12, direction + 0.22, size * 1.55, size * 0.78, size * 0.80)
                            )
                        else:
                            instances["sedge", rng.choice(("#9c9969", "#a8a072", "#78814e"))].append(
                                (*q, z - 0.05, direction + rng.uniform(-1, 1), size * 0.72, size * 0.72, size)
                            )
                        self.stats["theatre_upper_bank_groups"] += 1
                # Narrow swathes of sedge settle above the frequently scoured rock.
                if np.sin(i * 0.23) < -0.12:
                    continue
                for _ in range(15):
                    q = bank[i] + tangent * rng.normal(0, 3.4) + n * rng.uniform(7, 16)
                    z = ground_height(self.g, q)[0]
                    if not self.g.level + 1.2 < z < self.g.level + 7.6:
                        continue
                    disk = Point(q).buffer(0.8)
                    if (
                        paths.query(disk, predicate="intersects").size
                        or buildings.query(disk, predicate="intersects").size
                    ):
                        continue
                    size = rng.uniform(0.69, 1.53)
                    colour = rng.choice(("#798051", "#87905b", "#999268"))
                    instances["sedge", colour].append(
                        (*q, z - 0.06, direction + rng.uniform(-1, 1), size, size, size)
                    )
                    self.stats["theatre_sedges"] += 1

    def jiabin_revetment(self, xy, normal, paths):
        """Stone facing from the Xinyi landing west under Qiansimen, on the DEM waterline."""
        level = self.g.level
        # The mapped Xinyi ramp cuts diagonally across the bank at the east end.
        # Use its bank-side terminal plane, shared with the adjacent stone quay.
        end = np.array([18.657, 686.277])
        along = (xy - end) @ [-0.844, -0.537]
        zone = (along >= 0) & (xy[:, 0] > -390) & (xy[:, 1] > 455) & (xy[:, 1] < 715)
        for a, b in runs(zone):
            if b - a < 3:
                continue
            edge, inland = xy[a:b], normal[a:b]
            dist = np.r_[0.0, np.linalg.norm(np.diff(edge, axis=0), axis=1).cumsum()]
            # The submerged toe and dry lip meet the actual terrain at every
            # transect. Finish in riprap at either end of the masonry works.
            taper = np.clip(np.minimum(dist, dist[-1] - dist) / 12, 0, 1)
            width = 2.2 + taper * (6.2 + 1.15 * np.sin(dist / 37))
            outer = edge - 2.7 * inland
            rear = edge + width[:, None] * inland
            top = ground_height(self.g, rear) + 0.15 * taper
            toe = np.minimum(ground_height(self.g, outer), level - 0.58)
            for k in range(5):
                f, h = k / 5, (k + 1) / 5
                left, right = outer + f * (rear - outer), outer + h * (rear - outer)
                lower = np.maximum(ground_height(self.g, left) + 0.04 * taper, toe + f * (top - toe))
                upper = np.maximum.reduce(
                    [
                        lower + 0.045 * taper,
                        ground_height(self.g, right) + 0.05 * taper,
                        toe + h * (top - toe),
                    ]
                )
                self.add(
                    ("#796e60", "#8d806b", "#968976", "#a19783", "#ada38e")[k],
                    chaotianmen.strip(xyz(left, upper), xyz(right, upper)),
                )
                self.add("#827867", chaotianmen.strip(xyz(left, lower - 0.32), xyz(left, upper)))
                # Joints run across each course with alternate half-block offsets.
                left_top, right_top = xyz(left, upper), xyz(right, upper)
                for j in range(1 + k % 2, len(edge) - 1, 2):
                    p, q = left_top[j], right_top[j]
                    delta = (edge[j + 1] - edge[j - 1]) * 0.005
                    ends = np.vstack([p, q]) + [0, 0, 0.012]
                    self.add("#686456", chaotianmen.strip(ends, ends + [*delta, 0]))
            # Terraced planting and a narrow dry maintenance walk above the flood
            # shelves. Taper down to the ground wherever a mapped ramp crosses.
            keep = np.ones(len(edge), dtype=bool)
            for offset in (0, 3, 7, 10):
                hit = paths.query(shapely.points(rear + offset * inland), predicate="intersects")[0]
                keep[hit] = False
            for start, stop in runs(keep):
                if stop - start < 4:
                    continue
                sl = slice(start, stop)
                pack = (
                    np.clip(np.minimum(dist[sl] - dist[start], dist[stop - 1] - dist[sl]) / 9, 0, 1)
                    * taper[sl]
                )
                base, n = rear[sl], inland[sl]
                lip = base + (3.6 * pack)[:, None] * n
                back = base + (7.2 * pack)[:, None] * n
                high = ground_height(self.g, back) + 0.17 * pack
                curb = base + (0.45 * pack)[:, None] * n
                self.add(
                    "#9a947e", chaotianmen.strip(xyz(base, top[sl] - 0.18), xyz(curb, high - 0.16 * pack))
                )
                self.add("#c5b79e", chaotianmen.strip(xyz(curb, high - 0.16 * pack), xyz(curb, high)))
                self.add("#b4a38d", chaotianmen.strip(xyz(curb, high), xyz(lip, high)))
                self.add("#93936d", chaotianmen.strip(xyz(lip, high), xyz(back, high)))
                for j in range(3, len(base) - 2, 4):
                    if pack[j] < 0.7:
                        continue
                    t = np.array([n[j, 1], -n[j, 0]])
                    center = curb[j] + n[j] * 0.19
                    self.add("#867864", oriented_box((1.65, 0.36, 0.74), center, high[j] + 0.37, t))
                    self.add(
                        LENS, oriented_box((1.32, 0.05, 0.12), center - n[j] * 0.184, high[j] + 0.57, t), 0.79
                    )
                    self.lights.append((*center, high[j] + 0.57, "low"))
                    # Low clumps stay inside the wider planting bed behind the walk.
                    for off in (-0.90, 0.46, 1.3):
                        shrub = sdk.sphere(1, subdivisions=1)
                        shrub.apply_scale([1.10, 0.80, 0.65])
                        shrub.apply_translation([*(lip[j] + 1.25 * n[j] + off * t), high[j] + 0.31])
                        self.add("#77815c" if off > 0 else "#657551", shrub)
            self.stats["jiabin_revetment_m"] += round(dist[-1])
            self.revetments.append(Polygon(np.vstack([outer, (rear + 7.2 * inland)[::-1]])).buffer(0))
        return zone

    def wet_margin(self, district, obstacles):
        """Irregular sandstone bedding and moisture-loving vegetation at the actual waterline."""
        rng = np.random.default_rng(914157)
        # A low asymmetrical, fractured slab with angled sides, shared by all instances.
        outline = np.array(
            [[-0.96, -0.33], [-0.22, -0.87], [0.68, -0.69], [1.0, 0.03], [0.53, 0.68], [-0.42, 0.79]]
        )
        vertices = np.vstack(
            [
                xyz(outline * 0.85, -0.34),
                xyz(outline, 0.08),
                xyz(outline * 0.68 + [0.08, 0.04], [0.47, 0.39, 0.32, 0.41, 0.55, 0.49]),
            ]
        )
        faces = [(12, 12 + i, 13 + i) for i in range(1, 5)]
        for base in (0, 6):
            for i in range(6):
                j = (i + 1) % 6
                faces.extend([(base + i, base + j, base + 6 + j), (base + i, base + 6 + j, base + 6 + i)])
        rock = sdk.mesh_from(vertices, faces)
        blades, blade_faces = [], []
        for angle in np.linspace(0, 2 * np.pi, 11, endpoint=False):
            d = np.array([np.cos(angle), np.sin(angle)])
            n = np.array([-d[1], d[0]])
            q = d * rng.uniform(0.06, 0.32)
            mid = q + d * rng.uniform(0.15, 0.44)
            tip = mid + d * rng.uniform(0.17, 0.66)
            h = rng.uniform(0.68, 1.25)
            i = len(blades)
            blades.extend(
                [(*q, 0.0), (*(mid + n * 0.055), h * 0.57), (*tip, h), (*(mid - n * 0.055), h * 0.57)]
            )
            blade_faces.extend([(i, i + 1, i + 3), (i + 1, i + 2, i + 3)])
        sedge = sdk.mesh_from(blades, blade_faces)
        crown = sdk.sphere(1.0, subdivisions=1)
        trunk = sdk.cylinder(1.0, 1.0, 7)
        planted_clearance = STRtree(
            [
                LineString(w["pts"]).buffer(
                    8 if w["class"] in ("primary", "secondary", "trunk", "motorway") else 3
                )
                for w in district["ways"]
                if not w["tunnel"] and w["kind"] in ("road", "rail")
            ]
        )
        self.stats.update(dict.fromkeys(("rock_ledges","shrub_groups","theatre_shelves","theatre_shingle","theatre_sedges"), 0))
        self.stats["jiabin_revetment_m"] = 0
        self.stats["theatre_upper_bank_groups"] = 0
        instances = defaultdict(list)
        for bank, xy, n, crossing in self.rows:
            if bank == "江心洲":
                continue  # Individual island meshes supply terrain, cobbles and vegetation here.
            clear = ~shapely.intersects_xy(self.protected, *xy.T) & crossing
            if bank == "渝中":
                clear &= ~self.jiabin_revetment(xy, n, planted_clearance)
            if bank == "江北":
                self.theatre_foreshore(xy, n, clear, instances, planted_clearance, obstacles)
            grade = (ground_height(self.g, xy + n * 11) - self.g.level) / 11
            seam = np.sin(xy[:, 0] * 0.016 + xy[:, 1] * 0.022 + np.sin(xy[:, 0] * 0.028))
            for a, b in runs(clear & (grade > 0.30) & (grade < 1.65) & (seam > 0.12)):
                if b - a < 4:
                    continue
                sub = xy[a:b]
                inland = n[a:b]
                envelope = np.sin(np.linspace(0, np.pi, b - a)) ** 0.65
                for k, color in enumerate(("#706e62", "#948873", "#a79a82")):
                    high = sub + inland * (2.5 + 2.9 * k + 0.65 * seam[a:b])[:, None]
                    low = high - inland * (envelope * (1.18 + 0.72 * k))[:, None]
                    z = ground_height(self.g, high)
                    exposed = z - ground_height(self.g, low)
                    top = z + 0.08 + envelope * 0.17
                    lip = top - np.clip(exposed * 0.29, 0, 0.6)
                    inside = (top > self.g.level + 0.10) & (exposed > 0.18)
                    for i, j in runs(inside):
                        if j - i < 3:
                            continue
                        s = slice(i, j)
                        outer = xyz(low[s], lip[s])
                        self.add(color, chaotianmen.strip(xyz(high[s], top[s]), outer))
                        self.add(
                            "#726d5f",
                            chaotianmen.strip(outer, xyz(low[s], ground_height(self.g, low[s]) - 0.10)),
                        )
                        self.stats["rock_ledges"] += 1
            for i in range(2, len(xy) - 2, 7):
                if not clear[i] or not (0.04 < grade[i] < 1.08) or seam[i] < -0.62:
                    continue
                tangent = np.array([n[i, 1], -n[i, 0]])
                group = 0
                for _ in range(rng.integers(2, 6)):
                    q = xy[i] + n[i] * rng.uniform(9, 25) + tangent * rng.normal(0, 4.9)
                    z = ground_height(self.g, q)[0]
                    h = rng.uniform(1.6, 4.7)
                    if not self.g.level + 2.8 < z < self.g.level + 17:
                        continue
                    disk = Point(q).buffer(h * 0.55)
                    if (
                        planted_clearance.query(disk, predicate="intersects").size
                        or obstacles.query(disk, predicate="intersects").size
                    ):
                        continue
                    base = z - 0.12
                    instances["trunk", "#685f4c"].append((*q, base, 0, h * 0.036, h * 0.036, h * 0.76))
                    for k in range(4):
                        angle = k * 2.39 + rng.uniform(-0.4, 0.4)
                        arm = np.array([np.cos(angle), np.sin(angle)]) * h * (0.24 if k < 3 else 0.09)
                        pos = q + arm
                        shade = rng.choice(["#65794e", "#596d4c", "#718357", "#78895b"])
                        size = h * rng.uniform(0.26, 0.4)
                        instances["crown", shade].append(
                            (*pos, base + h * (0.68 if k < 3 else 0.87), angle, size * 1.4, size, size * 0.85)
                        )
                    group += 1
                self.stats["shrub_groups"] += int(group > 0)
            for i in range(2, len(xy) - 2, 3):
                if not clear[i]:
                    continue
                tangent = np.array([n[i, 1], -n[i, 0]])
                angle = np.arctan2(tangent[1], tangent[0])
                wave = 0.5 + 0.5 * np.sin(
                    xy[i, 0] * 0.016 + xy[i, 1] * 0.024 + 0.8 * np.sin(xy[i, 1] * 0.019)
                )
                if rng.random() < 0.37 + 0.48 * wave:
                    self.stats["stone_groups"] += 1
                    for j in range(rng.integers(4, 12)):
                        q = xy[i] + tangent * rng.normal(0, 3.7) + n[i] * rng.uniform(-2, 8)
                        z = ground_height(self.g, q)[0]
                        if z < self.g.level - 1.2:
                            continue
                        size = rng.uniform(0.34, 1.34) * (1 + 0.82 * wave)
                        color = rng.choice(["#847b67", "#948874", "#716d60", "#a2967b"])
                        if z < self.g.level + 1.0:
                            color = rng.choice(["#5f6056", "#716e60", "#817761"])
                        instances[("rock", color)].append(
                            (
                                q[0],
                                q[1],
                                z - 0.07,
                                angle + rng.normal(0, 0.4),
                                size * 1.75,
                                size * rng.uniform(0.5, 1.0),
                                size * rng.uniform(0.53, 1.0),
                            )
                        )
                if grade[i] < 0.64 and wave > 0.43 and rng.random() < 0.56:
                    self.stats["sedge_groups"] += 1
                    for j in range(rng.integers(6, 15)):
                        q = xy[i] + tangent * rng.normal(0, 3.5) + n[i] * rng.uniform(0.8, 10.0)
                        z = ground_height(self.g, q)[0]
                        if self.g.level - 0.22 < z < self.g.level + 4.2:
                            size = rng.uniform(0.65, 1.45)
                            color = rng.choice(["#788052", "#878653", "#6a764f", "#9e9162"])
                            instances[("sedge", color)].append(
                                (*q, z - 0.08, rng.uniform(0, 6.28), size, size, size)
                            )
        for (kind, color), items in instances.items():
            base = {"rock": rock, "sedge": sedge, "trunk": trunk, "crown": crown}[kind]
            values = np.asarray(items)
            verts = base.vertices[None, :, :] * values[:, None, 4:]
            x, y = verts[:, :, 0].copy(), verts[:, :, 1].copy()
            c, s = np.cos(values[:, 3, None]), np.sin(values[:, 3, None])
            verts[:, :, 0], verts[:, :, 1] = x * c - y * s, x * s + y * c
            verts += values[:, None, :3]
            faces = base.faces[None, :, :] + len(base.vertices) * np.arange(len(items))[:, None, None]
            self.add(color, sdk.mesh_from(verts.reshape(-1, 3), faces.reshape(-1, 3)))

    def split_walk(self, way, line):
        if (
            way["kind"] != "road"
            or way["class"] not in WALKS
            or way["bridge"]
            or not self.walk_zone.intersects(line)
        ):
            return [], [line]
        detailed = [p for p in linear_parts(line.intersection(self.walk_zone)) if p.length >= 16]
        if not detailed:
            return [], [line]
        return detailed, linear_parts(line.difference(unary_union(detailed)))

    def nanbin_wall(self, edge, outward, height, along, clear):
        """Mortared battered stone and a continuous coping below Nanbin's mapped public footway."""
        low_xy = edge + outward * 3.8
        foot = ground_height(self.g, low_xy) - 0.28
        cap = height - 0.14
        # Each row is built on a common batter and ends below the visible
        # ground. The outside face and the steep turf meet without a free edge.
        previous = xyz(low_xy, foot)
        for k, color in enumerate(("#897d68", "#9c8e77", "#aa9b80", "#afa58d"), 1):
            t = k / 4
            target = xyz(low_xy + (edge - low_xy) * t, foot + (cap - foot) * t)
            self.add(color, chaotianmen.strip(previous, target))
            seam = previous * 0.075 + target * 0.925
            self.add(
                "#776e60",
                chaotianmen.strip(seam + 0.025 * xyz(outward, 0.0), target + 0.025 * xyz(outward, 0.0)),
            )
            for i in range(k % 2, len(edge) - 1, 2):
                d = outward[i] * 0.045
                self.add("#756e61", sdk.beam(previous[i] + [*d, 0], target[i] + [*d, 0], 0.065, 0.06))
            previous = target
        lip = xyz(edge + outward * 0.30, height + 0.11)
        self.add("#c5bba1", chaotianmen.strip(xyz(edge - outward * 0.11, height + 0.045), lip))
        self.add("#a4967e", chaotianmen.strip(lip, lip - [0, 0, 0.32]))
        count = 0
        for distance in np.arange(13.0, along[-1] - 2.0, 18.5):
            i = min(len(edge) - 2, np.searchsorted(along, distance))
            if not clear[i]:
                continue
            p = edge[i] + outward[i] * 0.14
            t = np.array([outward[i, 1], -outward[i, 0]])
            z = height[i] + 0.72
            self.add(STEEL, oriented_box((0.82, 0.14, 0.16), p, z, t))
            self.add(LENS, oriented_box((0.69, 0.10, 0.065), p + outward[i] * 0.07, z - 0.04, t), 0.83)
            self.lights.append((*p, z, "low"))
            count += 1
        self.stats["nanbin_wall_m"] = self.stats.get("nanbin_wall_m", 0) + round(along[-1])
        self.stats["nanbin_rail_lights"] = self.stats.get("nanbin_rail_lights", 0) + count

    def walk_paving(self, xy, n, height, along, side, clearance):
        """Cross joints and flush slotted inlets along the outer edge of mapped paved paths."""
        def panel(station, across):
            station, across = np.broadcast_arrays(station, across)
            s = station.ravel()
            p = np.column_stack([np.interp(s, along, col) for col in xy.T])
            normal = np.column_stack([np.interp(s, along, col) for col in n.T])
            v = xyz(p + normal * across.ravel()[:, None], np.interp(s, along, height) + .024)
            faces = np.arange(len(v)).reshape(-1, 4)[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3)
            return sdk.mesh_from(v, faces)

        joints = np.arange(2.1, along[-1]-.4, 3.2)
        if len(joints):
            self.add("#948c7d", panel(joints[:, None] + [0, .038, .038, 0],
                                      [-side+.17, -side+.17, side-.24, side-.24]))
        drains = np.arange(9.5, along[-1]-2., 21.5)
        drains = drains[np.interp(drains, along, clearance) > 3.6]
        if len(drains):
            self.add("#6a6c60", panel(drains[:, None] + [-.42,.42,.42,-.42],
                                      [side-.46, side-.46, side-.21, side-.21]))
            slots = (drains[:, None] + np.linspace(-.33,.33,7)).ravel()
            mesh = panel(slots[:, None] + [-.022,.022,.022,-.022],
                         [side-.43,side-.43,side-.24,side-.24])
            mesh.vertices[:, 2] += .010
            self.add("#474f4b", mesh)
            self.stats["walk_drains"] += len(drains)

    def walk(self, way, line, width, obstacles, ground_lights):
        """Replace the mapped ribbon with a supported cross-section and a river-facing edge."""
        g = self.g
        xy, n, along = theatre.sample(line, 2.9)
        nearest, idx = self.tree.query(xy)
        shoreward = np.sum((self.xy[idx] - xy) * n, axis=1)
        out = 1 if np.median(shoreward) > 0 else -1
        n *= out
        tangent = np.column_stack([n[:, 1], -n[:, 0]])
        kind = way["class"]
        side = width / 2
        left, right = xy - n * side, xy + n * side
        height = (
            np.maximum.reduce([ground_height(g, left), ground_height(g, right), ground_height(g, xy)]) + 0.17
        )
        dist_to_node = self.junctions.query(right)[0]
        if kind == "steps":
            # Small flights track each change in mapped grade; both ends meet the approach.
            for i in range(len(xy) - 1):
                count = max(1, int(np.ceil(abs(height[i + 1] - height[i]) / 0.16)))
                edges = np.stack([left[i : i + 2], right[i : i + 2]], axis=1)
                row = np.linspace(edges[0], edges[1], count + 1)
                levels = np.linspace(height[i], height[i + 1], count + 1)
                a = xyz(row[:-1, 0], levels[:-1])
                b = xyz(row[:-1, 1], levels[:-1])
                c = xyz(row[1:, 1], levels[:-1])
                d = xyz(row[1:, 0], levels[:-1])
                stair = np.stack(
                    [a, b, c, d, xyz(row[1:, 0], levels[1:]), xyz(row[1:, 1], levels[1:])], axis=1
                )
                faces = np.arange(count)[:, None] * 6 + [0, 1, 2, 0, 2, 3, 3, 2, 5, 3, 5, 4]
                self.add("#b2a58b", sdk.mesh_from(stair.reshape(-1, 3), faces.reshape(-1, 3)))
                if abs(levels[1] - levels[0]) >= .04:
                    inset = min(.27, .065 * count / max(.01, along[i+1]-along[i]))
                    near = row[1:] if levels[-1] < levels[0] else row[:-1]
                    band = near + (row[:-1] + row[1:] - 2*near) * inset
                    nose = np.stack([xyz(q,levels[:-1]+.012) for q in
                                     (near[:,0],near[:,1],band[:,1],band[:,0])], axis=1)
                    idx4 = np.arange(count)[:,None]*4 + [0,1,2,0,2,3]
                    self.add("#c5baa1",sdk.mesh_from(nose.reshape(-1,3),idx4.reshape(-1,3)))
                    self.stats["stair_nosings"] += count
        else:
            paving = {"cycleway": "#a08470", "path": "#aaa081"}.get(kind, "#b4aa98")
            for a, b, col in [
                (-side, -side + 0.17, COPING),
                (-side + 0.17, side - 0.24, paving),
                (side - 0.24, side, COPING),
            ]:
                self.add(col, chaotianmen.strip(xyz(xy + n * a, height), xyz(xy + n * b, height)))
        for edge in (right, left):
            self.add(
                STONE, chaotianmen.strip(xyz(edge, height + 0.01), xyz(edge, ground_height(g, edge) - 0.1))
            )
        slope = np.abs(np.gradient(height, along))
        drop = height - ground_height(g, right + n * 2.8)
        railing = (slope < 0.50) & ((drop > 0.95) | ((nearest < 27) & (kind != "path")))
        if kind == "steps":
            railing[:] = False
            for a,b in runs((dist_to_node > 2.0) & (slope > .045)):
                if b-a < 3:
                    continue
                for sign in (-1,1):
                    edge = xy[a:b]+sign*n[a:b]*(side-.10)
                    river_landings.rail(self,xyz(edge,height[a:b]))
                self.stats["stair_handrail_m"] += round(2*(along[b-1]-along[a]))
        elif kind != "path" and width >= 1.65:
            self.walk_paving(xy,n,height,along,side,dist_to_node)
        if way["id"] == 1430576446:
            railing = slope < .50
            self.nanbin_wall(right,n,height,along,dist_to_node>3.3)
        railing &= dist_to_node > 3.3
        for a, b in runs(railing):
            if b - a < 3:
                continue
            base = xyz(right[a:b] - n[a:b] * 0.13, height[a:b])
            for h in (0.55, 1.08):
                self.add(STEEL, chaotianmen.strip(base + (0, 0, h - 0.05), base + (0, 0, h + 0.05)))
            for q in base[::2]:
                self.add(STEEL, sdk.box(0.12, 0.12, 1.10, q + [0, 0, 0.55]))
        name = self.names[idx[len(idx) // 2]]
        self.stats["walk_m"][name] += round(line.length)
        if kind in ("path", "steps"):
            return
        for station in np.arange(17 + (way["id"] % 17), line.length - 5, 39.0):
            i = min(len(xy) - 1, np.searchsorted(along, station))
            if nearest[i] > 74 or slope[i] > 0.23 or dist_to_node[i] < 4:
                continue
            q = right[i] - n[i] * 0.33
            if len(obstacles.query(Point(q).buffer(0.8), predicate="intersects")):
                continue
            z = height[i]
            self.add(STEEL, sdk.cylinder(0.10, 4.4, 7, (*q, z)))
            tip = q - n[i] * 0.82
            self.add(STEEL, sdk.beam((*q, z + 4.25), (*tip, z + 4.51), 0.11, 0.13))
            self.add(STEEL, oriented_box((0.78, 0.38, 0.13), tip, z + 4.5, tangent[i]))
            self.add(LENS, oriented_box((0.68, 0.33, 0.08), tip, z + 4.41, tangent[i]), 0.8)
            self.lights.append((*tip, z + 4.4, "walk"))
            ground_lights.append(q.tolist())
            self.stats["lamps"] += 1
            # A widened pocket on the landward side keeps the through path clear.
            if (i + way["id"]) % 3 or nearest[i] > 58 or slope[i] > 0.085:
                continue
            centre = left[i] - n[i] * 1.03
            if len(obstacles.query(Point(centre).buffer(3.0), predicate="intersects")):
                continue
            edge = np.array(
                [
                    centre + tangent[i] * u + n[i] * v
                    for u, v in ((-2.6, -1.04), (2.6, -1.04), (-2.6, 1.04), (2.6, 1.04))
                ]
            )
            top = max(height[i], float(ground_height(g, edge).max()) + 0.06)
            if top - height[i] > 0.27:
                continue
            thickness = max(0.24, top - ground_height(g, edge).min() + 0.12)
            self.add(STONE, oriented_box((5.2, 2.08, thickness), centre, top - thickness / 2, tangent[i]))
            for d in (-0.84, 0.84):
                self.add(
                    STEEL, oriented_box((0.25, 0.57, 0.43), centre + tangent[i] * d, top + 0.215, tangent[i])
                )
            self.add(SEAT, oriented_box((2.28, 0.56, 0.12), centre, top + 0.48, tangent[i]))
            self.add(SEAT, oriented_box((2.28, 0.09, 0.32), centre - n[i] * 0.25, top + 0.78, tangent[i]))
            self.stats["lookouts"] += 1

    def finish(self, bank_light):
        parts = []
        for (color, glow), group in self.groups.items():
            mesh = sdk.merge(group)
            mesh.vertices[:, :2] += self.curve.offset(mesh.vertices[:, :2])
            if not glow:
                mesh.merge_vertices(digits_vertex=3)
                glow = bank_light.sample(mesh.vertices)
            parts.append((mesh, sdk.hex_color(color), glow))
        return parts

    def terrain(self, bank_light, vertices, faces, colors, glow):
        """Refine near-shore terrain and ease its wet edge at the existing water level."""
        g = self.g
        rows, cols = g.Z.shape
        sw = np.arange(rows * cols).reshape(rows, cols)[:-1, :-1].ravel()
        centres = vertices[sw, :2] + CELL / 2
        d = self.tree.query(centres)[0]
        heights = vertices[sw[:, None] + [0, 1, cols, cols + 1], 2]
        use = (d < 64) & (heights.max(axis=1) > g.level - 0.5) & (heights.min(axis=1) < g.level + 19)
        # The original quay and theatre regrade entire DEM cells. Narrow promenade
        # meshes instead clip exact footprints later. Keep the natural material
        # and light on the remainder of those cells, right up to the cut edge.
        use &= ~shapely.intersects_xy(self.graded, *centres.T)
        use |= self.curve.refine
        side = SUBDIVISIONS + 1
        u, v = np.meshgrid(np.linspace(0, 1, side), np.linspace(0, 1, side))
        u, v = u.ravel(), v.ravel()
        weights = np.stack(
            [1 - np.maximum(u, v), np.maximum(0, u - v), np.minimum(u, v), np.maximum(0, v - u)], axis=1
        )
        corners = sw[use, None] + [0, 1, cols + 1, cols]
        indices, keep = np.unique(
            (vertices[corners[:, 0], :2][:, None, :] + CELL * np.column_stack([u, v])).reshape(-1, 2),
            axis=0,
            return_inverse=True,
        )
        _, first = np.unique(keep, return_index=True)
        interpolated = lambda a: (weights @ a[corners]).reshape(-1, a.shape[-1])[first]
        z = interpolated(vertices[:, 2:3]).ravel()
        new = xyz(indices + self.curve.offset(indices), z)
        original = interpolated(colors)
        h = z - g.level
        distance, near = self.tree.query(indices)
        x, y = indices.T
        # Damp mineral tones below the drawdown mark, laminated sandstone and olive silt higher up.
        seams = np.sin(x * 0.044 + y * 0.021 + 0.85 * np.sin(y * 0.053)) * 0.5 + 0.5
        grain = (
            np.sin(0.14 * x + 0.09 * y) * np.cos(y * 0.13 - x * 0.052) + np.sin(y * 0.04 + x * 0.023)
        ) * 0.021
        damp = np.clip((h + 0.12) / 3.6, 0, 1)[:, None]
        rock = (0.43, 0.42, 0.36) + seams[:, None] * np.array([0.16, 0.115, 0.075])
        mottled = np.array([0.34, 0.35, 0.30]) * (1 - damp) + rock * damp + grain[:, None]
        slope = np.maximum(0, ground_height(g, indices + self.inland[near] * 5) - z) / 5
        cover = np.clip((h - 3.5) / 8.0, 0, 1) * np.clip(1.2 - slope, 0, 1) * (0.38 + 0.55 * seams)
        mottled = mottled * (1 - cover[:, None]) + np.array([0.39, 0.43, 0.29]) * cover[:, None]
        # Grey damp shale below the theatre lightens to bands of dry ochre at the flood mark.
        theatre_reach = np.clip(1-((x-145)/112)**2-((y-1307)/165)**2,0,1)
        band = theatre_reach * np.clip((7.5-h)/3,0,1) * np.clip((19-distance)/9,0,1)
        dry = np.clip((h-.5)/2.9,0,1)[:,None]
        sediment = (1-dry)*np.array([.374,.389,.355]) + dry*np.array([.62,.57,.48])
        mottled += (sediment+grain[:,None]-mottled)*band[:,None]
        fade = (
            np.clip((15.0 - h) / 6.0, 0, 1) * np.clip((53.0 - distance) / 21.0, 0, 1) * np.clip(h + 1.5, 0, 1)
        )
        new_colors = original + (mottled - original) * fade[:, None]
        tile = np.arange(side**2).reshape(side, side)[:-1, :-1].ravel()
        fine = np.stack([tile, tile + 1, tile + side + 1, tile, tile + side + 1, tile + side], axis=1).reshape(-1, 3)
        detail = keep.reshape(-1, side**2)[:, fine].reshape(-1, 3) + len(vertices)
        # A fine edge shares its two endpoints with a coarse triangle. Match the
        # coarse light interpolation all along that edge, then recover the local
        # lamp samples toward the interior of the refined cells.
        adjacent = np.bincount(corners.ravel(), minlength=len(vertices))
        boundary = (adjacent > 0) & (adjacent < 4)
        coarse_glow = glow.copy()
        coarse_glow[boundary] = np.maximum(glow[boundary], 0.82 * bank_light.sample(vertices[boundary]))
        edge_glow = interpolated(coarse_glow[:, None]).ravel()
        local_glow = np.maximum(interpolated(glow[:, None]).ravel(), 0.82 * bank_light.sample(new))
        interior = interpolated((adjacent == 4)[:, None]).ravel()
        return (
            np.vstack([vertices, new]),
            np.vstack([faces[~np.tile(use, 2)], detail]),
            np.vstack([colors, new_colors]),
            np.r_[coarse_glow, edge_glow + interior * (local_glow - edge_glow)],
        )
