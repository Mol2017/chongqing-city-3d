"""Private helpers shared by the modern-tower skill family (modern_*.py). No skills live here.

Conventions of the family
  * L4 skills are `add_<thing>(b, zone_name, ...)`. They read the zone, never a fixed name or size.
  * Facade and roof skills decorate an EXISTING mass: call `b.mass(zone, colour)` first (the mass
    colour is what shows between the panels). Massing skills (podium/tower split, setback tiers,
    terraces, faceted shaft) create zones and, when given a body colour, their masses.
  * Part names derive from the zone: "<zone>_glass", "<zone>_fins", ... `name=` overrides the stem
    (for a skill that makes one main part, `name` is that part's name).
  * `facing` picks a wall: None = the longest wall, a compass point "S" / "SW" (or a list of them),
    or a compass bearing in degrees (0 = north, 90 = east).
  * Storey ranges are Python slices over zone.storeys: first_storey=2 skips the two lowest floors.
"""
from cityagent.sdk import *

# Angles live at module level: the form check rejects numeric literals over 60 inside a skill.
_RIGHT = 90.0
_HALF_TURN = 180.0
_TURN = 360.0

# Default palette (hazy Chongqing light: no pure white, no pure black).
_GLASS = hex_color("#4d7693")
_GLASS_DARK = hex_color("#2f4a5e")
_GLASS_PALE = hex_color("#7fa6bf")
_WINDOW = hex_color("#3d5562")
_METAL = hex_color("#cfd4d8")
_STEEL = hex_color("#9aa3aa")
_STONE = hex_color("#aaa69c")
_STONE_DARK = hex_color("#8a8e92")
_TRIM = hex_color("#ddd8cc")
_LOUVRE = hex_color("#46525d")
_ROOF = hex_color("#6f7478")
_DARK = hex_color("#3b4046")
_SCREEN = hex_color("#18222e")
_GOLD = hex_color("#c7a23a")
_MARK = hex_color("#e8d24a")
_LAWN = hex_color("#7d9a5f")
_TREE = hex_color("#4f7f3a")
_BEACON = hex_color("#d8493a")

_COMPASS = {"N": 0.0, "NE": 45.0, "E": 90.0, "SE": 135.0, "S": 180.0, "SW": 225.0, "W": 270.0, "NW": 315.0}
_Point = type(Polygon([(0, 0), (1, 0), (0, 1)]).centroid)


# ----------------------------------------------------------------------------- polygons

def _as_poly(p):
    """Shapely polygon from a polygon or a list of xy points."""
    if isinstance(p, Polygon):
        return p
    return Polygon([tuple(q[:2]) for q in p])


