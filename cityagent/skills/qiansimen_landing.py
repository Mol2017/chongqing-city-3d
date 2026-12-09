"""Qiansimen's Yuzhong landing. Stations run onto the bridge, offsets towards Hongyadong.

The public balcony, transfer landing and stairs use the 2023–24 opening photographs.
The adjacent worksite follows the exposed steelwork photographed in September 2026.
"""

from itertools import pairwise

import numpy as np
from shapely.geometry import Polygon

from .. import sdk, theatre
from ..chaotianmen import strip
from .hongya_frontage import graded_rim

CANGBAI, UPPER_WALK = 59146722, 1416968847
WEST_STAIR, EAST_STAIR = 1416968839, 1416968846
ENTRY_RAMP = 345984423
INBOUND = (804790931, 672164472, ENTRY_RAMP)
OUTBOUND = (1499800766, 1499800767, 672164473, 1499800768)
BALCONY_SUPPORTS = (-27.0, -20.6, 18.7, 21.5)
ORIGIN = np.array([-237.87, 471.19])
ALONG = np.array([-7.4, 18.9]) / np.hypot(7.4, 18.9)
WEST = np.array([-ALONG[1], ALONG[0]])
GRANITE, NOSING, STEEL, SILVER = "#9c9b93", "#d2cbbc", "#667681", "#d4d8d7"
WARM, WORK_LIGHT = "#ffdda7", "#deeaf1"


def apron_width(s):
    """Width of the merge lane on the east edge, tapering into the main span."""
    t = np.clip(np.asarray(s) / 73.0, 0.0, 1.0)
    return 5.5 * (1 - t) ** 2 * (1 + 2 * t)


def local(xy):
    delta = np.asarray(xy) - ORIGIN
    return np.stack((delta @ ALONG, delta @ WEST), axis=-1)


def point(s, u, z):
    s, u, z = np.broadcast_arrays(s, u, z)
    xy = ORIGIN + s[..., None] * ALONG + u[..., None] * WEST
    return np.concatenate((xy, z[..., None]), axis=-1)


def replaces_portal(way, xy):
    """Only the three river-facing mouths share the balcony's abutment."""
    return way in (804790931, 1499800767, 672164472) and np.linalg.norm(np.asarray(xy) - ORIGIN) < 19.0


def limit_tunnels(profiles):
    """Reserve space for the road lining below Cangbai before the connected grade solve."""
    upper = next((p for p in profiles if p.way["id"] == CANGBAI), None)
    if upper is None:
        return
    su = local(upper.xy)
    near = np.flatnonzero((abs(su[:, 0] + 22) < 14) & (abs(su[:, 1]) < 56))
    if len(near) < 2:
        return
    ordered = near[np.argsort(su[near, 1])]
    for p in profiles:
        if not p.way["tunnel"] or p.way["id"] not in (*INBOUND, *OUTBOUND):
            continue
        sta, off = local(p.xy).T
        under = (sta >= -29.0) & (sta <= -13.0) & (abs(off) < 34.0)
        for k in np.flatnonzero(under):
            above = np.interp(off[k] + np.array([-1, 1]) * p.width / 2, su[ordered, 1], upper.z[ordered])
            p.ceilings[k] = min(p.ceilings.get(k, np.inf), float(above.min()) - 5.85)


def upper_indices(profile):
    su = local(profile.xy)
    return sorted(np.argmin((su[:, 0] + 19) ** 2 + (su[:, 1] - end) ** 2) for end in (-46, 40))


def original_pavement(profile):
    """Return complete intervals so the two reconstructed ends meet the original cross-sections."""
    first, last = upper_indices(profile)
    keep = np.ones(len(profile.xy) - 1, bool)
    keep[first:last] = False
    return keep


class Layout:
    def __init__(self, network):
        profiles = {p.way["id"]: p for p in network.profiles}
        self.bores = [[profiles[k] for k in ways] for ways in (INBOUND, OUTBOUND)]
        road = profiles[CANGBAI]
        su = local(road.xy)
        take = (abs(su[:, 0] + 22) < 13) & (abs(su[:, 1]) < 56)
        order = np.flatnonzero(take)[np.argsort(su[take, 1])]
        self.u, self.s, self.z = su[order, 1], su[order, 0], road.z[order]
        self.half = road.width / 2
        walk = profiles[UPPER_WALK]
        self.ends = []
        for k in upper_indices(walk):
            a, b = local(
                [walk.xy[k] - walk.right[k] * walk.width / 2, walk.xy[k] + walk.right[k] * walk.width / 2]
            )
            self.ends.append((sorted((a, b), key=lambda x: x[0]), walk.z[k]))
        self.ends.sort(key=lambda row: row[0][0][1])
        self.limits = [np.mean([a[1] for a in ab]) for ab, _ in self.ends]
        spec = theatre.spec("qiansimen_bridge")["site"]
        p = np.asarray(spec["path"])
        self.stations = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))]
        self.deck = p[:, 2] + spec["ground_z"]
        self.lower = self.walk_z(1.65)
        self.transfer = self.lower + 3.52

    def walk_z(self, s):
        return np.interp(s, self.stations, self.deck) + 0.25

    def kerb(self, u):
        return np.interp(u, self.u, self.s) + self.half + 0.045

    def upper(self, u):
        return np.interp(u, self.u, self.z) + 0.17

    def back(self, u):
        return self.kerb(u) + 2.70

    def pavement(self, u):
        """Interpolate the approach cross-section to the two retained sidewalk ends."""
        inner, outer, top = self.kerb(u), self.back(u), self.upper(u)
        for i, boundary in enumerate((-33, 23)):
            pts, h = self.ends[i]
            end = self.limits[i]
            blend = np.clip((u - boundary) / (end - boundary), 0, 1)
            inner += blend * (pts[0][0] - self.kerb(end))
            outer += blend * (pts[1][0] - self.back(end))
            top += blend * (h - self.upper(end))
        return inner, outer, top


