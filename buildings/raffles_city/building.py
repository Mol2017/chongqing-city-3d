"""Raffles City Chongqing (重庆来福士), Safdie Architects, 2019.

Eight sail-shaped towers on a terraced podium at Chaotianmen, with the Crystal skybridge lying
across four of the 250 m towers. See plan.md for the reasoning behind each choice.
"""
from cityagent.sdk import *
import math
import numpy as np

# ---------------------------------------------------------------- palette
TOWER_GLASS = hex_color("#9eb2c0")     # pale silvery grey-blue curtain wall
NORTH_GLASS = hex_color("#8fa5b2")     # glass behind the sail screen
SPANDREL = hex_color("#c6d1d8")
VEIL = hex_color("#ecefee")            # the sail screen behind its fins: lighter than any glass
FIN = hex_color("#fdfdfa")
ROOF_GREY = hex_color("#b4bbbd")
LIGHT_LINE = hex_color("#fff0cc")      # warm white edge lighting
CRYSTAL_GLASS = hex_color("#b3d6dc")
CRYSTAL_HULL = hex_color("#dadddc")
CRYSTAL_RIB = hex_color("#f6f7f3")
PODIUM_STONE = hex_color("#e1dbce")
PODIUM_JOINT = hex_color("#c9c2b2")
PARAPET = hex_color("#ece8dd")
SHOP_GLASS = hex_color("#7d9aa6")
ATRIUM_GLASS = hex_color("#9cc3cf")
LAWN = hex_color("#7d9a63")
TREE = hex_color("#557c49")
DECK = hex_color("#c4bcaa")
PALE_GLASS = hex_color("#a9d2db")
DOOR = hex_color("#3a525c")

UP = np.array([0.0, 0.0, 1.0])


# ---------------------------------------------------------------- L5 helpers

def shape_strip(rows, closed=False):
    """Skin of quads through rows of 3D points (same count per row).
    Rows stacked upward with points running counter-clockwise give outward normals."""
    rows = [np.asarray(r, float) for r in rows]
    n = len(rows[0])
    m = n if closed else n - 1
    faces = []
    for k in range(len(rows) - 1):
        a, b = k * n, (k + 1) * n
        for i in range(m):
            j = (i + 1) % n
            faces += [(a + i, a + j, b + j), (a + i, b + j, b + i)]
    return mesh_from(np.vstack(rows), faces)


def shape_bar(path, a, b, size_a, size_b):
    """Rectangular bar following a 3D polyline. The section spans size_a along vector `a` and
    size_b along vector `b`; `a` and `b` may be one vector or one per path point."""
    path = np.asarray(path, float)
    n = len(path)
    a = np.broadcast_to(np.asarray(a, float), path.shape).copy()
    b = np.broadcast_to(np.asarray(b, float), path.shape).copy()
    if np.dot(np.cross(a[0], b[0]), path[-1] - path[0]) < 0:
        b = -b
    ha, hb = a * size_a / 2, b * size_b / 2
    verts = np.stack([path - ha - hb, path + ha - hb, path + ha + hb, path - ha + hb], axis=1).reshape(-1, 3)
    faces = []
    for k in range(n - 1):
        p, q = k * 4, (k + 1) * 4
        for i in range(4):
            j = (i + 1) % 4
            faces += [(p + i, p + j, q + j), (p + i, q + j, q + i)]
    e = (n - 1) * 4
    faces += [(0, 2, 1), (0, 3, 2), (e, e + 1, e + 2), (e, e + 2, e + 3)]
    return mesh_from(verts, faces)


def path_normals(path2d, closed=False):
    """Unit normals of an xy polyline, pointing to the right of travel (outward for a
    counter-clockwise ring)."""
    p = np.asarray(path2d, float)
    if closed:
        t = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
    else:
        t = np.gradient(p, axis=0)
    nrm = np.column_stack([t[:, 1], -t[:, 0]])
    return nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)


def ring_offset(ring2d, d):
    """Move every point of a counter-clockwise xy ring d metres outward along its vertex normal."""
    r = np.asarray(ring2d, float)
    return r + path_normals(r, closed=True) * d


def bearing_vec(bearing_deg):
    """Unit xy vector for a compass bearing (0 = north, 90 = east)."""
    a = math.radians(bearing_deg)
    return np.array([math.sin(a), math.cos(a)])


def bearing_of(vec):
    """Compass bearing in degrees of an xy vector."""
    return math.degrees(math.atan2(vec[0], vec[1])) % 360


def poly_contains_xy(poly, x, y):
    """True if the shapely polygon contains the point (x, y)."""
    return poly.contains(Polygon([(x - 0.05, y - 0.05), (x + 0.05, y - 0.05), (x, y + 0.05)]))


def largest_piece(geom):
    """Largest polygon of a shapely result (Polygon, MultiPolygon or collection)."""
    if geom.geom_type == "Polygon":
        return geom
    polys = [g for g in geom.geoms if g.geom_type == "Polygon"]
    return max(polys, key=lambda g: g.area)


def pieces_of(geom, min_area=20.0):
    """All polygons of a shapely result above min_area."""
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom] if geom.area >= min_area else []
    return [g for g in geom.geoms if g.geom_type == "Polygon" and g.area >= min_area]


def round_corners(poly, radius, segments=3):
    """Polygon with its convex and concave corners rounded to `radius` (never grows past the outline
    at convex corners)."""
    p = poly.buffer(-radius, segments, join_style=1).buffer(radius, segments, join_style=1)
    p = p.buffer(radius, segments, join_style=1).buffer(-radius, segments, join_style=1)
    return largest_piece(p).simplify(0.15)


def frame_toward(poly, bearing_deg, oblong=1.15):
    """Local frame of a footprint whose 'front' looks toward a compass bearing.
    Returns (centre, e_u, e_v, depth, width): e_u is the footprint axis closest to the bearing
    (the long axis if the plan is clearly oblong), e_v = e_u turned 90 degrees clockwise."""
    (cx, cy), length, width, ang = oriented_box(poly)
    a = math.radians(ang)
    long_ax = np.array([math.cos(a), math.sin(a)])
    short_ax = np.array([-math.sin(a), math.cos(a)])
    want = bearing_vec(bearing_deg)
    cands = [(long_ax, length, width), (-long_ax, length, width)]
    if length / width < oblong:
        cands += [(short_ax, width, length), (-short_ax, width, length)]
    e_u, depth, wid = max(cands, key=lambda c: float(c[0] @ want))
    return np.array([cx, cy]), e_u, np.array([e_u[1], -e_u[0]]), depth, wid


def axis_span(poly, centre, e_u, reach, step=0.5):
    """(lo, hi) distances along e_u from centre between which the line lies inside poly, or None."""
    inside = [u for u in np.arange(-reach, reach + step, step)
              if poly_contains_xy(poly, *(centre + e_u * u))]
    return (min(inside), max(inside)) if inside else None


def shape_tree(height, crown_radius, base):
    """Low-poly broadleaf tree: trunk plus round crown, standing on `base`."""
    trunk = cylinder(0.12 * crown_radius + 0.15, height - crown_radius, sections=5, base=base)
    top = (base[0], base[1], base[2] + height - crown_radius * 0.8)
    return merge(trunk, scale(sphere(crown_radius, center=top, subdivisions=1), 1.0, 1.0, 0.8, about=top))


