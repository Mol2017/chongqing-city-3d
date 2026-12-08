"""Modern towers, L1 refinements: podium / tower split, setback tiers, terraced podium, faceted shaft.

These skills split one mapped zone into several zones that keep its floor lines, so facade bands
line up across setbacks. Given a body colour they also add the masses ("mass_<zone>"); the facade
skills of modern_facades.py are then called on the returned zone names.
"""
from cityagent.sdk import *
from cityagent.skills.modern_common import *


def _tower_plate(poly, plan, inset, length_ratio, width_ratio, chamfer, shift, facets=32, size=None, align=None, setback=0.0):
    """Tower plate inside a podium outline: an inset copy, or a rectangle / chamfered rectangle /
    round-ended slab aligned with the outline's bounding rectangle or with one of its walls."""
    if plan == "inset":
        d = float(inset)
        while d > 0.3:
            p = _largest(poly.buffer(-d, join_style=2), 1.0)
            if p is not None and p.area >= max(0.2 * poly.area, 12.0):
                return p
            d *= 0.6
        return poly
    (bx, by), L, W, ang = oriented_box(poly)
    if size is not None:
        length_ratio, width_ratio = float(size[0]) / max(L, 1e-6), float(size[1]) / max(W, 1e-6)
    if align is not None:                             # parallel to a wall, `setback` m behind it
        e = _pick_edge(Zone("_", poly, 0.0, 1.0), align)
        l, w = max(L * length_ratio, 1.0), max(W * width_ratio, 1.0)
        if size is None and e.length < l:
            l = max(e.length * 0.9, 1.0)
        p = e.point(e.length / 2 + shift[0] * (e.length - l) / 2, 0.0, -(setback + w / 2))
        c, ang = (float(p[0]), float(p[1])), e.angle
    else:
        c, l, w, ang = _fit_rect(poly, length_ratio, width_ratio, shift)
    if plan == "rounded":
        shape = _rounded_slab(l, w, max(int(facets), 8), ang, c)
    elif plan == "chamfered" or chamfer > 0:
        shape = _chamfered_rect(l, w, chamfer if chamfer > 0 else 0.12 * w, ang, c)
    else:
        shape = _rect(l, w, ang, c)
    return _clip(shape, poly)


def add_podium_tower_split(b, zone_name, podium_storeys=4, plan="inset", inset=4.0, length_ratio=0.6, width_ratio=0.7,
                           chamfer=0.0, shift=(0.0, 0.0), size=None, align=None, setback=0.0, facets=32,
                           podium_color=None, tower_color=None, names=None):
    """Split a zone into a podium (the full outline, lowest `podium_storeys` floors) and a smaller
    tower plate above it. plan: "inset" (outline pulled in `inset` m on every side), "rect",
    "chamfered" (45-degree corners of `chamfer` m) or "rounded" (round-ended slab cut into `facets`
    equal facets, one per curtain-wall bay). The last three are `length_ratio` x `width_ratio` of
    the outline's bounding rectangle (or `size` = (length, width) in metres) and lie parallel to
    it; `shift` = (along, across) in -1..1 slides the plate toward an end / a side. With `align`
    (compass point or bearing) the plate instead lies parallel to the wall facing that way,
    `setback` m behind it, and shift[0] slides it along that wall. Storey lines are kept; the
    plate is cut to the outline.
    Adds zones "<zone>_podium", "<zone>_tower" (or `names`) and, when colours are given, their masses.
    Returns (podium_name, tower_name). Cost: 2 masses, about 12 to 80 triangles."""
    z = b.zone(zone_name)
    st = _storeys(z)
    if len(st) < 2:                                   # nothing to split: one storey
        color = tower_color if tower_color is not None else podium_color
        if color is not None and f"mass_{zone_name}" not in b.parts:
            b.mass(zone_name, color)
        return zone_name, zone_name
    names = tuple(names) if names else (f"{zone_name}_podium", f"{zone_name}_tower")
    p = min(max(int(podium_storeys), 1), len(st) - 1)
    plate = _tower_plate(z.polygon, plan, inset, length_ratio, width_ratio, chamfer, shift, facets, size, align, setback)
    _add_zone(b, names[0], z.polygon, st[:p])
    _add_zone(b, names[1], plate, st[p:])
    if podium_color is not None:
        b.mass(names[0], podium_color)
    if tower_color is not None:
        b.mass(names[1], tower_color)
    return names


