"""Liziba's through station. S follows the track northeast, N faces the Jialing."""

import numpy as np

from cityagent.sdk import Building, extrude, hex_color, mesh_from

AXIS = np.array([0.639, 0.769])
AXIS /= np.linalg.norm(AXIS)
RIVER = np.array([-AXIS[1], AXIS[0]])
CORNERS = np.array([[s, n, z] for z in (0, 1) for n in (0, 1) for s in (0, 1)])
FACES = np.array(
    [
        [0, 2, 3],
        [0, 3, 1],
        [4, 5, 7],
        [4, 7, 6],
        [0, 1, 5],
        [0, 5, 4],
        [1, 3, 7],
        [1, 7, 5],
        [3, 2, 6],
        [3, 6, 7],
        [2, 0, 4],
        [2, 4, 6],
    ]
)


def point(s, n, z):
    return [*(AXIS * s + RIVER * n), z]


class Facade:
    def __init__(self):
        self.groups = {}

    def block(self, group, s0, s1, n0, n1, z0, z1):
        lo, hi = np.array([s0, n0, z0]), np.array([s1, n1, z1])
        block = lo + CORNERS * (hi - lo)
        block[:, :2] = block[:, :1] * AXIS + block[:, 1:2] * RIVER
        self.groups.setdefault(group, []).append(block)

    def add_parts(self, b):
        for (name, color, semantic), blocks in self.groups.items():
            faces = FACES + 8 * np.arange(len(blocks))[:, None, None]
            b.add(name, mesh_from(np.vstack(blocks), faces.reshape(-1, 3)), hex_color(color), semantic)


IVORY = ("mineral_render", "#e5ded1", "wall")
MINT = ("residential_mint_render", "#c2d7ca", "wall")
SAGE = ("stair_towers", "#b1c9bf", "wall")
ORANGE = ("burnt_orange_piers", "#d76d38", "wall")
GOLD = ("ochre_piers", "#e2a74b", "wall")
RED = ("vermilion_piers", "#c65739", "wall")
SLATE = ("recessed_window_bays", "#4d6267", "wall")
PANE = ("apartment_windows", "#839b9f", "window")
UNLIT = ("shaded_windows", "#536d74", "wall")
SILL = ("white_window_surrounds", "#ddd9c9", "wall")
STEEL = ("railings_and_grilles", "#879393", "structure")
LIGHT = ("platform_luminaires", "#f4e6c7", "sign")
LEAF = ("terrace_planting", "#65815c", "wall")
REVEAL = ("portal_lining", "#505857", "structure")


def residences(f, rail):
    floor = rail + 6.55
    for wing, (a, b, n0, n1, levels) in enumerate(
        [(-55, -20, -8.6, 7.1, 11), (-17, 17, -8.4, 8.1, 12), (20, 54, -8.0, 7.5, 11)]
    ):
        top = floor + levels * 3.06
        f.block(MINT, a, b, n0, n1, floor, top)
        f.block(SAGE, a + 2.1, a + 7.0, n0 - 1.35, n1 + 0.82, floor, top + 1.15)
        f.block(IVORY, a - 0.58, b + 0.58, n0 - 0.5, n1 + 0.50, top - 0.11, top + 0.31)
        f.block(SAGE, a + 9, a + 14, n0 + 3, n0 + 7, top + 0.31, top + 2.02)
        for j in range(levels):
            z = floor + j * 3.06
            for face, side in ((n1, 1), (n0, -1)):
                outer = face + side * 0.65
                for k, s in enumerate(np.arange(a + 1.85, b - 1.45, 3.64)):
                    if k in (2, 3, 6, 7):
                        f.block(IVORY, s - 1.46, s + 1.46, *sorted([face, outer]), z + 0.36, z + 0.61)
                        f.block(
                            SLATE,
                            s - 1.32,
                            s + 1.32,
                            *sorted([face, outer - side * 0.12]),
                            z + 0.63,
                            z + 2.52,
                        )
                    skin = outer if k in (2, 3, 6, 7) else face
                    back, front = sorted([skin, skin + side * 0.105])
                    glass = PANE if (j * 7 + k * 3 + wing) % 9 < 5 else UNLIT
                    f.block(glass, s - 1.03, s + 1.03, back, front, z + 0.86, z + 2.41)
                    f.block(SILL, s - 0.04, s + 0.04, back - 0.015, front + 0.015, z + 0.86, z + 2.42)
                    if (j + 2 * k) % 5 == 2:
                        f.block(
                            STEEL,
                            s + 0.63,
                            s + 1.39,
                            min(face, outer) - 0.06,
                            max(face, outer) + 0.06,
                            z + 0.24,
                            z + 0.70,
                        )
            for end, sgn in ((a, -1), (b, 1)):
                edge = sorted([end, end + sgn * 0.11])
                for offset in (-5.45, 2.95):
                    f.block(UNLIT, *edge, offset - 0.53, offset + 0.53, z + 0.96, z + 2.08)
            if j in (0, 4, 8, levels - 1):
                f.block(IVORY, a - 0.14, b + 0.14, n0 - 0.14, n1 + 0.14, z + 2.87, z + 3.02)


def platform_strip(stations, near, far, frame):
    one = np.column_stack([stations, near])
    two = np.column_stack([stations, far])[::-1]
    return np.vstack([one, two]) @ frame.T


