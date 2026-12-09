"""Static vessels alongside Chaotianmen's pontoons, in the city's east/north frame."""

from dataclasses import dataclass

import numpy as np
from shapely.geometry import Polygon

from . import sdk
from .ground import poly_json


@dataclass
class Mooring:
    spec: dict
    float_point: np.ndarray
    axis: np.ndarray
    inland: np.ndarray


def plan(shore, normals, stations, district, level):
    """Use the mapped long gangway and an additional floating landing on the same lower walk."""
    from .chaotianmen import pier_frame

    original = next(w for w in district["ways"] if w["id"] == 1229697135)
    i = int(np.argmin(abs(stations - 819.8)))
    axis = np.array([-normals[i, 1], normals[i, 0]])
    new_pier = {
        "id": "chaotianmen-local",
        "length": 76.0,
        "pts": [shore[i].tolist(), (shore[i] - normals[i] * 71 + axis * 9).tolist()],
    }
    water = max((Polygon(p["outer"], p["inners"]) for p in district["water"]), key=lambda p: p.area)
    boats = {}
    settings = [
        (original, 0.0, "excursion", "朝天门靠泊观光船", 48.0, 10.6, 3),
        (new_pier, -18.5, "ferry", "朝天门靠泊客渡船", 33.0, 8.0, 2),
        (new_pier, 24.0, "launch", "朝天门港务工作艇", 18.5, 5.2, 1),
    ]
    for way, station, kind, label, length, beam, decks in settings:
        p = np.asarray(way["pts"])
        near = np.linalg.norm(shore[:, None, :] - p[[0, -1]], axis=2).min(axis=1).argmin()
        _, centre, inward, axis = pier_frame(way, shore[near], normals[near])
        float_point = centre + axis * station
        origin = float_point - inward * (3.85 + 0.65 + beam / 2)
        outline = Polygon(
            [
                axis * a * length / 2 + inward * c * beam / 2
                for a, c in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
            ]
        )
        envelope = Polygon(np.asarray(outline.exterior.coords) + origin)
        if not water.covers(envelope):
            raise ValueError(f"{kind} is outside the harbour")
        h = 2.0 + decks * 2.65
        footprint = poly_json(outline)
        bid = "chaotianmen_moored_" + kind
        spec = {
            "id": bid,
            "name_zh": label,
            "tier": "base",
            "structure": True,
            "ship": True,
            "archetype": "moored_vessel",
            "site": {
                "origin": origin.tolist(),
                "ground_z": float(level),
                "footprint": footprint,
                "length_m": length,
                "beam_m": beam,
                "heading_deg": float(np.degrees(np.arctan2(axis[1], axis[0]))),
                "decks": decks,
            },
            "massing": [
                {
                    "name": "hull",
                    "polygon": footprint,
                    "base": 0.0,
                    "top": h,
                    "height_source": "default",
                    "storeys": sdk.storeys_for(0, h, decks),
                }
            ],
        }
        boats[bid] = Mooring(spec, float_point, axis, inward)
    return new_pier, boats