def _largest(g, min_area=0.05):
    """Largest polygon of a shapely result, or None."""
    if g is None or g.is_empty:
        return None
    if g.geom_type == "Polygon":
        return g if g.area > min_area else None
    ps = [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon" and q.area > min_area]
    return max(ps, key=lambda q: q.area) if ps else None


def _inset(poly, d, min_area=1.0):
    """Polygon shrunk by d (largest piece); the shrink is halved until something is left."""
    d = float(d)
    if d <= 0:
        return poly
    for _ in range(8):
        p = _largest(poly.buffer(-d, join_style=2), min_area)
        if p is not None:
            return p
        d *= 0.5
    return poly


def _inner_point(poly):
    """A point well inside a plan: the centroid if it is deep enough, else the deepest point."""
    c = poly.centroid
    size = math.sqrt(max(poly.area, 1e-6))
    if poly.contains(c) and poly.boundary.distance(c) > 0.2 * size:
        return (c.x, c.y)
    lo, hi, best = 0.0, size, poly.representative_point()
    for _ in range(10):
        mid = (lo + hi) / 2
        q = _largest(poly.buffer(-mid), 1e-4)
        if q is None:
            hi = mid
        else:
            lo, best = mid, q.representative_point()
    return (best.x, best.y)


def _inner_radius(poly, xy):
    """Distance from an inside point to the nearest wall."""
    return float(poly.boundary.distance(_Point(xy[0], xy[1])))


def _rect(length, width, angle=0.0, center=(0.0, 0.0)):
    p = Polygon([(-length / 2, -width / 2), (length / 2, -width / 2), (length / 2, width / 2), (-length / 2, width / 2)])
    return affinity.translate(affinity.rotate(p, angle, origin=(0, 0)), center[0], center[1])


def _chamfered_rect(length, width, chamfer, angle=0.0, center=(0.0, 0.0)):
    """Rectangle with four 45-degree corner cuts (8 points, counter-clockwise)."""
    l, w = length / 2, width / 2
    c = max(min(chamfer, l - 0.3, w - 0.3), 0.0)
    if c < 0.02:
        return _rect(length, width, angle, center)
    p = Polygon([(-l + c, -w), (l - c, -w), (l, -w + c), (l, w - c), (l - c, w), (-l + c, w), (-l, w - c), (-l, -w + c)])
    return affinity.translate(affinity.rotate(p, angle, origin=(0, 0)), center[0], center[1])


def _octagon(length, width, chamfers, angle=0.0, center=(0.0, 0.0)):
    """Rectangle with its own chamfer on each corner (SE, NE, NW, SW in its own frame), as 8 xy points."""
    l, w = length / 2, width / 2
    lim = min(l, w) * 0.95
    c0, c1, c2, c3 = [min(max(c, 0.3), lim) for c in chamfers]
    pts = np.array([(l - c0, -w), (l, -w + c0), (l, w - c1), (l - c1, w), (-l + c2, w), (-l, w - c2), (-l, -w + c3), (-l + c3, -w)])
    a = math.radians(angle)
    rot = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return pts @ rot.T + np.asarray(center, float)


def _rounded_slab(length, width, facets=32, angle=0.0, center=(0.0, 0.0), power=4.0):
    """Slab plan with rounded ends (superellipse) cut into equal facets."""
    fine = ring(length / 2, width / 2, 4 * facets, center=center, rotation=math.radians(angle), power=power)
    return Polygon(resample_ring(Polygon(fine), facets))


def _stepped_corner_plan(length, width, notch, corner_radius, angle=0.0, center=(0.0, 0.0), arc_segments=5):
    """Rectangle whose corners are notched back by `notch`, each notch refilled by a convex round."""
    r = max(min(corner_radius, length / 2 - 0.5, width / 2 - 0.5), 0.0)
    core = _rect(length - 2 * r, width - 2 * r).buffer(r, resolution=arc_segments) if r > 0.05 else _rect(length, width)
    if notch > 0:
        core = unary_union([core, _rect(max(length - 2 * notch, 1.0), width), _rect(length, max(width - 2 * notch, 1.0))])
    return affinity.translate(affinity.rotate(core, angle, origin=(0, 0)), center[0], center[1])


def _fit_rect(poly, length_ratio=1.0, width_ratio=1.0, shift=(0.0, 0.0)):
    """Rectangle aligned with a plan's bounding rectangle and scaled by the ratios, moved and shrunk
    until it lies inside the plan. Returns (centre, length, width, angle)."""
    (cx, cy), L, W, ang = oriented_box(poly)
    a = math.radians(ang)
    ax, ay = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    l, w = max(L * length_ratio, 1.0), max(W * width_ratio, 1.0)
    c = np.array([cx, cy]) + ax * shift[0] * (L - l) / 2 + ay * shift[1] * (W - w) / 2
    grown = poly.buffer(0.05)
    if grown.contains(_rect(l, w, ang, c)):
        return (float(c[0]), float(c[1])), l, w, ang
    inner = np.array(_inner_point(poly))
    centres = [c, np.array([poly.centroid.x, poly.centroid.y]), inner]
    s = 1.0
    for _ in range(14):                               # the largest scale that fits at any candidate centre
        for centre in centres:
            if grown.contains(_rect(l * s, w * s, ang, centre)):
                return (float(centre[0]), float(centre[1])), l * s, w * s, ang
        s *= 0.88
    r = max(_inner_radius(poly, inner), 0.5)
    return (float(inner[0]), float(inner[1])), r, r, ang


def _clip(shape, poly, min_area=4.0):
    """`shape` cut to the plan `poly`; falls back to the plan itself when nothing is left."""
    p = _largest(shape.intersection(poly), min_area) if shape is not None else None
    return p if p is not None else poly


def _ring_wall(poly, thickness, z0, height):
    """Hollow ring wall following a plan outline (parapets, screens, rails, copings)."""
    inner = _largest(poly.buffer(-thickness, join_style=2), 0.2)
    shape = poly.difference(inner) if inner is not None else poly
    return extrude(shape, height, z0)


# ----------------------------------------------------------------------------- zones, storeys, walls

def _storeys(z, first=0, last=None):
    """Storeys of a zone as a Python slice; a zone without storeys counts as one tall storey."""
    st = list(z.storeys) or [Storey("L1", z.base, z.top)]
    return st[first:last]


def _add_zone(b, name, poly, storeys, kind="mass"):
    """New zone over a run of storeys of another zone, keeping exactly their floor lines."""
    z = b.add_zone(name, poly, storeys[0].z0, storeys[-1].z1, levels=len(storeys), kind=kind)
    z.storeys = list(storeys)
    return z


def _walls(z, min_length=1.0, simplify=0.05, poly=None):
    """Walls of a zone (or of another plan standing on the same levels), short jogs dropped."""
    if poly is not None:
        z = Zone("_", poly, z.base, z.top)
    return z.edges(min_length=min_length, simplify=simplify)


def _compass_vec(facing):
    """Unit xy vector of a compass point ("SW") or a compass bearing in degrees (0 north, 90 east)."""
    deg = _COMPASS[facing.upper()] if isinstance(facing, str) else float(facing)
    a = math.radians(deg)
    return np.array([math.sin(a), math.cos(a)])


def _long_axis(poly):
    a = math.radians(oriented_box(poly)[3])
    return np.array([math.cos(a), math.sin(a)])


def _faces(z, which="all", min_length=1.0, simplify=0.05, poly=None):
    """Walls of a zone: "all", "long" (the faces along the long axis of the plan), "ends" (the
    faces across it), or the walls facing given compass point(s)."""
    es = _walls(z, min_length, simplify, poly)
    if which in (None, "all"):
        return es
    if which in ("long", "ends"):
        ax = _long_axis(z.polygon if poly is None else poly)
        end = [abs(float(e.normal @ ax)) > 0.72 for e in es]
        return [e for e, k in zip(es, end) if k == (which == "ends")]
    names = {which.upper()} if isinstance(which, str) else {str(w).upper() for w in which}
    return [e for e in es if e.facing in names]


def _pick_edge(z, facing=None, min_length=6.0, poly=None):
    """One wall of a zone: the longest (facing=None), the longest facing a compass point or one of a
    list of them, or the main wall closest to a compass bearing in degrees."""
    es = []
    for m in (min_length, 3.0, 1.0, 0.3, 0.0):
        es = _walls(z, m, 0.05 if m else 0, poly)
        if es:
            break
    if facing is None:
        return max(es, key=lambda e: e.length)
    if isinstance(facing, (int, float)):
        d = _compass_vec(facing)
        longest = max(e.length for e in es)
        main = [e for e in es if e.length >= 0.25 * longest]
        return max(main, key=lambda e: float(e.normal @ d))
    names = {facing.upper()} if isinstance(facing, str) else {str(f).upper() for f in facing}
    pref = [e for e in es if e.facing in names]
    if not pref and isinstance(facing, str):
        d = _compass_vec(facing)
        longest = max(e.length for e in es)
        return max([e for e in es if e.length >= 0.25 * longest], key=lambda e: float(e.normal @ d))
    return max(pref or es, key=lambda e: e.length)


def _pick_edges(z, facing=None, min_length=1.0):
    """Several walls: "all", or one wall per entry of a list of compass points / bearings."""
    if facing == "all":
        return _walls(z, min_length)
    if isinstance(facing, (list, tuple)):
        out = []
        for f in facing:
            e = _pick_edge(z, f, min_length)
            if all(e.index != o.index for o in out):
                out.append(e)
        return out
    return [_pick_edge(z, facing, min_length)]


def _span(edge, position=0.5, width=None, ratio=None, margin=0.3):
    """(u0, u1) of a stretch of wall centred at `position` (0..1 along the wall), `width` metres
    or `ratio` of the wall long, kept inside the wall."""
    L = edge.length
    m = min(margin, L * 0.1)
    w = width if width is not None else L * (ratio if ratio is not None else 1.0)
    w = max(min(w, L - 2 * m), 0.2)
    uc = min(max(position * L, m + w / 2), L - m - w / 2)
    return uc - w / 2, uc + w / 2


def _stations(edges, spacing):
    """(edge, u) positions about every `spacing` metres round a plan. Long walls are divided evenly,
    ends included; runs of short segments (curves) get one station per `spacing` of arc."""
    out, carry = [], 0.0
    spacing = max(float(spacing), 0.2)
    for i, e in enumerate(edges):
        if e.length >= 0.75 * spacing:
            n = max(int(round(e.length / spacing)), 1)
            nxt = edges[(i + 1) % len(edges)]
            end = e.origin + e.direction * e.length
            # on a smooth curve the next facet starts with a station at this same point
            smooth = (len(edges) > 1 and float(np.linalg.norm(nxt.origin - end)) < 0.05 and float(e.direction @ nxt.direction) > 0.86
                      and nxt.length >= 0.75 * spacing)
            out += [(e, k * e.length / n) for k in range(n + (0 if smooth else 1))]
            carry = 0.0
        else:
            carry += e.length
            if carry >= spacing:
                out.append((e, e.length / 2))
                carry = 0.0
    return out


# ----------------------------------------------------------------------------- cheap meshes

def _fin(edge, u, z0, z1, depth=0.3, width=0.2, sink=0.05):
    """Vertical fin / pier on a wall, centred at u: two cheeks, a face and a top (8 triangles)."""
    u0 = min(max(u - width / 2, 0.0), max(edge.length - width, 0.0))
    u1 = u0 + width
    v = [edge.point(u0, z0, -sink), edge.point(u1, z0, -sink), edge.point(u1, z0, depth), edge.point(u0, z0, depth),
         edge.point(u0, z1, -sink), edge.point(u1, z1, -sink), edge.point(u1, z1, depth), edge.point(u0, z1, depth)]
    f = [(3, 2, 6), (3, 6, 7), (2, 1, 5), (2, 5, 6), (0, 3, 7), (0, 7, 4), (7, 6, 5), (7, 5, 4)]
    return trimesh.Trimesh(vertices=v, faces=f, process=False)


def _ribbons(poly, bands, proud=0.08, simplify=0.05):
    """One flat quad per wall segment per (z0, z1) band, hugging the whole outline (curves included)."""
    p = _largest(poly.buffer(proud, join_style=2).simplify(simplify))
    p = poly if p is None else p
    pts = np.asarray(p.exterior.coords)[:, :2]
    if not p.exterior.is_ccw:
        pts = pts[::-1]
    verts, faces = [], []
    for z0, z1 in bands:
        if z1 - z0 < 0.05:
            continue
        for a, c in zip(pts[:-1], pts[1:]):
            k = len(verts)
            verts += [(a[0], a[1], z0), (c[0], c[1], z0), (c[0], c[1], z1), (a[0], a[1], z1)]
            faces += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
    if not verts:
        return None
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False)