def scatter_points(poly, spacing, seed, jitter=0.35):
    """Jittered grid of xy points inside a polygon (deterministic for a given seed)."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = poly.bounds
    out = []
    for x in np.arange(x0 + spacing / 2, x1, spacing):
        for y in np.arange(y0 + spacing / 2, y1, spacing):
            px, py = x + rng.uniform(-jitter, jitter) * spacing, y + rng.uniform(-jitter, jitter) * spacing
            if poly_contains_xy(poly, px, py):
                out.append((px, py, float(rng.uniform(0.8, 1.25))))
    return out


# ---------------------------------------------------------------- sail tower

def sail_profile(t, depth, width, back_lean, top_depth, top_width, bulge,
                 belly_at=0.33, belly_in=0.35, p_front=2.0, p_back=2.0):
    """Section of a sail tower at relative height t (0 ground, 1 roof; t > 1 extrapolates the front).
    Returns (u_back, u_front, width, plan_bulge). The front is fullest at height `belly_at`, drawn
    in a little below it and sweeping back in an arc above it until only `top_depth` is left at
    the roof; the back is vertical low down and leans forward by `back_lean` in total at the roof."""
    front_in = depth - back_lean - top_depth
    if t < belly_at:
        g = belly_in * ((belly_at - t) / belly_at) ** 2
    else:
        g = ((t - belly_at) / (1 - belly_at)) ** p_front
    tc = min(max(t, 0.0), 1.0)
    u_front = depth / 2 - front_in * g
    u_back = -depth / 2 + back_lean * tc ** p_back
    w = width + (top_width - width) * tc ** 1.5
    return u_back, u_front, w, bulge * w / width


def sail_section(profile, n_back=4, n_side=5, n_front=8):
    """Counter-clockwise ring of (v, u) points for one sail_profile() result:
    back edge, right side, front arc (parabolic in plan), left side."""
    u_back, u_front, w, bg = profile
    pts = [(-w / 2 + w * k / n_back, u_back) for k in range(n_back)]
    pts += [(w / 2, u_back + (u_front - bg - u_back) * k / n_side) for k in range(n_side)]
    for k in range(n_front):
        v = w / 2 - w * k / n_front
        pts.append((v, u_front - bg * (2 * v / w) ** 2))
    pts += [(-w / 2, u_front - bg - (u_front - bg - u_back) * k / n_side) for k in range(n_side)]
    return np.array(pts)


def add_sail_tower(b, zone_name, tag, sail_bearing, deck_z, back_lean, top_depth, top_width_ratio=0.8,
                   bulge=4.0, roof_z=None, slope_drop=0.0, crest=0.0, crest_drop=0.7, roof_kind="slope",
                   levels=40, n_back=4, n_side=5, n_front=8, spandrel_h=0.8, skin_proud=0.28,
                   veil_standoff=1.5, veil_wrap=4.5, fin_size=(0.35, 1.8), rib_size=(0.3, 0.6), light_size=0.5,
                   glass=TOWER_GLASS, north_glass=NORTH_GLASS, spandrel=SPANDREL,
                   veil=VEIL, fin=FIN, roof=ROOF_GREY, light=LIGHT_LINE):
    """Curved 'sail' tower lofted over a quad footprint.

    The front (the footprint side nearest `sail_bearing`) is a convex arc in plan and in elevation:
    fullest at a third of the height, sweeping back to `top_depth` at the roof, while the back leans
    forward by only `back_lean`. The roof is cut on a slope, `slope_drop` lower at the back than at
    the front. The front carries the sail screen: a near-white veil standing `veil_standoff` off the
    glass, wrapping `veil_wrap` round both corners, with a fin at every floor and a slim rib at every
    plan point; it rises `crest` past the roof into a tip (dropping by the fraction `crest_drop`
    toward its edges). Warm-white edge lines ('sign') outline the screen at night.
    `deck_z` is where the tower leaves the podium (facade detail starts there); `skin_proud` is how
    far bands and the front glass stand off the lofted shell. roof_kind: 'slope'
    (roof slab on the cut) or 'cradle' (a saddle for a bridge resting on a flat roof).
    Returns the frame dict (centre, e_u, e_v, depth, width, profile, roof_z)."""
    z = b.zone(zone_name)
    H = z.top if roof_z is None else roof_z
    c, e_u, e_v, depth, width = frame_toward(z.polygon, sail_bearing)
    top_width = width * top_width_ratio

    def prof(t):
        return sail_profile(t, depth, width, back_lean, top_depth, top_width, bulge)

    def world(ring2d, zz):
        r = np.asarray(ring2d, float)
        xy = c + np.outer(r[:, 0], e_v) + np.outer(r[:, 1], e_u)
        return np.column_stack([xy, np.broadcast_to(zz, (len(r),))])

    def section(t, out=0.0):
        r = sail_section(prof(t), n_back, n_side, n_front)
        return ring_offset(r, out) if out else r

    n = n_back + 2 * n_side + n_front
    i_ne, i_nw = n_back + n_side, n_back + n_side + n_front      # front arc corners
    z_cut = H - slope_drop - (0.4 if slope_drop else 0.0)        # the last level section below the cut
    t_cut = z_cut / H
    u_back_cut, u_front_top = prof(t_cut)[0], prof(1.0)[1]

    def top_section(out=0.0):
        r = sail_section((u_back_cut,) + tuple(prof(1.0)[1:]), n_back, n_side, n_front)
        return ring_offset(r, out) if out else r

    def cut_z(u):
        """Height of the sloped roof plane at axis position u."""
        w = np.clip((u_front_top - np.asarray(u, float)) / (u_front_top - u_back_cut), 0.0, 1.0)
        return H - slope_drop * w

    def lift(ring2d):
        return world(ring2d, cut_z(np.asarray(ring2d)[:, 1]))

    # --- glass shell, with the sloped cut
    ts = np.linspace(0.0, t_cut, levels + 1)
    rings = [(world(section(t), 0)[:, :2], t * H) for t in ts]
    if slope_drop:
        rings.append((world(top_section(), 0)[:, :2], H))
    shell = loft(rings)
    if slope_drop:
        v = np.asarray(shell.vertices).copy()
        top = v[:, 2] > H - 1e-6
        v[top, 2] = cut_z((v[top, :2] - c) @ e_u)
        shell.vertices = v
    b.add(f"tower_glass_{tag}", shell, glass, "glass")

    t_deck = deck_z / H
    ts_up = np.linspace(t_deck, t_cut, levels)

    # --- glass on the front, behind the screen
    arc = list(range(i_ne, i_nw + 1))
    rows = [world(section(t, skin_proud)[arc], t * H) for t in ts_up]
    if slope_drop:
        rows.append(lift(top_section(skin_proud)[arc]))
    b.add(f"tower_north_glass_{tag}", shape_strip(rows), north_glass, "glass")

    # --- fine pale band at every floor line on the back and the two sides, and a rim along the cut
    wrap = list(range(i_nw, n)) + list(range(0, i_ne + 1))
    bands = []
    for s in z.storeys:
        if s.z1 < deck_z + 1.0 or s.z1 > z_cut - 0.5:
            continue
        lo, hi = s.z1 - spandrel_h / 2, s.z1 + spandrel_h / 2
        bands.append(shape_strip([world(section(lo / H, skin_proud)[wrap], lo), world(section(hi / H, skin_proud)[wrap], hi)]))
    rim = lift(top_section(skin_proud + 0.05))
    bands.append(shape_strip([rim - UP * 1.2, rim + UP * 0.3], closed=True))
    b.add(f"tower_spandrels_{tag}", merge(bands), spandrel, "wall")

    eu3, ev3 = np.array([e_u[0], e_u[1], 0.0]), np.array([e_v[0], e_v[1], 0.0])

    # --- the sail screen
    def veil_path(t, out):
        """Plan line of the screen at height t: a short return on the right side, the front arc,
        a short return on the left side. Returns (points (m,2) in local (v,u), normals (m,2))."""
        r = section(t, out)
        a, a0 = r[i_ne], r[i_ne - 1]
        d, d0 = r[i_nw], r[(i_nw + 1) % n]
        fa = min(veil_wrap / max(np.linalg.norm(a0 - a), 1e-6), 0.9)
        fd = min(veil_wrap / max(np.linalg.norm(d0 - d), 1e-6), 0.9)
        pts = np.vstack([a + (a0 - a) * fa, r[i_ne:i_nw + 1], d + (d0 - d) * fd])
        return pts, path_normals(pts)

    m_pts = n_front + 3
    f_of = np.concatenate([[1.25], np.linspace(1.0, -1.0, n_front + 1), [-1.25]])   # across-face coordinate

    def head_z(j):
        return H + crest * (1 - crest_drop * min(f_of[j] ** 2, 1.4))

    def veil_rows(out):
        rows_ = []
        for zz in np.linspace(deck_z, H, levels):
            p, _ = veil_path(zz / H, out)
            rows_.append(world(p, zz))
        hz = np.array([head_z(j) for j in range(m_pts)])
        p = np.vstack([veil_path(hz[j] / H, out)[0][j] for j in range(m_pts)])
        rows_.append(world(p, hz))
        return rows_

    front = veil_rows(veil_standoff)
    back = [r[::-1] for r in veil_rows(veil_standoff - 0.25)]
    screen = [shape_strip(front), shape_strip(back)]

    def n3(nrm2d):
        xy = np.outer(nrm2d[:, 0], e_v) + np.outer(nrm2d[:, 1], e_u)
        return np.column_stack([xy, np.zeros(len(nrm2d))])

    fins = []
    for s in z.storeys:                                         # one shallow white fin per floor
        if not (deck_z + 1.0 <= s.z1 <= H + 0.01):
            continue
        p, nr = veil_path(s.z1 / H, veil_standoff + fin_size[0] / 2)
        fins.append(shape_bar(world(p, s.z1), n3(nr), UP, fin_size[0], fin_size[1]))
    b.add(f"sail_fins_{tag}", merge(fins), fin, "ornament")
    all_rows = veil_rows(veil_standoff + rib_size[1] / 2)
    rib_rows = all_rows[:-1][::2]
    if (len(all_rows) - 2) % 2:                                 # keep the roof-level row
        rib_rows.append(all_rows[-2])
    rib_rows.append(all_rows[-1])
    _, nr_mid = veil_path(0.6, veil_standoff)
    nr3 = n3(nr_mid)
    for j in range(m_pts):                                      # slim ribs up the curve
        along = np.cross(UP, nr3[j])
        screen.append(shape_bar([r[j] for r in rib_rows], along, nr3[j], rib_size[0], rib_size[1]))
    for t in np.linspace(t_deck, t_cut, 7)[1:]:                 # struts back to the glass
        p, nr = veil_path(t, veil_standoff)
        for j in (1, m_pts // 2, m_pts - 2):
            q = world(p[j:j + 1], t * H)[0]
            screen.append(shape_bar([q - n3(nr[j:j + 1])[0] * (veil_standoff + 0.8), q], np.cross(UP, n3(nr[j:j + 1])[0]), UP, 0.3, 0.3))
    b.add(f"sail_screen_{tag}", merge(screen), veil, "ornament")

    # --- warm-white lines along the screen's two edges and its head: the night outline
    edge_rows = veil_rows(veil_standoff + 0.35)
    lines = [shape_bar([r[j] for r in edge_rows], np.cross(UP, nr3[j]), nr3[j], light_size, light_size) for j in (0, m_pts - 1)]
    lines.append(shape_bar(edge_rows[-1], UP, nr3, light_size, light_size))
    b.add(f"sail_light_{tag}", merge(lines), light, "sign")

    # --- roof
    top_poly = Polygon(top_section() if slope_drop else section(1.0))
    if roof_kind == "cradle":
        cradle = top_poly.buffer(-2.0, join_style=2)
        b.add(f"tower_roof_{tag}", extrude(Polygon(world(np.asarray(cradle.exterior.coords)[:-1], 0)[:, :2]), 2.3, H - 0.1),
              roof, "structure")
    else:
        inner = np.asarray(top_poly.buffer(-1.2, join_style=2).exterior.coords)[:-1]
        slab = extrude(Polygon(world(inner, 0)[:, :2]), 0.5, 0.0)
        v = np.asarray(slab.vertices).copy()
        v[:, 2] += cut_z((v[:, :2] - c) @ e_u) + 0.05
        slab.vertices = v
        b.add(f"tower_roof_{tag}", slab, roof, "roof")
    return {"centre": c, "e_u": e_u, "e_v": e_v, "depth": depth, "width": width, "profile": prof, "roof_z": H}


# ---------------------------------------------------------------- the Crystal

class CrystalArc:
    """The two mapped rims define a circular axis. Distance runs west to east in metres."""
    width = 32.5
    length = 300.0
    lip_radius = 8.4
    shell_length = length - 2 * lip_radius

    def __init__(self, zone):
        polygon = np.asarray(zone.polygon.exterior.coords)[:-1]
        edge = np.roll(polygon, -1, axis=0) - polygon
        angle = math.radians(oriented_box(zone.polygon)[-1])
        chord = np.array([math.cos(angle), math.sin(angle)])
        lengths = np.linalg.norm(edge, axis=1)
        cuts = np.flatnonzero((lengths > self.width * .7) & (abs(edge @ chord) < lengths * .6))
        if len(cuts) != 2:
            raise ValueError("Expected two transverse end faces in the Crystal footprint")
        # Simultaneous least-squares fit of two concentric circles. A single fit to
        # all vertices would bias the radius towards the more densely mapped rim.
        ix = np.arange(len(polygon))
        side = (ix > cuts[0]) & (ix <= cuts[1])
        matrix = np.column_stack([2 * polygon, side, ~side])
        self.centre = np.linalg.lstsq(matrix, (polygon ** 2).sum(axis=1), rcond=None)[0][:2]
        radii = np.linalg.norm(polygon - self.centre, axis=1)
        self.radius = (radii[side].mean() + radii[~side].mean()) / 2
        cap_centres = polygon[cuts] + edge[cuts] / 2
        delta = cap_centres[np.argsort(cap_centres[:, 0])] - self.centre
        angles = np.unwrap(np.arctan2(delta[:, 1], delta[:, 0]))
        self.west_angle = angles.mean() + self.shell_length / (2 * self.radius)
        self.half_width = self.width / 2
        self.half_height = (zone.top - zone.base) / 2
        self.mid_z = (zone.top + zone.base) / 2
        # Safdie cross-section: the walking floor cuts the lower part of a single ellipse.
        self.deck_z = zone.base + .40 * (zone.top - zone.base)
        self.deck_angle = math.asin((self.deck_z - self.mid_z) / self.half_height)

    def normal(self, s):
        angle = self.west_angle - np.asarray(s) / self.radius
        return np.stack([np.cos(angle), np.sin(angle)], axis=-1)

    def tangent(self, s):
        n = self.normal(s)
        return np.stack([n[..., 1], -n[..., 0]], axis=-1)

    def at(self, s, offset, height=0.):
        """Deck coordinates, with straight cantilevers beyond the end hoops."""
        s, offset, height = np.broadcast_arrays(s, offset, height)
        end = np.clip(s, 0., self.shell_length)
        xy = (self.centre + self.normal(end) * (self.radius + offset)[..., None]
              + self.tangent(end) * (s - end)[..., None])
        return np.concatenate([xy, (self.deck_z + height)[..., None]], axis=-1)

    def skin(self, s, angle, inset=0.):
        u = (self.half_width - inset) * np.cos(angle)
        h = self.mid_z - self.deck_z + (self.half_height - inset) * np.sin(angle)
        return self.at(s, u, h)


def add_sky_tube(b, zone_name):
    """Full-depth transverse hoops, folded bays and open observatories at both ends."""
    tube = CrystalArc(b.zone(zone_name))
    stations = np.linspace(0., tube.shell_length, 77)
    sill = tube.deck_angle
    upper = np.r_[np.linspace(sill, 0., 3)[:-1], np.linspace(0., math.pi, 25),
                  np.linspace(math.pi, math.pi - sill, 3)[1:]]
    lower = np.linspace(math.pi - sill, 2 * math.pi + sill, 23)
    hoops, end_steel, hull, metal, glazing, clear, bulkheads = [], [], [], [], [], [], []
    open_bays = 4
    inner_west, inner_east = stations[open_bays], stations[-open_bays-1]

    def rib(s, theta, inset, face, depth):
        radial = np.column_stack([np.outer(np.cos(theta), tube.normal(s)), np.sin(theta)])
        return shape_bar(tube.skin(s, theta, inset), np.r_[tube.tangent(s), 0.], radial, face, depth)

    for s in stations:
        hoops.append(rib(s, np.r_[upper, lower[1:]], 0., .29, .20))
        if s <= inner_west or s >= inner_east:
            end_steel.append(rib(s, upper, .52, .14, .14))

    # Each bay goes from an outer arch to a recessed valley and back to the next
    # arch. Both halves share the valley in 3D. The shell has the same silhouette
    # in daylight and at night, including the folds on its underside.
    for k, (start, end) in enumerate(zip(stations, stations[1:])):
        valley = start + .58 * (end - start)
        hull.append(shape_strip([tube.skin(start, lower), tube.skin(valley, lower, .94),
                                 tube.skin(end, lower)]))
        if start < inner_west or end > inner_east:
            # Paired steel arches and alternating web members are visible overhead
            # in the unglazed terminal bays (Safdie exterior photos of both ends).
            nodes = np.linspace(upper[0], upper[-1], 13)
            for j, (a, c) in enumerate(zip(nodes, nodes[1:])):
                if (j + k) % 2:
                    a, c = c, a
                end_steel.append(beam(tube.skin(start, a, .06), tube.skin(end, c, .50), .13))
            continue
        garden = end <= 43. or start >= tube.shell_length - 34.
        riverside = clear if garden or end <= 116. else glazing
        landside = clear if garden else glazing
        # Each range includes its neighbor's end angle so facet boundaries meet.
        surfaces = [(upper[:9], riverside, riverside), (upper[8:-8], glazing, metal),
                    (upper[-9:], landside, landside)]
        for angles, east_faces, west_faces in surfaces:
            ridge0 = tube.skin(start, angles)
            trough = tube.skin(valley, angles, 1.18)
            ridge1 = tube.skin(end, angles)
            east_faces.append(shape_strip([ridge0, trough]))
            west_faces.append(shape_strip([trough, ridge1]))

    # Closed lower cut faces under the observation decks and glazed garden
    # partitions set back inside the open arches; no full-height end caps.
    for s, start_node in [(0., inner_west), (tube.shell_length, inner_east)]:
        arc = tube.skin(s, lower)
        centre = tube.at(s, 0.)
        faces = [(0, i + 1, i + 2) for i in range(len(arc) - 1)]
        if s == 0.:
            faces = [(centre_id, last, first) for centre_id, first, last in faces]
        hull.append(mesh_from(np.vstack([centre, arc]), faces))
        divisions = np.linspace(sill, math.pi - sill, 25)
        tops = tube.skin(start_node, divisions)
        # Clip each vertical mullion to the ellipse; above the sill some
        # angles project outside the jamb. A fan gives the panel its true rim.
        clear.append(mesh_from(np.vstack([tube.at(start_node, 0.), tops]),
                               [(0,i+1,i+2) for i in range(len(tops)-1)]))
        for u in np.linspace(-14., 14., 11):
            h = tube.mid_z - tube.deck_z + tube.half_height * math.sqrt(1 - (u/tube.half_width)**2)
            bulkheads.append(beam(tube.at(start_node, u), tube.at(start_node, u, h), .12))
        for h in (2.8, 5.9, 9.1):
            w = tube.half_width * math.sqrt(1 - ((tube.deck_z+h-tube.mid_z)/tube.half_height)**2)
            bulkheads.append(beam(tube.at(start_node, -w, h), tube.at(start_node, w, h), .13))

    # Longitudinal members sit inside the open hoops. The narrow access track
    # at the crown follows the curve and stops at the two glazed partitions.
    for s1,s2 in [(0., inner_west),(inner_east,tube.shell_length)]:
        s = np.linspace(s1,s2,open_bays+1)
        for a in np.linspace(sill, math.pi-sill, 7):
            path = tube.skin(s, a, .50)
            end_steel.extend(beam(p,q,.13) for p,q in zip(path,path[1:]))
    crown_s = stations[open_bays:-open_bays]
    top_h = tube.mid_z + tube.half_height - tube.deck_z
    track = [shape_strip([tube.at(crown_s,-.73,top_h+.12),tube.at(crown_s,.73,top_h+.12)])]
    for u in (-.73,.73):
        foot = tube.at(crown_s, u, top_h+.12)
        hand = foot + UP * .78
        track.extend(beam(p,q,.10) for p,q in zip(hand,hand[1:]))
        track.extend(beam(p,q,.07) for p,q in zip(foot[::2],hand[::2]))
    b.add("crystal_crown_track", merge(track), ROOF_GREY, "structure")
    b.add("crystal_end_bracing", merge(end_steel), CRYSTAL_HULL, "structure")
    b.add("crystal_ribs", merge(hoops), CRYSTAL_RIB, "structure")
    b.add("crystal_hull", merge(hull), CRYSTAL_HULL, "structure")
    b.add("crystal_glass", merge(glazing), CRYSTAL_GLASS, "glass")
    b.add("crystal_folded_returns", merge(metal), hex_color("#c8cfd2"), "structure")
    b.add("crystal_clear_canopy", merge(clear), PALE_GLASS, "glass")
    b.add("crystal_garden_mullions", merge(bulkheads), hex_color("#a2aaab"), "structure")

    deck_width = tube.half_width * math.cos(sill)
    deck_edges = [tube.at(stations,u) for u in (-deck_width,deck_width)]
    b.add("crystal_deck", shape_strip(deck_edges), DECK, "floor")
    b.add("crystal_rim_light", merge([beam(p,q,.22) for edge in deck_edges
                                       for p,q in zip(edge,edge[1:])]), LIGHT_LINE, "sign")
    return tube


def add_crystal_saddles(b, tube):
    """Four tower heads fit the curved soffit. The spans between the heads stay clear."""
    shoes = []
    for name in CRYSTAL_TOWERS:
        slab = b.parts["tower_roof_" + TAGS[name]].mesh
        delta = slab.vertices[:, :2] - tube.centre
        arc_pos = (tube.west_angle - np.arctan2(delta[:,1],delta[:,0])) * tube.radius
        left, right = np.min(arc_pos) + .6, np.max(arc_pos) - .6
        angle = np.linspace(math.pi - tube.deck_angle + .05, 2*math.pi + tube.deck_angle - .05, 23)
        sides = []
        for s in (left,right):
            bearing = tube.skin(s,angle) + .06 * UP
            foot = tube.at(s, .71 * tube.half_width * np.cos(angle), slab.bounds[0,2] - tube.deck_z - .18)
            sides.append((bearing,foot))
            shoes.append(shape_strip([bearing,foot]))
        (a,fa),(c,fc) = sides
        shoes.extend([shape_strip([a,c]),shape_strip([fc,fa])])
        for j in (0,-1):
            shoes.append(shape_strip([[fa[j],a[j]], [fc[j],c[j]]]))
    b.add("crystal_bearing_saddles", merge(shoes), CRYSTAL_HULL, "structure")


def add_observation_lip(b, tube, east):
    """Half-round glass platform projecting past one full-height end arch."""
    def at(s, u, h=0.):
        return tube.at(tube.shell_length - s if east else s, -u if east else u, h)
    suffix = "_east" if east else ""
    radius = tube.lip_radius
    # Floor, curved nosing and splayed windscreen meet the terminal arch at s=0.
    a = np.linspace(-math.pi / 2, math.pi / 2, 17)
    lip = [(-radius * math.cos(v), radius * math.sin(v)) for v in a]
    glass_floor = Polygon(lip)
    # A single upper face prevents double-blending; the slim exposed edge is metal.
    def surface(poly, h):
        xy = np.asarray(poly.exterior.coords[:-1])
        c = poly.centroid.coords[0]
        return mesh_from(np.array([at(*c, h), *[at(s, u, h) for s, u in xy]]),
                         [(0, (i + 1) % len(xy) + 1, i + 1) for i in range(len(xy))])
    b.add("crystal_viewing_deck" + suffix, surface(glass_floor, .06), PALE_GLASS, "glass")
    steel, panes, edges = [], [], []
    lower = [at(s, u, .08) for s, u in lip]
    upper = [at(s - .66 * math.cos(v), u + .66 * math.sin(v), 2.70) for (s, u), v in zip(lip, a)]
    # Side returns run along the cut face to the springing of the first hoop.
    for side, idx in [(-1, 0), (1, -1)]:
        foot, head = at(0., side * tube.half_width * math.cos(tube.deck_angle), .08), at(0., side * (tube.half_width + .3), 2.7)
        panes.append(shape_strip([[foot, lower[idx]], [head, upper[idx]]]))
        steel.append(beam(foot, head, .15))
        edges.append(beam(foot, lower[idx], .19, .31))
    panes.append(shape_strip([lower, upper]))
    b.add("crystal_viewing_windscreen" + suffix, merge(panes), PALE_GLASS, "glass")
    for i, (p, q) in enumerate(zip(lower, upper)):
        if i % 2 == 0:
            steel.append(beam(p - UP * .20, q + UP * .1, .16, .13))
        if i:
            edges.append(beam(lower[i-1] - UP * .20, p - UP * .20, .22, .36))
            steel.append(beam(upper[i-1], q, .045))
            steel.append(beam(.57 * lower[i-1] + .43 * upper[i-1], .57 * p + .43 * q, .075))
    run, span = np.asarray(lip).T
    for u in (-6., -3., 0., 3., 6.):
        steel.append(beam(at(np.interp(u, span, run), u, -.075), at(0., u, -.075), .13, .17))
    for s in (-6., -3.):
        half = np.interp(s, run[len(a)//2:], span[len(a)//2:])
        steel.append(beam(at(s, -half, -.075), at(s, half, -.075), .13, .17))
    for u in (-6.8, -3.4, 0., 3.4, 6.8):
        reach = -math.sqrt(radius ** 2 - u ** 2)
        edges.append(beam(at(0., u, -1.12), at(reach, u, -.20), .19, .25))
    b.add("crystal_viewing_rail" + suffix, merge(steel), hex_color("#707e82"), "structure")
    b.add("crystal_viewing_nosing" + suffix, merge(edges), hex_color("#a4aeb0"), "structure")


def add_sky_deck(b, tube):
    """Both observation platforms, their planting and the west clubhouse beyond the garden."""
    add_observation_lip(b, tube, east=False)
    add_observation_lip(b, tube, east=True)
    at, zd = tube.at, tube.deck_z
    lights = []
    beds, trunks, leaves = [], [], [[], [], []]
    def bed(start, end, u, radius):
        rect = Polygon([(start, u-radius), (end, u-radius), (end, u+radius), (start, u+radius)])
        rounded = rect.buffer(1., quad_segs=3)
        return Polygon([at(s, v)[:2] for s, v in list(rounded.exterior.coords)])
    gardens = [(8., 23., 4.6, 2.4), (17., 36., -5.4, 2.8), (30., 41., 5.4, 2.),
               (tube.shell_length-19., tube.shell_length-7., -4.6, 2.2)]
    for start, end, u, r in gardens:
        border = bed(start, end, u, r)
        beds.append(extrude(border, .43, zd + .03))
        leaves[0].append(extrude(border.buffer(-.36), .16, zd + .45))
    rng = np.random.default_rng(137)
    for start,end,offset,radius in gardens:
        for i in range(round((end-start)*2)):
            pos = at(rng.uniform(start,end),offset+rng.uniform(-radius+.3,radius-.3),.56)
            spread = rng.uniform(.46,.99)
            leaves[i%3].append(translate(scale(sphere(1.,subdivisions=1),spread,spread*.78,spread*.61),*pos))
    for k, (s, u, h) in enumerate([(10., 4.6, 7.1), (18., 4.4, 9.2), (20., -5.5, 8.5),
                                    (28., -5.6, 10.2), (35., 5.2, 8.1), (34., -5., 6.7),
                                    (tube.shell_length-10., -4.5, 6.2), (tube.shell_length-17., -4.4, 7.3)]):
        root = at(s, u, .50)
        fork = root + np.array([.15, -.18, h * .44])
        trunks.append(beam(root, fork, .23, .24))
        for j in range(6):
            ang = j * math.pi / 3 + k + rng.uniform(-.26, .26)
            extent = rng.uniform(.8, 2.1)
            crown = root + [math.cos(ang) * extent, math.sin(ang) * extent, h * rng.uniform(.72, .93)]
            trunks.append(beam(fork, crown, .12))
            foliage = sphere(1., subdivisions=1)
            foliage.apply_scale([rng.uniform(1.2, 2.), rng.uniform(1.2, 1.85), rng.uniform(1.3, 2.25)])
            foliage.apply_translation(crown)
            leaves[(j+k) % 3].append(foliage)
        lights.append(beam(root + [-.47, 0, .03], root + [-.24, 0, .03], .16))
    b.add("crystal_garden_planters", merge(beds), hex_color("#afa99b"), "wall")
    b.add("crystal_garden_branches", merge(trunks), hex_color("#71634e"), "structure")
    for k, col in enumerate(("#587449", "#47664e", "#749060")):
        b.add(f"crystal_garden_foliage_{k}", merge(leaves[k]), hex_color(col), "ornament")
    b.add("crystal_garden_uplights", merge(lights), LIGHT_LINE, "sign")

    # The project section places the 50 m pool inside the clubhouse, beyond the trees.
    def pool_outline(start, stop, left, right):
        run = np.linspace(start, stop, 16)
        return Polygon([at(s, left)[:2] for s in run] + [at(s, right)[:2] for s in run[::-1]])
    b.add("crystal_pool_coping", extrude(pool_outline(58., 109., 2., 10.8), .25, zd+.04),
          hex_color("#a6a798"), "floor")
    b.add("crystal_pool", extrude(pool_outline(58.5, 108.5, 2.5, 10.3), .035, zd+.295),
          hex_color("#508b91"), "floor")
    b.transparent_parts = ("crystal_viewing_deck", "crystal_viewing_windscreen", "crystal_clear_canopy",
                           "crystal_viewing_deck_east", "crystal_viewing_windscreen_east")


def add_sky_link(b, name, p0, p1, z, width=6.0, height=4.5, glass=CRYSTAL_GLASS, frame=CRYSTAL_HULL):
    """Enclosed bridge from p0 to p1 (xy) with its floor at z: glass box between a solid floor and roof."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = (p1 - p0) / np.linalg.norm(p1 - p0)
    nrm = np.array([-d[1], d[0]])

    def rect(w):
        return Polygon([p0 - nrm * w / 2, p1 - nrm * w / 2, p1 + nrm * w / 2, p0 + nrm * w / 2])

    b.add(f"{name}_glass", extrude(rect(width), height, z), glass, "glass")
    b.add(name, merge(extrude(rect(width + 1.0), 0.8, z - 0.6), extrude(rect(width + 1.0), 0.6, z + height - 0.2)),
          frame, "structure")


