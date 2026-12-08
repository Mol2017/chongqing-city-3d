"""Boarding islands and model-space sign faces for the two Yangtze cableway stations."""

import numpy as np

from cityagent import sdk


def inscribe(b, text, position, normal, width, height, ink, owner=None):
    """Attach a printed inscription to a vertical face, including a moving car's face."""
    if not hasattr(b, "lettering"):
        b.lettering = []
    b.lettering.append(
        {
            "text": text,
            "at": list(position),
            "normal": list(normal),
            "width": width,
            "height": height,
            "ink": ink,
            "owner": owner,
        }
    )


def platform(
    b, entry, direction, mouth, floor, ceiling, dock, station, front, board_u, board_w
):
    """Fit platform edges, the boarding gap and ceiling lighting in a mapped station hall."""
    d = np.asarray(direction, dtype=float)
    d /= np.linalg.norm(d)
    n = np.array([-d[1], d[0]])
    angle = np.degrees(np.arctan2(d[1], d[0]))
    origin = np.asarray(entry)

    def pos(s, u, z):
        return [*(origin + s * d + u * n), floor + z]

    def block(s0, s1, u, w, z, h):
        return sdk.translate(
            sdk.rotate_z(sdk.box(s1 - s0, w, h), angle),
            *pos((s0 + s1) / 2, u, z + h / 2),
        )

    def rod(s0, u0, z0, s1, u1, z1, r):
        return sdk.tube([pos(s0, u0, z0), pos(s1, u1, z1)], r, 8)

    rail, tactile, studs, housings, lamps, benches = [], [], [], [], [], []
    stop = mouth - 0.65
    for side in (-1, 1):
        # Each cabin opens toward the centre island. Keep that doorway clear of fixed rails.
        for start, end in [(-1.8, dock - 0.91), (dock + 0.91, stop)]:
            if end - start < 0.32:
                continue
            u = side * 1.80
            for z in (0.53, 1.03):
                rail.append(rod(start, u, z, end, u, z, 0.038))
            for s in np.linspace(
                start, end, max(2, int(np.ceil((end - start) / 1.4)) + 1)
            ):
                rail.append(rod(s, u, 0.03, s, u, 1.04, 0.041))
        tactile.append(block(-1.8, stop, side * 1.38, 0.24, 0.008, 0.025))
        for s in np.arange(-1.56, stop - 0.06, 0.16):
            for dy in (-0.058, 0.058):
                studs.append(
                    sdk.cylinder(0.025, 0.018, 6, pos(s, side * 1.38 + dy, 0.032))
                )
        for s in np.arange(-0.1, stop + 0.1, 3.55):
            housings.append(
                block(s - 0.70, s + 0.70, side * 6.35, 0.28, ceiling - 0.22, 0.23)
            )
            lamps.append(
                block(s - 0.58, s + 0.58, side * 6.35, 0.18, ceiling - 0.25, 0.04)
            )
        for s in np.arange(0.6, stop - 1.5, 5.1):
            for z, w in ((0.48, 0.59), (1.00, 0.12)):
                benches.append(
                    block(s, s + 1.9, side * (8.41 if z > 0.9 else 8.20), w, z, 0.11)
                )
            for end in (s + 0.15, s + 1.75):
                rail.append(rod(end, side * 8.35, 0.02, end, side * 8.35, 1.02, 0.065))
    for s in np.arange(-1.5, stop, 3.55):
        housings.append(block(s, s + 0.10, 0, 18.7, ceiling - 0.15, 0.15))
    b.add("platform_barriers", rail, sdk.hex_color("#89918e"), "structure")
    b.add("platform_tactile", tactile, sdk.hex_color("#bf9952"), "floor")
    b.add("platform_studs", studs, sdk.hex_color("#e1bf75"), "floor")
    b.add("platform_ceiling", housings, sdk.hex_color("#627272"), "equipment")
    b.add("platform_lamps", lamps, sdk.hex_color("#ffebcd"), "sign")
    if benches:
        b.add("platform_seating", benches, sdk.hex_color("#92775c"), "equipment")
    b.platform_lamps = [
        [*pos(s, u, ceiling - 0.35), 31.0]
        for s in np.arange(1.0, stop, 4.5)
        for u in (-6.35, 6.35)
    ]
    # Upper board already belongs to the station; the lettering lies on its river-facing skin.
    roof = b.zone("main").top
    inscribe(
        b,
        "长 江 索 道",
        front.point(board_u, roof + 3.0, -0.45),
        front.normal,
        board_w - 0.7,
        1.86,
        "#fff1d2",
    )
    panel = block(-1.8, -1.57, 0, 4.7, 3.08, 0.73)
    hangers = [
        rod(-1.70, u, 3.75, -1.70, u, ceiling - 0.04, 0.035) for u in (-1.72, 1.72)
    ]
    b.add("platform_board_hangers", hangers, sdk.hex_color("#6b706c"), "structure")
    b.add("platform_nameboard", panel, sdk.hex_color("#253d40"), "wall")
    inscribe(b, station, pos(-1.555, 0, 3.445), d, 4.18, 0.57, "#f6e9cc")
