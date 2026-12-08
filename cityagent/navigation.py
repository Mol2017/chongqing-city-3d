"""Closed sightseeing circuits in the local east/north metre grid."""

import numpy as np
from scipy.interpolate import CubicSpline
from shapely.geometry import LineString, Point

# Points guide smooth turns within each reach. Speeds are metres per second;
# departure is a fraction of a lap, independent of scene traversal order.
CIRCUITS = {
    "ship_palace_a": (
        2.8,
        0.14,
        [
            (-506, 642),
            (-713, 601),
            (-1030, 614),
            (-1270, 665),
            (-1356, 738),
            (-1338, 817),
            (-1255, 847),
            (-1020, 820),
            (-732, 800),
            (-525, 800),
            (-454, 733),
        ],
    ),
    "ship_sight_a": (
        3.3,
        0.81,
        [
            (486, 1290),
            (615, 1246),
            (770, 1150),
            (850, 1106),
            (922, 1135),
            (934, 1200),
            (851, 1295),
            (653, 1400),
            (465, 1450),
            (405, 1424),
            (385, 1370),
            (412, 1322),
        ],
    ),
    "ship_sight_b": (
        3.6,
        0.22,
        [
            (300, -820),
            (522, -473),
            (743, -125),
            (780, -92),
            (828, -81),
            (876, -96),
            (909, -133),
            (920, -181),
            (905, -229),
            (683, -576),
            (462, -924),
            (425, -957),
            (377, -968),
            (329, -953),
            (296, -916),
            (285, -868),
        ],
    ),
    "ship_sight_c": (
        3.1,
        0.47,
        [
            (-1300, -1440),
            (-925, -1439),
            (-521, -1358),
            (-227, -1206),
            (-78, -1140),
            (-12, -1226),
            (-137, -1374),
            (-504, -1526),
            (-932, -1611),
            (-1275, -1622),
            (-1380, -1538),
        ],
    ),
    "ship_liner_b": (
        4.2,
        0.07,
        [
            (330, 1783),
            (241, 1900),
            (102, 2030),
            (21, 2185),
            (-10, 2350),
            (-17, 2510),
            (-33, 2680),
            (-75, 2845),
            (-180, 2900),
            (-284, 2840),
            (-285, 2745),
            (-217, 2654),
            (-140, 2560),
            (-113, 2460),
            (-89, 2320),
            (-54, 2150),
            (-6, 2005),
            (67, 1795),
            (120, 1669),
            (174, 1619),
            (246, 1609),
            (311, 1644),
            (343, 1710),
        ],
    ),
}


def cruise_spec(ship_id):
    speed, departure, points = CIRCUITS[ship_id]
    return {"waypoints": points, "speed_m_s": speed, "departure": departure}


def route(spec):
    """Bake a periodic spline into a nearly uniform, closed polyline in metres."""
    cruise = spec["site"]["cruise"]
    if "waypoints" not in cruise:
        cruise = cruise_spec(spec["id"])
    points = np.array([*cruise["waypoints"], cruise["waypoints"][0]], dtype=float)
    lengths = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))]
    spline = CubicSpline(lengths, points, bc_type="periodic")
    fine = spline(np.linspace(0, lengths[-1], int(lengths[-1]) + 1))
    along = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))]
    stations = np.linspace(0.0, along[-1], int(np.ceil(along[-1] / 4)) + 1)[:-1]
    xy = np.column_stack([np.interp(stations, along, v) for v in fine.T]).round(2)
    return {
        "points": xy.tolist(),
        "speed": cruise["speed_m_s"],
        "departure": cruise["departure"],
        "heading": spec["site"]["heading_deg"],
        "length": spec["site"]["length_m"],
        "beam": spec["site"]["beam_m"],
    }


def check_fleet(vessels, water):
    """Disjoint swept disks guarantee separation even with independent departure times.

    Each disk encloses all vertices of the compiled vessel as it turns about its pivot.
    The viewer interpolates the exported straight segments, including the lap seam.
    """
    reserves = []
    for name, radius, centre in vessels:
        track = LineString([*centre, centre[0]]) if len(centre) > 1 else Point(centre[0])
        if len(centre) > 1 and (not water.covers(track) or track.distance(water.boundary) < radius + 3):
            raise ValueError(f"{name} leaves its navigable water corridor")
        reserves.append((name, radius, track))
    clearances = [
        a.distance(b) - ar - br for i, (_, ar, a) in enumerate(reserves) for _, br, b in reserves[:i]
    ]
    closest = min(clearances, default=None)
    if closest is not None and closest < 5.0:
        raise ValueError(f"Cruise corridors overlap: hull clearance {closest:.1f} m")
    return {
        "sailing": sum(len(v[2]) > 1 for v in vessels),
        "moored": sum(len(v[2]) == 1 for v in vessels),
        "min_ship_clearance_m": float(np.floor(closest * 10) / 10) if closest is not None else None,
    }
