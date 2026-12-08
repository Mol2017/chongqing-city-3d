"""Private helpers shared by the traditional-Chinese / civic skill family (trad_*.py, civic_*.py).

Nothing in this module is a skill: every name starts with an underscore.

Conventions used by every L4 skill of the family
  * geometry comes from b.zone(zone_name): polygon, base, top, storeys, edges
  * `facing` picks walls: None = every wall, "front" = the longest wall (ties go to the one looking
    most to the south), "back" = the wall opposite the front, a compass name ("S", "NE", ...) or a
    list of compass names
  * `first_level` / `last_level` are 1-based storey numbers, inclusive (None = up to the top storey)
  * `name` is the prefix of the part names. Calling the same skill on several zones with the same
    `name` pools the geometry into the same parts (one part per material), so a compound of ten
    houses still has a handful of parts.
  * wall-local frame ("place_on_wall frame"): x along the wall, wall plane y = 0, outside is -y, z up
"""
from cityagent.sdk import *
import math
import numpy as np

_QUARTER, _HALF, _FULL = 90.0, 180.0, 360.0

# ---- default palette (Chongqing old town: grey tile, dark timber, cream plaster, red columns)
_TILE = hex_color("#555b60")
_TILE_RIB = hex_color("#42474b")
_RIDGE = hex_color("#9a9c98")
_TIMBER = hex_color("#432a1f")
_TIMBER_LIGHT = hex_color("#5c3b28")
_CREAM = hex_color("#d8c8a2")
_RED = hex_color("#a3271c")
_DOOR_RED = hex_color("#7d2419")
_BAND = hex_color("#2f5a5c")
_GOLD = hex_color("#d8ad3c")
_LIT = hex_color("#eeb652")
_LATTICE = hex_color("#4f3222")
_LANTERN = hex_color("#c9342a")
_PLAQUE = hex_color("#1f3a6b")
_STONE = hex_color("#a8a296")
_STONE_DARK = hex_color("#8d877c")
_STONE_LIGHT = hex_color("#d9d5c8")
_JOINT = hex_color("#6f675a")
_DARK = hex_color("#3a3f45")
_GLASS = hex_color("#2c3e50")
_SLATE = hex_color("#4d5560")
_BRICK_RED = hex_color("#a5563f")
_DIAL = hex_color("#f1ecdb")
_GREEN = hex_color("#6f8f5a")


# ----------------------------------------------------------------------------- parts

def _put(b, name, mesh, color, semantic, parent=None):
    """Add a part, or pool the mesh into the part of the same name if it already exists with the
    same semantic (so a skill can be called on many zones with one `name`). Returns the Part."""
    if isinstance(mesh, (list, tuple)):
        mesh = [m for m in mesh if m is not None and len(m.faces)]
        if not mesh:
            return None
        mesh = merge(list(mesh))
    if mesh is None or len(mesh.faces) == 0:
        return None
    old = b.parts.get(name)
    if old is not None:
        if old.semantic != semantic or name in {j.child for j in b.joints.values()}:
            raise ValueError(f"part {name} exists with another role; give this call a different name=")
        old.mesh = merge([old.mesh, mesh])
        return old
    return b.add(name, mesh, color, semantic, parent)


# ----------------------------------------------------------------------------- meshes

def _grid(rows):
    """Quad-grid surface through rows of 3D points (all rows the same length).
    Face normal = (direction along a row) x (direction to the next row)."""
    rows = np.asarray(rows, dtype=float)
    nr, nc = rows.shape[:2]
    faces = []
    for r in range(nr - 1):
        for c in range(nc - 1):
            a = r * nc + c
            faces += [(a, a + 1, a + nc + 1), (a, a + nc + 1, a + nc)]
    return mesh_from(rows.reshape(-1, 3), faces)


