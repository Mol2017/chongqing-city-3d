"""Assemble the mapped riverside carriageways with terrain-supported verges and street furniture."""
import numpy as np
import trimesh
from shapely.geometry import Point

from . import sdk

CORRIDORS = {
    "南滨路": "南滨路", "Nanbin Road": "南滨路", "Nanbin Road (South Bank Road)": "南滨路",
    "北滨一路": "北滨一路", "北滨二路": "北滨二路", "Beibin 2nd Road": "北滨二路",
    "嘉陵江滨江路": "嘉陵江滨江路", "长江滨江路": "长江滨江路",
    "Changjiang Binjiang Road": "长江滨江路", "Changbin Road": "长江滨江路",
}
ASPHALT = (.29, .31, .32)
PAVING = (.68, .65, .59)
STONE = (.55, .53, .48)
PAINT = (.82, .80, .70)
METAL = (.31, .34, .34)
LIGHT = (1., .79, .49)
LEAVES = [(0.29, .43, .32), (.36, .46, .29), (.26, .39, .32), (.39, .47, .32)]


def corridor(way):
    if way["kind"] == "road" and not way["tunnel"] and way["class"] in ("trunk", "primary", "secondary", "tertiary"):
        return CORRIDORS.get(way["name"])


def _strip(left, right):
    n = len(left)
    i = np.arange(n - 1)
    faces = np.vstack((np.column_stack((i, i+n, i+1+n)), np.column_stack((i, i+1+n, i+1))))
    return sdk.mesh_from(np.vstack((left, right)), faces)


