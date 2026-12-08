"""Fabric kit, part 1: the bay grammar and the cheap wall-mounted shapes every other fabric module uses.

The ordinary buildings of the city (housing, shops, podiums, heritage) are described wall by wall:
`_layout_bays` cuts every wall of a zone into bays and gives each bay a role letter from a pattern
string ("BWWB": balcony, window, window, balcony). Each L4 skill then draws on the bays whose role it
is told to serve, so one pattern string keeps windows, balconies, air-conditioners and cages aligned.

Helpers (underscore) are not skills; the public shape_* functions are the L5 skills.
"""
from cityagent.sdk import *
import math
import numpy as np


# --------------------------------------------------------------------------- helpers

class _LocalWall:
    """Stand-in for an Edge in a wall's own frame: +x along the wall, -y out of the building, so a
    mesh built on it can be put on a real wall with place_on_wall()."""
    length = 1.0
    index = -1
    angle = 0.0
    facing = "S"
    direction = np.array([1.0, 0.0])
    normal = np.array([0.0, -1.0])

    def point(self, u, z=0.0, out=0.0):
        return np.array([u, -out, z])


_LOCAL = _LocalWall()


def _outline(zone, simplify=0.4):
    """The outline zone.edges() walks (and b.mass(simplify=0.4) extrudes)."""
    q = zone.polygon.simplify(simplify) if simplify else zone.polygon
    return q if q.is_valid and q.area > 0 else zone.polygon


def _storey_range(zone, first_storey=1, last_storey=None):
    """Storeys first..last of a zone, counted like a resident does: 1 is the ground storey.
    last_storey None means the top storey, a negative number counts down from the top."""
    n = len(zone.storeys)
    last = n if last_storey is None else (n + 1 + last_storey if last_storey < 0 else min(last_storey, n))
    return zone.storeys[max(int(first_storey), 1) - 1:max(int(last), 0)]


def _bays(length, bay, margin=0.0):
    """Split a wall `length` long into equal bays close to `bay` wide -> [(u0, u1), ...]."""
    n = max(1, int(round((length - 2 * margin) / max(bay, 0.5))))
    w = (length - 2 * margin) / n
    return [(margin + k * w, margin + (k + 1) * w) for k in range(n)]


