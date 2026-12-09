"""Mapped boarding ramps, their public shore connections and the Danzishi ferry pontoon."""

import json

import numpy as np
import shapely
from shapely.geometry import LineString, Point, Polygon

from . import chaotianmen, sdk, theatre
from .ground import DATA

FERRY, FERRY_RAMP, FERRY_LINK = 1314121095, 1314119447, 1499726163
FRAME, GALV, DECK, LIP = "#47585a", "#a9b5ad", "#9d9686", "#c3b9a1"


def rail(site, edge, cap=GALV):
    """Slim posts and a handrail, open at each end of the boarding path."""
    for point in edge:
        site.add(FRAME, sdk.cylinder(0.047, 1.04, 6, point))
    for h, r, color in ((1.04, 0.048, cap), (0.54, 0.028, FRAME)):
        site.add(color, sdk.tube(edge + [0, 0, h], r, 6))


def rescue_ring(site, centre, tangent):
    angle = np.linspace(0, 2 * np.pi, 17)
    ring = (
        centre
        + np.outer(0.30 * np.cos(angle), [*tangent, 0])
        + np.outer(0.30 * np.sin(angle), [0, 0, 1])
    )
    for i in range(0, 16, 4):
        site.add("#cb623d", sdk.tube(ring[i : i + 4], 0.068, 7))
        site.add("#e9dfbb", sdk.tube(ring[i + 3 : i + 5], 0.068, 7))


def access(site, line, width, start, end, steps=False, floating=False):
    """Finish on the two mating deck levels. Retain every mapped corner and switchback."""
    xy = np.asarray(line.simplify(0.025).segmentize(2.7).coords)
    s = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    plate = max(0.1, s[-1] - 1.3)
    if not steps:
        stations = np.unique(np.r_[s, plate])
        xy = np.column_stack([np.interp(stations, s, v) for v in xy.T])
        s = stations
    t = np.gradient(xy, axis=0)
    t /= np.maximum(0.0001, np.linalg.norm(t, axis=1, keepdims=True))
    n = t[:, [1, 0]] * [-1.0, 1.0]
    left, right = xy - n * width / 2, xy + n * width / 2
    # A short, level receiving plate meets the float. Interpolate to the same height
    # on the landward end of the next section even when the DEM submerges that node.
    z = np.interp(s, [0, plate, s[-1]], [start, end, end])
    natural = np.maximum(
        theatre.ground_height(site.g, left), theatre.ground_height(site.g, right)
    )
    z = np.maximum(z, natural + 0.13)
    z[[0, -1]] = [start, end]
    edges = [theatre.xyz(p, z) for p in (left, right)]
    for edge in edges:
        site.add(
            FRAME if floating else "#877d69",
            chaotianmen.strip(edge, edge - [0, 0, 0.30]),
        )
        rail(site, edge)
    if steps:
        for i in range(len(s) - 1):
            count = max(1, int(np.ceil(abs(z[i + 1] - z[i]) / 0.165)))
            a, b = [np.linspace(e[i], e[i + 1], count + 1) for e in edges]
            # A tread meets its riser, both share the exact finished step edge.
            for j in range(count):
                a1, b1 = a[j + 1].copy(), b[j + 1].copy()
                a1[2] = b1[2] = a[j, 2]
                site.add(
                    "#ac9e86",
                    chaotianmen.strip(
                        a[[j, j + 1]] * [1, 1, 0] + [0, 0, a[j, 2]],
                        b[[j, j + 1]] * [1, 1, 0] + [0, 0, a[j, 2]],
                    ),
                )
                if abs(a[j + 1, 2] - a1[2]) > 0.005:
                    site.add(
                        "#807665",
                        chaotianmen.strip(
                            np.array([a1, a[j + 1]]), np.array([b1, b[j + 1]])
                        ),
                    )
        return
    site.add(DECK, chaotianmen.strip(*edges))
    for edge, opposite in zip(edges, reversed(edges)):
        site.add(
            LIP,
            chaotianmen.strip(
                edge + [0, 0, 0.015], edge * 0.95 + opposite * 0.05 + [0, 0, 0.015]
            ),
        )
    if floating:
        for edge in edges:
            for a, b in zip(edge[:-1], edge[1:]):
                site.add(
                    FRAME, sdk.beam(a + [0, 0, 0.10], b + [0, 0, 0.92], 0.055, 0.065)
                )
        for dist in np.arange(1.2, s[-1] - 0.5, 2.2):
            ends = [np.array([np.interp(dist, s, v) for v in e.T]) for e in edges]
            site.add(
                "#797d73",
                sdk.beam(
                    ends[0] + [0, 0, 0.012], ends[1] + [0, 0, 0.012], 0.037, 0.023
                ),
            )