# ---------------------------------------------------------------- podium

def add_podium_terraces(b, zone_name, tiers, corner_radius=6.0, joint_h=0.3, shop_sill=0.5, shop_head=1.0,
                        wall=PODIUM_STONE, joint=PODIUM_JOINT, parapet=PARAPET, glass=SHOP_GLASS):
    """Pale, mostly solid podium that steps up a slope, with rounded corners.

    The mapped zone gives the lowest terrace (outline rounded to `corner_radius`); each entry of
    `tiers` = (clip polygon points, inset from the footprint edge, top, storeys) stacks a smaller
    terrace on the one before. Walls are solid with a fine joint line at each floor, a parapet band
    at the top, and shopfront glazing only on the first storey of each terrace.
    Returns the list of terrace zone names, lowest first."""
    base = b.zone(zone_name)
    names, prev_top = [], 0.0
    specs = [(None, 0.0, base.top, len(base.storeys))] + list(tiers)
    for i, (clip, inset, top, levels) in enumerate(specs):
        poly = base.polygon if clip is None else largest_piece(base.inset(inset).intersection(Polygon(clip)))
        nm = f"{zone_name}_terrace_{i + 1}"
        b.add_zone(nm, round_corners(poly, corner_radius), prev_top, top, levels)
        b.mass(nm, wall, name=f"{zone_name}_wall" if i == 0 else f"{nm}_wall")
        names.append(nm)
        prev_top = top
    for nm in names:
        z = b.zone(nm)
        walls = z.edges(min_length=0.6, simplify=0)
        lines = [wall_panel(e, 0, e.length, s.z1 - joint_h / 2, s.z1 + joint_h / 2, 0.06) for e in walls for s in z.storeys[:-1]]
        b.add(f"{nm}_joints", merge(lines), joint, "wall")
        b.spandrels(nm, parapet, height=1.4, proud=0.3, name=f"{nm}_parapet", storeys=z.storeys[-1:], edges=walls)
        b.window_bands(nm, glass, name=f"{nm}_shopfront", sill=shop_sill, head=shop_head, margin=0.0, proud=0.07,
                       storeys=z.storeys[:1], edges=z.edges(min_length=4.0, simplify=0))
    return names


