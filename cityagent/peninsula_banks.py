"""The two riverside approaches to Chaotianmen's quay, in metres on the city's river datum."""

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d
from shapely.geometry import LineString, Point, Polygon
from trimesh.creation import triangulate_polygon

from . import chaotianmen, sdk, theatre
from .shoreline import runs

ASHLAR = "#a49986"
CAP = "#c5bbaa"
PAVERS = "#b0aaa0"
JOINT = "#827b6d"
WET = "#756e5f"
METAL = "#4d5958"


class Reach:
    def __init__(self, ring, seam, normals, start_z, end):
        start, inward = seam[0], normals[0]
        self.join_height = start_z
        # Cut only beneath the existing paved end of the old quay. Otherwise the
        # tapered 20 m DEM can rise through the first few adjoining treads.
        self.seam_cut = Polygon(np.vstack([seam - 8.55 * normals, (seam + 35.45 * normals)[::-1]]))
        a, b = (ring.project(Point(p)) for p in (start, end))
        length = (b - a + ring.length / 2) % ring.length - ring.length / 2
        self.s = np.linspace(0, abs(length), 1 + int(np.ceil(abs(length) / 2.4)))
        # Sample beyond both ends so even the inner walk takes the small bends
        # with a radius wider than the entire cross-section.
        ds = self.s[1]
        padded = np.arange(-32, len(self.s) + 32) * ds
        pts = shapely.get_coordinates(
            shapely.line_interpolate_point(ring, (a + np.sign(length) * padded) % ring.length)
        )
        xy = gaussian_filter1d(pts, 9, axis=0, mode="nearest")[32:-32].copy()
        # Share the exact terminal transect with the already modelled prow.
        mix = np.clip(self.s / 19, 0, 1)[:, None]
        tangent = np.array([-inward[1], inward[0]])
        tangent *= np.sign(tangent @ (xy[4] - xy[0]))
        self.xy = (start + self.s[:, None] * tangent) * (1 - mix) + xy * mix
        target = np.array(ring.interpolate(b).coords[0])
        self.xy += (target - self.xy[-1]) * np.clip(1 - (self.s[-1] - self.s) / 30, 0, 1)[:, None]
        t = np.gradient(self.xy, axis=0)
        self.t = t / np.linalg.norm(t, axis=1, keepdims=True)
        self.n = self.t[:, [1, 0]] * [1, -1]
        self.n *= np.sign(self.n[0] @ inward)
        self.n[0] = inward
        # End the protected strip on the actual terminal. A round buffer here
        # erases nearly fifty metres of natural bank beyond the masonry.
        self.protected = Polygon(np.vstack([self.line(-34), self.line(42)[::-1]])).buffer(0)

    def line(self, offset):
        return self.xy + self.n * np.asarray(offset)[..., None]

    def section(self, offset, height):
        return chaotianmen.xyz(self.line(offset), height)

    def edge_of_way(self, profiles, way_id):
        """Offset and deck height at either edge of a mapped road on each bank transect."""
        p = profiles[way_id]
        lines = [LineString(np.column_stack([p.xy + sign * p.right * p.width / 2, p.z])) for sign in (-1, 1)]
        ends = np.full((len(self.s), 2), np.nan)
        height = np.full(len(self.s), np.nan)
        for i, (q, n) in enumerate(zip(self.xy, self.n)):
            section = LineString([q - 30 * n, q + 80 * n])
            hits = [shapely.get_coordinates(section.intersection(edge), include_z=True) for edge in lines]
            if all(len(h) for h in hits):
                pair = [h[np.argmin(np.linalg.norm(h[:, :2] - q, axis=1))] for h in hits]
                ends[i] = sorted((pnt[:2] - q) @ n for pnt in pair)
                height[i] = np.mean([pnt[2] for pnt in pair])
        return ends[:, 0], ends[:, 1], height


def layout(g, district):
    water = max((Polygon(p["outer"], p["inners"]) for p in district["water"]), key=lambda p: p.area)
    shore, inland, _ = chaotianmen.shore_samples(g, district)
    level = chaotianmen.upper_walk(g, shore, inland)
    # The Xinyi reach terminates at the mapped cross-bank landing. The other
    # follows the existing service track onto the footway towards Dongshuimen.
    return {
        "xinyi": Reach(water.exterior, shore[:13], inland[:13], level[0], (18.7, 686.2)),
        "changbin": Reach(water.exterior, shore[:-14:-1], inland[:-14:-1], level[-1], (614.3, 188.0)),
    }