def build_building(spec):
    b = Building(spec)
    rail = spec["site"]["rail_z"]
    footprint = b.zone("main").polygon
    b.add("commercial_podium", extrude(footprint, rail - 1.65), hex_color("#e6ded2"))
    b.add("through_station_ceiling", extrude(footprint, 1.0, rail + 5.55), hex_color("#dbd7c7"))
    f = Facade()
    # The side walls stop short of the two bores. No face spans either track.
    for end, lo, hi in [(-59.0, -11.1, 9.6), (59.6, -10.0, 9.5)]:
        for n0, n1 in [(lo, -4.54), (-0.32, 0.32), (4.54, hi)]:
            f.block(IVORY, end - 0.5, end + 0.5, n0, n1, rail - 1.67, rail + 5.60)
        f.block(IVORY, end - 0.64, end + 0.64, lo, hi, rail + 5.27, rail + 6.23)
    for n in (-9.7, 9.25):
        for at in np.arange(-53, 56, 7.75):
            f.block(IVORY, at - 0.22, at + 0.22, n - 0.20, n + 0.20, rail - 1.66, rail + 5.56)
        f.block(STEEL, -57.5, 56.4, n - 0.06, n + 0.06, rail + 1.92, rail + 2.10)
        f.block(IVORY, -57.5, 56.4, n - 0.18, n + 0.18, rail - 1.65, rail + 1.53)
    for end in (-58.8, 59.3):
        f.block(REVEAL, end - 1.55, end + 1.55, -4.68, 4.68, rail + 5.08, rail + 5.34)
        for n in (-4.66, 4.66):
            f.block(REVEAL, end - 1.55, end + 1.55, n - 0.12, n + 0.12, rail - 1.66, rail + 5.22)
    # OSM's river-side platform polygon overlaps its guide beam. Preserve both
    # surveyed outer edges and fit each boarding edge to the corresponding train.
    frame = np.stack([AXIS, RIVER]).T
    for i, (poly, passage) in enumerate(zip(spec["site"]["platforms"], spec["site"]["passages"])):
        side = (-1, 1)[i]
        mapped = np.array(poly) @ frame
        outside = mapped[np.argsort(side * mapped[:, 1])[-2:]]
        outside = outside[np.argsort(outside[:, 0])]
        guide = np.array(passage) @ frame
        guide = guide[np.argsort(guide[:, 0])]
        stations = np.linspace(outside[0, 0], outside[-1, 0], 5)
        inner = np.interp(stations, guide[:, 0], guide[:, 1]) + side * 1.56

        outer = np.interp(stations, outside[:, 0], outside[:, 1])
        b.add(
            f"side_platform_{i}",
            extrude(platform_strip(stations, inner, outer, frame), 0.41, rail + 0.67),
            hex_color("#c2c1b4"),
            "floor",
        )
        b.add(
            f"platform_edge_{i}",
            extrude(
                platform_strip(stations, inner + side * 0.10, inner + side * 0.34, frame),
                0.021,
                rail + 1.08,
            ),
            hex_color("#d5ad58"),
            "floor",
        )
        for at in np.arange(-53, 57, 8.2):
            f.block(
                LIGHT, at - 1.6, at + 1.6, side * 5.45 - 0.11, side * 5.45 + 0.11, rail + 5.40, rail + 5.56
            )
    # Six rows of commercial windows and painted pilasters across the long riverside elevation.
    for j in range(6):
        z = 0.62 + 4.09 * j
        for k, s in enumerate(np.arange(-55.0, 55.0, 4.8)):
            face = 9.96 - (s + 58) * 0.0035
            f.block(SLATE, s - 1.62, s + 1.62, face, face + 0.16, z + 0.64, z + 2.99)
            f.block(SILL, s - 0.062, s + 0.062, face + 0.14, face + 0.21, z + 0.62, z + 2.99)
            enamel = (ORANGE, GOLD, RED)[k // 4 % 3]
            f.block(enamel, s - 2.37, s - 1.50, face - 0.13, face + 0.35, z - 0.46, z + 3.66)
            f.block(enamel, s - 2.39, s + 2.41, face - 0.12, face + 0.29, z + 2.86, z + 3.37)
            f.block(SILL, s - 1.55, s + 1.69, face + 0.15, face + 0.34, z + 0.95, z + 1.08)
            if j == 0:
                f.block(enamel, s - 2.42, s + 2.41, face - 0.18, face + 1.10, z + 2.98, z + 3.2)
        f.block(IVORY, -57.6, 59.4, 9.54, 10.39, z + 3.30, z + 3.63)
        for n in (-7.1, -3.5, 0.1, 3.7, 7.15):
            f.block(SLATE, 60.33, 60.53, n - 0.94, n + 0.94, z + 0.74, z + 2.62)
    for s in np.arange(-52, 54, 5.4):
        f.block(LEAF, s - 1.8, s + 1.8, 8.24, 9.0, rail + 6.53, rail + 7.10)
    residences(f, rail)
    f.add_parts(b)
    # Pools from the shop canopies and two fixtures beside the station name.
    b.facade_lamps = [[*point(s, 12.4, 3.10), 30.0] for s in (-47, -23, 1, 25, 49)]
    b.facade_lamps.extend([*point(62.25, 7.1, rail + dz), 11.0] for dz in (-4.6, 2.1))
    b.lettering = [
        {
            "text": ch,
            "at": point(60.65, 7.04, rail + 1.35 - j * 1.83),
            "normal": AXIS.tolist(),
            "width": 1.77,
            "height": 1.77,
            "ink": "#176948",
            "inkGlow": 0.32,
        }
        for j, ch in enumerate("李子坝站")
    ]
    b.lettering.append(
        {
            "text": "2  李子坝  LIZIBA",
            "at": point(27.0, 10.49, 5.0),
            "normal": RIVER.tolist(),
            "width": 13.5,
            "height": 1.36,
            "ink": "#176948",
            "inkGlow": 0.42,
        }
    )
    return b


def run_tests(b):
    assert b.storey_count == 19 and len(b.lettering) == 5
    assert 65 < b.bounds()[1][2] < 76
    assert all(f"side_platform_{k}" in b.parts for k in (0, 1))