def deck_height_at(b, terrace_names, x, y):
    """Top of the highest terrace that contains (x, y)."""
    tops = [b.zone(n).top for n in terrace_names if poly_contains_xy(b.zone(n).polygon, x, y)]
    return max(tops) if tops else 0.0


def add_roof_gardens(b, terrace_names, keepouts, edge=4.0, tree_spacing=17.0, thickness=0.45,
                     lawn=LAWN, tree=TREE):
    """Lawn and trees on the exposed top of each terrace, clear of `keepouts` (shapely polygons)."""
    for i, nm in enumerate(terrace_names):
        z = b.zone(nm)
        region = z.polygon
        if i + 1 < len(terrace_names):
            region = region.difference(b.zone(terrace_names[i + 1]).polygon.buffer(1.5))
        region = region.buffer(-edge)
        for k in keepouts:
            region = region.difference(k)
        beds = [p.simplify(0.3) for p in pieces_of(region, 30.0)]
        if not beds:
            continue
        b.add(f"roof_garden_{i + 1}", merge([extrude(p, thickness, z.top - 0.05) for p in beds]), lawn, "ground")
        trees = []
        for j, p in enumerate(beds):
            inner = p.buffer(-2.5)
            if inner.is_empty:
                continue
            for x, y, s in scatter_points(inner, tree_spacing, seed=101 * (i + 1) + j):
                trees.append(shape_tree(7.5 * s, 3.0 * s, (x, y, z.top + thickness - 0.1)))
        if trees:
            b.add(f"garden_trees_{i + 1}", merge(trees), tree, "ornament")


