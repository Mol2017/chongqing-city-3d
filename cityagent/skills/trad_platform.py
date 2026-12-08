"""Stone platforms (taiji), balustrades, ceremonial stairs and hall plots for temples, memorial
halls, terraces and plazas.

Merged from Mahavira Hall (add_platform, shape_steps, shape_balustrade), the Great Hall of the
People (add_grand_stairs, shape_balustrade, shape_ring_balustrade, shape_stair_flight), Qianfo
Temple (largest_inscribed_rect, terrace balustrade, hall plinth) and Chaotianmen Square
(add_rim_railings with lamp posts, shape_balustrade).
Plain concentric steps round a zone and a single entrance flight are in the modern family
(add_stepped_base, add_entrance_stair): they are not repeated here.
"""
from cityagent.sdk import *
import math
import numpy as np
from cityagent.skills.trad_common import *


def _steps(width, rise, run, n, cheek=0.4):
    """Flight of n steps climbing `rise` over `run`, with a solid cheek wall each side. Wall-local
    frame: top landing at the wall (y=0, z=rise), foot at y=-run, z=0."""
    n = max(int(n), 1)
    h, d = rise / n, run / n
    ms = [box(width, d * (n - i), h, (0, -d * (n - i) / 2, h * i + h / 2)) for i in range(n)]
    if cheek > 0:
        for sx in (1, -1):
            x = sx * (width / 2 + cheek / 2)
            ms.append(beam((x, -run, 0.3), (x, 0, rise + 0.1), cheek, 0.3))
            ms.append(box(cheek, run, 0.3, (x, -run / 2, 0.15)))
    return merge(ms)


def shape_balustrade(length=6.0, height=1.1, post_spacing=2.4, post=0.22, panel=0.12, caps=True):
    """Stone balustrade: square posts every `post_spacing` (with caps), a top rail and a solid
    panel between. Local frame: along x, centred on the origin, standing on z=0.
    Cost: 24 + 12 per post triangles (24 per post with caps); about 100 for 6 m."""
    n = max(1, int(round(length / max(post_spacing, 0.3))))
    ms = [box(length, panel, height * 0.62, (0, 0, height * 0.31)), box(length, panel * 1.6, 0.12, (0, 0, height * 0.78))]
    for k in range(n + 1):
        x = -length / 2 + k * length / n
        ms.append(box(post, post, height, (x, 0, height / 2)))
        if caps:
            ms.append(box(post * 1.3, post * 1.3, 0.14, (x, 0, height + 0.07)))
    return merge(ms)


def add_balustrade(b, zone_name, z=None, inset=0.3, height=1.1, post_spacing=2.4, facing=None, skip_zones=None,
                   gap_width=0.0, lamp_spacing=0.0, lamp_height=4.0, caps=False, color=_STONE_LIGHT, lamp_color=_DARK,
                   globe_color=_DIAL, name="balustrade"):
    """Stone balustrade along the edge of a zone at height z (default: the zone top, i.e. round a
    terrace or roof deck), set `inset` metres in from the walls (negative = outside them, e.g.
    round a platform). `facing` limits it to some walls; `skip_zones` (a list of zone names) leaves
    out every wall that adjoins one of those zones (a higher terrace, or a lower one reached by
    steps); `gap_width` > 0 leaves an opening of that
    width in the middle of the front wall (where steps arrive). lamp_spacing > 0 stands a lamp
    post with a lit globe (semantic "sign") on the rail line about every that many metres.
    Parts: <name> (, <name>_lamps, <name>_globes). Cost: 24 + 12 per post per wall (about 60
    triangles per 10 m), +48 per lamp."""
    zone = b.zone(zone_name)
    zr = zone.top if z is None else z
    poly = zone.polygon
    if inset:
        q = poly.buffer(-inset, join_style=2)
        q = _biggest(q, 1.0)
        poly = q if q is not None else poly
    rim = Zone(zone_name, poly, zone.base, zone.top, zone.storeys)
    front = _front_edge(rim, 1.2)
    rails, posts, globes = [], [], []
    run = lamp_spacing / 2
    others = [b.zone(n).polygon for n in (skip_zones or []) if n in b.zones and n != zone_name]
    for e in _pick_edges(rim, facing, min_length=1.2, simplify=0.5):
        probe = e.point(e.length / 2, 0.0, abs(inset) + 1.0)[:2]
        spot = Polygon([probe + (0.1, 0), probe + (0, 0.1), probe - (0.1, 0.1)])
        if any(o.intersects(spot) for o in others):
            continue
        spans = [(0.0, e.length)]
        if gap_width > 0 and e.index == front.index and e.length > gap_width + 2.0:
            spans = [(0.0, e.length / 2 - gap_width / 2), (e.length / 2 + gap_width / 2, e.length)]
        for u0, u1 in spans:
            m = shape_balustrade(u1 - u0, height, post_spacing, caps=caps)
            rails.append(place_on_wall(m, e, (u0 + u1) / 2, zr, -0.12))
        if lamp_spacing > 0:
            run += e.length
            while run >= lamp_spacing:
                run -= lamp_spacing
                p = e.point(max(e.length - run, 0.0) if run < e.length else e.length / 2, zr, -0.12)
                posts += [cylinder(0.1, lamp_height, 6, p), cylinder(0.26, 0.3, 6, p)]
                globes.append(cylinder(0.3, 0.5, 6, (p[0], p[1], p[2] + lamp_height)))
    _put(b, name, rails, color, "balcony")
    _put(b, f"{name}_lamps", posts, lamp_color, "equipment")
    _put(b, f"{name}_globes", globes, globe_color, "sign")
    return len(rails)


