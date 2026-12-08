"""Chinese tiled roof family: ONE kit merged from the two roof kits of the strong programs
(Hongyadong / Mahavira Hall: shape_chinese_roof, shape_skirt_roof, shape_pavilion_roof,
shape_wall_eave; Great Hall / Qianfo Temple: shape_curved_hip_roof, shape_ribbed_cone_roof) plus the
clock tower's pyramid roof and the church's ridge roof.

  over a rectangle     shape_tile_roof / add_tile_roof        gable | hip | hip_gable | pyramid
  over a polygon/disc  shape_pavilion_roof / add_pavilion_roof  pyramidal (cuanjian) or conical
  round a core         shape_skirt_roof / add_skirt_eave      pent eave ring (yaoyan), any outline
  compositions         add_double_eave_roof (chongyan), add_tiered_pavilion (louge / pagoda)
  apex ornament        shape_roof_finial

Every roof has the same options: `upturn` (how far the eave corners curl up, 0 = straight),
`curve` (concave sag of the slope, 1 = straight) and `detail`:
  0  cheap default for ordinary buildings: few curve segments, no tile ribs
  1  smoother curves, ridge ornaments
  2  landmark: full curve sampling and raised tile ribs      (3 = extra fine)
Roof surfaces are open skins with an eave board and a soffit; they are meant to sit on a wall.
"""
from cityagent.sdk import *
import math
import numpy as np
from cityagent.skills.trad_common import *


# ============================================================================ kernels (private)

def _eave_band(ring, thickness, inner_x, inner_y):
    """Eave board and soffit for a closed eave line of a rectangular roof."""
    loop = np.asarray(list(ring) + [ring[0]], float)
    low = loop - (0, 0, thickness)
    inner = np.column_stack([np.clip(low[:, 0], -inner_x, inner_x), np.clip(low[:, 1], -inner_y, inner_y),
                             np.full(len(low), -thickness)])
    n = len(loop)
    f = []
    for i in range(n - 1):
        f += [(n + i, n + i + 1, i + 1), (n + i, i + 1, i), (n + i, 2 * n + i, 2 * n + i + 1), (n + i, 2 * n + i + 1, n + i + 1)]
    return mesh_from(np.vstack([loop, low, inner]), f)