def skylight_outline(x, y, length, width, angle_deg, grow=0.0):
    """Elliptical plan outline of a skylight (for keep-outs)."""
    return Polygon(ring(length / 2 + grow, width / 2 + grow, 24, (x, y), math.radians(angle_deg)))


def add_skylights(b, name, spots, rise=4.0, glass=PALE_GLASS, curb=PARAPET):
    """Long glass vaults lighting the mall below. spots = [(x, y, z, length, width, angle_deg)]."""
    vaults, curbs = [], []
    for x, y, zz, length, width, ang in spots:
        v = scale(dome(1.0, 1.0, sections=16), length / 2, width / 2, rise)
        vaults.append(translate(rotate_z(v, ang), x, y, zz + 0.5))
        curbs.append(extrude(skylight_outline(x, y, length, width, ang, 0.8), 0.9, zz - 0.1))
    b.add(name, merge(vaults), glass, "glass")
    b.add(f"{name}_curb", merge(curbs), curb, "wall")


def add_glass_prow(b, name, base_xy, bearing_deg, width, depth, height, z, n_ribs=7, levels=6,
                   glass=ATRIUM_GLASS, rib=CRYSTAL_RIB):
    """Glass atrium shaped like a ship's prow: a half-ellipse in plan whose nose points along
    `bearing_deg`, drawing in as it rises from z to z + height."""
    out = bearing_vec(bearing_deg)
    across = np.array([out[1], -out[0]])
    base = np.asarray(base_xy, float)
    angs = np.linspace(0, math.pi, 13)[:-1]        # the last nose point is the first back point

    def ring_at(t):
        k = 1 - 0.72 * t ** 1.6
        back = [base + across * (-width / 2 * k + width * k * i / 4) for i in range(4)]
        nose = [base + across * (width / 2 * k * math.cos(a)) + out * (depth * k * math.sin(a)) for a in angs]
        return np.array(back + nose)

    ts = np.linspace(0, 1, levels + 1)
    b.add(f"{name}_glass", loft([(ring_at(t), z + height * t) for t in ts]), glass, "glass")
    bars = []
    out3 = np.array([out[0], out[1], 0.0])
    ac3 = np.array([across[0], across[1], 0.0])
    for a in np.linspace(0.12, math.pi - 0.12, n_ribs):
        path = []
        for t in ts:
            k = 1 - 0.72 * t ** 1.6
            p = base + across * ((width / 2 * k + 0.2) * math.cos(a)) + out * ((depth * k + 0.2) * math.sin(a))
            path.append([p[0], p[1], z + height * t])
        bars.append(shape_bar(path, -ac3 * math.sin(a) + out3 * math.cos(a), ac3 * math.cos(a) + out3 * math.sin(a), 0.45, 0.5))
    b.add(f"{name}_ribs", merge(bars), rib, "structure")