def bar(site, a, b, width, color, depth=None, glow=0):
    site.add(color, sdk.beam(a, b, width, depth), glow)


def rail(site, points, color=STEEL, height=1.16):
    """Handrail with pickets and a clear opening at each end of the given run."""
    for a, b in pairwise(points):
        d = np.linalg.norm((b - a)[:2])
        for t in np.linspace(0, 1, max(2, int(np.ceil(d / 0.27)) + 1))[:-1]:
            q = a + (b - a) * t
            bar(site, q + [0, 0, 0.09], q + [0, 0, height], 0.038, color)
        for zz, thick in ((0.12, 0.055), (height, 0.095)):
            bar(site, a + [0, 0, zz], b + [0, 0, zz], thick, color)
    q = points[-1]
    bar(site, q, q + [0, 0, height], 0.075, color)


def plate(site, border, color, thick, glow="pavement"):
    """Convex horizontal landing, with the same solid edge as its stair stringers."""
    q = np.asarray(border)
    site.add(color, sdk.mesh_from(q, [[0, 1, 2], [0, 2, 3]]), glow)
    edge = q[[0, 1, 2, 3, 0]]
    site.add(STEEL, strip(edge, edge - [0, 0, thick]), 0.10)
    site.add(STEEL, sdk.mesh_from(q - [0, 0, thick], [[2, 1, 0], [3, 2, 0]]), 0.07)


def light(site, a, b, radius=0.058, warm=True):
    site.add(WARM if warm else WORK_LIGHT, sdk.tube([a, b], radius, 6), 0.91)
    mid = (a + b) * 0.5
    site.lights.append((*mid[:2], mid[2] - 0.42, 4.7 if warm else 5.8))


