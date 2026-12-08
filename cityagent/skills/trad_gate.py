"""City gates, masonry and arches: arched passages, arcades, battlements, coursed stone.

Merged from Dongshuimen gate (arch tunnel + voussoir ring, battlements, stone courses, plinth),
Chaotianmen Square (arcades on terrace walls), the clock tower (round-arched panels, base courses),
the art museum (stone joints) and the Gospel Church (lancet windows between buttresses).
"""
from cityagent.sdk import *
import math
import numpy as np
from cityagent.skills.trad_common import *


_JOINT_CAP = 600.0     # most vertical joints drawn by add_stone_courses


def _arch_outline(width, height, pointed=0.0, segments=8):
    """(x, z) outline of an arched opening standing on z=0, centred on x=0, counter-clockwise seen
    from outside: round-headed (semicircle on jambs), or a pointed (lancet) arch whose rise is
    `pointed` x the width (0.87 = equilateral Gothic arch)."""
    w = width
    if pointed and pointed > 0:
        rise = min(pointed * w, height * 0.8)
        hs = height - rise
        k = rise / (w * math.sin(math.pi / 3))
        right = [(-w / 2 + w * math.cos(a), hs + w * math.sin(a) * k) for a in np.linspace(0, math.pi / 3, max(int(segments) // 2, 2) + 1)]
        left = [(-x, z) for x, z in right[-2::-1]]
        return [(-w / 2, 0.0), (w / 2, 0.0)] + right + left
    r = min(w / 2, height * 0.8)
    spring = height - r
    pts = [(-w / 2, 0.0), (w / 2, 0.0)]
    pts += [(w / 2 * math.cos(a), spring + r * math.sin(a)) for a in np.linspace(0, math.pi, max(int(segments), 3) + 1)]
    return pts


def _lay_along(profile_poly, length, centre, direction):
    """Extrude a profile drawn in the (x, up) plane horizontally: `length` long, centred on
    `centre` (xy), running along `direction` (xy unit vector)."""
    m = extrude(profile_poly, length)
    m = rotate(m, _QUARTER, (1, 0, 0))
    m = translate(m, 0, length / 2, 0)
    ang = math.degrees(math.atan2(direction[1], direction[0])) - _QUARTER
    return translate(rotate_z(m, ang), centre[0], centre[1], 0)


def shape_arch_panel(width=2.0, height=3.5, thickness=0.0, pointed=0.0, segments=8):
    """Arched panel for a wall: door leaf, window, blind arch, belfry opening, lancet.
    Round-headed by default; `pointed` > 0 makes a pointed (Gothic) arch whose rise is that
    fraction of the width (0.9 is typical). Wall-local frame for place_on_wall: centred on x=0,
    standing on z=0, back on the wall plane y=0. thickness=0 gives a flat panel.
    Cost: segments + 1 triangles flat (9), about 4 x segments + 12 with thickness (44)."""
    pts = _arch_outline(width, height, pointed, segments)
    if thickness <= 0:
        return _fan([(x, -0.02, z) for x, z in pts])
    return rotate(extrude(Polygon(pts), thickness), _QUARTER, (1, 0, 0))


def shape_arcade_bay(span, height, opening, head, thickness, pointed=0.0):
    """A solid masonry bay with an actual passage. Local +x follows the street, -y faces out."""
    outer = Polygon([(-span/2, 0), (span/2, 0), (span/2, height), (-span/2, height)])
    opening_profile = Polygon(_arch_outline(opening, head, pointed, segments=12))
    return rotate(extrude(outer.difference(opening_profile), thickness), _QUARTER, (1, 0, 0))


def shape_arch_trim(width, height, reveal, depth, pointed=0.0):
    """Raised masonry jambs and archivolt around a window or portal in the same local frame."""
    outer = Polygon(_arch_outline(width + 2*reveal, height + reveal, pointed, segments=12))
    inner = Polygon(_arch_outline(width, height, pointed, segments=12))
    return rotate(extrude(outer.difference(inner), depth), _QUARTER, (1, 0, 0))


def add_arch_passage(b, zone_name, width=3.0, height=4.5, facing="front", ring=0.45, paving=True, color=_STONE_DARK,
                     ring_color=_STONE, floor_color=_JOINT, name="gate"):
    """City-gate block with a real arched passage: builds the zone as a solid stone mass and cuts
    a round-headed tunnel `width` x `height` straight through it from the middle of the `facing`
    wall, with a voussoir ring `ring` metres wide on both faces and a paved floor.
    This skill makes the zone's mass itself (do not call b.mass for the zone). The opening is
    limited to 60 % of the wall and 80 % of the zone height.
    Parts: <name>_stone, <name>_arch_ring, <name>_paving. Returns (u0, u1, z_top) of the opening on
    the facing wall. Cost: about 150-250 triangles (one boolean cut)."""
    zone = b.zone(zone_name)
    e = _one_edge(zone, facing)
    w = min(width, 0.6 * e.length)
    h = max(min(height, 0.8 * zone.height), 0.6 * w)
    mid = e.point(e.length / 2)[:2]
    axis = -np.asarray(e.normal, float)
    depth = _ray_exit(zone.polygon, mid + axis * 0.05, axis)
    centre = mid + axis * depth / 2
    block = extrude(zone.polygon, zone.height, zone.base)
    prof = [(x, z + zone.base) for x, z in _arch_outline(w, h)]
    prof[0], prof[1] = (prof[0][0], zone.base - 0.5), (prof[1][0], zone.base - 0.5)
    try:
        block = difference(block, _lay_along(Polygon(prof), depth + 4.0, centre, axis))
    except Exception:
        pass
    _put(b, f"{name}_stone", block, color, "wall")
    rings = []
    if ring > 0:
        outer = [(-w / 2 - ring, 0.0), (w / 2 + ring, 0.0)] + _arch_outline(w + 2 * ring, h + ring)[2:]
        band = Polygon(outer).difference(Polygon(_arch_outline(w, h)))
        for dist in (0.0, depth):
            rings.append(translate(_lay_along(band, 0.3, mid + axis * dist, axis), 0, 0, zone.base))
    _put(b, f"{name}_arch_ring", rings, ring_color, "ornament")
    if paving:
        slab = Polygon([(-w / 2, 0), (w / 2, 0), (w / 2, 0.08), (-w / 2, 0.08)])
        _put(b, f"{name}_paving", translate(_lay_along(slab, depth + 1.0, centre, axis), 0, 0, zone.base), floor_color, "floor")
    return (e.length / 2 - w / 2 - ring, e.length / 2 + w / 2 + ring, zone.base + h + ring)


def add_arcade(b, zone_name, bay=None, width=None, sill=0.2, head=0.8, first_level=1, last_level=1, pointed=0.0,
               buttresses=False, louvres=0, relief=0.0, lit=True, facing=None, opening=_DARK, trim=None,
               buttress_color=_STONE_DARK, name="arcade"):
    """Arched openings on the walls of a zone, as dark panels: an arcade on a terrace wall, the
    blind arches of a base, belfry openings, or (pointed > 0) Gothic lancet windows.
    One arch per `bay` (bay=None: one arch in the middle of every wall) on each of the storeys
    first_level..last_level, `width` wide (default 60 % of the bay), from `sill` above the floor
    to `head` below the ceiling. `trim` adds a lighter surround behind each opening; `relief` > 0
    models openings and surrounds as solids that deep instead of flat panels (landmarks); `louvres`
    adds that many horizontal slats per opening (a belfry); buttresses=True puts a two-step
    buttress on every bay line, from the ground to the top of the arches.
    The openings are semantic "window" (they glow at night) unless lit=False (blind arches).
    Parts: <name>_openings (, <name>_trim, <name>_louvres, <name>_buttresses).
    Cost: 9 triangles per arch (+9 trim, +2 per louvre, +24 per buttress); 44 per arch with relief."""
    zone = b.zone(zone_name)
    opens, trims, slats, butts = [], [], [], []
    st = _levels(zone, first_level, last_level)
    if not st:
        return 0
    for e in _pick_edges(zone, facing, min_length=1.5):
        if bay:
            us = _bay_us(e.length, bay, min(0.4, 0.05 * e.length))
        else:
            us = [0.0, e.length]
        for s in st:
            z0, z1 = s.z0 + sill, s.z1 - head
            if z1 - z0 < 0.6:
                z0, z1 = s.z0 + min(sill, 0.2 * s.height), s.z1 - min(head, 0.25 * s.height)
            for a, c in zip(us[:-1], us[1:]):
                w = min(width if width else 0.6 * (c - a) if bay else min(0.5 * e.length, 0.7 * (z1 - z0)), 0.9 * (c - a))
                if w < 0.3 or z1 - z0 < 0.6:
                    continue
                u = (a + c) / 2
                if trim is not None:
                    t = 0.12 * w + 0.15
                    trims.append(place_on_wall(shape_arch_panel(w + 2 * t, z1 - z0 + t, 0.6 * relief, pointed), e, u, z0 - 0.02, 0.0 if relief else 0.02))
                opens.append(place_on_wall(shape_arch_panel(w, z1 - z0, relief, pointed), e, u, z0, 0.0 if relief else 0.06))
                hs = (z1 - z0) - min(w / 2 if not pointed else pointed * w, 0.8 * (z1 - z0))
                for k in range(int(louvres)):
                    zz = z0 + hs * (k + 0.5) / louvres
                    slats.append(wall_panel(e, u - w / 2, u + w / 2, zz - 0.06, zz + 0.06, 0.12))
        if buttresses and bay:
            top = st[-1].z1 - 0.3
            for u in us:
                bw = min(0.9, 0.25 * (us[1] - us[0]))
                butts.append(wall_slab(e, u - bw / 2, u + bw / 2, zone.base, zone.base + 0.55 * (top - zone.base), 1.1))
                butts.append(wall_slab(e, u - bw / 2, u + bw / 2, zone.base + 0.55 * (top - zone.base), top, 0.6))
    _put(b, f"{name}_trim", trims, trim if trim is not None else opening, "ornament")
    _put(b, f"{name}_openings", opens, opening, "window" if lit else "ornament")
    _put(b, f"{name}_louvres", slats, buttress_color, "ornament")
    _put(b, f"{name}_buttresses", butts, buttress_color, "structure")
    return len(opens)


def add_battlements(b, zone_name, z=None, merlon=0.9, gap=0.55, height=1.0, base=0.4, thickness=0.5, facing=None,
                    color=_STONE_DARK, name="battlements"):
    """Crenellated parapet on top of the walls of a zone: a low wall `base` high with merlons
    `merlon` wide every `merlon` + `gap`, rising to `height` in all, standing on z (default: the
    zone top), flush with the outer face. With `facing` only those walls are crenellated and the
    rest get the plain low parapet.
    Parts: <name> (, <name>_parapet). Cost: 12 triangles per merlon + 12 per wall
    (about 1,000 round a 36 x 22 m block)."""
    zone = b.zone(zone_name)
    z0 = zone.top if z is None else z
    crenel = {e.index for e in _pick_edges(zone, facing, min_length=1.0)}
    merlons, plain = [], []
    for e in _all_edges(zone, 1.0):
        low = place_on_wall(box(e.length, thickness, base, (0, thickness / 2, base / 2)), e, e.length / 2, z0)
        if e.index in crenel:
            merlons.append(low)
            n = max(1, int((e.length + gap) // (merlon + gap)))
            pitch = e.length / n
            for k in range(n):
                m = box(max(pitch - gap, 0.2), thickness, height - base, (0, thickness / 2, base + (height - base) / 2))
                merlons.append(place_on_wall(m, e, (k + 0.5) * pitch, z0))
        else:
            plain.append(low)
    _put(b, name, merlons, color, "structure")
    _put(b, f"{name}_parapet", plain, color, "structure")
    return z0 + height


def add_stone_courses(b, zone_name, course=0.45, joint=0.0, base_height=0.0, base_proud=0.1, z0=None, z1=None,
                      door_gap=0.0, door_height=None, door_facing="front", through=False, facing=None, color=_JOINT, base_color=_STONE_DARK, name="stone"):
    """Coursed stone / ashlar dressing on the walls of a zone, as thin flat strips: a horizontal
    joint line every `course` metres between z0 and z1 (default: the whole zone), and with
    `joint` > 0 staggered vertical joints every `joint` metres (a regular cladding grid when the
    course is 1 m or more). `base_height` > 0 adds a projecting, darker base course (plinth, dado)
    of that height, `base_proud` thick. `door_gap` > 0 keeps a strip of that width clear in the
    middle of the `door_facing` wall, up to `door_height` (default 3/4 of the ground storey: an arch
    or a door); through=True
    repeats the gap where a passage from there leaves the opposite wall (a gate tunnel).
    Economy: at most 40 courses are drawn (the course is widened on tall zones) and the vertical
    joints are thinned to stay under about 1,500 triangles.
    Parts: <name>_courses (, <name>_base). Cost: 2 triangles per course per wall, 2 per joint,
    12 per wall for the base."""
    zone = b.zone(zone_name)
    za = zone.base if z0 is None else z0
    zb = zone.top if z1 is None else z1
    edges = _pick_edges(zone, facing, min_length=1.0)
    front = _one_edge(zone, door_facing, 1.0)
    gap_top = zone.base + (door_height if door_height else 0.75 * _levels(zone)[0].height)
    n = max(1, int(round((zb - za) / max(course, 0.1))))
    n = min(n, 40)
    c = (zb - za) / n
    total = sum(e.length for e in edges)
    step = joint
    if joint > 0:
        step = max(joint, total * n / _JOINT_CAP)
    strips, bases = [], []
    far = None
    if door_gap > 0 and through:
        mid, axis = front.point(front.length / 2)[:2], -np.asarray(front.normal, float)
        far = mid + axis * _ray_exit(zone.polygon, mid + axis * 0.05, axis)
    for e in edges:
        gap = None
        if door_gap > 0 and e.index == front.index and e.length > door_gap + 1.0:
            gap = (e.length / 2 - door_gap / 2, e.length / 2 + door_gap / 2)
        elif far is not None and abs(float(np.dot(far - e.origin, e.normal))) < 0.6:
            uc = float(np.dot(far - e.origin, e.direction))
            if door_gap / 2 < uc < e.length - door_gap / 2:
                gap = (uc - door_gap / 2, uc + door_gap / 2)
        for k in range(1, n):
            zz = za + k * c
            spans = [(0.0, gap[0]), (gap[1], e.length)] if gap and zz < gap_top else [(0.0, e.length)]
            strips += [wall_panel(e, u0, u1, zz - 0.025, zz + 0.025, 0.02) for u0, u1 in spans if u1 - u0 > 0.2]
        if joint > 0:
            for k in range(n):
                zz = za + k * c
                u = (step / 2 if k % 2 else 0.0) + 0.3 * step
                while u < e.length - 0.2:
                    if not (gap and zz < gap_top and gap[0] - 0.05 < u < gap[1] + 0.05):
                        strips.append(wall_panel(e, u - 0.02, u + 0.02, zz, zz + c, 0.02))
                    u += step
        if base_height > 0:
            spans = [(0.0, gap[0]), (gap[1], e.length)] if gap else [(0.0, e.length)]
            bases += [wall_slab(e, u0, u1, zone.base, zone.base + min(base_height, 0.4 * zone.height), base_proud) for u0, u1 in spans if u1 - u0 > 0.2]
    _put(b, f"{name}_courses", strips, color, "wall")
    _put(b, f"{name}_base", bases, base_color, "wall")
    return n
