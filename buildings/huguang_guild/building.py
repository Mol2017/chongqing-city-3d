"""东水门湖广会馆。各院使用独立的测绘轮廓、台地和檐高。"""
import numpy as np
from cityagent.sdk import (Building, Polygon, beam, cylinder, extrude, merge, mesh_from, oriented_box,
                           place_on_wall, rotate, trimesh, unary_union, wall_panel, wall_slab)
from cityagent.skills.trad_roofs import _zone_roof

GATE = 'hall_577'
# These are the courtyard centres in the site's metre frame.
COURTS = {'yuwang': np.array([49.1, 30.5]), 'qian': np.array([15.3, -49.9]),
          'guangdong': np.array([-13.8, -1.3])}
RIVER = np.array([.906, -.423])


def courtyard_surfaces(b, data):
    verts, faces = np.array(data['vertices']), np.array(data['faces'])
    paved = np.zeros(len(faces), dtype=bool)
    paved[data['paved']] = True
    b.add('court_paving', mesh_from(verts, faces[paved]), (157, 150, 134), 'ground')
    b.add('upper_gardens', mesh_from(verts, faces[~paved]), (114, 121, 93), 'ground')


def well_roof(polygon, eave, rise):
    """Hipped ranges around one or two open lightwells. Each slope rises away from both eaves."""
    envelope = polygon.buffer(.32, join_style=2)
    tiles, coping = [], []
    for i in range(4):
        outer = envelope.buffer(-.66*i, join_style=2)
        inner = envelope.buffer(-.66*(i+1), join_style=2) if i<3 else Polygon()
        band = outer.difference(inner)
        boundary = set()
        for part in ([inner] if inner.geom_type=='Polygon' else inner.geoms):
            if part.is_empty:
                continue
            for loop in (part.exterior, *part.interiors):
                boundary.update(tuple(np.round(pt,5)) for pt in loop.coords)
                if i==2:
                    for pt, end in zip(loop.coords,list(loop.coords)[1:]):
                        if np.linalg.norm(np.subtract(end,pt))>.12:
                            coping.append(beam([*pt,eave+rise],[*end,eave+rise],.14,.21))
        for part in ([band] if band.geom_type=='Polygon' else band.geoms):
            if part.area<.005:
                continue
            pts, faces = trimesh.creation.triangulate_polygon(part)
            heights = [eave+rise*min(1,(i+(tuple(np.round(pt,5)) in boundary))/3) for pt in pts]
            tiles.append(mesh_from(np.column_stack([pts,heights]),faces))
    lip = envelope.difference(envelope.buffer(-.14,join_style=2))
    return {'tiles':merge(tiles),'ridges':merge(coping),'eaves':extrude(lip,.22,eave-.2)}


def courtyard_stairs(b, data):
    # Distances along the river frontage and up its perpendicular are in site metres.
    along = np.array([.421, .907])
    across = np.array([.907, -.421])
    triangles = np.array(data['vertices'])[data['faces']]
    a, v, w = triangles[:, 0, :2], triangles[:, 1, :2]-triangles[:, 0, :2], triangles[:, 2, :2]-triangles[:, 0, :2]
    det = v[:, 0]*w[:, 1] - v[:, 1]*w[:, 0]

    def height(p):
        d = p-a
        u, t = (d[:, 0]*w[:, 1]-d[:, 1]*w[:, 0])/det, (v[:, 0]*d[:, 1]-v[:, 1]*d[:, 0])/det
        j = np.flatnonzero((u >= -1e-6) & (t >= -1e-6) & (u+t <= 1.000001))[0]
        return float(triangles[j, :, 2] @ [1-u[j]-t[j], u[j], t[j]])

    footprints = unary_union([z.polygon.buffer(.17) for z in b.zones.values()])
    treads, kerbs, screens, copings = [], [], [], []
    # Keep the three court axes open between the stage and facing hall.
    for station, half_width, high, low in ((47.0, 4.5, 27, 43.5), (-36.5, 3.2, 26, 46), (-7.6, 2.1, -13, -3)):
        cuts = np.linspace(high, low, 1 + round((low-high)/.65))
        for i, (r, end) in enumerate(zip(cuts,cuts[1:])):
            xy = [(station+u)*along + v*across for u,v in ((-half_width,r),(half_width,r),(half_width,end),(-half_width,end))]
            tread = Polygon(xy).difference(footprints)
            if tread.is_empty or tread.area<.1:
                continue
            elevations = [height(p) for p in xy]
            floor, top = min(elevations)-.14, max(elevations)+.08
            treads.append(extrude(tread, top-floor, floor))
            if i%4==0:
                for side in (-1,1):
                    point = (station+side*(half_width+.12))*along+r*across
                    kerbs.append(cylinder(.18,.52,8,[*point,height(point)-.05]))
    # Low screen walls close gaps between mapped river-facing ranges. Small side entrances stay open.
    for start, end, inset in ((-42.5,-38.7,64.8),(-35.9,-30.1,56.5),(21.5,26.2,54.7)):
        coords = np.linspace(start,end,1+round((end-start)/1.65))
        for l,r in zip(coords,coords[1:]):
            pts = [u*along+v*across for u,v in ((l,inset),(r,inset),(r,inset+.37),(l,inset+.37))]
            z = min(height(pts[0]),height(pts[1]))-.16
            top = max(height(pts[0]),height(pts[1]))+2.45
            screens.append(extrude(Polygon(pts),top-z,z))
            copings.append(beam([*(l*along+(inset+.18)*across),top],[*(r*along+(inset+.18)*across),top],.28,.59))
    b.add('court_stairs',treads,(171,163,144),'floor')
    b.add('stair_posts',kerbs,(143,137,121),'ornament')
    b.add('court_screens',screens,(211,153,65),'wall')
    b.add('screen_coping',copings,(94,94,83),'roof')