def _layout_bays(zone, pattern="W", bay=3.3, margin=0.5, min_length=3.0, fit="bays", short_role=None):
    """Divide every wall of a zone into equal bays about `bay` metres wide and give each bay a role
    letter from `pattern`, tiled along the wall and centred (W window, w small window, B balcony,
    Y bay window, S stair core, N recess slot, A air-conditioner niche, "-" blank: letters are free).
    `pattern` is one string for all walls or a dict {edge index | facing | "*": string}; a wall with
    an empty string is skipped. fit="units" adjusts the bay width so whole patterns fit.
    `short_role` gives walls too short for a bay (but at least 1.6 m) one narrow bay of that role.
    Returns a list of dicts: edge, k (bay number), n (bays on that wall), u0, u1 (metres), role."""
    out = []
    bay = max(float(bay), 1.0)
    for e in zone.edges(min_length=min(min_length, 1.6) if short_role else min_length):
        pat = pattern
        if isinstance(pattern, dict):
            pat = pattern.get(e.index, pattern.get(e.facing, pattern.get("*", "")))
        span = e.length - 2 * margin
        if not pat:
            continue
        if span < 0.6 * bay or e.length < min_length:
            if short_role and short_role != "-" and e.length >= 1.6:
                m = min(margin, 0.2)
                out.append({"edge": e, "k": 0, "n": 1, "u0": m, "u1": e.length - m, "role": short_role})
            continue
        n = max(1, int(round(span / bay)))
        if fit == "units" and n >= len(pat):
            n = len(pat) * max(1, int(round(span / (bay * len(pat)))))
        w = span / n
        shift = (-(-n // len(pat)) * len(pat) - n) // 2
        for k in range(n):
            role = pat[(k + shift) % len(pat)]
            if role != "-":
                out.append({"edge": e, "k": k, "n": n, "u0": margin + k * w, "u1": margin + (k + 1) * w, "role": role})
    return out


def _bays_with(zone, roles, pattern="W", bay=3.3, margin=0.5, fit="bays", short_role=None):
    """The bays of `_layout_bays` whose role letter is one of `roles` (a string of letters)."""
    return [d for d in _layout_bays(zone, pattern, bay, margin, fit=fit, short_role=short_role) if d["role"] in roles]


def _split_edges(zone, min_length=2.0):
    """Sort a zone's walls into (eave walls, gable walls) relative to its long axis (the ridge)."""
    ang = oriented_box(zone.polygon)[3]
    eave, gable = [], []
    for e in zone.edges(min_length=min_length):
        (eave if abs(math.cos(math.radians(e.angle - ang))) > 0.7 else gable).append(e)
    return eave, gable


def _pick_edge(zone, edge=None, facing=None, min_length=2.0):
    """One wall of a zone: `edge` itself, an edge index, the longest wall facing `facing`, or the longest."""
    if edge is not None and not isinstance(edge, (int, np.integer)):
        return edge
    es = zone.edges(min_length=min_length) or zone.edges(min_length=0.0)
    if not es:
        return None
    if edge is not None:
        hit = [e for e in es if e.index == int(edge)]
        if hit:
            return hit[0]
    if facing:
        hit = [e for e in es if e.facing == facing or e.facing in facing]
        if hit:
            return max(hit, key=lambda q: q.length)
    return max(es, key=lambda q: q.length)


def _grade_storey(zone, z_grade, tol=1.5):
    """Index of the storey at street level: the first one whose floor is at most `tol` below the ground."""
    for i, s in enumerate(zone.storeys):
        if s.z0 >= z_grade - tol:
            return i
    return max(len(zone.storeys) - 1, 0)


def _in_ring(ring, x, y):
    inside = False
    n = len(ring)
    for i in range(n):
        x0, y0 = ring[i][0], ring[i][1]
        x1, y1 = ring[(i + 1) % n][0], ring[(i + 1) % n][1]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def _in_poly(poly, x, y):
    """Point-in-polygon for a shapely polygon (holes respected) or a plain ring of (x, y)."""
    if isinstance(poly, (list, tuple)):
        return _in_ring(poly, x, y)
    if poly.is_empty:
        return False
    if poly.geom_type != "Polygon":
        return any(_in_poly(g, x, y) for g in poly.geoms)
    if not _in_ring(list(poly.exterior.coords)[:-1], x, y):
        return False
    return not any(_in_ring(list(r.coords)[:-1], x, y) for r in poly.interiors)


def _rect(x, y, length, width, angle):
    """Footprint of a box `length` x `width` centred on (x, y), turned by `angle` degrees."""
    r = Polygon([(-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2)])
    return affinity.translate(affinity.rotate(r, angle, origin=(0, 0)), x, y)


def _roof_region(zone, margin=1.0):
    """Clear roof of a zone `margin` in from every edge (courtyards stay holes); may be empty."""
    p = _outline(zone).buffer(-margin, join_style=2)
    if p.is_empty:
        return p
    return max(p.geoms, key=lambda g: g.area) if p.geom_type != "Polygon" else p


def _roof_spots(zone, fractions, margin=2.0, keep_out=(), step=0.5):
    """Places to stand things on the roof of an irregular zone: one point per fraction (0..1) along
    its long axis, centred on the widest clear run across the roof at that station (`margin` from
    the edge, outside courtyards and every `keep_out` ring).
    Returns [(x, y, clear_width, axis_angle_degrees), ...]."""
    (cx, cy), L, W, ang = oriented_box(zone.polygon)
    a = math.radians(ang)
    ax, ay = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    region = _roof_region(zone, margin)
    out = []
    if region.is_empty:
        return out
    step = max(step, W / 80.0)
    for f in fractions:
        base = np.array([cx, cy]) + ax * (f - 0.5) * L
        runs, cur = [], []
        for t in np.arange(-W / 2, W / 2 + step, step):
            p = base + ay * t
            if _in_poly(region, p[0], p[1]) and not any(_in_poly(k, p[0], p[1]) for k in keep_out):
                cur.append(t)
            elif cur:
                runs.append(cur)
                cur = []
        if cur:
            runs.append(cur)
        if runs:
            r = max(runs, key=len)
            p = base + ay * (r[0] + r[-1]) / 2
            out.append((float(p[0]), float(p[1]), float(r[-1] - r[0]), ang))
    return out


def _add(b, name, meshes, color, semantic):
    """b.add for a list of meshes; nothing is added when the list is empty."""
    ms = [m for m in meshes if m is not None and len(m.faces)]
    if ms:
        return b.add(name, merge(ms), color, semantic)
    return None


# --------------------------------------------------------------------------- L5 shapes

def shape_wall_box(edge=None, u0=0.0, u1=1.0, z0=0.0, z1=1.0, depth=0.5, faces="ftblr", out0=0.0):
    """Box standing on a wall between u0..u1 along it and z0..z1 in height, from `out0` to
    `out0 + depth` off the wall, built only from the faces asked for: f front, t top, b bottom,
    l left, r right, k back. A wall-mounted box never needs its back (10 triangles instead of 12);
    a tall strip needs only "flr" (6). edge=None builds it in the wall's own frame (+x along the
    wall, -y outward) for place_on_wall(). Cost: 2 triangles per face."""
    e = _LOCAL if edge is None else edge
    pts = [e.point(u, z, o) for o in (out0, out0 + depth) for (u, z) in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
    quads = {"f": (4, 5, 6, 7), "r": (5, 1, 2, 6), "l": (0, 4, 7, 3), "t": (7, 6, 2, 3), "b": (0, 1, 5, 4), "k": (1, 0, 3, 2)}
    tris = []
    for c in faces:
        q = quads[c]
        tris += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return mesh_from(pts, tris)


def shape_two_sided_quad(p0=(0.0, 0.0, 0.0), p1=(1.0, 0.0, 0.0), p2=(1.0, 1.0, 0.0), p3=(0.0, 1.0, 0.0)):
    """Thin sheet through four corner points, visible from both sides (awnings, sheet roofs,
    washing). Cost: 4 triangles."""
    return mesh_from([p0, p1, p2, p3], [(0, 1, 2), (0, 2, 3), (2, 1, 0), (3, 2, 0)])


def shape_tent_strip(p0=(0.0, 0.0, 0.0), p1=(0.0, 2.0, 0.0), half_width=(0.09, 0.0, 0.0), up=(0.0, 0.0, 0.1)):
    """Open ridge-shaped strip from p0 to p1: a cheap raised rib for tile rows (瓦垄), glazing bars
    and standing seams. `half_width` and `up` are 3D offsets: sideways to each foot and up to the
    crest. Cost: 4 triangles."""
    p0, p1, hw, up = (np.asarray(v, float) for v in (p0, p1, half_width, up))
    v = [p0 - hw, p0 + hw, p0 + up, p1 - hw, p1 + hw, p1 + up]
    return mesh_from(v, [(0, 2, 5), (0, 5, 3), (2, 1, 4), (2, 4, 5)])


def shape_sloped_slab(edge=None, u0=0.0, u1=4.0, z_wall=3.0, depth=0.9, drop=0.35, thickness=0.1):
    """Lean-to slab on a wall (pent eave, shop canopy, tin awning): starts at height `z_wall` on the
    wall and falls `drop` over `depth` metres out. edge=None builds it in the wall's own frame.
    Cost: 12 triangles."""
    e = _LOCAL if edge is None else edge
    top = [e.point(u0, z_wall, 0), e.point(u1, z_wall, 0), e.point(u1, z_wall - drop, depth), e.point(u0, z_wall - drop, depth)]
    v = top + [p - np.array([0, 0, thickness]) for p in top]
    f = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7)]
    m = mesh_from(v, f)
    m.fix_normals()
    return m


def shape_shed(length=4.5, width=3.0, low=2.3, high=2.8, part="all", overhang=0.25):
    """Lean-to shed (a room added on a roof, a kiosk, a bike store): a box `length` x `width` whose
    top slopes from `high` at the back (y = +width/2) to `low` at the front, under a sheet roof
    that overhangs by `overhang`. part = "walls", "roof" or "all". Cost: 10 + 4 triangles."""
    x, y = length / 2, width / 2
    v = [(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0), (-x, -y, low), (x, -y, low), (x, y, high), (-x, y, high)]
    f = [(0, 1, 5), (0, 5, 4), (1, 2, 6), (1, 6, 5), (2, 3, 7), (2, 7, 6), (3, 0, 4), (3, 4, 7), (4, 5, 6), (4, 6, 7)]
    k = (high - low) / max(width, 0.1)
    o = overhang
    roof = shape_two_sided_quad((-x - o, -y - o, low - k * o + 0.06), (x + o, -y - o, low - k * o + 0.06),
                                (x + o, y + o, high + k * o + 0.06), (-x - o, y + o, high + k * o + 0.06))
    walls = mesh_from(v, f)
    if part == "walls":
        return walls
    if part == "roof":
        return roof
    return merge([walls, roof])


def shape_arch_spandrel(edge=None, ua=0.0, ub=2.4, z_spring=2.0, z_top=4.0, proud=0.0, soffit=0.0, segments=6,
                        ring=0.0, part="panel"):
    """Wall panel with a round-arched opening between ua and ub: the arch springs at `z_spring` and
    the panel runs up to `z_top` (the spandrel of an arcade bay). `soffit` > 0 adds the underside of
    the arch that deep. part="ring" returns instead the archivolt band `ring` wide round the arch.
    edge=None builds it in the wall's own frame. Cost: 2 * segments triangles per layer."""
    e = _LOCAL if edge is None else edge
    r, uc, n = (ub - ua) / 2, (ua + ub) / 2, max(int(segments), 2)
    ts = np.linspace(0, math.pi, n + 1)
    arc = [(uc - r * math.cos(t), z_spring + r * math.sin(t)) for t in ts]
    if part == "ring":
        w = ring if ring > 0 else 0.25
        rv = [e.point(u, zz, proud + 0.04) for u, zz in arc]
        rv += [e.point(uc - (r + w) * math.cos(t), z_spring + (r + w) * math.sin(t), proud + 0.04) for t in ts]
        rf = []
        for i in range(n):
            rf += [(i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i)]
        return mesh_from(rv, rf)
    v = [e.point(u, zz, proud) for u, zz in arc] + [e.point(u, z_top, proud) for u, zz in arc]
    f = []
    for i in range(n):
        f += [(i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i)]
    if soffit > 0:
        k = len(v)
        v += [e.point(u, zz, proud - soffit) for u, zz in arc]
        for i in range(n):
            f += [(i, k + i, k + i + 1), (i, k + i + 1, i + 1)]
    return mesh_from(v, f)


def shape_gable_roof(length=12.0, width=8.0, pitch=0.5, eave=0.8, verge=0.4, part="all", tile_spacing=0.7,
                     ridge_h=0.3, spans=1, thickness=0.14, upturn=0.0):
    """Double-pitched roof (双坡) over a rectangle `length` x `width` centred on the origin, eaves
    line at z = 0, ridge along x. `pitch` = rise / half span; `eave` and `verge` are the overhangs
    at the eave and gable sides; `spans` parallel gables across the width; `tile_spacing` the
    distance between tile ribs (瓦垄; 0 = none); `upturn` lifts the ridge ends.
    part = "gable" (attic prism closing the ends), "tiles", "ribs", "ridge" or "all".
    Cost per span: 8 (prism) + 24 (two slabs) + 12 (ridge) + 8 per tile rib."""
    L, W = float(length), float(width)
    spans = max(int(spans), 1)
    w = W / spans
    rise = pitch * w / 2
    Lt = L + 2 * verge
    slabs, ribs, ridges, gables = [], [], [], []
    for k in range(spans):
        yc = -W / 2 + (k + 0.5) * w
        x0, x1 = -L / 2, L / 2
        v = [(x0, yc - w / 2, 0), (x0, yc + w / 2, 0), (x0, yc, rise), (x1, yc - w / 2, 0), (x1, yc + w / 2, 0), (x1, yc, rise)]
        f = [(0, 2, 1), (3, 4, 5), (0, 1, 4), (0, 4, 3), (1, 2, 5), (1, 5, 4), (2, 0, 3), (2, 3, 5)]
        prism = mesh_from(v, f)
        prism.fix_normals()
        gables.append(prism)
        for side in (-1, 1):
            outer = (side < 0 and k == 0) or (side > 0 and k == spans - 1)
            ev = eave if outer else 0.0
            p0 = np.array([yc, rise])
            p1 = np.array([yc + side * (w / 2 + ev), -ev * pitch])
            d = p1 - p0
            s_len = float(np.linalg.norm(d))
            phi = math.atan2(d[1], d[0])
            nrm = np.array([-math.sin(phi), math.cos(phi)])
            if nrm[1] < 0:
                nrm = -nrm
            mid = (p0 + p1) / 2 + nrm * thickness / 2
            slab = rotate(box(Lt, s_len, thickness), math.degrees(phi), (1, 0, 0))
            slabs.append(translate(slab, 0, mid[0], mid[1]))
            if tile_spacing > 0:
                n = max(2, int(round(Lt / tile_spacing)))
                off = nrm * thickness
                for i in range(n + 1):
                    x = -Lt / 2 + 0.06 + i * (Lt - 0.12) / n
                    ribs.append(shape_tent_strip((x, p0[0] + off[0], p0[1] + off[1]), (x, p1[0] + off[0], p1[1] + off[1]),
                                                 (0.09, 0, 0), (0, nrm[0] * 0.1, nrm[1] * 0.1)))
        zr = rise + thickness
        ridges.append(box(Lt + 0.1, 0.34, ridge_h, (0, yc, zr + ridge_h / 2 - 0.05)))
        if upturn > 0:
            for sx in (-1, 1):
                ridges.append(beam((sx * (Lt / 2 - 1.0), yc, zr + ridge_h * 0.6), (sx * (Lt / 2 + 0.15), yc, zr + ridge_h * 0.6 + upturn), 0.2, 0.22))
    groups = {"gable": gables, "tiles": slabs, "ribs": ribs, "ridge": ridges}
    if part in groups:
        return merge(groups[part]) if groups[part] else None
    return merge(gables + slabs + ribs + ridges)


# --------------------------------------------------------------------------- L4: grounded massing

def add_grounded_mass(b, zone_name, color=(0.78, 0.76, 0.70), under_color=None, columns=False, column_spacing=6.0,
                      column_size=0.7, simplify=0.4, semantic="wall", name=None):
    """Solid block for a zone, built from the same simplified outline zone.edges() walks (so flat
    facade panels never sink into the jogs of a mapped polygon), and never floating: a zone whose
    base is above the ground and that no lower zone carries is either carried down to its support
    as a plain block in `under_color` (a tower standing in a podium that is mapped as another
    building) or, with columns=True, stood on square columns every `column_spacing` m round its
    edge (a bridge between blocks, a raised hall).
    Parts: mass_<zone> (, <name>_under or <name>_columns). Returns the height it stands on.
    Cost: about 4 triangles per outline corner, + 10 per column."""
    z = b.zone(zone_name)
    name = name or f"mass_{zone_name}"
    poly = _outline(z, simplify)
    b.add(name, extrude(poly, max(z.height, 0.3), z.base), color, semantic)
    if z.base <= 0.25:
        return 0.0
    support, cover = 0.0, 0.0
    for other in b.zones.values():
        if other is z or other.base >= z.base - 0.01 or other.top < 0.5:
            continue
        ov = other.polygon.buffer(0).intersection(poly.buffer(0)).area / max(poly.area, 1e-6)
        if ov > 0.02:
            cover += ov
            support = max(support, min(other.top, z.base)) if ov > 0.5 else support
    if cover >= 0.8 and support >= z.base - 0.25:
        return z.base                                       # stands on a lower zone already
    foot = support if cover >= 0.8 else 0.0
    if columns:
        ms = []
        pts = []
        for e in z.edges(min_length=1.0):
            n = max(1, int(round(e.length / max(column_spacing, 1.0))))
            pts += [e.point(k * e.length / n, 0.0, -column_size * 0.6) for k in range(n)]
        if not pts:
            c = poly.centroid
            pts = [np.array([c.x, c.y, 0.0])]
        for p in pts:
            ms.append(box(column_size, column_size, z.base - foot, (p[0], p[1], (z.base + foot) / 2)))
        b.add(name + "_columns", merge(ms), under_color or color, "column")
    else:
        b.add(name + "_under", extrude(poly, z.base - foot, foot), under_color or color, semantic)
    return foot
