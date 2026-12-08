"""Modern towers, L4 roof elements: parapet, plant, helipad, maintenance crane, terrace, garden,
skylights, roof sign. They stand on the roof of the zone (zone.top); things that need a spot
(helipad, plant, crane) find a place well inside the plan, so L-shaped roofs work too.
"""
from cityagent.sdk import *
from cityagent.skills.modern_common import *


def add_parapet(b, zone_name, height=1.2, thickness=0.4, color=_STONE, deck_color=None, deck_inset=0.5, name=None):
    """Upstand wall round the roof edge of a zone; `deck_color` also lays a roof finish slab just
    inside it (height=0 lays only the roof finish). A tall glass-coloured parapet (3 to 6 m) is the
    simplest tower crown.
    Parts: <name>_parapet (, <name>_roof); name defaults to the zone name.
    Cost: 8 triangles per outline corner (32 on a rectangle)."""
    z = b.zone(zone_name)
    name = name or zone_name
    part = None
    if height > 0:
        part = b.add(f"{name}_parapet", _ring_wall(z.polygon, thickness, z.top, height), color, "wall")
    if deck_color is not None or part is None:
        part = b.add(f"{name}_roof", extrude(_inset(z.polygon, deck_inset), 0.15, z.top), deck_color if deck_color is not None else color, "roof")
    return part


def add_roof_plant(b, zone_name, height=3.5, cover=0.5, inset=2.0, size=None, color=_STEEL, louvre_color=None,
                   louvre_spacing=1.5, lift=0.0, name=None):
    """Plant room / lift overrun on the roof of a zone: a box aligned with the plan, `cover` of its
    length and width (cover=1 follows the whole roof outline, `inset` m in from the edge), or of
    `size` = (length, width) in metres.
    `louvre_color` adds vertical louvre fins every `louvre_spacing` m. `lift` raises its foot (onto
    a roof deck). Parts: <name> (, <name>_louvres); name defaults to "<zone>_plant".
    Cost: 12 triangles, + 8 per louvre."""
    z = b.zone(zone_name)
    base = _inset(z.polygon, inset)
    if size is not None:
        (bx, by), bl, bw, ang = oriented_box(base)
        c = (bx, by) if base.contains(_Point(bx, by)) else _inner_point(base)
        plan = _rect(float(size[0]), float(size[1]), ang, c)
    elif cover >= 1.0:
        plan = base
    else:
        c, l, w, ang = _fit_rect(base, max(cover, 0.1), max(cover, 0.1))
        plan = _rect(l, w, ang, c)
    name = name or f"{zone_name}_plant"
    z0 = z.top + lift
    part = b.add(name, extrude(plan, height, z0), color, "equipment")
    if louvre_color is not None and louvre_spacing > 0:
        walls = Zone("_", plan, z0, z0 + height).edges(min_length=0.5, simplify=0.05)
        _add(b, f"{name}_louvres", [_fin(e, u, z0, z0 + height, 0.15, 0.2) for e, u in _stations(walls, louvre_spacing)],
             louvre_color, "structure")
    return part


def add_helipad(b, zone_name, radius=None, lift=2.5, support="legs", legs=6, deck_color=_ROOF, mark_color=_MARK,
                name=None):
    """Round helicopter deck over the roof of a zone, its surface `lift` m above the roof, on
    `legs` raking struts (support="legs") or on a central drum ("drum"), with a painted ring and an
    H. `radius` defaults to what fits the roof (11 m at most).
    Parts: <name>, <name>_struts, <name>_mark; name defaults to "<zone>_helipad". Cost: about 250 triangles."""
    z = b.zone(zone_name)
    cx, cy = _inner_point(z.polygon)
    room = max(_inner_radius(z.polygon, (cx, cy)), 1.0)
    r = max(radius if radius is not None else min(0.8 * room, 11.0), 0.8)
    top = z.top + max(lift, 0.35)
    name = name or f"{zone_name}_helipad"
    b.add(name, cylinder(r, 0.35, 24, (cx, cy, top - 0.35)), deck_color, "roof")
    if top - z.top > 0.6:
        if support == "drum":
            b.add(f"{name}_struts", cylinder(r * 0.45, top - z.top - 0.3, 12, (cx, cy, z.top)), deck_color, "structure")
        else:
            n = max(int(legs), 3)
            ls = []
            for k in range(n):
                a = 2 * math.pi * k / n
                ls.append(beam((cx + r * 0.8 * math.cos(a), cy + r * 0.8 * math.sin(a), top - 0.3),
                               (cx + r * 0.55 * math.cos(a), cy + r * 0.55 * math.sin(a), z.top - 0.1), min(0.35, r * 0.08)))
            b.add(f"{name}_struts", merge(ls), deck_color, "structure")
    w = r * 0.22
    marks = [_flat_ring(r * 0.68, r * 0.76, top + 0.03, (cx, cy))]
    for dx in (-w, w):
        marks.append(box(r * 0.07, r * 0.6, 0.06, (cx + dx, cy, top + 0.03)))
    marks.append(box(2 * w, r * 0.07, 0.06, (cx, cy, top + 0.03)))
    b.add(f"{name}_mark", merge(marks), mark_color, "sign")
    return top