def _merge(meshes):
    ms = [m for m in meshes if m is not None and len(m.faces)]
    return merge(ms) if ms else None


def _add(b, name, meshes, color, semantic, parent=None):
    """Add a part if there is anything to add; returns the part or None."""
    m = _merge(meshes if isinstance(meshes, (list, tuple)) else [meshes])
    if m is None:
        return None
    return b.add(name, m, color, semantic, parent)


def _local_to_wall(mesh, edge, u, z, out=0.0):
    """place_on_wall: mesh modelled with +x along the wall and -y pointing out of the building."""
    return place_on_wall(mesh, edge, u, z, out)


def _disc_on_wall(radius, y0, y1, sections=24):
    """Disc lying on a wall (local frame: +x along the wall, -y outward), from y0 to y1 off the wall."""
    m = rotate(cylinder(radius, y1 - y0, sections), _RIGHT, (1, 0, 0))
    return translate(m, 0, -y0, 0)


def _flat_ring(r_in, r_out, z, center=(0.0, 0.0), n=24):
    """Flat annulus (painted ring marking), facing up."""
    v, f = [], []
    for k in range(n):
        a = 2 * math.pi * k / n
        c, s = math.cos(a), math.sin(a)
        v += [(center[0] + r_in * c, center[1] + r_in * s, z), (center[0] + r_out * c, center[1] + r_out * s, z)]
    for k in range(n):
        i, j = 2 * k, 2 * ((k + 1) % n)
        f += [(i, i + 1, j + 1), (i, j + 1, j)]
    return trimesh.Trimesh(vertices=v, faces=f, process=False)


__all__ = [_n for _n in dir() if _n.startswith("_") and not _n.startswith("__")]