def _quad(x0, x1, z0, z1, y=0.0):
    """Flat quad in the wall-local frame at depth y (negative = in front of the wall), facing out."""
    return mesh_from([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [[0, 1, 2], [0, 2, 3]])


def _fan(points):
    """Flat polygon from a convex-ish outline of 3D points (triangle fan from the first point)."""
    pts = np.asarray(points, float)
    return mesh_from(pts, [(0, i, i + 1) for i in range(1, len(pts) - 1)])


def _bars(points, size, lift=0.0):
    """Square bars of side `size` along a 3D polyline (roof ridges), raised by `lift`."""
    pts = [np.asarray(p, float) + (0, 0, lift) for p in points]
    return [beam(a, c, size) for a, c in zip(pts[:-1], pts[1:]) if np.linalg.norm(c - a) > 1e-3]


def _place(mesh, x, y, z=0.0, angle=0.0):
    """Rotate a locally modelled mesh by `angle` degrees about z and move its origin to (x, y, z)."""
    return translate(rotate_z(mesh, angle) if angle else mesh, x, y, z)


def _eave_fracs(half_length, reach, n_mid=4, n_corner=3):
    """Sample positions in [-1, 1] along an eave: even in the straight middle, denser inside
    `reach` metres of each end, where the eave curls up."""
    r = min(reach / max(half_length, 1e-6), 0.95)
    right = [1 - r * k / n_corner for k in range(n_corner, -1, -1)]
    mid = [-(1 - r) + 2 * (1 - r) * k / n_mid for k in range(1, n_mid)]
    return [-x for x in reversed(right)] + mid + right


def _mesh_grid(detail):
    """(rows up the slope, samples along the straight eave, samples in each upturned corner)."""
    return {0: (2, 1, 1), 1: (4, 3, 2), 2: (5, 4, 3)}.get(int(detail), (6, 6, 4))


# ----------------------------------------------------------------------------- plan geometry

def _biggest(geom, min_area=0.5):
    polys = [p for p in getattr(geom, "geoms", [geom]) if p.geom_type == "Polygon" and p.area > min_area]
    return max(polys, key=lambda p: p.area) if polys else None


def _ccw_points(poly, simplify=0.3):
    """Outline vertices of a polygon, counter-clockwise, without the closing point."""
    p = poly.simplify(simplify) if simplify else poly
    if p.geom_type != "Polygon" or p.is_empty or len(p.exterior.coords) < 4:
        p = poly
    pts = np.asarray(p.exterior.coords)[:-1, :2]
    if not p.exterior.is_ccw:
        pts = pts[::-1]
    keep = [i for i in range(len(pts)) if np.linalg.norm(pts[i] - pts[i - 1]) > 0.05]
    return pts[keep]


def _rect_points(centre, size_x, size_y, angle):
    """Corners (CCW) of a rectangle size_x (along bearing `angle` degrees) by size_y."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    out = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = sx * size_x / 2, sy * size_y / 2
        out.append((centre[0] + x * c - y * s, centre[1] + x * s + y * c))
    return out


def _largest_inscribed_rect(poly, deg, step=None, max_aspect=2.6):
    """Largest rectangle with sides along bearing `deg` / `deg`+90 that fits inside a polygon.
    Scan-line search, then shrunk until it really fits.
    Returns (centre_xy, size_along_deg, size_across) in the map frame."""
    loc = affinity.rotate(poly, -deg, origin=(0, 0))
    x0, y0, x1, y1 = loc.bounds
    step = step or max(0.2, (y1 - y0) / 28.0)
    ys = np.arange(y0 + step / 2, y1, step)
    spans = []
    for y in ys:
        cut = loc.intersection(Polygon([(x0 - 1, y - 0.01), (x1 + 1, y - 0.01), (x1 + 1, y + 0.01), (x0 - 1, y + 0.01)]))
        geoms = [g for g in getattr(cut, "geoms", [cut]) if not g.is_empty]
        if not geoms:
            spans.append((0.0, 0.0))
            continue
        g = max(geoms, key=lambda q: q.bounds[2] - q.bounds[0])
        spans.append((g.bounds[0], g.bounds[2]))
    best = (0.0, ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * 0.5, (y1 - y0) * 0.5))
    for i in range(len(ys)):
        lo, hi = spans[i]
        for j in range(i, len(ys)):
            lo, hi = max(lo, spans[j][0]), min(hi, spans[j][1])
            if hi - lo <= 0:
                break
            w, h = hi - lo, ys[j] - ys[i] + step
            if max(w, h) > max_aspect * min(w, h):
                w, h = min(w, max_aspect * h), min(h, max_aspect * w)
            if w * h > best[0]:
                best = (w * h, ((lo + hi) / 2, (ys[i] + ys[j]) / 2, w, h))
    cx, cy, w, h = best[1]
    for _ in range(14):
        r = Polygon([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)])
        if loc.buffer(0.05).contains(r):
            break
        w, h = w * 0.95, h * 0.95
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (cx * c - cy * s, cx * s + cy * c), w, h


def _main_rect(poly, max_aspect=8.0):
    """(centre_xy, length, width, angle) of the rectangle that stands for a footprint: its oriented
    bounding rectangle when the outline nearly fills it, else the largest rectangle inside it
    (so that nothing is built over the notch of an L or U plan)."""
    c, L, W, ang = oriented_box(poly)
    if poly.area >= 0.8 * L * W:
        return c, L, W, ang
    c2, w, h = _largest_inscribed_rect(poly, ang, max_aspect=max_aspect)
    return (c2, w, h, ang) if w >= h else (c2, h, w, ang + _QUARTER)


def _roof_rects(poly, max_parts=3, min_side=3.0):
    """Rectangles to roof a footprint with: its oriented bounding rectangle when the outline is
    nearly rectangular, else up to `max_parts` inscribed rectangles (main block + wings), each wing
    pushed half a span into the block it meets so that the roofs intersect.
    Each rectangle is (centre_xy, length, width, angle_of_long_side)."""
    c, L, W, ang = oriented_box(poly)
    if poly.area >= 0.8 * L * W or L * W < 40.0:
        return [(c, L, W, ang)]
    rects, shapes, rest = [], [], poly
    for _ in range(max_parts):
        piece = _biggest(rest)
        if piece is None or piece.area < max(0.1 * poly.area, 9.0):
            break
        c2, w, h = _largest_inscribed_rect(piece, ang, max_aspect=8.0)
        if min(w, h) < min_side:
            break
        cut = Polygon(_rect_points(c2, w + 0.3, h + 0.3, ang))
        rest = rest.difference(cut)
        ux = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
        uy = np.array([-ux[1], ux[0]])
        cc = np.asarray(c2, float)
        for axis, half, grow in ((ux, w / 2, 0), (-ux, w / 2, 0), (uy, h / 2, 1), (-uy, h / 2, 1)):
            probe = cc + axis * (half + 0.6)
            hit = next((r for r, s in zip(rects, shapes) if s.buffer(0.3).contains(Polygon([probe + (0.05, 0), probe + (0, 0.05), probe - (0.05, 0.05)]))), None)
            if hit is not None:      # this side meets an earlier block: run the wing in under its roof
                ext = hit[2] / 2
                cc = cc + axis * ext / 2
                if grow == 0:
                    w += ext
                else:
                    h += ext
        rect = (tuple(cc), w, h, ang) if w >= h else (tuple(cc), h, w, ang + _QUARTER)
        rects.append(rect)
        shapes.append(cut)
    return rects or [(c, L, W, ang)]


# ----------------------------------------------------------------------------- walls and storeys

def _all_edges(zone, min_length=2.0, simplify=0.4):
    es = zone.edges(min_length=min_length, simplify=simplify)
    if not es:
        es = zone.edges(min_length=0.3, simplify=0)
    return es


def _front_edge(zone, min_length=2.0):
    es = _all_edges(zone, min_length)
    longest = max(e.length for e in es)
    return max((e for e in es if e.length >= 0.9 * longest), key=lambda e: -e.normal[1] - 0.3 * e.normal[0])


def _pick_edges(zone, facing=None, min_length=2.0, simplify=0.4):
    """Walls of a zone selected by `facing` (see the module docstring)."""
    es = _all_edges(zone, min_length, simplify)
    if facing is None:
        return es
    if facing in ("front", "back"):
        f = _front_edge(zone, min_length)
        if facing == "front":
            return [f]
        back = max(es, key=lambda e: -float(np.dot(e.normal, f.normal)) + 0.001 * e.length)
        return [back]
    want = [facing] if isinstance(facing, str) else list(facing)
    out = [e for e in es if e.facing in want]
    if not out:      # nothing looks that way: take the wall that comes closest
        dirs = {"N": (0, 1), "NE": (1, 1), "E": (1, 0), "SE": (1, -1), "S": (0, -1), "SW": (-1, -1), "W": (-1, 0), "NW": (-1, 1)}
        v = np.asarray(dirs.get(want[0], (0, -1)), float)
        out = [max(es, key=lambda e: float(np.dot(e.normal, v / np.linalg.norm(v))))]
    return out


def _one_edge(zone, facing="front", min_length=2.0):
    """The single wall an entrance / stair / passage goes on: the longest of the walls picked by `facing`."""
    return max(_pick_edges(zone, facing, min_length), key=lambda e: e.length)


def _levels(zone, first_level=1, last_level=None):
    """Storeys first_level..last_level (1-based, inclusive) of a zone; a zone without storeys counts
    as one storey from base to top."""
    st = list(zone.storeys) or [Storey("L1", zone.base, zone.top)]
    lo = max(int(first_level or 1), 1) - 1
    hi = len(st) if last_level is None else min(int(last_level), len(st))
    return st[lo:hi]


def _bay_us(length, bay, margin=0.0):
    """Positions along a wall of `length` (from margin to length - margin) at about `bay` spacing."""
    span = max(length - 2 * margin, 0.0)
    n = max(1, int(round(span / max(bay, 0.3))))
    return [margin + k * span / n for k in range(n + 1)]


def _ray_exit(poly, origin, direction, step=0.25, limit=400.0):
    """Distance from `origin` (on or inside the outline) along `direction` to where the ray leaves
    the polygon."""
    o, d = np.asarray(origin, float)[:2], np.asarray(direction, float)[:2]
    fat = poly.buffer(0.02)
    t = step
    while t < limit:
        p = o + d * t
        if not fat.contains(Polygon([p + (0.01, 0), p + (0, 0.01), p - (0.01, 0.01)])):
            return t - step / 2 if t > step else step
        t += step
    return limit


def _wall_at_bearing(poly, bearing_deg, width):
    """Straight stand-in wall (an Edge `width` long) where the ray from the middle of a plan at
    `bearing_deg` (degrees from east, counter-clockwise) leaves the outline: for doors and portals on
    curved or many-sided outlines, where no single wall segment is long enough."""
    c = np.asarray(_centre_inside(poly), float)
    d = np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
    hit = c + d * _ray_exit(poly, c, d)
    ext = poly.exterior
    s = ext.project(Polygon([hit + (0.01, 0), hit + (0, 0.01), hit - (0.01, 0.01)]).centroid)
    half = min(width / 2, 0.2 * ext.length)
    p, q = ext.interpolate((s - half) % ext.length), ext.interpolate((s + half) % ext.length)
    t = np.array([q.x - p.x, q.y - p.y])
    t = t / max(float(np.linalg.norm(t)), 1e-9)
    if not ext.is_ccw:
        t = -t
    n = np.array([t[1], -t[0]])
    mid = (np.array([p.x, p.y]) + np.array([q.x, q.y])) / 2
    return Edge(mid - t * width / 2, t, n, float(width), 0)


def _centre_inside(poly):
    """Centroid of a polygon, or a point safely inside it when the centroid falls outside (L, U plans)."""
    c = poly.centroid
    if poly.contains(c):
        return (c.x, c.y)
    r = poly.representative_point()
    return (r.x, r.y)


__all__ = [n for n in dir() if n.startswith("_") and not n.startswith("__")]