def add_bmu_crane(b, zone_name, mast_height=5.0, jib_length=8.0, corner=0, color=_GOLD, lift=0.0, name=None):
    """Window-cleaning crane (building maintenance unit) near a corner of the roof (`corner` 0..3):
    a fixed base, and a mast with a jib and counterweight that slews on a continuous vertical joint.
    Parts: <name>_base, <name>_crane; joint <name>_slew; name defaults to "<zone>_bmu". Cost: 96 triangles."""
    z = b.zone(zone_name)
    (cx, cy), l, w, ang = _fit_rect(_inset(z.polygon, 2.0), 0.75, 0.75)
    a = math.radians(ang)
    ax, ay = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    sx, sy = [(1, 1), (-1, 1), (-1, -1), (1, -1)][int(corner) % 4]
    x, y = np.array([cx, cy]) + ax * sx * l / 2 + ay * sy * w / 2
    jib = max(min(jib_length, 1.5 * max(l, w) + 2.0), 1.5)
    s = min(1.0, max(min(l, w) / 5.0, 0.4))
    z0 = z.top + lift
    name = name or f"{zone_name}_bmu"
    b.add(f"{name}_base", box(2.4 * s, 2.4 * s, 0.8 * s, center=(x, y, z0 + 0.4 * s)), color, "equipment")
    foot = z0 + 0.8 * s
    top = foot + mast_height
    out = math.degrees(math.atan2(sy * ay[1] * w + sx * ax[1] * l, sy * ay[0] * w + sx * ax[0] * l))
    crane = [cylinder(0.45 * s, mast_height, 10, base=(0, 0, foot)),
             beam((-jib * 0.25, 0, top), (jib * 0.75, 0, top), 0.6 * s, 0.7 * s),
             box(1.6 * s, 1.4 * s, 1.2 * s, center=(-jib * 0.25, 0, top))]
    b.add(f"{name}_crane", translate(rotate_z(merge(crane), out), x, y, 0.0), color, "equipment")
    b.joint(f"{name}_slew", "continuous", f"{name}_crane", (x, y, foot), (0, 0, 1))
    return (float(x), float(y))


def add_roof_terrace(b, zone_name, rail_height=1.1, overhang=0.0, slab=0.25, glass=True, post_spacing=2.0, corbels=0,
                     deck_color=_STONE, rail_color=_GLASS_PALE, name=None):
    """Accessible roof / lookout round the top of a zone: a deck finish and a balustrade along the
    edge, either a glass upstand (glass=True) or posts every `post_spacing` m with two rails.
    `overhang` > 0 makes the deck a slab projecting that far beyond the walls (a lookout gallery),
    carried on `corbels` brackets per wall.
    Parts: <name>_slab, <name>_railing (, <name>_corbels); name defaults to "<zone>_terrace".
    Cost: about 50 triangles with a glass rail; with posts 12 each (about 800 round a 36 x 22 m roof)."""
    z = b.zone(zone_name)
    name = name or f"{zone_name}_terrace"
    outer = z.polygon.buffer(overhang, join_style=2) if overhang > 0 else z.polygon
    if overhang > 0:
        b.add(f"{name}_slab", extrude(outer, slab + 0.04, z.top - slab), deck_color, "floor")
        if corbels and corbels > 0:
            cs = []
            for e in _walls(z, 0.3, 0):
                for k in range(int(corbels)):
                    u = (k + 0.5) * e.length / int(corbels)
                    cs.append(wall_slab(e, u - 0.12, u + 0.12, z.top - slab - 0.35, z.top - slab, overhang * 0.8))
            _add(b, f"{name}_corbels", cs, deck_color, "ornament")
    else:
        b.add(f"{name}_slab", extrude(_inset(outer, 0.15), 0.08, z.top), deck_color, "floor")
    line = _inset(outer, 0.1)
    if glass:
        b.add(f"{name}_railing", _ring_wall(line, 0.08, z.top, rail_height), rail_color, "balcony")
    else:
        ms = []
        walls = Zone("_", line, z.top, z.top + rail_height).edges(min_length=0.3, simplify=0)
        for e in walls:
            n = max(int(round(e.length / max(post_spacing, 0.3))), 1)
            for k in range(n + 1):
                ms.append(box(0.09, 0.09, rail_height, e.point(k * e.length / n, z.top + rail_height / 2, -0.05)))
        for zz in (z.top + rail_height - 0.09, z.top + rail_height * 0.5):
            ms.append(_ring_wall(line, 0.07, zz, 0.07))
        b.add(f"{name}_railing", merge(ms), rail_color, "balcony")
    return outer