def terminal(site, shape, shore_node, level):
    """Map outline for the hull. Low white accommodation, flat awning and open boarding gates."""
    top = level + 1.34
    centre = np.asarray(shape.centroid.coords[0])
    q = np.asarray(shape.minimum_rotated_rectangle.exterior.coords)
    sides = np.diff(q, axis=0)
    t = sides[np.argmax(np.linalg.norm(sides, axis=1))]
    t /= np.linalg.norm(t)
    n = t[[1, 0]] * [-1.0, 1.0]
    n *= np.sign((centre - shore_node) @ n)

    def box(color, u, v, h, dims, glow=0):
        site.add(
            color, theatre.oriented_box(dims, centre + t * u + n * v, top + h, t), glow
        )

    site.add("#394c50", sdk.extrude(shape, 2.05, top - 2.05))
    site.add(
        "#bcaa8f", sdk.extrude(shape.buffer(0.07, join_style="mitre"), 0.11, top - 0.11)
    )
    site.add(
        "#964f3e",
        sdk.extrude(shape.buffer(0.025, join_style="mitre"), 0.17, level + 0.30),
    )
    # The kiosk is offset from the open apron at the head of the gangway.
    box("#dcd8c9", -1.0, -0.65, 1.42, (23.8, 5.0, 2.84))
    box("#938878", -1.0, -0.65, 2.98, (25.5, 6.65, 0.28))
    box("#a69e8f", -1.0, -0.65, 3.15, (24.9, 6.25, 0.12))
    for v, sign in ((1.85, 1), (-3.15, -1)):
        for u in [-10.6, -7.6, -4.0, -0.4, 3.3, 6.8, 9.1]:
            box("#ece8d7", u, v + 0.04 * sign, 1.50, (1.50, 0.10, 1.29))
            box(
                "#526466",
                u,
                v + 0.10 * sign,
                1.50,
                (1.27, 0.04, 1.07),
                0.11 if u in (-7.6, -0.4, 6.8) else 0.025,
            )
            box("#c6c5b3", u, v + 0.13 * sign, 1.50, (0.07, 0.035, 1.08))
    for u in (-10, -5, 0, 5, 10):
        box(GALV, u, 1.54, 3.72, (0.09, 0.09, 1.20))
        box("#f0d8a6", u, 2.43, 2.80, (0.68, 0.24, 0.075), 0.78)
        site.river_lamps.append((*(centre + t * u + n * 2.43), top + 2.79, "dock"))
    outline = np.asarray(shape.exterior.coords)
    for a, b in zip(outline[:-1], outline[1:]):
        delta = b - a
        length = np.linalg.norm(delta)
        unit = delta / length
        for along in np.arange(1.8, length - 1.0, 4.8):
            pos = a + unit * along
            if np.linalg.norm(pos - shore_node) < 2.25:
                continue
            site.add(
                "#3d4340",
                theatre.oriented_box((0.58, 0.31, 0.91), pos, level + 0.58, unit),
            )
            if along % 9.6 < 5:
                inward = (centre - pos) / np.linalg.norm(centre - pos)
                site.add(
                    FRAME, sdk.cylinder(0.14, 0.30, 8, (*(pos + inward * 0.42), top))
                )
        for along in np.arange(0.3, length - 1.8, 2.15):
            seg = a + np.outer([along, along + 2.05], unit)
            near = seg.mean(axis=0)
            # Leave room for the incoming ramp and two ferry boarding plates.
            if np.linalg.norm(near - shore_node) < 3.3 or (
                (near - centre) @ n > 3
                and min(abs((near - centre) @ t - v) for v in (-13.0, 13.0)) < 2.0
            ):
                continue
            rail(site, theatre.xyz(seg, top))
    rescue_ring(site, np.r_[centre + 13.8 * t + 0.8 * n, top + 0.78], t)
    return dict(
        text="弹子石客运码头",
        at=[*(centre + n * 1.61), top + 4.02],
        normal=n.tolist(),
        width=18.4,
        height=1.70,
        ink="#bb4135",
        inkGlow=0.44,
    )


