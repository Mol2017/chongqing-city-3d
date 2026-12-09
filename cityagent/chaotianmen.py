"""Chaotianmen's stepped quay, fitted to the mapped peninsula and four floating pier ways.

The upper and lower walks, flood steps and pontoon fittings are schematic. Coordinates
and water level are shared with the city. All heights in this module are absolute metres.
"""

from collections import defaultdict

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely import contains_xy
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from . import harbour, sdk
from .ships import SHIPS


SERVICE_LANE = 59146682
PIERS = {1314117604: 32, 1499726170: 40, 1229697135: 54, 1499726167: 60}
STONE = "#ab9e87"
COPING = "#cabfaa"
TREAD = "#b7ac96"
WET_STONE = "#8c806a"
STEEL = "#505d5b"
TIMBER = "#917858"
LAMP = "#f4cc8a"


def strip(a, b):
    """Surface between equally sampled 3D lines, preserving corners and landings."""
    n = len(a)
    i = np.arange(n - 1)
    faces = np.vstack([np.column_stack((i, i + 1, n + i)), np.column_stack((i + 1, n + i + 1, n + i))])
    return sdk.mesh_from(np.vstack((a, b)), faces)


def xyz(xy, z):
    return np.column_stack((xy, np.broadcast_to(z, len(xy))))


def shore_samples(g, district):
    wet = unary_union([Polygon(p["outer"], p["inners"]) for p in district["water"]])
    land = box(g.gx[0], g.gy[0], g.gx[-1], g.gy[-1]).difference(wet)
    ring = next(p.exterior for p in land.geoms if p.contains(Point(500, 940)))
    start, end = [ring.project(Point(xy)) for xy in ((180, 787), (653, 620))]
    delta = (end - start + ring.length / 2) % ring.length - ring.length / 2
    distances = np.linspace(0, abs(delta), round(abs(delta) / 2.5) + 1)
    xy = np.array([ring.interpolate((start + np.sign(delta) * s) % ring.length).coords[0] for s in distances])
    # Round small shoreline kinks to keep the parallel inland paths in order.
    xy = gaussian_filter1d(xy, 5, axis=0, mode="nearest")
    tangents = np.gradient(xy, axis=0)
    tangents /= np.linalg.norm(tangents, axis=1, keepdims=True)
    return xy, np.column_stack((tangents[:, 1], -tangents[:, 0])), distances


def upper_walk(g, shore, inland):
    land = shore + 34 * inland
    return np.clip(gaussian_filter1d(g.z(*land.T), 8) + 0.7, 179.0, 182.5)


def grade_bank(g, shore, inland, stations, upper):
    """Cut the coarse elevation cells under the new stonework; blend to the existing city."""
    X, Y = np.meshgrid(g.gx, g.gy)
    mask = (
        (X > shore[:, 0].min() - 80)
        & (X < shore[:, 0].max() + 80)
        & (Y > shore[:, 1].min() - 80)
        & (Y < shore[:, 1].max() + 80)
    )
    cells = np.column_stack((X[mask], Y[mask]))
    dist, idx = cKDTree(shore).query(cells)
    dx = np.sum((cells - shore[idx]) * inland[idx], axis=1)
    # Leave clearance for interpolation between the 20 m terrain samples.
    target = np.interp(dx, [-25, -4, 6, 29, 37, 58], [-7, -4, -1, 12, 15, 24]) + g.level
    target += np.clip(dx / 29, 0, 1) * (upper[idx] - 180)
    blend = np.clip((67 - dist) / 15, 0, 1) * np.clip(
        np.minimum(stations[idx], stations[-1] - stations[idx]) / 30, 0, 1
    )
    original = g.Z[mask]
    g.Z[mask] = original + blend * (np.minimum(original, target) - original)


def pier_frame(way, shore_point, inward):
    pts = np.asarray(way["pts"], float)
    if np.linalg.norm(pts[-1] - shore_point) < np.linalg.norm(pts[0] - shore_point):
        pts = pts[::-1]
    berth = {1499726170: "ship_palace_b", 1499726167: "ship_liner_a"}.get(way["id"])
    if berth:
        heading = np.array(SHIPS[berth][-1])
        cross = np.array([heading[1], -heading[0]]) / np.linalg.norm(heading)
        inward = cross * np.sign(np.dot(cross, inward))
    axis = np.array([-inward[1], inward[0]])
    centre = pts[-1] - 3.65 * inward
    return pts, centre, inward, axis


