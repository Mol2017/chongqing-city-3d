"""Drape the complete OSM street graph, with a single position at every real junction."""

import itertools
import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree

from . import chaotianmen, waterfront
from .ground import DATA, num
from .theatre import ground_height

MAJOR = {"motorway", "trunk", "primary", "secondary", "tertiary"}
MOTOR = (
    MAJOR
    | {k + "_link" for k in MAJOR}
    | {"unclassified", "residential", "living_street", "service", "track"}
)
WALK = {"pedestrian", "footway", "path", "steps", "cycleway", "corridor"}
WIDTH = {
    "motorway": 13,
    "trunk": 13,
    "primary": 12,
    "secondary": 9,
    "tertiary": 8,
    "unclassified": 6,
    "residential": 6,
    "living_street": 5,
    "service": 4,
    "track": 3.6,
    "pedestrian": 7,
    "footway": 2.4,
    "path": 2,
    "steps": 2.6,
    "cycleway": 2.4,
    "corridor": 2.4,
}
WIDTH.update({k + "_link": 6 for k in MAJOR})


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def frame(xy):
    direction = unit(np.diff(xy, axis=0))
    tangent = unit(
        np.vstack((direction[0], direction[:-1] + direction[1:], direction[-1]))
    )
    return np.column_stack((tangent[:, 1], -tangent[:, 0]))


def stations(xy):
    return np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]


def grade_limit(p):
    kind = p.way["class"]
    return (
        0.125
        if kind in MAJOR
        else 0.145
        if kind.endswith("_link")
        else 0.185
        if p.motor
        else 0.70
    )


def interpolate(s, along, pts):
    return np.column_stack([np.interp(s, along, column) for column in pts.T])