def profile(g, r, roads, side):
    s = r.s
    seam = np.clip(s / 21, 0, 1)
    upper = np.full_like(s, r.join_height)
    low = np.full_like(s, g.level + 4.9)
    outer, inner = np.full_like(s, 8.0), np.full_like(s, 8.0)
    rim = np.full_like(s, 35.5)
    width = np.full_like(s, 6.0)
    # Follow the mapped water edge in plan. Heights at actual streets come
    # from the solved road graph, including where the two Changbin paths merge.
    if side == "changbin":
        lower = np.full((len(s), 3), np.nan)
        for wid in (1499726166, 1499726178):
            values = np.column_stack(r.edge_of_way(roads, wid))
            active = np.isfinite(values[:, 2])
            lower[active] = values[active]
        # A transect through the shared node can miss one truncated edge of
        # each way. Bridge those few samples from the surrounding road grade.
        valid = np.isfinite(lower[:, 2])
        for arr, values in zip((outer, inner, low), lower.T):
            arr += seam * (np.interp(s, s[valid], values[valid]) - arr)
        left, _, z = r.edge_of_way(roads, 59146752)
        street, _, _ = r.edge_of_way(roads, 754858721)
        fallback = np.where(np.isfinite(street), np.clip(street - 4, 25, 35.5), 35.5)
        valid = np.isfinite(left)
        first = np.flatnonzero(valid)[0]
        approach = np.clip(1 + (s - s[first]) / 38, 0, 1)
        street_edge = np.interp(s, s[valid], left[valid])
        street_z = np.interp(s, s[valid], z[valid])
        # The stone walk continues below the steep side spur to Changbin Road.
        # Its rear face meets the actual branch deck at its independent height.
        rim = np.minimum(street_edge - 0.42, fallback) * approach + fallback * (1 - approach)
        rim = 35.5 + seam * (rim - 35.5)
        rim = np.maximum(rim, inner + 0.12)
        upper += approach * (np.clip(street_z, low, 182.6) - upper)
        upper = low + (upper - low) * np.clip((rim - inner - 0.12) / 4, 0, 1)
        # Bound the grade in both directions, including over the short crest of the
        # maintenance track, so the upper walk cannot pass below the lower lane.
        grade = 0.075
        upper = np.minimum.accumulate(upper - grade * s) + grade * s
        upper = np.minimum.accumulate((upper + grade * s)[::-1])[::-1] - grade * s
        crest = np.maximum.accumulate(low + grade * s) - grade * s
        crest = np.maximum.accumulate((crest - grade * s)[::-1])[::-1] + grade * s
        upper = np.maximum(upper, crest)
        width = (6.0 - 1.9 * approach) * np.clip((s[-1] - s) / 20, 0.035, 1)
        width = np.minimum(width, np.maximum(0.06, rim - inner - 0.10))
        back = np.where(valid, np.maximum(rim + 0.14, np.minimum(street_edge + 0.1, rim + 4.4)), rim + 3.5)
        back_z = np.where(
            valid & (abs(back - street_edge) < 0.65), street_z - 0.11, theatre.ground_height(g, r.line(back))
        )
    else:
        rim -= seam * (5.8 + 2.4 * np.sin(s / 54))
        upper += seam * 0.48 * np.sin(s / 73)
        back = rim + 4.2
        # In the last bay the two levels join the existing continuous stone ramp.
        ramp = np.vstack([roads[1430569099].xy, roads[1430569101].xy[1:]])
        levels = np.r_[roads[1430569099].z, roads[1430569101].z[1:]]
        along = np.r_[0, np.linalg.norm(np.diff(ramp, axis=0), axis=1).cumsum()]
        # Use the rising part of the ramp from the water crossing to the first
        # inland bend. The centre of each promenade opens at its own elevation.
        end = np.argmax(levels > 188) + 1
        approach = np.clip(1 - (s[-1] - s) / 53, 0, 1)
        for z, edge, half in ((low, outer, 3.1), (upper, rim, 3.0)):
            station = np.interp(z[-1], levels[:end], along[:end])
            centre = np.array([np.interp(station, along, ramp[:, i]) for i in range(2)])
            edge += approach * ((centre - r.xy[-1]) @ r.n[-1] + half - edge[-1])
        inner = outer.copy()
        back = rim + 4.2
        back_z = theatre.ground_height(g, r.line(back))
    return outer, inner, low, rim - width, rim, upper, back, back_z