def balcony(site, l):
    u = np.linspace(-33, 23, 113)
    swell = np.maximum(0.0, np.sin(np.pi * (u + 33) / 56))
    width = 4.6 + 7.0 * swell**1.45
    rise = 0.62 * np.minimum(1, swell * 3.3)
    z = l.upper(u)
    start = l.back(u)
    front = start + width
    # The sidewalk follows the kerb. Blend both ends into the full width and exact grade
    # of the mapped pavement, including the curved eastern approach.
    au = np.unique(np.r_[np.linspace(*l.limits, 100), u])
    back, outer, top = l.pavement(au)
    landward, riverward = point(back, au, top), point(outer, au, top)
    for j, (ab, h) in zip((0, -1), l.ends):
        landward[j], riverward[j] = [point(*a, h) for a in ab]
    site.add(GRANITE, strip(riverward, landward), "pavement")
    site.add("#aaa99f", strip(landward, landward - [0, 0, 0.20]), 0.12)
    site.add("#acada5", strip(riverward, riverward - [0, 0, 0.32]), 0.12)
    # Four shallow curves on the city side open onto the timber crescent.
    edge = start
    for i in range(4):
        h = z + rise * (i + 1) / 4
        nxt = edge + 0.37
        site.add("#807f76", strip(point(edge, u, h), point(edge, u, z + rise * i / 4)), 0.13)
        site.add(NOSING, strip(point(nxt, u, h), point(edge, u, h)), "pavement")
        edge = nxt
    h = z + rise
    wood_edge = edge + 0.62 + (width - 3.5) * 0.37
    for i in range(11):
        a, b = [edge + (wood_edge - edge) * k / 11 for k in (i, i + 1)]
        site.add(
            ("#b38a61", "#aa805c", "#b68e66")[i % 3], strip(point(b - 0.018, u, h), point(a, u, h)), "pavement"
        )
        site.add("#816e5a", strip(point(b, u, h), point(b - 0.018, u, h)), "pavement")
    for a, b, color in (
        (wood_edge, wood_edge + 0.14, NOSING),
        (wood_edge + 0.14, front - 0.40, "#858d89"),
        (front - 0.40, front, SILVER),
    ):
        site.add(color, strip(point(b, u, h), point(a, u, h)), "pavement")
    # A closed, round-shouldered aluminium fascia rolls under the cantilever.
    rim = [(0, 1.08), (0.16, 1.05), (0.24, 0.91), (0.27, -0.47), (0.16, -0.94), (-0.22, -1.30), (-0.91, -1.54)]
    for (a, za), (b, zb) in pairwise(rim):
        site.add(SILVER, strip(point(front + a, u, h + za), point(front + b, u, h + zb)), 0.17)
    site.add("#bbc2c2", strip(point(front - 0.40, u, h), point(front, u, h + 1.08)), 0.18)
    site.add("#acb4b6", strip(point(front - 0.91, u, h - 1.54), point(start, u, h - 1.04)), 0.14)
    for j in (0, -1):
        edge_pts = [point(start[j], u[j], h[j]), point(front[j], u[j], h[j])]
        site.add(SILVER, strip(edge_pts, np.asarray(edge_pts) - [0, 0, 1.10]), 0.18)
    for i in range(3, len(u) - 2, 6):
        at = point(front[i] + 0.278, u[i], h[i])
        bar(site, at + [0, 0, -0.46], at + [0, 0, 0.86], 0.032, "#9da7a7")
        if i % 12 == 3:
            light(
                site,
                point(front[i] - 0.47, u[i], h[i] - 1.36),
                point(front[i + 2] - 0.47, u[i + 2], h[i + 2] - 1.36),
                0.067,
            )
    # Recessed handrail lamps illuminate the viewing side and the timber immediately below.
    for i in range(6, len(u) - 4, 8):
        a, b = point(front[i : i + 2] - 0.21, u[i : i + 2], h[i : i + 2] + 0.54)
        light(site, a, b, 0.060)
    for i in range(3, len(u) - 2, 5):
        site.lights.append((*point(edge[i], u[i], h[i])[:2], h[i] + 0.14, 3.3))
    for off in BALCONY_SUPPORTS:
        s = l.back(off) + 2.55
        p = point(s, off, l.upper(off) - 1.13)
        site.add("#a5aaab", sdk.cylinder(0.43, 9.9, 14, p - [0, 0, 9.9]), 0.13)
        bar(site, p - [0, 0, 0.30], p + np.r_[ALONG * 2.4, 0], 0.48, STEEL)
    # People give the cantilever a scale without obstructing either stair entrance.
    for i, j in enumerate((11, 21, 40, 45, 61, 78, 85, 98)):
        person(site, point(front[j] - 1.0 - (i % 3) * 0.44, u[j], h[j]), i)
    return Polygon(np.vstack([point(start, u, h)[:, :2], point(front, u, h)[::-1, :2]]))


def person(site, p, i):
    for side in (-1, 1):
        q = p + np.r_[WEST * side * 0.105, 0]
        bar(site, q + [0, 0, 0.08], q + [0, 0, 0.86], 0.14, "#39464d")
    site.add(
        ("#7f5347", "#697773", "#b59d7d", "#546477")[i % 4],
        sdk.cylinder(0.235, 0.59, 8, p + [0, 0, 0.80]),
        0.13,
    )
    site.add("#b29378", sdk.cylinder(0.127, 0.23, 8, p + [0, 0, 1.41]), 0.14)


def flight(site, bottom, top, width, edge_lamps=True):
    a, b = np.asarray(bottom), np.asarray(top)
    direction = b[:2] - a[:2]
    normal = np.r_[-direction[1], direction[0], 0] / np.linalg.norm(direction)
    left, right = a + normal * width / 2, a - normal * width / 2
    count = max(1, int(np.ceil((b[2] - a[2]) / 0.167)))
    for i in range(count):
        d0, d1 = (b - a) * i / count, (b - a) * (i + 1) / count
        back = np.array([left + d0, right + d0])
        ahead = np.array([left + d1, right + d1])
        foot = ahead.copy()
        foot[:, 2] = back[:, 2]
        site.add("#a8aca9", strip(back, foot), "pavement")
        site.add("#747f83", strip(foot, ahead), 0.14)
        if i % 4 == 1 and edge_lamps:
            light(site, foot[0] - 0.12 * normal, foot[0] - 0.45 * normal, 0.041)
    for side in (-1, 1):
        p, q = a + side * normal * width / 2, b + side * normal * width / 2
        bar(site, p - [0, 0, 0.20], q - [0, 0, 0.20], 0.15, STEEL, 0.37, 0.13)
        rail(site, [p, q])
    return count