def _cum(v, k):
    """Cumulative step of tier k (1-based): k * v for a number, v[k-1] for a list."""
    if isinstance(v, (list, tuple)):
        return float(v[min(k, len(v)) - 1]) if v else 0.0
    return float(v) * k


def _tier_plan(poly, box, k, step, end_step, corner_cut, corner_step, corner_style, corner_radius, scales):
    """Plan of tier k (0 = the shaft) of add_setback_tiers."""
    (cx, cy), L, W, ang = box
    if scales:
        s = float(scales[min(k, len(scales)) - 1]) if k else 1.0
        c = poly.centroid
        p = affinity.scale(poly, s, s, origin=(c.x, c.y))
        return p if k == 0 else _largest(p.intersection(poly), 1.0)
    a, e = (_cum(step, k), _cum(end_step, k)) if k else (0.0, 0.0)
    cut = corner_cut + (_cum(corner_step, k) if k else 0.0)
    p = poly
    if a > 0:
        p = _largest(poly.buffer(-a, join_style=2), 1.0)
        if p is None:
            return None
    l, w = L - 2 * a - 2 * e, W - 2 * a
    if l < 2.0 or w < 2.0:
        return None
    if cut > 0 or (corner_style == "round" and corner_radius > 0):
        if corner_style == "round":
            shape = _stepped_corner_plan(l, w, cut, corner_radius + 1.4 * cut, ang, (cx, cy))
        else:
            shape = _chamfered_rect(l, w, cut, ang, (cx, cy))
        p = _largest(p.intersection(shape), 1.0)
    elif e > 0:
        p = _largest(p.intersection(_rect(l, W + 2.0, ang, (cx, cy))), 1.0)
    return p


def add_setback_tiers(b, zone_name, tier_storeys=(3, 2), step=2.5, end_step=0.0, corner_cut=0.0, corner_step=0.0,
                      corner_style="chamfer", corner_radius=0.0, scales=None, body_color=None, names=None):
    """Stepped top: the highest sum(`tier_storeys`) floors of a zone become setback tiers, the rest
    stays as the shaft. Each tier is the outline pulled in `step` m more on every side; `end_step`
    cuts both ends of the long axis instead (slab ends stepping in), `corner_step` cuts the corners
    back further each tier ("chamfer" or "round" style; `corner_cut` / `corner_radius` shape the
    shaft's own corners). Steps may be lists of cumulative metres per tier. `scales` (one factor per
    tier, about the centroid) replaces the steps. Tiers too small to build are dropped.
    Adds zones "<zone>_shaft", "<zone>_tier1", ... (or `names`), with masses when `body_color` is
    given. Returns the zone names, shaft first. Cost: one mass per tier (12 to 60 triangles each)."""
    z = b.zone(zone_name)
    st = _storeys(z)
    box = oriented_box(z.polygon)
    args = (step, end_step, corner_cut, corner_step, corner_style, corner_radius, scales)
    tiers, room = [], len(st) - 1
    for k, t in enumerate(tier_storeys, 1):
        t = min(int(t), room)
        plan = _tier_plan(z.polygon, box, k, *args) if t >= 1 else None
        if plan is None or plan.area < max(8.0, 0.06 * z.polygon.area):
            break
        tiers.append((t, plan))
        room -= t
    shaft = _tier_plan(z.polygon, box, 0, *args)
    shaft = z.polygon if shaft is None else shaft
    n_shaft = len(st) - sum(t for t, _ in tiers)
    names = list(names) if names else [f"{zone_name}_shaft"] + [f"{zone_name}_tier{k + 1}" for k in range(len(tiers))]
    out = [names[0]]
    _add_zone(b, names[0], shaft, st[:n_shaft])
    i = n_shaft
    for k, (t, plan) in enumerate(tiers):
        _add_zone(b, names[k + 1], plan, st[i:i + t])
        out.append(names[k + 1])
        i += t
    if body_color is not None:
        for nm in out:
            b.mass(nm, body_color)
    return out


def _cut_toward(poly, direction, distance, keep=None):
    """Plan with a strip `distance` deep removed from every side that faces `direction`."""
    d = np.asarray(direction, float)
    d = d / np.linalg.norm(d)
    p = poly.intersection(affinity.translate(poly, -d[0] * distance, -d[1] * distance))
    if keep is not None:
        p = unary_union([p, keep.intersection(poly)])
    return _largest(p.buffer(-0.5).buffer(0.5, join_style=2), 1.0)