def add_stone_platform(b, zone_name, height=1.2, margin=1.5, steps_width=None, steps=None, tread=0.32, rail_height=1.0,
                       facing="front", color=_STONE, rail_color=_STONE_DARK, name="platform"):
    """Stone platform (taiji) under a hall: a slab `height` tall reaching `margin` metres beyond
    the walls of the zone, with a projecting top course, a flight of steps (with cheek walls) up
    its middle on the `facing` side, and a balustrade round its rim, open at the steps
    (rail_height=0: no balustrade). `steps_width` defaults to a third of the front; `steps` to one
    per 0.16 m of height. The hall floor is then at zone base + `height`: start colonnades and
    doors there (z0=).
    Parts: <name>, <name>_steps, <name>_rail. Cost: about 30 + 12 per step, + balustrade
    (60 per 10 m of rim); about 500 triangles round a 20 x 12 m hall."""
    zone = b.zone(zone_name)
    z0 = zone.base
    height = min(height, zone.height)
    slab = zone.polygon.buffer(margin, join_style=2) if margin > 0 else zone.polygon
    top = Zone(zone_name, slab, z0, z0 + height)
    ms = [extrude(slab, max(height - 0.25, 0.05), z0)]
    if height > 0.5:
        ms.append(extrude(slab.buffer(0.12, join_style=2), 0.25, z0 + height - 0.25))
    _put(b, name, ms, color, "floor")
    picked = _pick_edges(top, facing, min_length=2.0)
    stair_edges = picked[:1] if facing in ("front", "back") or facing is None else picked
    n = int(steps) if steps else max(2, min(int(round(height / 0.16)), 12))
    flights, rails = [], []
    gaps = {}
    for e in stair_edges:
        w = steps_width if steps_width else max(1.5, e.length / 3)
        w = min(w, 0.8 * e.length)
        flights.append(place_on_wall(_steps(w, height, n * tread, n), e, e.length / 2, z0))
        gaps[e.index] = w + 1.0
    _put(b, f"{name}_steps", flights, color, "floor")
    if rail_height > 0:
        for e in _all_edges(top, 2.0):
            spans = [(0.0, e.length)]
            if e.index in gaps and e.length > gaps[e.index] + 1.0:
                g = gaps[e.index]
                spans = [(0.0, e.length / 2 - g / 2), (e.length / 2 + g / 2, e.length)]
            for u0, u1 in spans:
                rails.append(place_on_wall(shape_balustrade(u1 - u0, rail_height, 2.0, caps=False), e, (u0 + u1) / 2, z0 + height, -0.2))
        _put(b, f"{name}_rail", rails, rail_color, "balcony")
    return z0 + height