def stepped_gable(edge, eave, rise, group):
    """A solid fire wall with its own stone coping, running across a roof end."""
    w = edge.length
    if group == 'guangdong':
        profile = [(0,.20),(.07,.20),(.07,.4),(.26,.4),(.26,.73),(.42,.73),
                   (.42,1.06),(.58,1.06),(.58,.73),(.74,.73),(.74,.4),(.93,.4),(.93,.20),(1,.20)]
    else:
        profile = [(0,.22),(.035,.37),(.07,.36),(.09,.24),(.19,.3),(.29,.49),(.36,.72),
                   (.41,.84),(.445,.86),(.46,1.06),(.50,1.13),(.54,1.06),(.555,.86),
                   (.59,.84),(.64,.72),(.71,.49),(.81,.30),(.91,.24),(.93,.36),(.965,.37),(1,.22)]
    line = [(x*w, eave+.32+rise*h) for x,h in profile]
    section = Polygon([(0,eave-.28),(w,eave-.28),*reversed(line)])
    wall = place_on_wall(rotate(extrude(section,.35),90,(1,0,0)),edge,0,0,.08)
    caps = [beam(edge.point(x,z,.28),edge.point(y,h,.28),.31,.46)
            for (x,z),(y,h) in zip(line,line[1:])]
    return wall, caps


def add_court_arcade(edge, base, eave, columns, beams, doors):
    count = max(2, round((edge.length-1.1)/3.35))
    marks = np.linspace(.55,edge.length-.55,count+1)
    for u in marks:
        pos = edge.point(u,base,.53)
        columns.append(cylinder(.17,eave-base-.38,10,pos))
    beams.append(beam(edge.point(.21,eave-.51,.49),edge.point(edge.length-.21,eave-.51,.49),.34,.32))
    for l,r in zip(marks[:-1],marks[1:]):
        span = min((r-l)*.37,1.1)
        middle = (l+r)/2
        doors.append(wall_panel(edge,middle-span,middle+span,base+.12,eave-.77,.055))
        for step in (-.30,.30):
            beams.append(beam(edge.point(middle+span*step,base+.12,.115),
                              edge.point(middle+span*step,eave-.76,.115),.08))


def river_gate(b, zone, base, eave):
    east = max(zone.edges(min_length=18),key=lambda e:e.normal @ RIVER)
    mid = east.length * .52
    steps = [wall_slab(east,mid-4.3,mid+4.3,base-.15-.20*j,base+.07-.20*j,.5+.42*j)
             for j in range(8)]
    b.add('gate_stairs',steps,(159,155,144),'floor')
    b.add('gate_stone_posts',[wall_slab(east,mid+u-.25,mid+u+.25,base+.02,eave-.26,.38)
                              for u in (-4.15,-2.26,2.26,4.15)],(108,105,95),'column')
    b.facade_lamps = [[*east.point(mid+u,eave-.85,.85),13.] for u in (-4.13,4.13)]
    b.add('gate_door',wall_panel(east,mid-2.08,mid+2.08,base+.02,eave-1.46,.08),(68,50,42),'door')
    b.add('gate_tablet',wall_slab(east,mid-3.12,mid+3.12,eave-1.42,eave-.38,.37),(67,67,58),'sign')
    b.lettering = [dict(text='湖广会馆',at=east.point(mid,eave-.89,.40).tolist(),normal=east.normal.tolist(),
                        width=5.56,height=.88,ink='#e4ca96',inkGlow=.23,typeface='serif')]