def masonry(site, bottom, top, color, normal=None):
    site.add(color, chaotianmen.strip(bottom, top), "pavement")
    if normal is None:
        return
    # Recessed horizontal beds follow the face. A short return at the coping
    # catches daylight, while the face remains in shadow below the ledge.
    for fraction in (0.27, 0.54, 0.80):
        mid = bottom + fraction * (top - bottom)
        mid[:, :2] -= 0.045 * normal
        site.add(JOINT, chaotianmen.strip(mid, mid + [0, 0, 0.045]), "pavement")


def make_reach(g, r, roads, side, site):
    outer, inner, low, front, rim, upper, back, rim_z = profile(g, r, roads, side)
    s = r.s
    gap = front - inner
    water = g.level
    low_front = outer - (5.4 if side == "changbin" else 6.2)
    if side == "changbin":
        low_front = outer + (low_front - outer) * np.clip((s[-1] - s) / 18, 0.07, 1)
    low_front += (1.8 - low_front[0]) * np.maximum(0, 1 - s / 18)
    # Locate the actual DEM/water contact. A submerged toe closes the whole
    # section even where the mapped water polygon sits several metres inland.
    probes = np.arange(-31, 3, 1.0)
    wet = theatre.ground_height(g, (r.xy[:, None] + r.n[:, None] * probes[None, :, None]).reshape(-1, 2))
    contact = probes[np.argmin(abs(wet.reshape(len(s), -1) - water), axis=1)]
    toe = np.minimum(gaussian_filter1d(contact, 2) - 3.4, low_front - 8.5)
    toe[0] = -8.6

    def band(a, za, b, zb, color, sel=slice(None)):
        site.add(color, chaotianmen.strip(r.section(a, za)[sel], r.section(b, zb)[sel]), "pavement")

    def wall(d, base, top, color, sel=slice(None), joints=False):
        a = r.section(d, base)[sel]
        b = r.section(d, top)[sel]
        masonry(site, a, b, color, r.n[sel] if joints else None)

    berm = np.minimum(low - 0.65, water + 3.45)
    shelf = toe + (low_front - toe) * 0.62
    for j in range(7):
        x = toe + (shelf - toe) * j / 7
        xx = toe + (shelf - toe) * (j + 1) / 7
        z = water - 1.8 + (berm - water + 1.8) * j / 7
        zz = water - 1.8 + (berm - water + 1.8) * (j + 1) / 7
        wall(x, z, zz, WET if j < 4 else JOINT)
        band(x, zz, xx, zz, "#938979" if j < 4 else ASHLAR)
    # Leave a true opening in the longitudinal wall for each stair down to
    # the flood shelf. Through pedestrians keep the full width at the top.
    edge = low_front - 0.42
    descents = [(116, 141)] if side == "xinyi" else [(132, 170), (247, 277)]
    wet_stairs = np.zeros(len(s) - 1, dtype=bool)
    for start, stop in descents:
        a, b = np.searchsorted(s, (start, stop))
        wet_stairs[a:b] = True
        stairway(site, r, a, b, shelf, berm, low_front, low)
        for i in (a, b):
            stair_cheek(
                site,
                r,
                i,
                [shelf[i], edge[i], edge[i], low_front[i]],
                [berm[i], berm[i], low[i], low[i]],
                starts=i == a,
            )
    for a, b in runs(~wet_stairs):
        sel = slice(a, b + 1)
        band(shelf, berm, edge, berm, "#9a917d", sel)
        wall(edge, berm, low - 0.22, "#948b7c", sel, True)
        band(edge, low - 0.22, edge - 0.14, low - 0.22, CAP, sel)
        band(edge - 0.14, low - 0.22, edge - 0.14, low, CAP, sel)
        band(edge - 0.14, low, low_front, low, CAP, sel)
    curb = np.minimum(0.30, (outer - low_front) * 0.15)
    for a, b, col in (
        (low_front, low_front + curb, CAP),
        (low_front + curb, outer - 0.53 * curb, PAVERS),
        (outer - 0.53 * curb, outer, CAP),
    ):
        band(a, low, b, low, col)
    if side == "changbin":
        # The real mapped service lane remains on its own solved pavement.
        band(outer, low - 0.14, inner, low - 0.14, ASHLAR)
    width = rim - front
    for a, b, col in ((0, 0.07, CAP), (0.07, 0.51, "#b3ada1"), (0.51, 0.94, "#bcb5a7"), (0.94, 1, CAP)):
        band(front + a * width, upper, front + b * width, upper, col)
    # The curb faces the existing upper walk on Changbin. On Xinyi it backs
    # into the old hillside below the viaduct.
    band(rim, upper, back, rim_z, "#9b927e")
    wall(back, rim_z - 2.5, rim_z, ASHLAR)

    # The gaps include a level landing at each end. Main paths remain continuous.
    flights = [(53, 105)] if side == "xinyi" else [(63, 109), (235, 285), (352, 388)]
    stair = np.zeros(len(s) - 1, dtype=bool)
    spans = []
    for start, end in flights:
        a, b = np.searchsorted(s, [start, end])
        if b >= len(s) or np.min(gap[a : b + 1]) < 2.8:
            continue
        stair[a:b] = True
        spans.append((a, b))
    mid = inner + gap * (0.35 + 0.09 * np.cos(s / 23))
    ledge = inner + 0.76 * gap
    zm = low + 0.49 * (upper - low)
    for a, b in runs(~stair):
        sel = slice(a, b + 1)
        # Terraced pockets project riverwards between access stairs.
        band(inner, low, mid, low, "#a89e8a", sel)
        wall(mid, low, zm, ASHLAR, sel, True)
        band(mid, zm, ledge, zm, "#83906a", sel)
        wall(ledge, zm, upper - 0.16, "#a29887", sel, True)
        band(ledge, upper - 0.16, front, upper, CAP, sel)
    for a, b in spans:
        stairway(site, r, a, b, inner, low, front, upper)
        for i in (a, b):
            stair_cheek(
                site,
                r,
                i,
                [inner[i], mid[i], mid[i], ledge[i], ledge[i], front[i]],
                [low[i], low[i], zm[i], zm[i], upper[i] - 0.16, upper[i]],
                starts=i == a,
            )

    access = np.r_[stair, False]
    for i in range(3, len(s) - 1, 3):
        # Small transverse paving joints make the walking direction legible.
        for left, right, z in ((low_front, outer, low), (front, rim, upper)):
            if right[i] - left[i] < 0.8:
                continue
            v = r.xy[i] + np.array([left[i], right[i]])[:, None] * r.n[i]
            site.add(JOINT, sdk.beam((*v[0], z[i] + 0.012), (*v[1], z[i] + 0.012), 0.045, 0.025), "pavement")
    rail_line = r.section(front + 0.24, upper)
    for a, b in runs((~access) & (width > 1.75) & (gap > 0.9) & (s > 4) & (s < s[-1] - 5)):
        for i in range(a, b - 1, 2):
            j = min(i + 2, b - 1)
            e = rail_line[[i, j]]
            site.add(METAL, sdk.beam(e[0], e[0] + [0, 0, 1.1], 0.10))
            for h in (0.39, 0.73, 1.09):
                site.add(METAL, sdk.beam(e[0] + [0, 0, h], e[1] + [0, 0, h], 0.075))
    shelters = [29, 154] if side == "xinyi" else [39, 211, 404]
    fixtures = 0
    for k, st in enumerate(np.arange(12, s[-1] - 8, 18.5)):
        i = np.searchsorted(s, st)
        if access[i] or width[i] < 1.9:
            continue
        q = r.xy[i] + r.n[i] * (front[i] + 0.34)
        site.lamp(q, upper[i], -r.n[i], low=(k % 3 != 1))
        fixtures += 1
        if k % 3 == 1 and width[i] > 3.2 and all(abs(st - t) > 5.5 for t in shelters):
            site.bench(r.xy[i] + r.n[i] * (rim[i] - 0.57), upper[i], r.t[i])
        if gap[i] > 5.8:
            width_bed = ledge[i] - mid[i]
            bed = r.xy[i] + r.n[i] * (mid[i] + 0.53 * width_bed)
            z = low[i] + 0.49 * (upper[i] - low[i])
            site.planting(bed, z, min(1.4, width_bed * 0.34), taller=k % 3 == 0)
            if side == "xinyi" and k % 3 == 0 and width_bed > 3.8:
                site.tree(bed, z, 2.05, kind=(k // 3) % 3)
    for st in np.arange(9, s[-1] - 5, 15.7):
        if any(start - 6 <= st <= stop + 4 for start, stop in descents):
            continue
        i = np.searchsorted(s, st)
        q = r.xy[i] + r.n[i] * (low_front[i] + 0.51)
        site.lamp(q, low[i], -r.n[i], low=True)
        if i % 2 and outer[i] - low_front[i] > 4:
            # Short cast-in stone parapets leave frequent openings to the flood steps.
            site.add(
                ASHLAR,
                theatre.oriented_box((4.4, 0.49, 0.72), q + r.t[i] * 3.15, low[i] + 0.36, r.t[i]),
                "pavement",
            )
            site.add(
                CAP,
                theatre.oriented_box((4.54, 0.57, 0.10), q + r.t[i] * 3.15, low[i] + 0.77, r.t[i]),
                "pavement",
            )
    if side == "xinyi":
        # Rings and flood-height graduations on the river face, clear of the stairs.
        for j, station in enumerate(np.arange(18, s[-1] - 6, 21)):
            i = np.searchsorted(s, station)
            if wet_stairs[min(i, len(wet_stairs) - 1)]:
                continue
            anchor = r.xy[i] + r.n[i] * (edge[i] - 0.16)
            z = low[i] - 0.64
            theta = np.linspace(0, 2 * np.pi, 17)
            ring = np.c_[anchor + 0.25 * np.cos(theta)[:, None] * r.t[i], z + 0.31 * np.sin(theta)]
            site.add(METAL, sdk.tube(ring, 0.056, 7))
            if j % 3 == 0:
                for tick in range(6):
                    pos = anchor + r.t[i] * 1.12
                    site.add(
                        CAP,
                        theatre.oriented_box(
                            (0.40 if tick % 2 else 0.66, 0.065, 0.085),
                            pos,
                            low[i] - 0.34 - 0.22 * tick,
                            r.t[i],
                        ),
                        "pavement",
                    )
    # Match the actual stepped surfaces on both sides of each terminal.
    for i in (0, -1):
        offsets, heights = [], []
        for k in range(7):
            x = toe[i] + (shelf[i] - toe[i]) * k / 7
            next_x = toe[i] + (shelf[i] - toe[i]) * (k + 1) / 7
            h = water - 1.8 + (berm[i] - water + 1.8) * (k + 1) / 7
            offsets.extend((x, next_x))
            heights.extend((h, h))
        offsets.extend(
            (edge[i], edge[i], inner[i], mid[i], mid[i], ledge[i], ledge[i], front[i], rim[i], back[i])
        )
        heights.extend(
            (berm[i], low[i], low[i], low[i], zm[i], zm[i], upper[i] - 0.16, upper[i], upper[i], rim_z[i])
        )
        end_face(site, r, i, offsets, heights, water)
    street_planting(site, r, back, roads)
    # Slender canopies mark resting places along the broad upper walk.
    for st in shelters:
        i = np.searchsorted(s, st)
        if width[i] > 3.6:
            bench_canopy(site, r.xy[i] + r.n[i] * (rim[i] - 1.35), upper[i], r.t[i], r.n[i])
    # Place small groups only on the public walk, clear of the service lane.
    for st in np.arange(24, s[-1] - 8, 37.5):
        i = np.searchsorted(s, st)
        q = r.xy[i] + r.n[i] * (low_front[i] + 0.63 * (outer[i] - low_front[i]))
        theatre.visitors(site, [q, q + r.t[i] * 1.15 + r.n[i] * 0.30], lambda xy: np.full(len(xy), low[i]))
    cut = Polygon(np.vstack([r.line(toe), r.line(back)[::-1]])).buffer(0)
    return cut, {
        "length_m": round(s[-1]),
        "stairs": len(spans),
        "water_stairs": len(descents),
        "promenade_lamps": fixtures,
    }


def end_face(site, r, i, offsets, heights, water):
    """Close just the difference between adjoining cross sections."""
    floor = water - 3
    section = Polygon([*zip(offsets, heights), (offsets[-1], floor), (offsets[0], floor)]).buffer(0)
    if i == 0:
        # Old quay: eleven wet treads, then four large terraces at each end.
        xy = []
        for lo, hi, z0, z1, count in (
            (-8.6, 1.8, water - 1.90, water + 4.84, 11),
            (8.0, 29.5, water + 4.9, r.join_height, 4),
        ):
            for k in range(count):
                top = z0 + (z1 - z0) * (k + 1) / count
                xy.extend([(lo + (hi - lo) * k / count, top), (lo + (hi - lo) * (k + 1) / count, top)])
            if hi == 1.8:
                xy.extend([(1.8, water + 4.9), (8, water + 4.9)])
        xy.append((35.5, r.join_height))
        old = Polygon([*xy, (35.5, floor), (-8.6, floor)])
        shared = shapely.box(-8.6, floor, 35.5, r.join_height + 1)
        section = section.symmetric_difference(old).intersection(shared)
    else:
        across = np.linspace(offsets[0], offsets[-1], 1 + int(np.ceil(offsets[-1] - offsets[0])))
        terrain = theatre.ground_height(site.g, r.xy[i] + across[:, None] * r.n[i])
        bank = Polygon(
            [*zip(across, np.maximum(terrain, floor + 0.01)), (across[-1], floor), (across[0], floor)]
        )
        section = section.symmetric_difference(bank)
    fill_section(site, r, i, section)


def stair_cheek(site, r, i, offsets, heights, starts):
    """Expose only the stone between a stair landing and its neighbouring terrace."""
    left, right = offsets[0], offsets[-1]
    low, high = heights[0], heights[-1]
    width = min(3.8, right - left)
    edge = left + width if starts else right - width
    base = [(right, low - 0.2), (left, low - 0.2)]
    terrace = Polygon([*zip(offsets, heights), *base])
    landing = Polygon([(left, low), (edge, low), (edge, high), (right, high), *base])
    fill_section(site, r, i, terrace.symmetric_difference(landing))


def fill_section(site, r, i, section):
    for poly in shapely.get_parts(section):
        if poly.geom_type != "Polygon" or poly.area < 0.001:
            continue
        uv, faces = triangulate_polygon(poly, engine="earcut")
        points = chaotianmen.xyz(r.xy[i] + uv[:, :1] * r.n[i], uv[:, 1])
        site.add(ASHLAR, sdk.mesh_from(points, faces), "pavement")


def bench_canopy(site, center, z, axis, inland):
    # A narrow, open-front sun shelter against the landward edge of the walk.
    def q(along, across):
        return center + axis * along + inland * across

    for u in (-3.0, 0.0, 3.0):
        site.add(METAL, sdk.beam((*q(u, 1.02), z), (*q(u, 1.02), z + 3.05), 0.13, 0.16))
        site.add(METAL, sdk.beam((*q(u, -1.12), z + 2.86), (*q(u, 1.18), z + 3.07), 0.13, 0.16))
    site.add("#6e6658", theatre.oriented_box((6.55, 2.35, 0.12), center, z + 3.11, axis))
    for u in np.linspace(-3, 3, 11):
        site.add("#8d7d68", theatre.oriented_box((0.095, 2.3, 0.095), q(u, -0.06), z + 3.00, axis))
    site.bench(q(0, 0.61), z, axis)
    site.stats["canopies"] += 1


def street_planting(site, r, back, roads):
    """Plant into the upland slope, respecting the mapped sidewalks and vehicle lanes."""
    belt = r.protected.buffer(19)
    edges = []
    for p in roads.values():
        road = LineString(p.xy)
        if belt.intersects(road):
            edges.append(road.buffer(p.width / 2 + 2.0))
    clear_of = shapely.union_all(edges)
    for k, station in enumerate(np.arange(6, r.s[-1] - 5, 7.8)):
        i = np.searchsorted(r.s, station)
        off = back[i] + 4.1 + 3.8 * (k % 3) + 1.5 * np.sin(0.7 * k)
        pt = r.xy[i] + off * r.n[i]
        if clear_of.covers(Point(pt)):
            continue
        z = theatre.ground_height(site.g, pt[None])[0]
        site.planting(pt, z - 0.22, 1.55 + 0.17 * (k % 3), taller=k % 4 == 1)
        if k % 3 != 2:
            site.tree(pt, z - 0.25, 2.1 + 0.24 * (k % 3), kind=k % 3)


def stairway(site, r, a, b, margin, low, front, high):
    """An oblique public stair between the two walks, with landings every twelve risers."""
    rise = high[b] - low[a]
    count = max(2, int(np.ceil(abs(rise) / 0.155)))
    treads = np.ones(count)
    treads[::12] = 3.2
    stations = r.s[a] + (r.s[b] - r.s[a]) * np.r_[0, np.cumsum(treads)] / treads.sum()

    def interp(v):
        return np.interp(stations, r.s, v)

    xy = np.column_stack([interp(r.xy[:, i]) for i in (0, 1)])
    n = np.column_stack([interp(r.n[:, i]) for i in (0, 1)])
    n /= np.linalg.norm(n, axis=1)[:, None]
    left, right = interp(margin), interp(front)
    width = np.minimum(3.8, right - left)
    progress = (stations - stations[0]) / (stations[-1] - stations[0])
    outer = left + (right - left - width) * progress
    offsets = (left, outer, outer + width, right)
    points = [xy + n * d[:, None] for d in offsets]
    levels = np.linspace(low[a], high[b], count + 1)
    low_z, high_z = interp(low), interp(high)
    for p, q, z in ((points[0], points[1], low_z), (points[2], points[3], high_z)):
        site.add(PAVERS, chaotianmen.strip(chaotianmen.xyz(p, z), chaotianmen.xyz(q, z)), "pavement")
    for j in range(count):
        tread_z, next_z = levels[j : j + 2]
        p, q = (line[j : j + 2] for line in points[1:3])
        site.add(
            PAVERS, chaotianmen.strip(chaotianmen.xyz(p, tread_z), chaotianmen.xyz(q, tread_z)), "pavement"
        )
        end = np.array([p[1], q[1]])
        site.add(
            ASHLAR, chaotianmen.strip(chaotianmen.xyz(end, tread_z), chaotianmen.xyz(end, next_z)), "pavement"
        )
        masonry(site, chaotianmen.xyz(p, low_z[j : j + 2]), chaotianmen.xyz(p, tread_z), ASHLAR)
        masonry(site, chaotianmen.xyz(q, tread_z), chaotianmen.xyz(q, high_z[j : j + 2]), ASHLAR)
    rail = chaotianmen.xyz(points[1] + 0.19 * n, levels)
    # Open the lower and upper landings into the through walks.
    for j in range(2, count - 2, 5):
        k = min(j + 5, count - 2)
        site.add(METAL, sdk.beam(rail[j], rail[j] + [0, 0, 0.99], 0.082))
        site.add(METAL, sdk.beam(rail[j] + [0, 0, 0.99], rail[k] + [0, 0, 0.99], 0.085))
        if j % 10 == 2:
            site.lamp(rail[j, :2] - 0.32 * n[j], rail[j, 2], -n[j], low=True)


def build(g, reaches, network, river_lamps):
    roads = {p.way["id"]: p for p in network.profiles}
    site = theatre.Site(g, river_lamps)
    cuts, stats = [], {}
    for name, reach in reaches.items():
        cut, stats[name] = make_reach(g, reach, roads, name, site)
        cuts.extend([cut, reach.seam_cut])
    meshes, detail, lights, _, _ = site.finish()
    return (
        meshes,
        cuts,
        {
            **stats,
            "benches": detail["benches"],
            "canopies": detail["canopies"],
            "visitors": detail["visitors"],
            "light_samples": detail["light_samples"],
        },
        lights,
    )