def make_pier(groups, way, shore, normal, idx, water, river_lamps=None):
    """Connect a waterside gate to its parallel floating pontoon."""
    length = way.get("length") or PIERS[way["id"]]
    pts, centre, inward, axis = pier_frame(way, shore[idx], normal[idx])
    land = shore[idx] + 6.8 * normal[idx]
    line = LineString(np.vstack([land, pts]))
    along = np.linspace(0, line.length, max(3, round(line.length / 4.5)) + 1)
    xy = np.array([line.interpolate(s).coords[0] for s in along])
    z = water + 1.55 + 3.35 * np.maximum(0, 1 - along / min(38, line.length))
    tangent = np.gradient(xy, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    side = np.column_stack((-tangent[:, 1], tangent[:, 0]))
    edges = [xyz(xy + sign * 1.65 * side, z) for sign in (-1, 1)]
    groups[("#958c78", 0)].append(strip(*edges))
    for edge in edges:
        top = edge + (0, 0, 1.16)
        groups[(STEEL, 0)].append(strip(edge, edge - (0, 0, 0.43)))
        for i in range(len(edge) - 1):
            groups[(COPING, 0)].append(sdk.beam(top[i], top[i + 1], 0.14))
            groups[(STEEL, 0)].append(sdk.beam(edge[i], top[i], 0.11))
            groups[(STEEL, 0)].append(sdk.beam(edge[i], top[i + 1], 0.10))
    # Berths run parallel to the local bank. Meet the gangway on the shore side.
    angle = np.degrees(np.arctan2(axis[1], axis[0]))

    def part(color, size, u, v, h, glow=0):
        c = centre + axis * u + inward * v
        groups[(color, glow)].append(sdk.translate(sdk.rotate_z(sdk.box(*size), angle), *c, water + h))

    part("#44595a", (length, 7.5, 1.75), 0, 0, 0.55)
    part(TREAD, (length + 0.3, 7.7, 0.18), 0, 0, 1.47)
    for v in (-3.77, 3.77):
        part("#ad5947", (length, 0.14, 0.35), 0, v, 0.76)
        for u in np.arange(-length / 2 + 2, length / 2, 5):
            part("#444b4c", (0.52, 0.30, 0.78), u, v, 0.66)
    for u in np.linspace(-length * 0.28, length * 0.28, 5):
        for v in (-2.55, 2.55):
            part(STEEL, (0.18, 0.18, 2.8), u, v, 2.95)
        part(LAMP, (1.25, 0.22, 0.12), u, 0, 4.19, 0.8)
        if river_lamps is not None:
            river_lamps.append((*(centre+axis*u), water+4.19, "dock"))
    # A shallow two-pitch canopy and narrow fascia over the waiting deck.
    for v in (-1.6, 1.6):
        a, b = centre + inward * (v - np.sign(v) * 1.6), centre + inward * (2 * v)

        def roof_edge(pos, ht):
            return xyz(np.array([pos - axis * length * 0.32, pos + axis * length * 0.32]), water + ht)

        groups[("#68827c", 0)].append(strip(roof_edge(a, 4.95), roof_edge(b, 4.41)))
        part(COPING, (length * 0.64, 0.17, 0.23), 0, v * 2, 4.32)
    for u in (-length * 0.43, length * 0.43):
        part(LAMP, (0.18, 0.18, 1.46), u, 3.25, 2.28)
        part(LAMP, (0.32, 0.32, 0.26), u, 3.25, 3.10, 0.8)
        for v in (-2.9, 2.9):
            part(STEEL, (0.50, 0.45, 0.52), u, v, 1.81)


def access_lane(groups, way, occupied, height_at, road_access):
    """Surface the exposed parts of the mapped port service lane at the finished bank grade."""
    visible = LineString(way["pts"]).difference(occupied.buffer(1.9))
    for line in getattr(visible, "geoms", [visible]):
        if line.length < 4:
            continue
        xy = np.array(
            [line.interpolate(t).coords[0] for t in np.linspace(0, line.length, int(line.length / 2) + 2)]
        )
        tangent = np.gradient(xy, axis=0)
        side = np.column_stack((-tangent[:, 1], tangent[:, 0])) / np.linalg.norm(tangent, axis=1, keepdims=True)
        left, right = xy - 1.85 * side, xy + 1.85 * side
        level = np.maximum.reduce([height_at(p) for p in (left, xy, right)]) + 0.18
        if road_access is not None:
            road_access.append((LineString(xy),level))
        groups[("#877f70", 0)].append(strip(xyz(left, level), xyz(right, level)))
        for sign, edge in ((-1, left), (1, right)):
            curb = xyz(edge, level + 0.10)
            groups[(STONE, 0)].append(strip(curb, xyz(edge + sign * 0.24 * side, level + 0.10)))
            groups[(STONE, 0)].append(strip(curb, xyz(edge, height_at(edge) - 0.2)))


def build(g, district, plaza, river_lamps=None, road_access=None, port=None):
    shore, normal, stations = shore_samples(g, district)
    upper = upper_walk(g, shore, normal)
    grade_bank(g, shore, normal, stations, upper)
    # The raster includes the old embankment surface. Reserve headroom for roads
    # beneath the plaza slab, particularly the city-side approach from Chaoqian Road.
    origin = plaza["site"]["origin"]
    X, Y = np.meshgrid(g.gx, g.gy)
    zones = {z["name"]: Polygon(np.array(z["polygon"]["outer"]) + origin) for z in plaza["massing"]}
    for zone in plaza["massing"]:
        mask = contains_xy(zones[zone["name"]].buffer(6), X, Y)
        ceiling = plaza["site"]["ground_z"] + zone["top"] - 2.3
        g.Z[mask] = np.minimum(g.Z[mask], ceiling)
    groups = defaultdict(list)

    def at(offset, elevation, sel=slice(None)):
        return xyz(
            (shore + normal * np.asarray(offset)[..., None])[sel], np.broadcast_to(elevation, len(shore))[sel]
        )

    def surface(o1, z1, o2, z2, color, sel=slice(None), glow=0):
        groups[(color, glow)].append(strip(at(o1, z1, sel), at(o2, z2, sel)))

    water = g.level
    low = water + 4.9
    # Lower apron at the landing gates, toe below water for a continuous wet edge.
    # A continuous stepped toe crosses the water plane. Each course has a
    # level tread and vertical riser, with stone headers oriented along the
    # bank. A single inclined face used to read as triangular facets from above.
    lit_surfaces = []
    flood_toe = np.linspace(-8.6, 1.8, 12)
    heights = np.linspace(water - 1.90, low - 0.06, len(flood_toe))
    face_stones = ("#817967", "#8b816e", "#958977", "#9e907a")
    for k, (x, xx) in enumerate(zip(flood_toe[:-1], flood_toe[1:])):
        z, top = heights[k : k + 2]
        surface(x, z, x, top, face_stones[min(3, k // 3)])
        surface(x, top, xx, top, ("#9b9079", "#a79c85")[k % 2])
        if k in (3, 6, 9):
            surface(x - 0.035, top - 0.15, x - 0.035, top - 0.065, "#afa58d")
        for j in range(1 + (k % 3), len(shore) - 1, 4):
            a = np.r_[shore[j] + normal[j] * x, top + 0.018]
            c = np.r_[shore[j] + normal[j] * xx, top + 0.019]
            groups[("#847d6d", 0)].append(sdk.beam(a, c, 0.052, 0.032))
    surface(1.8, heights[-1], 1.8, low, COPING)
    surface(2.15, low + 0.036, 2.40, low + 0.036, COPING)
    # Concealed lights face the lower promenade. Bake pools into the same
    # pavement the fixtures light, rather than brightening the whole bank.
    lamp_ids = np.arange(7, len(shore) - 2, 11)
    distance = np.min(abs(stations[:, None] - stations[lamp_ids]), axis=1)
    for x, xx in ((1.8, 3.0), (3.0, 5.9), (5.9, 8.0)):
        spill = np.r_[
            0.06 + 0.32 * np.exp(-((distance / 6.5) ** 2) - ((x - 4.1) / 4.7) ** 2),
            0.06 + 0.32 * np.exp(-((distance / 6.5) ** 2) - ((xx - 4.1) / 4.7) ** 2),
        ]
        lit_surfaces.append((strip(at(x, low), at(xx, low)), sdk.hex_color("#b6aa93"), spill))
    for j in lamp_ids:
        a, b = at(2.68, low + 0.06)[j : j + 2]
        groups[(STEEL, 0)].append(sdk.beam(a, b, 0.24, 0.12))
        groups[(LAMP, 0.79)].append(sdk.beam(a + [0, 0, 0.07], b + [0, 0, 0.07], 0.12, 0.035))
        if river_lamps is not None:
            point = shore[j] + normal[j] * 2.7
            river_lamps.append((*point, low + 0.22, "low"))
    for j in range(3, len(shore) - 1, 8):
        axis = [-normal[j, 1], normal[j, 0]]
        post = shore[j] + normal[j] * 3.2
        for x in (-0.38, 0.38):
            pt = post + np.array(axis) * x
            groups[(STEEL, 0)].append(sdk.cylinder(0.17, 0.42, 10, (*pt, low)))
            groups[(STEEL, 0)].append(sdk.cylinder(0.24, 0.09, 10, (*pt, low + 0.38)))
    lamp_distance = np.min(abs(stations[:, None] - stations[::12]), axis=1)
    offsets = (29.5, 32.0, 34.3, 35.5)
    for left, right in zip(offsets[:-1], offsets[1:]):
        positions = strip(at(left, upper), at(right, upper))
        level = np.concatenate(
            [
                0.025 + 0.40 * np.exp(-((lamp_distance / 8.0) ** 2) - ((x - 34.3) / 5.5) ** 2)
                for x in (left, right)
            ]
        )
        lit_surfaces.append((positions, sdk.hex_color("#beb39e"), level))
    surface(29.7, upper + 0.035, 30.1, upper + 0.035, COPING)
    # Grade the inner edge into the hillside instead of leaving a suspended ribbon.
    # Tight curvature at the prow limits the depth of the planted slope.
    angle_change = np.linalg.norm(np.gradient(normal, axis=0), axis=1)
    local_radius = np.linalg.norm(np.gradient(shore, axis=0), axis=1) / np.maximum(angle_change, 1e-6)
    width = np.clip(0.82 * local_radius - 3, 37.5, 51)
    back = shore + normal * width[:, None]
    back_z = np.maximum(g.z(*back.T) + 0.1, upper - 1.8)
    surface(35.5, upper, width, back_z, "#859074")
    surface(width, back_z, width + 3, g.z(*(shore + (width + 3)[:, None] * normal).T) - 0.4, "#899075")

    tree = cKDTree(shore)
    occupied = unary_union([*zones.values(), zones["fill2"].buffer(24)])

    def finished_grade(xy):
        distances, idx = tree.query(xy)
        offsets = np.sum((xy - shore[idx]) * normal[idx], axis=1)
        shoulder = np.clip((offsets - 35.5) / (width[idx] - 35.5), 0, 1)
        on_berm = upper[idx] + shoulder * (back_z[idx] - upper[idx])
        toe_z = g.z(*(shore[idx] + (width[idx] + 3)[:, None] * normal[idx]).T) - 0.4
        on_berm += np.clip((offsets - width[idx]) / 3, 0, 1) * (toe_z - back_z[idx])
        on_berm = np.where((offsets >= 29.5) & (distances <= width[idx] + 3), on_berm, -np.inf)
        # Sample the same two triangles per grid cell as terrain_mesh. Bilinear
        # interpolation alone can sink a narrow road into a steep diagonal.
        xx = (xy[:, 0] - g.gx[0]) / (g.gx[1] - g.gx[0])
        yy = (xy[:, 1] - g.gy[0]) / (g.gy[1] - g.gy[0])
        c, r = xx.astype(int), yy.astype(int)
        u, v = xx - c, yy - r
        a, b, h, d = g.Z[r, c], g.Z[r, c + 1], g.Z[r + 1, c + 1], g.Z[r + 1, c]
        ground = np.where(u >= v, (1 - u) * a + (u - v) * b + v * h, (1 - v) * a + u * h + (v - u) * d)
        return np.maximum(ground, on_berm)

    lane = next(w for w in district["ways"] if w["id"] == SERVICE_LANE)
    access_lane(groups, lane, occupied, finished_grade,road_access)
    planted_area = occupied.buffer(3).union(LineString(lane["pts"]).buffer(4.4))
    gates = []
    new_pier, boats = port if port is not None else harbour.plan(shore, normal, stations, district, water)
    for way in [*district["ways"],new_pier]:
        if way["id"] in PIERS or way is new_pier:
            ends = np.array(way["pts"])[[0, -1]]
            distances, indices = tree.query(ends)
            idx = indices[np.argmin(distances)]
            gates.append(stations[idx])
            make_pier(groups, way, shore, normal, idx, water, river_lamps)
    harbour.connect(groups, boats, water, river_lamps)
    prow = stations[tree.query([526, 1120])[1]]
    # Meet the actual outer stair of the mapped plaza with a level belvedere.
    # Its tread-to-riser ratio is 2:1. Extend slightly beneath a tread to seal the joint.
    nose = next(z for z in plaza["massing"] if z["name"] == "fill2")
    world_outline = np.array(nose["polygon"]["outer"]) + plaza["site"]["origin"]
    prow_line = Polygon(world_outline).exterior
    nose_z = plaza["site"]["ground_z"] + nose["top"]
    sel = np.where(abs(stations - prow) < 27)[0]
    outer = at(35.5, upper)[sel]
    inner = []
    for point in outer:
        foot = np.array(prow_line.interpolate(prow_line.project(Point(point[:2]))).coords[0])
        direction = point[:2] - foot
        reach = min(np.linalg.norm(direction) - 0.2, max(1.0, (nose_z - point[2]) * 2 - 0.6))
        inner.append([*(foot + direction / np.linalg.norm(direction) * reach), point[2]])
    inner = np.asarray(inner)
    groups[(COPING, 0)].append(strip(outer, inner))
    for end in (0, -1):
        edge = np.array([outer[end], inner[end]])
        groups[(STONE, 0)].append(strip(edge, edge - (0, 0, 3)))
    for j in range(0, len(outer) - 1, 4):
        groups[("#988e79", 0)].append(sdk.beam(outer[j] + (0, 0, 0.04), inner[j] + (0, 0, 0.04), 0.12))

    flights = gates + [prow, 110, stations[-1] - 78]
    stair = np.min(np.abs(stations[:-1, None] - np.array(flights)), axis=1) < 12
    div = np.r_[0, np.nonzero(np.diff(stair))[0] + 1, len(stair)]
    for a, b in zip(div, div[1:]):
        sel = slice(a, b + 1)
        # Frequent fine treads at entrances. Elsewhere three broad flood terraces
        # let the seating and exposed retaining faces read distinctly from the river.
        count = 62 if stair[a] else 4
        for k in range(count):
            t, u = k / count, (k + 1) / count
            x, xx = 8 + 21.5 * t, 8 + 21.5 * u
            h, hh = low + t * (upper - low), low + u * (upper - low)
            fixtures = np.arange(a + 1, b - 2, 8) if not stair[a] and k in (1, 3) else []
            if len(fixtures):
                # The recessed lights sit two and a half metres apart along a short
                # slot. Their light spreads over the vertical stone beneath the slot.
                distance = np.min(abs(stations[sel, None] - stations[fixtures + 1]), axis=1)
                reach = np.maximum(0, distance - 2.5)
                spill = np.r_[.10 * np.exp(-(reach / 5.6)**2), .31 * np.exp(-(reach / 3.4)**2)]
                lit_surfaces.append((strip(at(x, h, sel), at(x, hh, sel)), sdk.hex_color("#938674"), spill))
            else:
                surface(x, h, x, hh, STONE if stair[a] else "#938674", sel)
            surface(x, hh, xx, hh, TREAD if stair[a] else "#b4a78e", sel)
            if not stair[a]:
                surface(x, hh - 0.30, x, hh - 0.06, COPING, sel)
                # Narrow hand-set stone courses break up the tall faces.
                for i in fixtures:
                    light_sel = slice(i, i + 3)
                    if river_lamps is not None:
                        mid = i+1
                        p = shore[mid]+normal[mid]*(x-.09)
                        river_lamps.append((*p, hh[mid]-.40, "low"))
                    surface(x - 0.09, hh - 0.49, x - 0.09, hh - 0.32, "#dfb27c", light_sel, 0.8)
                for fraction in (0.25, 0.5, 0.75):
                    base = h + (hh - h) * fraction
                    surface(x - 0.04, base, x - 0.04, base + 0.065, "#756e61", sel)
        if not stair[a]:
            # At intervals leave planted pockets on the upper shelf. The lower stone
            # courses stay bare at the scene waterline.
            for i in range(a + 3, b - 2, 4):
                if int(stations[i] // 49) % 3 == 1:
                    continue
                base = low + 0.75 * (upper[i] - low)
                for j, (lateral, size) in enumerate(((20.1, 1.1), (21.7, 0.78))):
                    pos = shore[i] + lateral * normal[i]
                    shrub = sdk.scale(sdk.sphere(1, subdivisions=1), size * 1.9, size, 0.62 * size)
                    groups[(("#697748", "#788254")[(i + j) % 2], 0)].append(sdk.translate(shrub, *pos, base + 0.37))

    # Close the exposed triangular cheeks between broad shelves and fine steps.
    for idx in div[1:-1]:
        for k in range(62):
            t = (k + 0.5) / 62
            h = low + (upper[idx] - low) * (k + 1) / 62
            shelf = low + (upper[idx] - low) * np.ceil(t * 4) / 4
            points = shore[idx] + normal[idx] * np.array([[8 + 21.5 * k / 62], [8 + 21.5 * (k + 1) / 62]])
            if shelf > h + 0.01:
                groups[(STONE, 0)].append(strip(xyz(points, h), xyz(points, shelf)))
    # Rail on the upper promenade with breaks at all flights. Lights and seats
    # are at street scale; only the lenses and recessed rail lamps emit at night.
    edge = at(30.3, upper)
    for i in range(0, len(edge) - 1, 2):
        j = min(i + 2, len(edge) - 1)
        if not stair[i]:
            groups[(STEEL, 0)].append(sdk.beam(edge[i], edge[i] + (0, 0, 1.1), 0.11))
            for h in (0.51, 1.10):
                groups[(STEEL, 0)].append(sdk.beam(edge[i] + (0, 0, h), edge[j] + (0, 0, h), 0.11))
            groups[(LAMP, 0.22)].append(sdk.beam(edge[i] + (0, 0, 0.99), edge[j] + (0, 0, 0.99), 0.085))
        if i % 12 == 0:
            x, y = shore[i] + 34.3 * normal[i]
            if river_lamps is not None:
                river_lamps.append((x,y,upper[i]+3.41,"quay"))
            groups[(STEEL, 0)].append(sdk.cylinder(0.13, 3.15, 8, (x, y, upper[i])))
            groups[(LAMP, 0.8)].append(sdk.cylinder(0.32, 0.52, 8, (x, y, upper[i] + 3.15)))
        if i % 16 == 8 and not stair[i]:
            u = normal[i]
            axis = np.array([-u[1], u[0]])
            x, y = shore[i] + 34 * u
            for seat_width, height, base, color in ((0.9, 0.4, 0, STONE), (1.0, 0.13, 0.4, TIMBER)):
                group = sdk.rotate_z(sdk.box(4.2, seat_width, height), np.degrees(np.arctan2(axis[1], axis[0])))
                groups[(color, 0)].append(sdk.translate(group, x, y, upper[i] + base + height / 2))
        # Shade the landward side with tree groups, allowing open views at the prow.
        if i % 6 == 0 and int(stations[i] // 65) % 3 != 1 and abs(stations[i] - prow) > 55:
            u = normal[i]
            d = 38.5
            x, y = shore[i] + d * u
            if planted_area.contains(Point(x, y)):
                continue
            z = upper[i] + (back_z[i] - upper[i]) * min(1, (d - 35.5) / (width[i] - 35.5))
            groups[("#6a5e4c", 0)].append(sdk.cylinder(0.2, 3.3, 8, (x, y, z - 0.15)))
            for shift, r, h in ((-0.9, 1.62, 3.1), (0.85, 1.9, 3.4), (0, 1.64, 4.5)):
                leaf = sdk.scale(sdk.sphere(r, subdivisions=1), 1.15, 0.96, 0.86)
                groups[(("#576f50", "#6f8052")[(i // 6) % 2], 0)].append(
                    sdk.translate(leaf, x - u[1] * shift, y + u[0] * shift, z + h)
                )

    parts = [(sdk.merge(meshes), sdk.hex_color(color), glow) for (color, glow), meshes in groups.items()]
    return parts + lit_surfaces, {
        "shore_m": round(stations[-1]),
        "floating_piers": len(gates), "moored_additions": len(boats), "flood_toe_courses": len(flood_toe)-1,
        "stair_flights": len(flights),
    }
