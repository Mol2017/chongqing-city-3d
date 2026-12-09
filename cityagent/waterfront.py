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


def road_parts(g, profile, obstacles, stats, ground_lights, river_lamps, fixture_ceiling=None):
    """Finish the mapped waterfront carriageway on its shared road-graph profile."""
    parts = []
    way, xy, z = profile.way, profile.xy, profile.z
    right, lengths = profile.right, profile.along
    lanes = int(np.clip(way.get("lanes") or 2, 1, 6))
    half = profile.width / 2
    sides = [1] if way.get("oneway") else [-1, 1]
    outer = half + 3.1
    free = profile.free((lengths[:-1]+lengths[1:])/2)

    def ground_at(offset):
        p = xy + offset * right
        return g.z(p[:, 0], p[:, 1])

    def edge(offset, above=0.):
        return np.column_stack((xy + right * offset, z + above))

    def strip(a, b, za, zb, color):
        left, right_edge = edge(a,za), edge(b,zb)
        for run in profile.sections(free):
            parts.append((_strip(left[run],right_edge[run]),color,0))

    lamps = {side: [] for side in sides}
    for side in sides:
        if side in profile.kerb_ramps:
            from .street_crossings import kerb

            ss, height, clear = kerb(profile, side)
            lip = profile.point(ss, side * half, height)
            for run in profile.sections(clear):
                parts.append(
                    (
                        _strip(lip[run], profile.point(ss[run], side * outer, 0.17)),
                        PAVING,
                        0,
                    )
                )
                parts.append(
                    (_strip(profile.point(ss[run], side * half), lip[run]), STONE, 0)
                )
        else:
            strip(side * half, side * outer, 0.17, 0.17, PAVING)
            strip(side*half, side*half, 0, .17, STONE)
    for side in (-1, 1):
        margin = side * (outer if side in sides else half)
        bottom = (z - 1.4) if way["bridge"] else np.minimum(z-.25, ground_at(margin)-.45)
        wall = _strip(edge(margin, .17 if side in sides else 0), np.column_stack((xy + right*margin, bottom)))
        if free.all():
            parts.append((wall, STONE, 0))
        else:
            for run in profile.sections(free):
                parts.append((_strip(edge(margin,.17 if side in sides else 0)[run],
                                     np.column_stack((xy+right*margin,bottom))[run]),STONE,0))
        # End the edge paint at the actual pedestrian crossing.
        marks = (
            profile.paint_clear(lengths[:-1], lengths[1:])
            if profile.crossing_zones
            else free
        )
        for run in profile.sections(marks):
            parts.append((_strip(edge(side*(half-.38), .045)[run], edge(side*(half-.23), .045)[run]), PAINT, 0))

    rng = np.random.default_rng(way["id"])
    foliage = trimesh.creation.icosphere(subdivisions=1)
    def at(distance, offset):
        return np.array([np.interp(distance, lengths, col) for col in edge(offset, .17).T])

    for side in sides:
        for dist in np.arange(14., lengths[-1] - 9., 31.):
            if not profile.paint_clear(dist-1.1, dist+1.1):
                continue
            pos = at(dist, side*(half + 1.7))
            if len(obstacles.query(Point(pos[:2]).buffer(1.0), predicate="intersects")):
                continue
            # The pole stands on the pavement, its arm and luminaire project over the road.
            head = at(dist, side*(half - .35))
            height = 8.2
            if fixture_ceiling:
                height = min(height, min(fixture_ceiling(head, .8), fixture_ceiling(pos, .28)) - pos[2] - .20)
                if height < 3.0:
                    continue
            head[2] = pos[2] + height
            pole = sdk.cylinder(.17, height-.5, 6, base=pos)
            arm = sdk.beam(pos+[0, 0, height-.65], head, .19, .19)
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
                if not profile.free(dist):
                    continue
                p = at(dist, side*(outer-.23))
                parts.append((sdk.box(.14, .14, 1., p+[0, 0, .5]), METAL, 0))
            continue
        for dist in np.arange(9., lengths[-1] - 7., 17.):
            if not profile.paint_clear(dist-2.1, dist+2.1):
                continue
            p = at(dist, side*(half + 2.2))
            if p[2] < g.level + 1. or len(obstacles.query(Point(p[:2]).buffer(3.1), predicate="intersects")):
                continue
            height = rng.uniform(4.8, 6.5)
            if fixture_ceiling:
                height = min(height, (fixture_ceiling(p, 2.85) - p[2] - .20)/1.02)
                if height < 2.6:
                    continue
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