def add_terraced_podium(b, zone_name, steps=2, step_storeys=1, depth=6.0, toward=None, keep_zone=None,
                        wall_color=_STONE, glass_color=_WINDOW, deck_color=_LAWN, rail_color=_GLASS_PALE,
                        rail_height=1.1, sill=1.0, head=0.8, prefix=None):
    """Podium that steps back in terraces. The top `steps` x `step_storeys` floors of the zone form
    the terraces (`step_storeys` may list the storeys of each terrace, lowest first): each is
    `depth` m further back, on the sides facing `toward` (compass point or
    bearing: terraces looking at a view, or climbing a slope) or on every side (toward=None).
    `keep_zone` names a zone whose plan is never cut (a tower foot). Every tier gets its mass, ribbon
    windows, a deck finish and a glass balustrade on the step.
    Adds zones "<prefix>_1" (lowest) ... and parts "<prefix>_wall_k", "<prefix>_bands_k",
    "<prefix>_deck_k", "<prefix>_rail_k"; prefix defaults to the zone name. Returns the zone names.
    Builds the solid itself. Cost: about 150 triangles per tier on a simple outline."""
    z = b.zone(zone_name)
    st = _storeys(z)
    prefix = prefix or zone_name
    keep = b.zone(keep_zone).polygon.buffer(3.0) if keep_zone else None
    if isinstance(step_storeys, (list, tuple)):
        pers = [max(int(v), 1) for v in step_storeys][:max(int(steps), 0)]
    else:
        pers = [max(int(step_storeys), 1)] * max(int(steps), 0)
    while pers and sum(pers) > len(st) - 1:
        pers.pop()
    n_steps = len(pers)
    plans = [z.polygon]
    for k in range(1, n_steps + 1):
        if toward is None:
            p = _largest(z.polygon.buffer(-depth * k, join_style=2), 1.0)
            if p is not None and keep is not None:
                p = _largest(unary_union([p, keep.intersection(z.polygon)]), 1.0)
        else:
            p = _cut_toward(z.polygon, _compass_vec(toward), depth * k, keep)
        if p is None or p.area < max(10.0, 0.1 * z.polygon.area):
            break
        plans.append(p)
    n_steps = len(plans) - 1
    pers = pers[:n_steps]
    n_base = len(st) - sum(pers)
    names, prev, i = [], None, 0
    for k, poly in enumerate(plans):
        tst = st[i:i + (n_base if k == 0 else pers[k - 1])]
        i += len(tst)
        name = f"{prefix}_{k + 1}"
        zk = _add_zone(b, name, poly, tst)
        b.mass(name, wall_color, name=f"{prefix}_wall_{k + 1}")
        bands = tst if (k or len(tst) == 1) else tst[1:]
        walls = [e for e in _walls(zk, 4.0)]
        if walls:
            b.window_bands(name, glass_color, name=f"{prefix}_bands_{k + 1}", sill=sill, head=head, margin=1.0,
                           storeys=bands, edges=walls)
        if prev is not None:
            step_area = prev.polygon.difference(poly.buffer(0.01))
            if step_area.area > 4:
                _add(b, f"{prefix}_deck_{k}", extrude(step_area, 0.25, prev.top), deck_color, "floor")
                rail = step_area.difference(step_area.buffer(-0.12, join_style=2)).difference(poly.buffer(0.3))
                if rail.area > 0.2:
                    _add(b, f"{prefix}_rail_{k}", extrude(rail, rail_height, prev.top), rail_color, "balcony")
        names.append(name)
        prev = zk
    return names


def _ring_at(sections, z):
    """Ring of a lofted shaft at height z: linear blend between the key sections around it."""
    for (r0, z0), (r1, z1) in zip(sections[:-1], sections[1:]):
        if z <= z1 or z1 >= sections[-1][1]:
            t = min(max((z - z0) / max(z1 - z0, 1e-6), 0.0), 1.0)
            return (1 - t) * np.asarray(r0) + t * np.asarray(r1)
    return np.asarray(sections[-1][0])


