"""南山一棵树观景阁。地图上的不对称弧形大厅与东南侧交通核共用底座。"""
import numpy as np
from cityagent.sdk import Building, Polygon, beam, extrude, loft


def rounded_outline(points):
    ring = np.asarray(points, dtype=float)
    for _ in range(2):
        following = np.roll(ring, -1, axis=0)
        ring = np.stack((.75 * ring + .25 * following, .25 * ring + .75 * following), axis=1).reshape(-1, 2)
    return ring


def build_building(spec):
    b = Building(spec)
    points = np.array(spec['site']['footprint']['outer'])
    rim = rounded_outline(points[[0, 1, 2, 3, 4, 12, 13, 14, 15, 16, 17]])
    center = np.array(Polygon(rim).centroid.coords[0])

    def section(scale):
        return center + (rim - center) * scale

    def band(bottom, low, top, high):
        return loft([(section(low), bottom), (section(high), top)])

    b.add('hillside_base', extrude(b.footprint, 5.5, -1.6), (188, 183, 171), 'wall')
    # The six viewing levels flare towards the open roof deck.
    windows, fascias, reveals, lights, mullions = [], [], [], [], []
    for level in range(6):
        base = 3.9 + 3.64 * level
        low, high = .66 + level * .069, .66 + (level + 1) * .069
        windows.append(band(base + .32, low, base + 2.42, high - .022))
        fascias.append(band(base + 2.42, high - .012, base + 3.64, high + .013))
        reveals.append(band(base, low - .004, base + .32, low))
        lights.append(band(base + 2.35, high - .018, base + 2.45, high - .007))
        for p, q in zip(section(low)[::2], section(high - .022)[::2]):
            mullions.append(beam([*p, base + .3], [*q, base + 2.44], .105, .095))
    b.add('panorama_windows', windows, (112, 146, 152), 'glass')
    b.add('silver_spandrels', fascias, (181, 188, 183), 'wall')
    b.add('shadow_reveals', reveals, (72, 82, 81), 'structure')
    b.add('window_mullions', mullions, (67, 79, 78), 'structure')
    b.add('panorama_light', lights, (230, 226, 209), 'ornament')
    ring = section(1.087)
    b.add('roof_deck', extrude(Polygon(ring), .33, 25.72), (170, 171, 162), 'floor')
    rail = []
    for i, p in enumerate(ring):
        q = ring[(i + 1) % len(ring)]
        rail.append(beam([*p, 27.15], [*q, 27.15], .11))
        rail.append(beam([*p, 26.52], [*q, 26.52], .065))
        if i % 2 == 0:
            rail.append(beam([*p, 26.02], [*p, 27.15], .09))
    b.add('roof_rail', rail, (142, 148, 142), 'balcony')
    shaft = Polygon(points[[5, 6, 7, 8, 9, 10, 11]]).buffer(-.22, join_style=2)
    b.add('lift_shaft', extrude(shaft, 21.85, 3.85), (154, 158, 148), 'wall')
    link = Polygon(points[[4, 5, 11, 12]])
    b.add('gallery_link', extrude(link, 21.8, 3.85), (127, 141, 139), 'wall')
    b.add('lift_head', extrude(shaft.buffer(-.56, join_style=2), 3.1, 25.70), (172, 177, 169), 'equipment')
    return b


def run_tests(b):
    windows = b.parts['panorama_windows'].mesh
    bottom = windows.vertices[windows.vertices[:, 2] < 4.4, 0]
    top = windows.vertices[windows.vertices[:, 2] > 24, 0]
    assert np.ptp(top) > np.ptp(bottom) * 1.42
    assert b.storey_count == 6 and abs(b.bounds()[1][2] - 28.8) < .01