def stairways(site, l):
    # The 12 m west flight and 30 m² intermediate platform board the west sidewalk
    # through its guard opening. The upper flights follow the surveyed west stair.
    lower = point(1.65, 11.7, l.lower)
    landing_z = l.transfer
    top = point(1.65, 23.7, landing_z)
    count = flight(site, lower, top, 2.92)
    su = np.array([[-0.85, 23.7], [-0.85, 29.7], [4.15, 29.7], [4.15, 23.7]])
    plate(site, point(*su.T, landing_z), GRANITE, 0.30)
    rail(site, point([-0.85, -0.85], [23.7, 24.5], landing_z))
    rail(site, point([-0.85, -0.85, 4.15, 4.15], [27.7, 29.7, 29.7, 23.7], landing_z))
    for s in (0.1, 3.2):
        foot = point(s, 28.8, landing_z - 9.3)
        site.add(STEEL, sdk.cylinder(0.245, 9.1, 14, foot), 0.12)
    u = 26.1
    _, outer, upper_z = l.pavement(u)
    end = outer - 0.45
    mid = (-0.85 + end) * 0.5
    h = (landing_z + upper_z) * 0.5
    count += flight(site, point(-0.85, u, landing_z), point(mid + 0.78, u, h), 2.84)
    corners = np.array(
        [[mid - 0.78, u - 1.42], [mid - 0.78, u + 1.42], [mid + 0.78, u + 1.42], [mid + 0.78, u - 1.42]]
    )
    plate(site, point(*corners.T, h), GRANITE, 0.28)
    for v in (u - 1.42, u + 1.42):
        rail(site, point([mid - 0.78, mid + 0.78], v, h))
    # The upper pavement continues beyond the ~56 m balcony; follow its blended grade.
    west = point(end, u, upper_z)
    count += flight(site, point(mid - 0.78, u, h), west, 2.84)
    # Opposite bank-facing stair bends around the ramp portal. Its lower path joins
    # the east sidewalk at the open end of the bridge without crossing a carriageway.
    u0 = -10.15 - apron_width(0)
    bottom = point(-6.15, u0, l.walk_z(0))
    border = point([0, 0, -7.58, -7.58], [u0 - 1.4, u0 + 1.4, u0 + 1.4, u0 - 1.4], l.walk_z(0))
    plate(site, border, GRANITE, 0.30)
    rail(site, [border[1], border[2], border[3]])
    rail(site, [border[0], point(-4.74, u0 - 1.4, l.walk_z(0))])
    elbow = point(-6.15, -33.1, l.walk_z(0) + 5.16)
    count += flight(site, point(-6.15, u0 - 1.4, l.walk_z(0)), elbow, 2.82)
    su = np.array([[-7.56, -33.1], [-4.74, -33.1], [-4.74, -36.35], [-7.56, -36.35]])
    plate(site, point(*su.T, elbow[2]), GRANITE, 0.28)
    rail(site, point([-4.74, -4.74, -7.56], [-33.1, -36.35, -36.35], elbow[2]))
    # The upper flight clears the east end of the cantilever before climbing past its soffit.
    u = -34.77
    _, outer, upper_z = l.pavement(u)
    count += flight(site, point(-7.56, u, elbow[2]), point(outer - 0.40, u, upper_z), 2.64)
    return count


def cut_bench(site, ground, base):
    """Return the excavation footprint and build its stepped shotcrete faces and narrow berms."""
    outer = np.array([[-1.0, -47.5], [-1.0, -13.4], [50.8, -13.4], [50.8, -47.5]])
    inner = np.array([[14.5, -42.5], [14.5, -16.0], [48.7, -16.0], [48.7, -42.5]])
    bounds = point(*outer.T, 0)[:, :2]
    for edge in range(4):
        k = (edge + 1) % 4
        ts = np.linspace(0, 1, 29)[:, None]
        rim = outer[edge] + (outer[k] - outer[edge]) * ts
        bed = inner[edge] + (inner[k] - inner[edge]) * ts
        surface = ground(point(*rim.T, 0)[:, :2])
        prev = point(*rim.T, surface)
        for i, (offset, drop) in enumerate(
            ((0.19, 0.16), (0.24, 0.32), (0.46, 0.34), (0.51, 0.59), (0.70, 0.61), (0.78, 0.87), (1, 1))
        ):
            su = (1 - offset) * rim + offset * bed
            elev = (1 - drop) * surface + drop * base
            q = point(*su.T, elev)
            # In the lower half the 2026 photographs show steel/net slope protection.
            tint = ("#8f897d", "#817e75", "#899078", "#908b82", "#869178", "#898782", "#989182")[i]
            site.add(tint, strip(prev, q), 0.09)
            if edge in (0, 3) and i in (1, 3, 5):
                for j in range(2, 27, 3):
                    a = prev[j] * 0.52 + q[j] * 0.48
                    site.add("#8e9391", sdk.cylinder(0.108, 0.095, 6, a), 0.10)
            prev = q
    pad = point(*inner.T, base)
    plate(site, pad, "#94948a", 0.23, 0.12)
    return Polygon(bounds)


def safety_edge(site, a, b):
    """Yellow reusable site panels with mesh infill and a solid toe board."""
    run = b - a
    count = max(1, int(np.ceil(np.linalg.norm(run) / 2.4)))
    for lo, hi in pairwise(np.linspace(0, 1, count + 1)):
        x = a + run * lo
        y = a + run * hi
        for z, th in ((0.16, 0.17), (0.62, 0.045), (1.13, 0.068)):
            bar(site, x + [0, 0, z], y + [0, 0, z], th, "#b8a04e", glow=0.19)
        for t in (0, 0.5, 1):
            q = (1 - t) * x + t * y
            bar(site, q + [0, 0, 0.13], q + [0, 0, 1.13], 0.047, "#ae9847", glow=0.18)
        bar(site, x + [0, 0, 0.22], y + [0, 0, 1.04], 0.032, "#8d8d7c", glow=0.14)


