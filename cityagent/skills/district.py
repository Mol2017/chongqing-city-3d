"""City-scale facade and roof recipes. The mapped footprint, height and storeys drive the mesh."""
from dataclasses import dataclass
import math

import numpy as np

from cityagent import sdk


@dataclass(frozen=True)
class Facade:
    walls: tuple
    glass: str
    roof: str
    bay: float         # typical spacing of vertical window groups
    glazed: float      # fraction of a bay that is glass
    sill: float        # fraction of the storey below a window


HOUSING = Facade(("#c5b39f", "#b6aca1", "#c8bda7", "#aea69f"), "#526c76", "#938e83", 6.2, .62, .24)
WALKUP = Facade(("#b49c87", "#ae9182", "#bba995", "#adaba2"), "#4e6568", "#817a73", 4.2, .55, .31)
OFFICE = Facade(("#8299a4", "#79959b", "#80909e", "#aca9a1"), "#395c70", "#69797c", 10, .91, .10)
SHOPS = Facade(("#c1a993", "#c4b8a5", "#af9c8d"), "#536f73", "#898780", 6.5, .78, .20)
PUBLIC = Facade(("#c7b8a3", "#b6b1a5", "#b39585"), "#617b83", "#898f8c", 5.0, .64, .24)
TILED = Facade(("#b7a18a", "#ae9780", "#bcb09a"), "#66584a", "#555951", 4.0, .45, .27)
UTILITY = Facade(("#a5a8a2", "#a4a3a0", "#a3b1b1"), "#677f83", "#718387", 10, .50, .39)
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
    wall = sdk.hex_color(style.walls[seed % len(style.walls)])
    glass, roof = sdk.hex_color(style.glass), sdk.hex_color(style.roof)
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
        windows, accents = [], []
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
            windows.append(_panels(edge, centres-half, centres+half, lows, highs, .10))
            if style is HOUSING and i < 4 and count >= 2:
                # A vertical stack of projecting balcony parapets recessed between window bays.
                j = seed % 2
                for s in levels[1:]:
                    length = bay * .60
                    accents.append(sdk.wall_slab(edge, centres[j]-length/2, centres[j]+length/2,
                                                 s.z0, s.z0 + min(.95, s.height*.3), .78))
            if style is OFFICE and i < 6:
                accents.append(_panels(edge, [.3], [.60], [zone.base], [eaves], .12))
        b.add(zone.name + "_glazing", windows, glass, "window")
        if accents:
            b.add(zone.name + "_trim", accents, accent, "balcony" if style is HOUSING else "structure")

        if not pitched and zone.top == b.height and zone.height > 11 and poly.area > 90:
            # Anchor the stair head inside even a concave plan or a roof with a courtyard.
            centre = poly.representative_point()
            radius = min(centre.distance(poly.boundary) * .65, 4.3)
            if radius > .9:
                height = min(2.7, zone.height * .08)
                b.add(zone.name + "_stairhead", sdk.box(radius*1.45, radius, height,
                      (centre.x, centre.y, zone.top + height/2)), roof, "equipment")
