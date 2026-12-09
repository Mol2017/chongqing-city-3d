"""睿陵陈列馆。局部横轴向东偏南，正门对准公园西侧入馆步道。"""
import math
import numpy as np
from cityagent.sdk import Building, Polygon, beam, cylinder, extrude, wall_panel
from cityagent.skills.trad_roofs import add_tile_roof

ANGLE = math.atan2(-.245, .969)
U = np.array([math.cos(ANGLE), math.sin(ANGLE)])
V = np.array([-U[1], U[0]])


def xy(u, v):
    return U * u + V * v


def rect(x0, x1, y0, y1):
    return Polygon([xy(u, v) for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def build_building(spec):
    b = Building(spec)
    b.add('stone_plinth', extrude(b.footprint, 6.95, -5.25), (151, 145, 129), 'structure')
    jade, ridge, timber = (.134, .272, .255), (.224, .378, .308), (.255, .144, .105)
    main = rect(-10.45, 12.5, -14.86, 14.86)
    west = rect(-16.04, -10.42, -9.08, 9.08)
    east = rect(12.45, 17.32, -4.4, 4.4)
    walls = [('main', main, 8.85, 3.22), ('west', west, 6.45, 1.75), ('east', east, 4.5, 1.25)]
    windows, lattice, bands = [], [], []
    for name, plan, cornice, rise in walls:
        b.add(name + '_vermilion', extrude(plan, cornice - 1.7, 1.7), (176, 81, 54), 'wall')
        zone = b.add_zone(name + '_hall', plan, 1.7, cornice, levels=1)
        add_tile_roof(b, zone.name, form='hip_gable', rise=rise, overhang=1.0, upturn=.43,
                      detail=1, tile=jade, ridge=ridge, eave=timber, name=name + '_roof')
        for edge in zone.edges():
            bands.append(beam(edge.point(0, cornice - .36, .07),
                              edge.point(edge.length, cornice - .36, .07), .34, .25))
            for mid in np.arange(2.25, edge.length - .65, 4.35):
                for z in ([2.65, 6.12] if name == 'main' else [2.65]):
                    if name == 'west' and edge.normal @ -U > .95 and abs(edge.point(mid)[:2] @ V) < 3.25:
                        continue
                    windows.append(wall_panel(edge, mid - .87, mid + .87, z, z + 1.5, .04))
                    for delta in (-.72, -.35, 0, .35, .72):
                        lattice.append(beam(edge.point(mid + delta, z, .09), edge.point(mid + delta, z + 1.5, .09), .055))
                    lattice.append(beam(edge.point(mid - .88, z + .75, .10), edge.point(mid + .88, z + .75, .10), .10))
    b.add('screen_windows', windows, (41, 74, 68), 'window')
    b.add('teal_lattice', lattice, (62, 112, 98), 'structure')
    b.add('painted_beams', bands, (45, 105, 99), 'structure')
    steps, balusters = [], []
    for j in range(8):
        front = -22.5 + j * .56
        steps.append(extrude(rect(front, -15.1, -3.8, 3.8), .22, j * .21))
    for side in (-1, 1):
        v = side * 3.82
        for u in (-22.4, -20.16, -17.92, -16.0):
            z = max(.2, (u + 22.4) * .275)
            balusters.append(cylinder(.17, .95, 8, [*xy(u, v), z]))
        for h in (.62, 1.00):
            balusters.append(beam([*xy(-22.4, v), .2 + h], [*xy(-16., v), 1.76 + h], .21, .16))
    b.add('entry_steps', steps, (185, 181, 164), 'floor')
    b.add('stone_balustrade', balusters, (214, 209, 186), 'balcony')
    portico = b.add_zone('gate_hood', rect(-18.45, -14.75, -3.9, 3.9), 1.68, 5.58, levels=1)
    add_tile_roof(b, portico.name, form='hip_gable', rise=1.25, overhang=.86, upturn=.74,
                  detail=2, tile=jade, ridge=ridge, eave=(.28, .44, .38), name='gate_roof')
    b.add('red_gate_columns', [cylinder(.20, 3.96, 12, [*xy(-17.96, v), 1.65])
                               for v in (-3.15, 3.15)], (102, 52, 40), 'column')
    b.add('gate_opening', extrude(rect(-16.11, -15.95, -2.65, 2.65), 3.15, 1.67), (50, 49, 42), 'door')
    b.add('gate_tablet', extrude(rect(-18.34, -17.92, -2.65, 2.65), .93, 4.53), (39, 56, 51), 'sign')
    b.lettering = [dict(text='明玉珍皇帝陵', at=[*xy(-18.37, 0), 5.02], normal=(-U).tolist(),
                        width=4.85, height=.78, ink='#f4d393', inkGlow=.30, typeface='serif')]
    b.add('gate_lanterns', [cylinder(.23, .47, 10, [*xy(-17.95, v), 4.35])
                            for v in (-3.1, 3.1)], (236, 197, 131), 'ornament')
    b.facade_lamps = [[*xy(-18.55, v), 4.55, 13.] for v in (-3.1, 3.1)]
    return b


def run_tests(b):
    assert b.parts['main_roof_tiles'].mesh.bounds[1][2] > b.parts['west_roof_tiles'].mesh.bounds[1][2] + 3
    door = b.parts['gate_opening'].mesh.centroid[:2]
    assert door @ -U > 15 and abs(door @ V) < .1
    assert b.lettering[0]['normal'][0] < -.95 and b.storey_count == 2