def worksite(site, ground, l):
    # Front row faces Jiabin Road. A narrow court leaves the north kerb clear.
    base = float(ground(point(48.5, -27, 0)[:2])[0] + 0.38)
    cut = cut_bench(site, ground, base)
    levels = np.linspace(base + 0.30, l.walk_z(0) + 1.1, 7)
    stations = np.array([17.3, 29.5, 42.0])
    offsets = np.array([-41.0, -32.8, -24.5, -16.4])

    def column(s, u, z):
        # The perimeter columns lean slightly; the two inner bays stay plumb.
        factor = (z - levels[0]) / (levels[-1] - levels[0])
        return point(s - (s - 29.5) * 0.025 * factor, u - (u + 28.7) * 0.043 * factor, z)

    for s in stations:
        for u in offsets:
            p = column(s, u, levels[0])
            q = column(s, u, levels[-1] + 0.34)
            site.add("#7a8385", sdk.tube([p, q], 0.35, 14), 0.20)
            site.add("#b4b6aa", sdk.cylinder(0.63, 0.42, 12, p - [0, 0, 0.30]), 0.14)
            for h in levels[1:-1]:
                site.add("#a8aead", sdk.cylinder(0.40, 0.19, 12, column(s, u, h) - [0, 0, 0.095]), 0.22)
    for level, h in enumerate(levels[1:], 1):
        for s in stations:
            bar(
                site,
                column(s, offsets[0], h - 0.36),
                column(s, offsets[-1], h - 0.36),
                0.42,
                "#69777c",
                0.75,
                0.20,
            )
            bar(
                site,
                column(s, offsets[0], h - 0.67),
                column(s, offsets[-1], h - 0.67),
                0.56,
                "#8b9697",
                0.095,
                0.20,
            )
        for u in offsets:
            bar(
                site,
                column(stations[0], u, h - 0.32),
                column(stations[-1], u, h - 0.32),
                0.40,
                "#778589",
                0.59,
                0.19,
            )
        # Open centre lets the four installed inclined trusses be seen from above.
        for s0, s1, u0, u1 in (
            (17.1, 22.1, -41.2, -16.2),
            (37.0, 42.2, -41.2, -16.2),
            (22.1, 37.0, -41.2, -36.7),
        ):
            if level == 6 and s0 == 37:
                continue
            ring = np.array([[s0, u0], [s0, u1], [s1, u1], [s1, u0]])
            deck = point(*ring.T, h + 0.055)
            plate(site, deck, "#a1a7a6", 0.205, 0.21 if level < 5 else 0.16)
            if s0 == 17.1:
                safety_edge(site, deck[2], deck[3])
        front = point(42.35, [-40.7, -16.7], h + 0.06)
        if level < 6:
            safety_edge(site, *front)
        if level in (1, 3, 5):
            a, b = point(41.75, [-39, -37.0], h - 0.63)
            light(site, a, b, 0.067, False)
    # Four stationary, partially enclosed inclined escalator trusses, as erected on site.
    for i in range(4):
        lane = -32.8 + (i % 2) * 4.45
        x, y = (22.1, 37.0) if i % 2 == 0 else (37.0, 22.1)
        p = point(x, lane, levels[i] + 0.18)
        q = point(y, lane, levels[i + 1] + 0.18)
        a = np.array([p, q])
        site.add("#647675", strip(a - np.r_[WEST * 0.83, 0.27], a + np.r_[WEST * 0.83, -0.27]), 0.14)
        for side in (-1, 1):
            top = a + np.r_[WEST * side * 0.86, 0.32]
            bot = top - [0, 0, 0.92]
            for span in (top, bot):
                bar(site, *span, 0.13, "#899497", glow=0.18)
            for j in range(8):
                b0 = (top if j % 2 else bot)[0] + (q - p) * j / 8
                b1 = (bot if j % 2 else top)[0] + (q - p) * (j + 1) / 8
                bar(site, b0, b1, 0.082, "#7f8b8c", glow=0.18)
        if i == 0:
            sheet = np.array([p + (q - p) * 0.35, p + (q - p) * 0.72]) + [0, 0, 0.48]
            site.add("#4b7973", strip(sheet - np.r_[WEST, 0], sheet + np.r_[WEST, 0]), 0.13)
    # Blue and off-white corrugated hoarding is set back from Jiabin Road.
    for j, u in enumerate(np.arange(-42.5, -16.3, 2.2)):
        if j in (5, 6):
            continue
        q = point(48.1, u + 1.05, base + 1.06)
        site.add(
            ("#677f8b", "#acb5ad", "#9eaca6")[j % 3],
            theatre.oriented_box((2.10, 0.12, 2.12), q[:2], q[2], WEST),
            0.17,
        )
        bar(site, q - np.r_[WEST * 1.06, 1.06], q - np.r_[WEST * 1.06, -1.10], 0.09, "#52616a")
    return cut, levels