def _rect_roof_parts(length, width, rise, form="hip_gable", overhang=1.0, upturn=0.5, curve=1.4, detail=0,
                     ridge_size=0.3, rib_spacing=None, eave_thickness=0.25, gable_overhang=0.4):
    """Tiled roof over the wall rectangle length x width (centred, ridge along the longer side, eave
    line at z=0, ridge at z=rise). Returns {"tiles", "ridges", "eaves"[, "gables"][, "ribs"]}."""
    if width > length + 1e-9:
        out = _rect_roof_parts(width, length, rise, form, overhang, upturn, curve, detail, ridge_size,
                               rib_spacing, eave_thickness, gable_overhang)
        return {k: rotate_z(m, _QUARTER) for k, m in out.items()}
    n_up, n_mid, n_corner = _mesh_grid(detail)
    ox = min(gable_overhang, overhang) if form == "gable" else overhang
    hl, hw = length / 2.0 + ox, width / 2.0 + overhang
    d = {"gable": 0.0, "hip": hw, "pyramid": hw}.get(form, hw / 2.0)
    d = min(d, hl)
    H = float(rise)
    reach = max(min(0.7 * hw, 0.45 * hl), 0.05)
    rib_w = 0.22
    if rib_spacing is None:
        rib_spacing = min(max(hw / 6.0, 0.6), 1.4) if detail >= 2 else 0.0

    def P(x, y, s, cd, dz=0.0):
        """Roof surface point. s: plan distance in from the eave, cd: distance to the corner along it."""
        c = max(0.0, 1 - cd / reach) ** 2 * max(0.0, 1 - s / reach)
        return (x, y, H * (s / hw) ** curve + upturn * c + dz)

    td = d / hw
    ts = sorted(set([round(k / n_up, 6) for k in range(n_up + 1)] + [round(td, 6)]))
    gx = _eave_fracs(hl, reach, n_mid, n_corner)
    gy = _eave_fracs(hw, reach, max(2, n_mid // 2) if detail else 1, n_corner)

    def half_x(s):
        return hl - s if s <= d + 1e-9 else hl - d

    # --- tile surfaces
    front = [[P(g * half_x(t * hw), -(hw - t * hw), t * hw, hl - abs(g * half_x(t * hw))) for g in gx] for t in ts]
    tiles = [_grid(front)]
    tiles.append(rotate_z(tiles[0], _HALF))
    end_rows = [[P(hl - t * hw, g * (hw - t * hw), t * hw, hw - abs(g * (hw - t * hw))) for g in gy]
                for t in ts if t <= td + 1e-9]
    gables = []
    if len(end_rows) > 1:
        end = _grid(end_rows)
        tiles += [end, rotate_z(end, _HALF)]
    if td < 1 - 1e-6:
        xg = hl - d - min(0.5, 0.4 * d) if d > 1e-6 else hl - ox
        g_rows = [] if d > 1e-6 else [[(xg, -hw, -eave_thickness), (xg, hw, -eave_thickness)]]
        for t in ts:
            if t >= td - 1e-9:
                s = t * hw
                zz = P(hl - d, 0.0, s, d)[2]
                g_rows.append([(xg, -(hw - s), zz), (xg, hw - s, zz)])
        gable = _grid(g_rows)
        gables = [gable, rotate_z(gable, _HALF)]
        if d > 1e-6:   # ledge between the top of the end slope and the recessed gable
            zb = P(hl - d, 0.0, d, d)[2]
            ledge = _grid([[(hl - d, -(hw - d), zb), (hl - d, hw - d, zb)], [(xg, -(hw - d), zb), (xg, hw - d, zb)]])
            tiles += [ledge, rotate_z(ledge, _HALF)]

    # --- eave board and soffit
    f_eave = [P(g * hl, -hw, 0, hl - abs(g * hl)) for g in gx]
    e_eave = [P(hl, g * hw, 0, hw - abs(g * hw)) for g in gy]
    loop = f_eave[:-1] + e_eave[:-1] + [(-x, -y, z) for x, y, z in f_eave[:-1]] + [(-x, -y, z) for x, y, z in e_eave[:-1]]
    ix, iy = max(hl - ox, 0.05), max(hw - overhang, 0.05)
    eaves = [_eave_band(loop, eave_thickness, ix, iy),
             _grid([[(-ix, iy, -eave_thickness), (ix, iy, -eave_thickness)], [(-ix, -iy, -eave_thickness), (ix, -iy, -eave_thickness)]])]

    # --- ridges
    rs = ridge_size
    ridges = []
    rl = hl - d
    if rl > rs:
        ridges.append(box(2 * rl, rs, rs * 1.4, (0, 0, H + rs * 0.5)))
        if detail >= 1:
            for sx in (1, -1):   # upswept ridge ends and a centre ornament
                ridges += _bars([(sx * (rl - rs), 0, H + rs * 0.9), (sx * (rl + rs * 0.6), 0, H + rs * 1.8),
                                 (sx * (rl + rs * 1.1), 0, H + rs * 3.0)], rs * 0.8)
            ridges.append(box(rs * 1.2, rs * 1.2, rs * 1.6, (0, 0, H + rs * 1.8)))
    else:
        ridges.append(cone(rs * 1.6, rs * 4, 8, (0, 0, H - rs)))
    for sx in (1, -1):
        for sy in (1, -1):
            if td < 1 - 1e-6 and (d > 1e-6 or detail >= 1):      # descending ridge along the gable edge
                xr = hl - d if d > 1e-6 else hl - rs * 0.4
                ridges += _bars([(sx * xr, sy * (hw - t * hw), P(hl - d, 0.0, t * hw, d)[2]) for t in ts if t >= td - 1e-9],
                                rs * 0.8, rs * 0.3)
            if d > 1e-6:                                         # hip ridge down to the upturned corner
                ss = [round(t * hw, 5) for t in ts if t <= td + 1e-9]
                if detail >= 1:
                    ss += [round(reach * k / 4, 5) for k in range(1, 4) if reach * k / 4 < d]
                hip = [P(hl - s, hw - s, s, s) for s in sorted(set(ss))]
                if upturn > 0.05:                                # the horn past the corner
                    hs = min(1.0, hw / 5.0)
                    hip = [(hip[0][0] + 0.45 * hs, hip[0][1] + 0.45 * hs, hip[0][2] + (0.35 + 0.25 * upturn) * hs)] + hip
                ridges += _bars([(sx * x, sy * y, z) for x, y, z in hip], rs * 0.8, rs * 0.3)

    out = {"tiles": merge(tiles), "ridges": merge(ridges), "eaves": merge(eaves)}
    if gables:
        out["gables"] = merge(gables)

    # --- tile ribs: raised strips running down the slopes
    if rib_spacing and rib_spacing > 0:
        ribs = []
        w, dz = rib_w / 2, 0.07
        nx = int(hl // rib_spacing)
        for k in range(-nx, nx + 1):
            x = k * rib_spacing
            t_top = 1.0 if abs(x) <= hl - d else (hl - abs(x)) / hw
            if t_top * hw < 0.4:
                continue
            tt = [t for t in ts if t < t_top - 1e-6] + [t_top]
            rows = [[P(x - w, -(hw - t * hw), t * hw, hl - abs(x), dz), P(x + w, -(hw - t * hw), t * hw, hl - abs(x), dz)] for t in tt]
            m = _grid(rows)
            ribs += [m, rotate_z(m, _HALF)]
        ny = int((hw - 0.3) // rib_spacing) if d > 1e-6 else -1
        for k in range(-ny, ny + 1):
            y = k * rib_spacing
            s_top = min(d, hw - abs(y))
            if s_top < 0.4:
                continue
            tt = [t for t in ts if t * hw < s_top - 1e-6] + [s_top / hw]
            rows = [[P(hl - t * hw, y - w, t * hw, hw - abs(y), dz), P(hl - t * hw, y + w, t * hw, hw - abs(y), dz)] for t in tt]
            m = _grid(rows)
            ribs += [m, rotate_z(m, _HALF)]
        if ribs:
            out["ribs"] = merge(ribs)
    return out


def _skirt_parts(poly, depth, rise, upturn=0.4, curve=1.3, detail=0, ridge_size=0.25, eave_thickness=0.22,
                 mask=None, inward=0.0, rib_spacing=0.0):
    """Ring of tiled slope round ANY outline: the eave line is the outline pushed out by `depth`
    (z=0), the slope climbs `rise` to the wall line (the outline, or the outline pulled in by
    `inward`). Convex corners are hipped and curl up by `upturn`; `mask` (one flag per edge of the
    simplified outline) limits the eave to some walls, whose free ends curl up like a pent roof.
    Returns {"tiles", "ridges", "eaves"[, "ribs"]} in map xy, z from 0."""
    pts = _ccw_points(poly, 0.3)
    n = len(pts)
    if n < 3 or depth <= 0.05:
        return {}
    dirs, nrm = [], []
    for i in range(n):
        v = pts[(i + 1) % n] - pts[i]
        v = v / max(float(np.linalg.norm(v)), 1e-9)
        dirs.append(v)
        nrm.append(np.array([v[1], -v[0]]))
    mask = [True] * n if mask is None else list(mask)
    convex = [float(dirs[i - 1][0] * dirs[i][1] - dirs[i - 1][1] * dirs[i][0]) > 1e-3 for i in range(n)]
    if inward > 0 and (poly.buffer(-inward - 0.3, join_style=2).is_empty or not all(mask)):
        inward = 0.0
    n_up = {0: 2, 1: 3}.get(int(detail), 3)
    _, n_mid, n_corner = _mesh_grid(detail)
    ts = [k / n_up for k in range(n_up + 1)]
    th, rs = eave_thickness, ridge_size

    def offset(i, k, other, dist):
        if not mask[other]:
            return pts[i] + nrm[k] * dist
        den = 1.0 + float(np.dot(nrm[k], nrm[other]))
        if den < 0.3:
            return pts[i] + nrm[k] * dist
        return pts[i] + (nrm[k] + nrm[other]) / den * dist

    tiles, eaves, ridges, ribs = [], [], [], []
    for k in range(n):
        if not mask[k]:
            continue
        i0, i1 = k, (k + 1) % n
        o0, o1 = (k - 1) % n, (k + 1) % n
        E0, E1 = offset(i0, k, o0, depth), offset(i1, k, o1, depth)
        W0, W1 = offset(i0, k, o0, -inward), offset(i1, k, o1, -inward)
        Le = float(np.linalg.norm(E1 - E0))
        if Le < 0.3:
            continue
        lift0 = (not mask[o0]) or convex[i0]
        lift1 = (not mask[o1]) or convex[i1]
        reach = max(min(2.2 * depth, 0.45 * Le), 0.05)

        def P(g, t, dz=0.0):
            e, w = E0 + (E1 - E0) * g, W0 + (W1 - W0) * g
            p = e + (w - e) * t
            cd = min(g * Le if lift0 else 1e9, (1 - g) * Le if lift1 else 1e9)
            c = max(0.0, 1 - cd / reach) ** 2 * (1 - t)
            return (p[0], p[1], rise * t ** curve + upturn * c + dz)

        gs = [(g + 1) / 2 for g in _eave_fracs(Le / 2, reach, n_mid if Le > 6 * depth or detail else 1, n_corner)]
        rows = [[P(g, t) for g in gs] for t in ts]
        tiles.append(_grid(rows))
        top = np.asarray(rows[0], float)
        low = top - (0, 0, th)
        inner = np.array([[*(W0 + (W1 - W0) * g), -th] for g in gs])
        m = len(top)
        f = []
        for i in range(m - 1):
            f += [(m + i, m + i + 1, i + 1), (m + i, i + 1, i), (m + i, 2 * m + i, 2 * m + i + 1), (m + i, 2 * m + i + 1, m + i + 1)]
        eaves.append(mesh_from(np.vstack([top, low, inner]), f))
        if detail >= 1:
            ridges += _bars([(W0[0], W0[1], rise), (W1[0], W1[1], rise)], rs, rs * 0.4)
        for end, i, other, lifted in ((0, i0, o0, lift0), (-1, i1, o1, lift1)):
            line = [r[end] for r in rows]
            if not mask[other]:                 # free end: close the cheek and run a bar down the verge
                w = W0 if end == 0 else W1
                tri = [line[0], (w[0], w[1], 0.0), (w[0], w[1], rise)]
                tiles.append(mesh_from(tri, [[0, 1, 2], [0, 2, 1]]))
                ridges += _bars(line, rs * 0.8, rs * 0.3)
            elif end == 0 and convex[i]:        # hip (once per corner)
                if upturn > 0.05:
                    out_dir = (nrm[k] + nrm[other]) / max(float(np.linalg.norm(nrm[k] + nrm[other])), 1e-6)
                    line = [(line[0][0] + out_dir[0] * 0.45, line[0][1] + out_dir[1] * 0.45, line[0][2] + 0.3 + 0.25 * upturn)] + line
                ridges += _bars(line, rs * 0.8, rs * 0.3)
        if rib_spacing and rib_spacing > 0:
            cnt = int(Le // rib_spacing)
            w = 0.11 / Le
            for j in range(1, cnt):
                g = j / cnt
                ribs.append(_grid([[P(g - w, t, 0.07), P(g + w, t, 0.07)] for t in ts]))
    if not tiles:
        return {}
    out = {"tiles": merge(tiles), "eaves": merge(eaves)}
    if ridges:
        out["ridges"] = merge(ridges)
    if ribs:
        out["ribs"] = merge(ribs)
    return out


def _pavilion_parts(points, height, upturn=0.5, curve=1.5, detail=0, ridge_size=0.25, eave_thickness=0.22, top_scale=0.0):
    """Pyramidal roof over a convex polygon: every side sweeps up to the apex above the centroid
    (or to a smaller copy of the outline, `top_scale`). Eave at z=0. {"tiles", "ridges", "eaves"}."""
    poly = Polygon(points)
    pts = _ccw_points(poly, 0)
    c = np.asarray(poly.centroid.coords[0])
    n_up, n_mid, n_corner = _mesh_grid(detail)
    n_mid = max(1, n_mid // 2)
    ts = [k / n_up for k in range(n_up + 1)]
    tiles, eave_loop, ridges = [], [], []
    for i in range(len(pts)):
        a, b_ = pts[i], pts[(i + 1) % len(pts)]
        L = float(np.linalg.norm(b_ - a))
        reach = max(0.35 * L, 0.05)
        gs = [(g + 1) / 2 for g in _eave_fracs(L / 2, reach, n_mid, n_corner)]
        rows = []
        for t in ts:
            row = []
            for g in gs:
                e = a + (b_ - a) * g
                p = e + (c - e) * t * (1 - top_scale)
                cd = min(g, 1 - g) * L
                lift = max(0.0, 1 - cd / reach) ** 2 * max(0.0, 1 - t / 0.5)
                row.append((p[0], p[1], height * t ** curve + upturn * lift))
            rows.append(row)
        tiles.append(_grid(rows))
        eave_loop += rows[0][:-1]
        hip = [r[0] for r in rows]
        if upturn > 0.05:
            out_dir = (a - c) / max(np.linalg.norm(a - c), 1e-6)
            hip = [(hip[0][0] + out_dir[0] * 0.5, hip[0][1] + out_dir[1] * 0.5, hip[0][2] + 0.3 + 0.25 * upturn)] + hip
        ridges += _bars(hip, ridge_size, ridge_size * 0.3)
    loop = np.asarray(eave_loop + [eave_loop[0]], float)
    low = loop - (0, 0, eave_thickness)
    m = len(loop)
    f = []
    for i in range(m - 1):
        f += [(m + i, m + i + 1, i + 1), (m + i, i + 1, i)]
    under = np.column_stack([pts[::-1], np.full(len(pts), -eave_thickness)])
    eaves = [mesh_from(np.vstack([loop, low]), f), _fan(under)]
    return {"tiles": merge(tiles), "ridges": merge(ridges), "eaves": merge(eaves)}


def _cone_parts(r_eave, r_top, rise, curve=1.4, sides=24, ribs=0, rib_depth=0.2, steps=3, eave_thickness=0.22):
    """Conical tiled roof tier: from the eave circle r_eave at z=0 up to r_top at z=rise; `ribs`
    tile ridges run down the slope (zig-zag section). {"tiles", "eaves"}."""
    n = 2 * ribs if ribs else max(int(sides), 8)
    ang = np.linspace(0, 2 * math.pi, n + 1)
    rows = []
    for i in range(steps + 1):
        t = i / steps
        r = r_eave + (r_top - r_eave) * t
        rr = np.full(n + 1, r)
        if ribs:
            rr = np.where(np.arange(n + 1) % 2 == 0, r, r - rib_depth * r / r_eave)
        rows.append(np.column_stack([rr * np.cos(ang), rr * np.sin(ang), np.full(n + 1, rise * t ** curve)]))
    top = rows[0]
    low = top - (0, 0, eave_thickness)
    rin = max(r_eave - 2.0, 0.5 * r_eave)
    inner = np.column_stack([rin * np.cos(ang), rin * np.sin(ang), np.full(n + 1, -eave_thickness)])
    m = n + 1
    f = []
    for i in range(n):
        f += [(m + i, m + i + 1, i + 1), (m + i, i + 1, i), (m + i, 2 * m + i, 2 * m + i + 1), (m + i, 2 * m + i + 1, m + i + 1)]
    return {"tiles": _grid(rows), "eaves": mesh_from(np.vstack([top, low, inner]), f)}


def _outline_roof_parts(poly, rise, form="gable", overhang=0.5, eave_thickness=0.2, bearing=None):
    """Pitched roof from any eave outline up to one ridge along the long axis of its bounding
    rectangle: every eave point is tied to the nearer end of the ridge, so the long sides become
    roof planes and the ends gables (form "gable") or hips. On a tapering plot the ridge falls
    towards the narrow end (constant pitch). {"tiles", "eaves"}; eave at z=0."""
    outer = poly.buffer(overhang, join_style=2) if overhang > 0 else poly
    if outer.geom_type != "Polygon":
        outer = _biggest(outer) or poly
    pts = _ccw_points(outer, 0.3)
    (cx, cy), L, W, ang = oriented_box(outer)
    ux = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))])
    if bearing is not None:            # ridge along a given bearing: measure the plan in that frame
        ux = np.array([math.cos(math.radians(bearing)), math.sin(math.radians(bearing))])
        su, sv = pts @ ux, pts @ np.array([-ux[1], ux[0]])
        L, W = float(np.ptp(su)), float(np.ptp(sv))
        mid = ux * (su.min() + su.max()) / 2 + np.array([-ux[1], ux[0]]) * (sv.min() + sv.max()) / 2
        cx, cy = float(mid[0]), float(mid[1])
    half = L / 2 if form == "gable" else max((L - W) / 2, 0.02 * L)
    a = np.array([cx, cy]) - ux * half
    c = np.array([cx, cy]) + ux * half
    pick = ((pts - a) @ ux) >= half
    n = len(pts)
    uy = np.array([-ux[1], ux[0]])
    us, vs = (pts - np.array([cx, cy])) @ ux, (pts - np.array([cx, cy])) @ uy
    wa = float(np.ptp(vs[us < -0.25 * L])) if np.sum(us < -0.25 * L) > 1 else W
    wc = float(np.ptp(vs[us > 0.25 * L])) if np.sum(us > 0.25 * L) > 1 else W
    ra, rc = rise * max(wa, 0.3 * W) / max(wa, wc, 1e-6), rise * max(wc, 0.3 * W) / max(wa, wc, 1e-6)
    verts = np.vstack([np.column_stack([pts, np.zeros(n)]), [a[0], a[1], ra], [c[0], c[1], rc]])
    faces = []
    for i in range(n):
        j = (i + 1) % n
        ri, rj = n + int(pick[i]), n + int(pick[j])
        faces.append((i, j, ri))
        if ri != rj:
            faces.append((j, rj, ri))
    loop = np.column_stack([np.vstack([pts, pts[:1]]), np.zeros(n + 1)])
    low = loop - (0, 0, eave_thickness)
    f = []
    for i in range(n):
        f += [(n + 1 + i, n + 2 + i, i + 1), (n + 1 + i, i + 1, i)]
    return {"tiles": mesh_from(verts, faces), "eaves": mesh_from(np.vstack([loop, low]), f)}


def _finial(height, radius=None, style="baoding", sections=10):
    r, h = (radius if radius else 0.25 * height), height
    if style == "cross":
        bar = max(0.08 * h, 0.12)
        return merge(box(bar, bar, h, (0, 0, h / 2)), box(0.6 * h, bar, bar, (0, 0, h * 0.68)))
    if style == "ball":
        return merge(sphere(r, (0, 0, r * 0.8), 1), cylinder(r * 0.22, h * 0.8, 8), cone(r * 0.3, h * 0.25, 8, (0, 0, h * 0.75)))
    prof = [(0, 0), (r, 0), (r, 0.10 * h), (0.62 * r, 0.16 * h), (0.80 * r, 0.24 * h), (0.95 * r, 0.34 * h),
            (0.80 * r, 0.45 * h), (0.38 * r, 0.54 * h), (0.50 * r, 0.60 * h), (0.22 * r, 0.68 * h),
            (0.10 * r, 0.80 * h), (0.04 * r, h), (0, h)]
    return revolve(prof, sections=sections)


def _zone_roof(poly, z, form, pitch, rise, overhang, upturn, curve, detail, fit, ridge_size=None, rib_spacing=None,
               bearing=None):
    """Roof parts (map frame) for a footprint polygon with the eave at height z. Returns (parts, top z)."""
    bag, top = {}, z
    if fit == "outline":
        (_, _), L, W, _ = oriented_box(poly)
        h = rise if rise else pitch * (W + 2 * overhang)
        for k, m in _outline_roof_parts(poly, h, "gable" if form == "gable" else "hip", min(overhang, 0.25 * W), bearing=bearing).items():
            bag.setdefault(k, []).append(translate(m, 0, 0, z))
        return {k: merge(v) for k, v in bag.items()}, z + h
    rects = [oriented_box(poly)] if fit == "box" else _roof_rects(poly)
    for (cx, cy), L, W, ang in rects:
        oh = min(overhang, 0.3 * W)
        up = min(upturn, 0.12 * (W + 2 * oh))
        h = rise if rise else pitch * (W + 2 * oh)
        rs = ridge_size or min(0.3, 0.05 * W + 0.1)
        parts = _rect_roof_parts(L, W, h, form, oh, up, curve, detail, rs, rib_spacing)
        for k, m in parts.items():
            bag.setdefault(k, []).append(_place(m, cx, cy, z, ang))
        top = max(top, z + h)
    return {k: merge(v) for k, v in bag.items()}, top


def _put_roof(b, name, parts, tile, ridge, eave, gable=None):
    _put(b, f"{name}_tiles", parts.get("tiles"), tile, "roof")
    _put(b, f"{name}_ridges", parts.get("ridges"), ridge, "roof")
    _put(b, f"{name}_eaves", parts.get("eaves"), eave, "roof")
    _put(b, f"{name}_ribs", parts.get("ribs"), tuple(0.8 * c for c in tile), "roof")
    _put(b, f"{name}_gables", parts.get("gables"), gable if gable is not None else eave, "wall")


def _edge_mask(zone, poly, facing):
    """One flag per edge of the simplified outline: does it lie on a wall picked by `facing`?"""
    if facing is None:
        return None
    pts = _ccw_points(poly, 0.3)
    picked = _pick_edges(zone, facing, min_length=1.0, simplify=0.3)
    mask = []
    for i in range(len(pts)):
        a, c = pts[i], pts[(i + 1) % len(pts)]
        v = c - a
        v = v / max(float(np.linalg.norm(v)), 1e-9)
        nrm, mid = np.array([v[1], -v[0]]), (a + c) / 2
        ok = False
        for e in picked:
            rel = mid - e.origin
            if float(np.dot(nrm, e.normal)) > 0.97 and abs(float(np.dot(rel, e.normal))) < 0.6 and -0.5 < float(np.dot(rel, e.direction)) < e.length + 0.5:
                ok = True
        mask.append(ok)
    return mask if any(mask) else None


# ============================================================================ L5 shapes

def shape_tile_roof(length=12.0, width=8.0, rise=None, form="hip_gable", overhang=1.0, upturn=0.5, curve=1.4,
                    detail=0, ridge_size=0.3):
    """Chinese tiled roof over a wall rectangle `length` x `width`, as one mesh.
    Local frame: centred on the origin, ridge along the longer side, eave line at z=0 (the corners
    rise by `upturn`), ridge at z=`rise` (default 0.3 x the eave span). The eave oversails the
    walls by `overhang`.
    form: "gable" (two slopes, xuanshan / yingshan), "hip" (four slopes, wudian), "hip_gable"
    (xieshan: hips below small gables), "pyramid" (cuanjian, for square plans).
    curve: 1 straight slope, 1.3-1.6 the concave Chinese sag. detail: 0 cheap, 1 smooth, 2 with tile ribs.
    Cost: gable about 110 triangles, hip_gable 250, hip 220 at detail 0; hip_gable about 700 at
    detail 1 and 1,500-3,000 at detail 2 (ribs: 8 per rib)."""
    h = rise if rise else 0.3 * (min(length, width) + 2 * overhang)
    return merge(list(_rect_roof_parts(length, width, h, form, overhang, upturn, curve, detail, ridge_size).values()))


def shape_skirt_roof(length=12.0, width=8.0, depth=1.5, rise=0.8, upturn=0.4, curve=1.3, detail=0, ridge_size=0.25):
    """Skirt roof (lower eave of a double-eaved roof, or the eave between two storeys of a tower):
    a ring of tiled slope round a rectangular core `length` x `width`, hipped at the four corners.
    Local frame: core centred on the origin; the eave line lies `depth` outside the core at z=0 and
    the slope climbs `rise` to the core wall. Corners curl up by `upturn`.
    Cost: about 190 triangles at detail 0, 420 at detail 1, 600 at detail 2."""
    parts = _skirt_parts(Polygon(_rect_points((0, 0), length, width, 0.0)), depth, rise, upturn, curve, detail, ridge_size)
    return merge(list(parts.values()))


def shape_pavilion_roof(radius=4.0, height=3.0, sides=4, points=None, top_scale=0.0, upturn=0.5, curve=1.5,
                        detail=0, finial=0.0):
    """Pavilion roof with one apex: pyramidal (cuanjian) over a regular polygon of `sides` sides
    whose flats are `radius` from the centre (or over the convex eave outline `points`), conical
    when `sides` >= 12. Eave at z=0, apex at z=`height`. `top_scale` > 0 stops the slope at that
    fraction of the plan (a lower tier of a tiered roof). `finial` is the height of the apex
    ornament (0 = none). Upturn applies to polygonal plans only.
    Cost: square about 190 triangles at detail 0, 500 at detail 2; cone 6 x sides (+240 for the finial)."""
    if points is None and sides >= 12:
        ribs = int(sides) if detail >= 2 else 0
        parts = _cone_parts(radius, radius * top_scale, height, curve, int(sides), ribs, 0.2, 3 + 2 * min(int(detail), 2))
    else:
        if points is None:
            rc = radius / math.cos(math.pi / sides)
            points = ring(rc, n=int(sides), rotation=math.pi / sides)
        parts = _pavilion_parts(points, height, upturn, curve, detail, top_scale=top_scale)
    ms = list(parts.values())
    if finial > 0:
        c = Polygon(points).centroid.coords[0] if points is not None else (0.0, 0.0)
        ms.append(translate(_finial(finial), c[0], c[1], height - 0.15 * finial))
    return merge(ms)


def shape_roof_finial(height=1.5, radius=None, style="baoding", sections=10):
    """Apex ornament standing on z=0: "baoding" (gilded lotus plinth, bulb and spike of a pavilion
    or temple roof), "ball" (ball on a rod with a point: towers, small halls) or "cross" (church).
    `radius` defaults to a quarter of the height.
    Cost: baoding 24 x sections triangles (240), ball about 130, cross 24."""
    return _finial(height, radius, style, sections)


# ============================================================================ L4 elements

def add_tile_roof(b, zone_name, form="hip_gable", pitch=0.3, rise=None, overhang=1.0, upturn=0.5, curve=1.4,
                  detail=0, fit="auto", base_z=None, rib_spacing=None, ridge_bearing=None, tile=_TILE, ridge=_RIDGE,
                  eave=_TIMBER, gable=_CREAM, name="roof"):
    """Chinese tiled roof on top of a zone (eave line at the zone top, or at `base_z`).
    form: "gable" | "hip" | "hip_gable" | "pyramid" (see shape_tile_roof). The ridge height is
    `rise`, or `pitch` x the eave span of the shorter side.
    fit: "auto" roofs the zone's oriented bounding rectangle, and an L / T / U-shaped zone with one
    roof per wing (up to three intersecting roofs); "box" always uses the bounding rectangle;
    "outline" ties the true outline to a single ridge (cheapest, follows irregular plots exactly,
    no upturn; on a tapering plot the ridge falls towards the narrow end; `ridge_bearing`,
    degrees from east counter-clockwise, turns the ridge away from the long axis). Overhang and upturn shrink automatically on tiny plots. `rib_spacing` sets the
    distance between raised tile ribs (None: automatic at detail >= 2, none below; 0: never).
    Parts: <name>_tiles, <name>_ridges, <name>_eaves, <name>_gables (, <name>_ribs). Returns the ridge z.
    Cost per rectangle: gable 110, hip_gable 250 triangles at detail 0; 700 at detail 1;
    1,500-3,000 at detail 2. fit="outline": about 4 per outline corner."""
    z = b.zone(zone_name)
    z0 = z.top if base_z is None else base_z
    parts, top = _zone_roof(z.polygon, z0, form, pitch, rise, overhang, upturn, curve, detail, fit, None, rib_spacing, ridge_bearing)
    _put_roof(b, name, parts, tile, ridge, eave, gable)
    return top


def add_skirt_eave(b, zone_name, level=1, z=None, depth=1.2, rise=None, upturn=0.4, curve=1.3, inward=0.0,
                   facing=None, detail=0, tile=_TILE, ridge=_RIDGE, eave=_TIMBER, name="eave"):
    """Tiled pent eave (yaoyan) running round a zone at a floor line: the eave edge stands `depth`
    out from the walls and the tiles climb `rise` (default half the depth) back to the wall.
    It follows any outline: convex corners are hipped and curl up by `upturn`.
    level: storey number whose TOP carries the eave (1 = above the ground floor), a list of storey
    numbers, or "all" for every floor line below the top; `z` gives an explicit height instead.
    facing: None = all round; "front", a compass name or a list = only on those walls (a pent roof
    over a shop front, with upturned ends).
    inward > 0 lets the slope carry on that far over the wall top (the tiled rim of a terrace).
    Parts: <name>_tiles, <name>_ridges, <name>_eaves. Cost: about 50 triangles per wall per eave
    at detail 0 (190 on a rectangle), 420 at detail 1, 600+ at detail 2 (tile ribs)."""
    zone = b.zone(zone_name)
    st = _levels(zone)
    if z is not None:
        heights = [z]
    else:
        want = range(1, len(st)) if level == "all" else ([level] if isinstance(level, int) else list(level))
        heights = [st[min(max(int(k), 1), len(st)) - 1].z1 for k in want]
        if not heights:
            heights = [zone.base + 0.6 * zone.height]
        if len(st) == 1 and level != "all":
            heights = [zone.base + 0.6 * zone.height]
    depth = min(depth, max(0.3 * oriented_box(zone.polygon)[2], 0.3))
    r = rise if rise else 0.5 * depth
    mask = _edge_mask(zone, zone.polygon, facing)
    for h in sorted(set(round(float(v), 3) for v in heights)):
        rr = r if inward > 0 or z is not None else min(r, max(zone.top - h - 0.2, 0.15))
        parts = _skirt_parts(zone.polygon, depth, rr, min(upturn, 0.5 * depth), curve, detail, mask=mask, inward=inward,
                             rib_spacing=0.6 if detail >= 2 else 0.0)
        _put_roof(b, name, {k: translate(m, 0, 0, h) for k, m in parts.items()}, tile, ridge, eave)
    return heights


def add_double_eave_roof(b, zone_name, skirt_z=None, skirt_depth=2.0, skirt_rise=None, form="hip_gable", pitch=0.3,
                         rise=None, overhang=1.2, upturn=0.6, curve=1.4, detail=0, fit="auto", rib_spacing=None,
                         tile=_TILE, ridge=_RIDGE, eave=_TIMBER, gable=_CREAM, name="roof"):
    """Double-eaved roof (chongyan): a skirt roof round the walls of a zone at `skirt_z` (default:
    the floor line nearest 60 % of the zone height) and a main roof of `form` on the zone top.
    The zone is the upper, set-back core of the hall; the skirt reaches `skirt_depth` out from it
    over the gallery below and climbs `skirt_rise` (default half the depth).
    Parts: <name>_tiles, <name>_ridges, <name>_eaves, <name>_gables (, <name>_ribs). Returns the ridge z.
    Cost: about 450 triangles at detail 0, 1,100 at detail 1, 3,000-6,000 at detail 2."""
    zone = b.zone(zone_name)
    if skirt_z is None:
        st = _levels(zone)
        target = zone.base + 0.6 * zone.height
        skirt_z = min((s.z1 for s in st[:-1]), key=lambda v: abs(v - target)) if len(st) > 1 else target
    sr = skirt_rise if skirt_rise else 0.5 * skirt_depth
    sr = min(sr, max(zone.top - skirt_z - 0.3, 0.2))
    ribs = (0.6 if detail >= 2 else 0.0) if rib_spacing is None else rib_spacing
    skirt = _skirt_parts(zone.polygon, skirt_depth, sr, min(upturn, 0.5 * skirt_depth), 1.3, detail, rib_spacing=ribs)
    _put_roof(b, name, {k: translate(m, 0, 0, skirt_z) for k, m in skirt.items()}, tile, ridge, eave)
    parts, top = _zone_roof(zone.polygon, zone.top, form, pitch, rise, overhang, upturn, curve, detail, fit, None, rib_spacing)
    _put_roof(b, name, parts, tile, ridge, eave, gable)
    return top


def add_pavilion_roof(b, zone_name, pitch=0.5, rise=None, overhang=0.8, upturn=0.4, curve=1.4, plan="auto",
                      top_scale=0.0, sides=None, detail=0, finial=None, finial_style="baoding", base_z=None, tile=_TILE,
                      ridge=_RIDGE, eave=_TIMBER, gold=_GOLD, name="roof"):
    """Single-apex roof on a zone: pyramidal (cuanjian, with upturned corners) over a square or
    polygonal plan, conical over a round one, or a plain bell-cast pyramid (upturn=0) for a tower.
    plan: "auto" (the outline itself if it is convex with few corners, a cone if it is round,
    else its main rectangle: the bounding rectangle, or on an L / U plan the largest rectangle
    inside it), "polygon", "round", "box". The apex rises `rise`, or `pitch` x
    the shorter eave span. `top_scale` > 0 stops the slope at that fraction of the plan: the lower
    tiers of a tiered roof (stack them with base_z on the drums above). `finial`: height of the
    gilded apex ornament (None = automatic on a closed apex, 0 = none), `finial_style` "baoding" |
    "ball" | "cross".
    Parts: <name>_tiles, <name>_ridges, <name>_eaves, <name>_finial. Returns the apex z (with finial).
    Cost: square 190 triangles at detail 0 (+240 finial), 500 at detail 2; cone 100-150 at detail 0,
    about 900 with ribs at detail 2."""
    zone = b.zone(zone_name)
    z0 = zone.top if base_z is None else base_z
    poly = zone.polygon
    simple = _ccw_points(poly, 0.5)
    hull = poly.convex_hull
    (cx, cy), L, W, ang = _main_rect(poly)
    if plan == "auto":
        roundness = 4 * math.pi * poly.area / max(poly.length ** 2, 1e-6)
        if len(simple) > 8 and roundness > 0.85:
            plan = "round"
        elif len(simple) <= 8 and poly.area > 0.9 * hull.area:
            plan = "polygon"
        else:
            plan = "box"
    oh = min(overhang, 0.3 * W)
    span = W + 2 * oh
    h = rise if rise else pitch * span
    if plan == "round":
        c = poly.centroid
        cx, cy = c.x, c.y
        r = math.sqrt(poly.area / math.pi) + oh
        n = int(sides) if sides else {0: 16, 1: 24}.get(int(detail), 36)
        parts = _cone_parts(r, r * top_scale, h, curve, n, n if detail >= 2 else 0, 0.2, 3 + 2 * min(int(detail), 2))
        parts = {k: translate(m, cx, cy, z0) for k, m in parts.items()}
    else:
        if plan == "polygon":
            pts = _ccw_points(hull.buffer(oh, join_style=2), 0.3)
            c = hull.centroid
            cx, cy = c.x, c.y
        else:
            pts = np.asarray(_rect_points((cx, cy), L + 2 * oh, W + 2 * oh, ang))
        parts = _pavilion_parts(pts, h, min(upturn, 0.1 * span), curve, detail, min(0.25, 0.03 * span + 0.1), top_scale=top_scale)
        parts = {k: translate(m, 0, 0, z0) for k, m in parts.items()}
    _put_roof(b, name, parts, tile, ridge, eave)
    top = z0 + h
    fh = (0.12 * h + 0.6 if top_scale == 0 else 0.0) if finial is None else finial
    if fh > 0:
        _put(b, f"{name}_finial", translate(_finial(fh, None, finial_style, 8 if detail == 0 else 12), cx, cy, top - 0.15 * fh), gold, "ornament")
        top += 0.85 * fh
    return top


def add_tiered_pavilion(b, zone_name, tiers=None, shrink=1.2, overhang=1.2, plan="box", top_form="pyramid",
                        on_roof=False, size=0.6, storey_height=3.6, roof_pitch=0.4, upturn=0.6, bay=3.2, detail=0,
                        wall=_CREAM, post=_RED, window=_LIT, tile=_TILE, ridge=_RIDGE, eave=_TIMBER, gold=_GOLD,
                        name="pavilion"):
    """Multi-storey pavilion / pagoda (louge): `tiers` storeys, each pulled in by `shrink` on every
    side, a skirt eave between storeys and a top roof (`top_form`: "pyramid", or "hip_gable" /
    "hip" / "gable" on a rectangular plan). Every storey has posts at `bay` spacing and lit windows.
    on_roof=False: the pavilion IS the zone: it fills the zone from base to top (tiers default to
    the zone's storeys, 5 at most; do not add a mass). on_roof=True: a smaller pavilion standing on
    the zone's roof, on the largest rectangle that fits, scaled by `size`, with storeys of
    `storey_height` (default 2 tiers).
    plan: "box" (the bounding rectangle; on an L / U plan the largest rectangle inside it), "round" (a 16-sided drum under conical roofs) or
    "polygon" (the zone outline; convex outlines only).
    Parts: <name>_walls, <name>_posts, <name>_windows, <name>_tiles, <name>_ridges, <name>_eaves,
    <name>_finial. Returns the top z.
    Cost: about 450 triangles per tier at detail 0 on a 12 m plan (posts 12 each), 2,000+ at detail 2."""
    zone = b.zone(zone_name)
    poly = zone.polygon
    (cx, cy), L, W, ang = _main_rect(poly)
    if on_roof:
        room = zone.inset(min(1.0, 0.1 * W))
        (cx, cy), w, h = _largest_inscribed_rect(room, ang, max_aspect=1.6)
        L, W = max(w, h) * size, min(w, h) * size
        ang = ang if w >= h else ang + _QUARTER
        n = int(tiers) if tiers else 2
        z0 = zone.top
        heights = [storey_height] * n
    else:
        st = _levels(zone)
        n = int(tiers) if tiers else min(len(st), 5)
        z0 = zone.base
        heights = [s.height for s in st] if n == len(st) else [zone.height / n] * n
    if plan == "round":
        base = Polygon(ring(W / 2, n=16, center=(cx, cy), rotation=math.radians(ang)))
    elif plan == "polygon" and not on_roof and poly.area > 0.9 * poly.convex_hull.area:
        base = Polygon(_ccw_points(poly, 0.4))
    else:
        plan = "box" if plan != "round" else plan
        base = Polygon(_rect_points((cx, cy), L, W, ang))
    shrink = min(shrink, 0.35 * W / max(n, 1))
    oh = min(overhang, 0.25 * W)
    walls, posts, wins = [], [], []
    zz = z0
    for j in range(n):
        pj = base.buffer(-j * shrink, join_style=2) if j else base
        if pj.is_empty or pj.geom_type != "Polygon":
            break
        h = heights[j]
        tier = Zone(f"{name}_{j}", pj, zz, zz + h)
        walls.append(extrude(pj, h, zz))
        for e in tier.edges(min_length=0.8, simplify=0):
            us = _bay_us(e.length, bay)
            for u in us[:-1]:
                posts.append(place_on_wall(box(0.28, 0.28, h, (0, -0.05, h / 2)), e, u, zz))
            for u0, u1 in zip(us[:-1], us[1:]):
                if u1 - u0 > 1.0 and h > 1.8:
                    wins.append(wall_panel(e, u0 + 0.35, u1 - 0.35, zz + min(0.9, 0.3 * h), zz + h - 0.6, 0.05))
            posts.append(wall_slab(e, 0, e.length, zz + h - 0.35, zz + h, 0.12))
        zz += h
        nxt = base.buffer(-(j + 1) * shrink, join_style=2)
        if j < n - 1 and not nxt.is_empty and nxt.geom_type == "Polygon":
            parts = _skirt_parts(nxt, shrink + oh, 0.5 * (shrink + oh), 0.0 if plan == "round" else min(upturn, 0.5 * oh + 0.2),
                                 1.3, detail, rib_spacing=0.6 if detail >= 2 else 0.0)
            _put_roof(b, name, {k: translate(m, 0, 0, zz) for k, m in parts.items()}, tile, ridge, eave)
        else:
            (tx, ty), tl, tw, ta = oriented_box(pj)
            span = tw + 2 * oh
            rh = roof_pitch * span
            if plan == "round":
                r = tw / 2 + oh
                parts = _cone_parts(r, 0.0, rh, 1.4, 16 if detail < 2 else 24, 24 if detail >= 2 else 0, 0.2, 3 + 2 * min(int(detail), 2))
                parts = {k: translate(m, tx, ty, zz) for k, m in parts.items()}
            elif top_form == "pyramid" or plan == "polygon":
                pts = _ccw_points(pj.buffer(oh, join_style=2), 0.3)
                parts = {k: translate(m, 0, 0, zz) for k, m in _pavilion_parts(pts, rh, min(upturn, 0.1 * span), 1.5, detail).items()}
            else:
                rh = 0.75 * rh
                parts = {k: _place(m, tx, ty, zz, ta) for k, m in
                         _rect_roof_parts(tl, tw, rh, top_form, oh, min(upturn, 0.12 * span), 1.4, detail).items()}
            _put_roof(b, name, parts, tile, ridge, eave, wall)
            zz += rh
            if top_form == "pyramid" or plan != "box":
                fh = 0.1 * rh + 0.8
                _put(b, f"{name}_finial", translate(_finial(fh, sections=8), tx, ty, zz - 0.15 * fh), gold, "ornament")
                zz += 0.85 * fh
            break
    _put(b, f"{name}_walls", walls, wall, "wall")
    _put(b, f"{name}_posts", posts, post, "column")
    _put(b, f"{name}_windows", wins, window, "window")
    return zz
