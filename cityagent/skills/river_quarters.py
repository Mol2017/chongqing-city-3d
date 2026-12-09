"""Street-scale architectural details for mapped buildings in the two waterfront districts."""

import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import split

from .. import sdk
from .district import recipe_district
from .trad_gate import shape_arch_panel, shape_arch_trim
from .trad_roofs import add_tile_roof


def paint(building, name, meshes, color, semantic):
    building.add(name, meshes, sdk.hex_color(color), semantic)


def gabled_roof(poly, eaves, rise, rounded=False):
    """Clip both pitches to the footprint, so deep courtyard plans retain their openings."""
    rect = np.asarray(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    edges = np.roll(rect, -1, axis=0) - rect
    axis = edges[np.argmax(np.linalg.norm(edges, axis=1))]
    axis /= np.linalg.norm(axis)
    across = np.array([-axis[1], axis[0]])
    centre = rect.mean(axis=0)
    half = max(0.3, np.ptp(rect @ across) / 2)
    reach = np.ptp(rect @ axis) + 3
    ridge = LineString([centre - axis * reach, centre + axis * reach])
    patches = [poly]
    offsets = [-0.66, -0.33, 0.0, 0.33, 0.66] if rounded else [0.0]
    for offset in offsets:
        cut = LineString(
            [
                centre + across * half * offset - axis * reach,
                centre + across * half * offset + axis * reach,
            ]
        )
        patches = [
            piece
            for patch in patches
            for piece in split(patch, cut).geoms
            if piece.area > 0.008
        ]
    roofing = []
    for patch in patches:
        mesh = sdk.extrude(patch, 1.0, eaves - 0.07)
        upper = mesh.vertices[:, 2] > eaves
        u = np.clip(abs((mesh.vertices[upper, :2] - centre) @ across) / half, 0, 1)
        profile = 1.0 - (u * u if rounded else u)
        mesh.vertices[upper, 2] = eaves + 0.065 + rise * profile
        roofing.append(mesh)
    if not rounded:
        roofing.extend(
            sdk.beam(
                (*line.coords[0], eaves + rise + 0.09),
                (*line.coords[-1], eaves + rise + 0.09),
                0.24,
                0.17,
            )
            for line in sdk_lines(ridge.intersection(poly))
            if line.length > 0.4
        )
    return roofing


def sdk_lines(shape):
    return [p for p in getattr(shape, "geoms", [shape]) if p.geom_type == "LineString"]


def street_house(b, z, seed, warehouse=False):
    """Stone plinth, tile pitches, recessed shop bays and doors on the actual street elevation."""
    p = z.polygon
    roof_h = min(z.height * 0.25, max(1.15, np.sqrt(p.area) * 0.12), 3.2)
    eaves = z.top - roof_h
    plinth = min(1.05, z.height * 0.10)
    prefix = z.name
    glass_wing = warehouse and b.id in {"w1225419206", "w1225419207", "w1225419208"}
    walls = (
        ("#929593", "#9a978d", "#a5a098", "#a39583")
        if warehouse
        else ("#b4a797", "#a79482", "#afa79b", "#a49488")
    )
    paint(b, prefix + "_stone_base", sdk.extrude(p, plinth, z.base), "#887f6d", "wall")
    paint(
        b,
        prefix + "_masonry",
        sdk.extrude(p, eaves - z.base - plinth, z.base + plinth),
        walls[seed % 4],
        "wall",
    )
    paint(
        b,
        prefix + "_clay_tiles",
        gabled_roof(p, eaves, roof_h, glass_wing),
        ("#545955", "#5c5a53", "#62605a")[seed % 3],
        "roof",
    )
    edges = sorted(z.edges(min_length=3, simplify=0.28), key=lambda e: -e.length)[:12]
    windows, wood, shades, shops, plinths = [], [], [], [], []
    levels = max(1, min(len(z.storeys), int((eaves - z.base) / 2.65)))
    pitch = (eaves - z.base) / levels
    for k, e in enumerate(edges):
        n = max(1, min(7, int(e.length / (4.5 if warehouse else 3.8))))
        bay = e.length / n
        for j in range(n):
            a = bay * (j + (0.035 if glass_wing else 0.15))
            end = bay * (j + (0.965 if glass_wing else 0.85))
            for f in range(levels):
                base = z.base + f * pitch
                door = f == 0 and (j == n // 2 if warehouse else k < 2)
                low = base + (0.15 if door or glass_wing else pitch * 0.28)
                top = base + pitch * (0.955 if glass_wing else 0.82)
                (shops if door else windows).append(
                    sdk.wall_panel(e, a, end, low, top, 0.08)
                )
                wood.extend(
                    [
                        sdk.wall_panel(
                            e, a - 0.10, a + 0.06, low - 0.09, top + 0.12, 0.125
                        ),
                        sdk.wall_panel(
                            e, end - 0.06, end + 0.10, low - 0.09, top + 0.12, 0.125
                        ),
                        sdk.wall_panel(e, a, end, top - 0.06, top + 0.11, 0.16),
                        sdk.wall_panel(
                            e,
                            (a + end) / 2 - 0.045,
                            (a + end) / 2 + 0.045,
                            low,
                            top,
                            0.13,
                        ),
                    ]
                )
                if not door:
                    plinths.append(
                        sdk.wall_panel(
                            e, a - 0.11, end + 0.11, low - 0.12, low + 0.018, 0.20
                        )
                    )
            if k < 2 and not warehouse:
                shades.append(
                    sdk.wall_slab(
                        e,
                        a - 0.11,
                        end + 0.11,
                        z.base + pitch * 0.86,
                        z.base + pitch * 0.91,
                        0.70,
                    )
                )
        shades.append(
            sdk.wall_slab(e, 0.02, e.length - 0.02, eaves - 0.16, eaves + 0.04, 0.38)
        )
    for name, ms, color, semantic in [
        ("window", windows, "#5c7676" if glass_wing else "#57635e", "window"),
        ("storefront", shops, "#6e6550", "glass"),
        ("timber", wood, "#665549", "structure"),
        ("eaves", shades, "#66645a", "roof"),
        ("sills", plinths, "#b5a98f", "ornament"),
    ]:
        if ms:
            paint(b, prefix + "_" + name, ms, color, semantic)


def mall(b, z):
    p = z.polygon
    h = z.height
    split_z = z.base + h * 0.56
    inner = p.buffer(-min(2.7, np.sqrt(p.area) * 0.07), join_style=2)
    parts = [q for q in sdk._as_polys(inner) if q.area > 12]
    if not parts or inner.area < p.area * 0.48:
        inner = p
        parts = [p]
    paint(
        b,
        z.name + "_lower",
        sdk.extrude(p, split_z - z.base, z.base),
        "#ad9d8a",
        "wall",
    )
    paint(
        b,
        z.name + "_upper",
        [sdk.extrude(q, z.top - split_z, split_z) for q in parts],
        "#b9ad9f",
        "wall",
    )
    glass, metal, rail, canopy = [], [], [], []
    for poly, base, top in [(p, z.base, split_z)] + [
        (q, split_z, z.top) for q in parts
    ]:
        level_count = max(1, round((top - base) / 4.3))
        for e in sorted(
            sdk.Zone("tier", poly, base, top, []).edges(3, 0.3), key=lambda e: -e.length
        )[:18]:
            n = min(12, max(1, round(e.length / 5.6)))
            bay = e.length / n
            for floor in range(level_count):
                bot = base + (top - base) * floor / level_count
                row = (top - base) / level_count
                for j in range(n):
                    glass.append(
                        sdk.wall_panel(
                            e,
                            (j + 0.075) * bay,
                            (j + 0.92) * bay,
                            bot + 0.26,
                            bot + row * 0.83,
                            0.09,
                        )
                    )
                metal.append(
                    sdk.wall_slab(
                        e,
                        0.01,
                        e.length - 0.01,
                        bot + row * 0.86,
                        bot + row * 0.97,
                        0.29,
                    )
                )
            if base == z.base:
                canopy.append(
                    sdk.wall_slab(
                        e,
                        0.12,
                        e.length - 0.12,
                        base + min(3.5, (top - base) * 0.84),
                        base + min(3.5, (top - base) * 0.84) + 0.14,
                        0.98,
                    )
                )
                rail.append(
                    sdk.wall_slab(
                        e, 0.05, e.length - 0.05, top + 0.72, top + 0.84, 0.10
                    )
                )
                for u in np.linspace(
                    0.15, e.length - 0.15, min(15, max(2, round(e.length / 2.7)))
                ):
                    rail.append(
                        sdk.wall_slab(
                            e,
                            max(0, u - 0.05),
                            min(e.length, u + 0.05),
                            top - 0.05,
                            top + 0.82,
                            0.12,
                        )
                    )
    paint(b, z.name + "_storefront", glass, "#667a76", "glass")
    paint(b, z.name + "_ceramic_fascias", metal, "#b4a58d", "ornament")
    paint(b, z.name + "_canopies", canopy, "#86786c", "structure")
    paint(b, z.name + "_terrace_rails", rail, "#7c7970", "structure")


def tower_details(b, z, office):
    """Keep the mapped shaft while bringing out recessed bays, shoulders and roof equipment."""
    edges = sorted(z.edges(7, 0.45), key=lambda e: -e.length)[:4]
    if not edges:
        return
    fins, bands, lobby = [], [], []
    floors = z.storeys
    for k, e in enumerate(edges):
        if office:
            n = min(12, max(2, round(e.length / 4.7)))
            for u in np.linspace(0.32, e.length - 0.32, n):
                fins.append(
                    sdk.wall_slab(
                        e,
                        u - 0.13,
                        u + 0.13,
                        z.base + 0.15,
                        z.top - 0.24,
                        0.34 if k % 2 else 0.50,
                    )
                )
            for f in floors[7::9]:
                bands.append(
                    sdk.wall_slab(
                        e,
                        0.08,
                        e.length - 0.08,
                        f.z0 + 0.18,
                        min(f.z1, f.z0 + 0.68),
                        0.35,
                    )
                )
            if k < 2:
                lobby.append(
                    sdk.wall_slab(
                        e,
                        e.length * 0.12,
                        e.length * 0.86,
                        z.base + 4.15,
                        z.base + 4.5,
                        1.42,
                    )
                )
        else:
            for j, u in enumerate(
                np.linspace(0.22, 0.78, min(2, max(1, int(e.length / 10))))
            ):
                middle = e.length * u
                half = min(e.length * 0.13, 2.2)
                for f in floors[1 + (j % 2) :: 2]:
                    bands.append(
                        sdk.wall_slab(
                            e, middle - half, middle + half, f.z0, f.z0 + 0.23, 0.96
                        )
                    )
                    bands.append(
                        sdk.wall_slab(
                            e,
                            middle - half,
                            middle - half + 0.17,
                            f.z0 + 0.14,
                            min(f.z1, f.z0 + 1.03),
                            0.9,
                        )
                    )
                    fins.append(
                        sdk.wall_panel(
                            e,
                            middle - half + 0.12,
                            middle + half,
                            f.z0 + 0.24,
                            f.z0 + 0.94,
                            0.88,
                        )
                    )
        bands.append(
            sdk.wall_slab(e, 0.05, e.length - 0.05, z.top - 0.47, z.top - 0.12, 0.28)
        )
    if bands:
        paint(
            b,
            z.name + "_balconies_belts",
            bands,
            "#b8ada1" if not office else "#7c8a8c",
            "ornament",
        )
    if fins:
        paint(
            b,
            z.name + "_facade_fins",
            fins,
            "#b0ada3" if office else "#80938e",
            "structure",
        )
    if lobby:
        paint(b, z.name + "_entrance_canopy", lobby, "#9b8e7a", "structure")


def temple_house(b, z):
    """Mixed masonry street elevations and tiled halls inside Ciyun Temple's mapped enclosure."""
    western = b.spec["site"]["origin"][0] < 1156 and z.height > 10
    rise = min(3.6, z.height * 0.24)
    eaves = z.top - rise
    paint(b, z.name + "_plinth", sdk.extrude(z.polygon, 0.8, z.base), "#8b8374", "wall")
    paint(
        b,
        z.name + "_hall",
        sdk.extrude(z.polygon, eaves - z.base - 0.8, z.base + 0.8),
        "#a5a49a" if western else "#ae9380",
        "wall",
    )
    add_tile_roof(
        b,
        z.name,
        form="gable" if western else "hip_gable",
        fit="auto",
        rise=rise,
        base_z=eaves,
        overhang=0.42 if western else 0.8,
        upturn=0.16 if western else 0.48,
        detail=0,
        tile=sdk.hex_color("#535b59"),
        eave=sdk.hex_color("#635950"),
        name=z.name + "_tile",
    )
    edges = sorted(z.edges(3.4, 0.24), key=lambda edge: -edge.length)[:7]
    lights, frames, belts = [], [], []
    floors = max(1, min(4, round((eaves - z.base) / 4.35)))
    step = (eaves - z.base) / floors
    for k, e in enumerate(edges):
        bays = max(1, min(6, int(e.length / 3.25)))
        pitch = e.length / bays
        for i in range(floors):
            bot = z.base + i * step
            belts.append(sdk.wall_slab(e, 0, e.length, bot + 0.40, bot + 0.62, 0.18))
            for j in range(bays):
                mid = (j + 0.5) * pitch
                w = min(2.25, pitch * 0.69)
                h = step * 0.61
                sill = bot + step * 0.25
                if western:
                    lights.append(
                        sdk.place_on_wall(
                            shape_arch_panel(w, h, 0, segments=8), e, mid, sill, 0.095
                        )
                    )
                    if k < 2 and i in (0, floors - 1):
                        frames.append(
                            sdk.place_on_wall(
                                shape_arch_trim(w, h, 0.10, 0.13), e, mid, sill, 0.06
                            )
                        )
                else:
                    lights.append(
                        sdk.wall_panel(
                            e, mid - w / 2, mid + w / 2, sill, sill + h, 0.08
                        )
                    )
                    frames.append(
                        sdk.wall_panel(
                            e, mid - 0.055, mid + 0.055, sill, sill + h, 0.11
                        )
                    )
        if not western:
            for u in np.linspace(0.22, e.length - 0.22, bays + 1):
                frames.append(
                    sdk.wall_slab(e, u - 0.13, u + 0.13, z.base + 0.75, eaves, 0.25)
                )
    paint(b, z.name + "_hall_windows", lights, "#585b50", "window")
    if frames:
        paint(
            b,
            z.name + "_jambs",
            frames,
            "#aaa38e" if western else "#765449",
            "structure",
        )
    paint(b, z.name + "_courses", belts, "#b0a797", "ornament")


def hillside_podium(b, z):
    """Build level, stepped wings across the measured grade of a connected hillside podium."""
    grad = np.asarray(b.spec["site"]["grade"])
    slope = np.linalg.norm(grad)
    uphill = grad / slope if slope > 1.e-8 else np.array([1., 0.])
    across = np.array([-uphill[1], uphill[0]])
    polygon = z.polygon
    points = np.asarray(polygon.exterior.coords)
    stations = points @ uphill
    span = max(1.0, np.ptp(stations))
    count = max(1, int(np.ceil(span * slope / 3.4)))
    limit = float(np.max(abs(points @ across))) + 5.0
    div = np.linspace(stations.min() - 0.05, stations.max() + 0.05, count + 1)
    walls, roofs, coping, panes, sills = [], [], [], [], []
    for a, end in zip(div[:-1], div[1:]):
        belt = Polygon(
            [uphill * s + across * u for s, u in ((a, -limit), (end, -limit), (end, limit), (a, limit))]
        )
        for wing in sdk._as_polys(polygon.intersection(belt)):
            if wing.area < 0.15:
                continue
            base = (a + end) * slope / 2
            top = base + z.height
            bottom = min(-0.3, a * slope - 1.5)
            walls.append(sdk.extrude(wing, top - bottom, bottom))
            roofs.append(sdk.extrude(wing, 0.18, top - 0.02))
            tier = sdk.Zone("terrace", wing, base, top, [])
            for e in sorted(tier.edges(2.4, 0.24), key=lambda edge: -edge.length)[:18]:
                mid = e.point(e.length / 2)[:2]
                if polygon.boundary.distance(Point(mid)) > 0.40:
                    continue
                coping.append(sdk.wall_slab(e, 0.0, e.length, top + 0.13, top + 0.59, 0.15))
                bays = max(1, min(12, round(e.length / 5.4)))
                w = e.length / bays
                floors = max(1, min(5, round(z.height / 3.45)))
                rise = z.height / floors
                for floor in range(floors):
                    zz = base + floor * rise
                    sills.append(
                        sdk.wall_slab(e, 0.0, e.length, zz + rise - 0.34, zz + rise - 0.13, 0.19)
                    )
                    for k in range(bays):
                        panes.append(
                            sdk.wall_panel(
                                e, (k + 0.10) * w, (k + 0.91) * w, zz + 0.72, zz + rise - 0.54, 0.075
                            )
                        )
    paint(b, "terraced_masonry", walls, "#ae9d87", "wall")
    paint(b, "flat_terraces", roofs, "#9c9988", "roof")
    paint(b, "stone_parapets", coping, "#bfb7a5", "structure")
    paint(b, "street_windows", panes, "#5d7374", "window")
    paint(b, "sill_courses", sills, "#b8ad99", "ornament")


def factory_hall(b, z, seed):
    """Broad production bays, high clerestories and roof lights inside the mapped roof plan."""
    p = z.polygon
    eaves = z.top - 0.48
    paint(b, "hall_walls", sdk.extrude(p, eaves - z.base, z.base), "#aaa89d", "wall")
    oxide = b.spec["hall_roof"] == "oxide"
    paint(b, "sheet_roof", sdk.extrude(p, 0.23, eaves), "#99725e" if oxide else "#8c9694", "roof")

    corners = np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]
    sides = np.roll(corners, -1, axis=0) - corners
    along = sides[np.argmax(np.linalg.norm(sides, axis=1))]
    length = np.linalg.norm(along)
    along /= length
    across = np.array([-along[1], along[0]])
    width = np.ptp(corners @ across)
    centre = corners.mean(axis=0)
    strips = []
    inset = p.buffer(-1.8)
    count = max(1, min(4, round(width / 14.0)))
    for k in range(count):
        mid = centre + across * width * ((k + 0.5) / count - 0.5)
        line = LineString([mid - along * length, mid + along * length])
        for segment in sdk_lines(line.intersection(inset)):
            if segment.length > 5:
                skylight = segment.buffer(0.65, cap_style="flat")
                strips.append(sdk.extrude(skylight, 0.25, eaves + 0.23))
    if strips:
        paint(b, "roof_lights", strips, "#b6c3be", "equipment")

    lit, dark, doors = [], [], []
    for i, edge in enumerate(sorted(z.edges(5.0, 0), key=lambda e: -e.length)[:16]):
        bays = max(1, round(edge.length / 7.8))
        pitch = edge.length / bays
        for k in range(bays):
            middle = (k + 0.5) * pitch
            half = 0.35 * pitch
            panes = lit if (seed + 3 * i + k) % 5 < 2 else dark
            panes.append(sdk.wall_panel(edge, middle - half, middle + half, eaves - 2.5, eaves - 0.6))
            if i == 0 and k % 3 == 0:
                door = min(2.6, half)
                doors.append(sdk.wall_panel(edge, middle - door, middle + door, z.base + 0.1, z.base + 4.6))
    for name, meshes, colour, semantic in (
        ("clerestories", lit, "#849e9e", "window"),
        ("closed_bays", dark, "#576766", "structure"),
        ("loading_doors", doors, "#717975", "door"),
    ):
        if meshes:
            paint(b, name, meshes, colour, semantic)


def build_frontage(b, seed, style):
    depth = b.spec["site"].get("footing_depth", 0)
    if depth > 0:
        paint(b, "terrain_footing", sdk.extrude(b.footprint, depth, -depth), "#887e70", "structure")
    if style == "district":
        recipe_district(b, seed, b.spec["archetype"])
        return
    if style == "factory_hall":
        for z in b.zones.values():
            factory_hall(b, z, seed)
        return
    if style == "podium":
        for z in b.zones.values():
            hillside_podium(b, z)
        return
    if style == "house":
        recipe_district(b, seed, "tenement")
        return
    if style in ("housing", "office"):
        recipe_district(
            b, seed, "office_tower" if style == "office" else "residential_tower"
        )
        for z in b.zones.values():
            if z.height > 19:
                tower_details(b, z, style == "office")
        return
    for z in b.zones.values():
        if style == "temple":
            temple_house(b, z)
        elif style == "warehouse" or (style == "oldstreet" and z.height < 33):
            street_house(b, z, seed, style == "warehouse")
        else:
            mall(b, z)