def bridge_details(site, glass, l):
    s = np.linspace(0, 47.5, 20)
    for side in (-1, 1):
        u = side * 8.37 - (apron_width(s) if side < 0 else 0)
        h = l.walk_z(s) - 0.24
        foot = point(s, u, h)
        for a, b in pairwise(foot):
            near, far = a + [0, 0, 0.86], b + [0, 0, 0.86]
            site.add("#a4b4ad", strip(np.array([near, far]), np.array([a, b]) + [0, 0, 1.24]), 0.15)
            glass.append(strip(np.array([a, b]) + [0, 0, 1.24], np.array([a, b]) + [0, 0, 2.40]))
            bar(site, near, a + [0, 0, 2.45], 0.079, "#bdc6c2", glow=0.20)
            bar(site, a + [0, 0, 2.40], b + [0, 0, 2.40], 0.079, "#c0c6c5", glow=0.18)
        bar(site, foot[-1] + [0, 0, 0.86], foot[-1] + [0, 0, 2.45], 0.079, "#bdc6c2", glow=0.20)
    # Concrete wing walls retire behind the approach. The carriageways enter below the balcony.
    for u in (-19.0, 18.2):
        face = point([-12.4, -6.6], u, l.upper(u) - 1.85)
        bottom = face - [0, 0, 12.0]
        site.add("#8e938e", strip(face, bottom), 0.13)
        for z in (1.8, 4.2, 6.6, 9.0):
            p, q = face - [0, 0, z]
            bar(site, p, q, 0.075, "#777e7c", glow=0.13)
    for u in (-25.3, 16.5):
        light(site, point(-9.0, u, l.upper(u) - 2.40), point(-7.35, u, l.upper(u) - 2.40), 0.09)
    return len(s) - 1


def section_hits(su, heights, station):
    """Intersections with the near bridge approach; the far end of the ramp doubles back inland."""
    for i in np.flatnonzero((su[:-1, 0] - station) * (su[1:, 0] - station) <= 0):
        ds = su[i + 1, 0] - su[i, 0]
        if abs(ds) < 0.0001:
            continue
        t = (station - su[i, 0]) / ds
        offset = su[i, 1] + t * (su[i + 1, 1] - su[i, 1])
        if abs(offset) < 32:
            yield offset, heights[i] + t * (heights[i + 1] - heights[i])


def bore_section(profiles, station):
    """Sample both road edges, including the oblique ramp merge."""
    hits = []
    for p in profiles:
        for side in (-1, 1):
            edge = local(p.xy + side * p.right * p.width / 2)
            hits.extend(section_hits(edge, p.z, station))
    offsets, heights = np.asarray(hits).T
    return offsets.min() - 0.47, offsets.max() + 0.47, heights.max()