def shape_tree(height=6.0, crown_radius=2.2, detail=0):
    """Low-poly broadleaf tree standing on the origin: a trunk and a rounded crown.
    detail 0: 36 triangles (for roof gardens with many trees); detail 1: 100 triangles."""
    r = max(min(crown_radius, height * 0.48), 0.2)
    trunk = cylinder(0.12 * r + 0.1, max(height - r, 0.3), sections=4 if detail <= 0 else 6)
    top = (0.0, 0.0, height - r * 0.8)
    return merge(trunk, scale(sphere(r, center=top, subdivisions=0 if detail <= 0 else 1), 1.0, 1.0, 0.8, about=top))


def _clear_of(b, region, keep_zones, margin):
    """`region` minus the plans of the zones that stand on it."""
    for kz in (keep_zones or ()):
        region = region.difference(b.zone(kz).polygon.buffer(margin, join_style=2))
    return region


def add_roof_garden(b, zone_name, edge=2.0, tree_spacing=10.0, tree_height=6.0, max_trees=20, thickness=0.4,
                    keep_zones=(), lawn_color=_LAWN, tree_color=_TREE, seed=1, name=None):
    """Planted roof: lawn beds over the roof of a zone, `edge` m in from its walls, with trees
    scattered on a jittered grid of about `tree_spacing` m (at most `max_trees`). `keep_zones` names
    the zones that stand on this roof (a tower on its podium, the next terrace): their plans stay
    clear. Deterministic for a given `seed`. Parts: <name>_lawn, <name>_trees; name defaults to
    "<zone>_garden". Cost: lawn 12 triangles on a rectangle + 36 per tree."""
    z = b.zone(zone_name)
    name = name or f"{zone_name}_garden"
    region = _clear_of(b, z.polygon.buffer(-edge, join_style=2), keep_zones, max(edge, 0.5))
    beds = [p for p in getattr(region, "geoms", [region]) if p.geom_type == "Polygon" and p.area > max(6.0, 0.01 * z.polygon.area)]
    if not beds:
        beds = [_inset(z.polygon, edge)] if not keep_zones else []
    if not beds:
        return None
    b.add(f"{name}_lawn", merge([extrude(p, thickness, z.top) for p in beds]), lawn_color, "ground")
    if tree_spacing <= 0:
        return beds
    rng = np.random.default_rng(int(seed))
    sp = max(float(tree_spacing), 1.0)
    trees = []
    for bed in beds:
        inner = bed.buffer(-0.3 * tree_height)
        if inner.is_empty:
            continue
        x0, y0, x1, y1 = inner.bounds
        for x in np.arange(x0 + sp / 2, x1 + sp / 2, sp):
            for y in np.arange(y0 + sp / 2, y1 + sp / 2, sp):
                px, py = x + rng.uniform(-0.35, 0.35) * sp, y + rng.uniform(-0.35, 0.35) * sp
                s = float(rng.uniform(0.8, 1.2))
                if len(trees) < int(max_trees) and inner.contains(_Point(px, py)):
                    trees.append(translate(shape_tree(tree_height * s, 0.38 * tree_height * s), px, py, z.top + thickness - 0.1))
    if not trees:
        inner = beds[0].buffer(-0.3 * tree_height)
        if not inner.is_empty and int(max_trees) > 0:
            p = inner.representative_point()
            trees.append(translate(shape_tree(tree_height, 0.38 * tree_height), p.x, p.y, z.top + thickness - 0.1))
    _add(b, f"{name}_trees", trees, tree_color, "ornament")
    return beds