def street_lamps(way, pts, zs, width, obstacles, ground_lights, river_lamps=None, clear=None, ceiling=None):
    """Small fixtures and soft pavement pools on the other mapped urban streets."""
    spacing = STREET_LAMPS[way["class"]]
    along = np.r_[0., np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    run = along[-1]
    stations = np.arange(0.4*spacing, run-3., spacing)
    height = 5.2 if way["class"] == "residential" else 7.2
    fixtures, pools = [], []
    for j, dist in enumerate(stations):
        if clear is not None and not clear(dist,.8):
            continue
        i = min(np.searchsorted(along, dist, side="right")-1, len(pts)-2)
        ds = along[i+1]-along[i]
        if ds < .01:
            continue
        t = (dist-along[i])/ds
        centre = (1-t)*pts[i]+t*pts[i+1]
        tangent = (pts[i+1]-pts[i])/ds
        side = 1 if way["oneway"] or (j + way["id"]) % 2 else -1
        outward = side * np.array([tangent[1], -tangent[0]])
        # The pedestal stands on the kerb or on the deck's outer shoulder.
        pos = centre + outward * (width / 2 + (-0.16 if way["bridge"] else 0.19))
        if len(obstacles.query(Point(pos).buffer(.48), predicate="intersects")):
            continue
        z = (1-t)*zs[i]+t*zs[i+1]
        overhang = min(1.65, width * 0.18)
        head = pos - outward * overhang
        h = height
        if ceiling:
            h = min(
                h,
                ceiling([*head, z], 0.52) - z - 0.32,
                ceiling([*pos, z], 0.22) - z - 0.32,
            )
        if h < 3.2:
            continue
        fixtures.append((pos, z, outward, overhang, h))
        if river_lamps is not None:
            river_lamps.append((*head,z+h-.04,"street"))
        pools.append((dist, side))
        if not way["bridge"]:
            ground_lights.append(head)
    # A two-edge ribbon retains the lateral falloff, without a second road surface.
    glow = np.full((2,len(along)), .017)
    for dist, side in pools:
        nearby = np.abs(along-dist) < spacing
        warm = .32*np.exp(-((along[nearby]-dist)/(spacing*.26))**2)
        glow[0,nearby] += warm*(1. if side == -1 else .47)
        glow[1,nearby] += warm*(1. if side == 1 else .47)
    if not fixtures:
        return [], glow.ravel()
    pos, z, outward, arm, h = (np.asarray(column) for column in zip(*fixtures))
    along_road = np.column_stack([-outward[:, 1], outward[:, 0]])
    unit_box = sdk.box(1, 1, 1)

    def boxes(length, breadth, depth, offset, above):
        x, y, dz = unit_box.vertices.T
        lateral = (
            np.asarray(offset)[:, None] + np.broadcast_to(length, len(pos))[:, None] * x
        )
        xy = (
            pos[:, None, :]
            + lateral[:, :, None] * outward[:, None, :]
            + (y * breadth)[None, :, None] * along_road[:, None, :]
        )
        v = np.dstack(
            (xy, (above + z)[:, None] + np.broadcast_to(depth, len(pos))[:, None] * dz)
        )
        f = unit_box.faces + np.arange(len(pos))[:, None, None] * len(x)
        return sdk.mesh_from(v.reshape(-1, 3), f.reshape(-1, 3))

    zero = np.zeros(len(pos))
    return [
        (boxes(0.32, 0.32, 0.42, zero, zero + 0.03), STONE, 0),
        (boxes(0.14, 0.14, h, zero, h / 2), METAL, 0),
        (boxes(arm, 0.12, 0.12, -arm / 2, h - 0.025), METAL, 0),
        (boxes(0.67, 0.37, 0.13, -arm, h - 0.07), (0.34, 0.38, 0.385), 0),
        (boxes(0.59, 0.32, 0.043, -arm, h - 0.145), LIGHT, 0.83),
    ], np.minimum(glow, 0.46).ravel()