def tunnel_head(site, l, soil):
    """Recess the road portals into one stone-faced abutment under the public balcony."""
    stations = np.linspace(-22.6, -11.3, 11)
    arches = []
    for group in l.bores:
        rings = []
        for s in stations:
            left, right, z = bore_section(group, s)
            f = np.array([0, 0.055, 0.14, 0.86, 0.945, 1])
            u = left + (right - left) * f
            h = z + np.array([4.76, 5.07, 5.19, 5.19, 5.07, 4.76])
            rings.append(point(s, u, h))
        for rear, front in pairwise(rings):
            site.add("#737c7c", strip(rear, front), 0.14)
            for j in (0, -1):
                rim = np.stack([rear[j], front[j]])
                site.add("#929a95", strip(rim, rim - [0, 0, 5.22]), 0.16)
                site.add("#c4bb9d", strip(rim - [0, 0, 3.78], rim - [0, 0, 3.62]), 0.26)
        face = rings[-1]
        u = local(face[:, :2])[:, 1]
        crest = point(stations[-1], u, np.maximum(l.upper(u) - 1.10, face[:, 2] + 0.35))
        site.add("#adb2aa", strip(face, crest), 0.27)
        # The buried roof meets the sidewalk at the back; its river edge sits below the cantilever.
        land = point(stations[0], u, l.upper(u) - 0.22)
        site.add("#9d9d8f", strip(land, crest), 0.15)
        for j, side in ((0, -1), (-1, 1)):
            outer = face[j] + np.r_[WEST * 0.75 * side, 0]
            q = np.array([face[j], outer])
            site.add("#abb0a8", strip(q + [0, 0, 0.22], q - [0, 0, 5.25]), 0.21)
            for z in (0.65, 1.03, 1.41):
                a, b = q - [0, 0, 4.76 - z]
                bar(
                    site,
                    a + np.r_[ALONG * 0.045, 0],
                    b + np.r_[ALONG * 0.045, 0.13],
                    0.10,
                    "#bdad69",
                    glow=0.28,
                )
        for j in (2, 3):
            light(site, rings[-2][j] - [0, 0, 0.12], face[j] - [0, 0, 0.12], 0.089, False)
        arches.append((u[0], u[-1], crest[0, 2], crest[-1, 2]))
        middle = (len(u) - 1) // 2
        threshold = point(stations[-1] + 0.06, (u[0] + u[-1]) * 0.5, face[middle, 2] + 0.33)
        site.signs.append(
            dict(
                tunnel=True,
                name="千厮门隧道",
                xy=threshold[:2].round(3).tolist(),
                z=round(float(threshold[2]), 3),
                front=ALONG.round(5).tolist(),
            )
        )
    left, right = arches
    # Close the spandrel and side returns, without placing columns in moving lanes.
    for u0, u1, z0, z1 in (
        (left[1] + 0.62, right[0] - 0.62, left[3], right[2]),
        (left[0] - 3.1, left[0] - 0.64, left[2], left[2]),
        (right[1] + 0.64, right[1] + 2.2, right[3], right[3]),
    ):
        if u1 <= u0:
            continue
        edge = point(stations[-1], [u0, u1], [z0, z1])
        site.add("#969e96", strip(edge, edge - [0, 0, 8.8]), 0.19)
        for h in (1.4, 2.55, 3.70):
            bar(site, *(edge + np.r_[ALONG * 0.027, -h]), 0.035, "#717c79", glow=0.14)
    # The original road cut punched through the public terrace. Seal the roof over both
    # traffic streams and retain the leading cut faces until they disappear under the bridge.
    bounds = []
    for s in np.linspace(stations[0], 8, 19):
        a, _, za = bore_section(l.bores[0], min(s, -0.8))
        _, b, zb = bore_section(l.bores[1], min(s, -0.8))
        bounds.append([s, a - 0.72, b + 0.72, za, zb])
    s, a, b, za, zb = np.asarray(bounds).T
    for edge in (point(s, a, za - 0.35), point(s, b, zb - 0.35)):
        top = edge.copy()
        top[:, 2] = np.maximum(soil(edge[:, :2]) + 0.02, edge[:, 2] + 0.1)
        site.add("#939b91", strip(edge, top), 0.13)
    # Fan the two carriageways out between the tunnel mouths and the continuous bridge
    # surface. A paved shoulder under the original lane ribbons closes the exposed DEM cuts.
    ss = np.linspace(stations[-1] - 0.7, 0.42, 29)
    cross = []
    for i, group in enumerate(l.bores):
        rows = []
        for at in ss:
            left_edge, right_edge, z = bore_section(group, min(at, -0.86))
            ds = (at - (stations[-1] - 0.7)) / (0.42 - (stations[-1] - 0.7))
            # At the deck end, seat the full paved width against the two sides of the median.
            mix = np.clip((ds - 0.79) / 0.21, 0, 1)
            left_edge = (1 - mix) * left_edge + mix * (-8.0 - apron_width(0) if i == 0 else 0.7)
            right_edge = (1 - mix) * right_edge + mix * (-0.7 if i == 0 else 8.0)
            heights = [h for p in group for _, h in section_hits(local(p.xy), p.z, at)]
            pavement = min(heights, default=z) - 0.075
            rows.append((left_edge, right_edge, pavement * (1 - mix) + (l.walk_z(0) - 0.25 + 0.025) * mix))
        lo, hi, h = np.asarray(rows).T
        lane_l, lane_r = point(ss, lo, h), point(ss, hi, h)
        site.add("#4c5054", strip(lane_l, lane_r), 0.09)
        outer = lo if i == 0 else hi
        inward = 0.11 if i == 0 else -0.11
        site.add(
            "#c2c0ad",
            strip(point(ss, outer + inward, h + 0.022), point(ss, outer + inward * 2.15, h + 0.022)),
            0.21,
        )
        cross.append(lane_r if i == 0 else lane_l)
    site.add("#747674", strip(cross[1] - [0, 0, 0.12], cross[0] - [0, 0, 0.12]), 0.11)
    outer_l, outer_r = point(s, a, za - 1.55), point(s, b, zb - 1.55)
    site.add("#797c74", strip(outer_r, outer_l), 0.12)
    return Polygon(np.vstack([outer_l[:, :2], outer_r[::-1, :2]]))