def build(site):
    spec = site.spec
    b = sdk.Building(spec)
    s = spec["site"]
    L, B, decks = s["length_m"], s["beam_m"], s["decks"]
    gunwale = 1.12 if decks == 1 else 1.70

    def add(name, mesh, col, surface):
        b.add(name, sdk.rotate_z(sdk.merge(mesh), s["heading_deg"]), sdk.hex_color(col), surface)

    def rect(l, w, h, x, y, z):
        return sdk.box(l, w, h, (x, y, z + h / 2))

    plan = np.array(
        [
            [-0.50, -0.34],
            [-0.47, -0.48],
            [-0.28, -0.50],
            [0.23, -0.50],
            [0.38, -0.39],
            [0.47, -0.19],
            [0.50, 0.0],
            [0.47, 0.19],
            [0.38, 0.39],
            [0.23, 0.50],
            [-0.28, 0.50],
            [-0.47, 0.48],
            [-0.50, 0.34],
        ]
    ) * [L, B]
    add(
        "displacement_hull",
        sdk.loft([(plan * [0.88, 0.64], -0.93), (plan * 0.982, 0.16), (plan, gunwale)]),
        ("#31545a", "#285978", "#35485e")[decks - 1],
        "structure",
    )
    add(
        "boot_stripe",
        sdk.loft([(plan * 1.003, gunwale - 0.42), (plan * 1.003, gunwale - 0.22)]),
        ("#ba684a", "#c39651", "#ba5b4a")[decks - 1],
        "ornament",
    )
    add("deck", sdk.extrude(Polygon(plan), 0.13, gunwale), "#aaa38d", "floor")
    cabins, glazing, metal, fascia, running = [], [], [], [], []
    for k in range(decks):
        l = L * (0.71 - k * 0.101)
        w = B * (0.79 - k * 0.065)
        x = L * (-0.04 + k * 0.028)
        bot = gunwale + 0.13 + k * 2.61
        units = max(3, round(l / 2.65))
        cabins.append(rect(l, w, 2.5, x, 0, bot))
        for v in (-1, 1):
            y = v * (w / 2 + 0.025)
            for j in range(units):
                glazing.append(
                    rect(l / units * 0.82, 0.06, 1.30, x - l / 2 + (j + 0.5) * l / units, y, bot + 0.65)
                )
            running.append(rect(0.64 * l, 0.075, 0.09, x, v * (w / 2 + 0.14), bot + 2.37))
        for q in np.linspace(-0.35, 0.35, 4):
            glazing.append(rect(0.06, w * 0.197, 1.28, x + l / 2 + 0.025, w * q, bot + 0.66))
        fascia.append(rect(l + 0.68, w + 0.59, 0.18, x, 0, bot + 2.48))
    roof = gunwale + 0.13 + decks * 2.61
    for f in (-1, 1):
        for pos in (-0.32, -0.17, -0.02, 0.13, 0.28):
            metal.append(sdk.cylinder(0.20, 0.51, 8, (L * pos, f * B * 0.49, gunwale - 0.44)))
        side = f * B * 0.465
        for a, c in [(-0.45, -0.34), (0.30, 0.39)]:
            metal.append(sdk.beam([L * a, side, gunwale + 1.07], [L * c, side, gunwale + 1.07], 0.075))
            for t in np.linspace(a, c, 4):
                metal.append(rect(0.075, 0.075, 1.05, L * t, side, gunwale + 0.05))
    metal.append(rect(0.10, 0.10, 1.72, L * 0.12, 0, roof))
    fascia.append(rect(L * 0.084, B * 0.24, 0.62, -L * 0.15, 0, roof))
    running.append(rect(0.17, 0.17, 0.19, L * 0.12, 0, roof + 1.68))
    add("passenger_cabins", cabins, "#e3dbbf" if decks == 2 else "#d8deda", "wall")
    add("cabin_windows", glazing, "#769297" if decks == 2 else "#648595", "window")
    add("wheelhouse_roofs", fascia, ("#d07754", "#73a59b", "#e4e0d2")[decks - 1], "roof")
    add("deck_hardware", metal, "#536167", "structure")
    add("mooring_lights", running, "#ffdc99", "sign")
    return b


def connect(groups, moorings, level, river_lamps):
    """Fenders, slack fore/aft lines and a boarding plate from each float to its ship."""
    for boat in moorings.values():
        s = boat.spec["site"]
        axis, n = boat.axis, boat.inland
        l = s["length_m"]
        apron = boat.float_point - n * 3.85
        ship = apron - n * 0.67
        deck = level + (1.28 if s["decks"] == 1 else 1.84)
        for sign in (-1, 1):
            a = np.r_[apron + axis * (sign * l * 0.39), level + 1.84]
            c = np.r_[ship + axis * (sign * l * 0.29), deck + 0.15]
            mid = (a + c) / 2 - [0, 0, 0.31]
            groups[("#766953", 0)].extend([sdk.beam(a, mid, 0.075), sdk.beam(mid, c, 0.075)])
            groups[("#454c49", 0)].append(sdk.cylinder(0.23, 0.48, 8, a - [0, 0, 0.45]))
        a = apron + axis * (l * 0.09)
        c = ship + axis * (l * 0.09) - n * 0.46
        floor = [np.r_[a + axis * k, level + 1.58] for k in [-0.68, 0.68]]
        floor.extend(np.r_[c + axis * k, deck + 0.06] for k in [-0.68, 0.68])
        groups[("#a6a396", 0)].append(sdk.mesh_from(floor, [[0, 1, 2], [1, 3, 2]]))
        if river_lamps is not None:
            for delta in (-0.23, 0.22):
                river_lamps.append((*(np.array(s["origin"]) + axis * delta * l), deck + 1.5, "dock"))