def lines(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    return [line for item in getattr(geom, "geoms", ()) for line in lines(item)]


def decode(i, t):
    kind = t["highway"]
    lanes = num(t.get("lanes"))
    oneway = (
        t.get("oneway") in ("yes", "1", "true", "-1")
        or t.get("junction") == "roundabout"
    )
    way = {
        "id": i,
        "kind": "road",
        "name": t.get("name:en") or t.get("name"),
        "zh": t.get("name", ""),
        "lanes": lanes,
        "oneway": oneway,
        "bridge": t.get("bridge", "no") != "no",
        "tunnel": t.get("tunnel", "no") != "no" or t.get("covered") == "yes",
        "layer": int(num(t.get("layer")) or 0),
        "tags": t,
    }
    way["class"] = kind
    if waterfront.corridor(way):
        width = np.clip(lanes or 2, 1, 6) * 3.25 + 0.9
    elif num(t.get("width")):
        width = np.clip(num(t["width"]), 1.0, 32.0)
    elif lanes and kind in MOTOR:
        width = np.clip(lanes, 1, 7) * (3.35 if kind in MAJOR else 3.0) + 0.65
    elif oneway and kind in MAJOR:
        width = min(WIDTH[kind], 7.25)
    else:
        width = WIDTH.get(kind, 4.0)
    return way, float(width)


@dataclass(eq=False)
class Profile:
    way: dict
    xy: np.ndarray
    z: np.ndarray
    right: np.ndarray
    along: np.ndarray
    width: float
    refs: list
    built: np.ndarray
    openings: list = field(default_factory=list)
    anchors: dict = field(default_factory=dict)
    ceilings: dict = field(default_factory=dict)
    deck_grades: dict = field(default_factory=dict)

    # Stations occupied by mapped crossings, and lowered kerbs on each road edge.
    crossing_zones: list = field(default_factory=list)
    kerb_ramps: dict = field(default_factory=dict)
    apron_cuts: list = field(default_factory=list)

    def point(self, station, offset=0.0, lift=0.0):
        """Sample the same graded, laterally offset ribbon used by the road renderer."""
        offset = np.asarray(offset)
        x, y = (
            np.interp(station, self.along, self.xy[:, k])
            + offset * np.interp(station, self.along, self.right[:, k])
            for k in (0, 1)
        )
        return np.stack(
            np.broadcast_arrays(x, y, np.interp(station, self.along, self.z) + lift),
            axis=-1,
        )

    def paint_clear(self, start, end):
        clear = np.ones(np.broadcast(start, end).shape, bool)
        for lo, hi in itertools.chain(self.openings, self.crossing_zones):
            clear &= (end < lo) | (start > hi)
        return clear

    @property
    def motor(self):
        return self.way["class"] in MOTOR

    def free(self, s, margin=0.0):
        mask = np.ones(np.shape(s), bool)
        for lo, hi in self.openings:
            mask &= (s < lo - margin) | (s > hi + margin)
        return mask

    def sections(self, mask):
        """Inclusive vertex slices for a mask of intervals, including a one-segment link."""
        cuts = np.flatnonzero(np.diff(np.r_[False, mask, False]))
        return [slice(a, b + 1) for a, b in zip(cuts[::2], cuts[1::2])]

    def smooth_to(self, anchors, reach):
        """Interpolate prescribed corrections and fade them into each unaltered approach."""
        if not anchors:
            return
        indices = np.array(sorted(anchors))
        axis = self.along[indices]
        corrections = np.asarray([anchors[i] for i in indices])
        where = np.minimum(np.searchsorted(axis, self.along), len(axis) - 1)
        distance = np.minimum(
            abs(self.along - axis[where]),
            abs(self.along - axis[np.maximum(0, where - 1)]),
        )
        # Closely spaced anchors blend directly. A long approach decays to its own grade.
        weight = np.maximum(0.0, 1.0 - distance / reach)
        for column, values in enumerate(corrections.T):
            change = weight * np.interp(self.along, axis, values)
            if column < 2:
                self.xy[:, column] += change
            else:
                self.z += change


def profile(ground, way, width, coords, refs, important, crossing_nodes=()):
    ds = stations(coords)
    keep = np.r_[True, np.diff(ds) > 0.005]
    ds, coords, refs = ds[keep], coords[keep], np.asarray(refs, dtype=object)[keep]
    if len(ds) < 2:
        return None
    samples = [ds]
    for a, b in itertools.pairwise(ds):
        if b - a > 5.5:
            samples.append(np.linspace(a, b, int(np.ceil((b - a) / 5.5)) + 1)[1:-1])
    # Sample the mouths of the junction explicitly so the kerb ends close to its return.
    for s, n in zip(ds, refs):
        if (
            n in crossing_nodes
            and way["class"] in WALK
            and not way["bridge"]
            and not way["tunnel"]
        ):
            # Keep a sample at each metre through the kerbs and the rear of the
            # landings. Coarse DEM samples can otherwise put a step at the lip.
            samples.append(np.clip(s + np.arange(-17.0, 18.0), 0, ds[-1]))
        elif n in important:
            samples.append(
                np.clip(s + np.array([-10.0, -6.0, -3.0, 3.0, 6.0, 10.0]), 0, ds[-1])
            )
    ss = np.unique(np.concatenate(samples).round(7))
    xy = interpolate(ss, ds, coords)
    right = frame(xy)
    half = width / 2
    margins = [-half, 0.0, half]
    if waterfront.corridor(way):
        margins += [half + 3.1] if way["oneway"] else [-half - 3.1, half + 3.1]
    heights = [ground_height(ground, xy + right * h) for h in margins]
    terrain = np.maximum.reduce(heights)
    if way["tunnel"]:
        z = np.minimum.reduce(heights) - max(5.8, abs(way["layer"]) * 3.7)
    elif way["bridge"]:
        # Continue the approach grade across a valley. Local grade separation is
        # constrained against intersecting roads before pinning the shared nodes.
        ends = np.maximum(terrain[[0, -1]], ground.level + 6.0)
        z = np.maximum(terrain + 0.32, np.interp(ss, ss[[0, -1]], ends) + 0.32)
    else:
        z = terrain + (0.32 if way["class"] in MOTOR else 0.19)
    indices = np.searchsorted(ss, ds.round(7))
    return Profile(
        way, xy, z, right, ss, width, list(zip(refs, indices)), np.zeros(len(ss), bool)
    )


class RoadGraph:
    def __init__(self, ground, bridges, source=None, port_access=(), tunnel_cover=None, profile_limit=None):
        data = (
            source
            if source is not None
            else json.loads((DATA / "road_network.json").read_text())
        )
        self.controls = dict(data["controls"])
        self.coords = {i: (x, y) for i, x, y in data["nodes"]}
        self.bounds = box(ground.gx[0], ground.gy[0], ground.gx[-1], ground.gy[-1])
        self.profiles, self.areas, self.terminals, self.portals = [], [], [], []
        self.junctions = {}
        self.members = defaultdict(list)
        self.stats = Counter()
        self.branch_degree = Counter()
        self.features = defaultdict(set)
        important = Counter()
        for i, tags, refs in data["ways"]:
            kind = tags["highway"]
            if kind == "construction":
                for n in (refs[0], refs[-1]):
                    self.features[n].add("construction")
            if kind in MOTOR | WALK:
                important.update(set(refs))
                for n in (refs[0], refs[-1]):
                    self.features[n].add(kind)
        keys = {n for n, v in important.items() if v >= 2}
        crossing_nodes = {n for n, t in self.controls.items() if t.get("highway") == "crossing"}
        for i, tags, refs in data["ways"]:
            if tags["highway"] not in MOTOR | WALK:
                continue
            way, width = decode(i, tags)
            if tags.get("oneway") == "-1":
                refs = refs[::-1]
            coords = [self.coords[n] for n in refs]
            if tags.get("area") == "yes" and refs[0] == refs[-1]:
                self.areas.append((way, coords))
                continue
            line = LineString(coords)
            if self.bounds.covers(line):
                pieces = [(np.asarray(coords), refs)]
            else:
                # Recover this way's own node IDs only. A clipped map edge has no
                # fabricated node and cannot join another level at the same XY.
                ids = dict(zip(coords, refs))
                pieces = [
                    (np.asarray(piece.coords), [ids.get(p) for p in piece.coords])
                    for piece in lines(line.intersection(self.bounds))
                ]
            for pts, ids in pieces:
                p = profile(ground, way, width, pts, ids, keys, crossing_nodes)
                if p is None:
                    continue
                self.profiles.append(p)
                for n, k in p.refs:
                    if n is not None:
                        self.members[n].append((p, k))
                    if p.motor and n is not None:
                        self.branch_degree[n] += int(k > 0) + int(k < len(p.xy) - 1)
                if p.motor:
                    self.stats["motor_m"] += p.along[-1]
                else:
                    self.stats["walk_m"] += p.along[-1]
                if p.motor and way["tunnel"]:
                    self.stats["tunnel_m"] += p.along[-1]
                if p.motor and p.along[-1] < 4:
                    self.stats["short_links"] += 1
                if i == chaotianmen.SERVICE_LANE and port_access:
                    for line, level in port_access:
                        axis = stations(np.asarray(line.coords))
                        for k, xy in enumerate(p.xy):
                            point = Point(xy)
                            if line.distance(point) < 0.18:
                                p.built[k] = True
                                p.z[k] = np.interp(line.project(point), axis, level)
                if tunnel_cover and p.motor and way["tunnel"]:
                    tunnel_cover(p)
                if profile_limit:
                    profile_limit(p)
                bridges.fit(p)
        self.join()
        # Mark the common Jiabin viaduct grade separately from geometry supplied by authored bridges.
        from .skills.hongya_frontage import constrain_viaduct, grade_dicui_walk
        for p in self.profiles:
            constrain_viaduct(p)
            for k, z in p.deck_grades.items():
                p.z[k] = z
        for members in self.members.values():
            fixed = [p.deck_grades[k] for p, k in members if k in p.deck_grades]
            if fixed:
                # At the same OSM node a walkway drops its curb to the carriageway.
                level = min(fixed)
                for p, k in members:
                    p.z[k] = level
                    if k in p.deck_grades:
                        p.deck_grades[k] = level
        self.fair_grades()
        from .skills.qiansimen_landing import limit_tunnels
        limit_tunnels(self.profiles)
        self.separate_levels()
        grade_dicui_walk(self.profiles, self.members)
        errors = [
            np.ptp([p.z[k] for p, k in items])
            for items in self.members.values()
            if len(items) > 1 and any(p.motor for p, k in items)
        ]
        if max(errors, default=0.0) > 0.001:
            raise ValueError(f"Road grading split a shared node by {max(errors):.3f} m")
        self.stats["motor_m"] = round(self.stats["motor_m"])
        self.stats["walk_m"] = round(self.stats["walk_m"])
        self.stats["tunnel_m"] = round(self.stats["tunnel_m"])
        self.stats["motor_ways"] = len({p.way["id"] for p in self.profiles if p.motor})
        self.stats["bridge_models"] = len(
            {
                p.way["deck_model"]
                for p in self.profiles
                if p.motor and "deck_model" in p.way
            }
        )

    def fair_grades(self, held=None, scale=1.0):
        """Limit abrupt DEM grades along the connected graph, holding authored decks fixed.

        The two shortest-path distance envelopes bound a grade-limited fit to the
        sampled roadbed. Their midpoint balances cut and fill. Node identity, not
        plan distance, determines which grades influence one another.
        """
        from scipy.sparse import coo_matrix, csr_matrix, vstack
        from scipy.sparse.csgraph import dijkstra

        if not self.profiles:
            return
        offset = np.cumsum([0] + [len(p.z) for p in self.profiles])
        ids = {p: np.arange(a, b) for p, a, b in zip(self.profiles, offset, offset[1:])}
        for items in self.members.values():
            if len(items) > 1:
                owner, k = items[0]
                vertex = ids[owner][k]
                for p, j in items[1:]:
                    ids[p][j] = vertex
        vertices, inverse = np.unique(
            np.concatenate(list(ids.values())), return_inverse=True
        )
        z = np.concatenate([p.z for p in self.profiles])[vertices]
        locked = np.zeros(len(z), bool)
        edges, costs = [], []
        for p, a, b in zip(self.profiles, offset, offset[1:]):
            ix = inverse[a:b]
            locked[ix[p.built]] = True
            if p.deck_grades:
                locked[ix[list(p.deck_grades)]] = True
            if held and p in held:
                locked[ix[list(held[p])]] = True
            slope = grade_limit(p) * scale
            edges.append(np.stack([ix[:-1], ix[1:]]))
            costs.append(np.maximum(0.0001, slope * np.diff(p.along)))
        a, b = np.hstack(edges)
        costs = np.concatenate(costs)
        size = len(z)
        segments = coo_matrix(
            (np.tile(costs, 2), (np.r_[a, b], np.r_[b, a])), shape=(size, size + 1)
        ).tocsr()

        def envelope(values, seeds):
            origin = values[seeds].min() - 1.0
            row = csr_matrix(
                (values[seeds] - origin, (np.zeros(len(seeds), int), seeds)),
                shape=(1, size + 1),
            )
            return (
                origin
                + dijkstra(vstack([segments, row], format="csr"), indices=size)[:size]
            )

        all_ix = np.arange(size)
        result = (envelope(z, all_ix) - envelope(-z, all_ix)) / 2.0
        fixed = np.flatnonzero(locked)
        if len(fixed):
            low, high = -envelope(-z, fixed), envelope(z, fixed)
            result = np.clip(result, np.minimum(low, high), np.maximum(low, high))
            result[fixed] = z[fixed]
        for p, a, b in zip(self.profiles, offset, offset[1:]):
            p.z = result[inverse[a:b]]

    def separate_levels(self):
        """Enforce clearance at mapped grade crossings after seating the bridgeheads.

        Corrections taper along each approach and propagate through its real nodes.
        The authored bridge surfaces are fixed constraints. An underpassing surface
        road receives a terrain cutting when its corrected grade is below the DEM.
        """
        roads = [p for p in self.profiles if p.motor]
        shapes = [LineString(p.xy) for p in roads]
        refs = [{n for n, k in p.refs if n is not None} for p in roads]
        tree = STRtree(shapes)

        def rank(p):
            level = p.way["layer"]
            if p.way["tunnel"]:
                return min(-1, level)
            return max(1, level) if p.way["bridge"] else level

        crossings = []
        for i, p in enumerate(roads):
            for j in tree.query(shapes[i], predicate="crosses"):
                q = roads[j]
                if rank(p) <= rank(q):
                    continue
                intersection = shapes[i].intersection(shapes[j])
                for pt in getattr(intersection, "geoms", (intersection,)):
                    if pt.geom_type != "Point":
                        continue
                    s, t = shapes[i].project(pt), shapes[j].project(pt)
                    if min(s, t, p.along[-1] - s, q.along[-1] - t) < 2.0:
                        continue
                    if any(
                        pt.distance(Point(self.coords[n])) < 20.0
                        for n in refs[i] & refs[j]
                    ):
                        continue
                    crossings.append((p, s, q, t))

        self.fit_crossing_grades(crossings)
        gaps = [
            np.interp(s, p.along, p.z) - np.interp(t, q.along, q.z)
            for p, s, q, t in crossings
        ]
        self.stats["graded_crossings"] = len(gaps)
        self.stats["min_crossing_deck_gap_m"] = round(float(min(gaps, default=0.0)), 3)
        if gaps and min(gaps) < 4.65:
            raise ValueError(f"Unresolved grade separation: {min(gaps):.2f} m")

    def pedestrian_seams(self):
        """Match the transverse walking line to the road surface and the back of the kerb.

        A shared centre node alone leaves both ends of a zebra crossing on the
        raw hillside. Bind nearby walk samples to the interpolated carriageway,
        including each separate carriageway of a divided street.
        """
        seams = []
        crossed = defaultdict(list)
        for n, tag in self.controls.items():
            if tag.get("highway") != "crossing":
                continue
            items = self.members.get(n, ())
            roads = [
                (p, k)
                for p, k in items
                if p.motor
                and not p.built[k]
                and not p.way["tunnel"]
                and not p.way["bridge"]
            ]
            walks = [
                (w, j)
                for w, j in items
                if w.way["class"] in {"footway", "path", "cycleway", "pedestrian"}
                and not w.way["tunnel"]
                and not w.way["bridge"]
                and w.way["tags"].get("footway") != "sidewalk"
            ]
            for road, k in roads:
                tangent = np.array([-road.right[k, 1], road.right[k, 0]])
                for walk, j in walks:
                    if road.way["oneway"] and road.way["zh"]:
                        crossed[walk].append((j, road, k))
                    radius = road.width * 0.5 + 4.1
                    for i in np.flatnonzero(
                        abs(walk.along - walk.along[j]) <= 2.5 * radius
                    ):
                        delta = walk.xy[i] - road.xy[k]
                        offset = abs(delta @ road.right[k])
                        along = delta @ tangent
                        if (
                            i == j
                            or not 0.1 < offset <= radius
                            or abs(along) > offset * 1.7
                        ):
                            continue
                        station = road.along[k] + along
                        if not 0 <= station <= road.along[-1]:
                            continue
                        lift = 0.17 * np.clip(
                            (offset - road.width / 2) / 2.55, 0.0, 1.0
                        )
                        seams.append((walk, i, road, station, lift))
        # A continuous mapped crosswalk also identifies paired carriageways.
        # Fit their approaches together so they do not buckle towards a single
        # shared point. Stop at a divergence, different level or distinct street.
        pairs = set()
        for walk, members in crossed.items():
            for (j, a, k), (next_j, b, m) in itertools.combinations(members, 2):
                if (
                    a is b
                    or a.way["zh"] != b.way["zh"]
                    or a.way["layer"] != b.way["layer"]
                ):
                    continue
                if (
                    abs(walk.along[j] - walk.along[next_j]) > 29
                    or a.right[k] @ b.right[m] > -0.91
                ):
                    continue
                line = LineString(b.xy)
                for direction in (-1, 1):
                    last = None
                    for i in range(k, len(a.xy) if direction == 1 else -1, direction):
                        distance = abs(a.along[i] - a.along[k])
                        if distance > 100 or a.built[i]:
                            break
                        if last is not None and abs(a.along[i] - last) < 5.5:
                            continue
                        pt = Point(a.xy[i])
                        station = line.project(pt)
                        n = np.searchsorted(b.along, station).clip(1, len(b.xy) - 1)
                        if (
                            line.distance(pt) > (a.width + b.width) / 2 + 3.8
                            or min(station, b.along[-1] - station) < 0.25
                            or a.right[i] @ b.right[n] > -0.90
                            or b.built[n]
                            or abs(b.along[m] - station) > distance * 1.25 + 8
                        ):
                            break
                        last = a.along[i]
                        pairs.add((a, i, b, station, 0.0))
        # Preserve traversal order for a deterministic sparse fit.
        seams.extend(
            sorted(
                pairs,
                key=lambda x: (
                    x[0].way["id"],
                    x[0].along[0],
                    x[1],
                    x[2].way["id"],
                    x[3],
                ),
            )
        )
        self.stats["divided_road_seams"] = len(pairs)
        return seams

    def fit_crossing_grades(self, crossings):
        """Fit junction, crossing and bridge control points as one sparse problem.

        Grade bounds follow distances along the road. At a flyover constrain the
        two interpolated deck elevations at the actual XY crossing. Solving these
        together prevents both a false intersection and a steep step beside it.
        """
        from scipy.optimize import linprog
        from scipy.sparse import coo_matrix

        seams = self.pedestrian_seams()
        if not crossings and not seams and not any(p.ceilings for p in self.profiles):
            return
        controls = defaultdict(set)
        for walk, i, road, station, lift in seams:
            controls[walk].add(i)
            j = np.searchsorted(road.along, station).clip(1, len(road.xy) - 1)
            controls[road].update((j-1, j))
        for p, s, q, t in crossings:
            for path, station in ((p, s), (q, t)):
                i = int(np.searchsorted(path.along, station).clip(1, len(path.xy) - 1))
                controls[path].update((i - 1, i))
        keys, vertices, initial, locks, weights = {}, {}, [], {}, []
        ceilings = {}
        lengths = []
        for p in self.profiles:
            if (
                not p.motor
                and not p.built.any()
                and not p.ceilings
                and not p.deck_grades
                and not any(
                    len(self.members[n]) > 1 for n, k in p.refs if n is not None
                )
            ):
                continue
            shared = {
                k: n for n, k in p.refs if n is not None and len(self.members[n]) > 1
            }
            selected = sorted(
                {0, len(p.xy) - 1}
                | controls[p]
                | p.ceilings.keys()
                | p.deck_grades.keys()
                | shared.keys()
                | set(np.flatnonzero(p.built))
            )
            rows = []
            for k in selected:
                key = shared.get(k, (p, k))
                if key not in keys:
                    keys[key] = len(initial)
                    initial.append(p.z[k])
                    weights.append(0.3)
                i = keys[key]
                vertices[p, k] = i
                if k in p.ceilings:
                    ceilings[i] = min(ceilings.get(i, np.inf), p.ceilings[k])
                if p.built[k] or k in p.deck_grades:
                    locks[i] = p.z[k]
                importance = (
                    0.35
                    if p.way["tunnel"]
                    else 0.60
                    if p.way["bridge"]
                    else 1.5
                    if p.motor
                    else 0.5
                )
                weights[i] = max(weights[i], importance)
                rows.append(i)
            for a, b, i, j in zip(selected, selected[1:], rows, rows[1:]):
                if i != j:
                    lengths.append((i, j, grade_limit(p) * (p.along[b] - p.along[a])))
        n = len(initial)
        # Rows are sparse. Each auxiliary variable bounds the absolute change
        # from the DEM-based grade at one control point.
        row, col, val, rhs = [], [], [], []

        def add(indices, coefficients, value):
            row.extend([len(rhs)] * len(indices))
            col.extend(indices)
            val.extend(coefficients)
            rhs.append(value)

        for i, j, h in lengths:
            if i in locks and j in locks:
                continue
            add((i, j), (1.0, -1.0), h)
            add((j, i), (1.0, -1.0), h)
        grade_rows = len(rhs)
        for p, s, q, t in crossings:
            indices, coef = [], []
            for path, station, sign in ((p, s, -1.0), (q, t, 1.0)):
                i = int(np.searchsorted(path.along, station).clip(1, len(path.xy) - 1))
                f = (station - path.along[i - 1]) / max(
                    path.along[i] - path.along[i - 1], 1e-8
                )
                indices.extend((vertices[path, i - 1], vertices[path, i]))
                coef.extend((sign * (1 - f), sign * f))
            add(indices, coef, -4.9)
        for m, (walk, i, road, station, lift) in enumerate(seams):
            j = np.searchsorted(road.along, station).clip(1, len(road.xy) - 1)
            f = (station - road.along[j - 1]) / (road.along[j] - road.along[j - 1])
            # A curb shared with a fixed elevated deck can conflict with an
            # adjacent mapped surface. Clearance and authored levels take priority.
            ids = (
                vertices[walk, i],
                vertices[road, j - 1],
                vertices[road, j],
                2 * n + m,
            )
            add(ids, (1, f - 1, -f, -1), lift + 0.035)
            add(ids, (-1, 1 - f, f, -1), -lift + 0.035)
        self.stats["pedestrian_seam_samples"] = len(seams)
        for i, z in enumerate(initial):
            add((i, i + n), (1.0, -1.0), z)
            add((i, i + n), (-1.0, -1.0), -z)
        matrix = coo_matrix((val, (row, col)), shape=(len(rhs), 2 * n + len(seams))).tocsr()
        bounds = [
            (locks[i], locks[i]) if i in locks else (None, ceilings.get(i))
            for i in range(n)
        ] + [(0, None)] * (n + len(seams))
        objective = np.r_[np.zeros(n), weights, np.full(len(seams), 36.0)]
        for scale in (1.0, 1.18, 1.4, 1.65):
            b = np.array(rhs)
            b[:grade_rows] *= scale
            fit = linprog(objective, A_ub=matrix, b_ub=b, bounds=bounds, method="highs")
            if fit.success:
                break
        if not fit.success:
            raise ValueError(
                f"Could not reconcile street grades and crossing levels: {fit.message}"
            )
        held = defaultdict(set)
        for (p, k), i in vertices.items():
            p.z[k] = fit.x[i]
            held[p].add(k)
        self.fair_grades(held, scale)
        self.stats["grade_scale"] = scale

    def join(self):
        for n, items in self.members.items():
            if len(items) < 2 or not any(p.motor for p, k in items):
                continue
            # Reconcile pedestrian-only joins too in the pass below; where a
            # carriageway exists, walking surfaces meet its elevation.
            pinned = [(p, k) for p, k in items if p.built[k]]
            surface = [(p, k) for p, k in items if p.motor and not p.way["tunnel"]]
            near_deck = [
                (p, k)
                for p, k in items
                if p.motor
                and p.way.get("deck_model")
                and p.built.any()
                and np.min(abs(p.along[p.built] - p.along[k])) < 12.0
            ]
            valid = (
                pinned or near_deck or surface or [(p, k) for p, k in items if p.motor]
            )
            owner, v = max(valid, key=lambda x: x[0].z[x[1]])
            target = np.r_[owner.xy[v], owner.z[v]]
            for p, k in items:
                p.anchors[k] = target - np.r_[p.xy[k], p.z[k]]
        for n, items in self.members.items():
            if len(items) > 1 and not any(p.motor for p, k in items):
                owner, k = max(
                    items,
                    key=lambda x: (
                        x[0].built[x[1]],
                        not x[0].way["tunnel"],
                        x[0].z[x[1]],
                    ),
                )
                target = np.r_[owner.xy[k], owner.z[k]]
                for p, j in items:
                    p.anchors[j] = target - np.r_[p.xy[j], p.z[j]]
        for p in self.profiles:
            # Seat points inside a hand-built span stay on that actual deck.
            if p.anchors:
                for k in np.flatnonzero(p.built):
                    p.anchors.setdefault(k, np.zeros(3))
                p.smooth_to(
                    p.anchors, 48.0 if p.way["tunnel"] or p.way["bridge"] else 32.0
                )
                p.right = frame(p.xy)
            p.along = stations(p.xy)
        errors = []
        self.crossings = []
        for n, items in self.members.items():
            motors = [(p, k) for p, k in items if p.motor]
            if not motors:
                continue
            p, k = motors[0]
            if len(items) > 1:
                xyz = np.array([np.r_[q.xy[j], q.z[j]] for q, j in items])
                errors.append(np.max(np.linalg.norm(xyz - xyz[0], axis=1)))
            degree = self.branch_degree[n]
            if len(motors) > 1 or degree > 2:
                self.junctions[n] = motors
                if degree >= 3:
                    radius = min(12.0, max(q.width for q, j in motors) * 0.55 + 0.8)
                    for q, j in motors:
                        s = q.along[j]
                        q.openings.append((s - radius, s + radius))
            elif (
                degree == 1
                and self.bounds.boundary.distance(Point(self.coords[n])) > 0.05
            ):
                self.terminals.append((n, p, k))
            if any(not q.way["tunnel"] for q, j in motors):
                for q, j in motors:
                    if q.way["tunnel"] and j in (0, len(q.xy) - 1):
                        self.portals.append((n, q, j))
            elif (
                degree == 1
                and p.way["tunnel"]
                and self.controls.get(n, {}).get("amenity") == "parking_entrance"
            ):
                self.portals.append((n, p, k))
            tag = self.controls.get(n, {})
            if tag.get("highway") == "crossing" or tag.get("crossing") in {
                "marked",
                "traffic_signals",
                "zebra",
            }:
                self.crossings.append(
                    {
                        "id": n,
                        "kind": "crossing",
                        "xy": list(self.coords[n]),
                        "ways": sorted({q.way["id"] for q, j in motors}),
                        "signal": tag.get("crossing") == "traffic_signals",
                    }
                )
        self.stats.update(
            shared_nodes=len(errors),
            junctions=len(self.junctions),
            intersections=sum(self.branch_degree[n] >= 3 for n in self.junctions),
            portals=len(self.portals),
            terminals=len(self.terminals),
            boundary_exits=sum(
                n is None and p.motor
                for p in self.profiles
                for n, k in p.refs
                if k in (0, len(p.xy) - 1)
            ),
        )
        self.stats["max_join_gap_m"] = round(max(errors, default=0.0), 6)
        if self.stats["max_join_gap_m"] > 0.001:
            raise ValueError(
                f"Disconnected road node: {self.stats['max_join_gap_m']} m"
            )