def upper_sidewalk(site, l, soil):
    """Set the landward pavement into the actual slope across Cangbai Road."""
    u = np.linspace(-18, 39, 58)
    curb = l.kerb(u) - 2 * l.half - 0.095
    width = 2.85 + 0.85 * np.sin(np.pi * (u + 18) / 57) ** 2
    back = curb - width
    grade = l.upper(u) - 0.01
    edge, heel = point(curb, u, grade), point(back, u, grade + 0.055)
    site.add("#aaa89c", strip(heel, edge), "pavement")
    site.add(NOSING, strip(edge, edge - [0, 0, 0.185]), 0.19)
    natural = point(back - 0.36, u, 0)
    natural[:, 2] = soil(natural[:, :2])
    high = heel.copy()
    high[:, 2] = np.maximum(natural[:, 2], heel[:, 2] + 0.19)
    site.add("#9b998a", strip(heel, high), 0.17)
    site.add("#adb0a0", strip(natural, high), 0.16)
    for i in range(1, 7):
        a = heel.copy()
        a[:, 2] = np.minimum(high[:, 2] - 0.028, heel[:, 2] + 0.54 * i)
        site.add("#898a7e", strip(a + np.r_[ALONG * 0.009, 0], a + np.r_[ALONG * 0.009, 0.024]), 0.15)
    for j in (0, -1):
        q = np.array([edge[j], heel[j], natural[j]])
        old = q.copy()
        old[:, 2] = soil(q[:, :2])
        site.add("#96988b", strip(q, old), 0.13)
    for i in (5, 14, 26, 38, 49):
        xy = point(back[i] + 0.99, u[i], 0)[:2]
        site.add("#626b61", theatre.oriented_box((1.48, 1.28, 0.08), xy, grade[i] + 0.07, WEST), 0.12)
        site.tree(xy, grade[i] + 0.11, 2.15 if i % 2 else 2.55, i % 3)
    for i in (18, 43):
        site.bench(point(back[i] + 0.70, u[i], 0)[:2], grade[i] + 0.055, WEST)
        site.lamp(point(back[i] + 0.52, u[i] - 2.0, 0)[:2], grade[i] + 0.055, ALONG, low=False)
    return Polygon(np.vstack([edge[:, :2], natural[::-1, :2]]))


def rail_portal(site, l, ground):
    """Excavate the last metres of the rail bed where the city DEM crosses the train envelope."""
    s = np.linspace(-1.0, 21.0, 23)
    rail = l.walk_z(s) - 0.25 - 13.0 + 1.05 + 0.18
    for side in (-1, 1):
        rim = point(s, side * 6.08, rail - 1.1)
        soil = ground(rim[:, :2])
        upper = rim.copy()
        upper[:, 2] = np.maximum(rail - 1.07, soil + 0.04)
        site.add("#8a908a", strip(rim, upper), 0.12)
        rear = point([-1.0, 3.1], side * 5.60, rail[:2] - 1.09)
        site.add("#838986", strip(rear, rear + [0, 0, 5.84]), 0.14)
        light(site, rear[0] + [0, 0, 4.95], rear[1] + [0, 0, 4.95], 0.055, False)
    floor_l, floor_r = point(s, -6.08, rail - 1.10), point(s, 6.08, rail - 1.10)
    site.add("#777a75", strip(floor_r, floor_l), 0.09)
    return Polygon(np.vstack([floor_l[:, :2], floor_r[::-1, :2]]))


def fixture_samples(site):
    """Representative positions of modelled light bars; the sign of the reach selects the lamp colour."""
    fixtures = []
    for color, reach in ((WARM, 7.4), (WORK_LIGHT, -8.5)):
        group = []
        for mesh in site.groups[color, 0.91]:
            p = mesh.bounds.mean(axis=0)
            if all(np.linalg.norm(p - q) > 5.5 for q in group):
                group.append(p)
        fixtures.extend([*p.round(3).tolist(), reach] for p in group)
    return fixtures


def build(g, terrain, network):
    l = Layout(network)
    site = theatre.Site(g)
    glass = []
    balcony_outline = balcony(site, l)
    treads = stairways(site, l)
    ground = graded_rim(g, terrain, [-308, 423, -180, 546])
    work_cut, levels = worksite(site, ground, l)
    panels = bridge_details(site, glass, l)
    throat = rail_portal(site, l, ground)
    road_cut = tunnel_head(site, l, ground)
    sidewalk_cut = upper_sidewalk(site, l, ground)
    for i, (s, u) in enumerate(
        (
            (6.9, 21.4),
            (10.2, 22.1),
            (16.5, 20.8),
            (20.0, 22.4),
            (25.6, 21.0),
            (33.1, 20.7),
            (37.3, 21.9),
            (8.0, -49.0),
            (15.8, -48.4),
            (26.8, -48.7),
            (34.8, -49.2),
            (43.9, -47.9),
        )
    ):
        xy = point(s, u, 0)[:2]
        site.planting(xy, float(ground(xy)[0]), 1.7 if i % 3 else 2.3, i % 3 == 0)
    parts, _, _, _, _ = site.finish()
    stats = {
        "balcony_m2": round(balcony_outline.area, 1),
        "transfer_m2": 30,
        "west_flight_run_m": 12,
        "stair_treads": treads,
        "worksite_levels": 6,
        "worksite_columns": 12,
        "installed_trusses": 4,
        "worksite_rise_m": round(levels[-1] - levels[0], 1),
        "acoustic_bays": panels * 2,
    }
    return (
        parts,
        [(sdk.merge(glass), sdk.hex_color("#b6c7bd"), 0)],
        work_cut.union(throat).union(road_cut).union(sidewalk_cut),
        stats,
        site.signs,
        fixture_samples(site),
    )
