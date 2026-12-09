"""Three office towers and their common retail podium on the A02 parcel in Jiangbeizui."""
import numpy as np

from cityagent.sdk import Building, extrude, hex_color, wall_panel, wall_slab


def build_building(spec):
    b = Building(spec)
    podium = b.zone("podium")
    b.add("stone_plinth", extrude(podium.polygon, podium.height + 4, -4), hex_color("#968c79"), "wall")
    shopfronts, canopies, piers = [], [], []
    for edge in podium.edges(6):
        count = max(1, round(edge.length / 6))
        for left, right in zip(np.linspace(0, edge.length, count + 1)[:-1],
                               np.linspace(0, edge.length, count + 1)[1:]):
            for floor in podium.storeys:
                shopfronts.append(wall_panel(edge, left + .40, right - .40, floor.z0 + .38, floor.z1 - .54, .07))
            piers.append(wall_slab(edge, left + .08, left + .42, 0, podium.top, .32))
        canopies.append(wall_slab(edge, .2, edge.length - .2, 4.15, 4.44, 1.55))
    b.add("podium_storefront", shopfronts, hex_color("#657a75"), "glass")
    b.add("podium_pilasters", piers, hex_color("#bcaf97"), "wall")
    b.add("entry_canopies", canopies, hex_color("#827e72"), "structure")

    for name in ("northwest", "northeast", "south"):
        z = b.zone(name)
        screen = z.top - 2.4
        b.add(name + "_glass", extrude(z.polygon, screen - z.base, z.base), hex_color("#526e7e"), "glass")
        fins, bands = [], []
        for edge in z.edges(5):
            for s in np.linspace(.45, edge.length - .45, max(2, round(edge.length / 3.0))):
                fins.append(wall_slab(edge, s - .10, s + .10, z.base, screen, .33))
            for floor in z.storeys[:-1]:
                bands.append(wall_slab(edge, .02, edge.length - .02, floor.z1 - .28, floor.z1, .19))
        b.add(name + "_sunshades", fins, hex_color("#abb7b9"), "ornament")
        b.add(name + "_spandrels", bands, hex_color("#788a91"), "wall")
        # An open roof screen surrounds the setback service penthouse.
        band = z.polygon.difference(z.polygon.buffer(-.42, join_style="mitre"))
        b.add(name + "_roof_screen", extrude(band, 2.4, screen), hex_color("#99a7aa"), "structure")
        b.add(name + "_penthouse", extrude(z.polygon.buffer(-4.2, join_style="mitre"), 2.1, screen), hex_color("#758485"), "equipment")
    return b


def run_tests(b):
    podium = b.zone("podium")
    heights = []
    for name in ("northwest", "northeast", "south"):
        z = b.zone(name)
        assert podium.polygon.covers(z.polygon)
        assert abs(b.parts[name + "_roof_screen"].mesh.bounds[1, 2] - z.top) < .01
        heights.append(z.top)
    assert sorted(heights) == [134, 147, 188]