def build(g, network, banks, fleet):
    raw = json.loads((DATA / "osm_banks.json").read_text())["elements"]
    pier_tags = {
        w["id"]: w["tags"]
        for w in raw
        if w.get("tags", {}).get("man_made") == "pier" and w["type"] == "way"
    }
    mapped = set(pier_tags)
    by_id = {p.way["id"]: p for p in network.profiles}
    site = theatre.Site(g, banks.lights)
    replaced, routes, ramps, steps, fixed = set(), [], [], [], []
    clearances = []
    active = [
        (LineString([*track, track[0]]), radius)
        for _, radius, track in fleet
        if len(track) > 1
    ]

    def clearance(geom):
        return min(
            (geom.distance(path) - radius for path, radius in active), default=np.inf
        )

    # These three ways are a single surveyed berth. The final public footway climbs
    # to a dry street node, while its junction with the metal ramp is below the DEM waterline.
    area = next(Polygon(coords) for way, coords in network.areas if way["id"] == FERRY)
    pier, link = by_id[FERRY_RAMP], by_id[FERRY_LINK]
    chain = np.vstack([link.xy[::-1], pier.xy[-2::-1]])
    gate = chain[-1]
    width = pier.width
    ferry_line = LineString(chain)
    ferry_envelope = area.buffer(0.4).union(ferry_line.buffer(width / 2 + 0.2))
    if clearance(ferry_envelope) < 3:
        raise ValueError(
            "Danzishi ferry pontoon intrudes into a moving cruise corridor"
        )
    clearances.append(clearance(ferry_envelope))
    board = g.level + 1.34
    sign = terminal(site, area, gate, g.level)
    access(site, ferry_line, width, link.z[-1], board, floating=True)
    routes.extend([area, ferry_line])
    replaced.update([FERRY, FERRY_RAMP, FERRY_LINK])
    ramps.append(FERRY_RAMP)
    for wid in sorted(
        mapped - set(chaotianmen.PIERS) - {FERRY, FERRY_RAMP, theatre.GANGWAY}
    ):
        p = by_id.get(wid)
        if p is None or p.along[-1] > 90 or p.way["tunnel"]:
            continue
        ends = [p.refs[0][0], p.refs[-1][0]]
        neighbours = [
            [(q, k) for q, k in network.members.get(node, []) if q is not p]
            for node in ends
        ]
        if bool(neighbours[0]) == bool(neighbours[1]):
            continue
        flip = bool(neighbours[1])
        head_id = -1 if flip else 0
        path = LineString(p.xy[::-1] if flip else p.xy)
        head, tip = np.asarray(path.coords)[[0, -1]]
        if (
            banks.protected.covers(Point(head))
            or theatre.ground_height(g, tip)[0] > g.level + 1.0
            or not banks.water.buffer(4).covers(Point(tip))
        ):
            continue
        # Keep the whole assembly clear of the moving hull, including the posts.
        free = clearance(path.buffer(p.width / 2 + 0.24))
        if free < 3:
            continue
        peers = neighbours[1 if flip else 0]
        seated = p.z[head_id]
        attached = None
        if len(peers) == 1:
            q, k = peers[0]
            if (
                q.way["class"] in ("steps", "footway")
                and q.way["id"] not in mapped | replaced
                and k in (0, len(q.z) - 1)
                and q.along[-1] < 110
            ):
                far = 0 if k else -1
                if q.z[far] > board + 0.12 and q.z[far] >= q.z[k] - 0.35:
                    attached = (q, far)
        if attached is None and seated < board - 0.10:
            continue
        if attached:
            q, far = attached
            seated = max(board + 0.03, seated)
            approach = LineString(q.xy if far == 0 else q.xy[::-1])
            access(
                site,
                approach,
                q.width,
                q.z[far],
                seated,
                steps=q.way["class"] == "steps",
            )
            replaced.add(q.way["id"])
            routes.append(approach)
            if q.way["class"] == "steps":
                steps.append(q.way["id"])
        afloat = pier_tags[wid].get("floating") == "yes"
        access(site, path, p.width, seated, board, floating=afloat)
        replaced.add(wid)
        ramps.append(wid)
        routes.append(path)
        clearances.append(free)
        end = np.asarray(path.coords)[-2:]
        t = (end[1] - end[0]) / np.linalg.norm(end[1] - end[0])
        n = t[[1, 0]] * [-1.0, 1.0]
        # Keep the threshold and mooring hardware on the mapped pier footprint.
        foot = tip - 0.65 * t
        if not afloat:
            for side in (-1, 1):
                post = foot + n * (p.width / 2 - 0.19) * side
                bed = min(board - 0.4, theatre.ground_height(g, post)[0] - 0.25)
                site.add(FRAME, sdk.cylinder(0.15, board - bed, 8, (*post, bed)))
            fixed.append(wid)
            continue
        site.add(
            "#555f57",
            theatre.oriented_box((1.38, p.width - 0.10, 0.36), foot, board - 0.19, t),
        )
        for side in (-1, 1):
            pos = foot + n * (p.width / 2 - 0.20) * side
            site.add(FRAME, sdk.cylinder(0.105, 0.27, 8, (*pos, board)))
            site.add(
                "#535b54",
                theatre.oriented_box((0.39, 0.15, 0.08), pos, board + 0.28, t),
            )
        if wid % 3 == 0:
            pos = tip - 2.1 * t + n * (p.width / 2 + 0.055)
            rescue_ring(site, np.r_[pos, board + 0.65], t)
    banks.landing_ways = replaced
    stats = dict(
        mapped_ramps=ramps,
        access_stairs=steps,
        unclassified_piers=fixed,
        terminal_osm=FERRY,
        clearance_m=round(min(clearances), 1),
        terminal_area_m2=round(area.area),
    )
    return site.groups, sign, stats, shapely.union_all(routes)