def _vault(length, width, rise, n=10):
    """Low half-ellipsoid glass vault centred on the origin, long axis on x."""
    secs = []
    for a in (0.0, 32.0, 58.0):
        k = math.cos(math.radians(a))
        secs.append((ring(length / 2 * k, width / 2 * k, n), rise * math.sin(math.radians(a))))
    secs.append((ring(length / 2 * 0.15, width / 2 * 0.15, n), rise))
    return loft(secs)


def add_skylights(b, zone_name, count=2, length_ratio=0.3, width=6.0, rise=2.5, keep_zones=(), glass_color=_GLASS_PALE,
                  curb_color=_TRIM, name=None):
    """Long glass vaults on the roof of a zone, lighting a mall or atrium below: `count` of them in
    a row along the long axis of the plan, each `length_ratio` of the roof long and `width` m wide,
    on a low curb. Vaults that would not fit on the roof, or would stand under one of the zones
    named in `keep_zones` (a tower on this podium), are left out.
    Parts: <name>, <name>_curb; name defaults to "<zone>_skylights". Cost: about 120 triangles per vault."""
    z = b.zone(zone_name)
    name = name or f"{zone_name}_skylights"
    free = _clear_of(b, z.polygon, keep_zones, 1.0).buffer(0.05)
    safe = _inset(z.polygon, 1.0)
    (cx, cy), L, W, ang = _fit_rect(safe, 0.95, 0.95)
    a = math.radians(ang)
    ax = np.array([math.cos(a), math.sin(a)])
    n = max(int(count), 1)
    pitch = L / n
    length = max(min(L * length_ratio, pitch * 0.85), 1.0)
    wd = max(min(width, 0.6 * W), 0.6)
    rise = min(rise, wd * 0.6)
    vaults, curbs = [], []
    for k in range(n):
        p = np.array([cx, cy]) + ax * (-(L / 2) + (k + 0.5) * pitch)
        curb = Polygon(ring(length / 2 + 0.3, wd / 2 + 0.3, 12, (p[0], p[1]), a))
        if not free.contains(curb):
            continue
        vaults.append(translate(rotate_z(_vault(length, wd, rise), ang), p[0], p[1], z.top + 0.4))
        curbs.append(extrude(curb, 0.5, z.top))
    _add(b, f"{name}_curb", curbs, curb_color, "wall")
    return _add(b, name, vaults, glass_color, "glass")


def add_roof_sign(b, zone_name, facing=None, width_ratio=0.5, width=None, height=2.6, lift=0.8, setback=1.0, letters=0,
                  board_color=_TRIM, post_color=_STEEL, letter_color=_GOLD, name=None):
    """Sign board standing on the roof along one wall of a zone: `width_ratio` of that wall (or `width` m) wide and
    `height` m tall, its foot `lift` m above the roof, `setback` m in from the edge, on posts.
    `letters` > 0 adds that many raised letter blocks on its face.
    Parts: <name>, <name>_posts (, <name>_letters); name defaults to "<zone>_roof_sign".
    Cost: 12 triangles + 12 per post / letter."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    u0, u1 = _span(e, 0.5, width=width, ratio=width_ratio, margin=0.5)
    width = u1 - u0
    name = name or f"{zone_name}_roof_sign"
    z0 = z.top + lift
    board = wall_slab(e, u0, u1, z0, z0 + height, 0.3, inset=0.0)
    board.apply_translation(np.r_[-e.normal * (setback + 0.3), 0.0])
    b.add(name, board, board_color, "sign")
    n = max(int(width // 4), 1)
    posts = [translate(box(0.25, 0.25, lift + height), *e.point(u0 + k * width / n, z.top + (lift + height) / 2, -setback - 0.45))
             for k in range(n + 1)]
    b.add(f"{name}_posts", merge(posts), post_color, "structure")
    if letters and letters > 0:
        pitch = (width - 1.0) / int(letters)
        ls = []
        for k in range(int(letters)):
            m = wall_slab(e, u0 + 0.5 + k * pitch + pitch * 0.15, u0 + 0.5 + (k + 1) * pitch - pitch * 0.15,
                          z0 + height * 0.2, z0 + height * 0.8, 0.12, inset=0.02)
            m.apply_translation(np.r_[-e.normal * setback, 0.0])
            ls.append(m)
        b.add(f"{name}_letters", merge(ls), letter_color, "sign")
    return e