def road_parts(g, way, line, obstacles, stats, ground_lights=None, river_lamps=None, traffic=None):
    """A cross-section in driving direction. Offset right is the outside of a mapped one-way road."""
    parts = []
    # Preserve every mapped bend. Short segments drape markings and curbs over the same surface.
    xy = np.asarray(line.segmentize(5.0).coords)
    ds = np.linalg.norm(np.diff(xy, axis=0), axis=1)
    xy = xy[np.r_[True, ds > .01]]
    if len(xy) < 2:
        return parts
    lengths = np.r_[0., np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    directions = np.diff(xy, axis=0) / np.diff(lengths)[:, None]
    tangent = np.vstack((directions[0], directions[:-1] + directions[1:], directions[-1]))
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), 1e-9)
    right = np.column_stack((tangent[:, 1], -tangent[:, 0]))
    lanes = int(np.clip(way.get("lanes") or 2, 1, 6))
    half = lanes * 3.25 / 2 + .45
    sides = [1] if way.get("oneway") else [-1, 1]
    outer = half + 3.1

    def ground_at(offset):
        p = xy + offset * right
        return g.z(p[:, 0], p[:, 1])

    terrain = ground_at(0)
    z = np.maximum.reduce([terrain, ground_at(-half), ground_at(half)] + [ground_at(s * outer) for s in sides]) + .42
    if way["bridge"]:
        ends = np.maximum(z[[0, -1]], g.level + 8)
        z = np.maximum(z, np.interp(lengths, lengths[[0, -1]], ends))

    if traffic is not None:
        traffic.add(way, xy, z, right, 2*half, corridor(way))

    def edge(offset, above=0.):
        return np.column_stack((xy + right * offset, z + above))

    def strip(a, b, za, zb, color):
        parts.append((_strip(edge(a, za), edge(b, zb)), color, 0))

    lamps = {side: [] for side in sides}
    for side in sides:
        strip(side*half, side*outer, .17, .17, PAVING)
        strip(side*half, side*half, 0, .17, STONE)
    for side in (-1, 1):
        margin = side * (outer if side in sides else half)
        bottom = (z - 1.4) if way["bridge"] else (ground_at(margin) - .45)
        wall = _strip(edge(margin, .17 if side in sides else 0), np.column_stack((xy + right*margin, bottom)))
        parts.append((wall, STONE, 0))
        strip(side*(half-.38), side*(half-.23), .045, .045, PAINT)

    # Dashed lines use travelled distance, independent of OSM node spacing.
    dashes = []
    starts = np.arange(2., lengths[-1] - 2., 10.)
    ends = np.minimum(starts + 4, lengths[-1])
    for k in range(1, lanes):
        if not way.get("oneway") and k == lanes//2:
            continue
        offset = (k - lanes/2) * 3.25
        sides_of_line = [edge(offset + delta, .055) for delta in (-.10, .10)]
        def sample(points, distances):
            return np.column_stack([np.interp(distances, lengths, col) for col in points.T])
        a, b = sides_of_line
        if len(starts):
            verts = np.stack([sample(a, starts), sample(b, starts), sample(b, ends), sample(a, ends)], axis=1)
            faces = np.arange(len(starts))[:, None]*4 + np.array([0, 1, 2, 0, 2, 3])
            dashes.append(sdk.mesh_from(verts.reshape(-1, 3), faces.reshape(-1, 3)))
    if dashes:
        parts.append((sdk.merge(dashes), PAINT, 0))

    rng = np.random.default_rng(way["id"])
    foliage = trimesh.creation.icosphere(subdivisions=1)
    def at(distance, offset):
        return np.array([np.interp(distance, lengths, col) for col in edge(offset, .17).T])

    for side in sides:
        for dist in np.arange(14., lengths[-1] - 9., 31.):
            pos = at(dist, side*(half + 1.7))
            if len(obstacles.query(Point(pos[:2]).buffer(1.0), predicate="intersects")):
                continue
            # The pole stands on the pavement, its arm and luminaire project over the road.
            head = at(dist, side*(half - .35))
            head[2] = pos[2] + 8.2
            pole = sdk.cylinder(.17, 7.7, 6, base=pos)
            arm = sdk.beam(pos+[0, 0, 7.55], head, .19, .19)
            parts.append((sdk.merge([pole, arm]), METAL, 0))
            parts.append((sdk.box(1.15, .78, .35, head), LIGHT, .8))
            if river_lamps is not None:
                river_lamps.append((*head, "road"))
            lamps[side].append(dist)
            stats["lamps"] += 1
            if ground_lights is not None and not way["bridge"]:
                ground_lights.append(pos[:2])
        if way["bridge"]:
            for h in (.53, 1.02):
                strip(side*(outer-.23), side*(outer-.23), h, h+.12, METAL)
            for dist in np.arange(2., lengths[-1], 6.):
                p = at(dist, side*(outer-.23))
                parts.append((sdk.box(.14, .14, 1., p+[0, 0, .5]), METAL, 0))
            continue
        for dist in np.arange(9., lengths[-1] - 7., 17.):
            p = at(dist, side*(half + 2.2))
            if p[2] < g.level + 1. or len(obstacles.query(Point(p[:2]).buffer(3.1), predicate="intersects")):
                continue
            height = rng.uniform(4.8, 6.5)
            trunk = sdk.cylinder(.17, height*.63, 6, base=p)
            if 480 < p[0] < 1350 and 470 < p[1] < 2040:
                # The close views along Nanbin Road show the forks and irregular
                # outer crowns of the street trees on each side of the pavement.
                radius = rng.uniform(1.8,2.65)
                turn = rng.uniform(0,2*np.pi)
                branches=[trunk];leaf_tone=int(rng.integers(len(LEAVES)))
                for j in range(4):
                    a=turn+2.4*j
                    off=np.array([np.cos(a)*radius*.48,np.sin(a)*radius*.48,0.])
                    if not j:off[:]=0.
                    end=p+off+[0,0,height*(.77 if not j else .63)]
                    if j:branches.append(sdk.beam(p+[0,0,height*.42],end,.16,.17))
                    cluster=foliage.copy()
                    cluster.vertices *= rng.uniform(.88,1.10,(len(cluster.vertices),1))
                    cluster.apply_scale([radius*.74,radius*.70,height*(.27 if not j else .23)])
                    cluster.apply_translation(end)
                    parts.append((cluster,LEAVES[(leaf_tone+j%2)%len(LEAVES)],0))
                parts.append((sdk.merge(branches),(.37,.31,.24),0))
                stats["trees"]+=1
                continue
            crown = foliage.copy()
            radius = rng.uniform(1.8, 2.6)
            crown.apply_scale([radius*1.05, radius, height*.37])
            crown.apply_translation(p + [0, 0, height*.65])
            parts.append((trunk, (.37, .31, .24), 0))
            parts.append((crown, LEAVES[rng.integers(len(LEAVES))], 0))
            stats["trees"] += 1
    # Vertex light levels across the pavement approximate pools cast by the actual modelled lamps.
    # The continuous base material still reads as asphalt when the time switch selects daylight.
    offsets = np.linspace(-half, half, 5)
    light = np.full((len(offsets), len(lengths)), .035)
    for side, stations in lamps.items():
        if not stations:
            continue
        nearest = np.min(np.abs(lengths[:, None] - stations), axis=1)
        lateral = offsets - side*(half-.35)
        light += .36*np.exp(-(nearest[None, :]/8.3)**2 - (lateral[:, None]/7.5)**2)
    for i in range(len(offsets)-1):
        panel = _strip(edge(offsets[i]), edge(offsets[i+1]))
        parts.append((panel, ASPHALT, np.minimum(light[i:i+2].ravel(), .46)))
    if way["bridge"]:
        for dist in np.arange(28., lengths[-1]-5, 48.):
            p = at(dist, 0)
            base = float(g.z(*p[:2])[0]) - .3
            height = p[2]-base-1.2
            if height > 1:
                parts.append((sdk.box(2., 2., height, (*p[:2], base+height/2)), STONE, 0))
    return parts


