"""The preserved north terminal of the former Jialing River cableway."""

import numpy as np

from cityagent import sdk


def build_building(spec):
    b = sdk.Building(spec)
    z = next(iter(b.zones.values()))
    # The former line departed from the short, south-facing elevation over the river.
    front = min(z.edges(3, 0.55), key=lambda e: e.normal[1])
    p = z.polygon
    opening = sdk.Polygon(
        [
            front.point(u, 0, v)[:2]
            for u, v in [
                (-8, 1),
                (front.length + 8, 1),
                (front.length + 8, -6.2),
                (-8, -6.2),
            ]
        ]
    )
    rear = p.difference(opening)

    def add(name, meshes, color, semantic):
        b.add(name, meshes, sdk.hex_color(color), semantic)

    add("station_base", sdk.extrude(p, 4.55), "#998e7c", "wall")
    add("departure_gallery", sdk.extrude(rear, 8.0, 4.5), "#d7cabc", "wall")
    add("machine_storey", sdk.extrude(p, z.top - 11.65, 11.65), "#cbbeb1", "wall")
    add("platform", sdk.extrude(p, 0.35, 4.52), "#b9b0a0", "floor")
    roof = p.buffer(0.43, join_style=2)
    add("roof_coping", sdk.extrude(roof, 0.31, z.top - 0.31), "#95958e", "roof")
    frames, glass, piers, steel = [], [], [], []
    for e in z.edges(3, 0.55):
        n = max(2, round(e.length / 3.5))
        river = np.dot(e.normal, front.normal) > 0.9
        for lo, hi in [(1.35, 3.6), (6.2, 8.5), (9.2, 11.23), (12.35, z.top - 0.57)]:
            if river and 4.87 < lo < 11.65:
                continue
            for j in range(n):
                a, c = (j + 0.12) * e.length / n, (j + 0.88) * e.length / n
                # Only the rear portion of the long gallery walls is enclosed.
                if (
                    4.87 < lo < 11.65
                    and np.dot(front.origin - e.point((a + c) / 2)[:2], front.normal)
                    < 7.5
                ):
                    continue
                glass.append(sdk.wall_panel(e, a, c, lo, hi, 0.085))
                frames.append(
                    sdk.wall_slab(e, a - 0.08, c + 0.08, lo - 0.08, lo + 0.035, 0.16)
                )
                frames.append(
                    sdk.wall_panel(
                        e, (a + c) / 2 - 0.055, (a + c) / 2 + 0.055, lo, hi, 0.108
                    )
                )
        if river:
            for u in (0.27, e.length / 2, e.length - 0.27):
                piers.append(
                    sdk.wall_slab(e, u - 0.22, u + 0.22, 4.55, 11.87, 0.20, 0.5)
                )
            for a, c in [(0, e.length / 2), (e.length / 2, e.length)]:
                steel.append(
                    sdk.beam(
                        e.point(a, 10.3, -0.19), e.point(c, 11.58, -0.19), 0.18, 0.19
                    )
                )
        frames.append(sdk.wall_slab(e, 0, e.length, 11.62, 11.91, 0.22))
    # A recessed back wall and a pair of guide frames give the opening real depth.
    # The tracks end inside the preserved building.
    back = max(
        sdk.Zone("hall", rear, 4.55, 11.65).edges(2, 0.1),
        key=lambda e: np.dot(e.normal, front.normal),
    )
    n = max(3, round(back.length / 3.4))
    hall = []
    rails = []
    for i in range(n):
        a, c = (i + 0.065) * back.length / n, (i + 0.935) * back.length / n
        hall.append(sdk.wall_panel(back, a, c, 5.05, 10.91, 0.10))
        steel.append(sdk.wall_slab(back, a - 0.085, a + 0.085, 4.72, 11.48, 0.19))
    for u in (0.25 * front.length, 0.75 * front.length):
        for shift in (-0.64, 0.64):
            rails.append(
                sdk.beam(
                    front.point(u + shift, 4.89, -0.15),
                    front.point(u + shift, 4.89, -6.15),
                    0.12,
                    0.10,
                )
            )
        steel.append(
            sdk.beam(
                front.point(u, 11.36, -0.35), front.point(u, 11.36, -6.20), 0.17, 0.28
            )
        )
    for lo, hi in [
        (0.25, front.length * 0.19),
        (front.length * 0.81, front.length - 0.25),
    ]:
        for h in (5.25, 5.76):
            rails.append(
                sdk.beam(
                    front.point(lo, h, -0.27), front.point(hi, h, -0.27), 0.075, 0.075
                )
            )
        for u in (lo, hi):
            rails.append(
                sdk.beam(
                    front.point(u, 4.82, -0.27), front.point(u, 5.78, -0.27), 0.09, 0.09
                )
            )
    add("inner_hall", hall, "#495854", "glass")
    add("platform_guides", rails, "#777971", "structure")
    add("station_windows", glass, "#586b6e", "window")
    add("platform_piers", piers, "#c7c1b5", "structure")
    add("departure_trusses", steel, "#726b60", "structure")
    add("sills_and_mullions", frames, "#a69f92", "ornament")
    return b


def run_tests(b):
    assert len(b.zones["main"].storeys) == 3
    assert (
        b.parts["departure_gallery"].mesh.volume
        < b.parts["station_base"].mesh.volume * 1.6
    )
    assert abs(b.bounds()[1][2] - 15) < 0.1
