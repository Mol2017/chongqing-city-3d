"""An inferred two-sided shop frontage on the mapped Shibati stair street."""

import json

import numpy as np
import shapely

from .. import bank_infill, sdk
from ..ground import DATA
from .river_quarters import street_house

SITE = "cbmf-1954241"
STAIR = 312090245


def street():
    """OSM supplies the route. The coarser infill footprint spans both sides."""
    spec = next(s for s in bank_infill.specs() if s["id"] == SITE)
    b = sdk.Building(spec)
    z = b.zone("main")
    origin = np.array(spec["site"]["origin"])
    network = json.loads((DATA / "road_network.json").read_bytes())
    nodes = {i: np.array([x, y]) - origin for i, x, y in network["nodes"]}
    path = next(ids for key, _, ids in network["ways"] if key == STAIR)
    road = shapely.LineString([nodes[i] for i in path])
    parcels = shapely.get_parts(z.polygon.difference(road.buffer(2.85, join_style=2)))
    for i, polygon in enumerate(parcels):
        wing = b.add_zone("row" + str(i), polygon, 0, z.top, len(z.storeys))
        street_house(b, wing, i + 1)
        b.add("footing" + str(i), sdk.extrude(polygon, 1.6, -1.58), sdk.hex_color("#645846"))
    # Metres along and across the straight section of the lane. The grade
    # tracks the baked steps through the centre of this parcel.
    u = np.array([0.447214, 0.894427])
    right = np.array([u[1], -u[0]])
    center = np.array([-916.435, -648.04]) - origin

    def point(s, w, h):
        return np.array([*(center + s * u + w * right), h])

    b.lamps = []
    b.shop_signs = []

    def lamp(s, w, h, power):
        p = point(s, w, h) + [*origin, spec["site"]["ground_z"]]
        b.lamps.append([*p.round(3), power])

    def grade(s):
        return 0.67 + 0.147 * s

    def block(s, w, h, length, width, thick):
        box = sdk.box(length, width, thick, (0, 0, 0))
        box.vertices[:, :2] = box.vertices[:, :2] @ np.array([u, right])
        # The right vector reflects the mesh. Restore outward normals.
        box.invert()
        return box.apply_translation(point(s, w, h))

    timber, roofs, panels, brass, lanterns, stone, posts, leaves = ([] for _ in range(8))
    for side in (-1, 1):
        start = -1.6 if side == -1 else -3.9
        # A continuous arcade of dark timber, overhanging tiles and drip edges.
        for floor in range(3):
            z0 = 5.35 + floor * 2.92
            span = 13.4
            s = start + span * 0.5
            timber.append(block(s, side * 2.41, z0 - 0.32, span, 0.24, 0.36))
            for j in range(5):
                roofs.append(
                    block(s, side * (2.86 - j * 0.26), z0 + 0.16 - j * 0.1, span + 0.31, 0.32, 0.105)
                )
            for k in range(6):
                x = start + (span - 0.28) * k / 5
                lower = z0 - 3.2 if floor else grade(x)
                timber.append(block(x, side * 2.44, (z0 + lower) * 0.5, 0.2, 0.2, z0 - lower))
                timber.append(
                    sdk.beam(point(x, side * 2.45, z0 - 1.09), point(x, side * 1.81, z0 - 0.30), 0.126)
                )
                if floor == 0:
                    posts.append(block(x, side * 2.44, grade(x) + 0.15, 0.31, 0.31, 0.58))
            if floor:
                for h in (0.07, 0.88):
                    timber.append(block(s, side * 2.18, z0 - 3.02 + h, span, 0.14, 0.12))
                for x in np.linspace(start, start + span, 45):
                    timber.append(block(x, side * 2.18, z0 - 2.56, 0.068, 0.068, 0.89))
            for x in np.arange(start + 0.65, start + span, 3.1 if not floor else 6.2):
                w = side * 1.91
                h = z0 - 0.84
                if not floor:
                    lamp(x, w, h, 1.35)
                timber.append(sdk.beam(point(x, w, h), point(x, w, z0 - 0.1), 0.039))
                lantern = sdk.sphere(1, subdivisions=2)
                lantern.apply_scale([0.247, 0.247, 0.322])
                lanterns.append(lantern.apply_translation(point(x, w, h)))
                for a in (-0.277, 0.277):
                    brass.append(sdk.cylinder(0.126, 0.07, 12, point(x, w, h + a - 0.035)))
                brass.append(sdk.cylinder(0.027, 0.22, 7, point(x, w, h - 0.51)))
        # Projecting timber sign at the entrance of each shop row.
        panel_w = side * 2.09
        timber.append(block(start - 0.16, panel_w, 3.41, 0.10, 0.71, 1.94))
        timber.append(block(start - 0.12, panel_w, 4.49, 0.13, 0.97, 0.13))
        for dw in (-0.21, 0.21):
            brass.append(block(start - 0.15, panel_w + dw, 4.4, 0.047, 0.05, 0.15))
        plaque = point(start - 0.22, panel_w, 3.41) + [*origin, spec["site"]["ground_z"]]
        b.shop_signs.append(
            dict(
                shop=True,
                name="老茶馆" if side < 0 else "重庆小面",
                en="",
                xy=plaque[:2].round(3).tolist(),
                z=round(float(plaque[2]), 3),
                front=(-u).tolist(),
            )
        )
        # Flank the steps in blue-grey stone, with a darker coping.
        for i, s in enumerate(np.arange(-16, 16, 0.54)):
            stone.append(block(s, side * 1.96, grade(s) - 0.52, 0.54, 1.43, 1.18))
            posts.append(block(s, side * 1.4, grade(s) + 0.065, 0.54, 0.18, 0.18))
        for i, s in enumerate((-14.5, -9.0, -6.8, 13.9) if side == 1 else (-12.1, -7.4, -4.3, 16.5)):
            h = grade(s)
            w = side * ((5.24 if s < 0 else 3.8) + 0.54 * (i % 2))
            stone.append(block(s, w, h - 0.40, 2.4, 2.4, 1.55))
            posts.append(block(s, w, h + 0.38, 2.55, 2.55, 0.22))
            timber.append(sdk.cylinder(0.25, 3.9, 10, point(s, w, h + 0.43)))
            for j in range(7):
                a = j * 2.4 + i
                p = point(s + np.sin(a) * 1.55, w + np.cos(a) * 1.55, h + 4.95 + np.cos(3 * a) * 0.75)
                timber.append(sdk.beam(point(s, w, h + 2.05), p, 0.16))
                crown = sdk.sphere(1, subdivisions=1)
                crown.apply_scale([1.83, 1.79, 1.23])
                leaves.append(crown.apply_translation(p))
        for s in np.arange(-15.0, -3.0, 3.24):
            w = side * 2.49
            h = grade(s)
            timber.append(block(s, w, h + 0.55, 0.14, 0.14, 1.44))
            brass.append(block(s, w, h + 1.23, 0.36, 0.36, 0.1))
            lamp(s, w, h + 1.5, 1.30)
            panels.append(block(s, w, h + 1.5, 0.33, 0.33, 0.49))
            roofs.append(block(s, w, h + 1.77, 0.48, 0.48, 0.1))
    for name, meshes, tint, semantic in [
        ("wood", timber, "#623521", "structure"),
        ("tiles", roofs, "#3e4545", "roof"),
        ("paper", panels, "#ffca70", "sign"),
        ("pendants", lanterns, "#ed4215", "sign"),
        ("brass", brass, "#ce8c37", "structure"),
        ("stone", stone, "#85827a", "structure"),
        ("bases", posts, "#585351", "structure"),
        ("shade", leaves, "#4e6e39", "structure"),
    ]:
        b.add(name, meshes, sdk.hex_color(tint), semantic)
    return b