def _facet_ribbons(sections, bands, proud=0.1):
    verts, faces = [], []
    for z0, z1 in bands:
        lo, hi = _ring_at(sections, z0), _ring_at(sections, z1)
        n = len(lo)
        for i in range(n):
            j = (i + 1) % n
            e = lo[j] - lo[i]
            L = np.linalg.norm(e)
            if L < 0.3:
                continue
            nrm = np.array([e[1], -e[0]]) / L * proud
            k = len(verts)
            verts += [(*(lo[i] + nrm), z0), (*(lo[j] + nrm), z0), (*(hi[j] + nrm), z1), (*(hi[i] + nrm), z1)]
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False) if verts else None


def _facet_lines(sections, spacing=None, width=0.3, proud=0.2):
    """Bars lying on a faceted shaft between key sections: the ridges (spacing=None) or fins across each facet."""
    bars = []
    for (r0, z0), (r1, z1) in zip(sections[:-1], sections[1:]):
        r0, r1 = np.asarray(r0), np.asarray(r1)
        c0, c1 = r0.mean(axis=0), r1.mean(axis=0)
        r0 = r0 + (r0 - c0) / np.linalg.norm(r0 - c0, axis=1, keepdims=True) * proud
        r1 = r1 + (r1 - c1) / np.linalg.norm(r1 - c1, axis=1, keepdims=True) * proud
        n = len(r0)
        for i in range(n):
            j = (i + 1) % n
            if spacing is None:
                fr = [0.0]
            else:
                m = int(max(np.linalg.norm(r0[j] - r0[i]), np.linalg.norm(r1[j] - r1[i])) // spacing)
                fr = [k / (m + 1) for k in range(1, m + 1)]
            for f in fr:
                p0 = (1 - f) * r0[i] + f * r0[j]
                p1 = (1 - f) * r1[i] + f * r1[j]
                bars.append(beam((p0[0], p0[1], z0), (p1[0], p1[1], z1), width))
    return _merge(bars)


def add_faceted_shaft(b, zone_name, glass_color=_GLASS, spandrel_color=_STEEL, ridge_color=_METAL,
                      keys=((0.0, 1.0, 0.3, 0.08), (0.5, 1.0, 0.08, 0.3), (1.0, 0.92, 0.2, 0.2)),
                      spandrel=1.0, fin_spacing=0.0, first_storey=0, last_storey=None, name=None):
    """Faceted ('polyhedral') glass shaft in place of a plain block: an octagon fitted in the zone's
    plan and lofted through key sections, so the corner cuts change with height. `keys` =
    [(height fraction, plan scale, cut A, cut B), ...] rising from 0 to 1; cut A applies to one
    diagonal pair of corners and cut B to the other, as fractions of the short side (swap them
    between keys and the facets lean). Glass ribbon per storey per facet, metal bars on the ridges,
    optional fins every `fin_spacing` m across the facets. Returns (foot outline, top outline) as
    xy lists, e.g. for a crown zone on top.
    Parts: <name>_body, <name>_glass, <name>_ridges (, <name>_fins); name defaults to the zone name.
    Builds the solid itself.
    Cost: about 16 triangles per storey + 100 per key section (about 500 on 12 storeys)."""
    z = b.zone(zone_name)
    st = _storeys(z, first_storey, last_storey)
    if not st:
        return None
    name = name or zone_name
    c, L, W, ang = _fit_rect(z.polygon)
    z0, z1 = st[0].z0, st[-1].z1
    ks = sorted(keys, key=lambda k: k[0])
    if len(ks) < 2:
        ks = [(0.0, 1.0, 0.2, 0.2), (1.0, 1.0, 0.2, 0.2)]
    sections = []
    for f, s, ca, cb in ks:
        a, c2 = ca * W * s, cb * W * s
        sections.append((_octagon(L * s, W * s, (a, c2, a, c2), ang, c), z0 + min(max(f, 0.0), 1.0) * (z1 - z0)))
    levels = sorted({round(z0, 3), round(z1, 3)} | {round(zz, 3) for _, zz in sections})
    b.add(f"{name}_body", loft([(_ring_at(sections, zz), zz) for zz in levels]), spandrel_color, "wall")
    _add(b, f"{name}_glass", _facet_ribbons(sections, [(s.z0, s.z1 - spandrel) for s in st if s.height - spandrel > 0.3]),
         glass_color, "glass")
    _add(b, f"{name}_ridges", _facet_lines(sections, None, 0.4), ridge_color, "structure")
    if fin_spacing > 0:
        _add(b, f"{name}_fins", _facet_lines(sections, fin_spacing, 0.2), ridge_color, "structure")
    return [tuple(p) for p in sections[0][0]], [tuple(p) for p in sections[-1][0]]
