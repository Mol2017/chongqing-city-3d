"""江北嘴西南证券总部。塔楼的石材正立面与两侧玻璃墙分开建造。"""
import numpy as np
from cityagent.sdk import (Building, Polygon, beam, cylinder, extrude, place_on_wall,
                           rotate, wall_panel, wall_slab)

RIVER = np.array([-.552, -.834])


def cornice(poly, z, height, depth):
    return extrude(poly.buffer(depth, join_style=2), height, z)


def facade_grid(b, tower):
    openings, blue, mullions, pilasters, lintels = [], [], [], [], []
    edges = tower.edges(min_length=25, simplify=.28)
    for edge in edges:
        width = edge.length
        if abs(edge.normal @ RIVER) < .65:
            blue.append(wall_panel(edge, 1.25, width - 1.25, 4.6, 184.8))
            for u in np.linspace(1.25, width - 1.25, 16):
                mullions.append(wall_slab(edge, u - .075, u + .075, 4.5, 185, .1))
            for s in tower.storeys[:-2]:
                lintels.append(wall_slab(edge, 1.2, width - 1.2, s.z1 - .19, s.z1 + .12, .1))
        else:
            middle = width / 2
            blue.append(wall_panel(edge, middle - 1.27, middle + 1.27, 5, 186.75, .11))
            for lo, hi in ((1.45, middle - 1.7), (middle + 1.7, width - 1.45)):
                cuts = np.linspace(lo, hi, 7)
                for u in cuts:
                    pilasters.append(wall_slab(edge, u - .19, u + .19, 5, 188.6, .23))
                for left, right in zip(cuts[:-1], cuts[1:]):
                    for s in tower.storeys[:-2]:
                        openings.append(wall_panel(edge, left + .24, right - .24, s.z0 + 1.05, s.z1 - .69))
                for crown_z in (39.5, 88.8, 137.6, 184.3):
                    lintels.append(wall_slab(edge, lo - .5, hi + .5, crown_z, crown_z + .67, .36))
        for u in (.46, width - .46):
            pilasters.append(wall_slab(edge, u - .39, u + .39, 4.5, 189.2, .36))
    b.add('tower_window_bays', openings, (76, 103, 108), 'window')
    b.add('blue_glass_channels', blue, (80, 117, 138), 'glass')
    b.add('stone_pilasters', pilasters, (198, 183, 155), 'column')
    b.add('glass_mullions', mullions, (119, 136, 141), 'structure')
    b.add('floor_lintels', lintels, (160, 157, 143), 'structure')


def river_portico(b, wing):
    face = max(wing.edges(min_length=22), key=lambda e: e.normal @ RIVER)
    half = min(18.5, .38 * face.length)
    mid = face.length / 2
    b.add('portico_steps', [place_on_wall(
        extrude(Polygon([(-half-1.2,-3.85+j*.47),(half+1.2,-3.85+j*.47),
                         (half+1.2,.4),(-half-1.2,.4)]), .26, -3.36+j*.24), face, mid, 0)
        for j in range(7)], (163, 157, 144), 'floor')
    cols = []
    for u in np.linspace(mid - half + .95, mid + half - .95, 8):
        x, y = face.point(u, 0, 1.46)[:2]
        cols += [cylinder(.98, .90, 16, [x, y, -1.84]),
                 cylinder(.73, 15.63, 20, [x, y, -.97]),
                 cylinder(1.0, .86, 16, [x, y, 14.6])]
    b.add('river_colonnade', cols, (207, 194, 166), 'column')
    b.add('portico_entablature', wall_slab(face, mid-half-.77, mid+half+.77, 15.4, 17.14, 2.72), (192, 177, 152), 'ornament')
    # A solid triangular pediment, with a separate recessed field and projecting cornice.
    def tympanum(span, spring, peak, depth, out):
        profile = Polygon([(-span, spring), (span, spring), (0, peak)])
        return place_on_wall(rotate(extrude(profile, depth), 90, (1,0,0)), face, mid, 0, out)
    b.add('portico_pediment', tympanum(half+.66, 17.12, 23.12, 2.42, .06), (187, 174, 150), 'wall')
    b.add('pediment_field', tympanum(half-1.28, 17.68, 22.45, .12, 2.47), (162, 152, 132), 'ornament')
    corners = [face.point(mid-half-.75,17.2,2.58), face.point(mid,23.17,2.58), face.point(mid+half+.75,17.2,2.58)]
    b.add('pediment_coping', [beam(a, c, .48, .57) for a,c in zip(corners,corners[1:])], (220, 203, 172), 'ornament')
    doors = []
    for u in np.linspace(mid - half + 1.45, mid + half - 1.45, 13):
        doors.append(wall_panel(face, u-.91, u+.91, -1.68, 13.8, .06))
    b.add('portico_glass', doors, (63, 82, 77), 'glass')


def build_building(spec):
    b = Building(spec)
    tower, wing = b.zone('tower'), b.zone('podium')
    b.add('tower_ashlar', extrude(tower.polygon, 188.6, 0), (185, 170, 145), 'wall')
    b.add('podium_ashlar', extrude(wing.polygon, 23.25, wing.base), (184, 169, 146), 'wall')
    facade_grid(b, tower)
    b.add('podium_stringcourses', [cornice(wing.polygon, z, thick, out) for z, thick, out in
                                  ((.3,.6,.26),(15.3,.58,.38),(19.82,.72,.52))], (211, 197, 171), 'floor')
    side_windows = []
    for edge in wing.edges(min_length=8):
        if edge.normal @ RIVER > .92:
            continue
        for mid in np.arange(2.5, edge.length-1, 4):
            for z in (1.55, 6.95, 12.35, 16.7):
                side_windows.append(wall_panel(edge, mid-1.1, mid+1.1, z, z+2.36))
    b.add('podium_windows', side_windows, (86, 102, 99), 'window')
    river_portico(b, wing)
    crown = tower.inset(1.15)
    b.add('crown_attic', extrude(crown, 7.7, 188.60), (169, 159, 142), 'wall')
    b.add('crown_cornices', [cornice(tower.polygon,187.7,.92,.45),cornice(crown,195.85,.65,.44)], (208, 197, 178), 'roof')
    crown_wall = crown.difference(crown.buffer(-.56,join_style=2))
    b.add('recessed_roof', extrude(crown_wall,2.1,196.5), (183, 180, 166), 'roof')
    b.add('equipment_screen', extrude(tower.inset(6.9),1.75,196.32), (126, 132, 128), 'equipment')
    b.add('crown_vents', [wall_panel(e, m-.61, m+.61,190.4,193.6,-1.07)
                         for e in tower.edges(min_length=25) for m in np.arange(2.6,e.length-1,3.1)
                         if abs(m - e.length / 2) > 9], (75,79,76), 'ornament')
    face = max(tower.edges(min_length=25), key=lambda e:e.normal @ RIVER)
    # Crown is inset from the high-rise facade by 1.15 m.
    at = face.point(face.length/2, 192.1, -1.02)
    b.lettering = [dict(text='西南证券', at=at.tolist(), normal=face.normal.tolist(),
                        width=17.8, height=3.25, ink='#bf2927', inkGlow=.54)]
    return b


def run_tests(b):
    assert abs(b.bounds()[1][2]-198.6)<.01 and b.storey_count==39
    assert b.lettering[0]['normal'] @ RIVER > .98
    assert len(b.parts['tower_window_bays'].mesh.faces) >= 1500
    assert b.parts['portico_pediment'].mesh.bounds[1][2] > 23