def nearest_edge(zone, xy, min_length=8.0):
    """Wall of a zone whose midpoint is nearest to xy."""
    return min(zone.edges(min_length=min_length, simplify=0),
               key=lambda e: float(np.linalg.norm(e.point(e.length / 2)[:2] - np.asarray(xy))))


def add_glazed_bay(b, name, zone_name, near_xy, width, z0, z1, bays=6, depth=1.2,
                   glass=ATRIUM_GLASS, frame=PARAPET):
    """Large glazed atrium front on the wall nearest `near_xy`: a projecting portal frame `width`
    wide from z0 to z1, glass inside it, slim mullions and one transom. Returns (edge, u_mid, width)."""
    e = nearest_edge(b.zone(zone_name), near_xy)
    w = min(width, e.length - 1.5)
    um = e.length / 2
    b.add(f"{name}_glass", wall_panel(e, um - w / 2, um + w / 2, z0, z1, depth * 0.5), glass, "glass")
    parts = [wall_slab(e, um + s * w / 2 - 0.5, um + s * w / 2 + 0.5, z0, z1 + 1.0, depth) for s in (-1, 1)]
    parts.append(wall_slab(e, um - w / 2 - 0.5, um + w / 2 + 0.5, z1, z1 + 1.0, depth))
    for k in range(1, bays):
        u = um - w / 2 + w * k / bays
        parts.append(wall_slab(e, u - 0.15, u + 0.15, z0, z1, depth * 0.5 + 0.2))
    zm = z0 + (z1 - z0) * 0.45
    parts.append(wall_slab(e, um - w / 2, um + w / 2, zm - 0.2, zm + 0.2, depth * 0.5 + 0.2))
    b.add(f"{name}_frame", merge(parts), frame, "structure")
    return e, um, w