STREET_LAMPS = {"motorway": 44., "trunk": 42., "primary": 36., "secondary": 34., "tertiary": 32.,
                "residential": 38., "motorway_link": 40., "trunk_link": 38., "primary_link": 36.,
                "secondary_link": 34.}


def street_lamps(way, pts, zs, width, obstacles, ground_lights, river_lamps=None):
    """Small fixtures and soft pavement pools on the other mapped urban streets."""
    spacing = STREET_LAMPS[way["class"]]
    along = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    run = along[-1]
    stations = np.arange(0.4*spacing, run-3., spacing)
    height = 5.2 if way["class"] == "residential" else 7.2
    fixtures, pools = [], []
    for j, dist in enumerate(stations):
        i = min(np.searchsorted(along, dist, side="right")-1, len(pts)-2)
        ds = along[i+1]-along[i]
        if ds < .01:
            continue
        t = (dist-along[i])/ds
        centre = (1-t)*pts[i]+t*pts[i+1]
        tangent = (pts[i+1]-pts[i])/ds
        side = 1 if (j+way["id"]) % 2 else -1
        normal = np.array([tangent[1],-tangent[0]])
        pos = centre + normal*side*(width/2-.18)
        if len(obstacles.query(Point(pos).buffer(.6), predicate="intersects")):
            continue
        z = (1-t)*zs[i]+t*zs[i+1]
        fixtures.append([*pos,z])
        if river_lamps is not None:
            river_lamps.append((*pos,z+height+.10,"street"))
        pools.append((dist, side))
        if not way["bridge"]:
            ground_lights.append(pos)
    # A two-edge ribbon retains the lateral falloff, without a second road surface.
    glow = np.full((2,len(along)), .017)
    for dist, side in pools:
        nearby = np.abs(along-dist) < spacing
        warm = .32*np.exp(-((along[nearby]-dist)/(spacing*.26))**2)
        glow[0,nearby] += warm*(1. if side == -1 else .47)
        glow[1,nearby] += warm*(1. if side == 1 else .47)
    if not fixtures:
        return [], glow.ravel()
    feet = np.asarray(fixtures)
    def boxes(size, above):
        unit = sdk.box(*size)
        positions = feet + [0,0,above]
        verts = (unit.vertices[None,:,:]+positions[:,None,:]).reshape(-1,3)
        faces = (unit.faces[None,:,:]+len(unit.vertices)*np.arange(len(feet))[:,None,None]).reshape(-1,3)
        return sdk.mesh_from(verts,faces)
    return [(boxes((.17,.17,height),height/2),METAL,0),
            (boxes((.75,.48,.22),height+.10), LIGHT,.8)], np.minimum(glow,.46).ravel()