def add_grand_stairs(b, zone_name, facing="front", width=None, rise=None, flights=2, steps_per_flight=8, landing=1.6,
                     tread=0.34, cheek_width=1.2, rails=True, color=_STONE, rail_color=_STONE_LIGHT, name="stairs"):
    """Ceremonial stair climbing to a wall of a zone: `flights` flights of `steps_per_flight` steps
    with landings of `landing` metres between them, arriving at `rise` above the zone base at the
    wall (default: the top of the ground storey, 6 m at most), solid underneath, with stepped cheek
    terraces `cheek_width` wide each side carrying balustrades. `width` defaults to 40 % of the wall.
    The stair runs out from the wall by flights x steps x tread + landings.
    Parts: <name>, <name>_cheeks, <name>_rails. Cost: 12 per step + about 150 per flight for
    cheeks and balustrades (about 600 triangles for 2 x 8 steps)."""
    zone = b.zone(zone_name)
    e = _one_edge(zone, facing)
    s0 = _levels(zone)[0]
    H = rise if rise else min(s0.height, 6.0)
    H = min(H, zone.height)
    nf = max(int(flights), 1)
    w = width if width else max(2.0, 0.4 * e.length)
    w = min(w, e.length)
    run = steps_per_flight * tread
    total = nf * run + (nf - 1) * landing
    stairs, cheeks, rail_ms = [], [], []
    for f in range(nf):                       # f = 0 is the lowest flight, furthest from the wall
        z0, z1 = f * H / nf, (f + 1) * H / nf
        y_top = -(nf - 1 - f) * (run + landing)            # wall-local y of the flight head
        y_end = 0.0 if f == nf - 1 else y_top + landing    # the landing behind the head
        fl = translate(_steps(w, z1 - z0, run, steps_per_flight, cheek=0.0), 0, y_top, z0)
        stairs.append(fl)
        if z0 > 0:                                         # solid under this flight
            stairs.append(box(w, run, z0, (0, y_top - run / 2, z0 / 2)))
        if f < nf - 1:
            stairs.append(box(w, landing, z1, (0, y_top + landing / 2, z1 / 2)))
        if cheek_width > 0:
            y0 = y_top - run
            for sx in (1, -1):
                xc = sx * (w / 2 + cheek_width / 2)
                cheeks.append(box(cheek_width, y_end - y0, z1, (xc, (y0 + y_end) / 2, z1 / 2)))
                if rails:
                    for xx in (xc - sx * (cheek_width / 2 - 0.15), xc + sx * (cheek_width / 2 - 0.15)):
                        m = rotate_z(shape_balustrade(y_end - y0 - 0.3, 1.0, 2.4, caps=False), _QUARTER)
                        rail_ms.append(translate(m, xx, (y0 + y_end) / 2, z1))
                    m = shape_balustrade(cheek_width - 0.3, 1.0, 2.4, caps=False)
                    rail_ms.append(translate(m, xc, y0 + 0.15, z1))
    for bag, ms in ((stairs, stairs), (cheeks, cheeks), (rail_ms, rail_ms)):
        bag[:] = [place_on_wall(m, e, e.length / 2, zone.base) for m in ms]
    _put(b, name, stairs, color, "ground")
    _put(b, f"{name}_cheeks", cheeks, color, "structure")
    _put(b, f"{name}_rails", rail_ms, rail_color, "ornament")
    return total


def add_hall_zones(b, zone_name, count=1, height=6.0, inset=2.0, gap=3.0, min_size=4.5, max_aspect=2.6, base=None,
                   wall=_CREAM, prefix="hall"):
    """Lay out halls on an irregular plot (temple precinct, courtyard compound): registers up to
    `count` rectangular zones `<prefix>_1`, `<prefix>_2`, ... on the largest rectangles that fit
    inside the zone outline pulled in by `inset`, each `gap` metres clear of the ones before it,
    aligned with the plot's long axis; the first is the main hall. They stand on `base` (default:
    the top of the zone, which then acts as the terrace / podium; pass the zone base for halls on
    the ground round a courtyard) and are `height` tall with one storey (`height` may be a list:
    one value per hall, the main hall first). With `wall` set, each gets
    a plain wall mass `mass_<prefix>_<k>` (wall=None: zones only). Then dress each new zone with
    the other skills (add_colonnade, add_lattice_doors, add_tile_roof, ...).
    Returns the list of new zone names (plots smaller than `min_size` are dropped).
    Cost: 12 triangles per hall."""
    zone = b.zone(zone_name)
    z0 = zone.top if base is None else base
    _, _, W, ang = oriented_box(zone.polygon)
    room = zone.inset(min(inset, 0.2 * W))
    names = []
    for k in range(1, max(int(count), 1) + 1):
        piece = _biggest(room, 4.0)
        if piece is None:
            break
        c, w, h = _largest_inscribed_rect(piece, ang, max_aspect=max_aspect)
        if min(w, h) < min_size and names:
            break
        nm = f"{prefix}_{k}"
        while nm in b.zones:
            nm += "x"
        hk = height[min(k - 1, len(height) - 1)] if isinstance(height, (list, tuple)) else height
        b.add_zone(nm, _rect_points(c, w, h, ang), z0, z0 + hk, levels=1)
        names.append(nm)
        if wall is not None:
            _put(b, f"mass_{nm}", extrude(b.zone(nm).polygon, hk, z0), wall, "wall")
        room = room.difference(Polygon(_rect_points(c, w + 2 * gap, h + 2 * gap, ang)))
    return names