def add_entrance(b, edge, u_mid, door_z, bay_w, pairs=2, leaf_w=1.6, leaf_h=3.4, out=0.9,
                 landing_d=6.0, steps=3, tread=0.6, canopy_d=5.0,
                 stone=PODIUM_STONE, frame=PARAPET, door=DOOR):
    """Street doors on a wall: a landing at door_z with steps down to the ground line, a canopy,
    and `pairs` double doors standing `out` metres off the wall. Each leaf is its own part with a
    revolute joint on its hinge edge (swings outward). Returns the door part names."""
    e, um = edge, u_mid
    blocks = [box(bay_w + 4.0, landing_d, door_z, center=(0, -landing_d / 2, door_z / 2))]
    rise = door_z / (steps + 1)
    for k in range(1, steps + 1):
        h = door_z - k * rise
        blocks.append(box(bay_w + 4.0, tread, h, center=(0, -(landing_d + (k - 0.5) * tread), h / 2)))
    b.add("entrance_stair", merge([place_on_wall(m, e, um, 0.0) for m in blocks]), stone, "floor")
    b.add("entrance_canopy", wall_slab(e, um - bay_w / 2 - 1.0, um + bay_w / 2 + 1.0,
                                       door_z + leaf_h + 0.6, door_z + leaf_h + 1.0, canopy_d), frame, "structure")
    names = []
    gap = bay_w / (pairs + 1)
    for p in range(pairs):
        uc = um - bay_w / 2 + gap * (p + 1)
        for side, lo, hi in ((-1, -1.45, 0.0), (1, 0.0, 1.45)):
            nm = f"door_main_{len(names) + 1}"
            leaf = rotate_z(box(leaf_w, 0.1, leaf_h), e.angle)
            leaf.apply_translation(e.point(uc + side * leaf_w / 2, door_z + leaf_h / 2, out))
            b.add(nm, leaf, door, "door")
            b.joint(f"{nm}_hinge", "revolute", nm, e.point(uc + side * leaf_w, door_z, out), (0, 0, 1), lo, hi)
            names.append(nm)
    return names


# ---------------------------------------------------------------- the building

SAIL_BEARING = 15.0          # the sails look toward the river confluence, north-north-east
CRYSTAL_TOWERS = ("tower_2", "tower_3_south", "tower_4_south", "tower_5")
TALL_TOWERS = ("tower_3_north", "tower_4_north")
FREE_TOWERS = ("tower_1", "tower_6")
TAGS = {"tower_1": "t1", "tower_2": "t2", "tower_3_south": "t3s", "tower_3_north": "t3n",
        "tower_4_north": "t4n", "tower_4_south": "t4s", "tower_5": "t5", "tower_6": "t6"}
TOP_DEPTH = 0.43             # roof depth as a fraction of the footprint depth
# terraces above the mapped 26 m one: (clip polygon, inset from the footprint edge, top, storeys)
TERRACES = [
    ([(88, 60), (30, 82), (-20, 93), (-50, 104), (-95, 112), (-240, 112), (-240, -200), (60, -200), (60, -60), (72, -25)],
     10.0, 40.0, 3),
    ([(-150, -30), (-35, -30), (-35, -200), (-150, -200)], 20.0, 54.0, 3),
]
# skylight vaults: (x, y, terrace index, length, width, angle)
SKYLIGHTS = [(-44, 60, 1, 34, 12, 78), (22, 40, 1, 30, 11, 68), (-122, 50, 1, 26, 12, 80),
             (-70, -4, 1, 44, 13, 172), (-92, -92, 2, 34, 13, 100)]
ATRIUM = {"base_xy": (41.5, 76.6), "bearing_deg": 20.8, "width": 26.0, "depth": 22.0, "height": 24.0}
# large glazed atrium fronts on the lowest terrace: (name, near point, width, z0, z1)
GLAZED_BAYS = [("atrium_east", (164.0, -94.0), 30.0, 0.6, 19.0), ("atrium_north", (43.0, 136.0), 26.0, 4.0, 23.0),
               ("atrium_west", (-172.0, 41.0), 28.0, 4.0, 23.0), ("atrium_south", (114.0, -176.0), 30.0, 4.0, 23.0)]
ENTRANCE_Z = 0.6


def tower_order(b):
    """Tower zone names from west to east."""
    return sorted(TAGS, key=lambda n: b.zone(n).polygon.centroid.x)