def build_building(spec):
    b = Building(spec)
    grade = spec['site']['courtyard_grade']
    courtyard_surfaces(b,grade)
    courtyard_stairs(b,grade)
    footings, brick, saffron, annex, columns, timber, doors = [], [], [], [], [], [], []
    frames, windows, ridges, eaves, gables, caps, lanterns = [], [], [], [], [], [], []
    tiles = {'yuwang':[], 'qian':[], 'guangdong':[], 'service':[]}
    for row in spec['massing']:
        name, group = row['name'], row['group']
        z = b.zone(name)
        base, eave, rise = z.base, row['eave'], row['rise']
        footings.append(extrude(z.polygon.buffer(.18,join_style=2),base-row['foundation']+.24,row['foundation']))
        (annex if group=='service' else saffron).append(extrude(z.polygon,eave-base-.08,base+.10))
        small = group=='service' or z.polygon.area<86
        _, length, width, ang = oriented_box(z.polygon)
        if z.polygon.interiors:
            roof = well_roof(z.polygon,eave,rise)
        else:
            roof, _ = _zone_roof(z.polygon,eave,'gable' if group!='service' else 'hip',.3,rise,
                                 .39 if small else .76,.12 if small else .45,1.28,0 if small else 1,'auto',
                                 ridge_size=.20 if small else .29)
        tiles[group].append(roof['tiles'])
        ridges.append(roof['ridges'])
        eaves.append(roof['eaves'])
        if 'gables' in roof:
            (annex if group=='service' else saffron).append(roof['gables'])
        edges = z.edges(min_length=3)
        if group in COURTS:
            court = COURTS[group]
            def score(edge):
                v = court-edge.point(edge.length/2)[:2]
                return edge.normal @ v/max(.01,np.linalg.norm(v)) + .16*min(1,edge.length/width)
            arcade = max(edges,key=score)
            if not small and np.linalg.norm(court-z.polygon.centroid.coords[0])<46 and name!=GATE:
                add_court_arcade(arcade,base+.18,eave,columns,timber,doors)
                for u in np.arange(1.4,arcade.length-.7,6.8):
                    lanterns.append(cylinder(.19,.38,8,arcade.point(u,eave-.93,.53)))
        long_axis = np.array([np.cos(np.radians(ang)),np.sin(np.radians(ang))])
        for edge in edges:
            if not small and abs(edge.normal @ long_axis)>.92 and .7*width<edge.length<1.22*width:
                side, coping = stepped_gable(edge,eave,rise,group)
                gables.append(side)
                caps.extend(coping)
            if edge.length<4.2:
                continue
            for u in np.arange(2.05,edge.length-1.0,4.50):
                if name==GATE and edge.length>30 and abs(u-edge.length*.52)<4.7:
                    continue
                sill = base + (2.48 if eave-base>5.25 else 1.95)
                windows.append(wall_panel(edge,u-.41,u+.41,sill,sill+.92,.06))
                frames.append(wall_slab(edge,u-.52,u+.52,sill-.11,sill+.02,.125))
        if group!='service':
            brick.append(extrude(z.polygon.buffer(.05,join_style=2),.48,base+.13))
        if name==GATE:
            river_gate(b,z,base,eave)
    b.add('terrace_stone',footings,(138,131,115),'structure')
    b.add('brick_socles',brick,(107,99,84),'wall')
    b.add('ochre_walls',saffron,(215,157,71),'wall')
    b.add('service_walls',annex,(188,165,122),'wall')
    for group,color in [('qian',(68,71,71)),('yuwang',(72,76,77)),('guangdong',(80,80,75)),('service',(88,90,83))]:
        b.add(group+'_grey_tiles',tiles[group],color,'roof')
    b.add('ridge_tiles',ridges,(108,106,94),'roof')
    b.add('timber_eaves',eaves,(90,66,45),'roof')
    b.add('fire_gables',gables,(225,170,80),'wall')
    b.add('firewall_coping',caps,(92,92,84),'roof')
    b.add('stage_columns',columns,(111,54,38),'column')
    b.add('arcade_beams',timber,(103,58,39),'structure')
    b.add('court_doors',doors,(66,44,31),'door')
    b.add('lattice_windows',windows,(63,57,44),'window')
    b.add('window_sills',frames,(155,132,96),'ornament')
    b.add('court_lanterns',lanterns,(227,170,98),'ornament')
    for name in ('hall_576','hall_582','hall_595'):
        z = b.zone(name)
        boundary = max(z.edges(min_length=5),key=lambda edge:edge.normal @ RIVER)
        for u in (.23,.77):
            b.facade_lamps.append([*boundary.point(u*boundary.length,z.base+3.7,.91),13.])
    return b


def run_tests(b):
    assert len(b.zones)==36 and len({row['source_way'] for row in b.spec['massing']})==36
    assert sum(len(z.polygon.interiors) for z in b.zones.values())==7
    bases = [z.base for z in b.zones.values()]
    assert max(bases)-min(bases)>21
    roofs = unary_union([z.polygon for z in b.zones.values()])
    assert roofs.area < .65*b.footprint.area
    assert b.lettering[0]['normal'] @ RIVER > .95
