"""City-scale facade and roof recipes. The mapped footprint, height and storeys drive the mesh."""
from dataclasses import dataclass
import math

import numpy as np

from cityagent import sdk


@dataclass(frozen=True)
class Facade:
    walls: tuple
    glass: tuple
    roof: tuple
    bay: float         # typical spacing of vertical window groups
    glazed: float      # fraction of a bay that is glass
    sill: float        # fraction of the storey below a window


# Each swatch is a masonry / glazing / roof combination. Adjacent residential
# blocks often share one finish, with small differences between buildings.
HOUSING = Facade(("#baab93", "#b5aea0", "#b69b87", "#a8a6a0", "#b48c79"),
                 ("#586d70", "#586d7c", "#546361", "#567078", "#645f5b"),
                 ("#827f75", "#7d8080", "#8e7c69", "#7a7e80", "#857164"), 6.2, .62, .24)
WALKUP = Facade(("#af947d", "#aa8371", "#b4a48b", "#a3a297", "#a28d7c"),
                ("#536660", "#576365", "#61685c", "#566c71", "#52615e"),
                ("#796b5d", "#7a6256", "#7c7465", "#68716e", "#706763"), 4.2, .55, .31)
OFFICE = Facade(("#79909b", "#638185", "#84929d", "#a29e92"),
                ("#385c70", "#355e62", "#4a637b", "#526a73"),
                ("#65777d", "#5d7373", "#6a7782", "#797c77"), 10, .91, .10)
SHOPS = Facade(("#b39072", "#b4a188", "#aa9081", "#9e9b8c"),
               ("#536d72", "#5e7470", "#566771", "#526567"),
               ("#887664", "#847d72", "#7c7067", "#747870"), 6.5, .78, .20)
PUBLIC = Facade(("#bbae98", "#aaa89e", "#ad9081"), ("#60767a", "#5d7483", "#63706b"),
                ("#85877d", "#7b8280", "#82766b"), 5., .64, .24)
TILED = Facade(("#b7a18a", "#ad9580", "#bca88b"), ("#605248", "#5f5044", "#645b4f"),
               ("#575951", "#635950", "#575a58"), 4., .45, .27)
UTILITY = Facade(("#9ca19a", "#a29e97", "#99a6a5"), ("#657576", "#667274", "#667d81"),
                 ("#707c75", "#787770", "#697d80"), 10., .50, .39)
STYLES = {
    "residential_tower": HOUSING, "slab_block": HOUSING, "tenement": WALKUP,
    "office_tower": OFFICE, "hotel_tower": OFFICE, "mall_podium": SHOPS,
    "lowrise_shop": SHOPS, "midrise_commercial": SHOPS, "school": PUBLIC,
    "hospital": PUBLIC, "civic": PUBLIC, "heritage_western": PUBLIC,
    "temple": TILED, "heritage_chinese": TILED, "pavilion_small": TILED,
    "transport": UTILITY, "industrial": UTILITY,
}


def _panels(edge, starts, ends, lows, highs, depth):
    """One indexed mesh for all bays and floors of a wall."""
    starts, lows = np.meshgrid(starts, lows)
    ends, highs = np.meshgrid(ends, highs)
    along = np.stack([starts, ends, ends, starts], axis=-1).reshape(-1, 1)
    z = np.stack([lows, lows, highs, highs], axis=-1).ravel()
    xy = edge.origin + along * edge.direction + depth * edge.normal
    offsets = np.arange(0, len(z), 4)[:, None]
    faces = offsets + np.array([0, 1, 2, 0, 2, 3])
    return sdk.mesh_from(np.column_stack((xy, z)), faces.reshape(-1, 3))