def build_building(spec):
    b = Building(spec)
    terraces = add_podium_terraces(b, "podium", TERRACES)

    crystal = b.zone("the_crystal")
    frames = {}
    for name in tower_order(b):
        z = b.zone(name)
        c, e_u, e_v, depth, width = frame_toward(z.polygon, SAIL_BEARING)
        deck_z = deck_height_at(b, terraces, c[0], c[1])
        if name in CRYSTAL_TOWERS:
            lo, _ = axis_span(crystal.polygon, c, e_u, depth / 2)     # roof starts under the Crystal's south edge
            frames[name] = add_sail_tower(b, name, TAGS[name], SAIL_BEARING, deck_z, back_lean=lo + depth / 2,
                                          top_depth=TOP_DEPTH * depth, crest=1.5, crest_drop=0.3, roof_kind="cradle")
        elif name in TALL_TOWERS:
            frames[name] = add_sail_tower(b, name, TAGS[name], SAIL_BEARING, deck_z, back_lean=0.10 * depth,
                                          top_depth=TOP_DEPTH * depth, top_width_ratio=0.74, roof_z=z.top - 3.0,
                                          slope_drop=22.0, crest=7.5, crest_drop=0.8)
        else:
            frames[name] = add_sail_tower(b, name, TAGS[name], SAIL_BEARING, deck_z, back_lean=0.14 * depth,
                                          top_depth=TOP_DEPTH * depth, roof_z=z.top - 6.0, slope_drop=15.0, crest=6.0,
                                          crest_drop=0.8)

    tube = add_sky_tube(b, "the_crystal")
    add_crystal_saddles(b, tube)
    add_sky_deck(b, tube)
    for name in TALL_TOWERS:
        f = frames[name]
        reach = next(u for u in np.arange(f["depth"] / 2, 120.0, 0.5)
                     if poly_contains_xy(crystal.polygon, *(f["centre"] - f["e_u"] * u)))
        add_sky_link(b, f"sky_link_{TAGS[name][1:]}", f["centre"] - f["e_u"] * (reach + 6.0),
                     f["centre"] - f["e_u"] * (f["depth"] / 2 - 7.0), tube.deck_z - 1.0)

    spots = [(x, y, b.zone(terraces[t]).top, L, W, a) for x, y, t, L, W, a in SKYLIGHTS]
    add_skylights(b, "skylights", spots)
    add_glass_prow(b, "atrium", z=b.zone(terraces[0]).top, **ATRIUM)
    atrium_keep = Polygon(ring(ATRIUM["width"] / 2 + 3, ATRIUM["depth"] + 3, 24, ATRIUM["base_xy"],
                               -math.radians(ATRIUM["bearing_deg"])))
    keep = [b.zone(n).polygon.buffer(5.0) for n in TAGS]
    keep += [skylight_outline(x, y, L, W, a, 3.0) for x, y, _, L, W, a in SKYLIGHTS] + [atrium_keep]
    add_roof_gardens(b, terraces, keep)

    for name, near, width, z0, z1 in GLAZED_BAYS:
        edge, um, w = add_glazed_bay(b, name, terraces[0], near, width, z0, z1)
        if name == "atrium_east":
            add_entrance(b, edge, um, ENTRANCE_Z, w)
    return b


def run_tests(b):
    for name, tag in TAGS.items():
        for part in ("tower_glass", "tower_north_glass", "tower_spandrels", "sail_screen",
                     "sail_fins", "sail_light", "tower_roof"):
            assert f"{part}_{tag}" in b.parts, f"missing {part}_{tag}"
        assert b.parts[f"sail_light_{tag}"].semantic == "sign"
    for part in ("crystal_bearing_saddles", "crystal_viewing_deck_east", "crystal_folded_returns", "podium_wall", "podium_terrace_2_wall", "podium_terrace_3_wall", "crystal_hull", "crystal_glass",
                 "crystal_ribs", "crystal_rim_light", "sky_link_3n", "sky_link_4n", "roof_garden_1", "atrium_glass",
                 "atrium_east_glass", "entrance_stair"):
        assert part in b.parts, f"missing {part}"
    assert len(b.joints) == 4 and all(j.kind == "revolute" for j in b.joints.values())
    top = b.bounds()[1][2]
    assert abs(top - 354.5) < 1.0, f"sail tip should reach 354.5 m, got {top:.1f}"
    # the Crystal: sits on 250 m, about 26.5 m high, close to 300 m long
    lo, hi = b.parts["crystal_hull"].mesh.bounds
    assert abs(lo[2] - 250.0) < 0.6 and abs(b.parts["crystal_glass"].mesh.bounds[1, 2] - 276.5) < 0.6, (lo[2], hi[2])
    assert 265 < float(np.linalg.norm((hi - lo)[:2])) < 320
    lum = lambda c: 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    bearings = []
    for name in tower_order(b):
        z, tag = b.zone(name), TAGS[name]
        c, e_u, _, depth, _ = frame_toward(z.polygon, SAIL_BEARING)
        bearings.append(bearing_of(e_u))
        v = b.parts[f"tower_glass_{tag}"].mesh.vertices
        u = (v[:, :2] - c) @ e_u
        zmax = v[:, 2].max()
        rows = sorted(set(np.round(v[:, 2], 3)))
        depth_at = {zz: np.ptp(u[np.abs(v[:, 2] - zz) < 1e-3]) for zz in rows if zz < zmax - 25}
        z_wide = max(depth_at, key=depth_at.get)
        # the sail: widest low down, roof depth 40-50 % of that, front an arc, back close to vertical
        assert 0.22 <= z_wide / zmax <= 0.38, f"{name}: widest at {z_wide / zmax:.2f} of the height"
        front = lambda z0, z1: u[(v[:, 2] >= z0) & (v[:, 2] <= z1)].max()
        back = lambda z0, z1: u[(v[:, 2] >= z0) & (v[:, 2] <= z1)].min()
        f_low, f_mid, f_top = front(0.28 * zmax, 0.34 * zmax), front(0.62 * zmax, 0.68 * zmax), front(zmax - 0.5, zmax + 0.1)
        top_depth = f_top - back(0.9 * zmax, zmax)
        assert 0.38 <= top_depth / depth_at[z_wide] <= 0.52, f"{name}: roof/widest depth {top_depth / depth_at[z_wide]:.2f}"
        assert f_mid > (f_low + f_top) / 2 + 2.0, f"{name}: front is not a convex arc"
        lean = back(0.9 * zmax, zmax) - back(-0.1, 0.1)
        assert lean < 0.07 * zmax and lean < f_low - f_top, f"{name}: back leans too much ({lean:.1f} m)"
        # the screen is the lightest surface and the tip is the highest point of the tower
        assert lum(b.parts[f"sail_screen_{tag}"].color) > lum(b.parts[f"tower_glass_{tag}"].color) + 0.15
        assert b.parts[f"sail_screen_{tag}"].mesh.bounds[1][2] >= zmax
        if name not in CRYSTAL_TOWERS:
            north_top = v[(u > f_top - 1.0) & (v[:, 2] > zmax - 30)][:, 2].max()
            south_top = v[(u < back(0.9 * zmax, zmax) + 1.0)][:, 2].max()
            assert north_top - south_top > 10, f"{name}: roof is not cut on a slope"
    # the fan: sail bearings turn steadily clockwise from the west tower to the east tower
    assert all(b1 >= b0 - 1.0 for b0, b1 in zip(bearings, bearings[1:])), bearings
    assert 20 < bearings[-1] - bearings[0] < 40, bearings
    # the four Crystal towers stop under it, the free towers stand clear
    for name in CRYSTAL_TOWERS:
        assert b.zone(name).polygon.intersection(b.zone("the_crystal").polygon).area > 0.4 * b.zone(name).polygon.area
        assert b.parts[f"tower_glass_{TAGS[name]}"].mesh.bounds[1][2] <= 250.01
    for name in FREE_TOWERS + TALL_TOWERS:
        assert b.zone(name).polygon.distance(b.zone("the_crystal").polygon) > 20
    assert b.triangle_count() <= 220000, b.triangle_count()