def recipe_district(b, seed, archetype="generic"):
    """Build walls, glazing, residential balconies and roof details from one mapped building."""
    style = STYLES.get(archetype, PUBLIC)
    ox, oy = b.spec["site"]["origin"]
    block = (math.floor(ox / 120) * 73 + math.floor(oy / 120) * 137) % 211
    swatch = (block if seed % 4 else seed) % len(style.walls)
    value = .96 + ((seed >> 4) % 9) * .008
    wall = tuple(np.clip(np.array(sdk.hex_color(style.walls[swatch])) * value, 0, 1))
    glass, roof = sdk.hex_color(style.glass[swatch]), sdk.hex_color(style.roof[swatch])
    accent = np.clip(np.array(wall) * (0.79 if seed % 3 else 1.07), 0, 1)
    for zone in b.zones.values():
        if zone.height <= 0:
            continue
        poly = zone.polygon
        simple_roof = not poly.interiors and poly.convex_hull.area < poly.area * 1.3
        pitched = simple_roof and (style is TILED or (style is WALKUP and len(zone.storeys) <= 5 and seed % 3 == 0))
        roof_height = min(zone.height * .21, math.sqrt(poly.area) * .14, 4.2) if pitched else .26
        roof_height = min(roof_height, zone.height * .25)
        eaves = zone.top - roof_height
        b.add(zone.name + "_wall", sdk.extrude(poly, eaves - zone.base, zone.base), wall)
        roof_mesh = (sdk.hip_roof(poly, roof_height, eaves) if pitched
                     else sdk.extrude(poly, roof_height, eaves))
        b.add(zone.name + "_roof", roof_mesh, roof, "roof")

        # Limit subdivisions as a function of real footprint complexity and building height.
        # Long elevations keep their floor rhythm even when several bays share a glazing panel.
        edges = sorted(zone.edges(min_length=3.0, simplify=0), key=lambda e: -e.length)[:22]
        levels = [s for s in zone.storeys if min(s.z1, eaves) - s.z0 > .8]
        if not edges or not levels:
            continue
        windows, storefronts, accents = [], [], []
        perimeter = sum(edge.length for edge in edges)
        target = max(36, (160 if "bank" in b.spec else 460) // len(b.zones))
        pitch = max(style.bay, perimeter * len(levels) / target)
        lows = np.array([s.z0 + (min(s.z1, eaves) - s.z0) * style.sill for s in levels])
        highs = np.array([min(s.z1, eaves) - (min(s.z1, eaves) - s.z0) * .14 for s in levels])
        for i, edge in enumerate(edges):
            count = max(1, round(edge.length / pitch))
            bay = edge.length / count
            centres = (np.arange(count) + .5) * bay
            half = bay * style.glazed / 2
            street_front = style is SHOPS and i < 3
            if street_front:
                storefronts.append(_panels(edge, centres - half, centres + half, lows[:1], highs[:1], .10))
            start = 1 if street_front else 0
            if start < len(levels):
                windows.append(_panels(edge, centres-half, centres+half, lows[start:], highs[start:], .10))
            if style is HOUSING and i < 4 and count >= 2:
                # A vertical stack of projecting balcony parapets recessed between window bays.
                j = seed % 2
                for s in levels[1:]:
                    length = bay * .60
                    accents.append(sdk.wall_slab(edge, centres[j]-length/2, centres[j]+length/2,
                                                 s.z0, s.z0 + min(.95, s.height*.3), .78))
            if style is OFFICE and i < 6:
                accents.append(_panels(edge, [.3], [.60], [zone.base], [eaves], .12))
        if windows:
            b.add(zone.name + "_glazing", windows, glass, "window")
        if storefronts:
            b.add(zone.name + "_storefront", storefronts, glass, "glass")
        if accents:
            b.add(zone.name + "_trim", accents, accent, "balcony" if style is HOUSING else "structure")

        if style is OFFICE and zone.height > 55 and seed % 3 == 0 and zone.top == b.height:
            # A narrow roof fascia on selected commercial blocks catches the skyline light.
            trim = [sdk.wall_panel(e, 0, e.length, eaves-.38, eaves, .14) for e in edges]
            b.add(zone.name + "_cornice_lamp", trim, accent, "ornament")

        if not pitched and zone.top == b.height and zone.height > 11 and poly.area > 90:
            # Anchor the stair head inside even a concave plan or a roof with a courtyard.
            centre = poly.representative_point()
            radius = min(centre.distance(poly.boundary) * .65, 4.3)
            if radius > .9:
                height = min(2.7, zone.height * .08)
                b.add(zone.name + "_stairhead", sdk.box(radius*1.45, radius, height,
                      (centre.x, centre.y, zone.top + height/2)), roof, "equipment")
