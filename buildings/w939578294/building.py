"""Hongyadong (洪崖洞): stilted cliff complex on the Jialing River, Chongqing.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
The roof kit and the timber gallery kit below are written to be lifted into the shared
skill library unchanged (they depend only on the SDK).
"""
from cityagent.sdk import *
from cityagent.skills.hongya_frontage import UPPER_STATIONS, bearing_height, street_height as street_z, upper_street
import math
import numpy as np

# ============================================================================
# Chinese roof kit (self-contained: only cityagent.sdk + math + numpy)
#
# Every shape_* function returns a dict {material_key: mesh} in a local frame so that the
# caller can colour tiles, ridges, gables and eave boards separately and merge many roofs
# into a few parts. Keys used: "tiles", "ribs", "ridges", "gables", "eaves".
# ============================================================================

def raw_mesh(vertices, faces):
    """Mesh from explicit vertices and triangles (the SDK has no primitive for this)."""
    return trimesh.Trimesh(vertices=np.asarray(vertices, dtype=float), faces=np.asarray(faces), process=False)


def grid_mesh(rows):
    """Quad-grid surface through rows of 3D points (all rows the same length).
    Face normal = (direction along a row) x (direction to the next row)."""
    rows = np.asarray(rows, dtype=float)
    nr, nc = rows.shape[:2]
    faces = []
    for r in range(nr - 1):
        for c in range(nc - 1):
            a = r * nc + c
            faces += [(a, a + 1, a + nc + 1), (a, a + nc + 1, a + nc)]
    return raw_mesh(vertices=rows.reshape(-1, 3), faces=np.asarray(faces))


def eave_fractions(half_length, reach, n_mid=4, n_corner=3):
    """Sample positions in [-1, 1] along an eave: evenly spaced in the straight middle,
    denser inside `reach` metres of each end, where the eave curls up."""
    r = min(reach / max(half_length, 1e-6), 0.95)
    right = [1 - r * k / n_corner for k in range(n_corner, -1, -1)]          # 1-r .. 1
    mid = [-(1 - r) + 2 * (1 - r) * k / n_mid for k in range(1, n_mid)]
    return [-x for x in reversed(right)] + mid + right


def polyline_bars(points, size, lift=0.0):
    """Square bars of side `size` along a 3D polyline (roof ridges), raised by `lift`."""
    pts = [np.asarray(p, float) + (0, 0, lift) for p in points]
    return [beam(a, b, size) for a, b in zip(pts[:-1], pts[1:]) if np.linalg.norm(b - a) > 1e-3]


def shape_chinese_roof(length, width, ridge_height, gable_inset=None, upturn=0.8, upturn_reach=None,
                       curve=1.4, flare=0.0, eave_thickness=0.3, overhang=1.2, ridge_size=0.35,
                       gable_recess=0.5, rib_spacing=0.0, rib_width=0.22, n_up=5, n_mid=4, n_corner=3):
    """Chinese tiled roof over a rectangle with upturned eaves.

    Local frame: centred on the origin, ridge along x, eave line at z=0 (corners rise by
    `upturn`), ridge at z=ridge_height. `length` x `width` is the eave rectangle, i.e. the
    wall rectangle plus `overhang` on every side.

    gable_inset  plan distance from the end eave to the gable wall:
                 0           -> two-slope gable roof (xuanshan)
                 width / 2   -> full hip roof (wudian)
                 in between  -> hip-and-gable roof (xieshan); default width / 4
    upturn       how far the eave corners rise above the eave line (m)
    upturn_reach distance from a corner over which the eave curls up (m)
    curve        slope profile exponent: 1 straight, 1.3-1.6 the concave Chinese sag
    flare        extra outward plan projection of the corners (m)
    rib_spacing  > 0 adds raised tile-rib strips every `rib_spacing` metres ("ribs")
    Returns {"tiles", "ridges", "gables", "eaves"[, "ribs"]}.
    """
    if width > length + 1e-9:   # keep the ridge along the longer side
        out = shape_chinese_roof(width, length, ridge_height, gable_inset, upturn, upturn_reach, curve, flare,
                                 eave_thickness, overhang, ridge_size, gable_recess, rib_spacing, rib_width,
                                 n_up, n_mid, n_corner)
        return {k: rotate_z(m, 90) for k, m in out.items()}
    hl, hw = length / 2.0, width / 2.0
    d = hw / 2.0 if gable_inset is None else min(max(gable_inset, 0.0), hw)
    reach = upturn_reach if upturn_reach else min(0.7 * hw, 0.45 * hl)
    H = ridge_height

    def P(x, y, s, cd, dz=0.0):
        """Roof surface point. s: plan distance in from the eave, cd: distance to the corner along it."""
        c = max(0.0, 1 - cd / reach) ** 2 * max(0.0, 1 - s / reach)
        sx, sy = (1 if x >= 0 else -1), (1 if y >= 0 else -1)
        return (x + sx * flare * c, y + sy * flare * c, H * (s / hw) ** curve + upturn * c + dz)

    td = d / hw
    ts = sorted(set([round(k / n_up, 6) for k in range(n_up + 1)] + [round(td, 6)]))
    gx = eave_fractions(hl, reach, n_mid, n_corner)
    gy = eave_fractions(hw, reach, max(2, n_mid // 2), n_corner)

    def half_x(s):
        return hl - s if s <= d + 1e-9 else hl - d

    # --- tile surfaces -------------------------------------------------------
    front = [[P(g * half_x(t * hw), -(hw - t * hw), t * hw, hl - abs(g * half_x(t * hw))) for g in gx] for t in ts]
    tiles = [grid_mesh(front)]
    tiles.append(rotate_z(tiles[0], 180))
    end_rows = [[P(hl - t * hw, g * (hw - t * hw), t * hw, hw - abs(g * (hw - t * hw))) for g in gy]
                for t in ts if t <= td + 1e-9]
    gables = []
    if len(end_rows) > 1:
        end = grid_mesh(end_rows)
        tiles += [end, rotate_z(end, 180)]
    if td < 1 - 1e-6:
        xg = hl - d - (gable_recess if d > 1e-6 else 0.0)
        g_rows = []
        for t in ts:
            if t >= td - 1e-9:
                s = t * hw
                z = P(hl - d, -(hw - s), s, d)[2]
                g_rows.append([(xg, -(hw - s), z), (xg, hw - s, z)])
        gable = grid_mesh(g_rows)
        gables = [gable, rotate_z(gable, 180)]
        if d > 1e-6:   # ledge between the top of the end slope and the recessed gable
            zb = g_rows[0][0][2]
            ledge = grid_mesh([[(hl - d, -(hw - d), zb), (hl - d, hw - d, zb)], [(xg, -(hw - d), zb), (xg, hw - d, zb)]])
            tiles += [ledge, rotate_z(ledge, 180)]

    # --- eave board and soffit ------------------------------------------------
    f_eave = [P(g * hl, -hw, 0, hl - abs(g * hl)) for g in gx]
    e_eave = [P(hl, g * hw, 0, hw - abs(g * hw)) for g in gy]
    loop = f_eave[:-1] + e_eave[:-1] + [(-x, -y, z) for x, y, z in f_eave[:-1]] + [(-x, -y, z) for x, y, z in e_eave[:-1]]
    ix, iy = max(hl - overhang, 0.05), max(hw - overhang, 0.05)
    eaves = [eave_band(loop, eave_thickness, ix, iy),
             grid_mesh([[(-ix, iy, -eave_thickness), (ix, iy, -eave_thickness)], [(-ix, -iy, -eave_thickness), (ix, -iy, -eave_thickness)]])]

    # --- ridges ---------------------------------------------------------------
    rs = ridge_size
    ridges = []
    rl = hl - d
    if rl > rs:
        ridges.append(box(2 * rl, rs, rs * 1.4, (0, 0, H + rs * 0.5)))
        for sx in (1, -1):   # upswept ridge ends
            ridges += polyline_bars([(sx * (rl - rs), 0, H + rs * 0.9), (sx * (rl + rs * 0.6), 0, H + rs * 1.8),
                                     (sx * (rl + rs * 1.1), 0, H + rs * 3.0)], rs * 0.8)
        ridges.append(box(rs * 1.2, rs * 1.2, rs * 1.6, (0, 0, H + rs * 1.8)))   # centre ornament
    else:
        ridges.append(cone(rs * 1.6, rs * 4, 8, (0, 0, H)))
    for sx in (1, -1):
        for sy in (1, -1):
            if td < 1 - 1e-6 and d > 1e-6:      # descending ridge along the gable edge
                ridges += polyline_bars([(sx * P(hl - d, 0, t * hw, d)[0], sy * (hw - t * hw), P(hl - d, 0, t * hw, d)[2])
                                         for t in ts if t >= td - 1e-9], rs * 0.8, rs * 0.3)
            if d > 1e-6:                        # hip ridge down to the upturned corner
                ss = sorted(set([round(t * hw, 5) for t in ts if t <= td + 1e-9] +
                                [round(reach * k / 4, 5) for k in range(1, 4) if reach * k / 4 < d]))
                hip = [P(hl - s, hw - s, s, s) for s in ss]
                tip = np.asarray(hip[0]) + (0.45, 0.45, 0.35 + 0.25 * upturn)   # the horn past the corner
                ridges += polyline_bars([(sx * x, sy * y, z) for x, y, z in [tuple(tip)] + hip], rs * 0.8, rs * 0.3)

    out = {"tiles": merge(tiles), "ridges": merge(ridges), "eaves": merge(eaves)}
    if gables:
        out["gables"] = merge(gables)

    # --- tile ribs: raised strips running down the slopes --------------------
    if rib_spacing > 0:
        ribs = []
        w, dz = rib_width / 2, 0.07
        nx = int(hl // rib_spacing)
        for k in range(-nx, nx + 1):
            x = k * rib_spacing
            t_top = 1.0 if abs(x) <= hl - d else (hl - abs(x)) / hw
            if t_top * hw < 0.4:
                continue
            tt = [t for t in ts if t < t_top - 1e-6] + [t_top]
            rows = [[P(x - w, -(hw - t * hw), t * hw, hl - abs(x), dz), P(x + w, -(hw - t * hw), t * hw, hl - abs(x), dz)] for t in tt]
            m = grid_mesh(rows)
            ribs += [m, rotate_z(m, 180)]
        ny = int((hw - 0.3) // rib_spacing) if d > 1e-6 else -1
        for k in range(-ny, ny + 1):
            y = k * rib_spacing
            s_top = min(d, hw - abs(y))
            if s_top < 0.4:
                continue
            tt = [t for t in ts if t * hw < s_top - 1e-6] + [s_top / hw]
            rows = [[P(hl - t * hw, y - w, t * hw, hw - abs(y), dz), P(hl - t * hw, y + w, t * hw, hw - abs(y), dz)] for t in tt]
            m = grid_mesh(rows)
            ribs += [m, rotate_z(m, 180)]
        if ribs:
            out["ribs"] = merge(ribs)
    return out


def shape_skirt_roof(length, width, depth, rise, upturn=0.8, upturn_reach=None, curve=1.3, flare=0.0,
                     eave_thickness=0.3, ridge_size=0.3, rib_spacing=0.0, rib_width=0.22, n_up=3, n_mid=4, n_corner=3):
    """Lower eave of a double-eaved roof (chongyan), or the skirt between two storeys of a tower:
    a ring of tiled slope round a rectangular core, hipped at the four corners.

    Local frame: centred on the origin, eave rectangle `length` (x) by `width` (y) at z=0. The
    slope climbs `rise` over a plan distance `depth` and stops against the core wall, which is
    (length - 2*depth) by (width - 2*depth). Corners curl up by `upturn`.
    Returns {"tiles", "ridges", "eaves"[, "ribs"]}."""
    hl, hw = length / 2.0, width / 2.0
    reach = upturn_reach if upturn_reach else min(0.7 * hw, 0.7 * hl, 2.2 * depth)

    def P(x, y, s, cd, dz=0.0):
        c = max(0.0, 1 - cd / reach) ** 2 * max(0.0, 1 - s / reach)
        sx, sy = (1 if x >= 0 else -1), (1 if y >= 0 else -1)
        return (x + sx * flare * c, y + sy * flare * c, rise * (s / depth) ** curve + upturn * c + dz)

    ts = [k / n_up for k in range(n_up + 1)]
    tiles, ribs, loop = [], [], []
    for half, other, turn in ((hl, hw, 0), (hw, hl, 90)):      # long sides, then the ends
        gs = eave_fractions(half, reach, n_mid if turn == 0 else max(2, n_mid // 2), n_corner)
        rows = [[P(g * (half - t * depth), -(other - t * depth), t * depth, half - abs(g * (half - t * depth))) for g in gs] for t in ts]
        side = grid_mesh(rows)
        tiles += [rotate_z(side, turn), rotate_z(side, turn + 180)]
        loop.append([rotate_z_point(p, turn) for p in rows[0]])
        if rib_spacing > 0:
            w = rib_width / 2
            for k in range(-int(half // rib_spacing), int(half // rib_spacing) + 1):
                x = k * rib_spacing
                s_top = min(depth, half - abs(x))
                if s_top < 0.4:
                    continue
                tt = [t for t in ts if t * depth < s_top - 1e-6] + [s_top / depth]
                m = grid_mesh([[P(x - w, -(other - t * depth), t * depth, half - abs(x), 0.07),
                                P(x + w, -(other - t * depth), t * depth, half - abs(x), 0.07)] for t in tt])
                ribs += [rotate_z(m, turn), rotate_z(m, turn + 180)]
    front, end = loop
    ring = front[:-1] + end[:-1] + [(-x, -y, z) for x, y, z in front[:-1]] + [(-x, -y, z) for x, y, z in end[:-1]]
    eaves = [eave_band(ring, eave_thickness, hl - depth, hw - depth)]
    rs = ridge_size
    ridges = [box(length - 2 * depth + rs, rs, rs, (0, sy * (hw - depth), rise + rs / 2)) for sy in (1, -1)]
    ridges += [box(rs, width - 2 * depth + rs, rs, (sx * (hl - depth), 0, rise + rs / 2)) for sx in (1, -1)]
    ss = sorted(set([round(t * depth, 5) for t in ts] + [round(reach * k / 4, 5) for k in range(1, 4) if reach * k / 4 < depth]))
    hip = [P(hl - s, hw - s, s, s) for s in ss]
    tip = (hip[0][0] + 0.45, hip[0][1] + 0.45, hip[0][2] + 0.35 + 0.25 * upturn)
    for sx in (1, -1):
        for sy in (1, -1):
            ridges += polyline_bars([(sx * x, sy * y, z) for x, y, z in [tip] + hip], rs * 0.8, rs * 0.3)
    out = {"tiles": merge(tiles), "ridges": merge(ridges), "eaves": merge(eaves)}
    if ribs:
        out["ribs"] = merge(ribs)
    return out


def rotate_z_point(p, degrees):
    """Rotate one (x, y, z) point about the z axis."""
    a = math.radians(degrees)
    return (p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a), p[2])


def eave_band(ring, thickness, inner_x, inner_y):
    """Eave board and soffit for a closed eave line: a vertical board `thickness` deep hanging
    from the ring of eave points, and a soffit running in to the rectangle +-inner_x, +-inner_y."""
    loop = np.asarray(list(ring) + [ring[0]], float)
    low = loop - (0, 0, thickness)
    inner = np.column_stack([np.clip(low[:, 0], -inner_x, inner_x), np.clip(low[:, 1], -inner_y, inner_y),
                             np.full(len(low), -thickness)])
    n = len(loop)
    f = []
    for i in range(n - 1):
        f += [(n + i, n + i + 1, i + 1), (n + i, i + 1, i), (n + i, 2 * n + i, 2 * n + i + 1), (n + i, 2 * n + i + 1, n + i + 1)]
    return raw_mesh(np.vstack([loop, low, inner]), f)


def shape_pavilion_roof(points, height, upturn=0.6, upturn_reach=None, curve=1.5, eave_thickness=0.25,
                        ridge_size=0.25, finial=1.0, n_up=4, n_mid=2, n_corner=2):
    """Pyramidal (cuanjian) pavilion roof over a convex polygon: every side sweeps up to one
    apex above the centroid, slopes sag by `curve`, corners curl up by `upturn`.
    `points` is the eave outline (xy, any winding); eave at z=0, apex at z=height.
    `finial` is the height of the ball-and-spike on the apex (0 for none).
    Returns {"tiles", "ridges", "eaves"}."""
    poly = Polygon(points)
    pts = np.asarray(poly.exterior.coords)[:-1, :2]
    if not poly.exterior.is_ccw:
        pts = pts[::-1]
    c = np.asarray(poly.centroid.coords[0])
    ts = [k / n_up for k in range(n_up + 1)]
    tiles, eave_loop, ridges = [], [], []
    for i in range(len(pts)):
        a, b_ = pts[i], pts[(i + 1) % len(pts)]
        L = float(np.linalg.norm(b_ - a))
        reach = upturn_reach if upturn_reach else 0.35 * L
        gs = [(g + 1) / 2 for g in eave_fractions(L / 2, reach, n_mid, n_corner)]
        rows = []
        for t in ts:
            row = []
            for g in gs:
                p = (a + (b_ - a) * g) * (1 - t) + c * t
                cd = min(g, 1 - g) * L
                lift = max(0.0, 1 - cd / reach) ** 2 * max(0.0, 1 - t / 0.5)
                row.append((p[0], p[1], height * t ** curve + upturn * lift))
            rows.append(row)
        tiles.append(grid_mesh(rows))
        eave_loop += rows[0][:-1]
        hip = [r[0] for r in rows]
        out_dir = (a - c) / max(np.linalg.norm(a - c), 1e-6)
        tip = (hip[0][0] + out_dir[0] * 0.5, hip[0][1] + out_dir[1] * 0.5, hip[0][2] + 0.3 + 0.25 * upturn)
        ridges += polyline_bars([tip] + hip, ridge_size, ridge_size * 0.3)
    loop = np.asarray(eave_loop + [eave_loop[0]], float)
    low = loop - (0, 0, eave_thickness)
    n = len(loop)
    f = []
    for i in range(n - 1):
        f += [(n + i, n + i + 1, i + 1), (n + i, i + 1, i)]
    eaves = [raw_mesh(vertices=np.vstack([loop, low]), faces=np.asarray(f)),
             extrude(Polygon(pts).buffer(-0.05), 0.05, -eave_thickness)]
    if finial > 0:
        ridges += [cylinder(finial * 0.22, finial * 0.35, 8, (c[0], c[1], height - 0.05)),
                   sphere(finial * 0.3, (c[0], c[1], height + finial * 0.5), 1),
                   cone(finial * 0.12, finial * 0.6, 6, (c[0], c[1], height + finial * 0.7))]
    return {"tiles": merge(tiles), "ridges": merge(ridges), "eaves": merge(eaves)}


def shape_wall_eave(length, depth, rise, upturn=0.4, upturn_reach=None, curve=1.3, thickness=0.2,
                    hip_ends=True, ridge_size=0.2, n_mid=3, n_corner=2):
    """Lean-to tiled eave (yaoyan / pent roof) running along a wall, with upturned ends.

    place_on_wall frame: x along the wall (centred on 0), wall plane y=0, outside is -y.
    The eave edge is at y=-depth, z=0; the tiles meet the wall at z=rise.
    hip_ends: the eave runs `depth` past each wall end and returns to the corner, as if it
    wrapped round the building. Returns {"tiles", "ridges", "eaves"}."""
    ext = depth if hip_ends else 0.0
    h0 = length / 2 + ext
    reach = upturn_reach if upturn_reach else min(2.5 * depth, 0.45 * h0)
    ts = [0.0, 0.5, 1.0]
    gs = eave_fractions(h0, reach, n_mid, n_corner)

    def P(x, t):
        cd = h0 - abs(x)
        c = max(0.0, 1 - cd / reach) ** 2 * (1 - t)
        return (x, -depth * (1 - t), rise * t ** curve + upturn * c)

    rows = [[P(g * (length / 2 + ext * (1 - t)), t) for g in gs] for t in ts]
    tiles = [grid_mesh(rows)]
    eave = np.asarray(rows[0])
    low = eave - (0, 0, thickness)
    n = len(eave)
    f = []
    for i in range(n - 1):
        f += [(n + i, n + i + 1, i + 1), (n + i, i + 1, i)]
    back = np.column_stack([np.clip(low[:, 0], -length / 2, length / 2), np.zeros(n), np.full(n, -thickness)])
    for i in range(n - 1):
        f += [(n + i, 2 * n + i, 2 * n + i + 1), (n + i, 2 * n + i + 1, n + i + 1)]
    eaves = [raw_mesh(vertices=np.vstack([eave, low, back]), faces=np.asarray(f))]
    ridges = [box(length, ridge_size, ridge_size, (0, -ridge_size / 2, rise + ridge_size / 2))]
    if hip_ends:
        for sx in (1, -1):
            corner, top = rows[0][-1 if sx > 0 else 0], rows[-1][-1 if sx > 0 else 0]
            side = (sx * h0, 0.0, 0.0)
            tiles.append(raw_mesh(vertices=[corner, side, top], faces=[[0, 1, 2]] if sx > 0 else [[0, 2, 1]]))
            tip = (corner[0] + sx * 0.35, corner[1] - 0.35, corner[2] + 0.25 + 0.25 * upturn)
            ridges += polyline_bars([tip, corner, rows[1][-1 if sx > 0 else 0], top], ridge_size, ridge_size * 0.3)
    return {"tiles": merge(tiles), "ridges": merge(ridges), "eaves": merge(eaves)}


def place(mesh, x, y, z=0.0, angle=0.0):
    """Rotate a locally modelled mesh by `angle` degrees about z and move its origin to (x, y, z)."""
    return translate(rotate_z(mesh, angle), x, y, z)


def bay_positions(length, bay, margin=0.0):
    """Post positions along a wall of `length`, centred on 0, at about `bay` spacing."""
    n = max(1, int(round((length - 2 * margin) / bay)))
    step = (length - 2 * margin) / n
    return [-length / 2 + margin + k * step for k in range(n + 1)]


def shape_stilts(length, height, depth, bay=3.6, post=0.4, rows=2, tie_levels=1, brace=1.6):
    """Stilt (diaojiao) frame carrying an overhanging building: `rows` lines of tall posts from
    the ground (z=0) to `height`, between y=-depth (outer row) and the wall, with horizontal
    ties and diagonal braces from each outer post up to the floor beam.
    Returns {"stilts": mesh}."""
    xs = bay_positions(length, bay, post / 2)
    ms = []
    for r in range(rows):
        y = -depth + post / 2 + r * (depth - post) / max(rows, 1)
        ms += [box(post, post, height, (x, y, height / 2)) for x in xs]
        for k in range(1, tie_levels + 1):
            ms.append(box(length, post * 0.6, post * 0.6, (0, y, height * k / (tie_levels + 1))))
        ms.append(box(length, post * 0.8, post, (0, y, height - post / 2)))
    yf = -depth + post / 2
    for x in xs:
        ms.append(beam((x, yf, height - post - brace), (x, yf + brace, height - post / 2), post * 0.55))   # brace back to the floor
        ms.append(box(post * 0.6, depth, post * 0.6, (x, -depth / 2, height * 0.5)))                      # cross tie to the wall
    return {"stilts": merge(ms)}


class PlanFrame:
    """Plan axes fitted to one wall: u runs along it, v points out of it (towards the view)."""

    def __init__(self, origin, u_dir):
        self.o = np.asarray(origin, float)
        self.u = np.asarray(u_dir, float) / np.linalg.norm(u_dir)
        self.v = np.array([-self.u[1], self.u[0]])
        self.angle = math.degrees(math.atan2(self.u[1], self.u[0]))

    def xy(self, u, v):
        return self.o + self.u * u + self.v * v

    def rect(self, u0, u1, v0, v1):
        return Polygon([self.xy(u0, v0), self.xy(u1, v0), self.xy(u1, v1), self.xy(u0, v1)])

    def extent(self, poly):
        """(u0, u1, v0, v1) bounds of a polygon in this frame."""
        p = np.asarray(poly.exterior.coords)[:, :2] - self.o
        us, vs = p @ self.u, p @ self.v
        return float(us.min()), float(us.max()), float(vs.min()), float(vs.max())

    def put(self, mesh, u, v, z=0.0, turn=0.0):
        """Place a locally modelled mesh (x along u) at (u, v, z)."""
        x, y = self.xy(u, v)
        return place(mesh, x, y, z, self.angle + turn)


def face_frame(b, zone_name="main", toward=("N", "NW", "NE")):
    """PlanFrame on the longest wall of a zone that faces one of the compass directions in
    `toward` (for Hongyadong: the river). +v points out of that wall."""
    zone = b.zone(zone_name)
    e = max((e for e in zone.edges(min_length=5.0) if e.facing in toward), key=lambda e: e.length)
    centre = oriented_box(zone.polygon)[0]
    return PlanFrame(centre, -e.direction)


def add_double_door(b, name, edge, u, width, height, color, z=0.0, proud=0.1, swing=1.4):
    """Two door leaves on a wall centred at `u`, each hinged on its outer edge
    (revolute joints about the vertical, limits in radians)."""
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u + min(0, sgn * width / 2), u + max(0, sgn * width / 2), z, z + height, proud, inset=0.0)
        b.add(f"{name}_{side}", leaf, color, "door")
        hinge = edge.point(u + sgn * width / 2, z, proud / 2)
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", hinge, (0, 0, 1),
                0.0 if sgn > 0 else -swing, swing if sgn > 0 else 0.0)


MATERIALS = {
    "terrace_walls": ("#625244", "wall"),
    "tower_walls": ("#51443c", "wall"),
    "base_stone": ("#817e77", "wall"),
    "street_portal": ("#777d7c", "wall"),
    "arch_stones": ("#a19f92", "structure"),
    "portal_reveals": ("#504e49", "wall"),
    "terrace_paving": ("#989086", "floor"),
    "stone_coping": ("#a5a092", "structure"),
    "roof_tiles": ("#5e5c58", "roof"),
    "roof_ribs": ("#686861", "roof"),
    "roof_ridges": ("#727268", "roof"),
    "roof_eaves": ("#443b33", "roof"),
    "roof_gables": ("#c9c5b4", "wall"),
    "eave_lights": ("#b99153", "equipment"),
    "gallery_posts": ("#4d3831", "column"),
    "gallery_rails": ("#574036", "balcony"),
    "gallery_slabs": ("#655748", "floor"),
    "timber_frames": ("#523c35", "structure"),
    "window_lattice": ("#675245", "structure"),
    "lime_plaster": ("#d5cfc0", "wall"),
    "spandrel_panels": ("#d2cbb9", "ornament"),
    "roundel_rims": ("#6b4e3b", "ornament"),
    "roundel_centres": ("#977b55", "ornament"),
    "lit_windows": ("#66746e", "window"),
    "screen_windows": ("#574f46", "window"),
    "shop_windows": ("#b3c6c5", "window"),
    "shop_amber": ("#baa077", "window"),
    "shop_recess": ("#4d4540", "wall"),
    "shop_transoms": ("#9e8661", "ornament"),
    "shop_awnings": ("#74443c", "roof"),
    "brass_fittings": ("#b89554", "ornament"),
    "column_wash": ("#796143", "structure"),
    "lanterns": ("#a72a27", "ornament"),
    "lantern_tassels": ("#a55233", "ornament"),
    "stilts": ("#554035", "column"),
    "lift_glass": ("#708784", "glass"),
    "lift_mullions": ("#999d95", "structure"),
    "sign_board": ("#502623", "wall"),
    "sign_corner": ("#292e28", "wall"),
    "sign_red": ("#e13325", "sign"),
    "sign_gold": ("#e9b04b", "sign"),
    "marker_bulbs": ("#83ab86", "equipment"),
    "planters": ("#797065", "ornament"),
    "leaf_light": ("#647454", "ornament"),
    "leaf_dark": ("#4f674d", "ornament"),
    "visitors": ("#3e4650", "ornament"),
    "visitors_coats": ("#ae8473", "ornament"),
    "visitors_heads": ("#b4997e", "ornament"),
}


class Assembly:
    """Collect like surfaces locally so a facade has one transform and few render batches."""

    def __init__(self):
        self.groups = {}

    def add(self, key, mesh):
        self.groups.setdefault(key, []).append(mesh)

    def block(self, key, x, y, z, width, depth, height):
        self.add(key, box(width, depth, height, (x, y, z + height / 2)))

    def absorb(self, other, x, y, z=0, turn=0):
        for key, pieces in other.groups.items():
            self.add(key, place(merge(pieces), x, y, z, turn))


def face_panel(x0, x1, z0, z1, y):
    return raw_mesh([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], [(0, 1, 2), (0, 2, 3)])


def rail(out, width, y, z, x=0):
    out.block("gallery_rails", x, y, z + 0.21, width, 0.11, 0.09)
    out.block("gallery_rails", x, y, z + 1.05, width, 0.16, 0.11)
    # Open timber palings; alternate short stiles run only between the two rails.
    xs = np.linspace(x - width / 2 + 0.15, x + width / 2 - 0.15, max(2, round(width / 0.52)))
    for i, t in enumerate(xs):
        w = 0.12 if i % 4 == 0 else 0.068
        out.add("gallery_rails", face_panel(t - w / 2, t + w / 2, z + 0.24, z + 1.10, y + 0.069))


def medallion(out, x, y, z, r, carved=False):
    a = np.arange(13) * 2 * np.pi / 12

    def ring_xz(scale, dy):
        return np.column_stack([x + scale * r * np.cos(a), np.full(len(a), y + dy), z + scale * r * np.sin(a)])

    out.add("roundel_rims", grid_mesh([ring_xz(1.0, 0), ring_xz(0.72, 0.032)]))
    if carved:
        # A pressed bronze disk with four petals sits inside the darker rim of the street oriels.
        rim = ring_xz(0.73, 0.030)[:-1].tolist()
        out.add("roundel_rims", raw_mesh(rim + [(x, y + 0.033, z)], [(i, (i + 1) % 12, 12) for i in range(12)]))
        for t in (0, np.pi / 2, np.pi, 3 * np.pi / 2):
            plane = np.array([[0.08, 0], [0.38, -0.18], [0.64, 0], [0.38, 0.18]]) * r
            dx = plane[:, 0] * np.cos(t) - plane[:, 1] * np.sin(t)
            dz = plane[:, 0] * np.sin(t) + plane[:, 1] * np.cos(t)
            out.add(
                "roundel_centres",
                raw_mesh(np.column_stack([x + dx, np.full(4, y + 0.045), z + dz]), [(0, 1, 2), (0, 2, 3)]),
            )
        return
    out.add(
        "roundel_centres",
        raw_mesh(
            [
                (x - r * 0.29, y + 0.04, z),
                (x, y + 0.05, z + r * 0.26),
                (x + r * 0.29, y + 0.04, z),
                (x, y + 0.05, z - r * 0.26),
            ],
            [(0, 1, 2), (0, 2, 3)],
        ),
    )


def lantern(out, x, y, ceiling, r=0.24):
    """Suspended silk lantern with fluted body, upper and lower collar, cord and tassel."""
    z = ceiling - 1.9 * r
    out.block("brass_fittings", x, y, z + 1.50 * r, 0.038, 0.038, ceiling - z - 1.5 * r)
    profile = [(0.35 * r, -1.35 * r), (0.82 * r, -r), (r, 0), (0.82 * r, r), (0.35 * r, 1.36 * r)]
    out.add("lanterns", revolve(profile, sections=8, base=(x, y, z)))
    for dz in (-1.49 * r, 1.32 * r):
        out.add("brass_fittings", cylinder(0.43 * r, 0.18 * r, 8, (x, y, z + dz)))
    out.block("lantern_tassels", x, y, z - 2.22 * r, 0.06, 0.055, 0.75 * r)


def facade(width, height, floors, kind, side=0):
    """A front seen from the river. Bays behind an open gallery and plastered oriels use different sections."""
    out = Assembly()
    count = max(2, round(width / 3.35))
    pitch = width / count
    storey = height / floors
    open_gallery = kind in ("gallery", "balcony")
    depth = 1.65 if open_gallery else 0.43
    for level in range(floors):
        z = level * storey
        crown = z + storey
        shops = level == 0 and kind in ("street", "gable", "gallery_shop")
        out.block("gallery_slabs", 0, depth * 0.45, z - 0.14, width + 0.14, depth + 0.20, 0.24)
        out.block("timber_frames", 0, 0.11, crown - 0.33, width, 0.25, 0.31)
        if open_gallery:
            rail(out, width, depth - 0.08, z)
            out.block("gallery_posts", 0, depth - 0.08, crown - 0.26, width, 0.18, 0.24)
        for j in range(count):
            x = -width / 2 + pitch * (j + 0.5)
            i = j + level * 3 + side
            if shops:
                y = 0.065
                out.add(
                    "shop_amber" if i % 4 == 1 else "shop_windows",
                    face_panel(x - pitch * 0.43, x + pitch * 0.43, z + 0.20, crown - 1.02, y),
                )
                out.add(
                    "shop_transoms",
                    face_panel(x - pitch * 0.44, x + pitch * 0.44, crown - 0.95, crown - 0.48, y + 0.02),
                )
                for shift in (-0.29, 0.02, 0.30):
                    out.add(
                        "window_lattice",
                        face_panel(
                            x + pitch * shift - 0.035,
                            x + pitch * shift + 0.035,
                            z + 0.20,
                            crown - 1.02,
                            y + 0.04,
                        ),
                    )
                # Shallow merchandise displays behind the shop mullions. Some bays open directly onto the walk.
                if i % 3 != 0:
                    for row in range(2):
                        shelf = z + 1.15 + 0.49 * row
                        out.add(
                            "timber_frames",
                            face_panel(x - pitch * 0.38, x + pitch * 0.38, shelf, shelf + 0.07, y + 0.05),
                        )
                        for item in range(3):
                            xx = x + pitch * (item - 1) * 0.245
                            key = ("shop_amber", "shop_recess", "shop_awnings", "shop_transoms")[
                                (i + row * 3 + item) % 4
                            ]
                            out.add(
                                key,
                                face_panel(
                                    xx - 0.16,
                                    xx + 0.16,
                                    shelf + 0.08,
                                    shelf + 0.29 + 0.10 * ((item + i) % 2),
                                    y + 0.06,
                                ),
                            )
                if i % 3 != 1:
                    out.block("shop_recess", x, 0.45, z + 0.06, pitch * 0.52, 0.63, 0.73)
                    out.add(
                        "brass_fittings",
                        face_panel(x - pitch * 0.22, x + pitch * 0.22, z + 0.67, z + 0.72, 0.78),
                    )
            else:
                band = 0.26 if open_gallery else 0.99
                out.add(
                    "lime_plaster",
                    face_panel(x - pitch * 0.47, x + pitch * 0.47, z + 0.11, crown - 0.34, 0.027),
                )
                wk = pitch * (0.37 if open_gallery else 0.35)
                out.add(
                    "screen_windows" if i % 5 in (0, 3) else "lit_windows",
                    face_panel(x - wk, x + wk, z + band + 0.29, crown - 0.56, 0.061),
                )
                for shift in (-0.52, 0, 0.52):
                    out.add(
                        "window_lattice",
                        face_panel(
                            x + shift * wk - 0.042, x + shift * wk + 0.042, z + band + 0.27, crown - 0.52, 0.106
                        ),
                    )
                out.add("window_lattice", face_panel(x - wk, x + wk, crown - 0.99, crown - 0.89, 0.107))
                if not open_gallery:
                    out.add(
                        "spandrel_panels",
                        face_panel(x - pitch * 0.43, x + pitch * 0.43, z + 0.20, z + band + 0.05, 0.085),
                    )
                    for dz in (0.21, band + 0.04):
                        out.add(
                            "timber_frames",
                            face_panel(
                                x - pitch * 0.47, x + pitch * 0.47, z + dz - 0.057, z + dz + 0.057, 0.112
                            ),
                        )
                    if kind in ("gable", "oriel", "street"):
                        medallion(out, x, 0.124, z + 0.63, 0.39, True)
                if open_gallery and (j + 2 * level + side) % 4 == 0:
                    lantern(out, x, depth - 0.10, crown - 0.22, 0.255)
        for j in range(count + 1):
            x = -width / 2 + pitch * j
            out.block("gallery_posts", x, depth - 0.08, z, 0.20, 0.20, storey)
            if open_gallery:
                a = (x, depth - 0.06, crown - 0.81)
                b = (x, depth - 0.76, crown - 0.30)
                out.add("timber_frames", beam(a, b, 0.13))
            # A narrow fillet in front of selected posts receives the light at its base.
            if (j + side) % 2 == 0:
                out.add("column_wash", face_panel(x - 0.085, x + 0.085, z + 0.16, crown - 0.31, depth + 0.031))
        if shops:
            out.add(
                "shop_awnings",
                grid_mesh(
                    [
                        [(-width / 2, 0.14, crown - 0.37), (width / 2, 0.14, crown - 0.37)],
                        [(-width / 2, 1.75, crown - 0.76), (width / 2, 1.75, crown - 0.76)],
                    ]
                ),
            )
            out.block("shop_awnings", 0, 1.72, crown - 0.92, width, 0.10, 0.16)
    return out


ROOF_KEYS = {
    "tiles": "roof_tiles",
    "ribs": "roof_ribs",
    "eaves": "roof_eaves",
    "ridges": "roof_ridges",
    "gables": "roof_gables",
}


def tiled_roof(out, x, y, z, width, depth, pitch=0.27, hip=False):
    """Muted clay pantiles and a small separately modelled LED lip on the outward timber fascia."""
    w, d = width + 2.0, depth + 2.0
    parts = shape_chinese_roof(
        w,
        d,
        pitch * min(w, d),
        gable_inset=min(w, d) * (0.34 if hip else 0.09),
        upturn=0.58 if hip else 0.36,
        curve=1.23,
        rib_spacing=0.85,
        rib_width=0.09,
        eave_thickness=0.22,
        ridge_size=0.15,
        n_up=3,
        n_mid=3,
        n_corner=2,
    )
    for k, m in parts.items():
        out.add(ROOF_KEYS[k], translate(m, x, y, z))
    if hip or round(x) % 3 == 1:
        ridge = max(w, d) - 2 * min(w, d) * (0.34 if hip else 0.09)
        along, across = (ridge, .11) if w >= d else (.11, ridge)
        out.block("eave_lights", x, y, z + pitch * min(w, d) + .18, along, across, .11)
    # Follow the sampled fascia itself, including its upward sweep at the corners.
    eave = parts["eaves"].vertices
    for axis in (0, 1):
        for sign in (-1, 1):
            bound = sign * ([w, d][axis]) * 0.5
            side = eave[np.abs(eave[:, axis] - bound) < 0.001]
            if len(side) < 2:
                continue
            by = {}
            for pt in side:
                key = round(pt[1 - axis], 3)
                if key not in by or by[key][2] < pt[2]:
                    by[key] = pt.copy()
            path = np.array([by[k] for k in sorted(by)])
            path[:, axis] += sign * 0.032
            path += np.array([x, y, z - 0.045])
            if len(path) > 1:
                out.add("eave_lights", tube(path, 0.13, 4))


def gable_roof(out, x, y, z, w, d):
    """The narrow end facing Jiabin Road has a real trussed gable and a ridge running back into the house."""
    h = w * 0.28
    half = w / 2 + 1.0
    length = d + 2.0

    def profile(t):
        return h * abs(1.0 - abs(t)) ** 1.12 + 0.17 * abs(t) ** 6

    for sign in (-1, 1):

        def sheet(s, offset=0):
            return [(x + sign * t * half, y + s, z + profile(t) + offset) for t in np.linspace(0, 1, 5)]

        out.add("roof_tiles", grid_mesh([sheet(-length / 2), sheet(length / 2)]))
        for s in np.arange(-length / 2 + 0.2, length / 2, 0.49):
            out.add("roof_ribs", grid_mesh([sheet(s - 0.045, 0.035), sheet(s + 0.045, 0.035)]))
        verges = [(x + sign * t * half, y + length / 2, z + profile(t)) for t in np.linspace(0, 1, 5)]
        out.add("roof_ridges", tube(verges, 0.115, 5))
        out.add("eave_lights", tube(np.asarray(verges) + [0, 0.055, 0.083], 0.105, 4))
        out.block("roof_eaves", x + sign * half, y, z - 0.10, 0.18, length, 0.25)
        out.block("eave_lights", x + sign * (half + 0.07), y, z + 0.12, 0.125, length, 0.14)
    out.block("roof_ridges", x, y, z + h, 0.21, length + 0.28, 0.21)
    if round(x) % 3:
        out.block("eave_lights", x, y, z + h + 0.18, 0.12, length + 0.24, 0.10)
    for sign in (-1, 1):
        front = y + sign * (d / 2 + 0.12)
        out.add(
            "roof_gables",
            raw_mesh([(x - w / 2, front, z), (x + w / 2, front, z), (x, front, z + h)], [(0, 1, 2)]),
        )
        out.block("timber_frames", x, front + sign * 0.03, z, w, 0.17, 0.26)
        for t in (-0.58, 0, 0.58):
            out.block("timber_frames", x + w * 0.5 * t, front + sign * 0.05, z, 0.21, 0.18, h * (1 - abs(t)))
        for side in (-1, 1):
            out.add(
                "timber_frames",
                beam((x + side * w / 2, front + sign * 0.06, z), (x, front + sign * 0.06, z + h), 0.19),
            )


def side_wall(width, height, floors, ornate):
    """Close timber-framed returns along the alleys. Continuous uprights carry several floors."""
    s = Assembly()
    bays = max(2, round(width / 3.6))
    pitch = width / bays
    h = height / floors
    s.add("lime_plaster", face_panel(-width / 2, width / 2, 0, height, 0.033))
    for j in range(bays + 1):
        x = -width / 2 + j * pitch
        s.add("timber_frames", face_panel(x - 0.115, x + 0.115, 0, height, 0.15))
    for k in range(floors):
        z = k * h
        for dz, th in ((0.08, 0.21), (1.11, 0.14), (h - 0.22, 0.25)):
            s.add("timber_frames", face_panel(-width / 2, width / 2, z + dz, z + dz + th, 0.13))
        for j in range(bays):
            x = -width / 2 + (j + 0.5) * pitch
            w = pitch * 0.37
            s.add(
                "lit_windows" if (j + k) % 3 == 1 else "screen_windows",
                face_panel(x - w, x + w, z + 1.35, z + h - 0.50, 0.072),
            )
            s.add("window_lattice", face_panel(x - 0.05, x + 0.05, z + 1.3, z + h - 0.47, 0.097))
            if ornate and (j + k) % 2 == 0:
                medallion(s, x, 0.085, z + 0.65, 0.29)
    return s


def house(site, x, y_front, width, depth, base, height, floors, kind, gable=False, side_faces=True, hip=False):
    """A single street house or terrace wing with explicit front, side returns and roof."""
    wall = "tower_walls" if kind == "balcony" else "terrace_walls"
    site.block(wall, x, y_front - depth / 2, base, width, depth, height)
    face = facade(width, height, floors, kind, round(x))
    site.absorb(face, x, y_front, base)
    if side_faces:
        side = side_wall(depth, height, floors, gable)
        site.absorb(side, x + width / 2, y_front - depth / 2, base, -90)
        left = facade(depth, height, floors, "gallery", round(y_front)) if kind == "balcony" else side
        site.absorb(left, x - width / 2, y_front - depth / 2, base, 90)
    if floors >= 3 and (kind == "balcony" or gable or kind == "gallery" and round(x) % 2):
        # Narrow tiled brows shelter projecting galleries on the public side. The centre bay stays recessed.
        level = 2 if floors > 3 else 1
        for sign in (-1, 1):
            brow = width * 0.35
            xx = x + sign * width * 0.307
            lip = y_front + (2.46 if kind in ("balcony", "gallery") else 1.48)
            back = y_front + 0.06
            high = base + height * level / floors + 0.41
            xx_steps = np.array([xx - brow / 2, xx - brow * 0.34, xx + brow * 0.34, xx + brow / 2])
            tip = [0.18, 0, 0, 0.18]
            top = [(q, back, high + 0.14) for q in xx_steps]
            edge = [(q, lip, high - 0.39 + dz) for q, dz in zip(xx_steps, tip)]
            site.add("roof_tiles", grid_mesh([top, edge]))
            site.add("roof_eaves", grid_mesh([edge, [(a, b, c - 0.16) for a, b, c in edge]]))
            site.add("eave_lights", tube(np.asarray(edge) + [0, 0.035, 0.024], 0.085, 4))
    if gable:
        gable_roof(site, x, y_front - depth / 2, base + height, width, depth)
    else:
        tiled_roof(site, x, y_front - depth / 2, base + height, width, depth, 0.245, hip)


def arch(out, x, front, base, span, spring, depth, height, wall="street_portal"):
    """Open barrel vault with radial stone voussoirs. Front and soffit follow the same intrados."""
    r = span / 2
    outer = r + 0.60
    ang = np.linspace(0, np.pi, 19)

    def arc(a, rad, y):
        return (x + rad * np.cos(a), y, base + spring + rad * np.sin(a))

    low = [arc(a, r, front) for a in ang]
    back = [arc(a, r, front - depth) for a in ang]
    out.add("portal_reveals", grid_mesh([low, back]))
    top = [(p[0], front, base + height) for p in low]
    topback = [(p[0], front - depth, base + height) for p in low]
    out.add(wall, grid_mesh([low, top]))
    out.add(wall, grid_mesh([back, topback]))
    out.add(wall, grid_mesh([top, topback]))
    for a, b in zip(ang[:-1], ang[1:]):
        out.add(
            "arch_stones",
            grid_mesh(
                [
                    [arc(a + 0.006, r - 0.035, front + 0.07), arc(b - 0.006, r - 0.035, front + 0.07)],
                    [arc(a + 0.005, outer, front + 0.18), arc(b - 0.005, outer, front + 0.18)],
                ]
            ),
        )
    for sign in (-1, 1):
        out.block(wall, x + sign * (r + 0.68), front - depth / 2, base, 1.36, depth, height)
        for z in np.arange(0, spring - 0.01, 0.72):
            h = min(0.68, spring - z)
            out.block("arch_stones", x + sign * (r + 0.25), front + 0.06, base + z, 0.48, 0.23, h)


def make_letters(spec):
    """Triangulate the supplied sign artwork once; the browser and the standalone exports share it."""
    caps = {}
    for char, rows in spec["sign_glyphs"]["outlines"].items():
        fill = Polygon()
        for row in rows:
            points = [tuple(int(n) * 0.01 for n in p.split(",")) for p in row.split()]
            ring = Polygon(points)
            if ring.is_valid:
                fill = fill.symmetric_difference(ring)
        faces = []
        for poly in getattr(fill, "geoms", [fill]):
            if poly.area < 0.0001:
                continue
            vs, fs = trimesh.creation.triangulate_polygon(poly, engine="earcut")
            faces.append(raw_mesh(np.column_stack([vs[:, 0] - 0.5, np.zeros(len(vs)), vs[:, 1] - 0.38]), fs))
        caps[char] = merge(faces)
    return caps


def legend(out, letters, text, key, x, y, z, size, vertical=False, turn=0):
    """Raised strokes in Chinese reading order when viewed from the street or around the corner."""
    for i, ch in enumerate(text):
        delta = (i - (len(text) - 1) / 2) * size
        glyph = scale(letters[ch], size, size, size)
        # A viewer looking at the north face sees geographic west on their right.
        glyph = rotate_z(glyph, 180)
        glyph = translate(glyph, 0 if vertical else -delta, 0, -delta if vertical else 0)
        out.add(key, place(glyph, x, y, z, turn))


def roof_balcony(out, left, right, y=-14., depth=6.9):
    # Join the front lip to the graded plaza and carry its handrail across each change of slope.
    ends = np.r_[left, UPPER_STATIONS[(UPPER_STATIONS > left) & (UPPER_STATIONS < right)], right]
    for a, b in zip(ends, ends[1:]):
        panel = Assembly()
        panel.block("terrace_paving", (a+b)/2, y-depth/2, -.36, b-a, depth, .36)
        rail(panel, b-a, y+.02, 0., (a+b)/2)
        for key, pieces in panel.groups.items():
            mesh = merge(pieces)
            mesh.vertices[:, 2] += upper_street(mesh.vertices[:, 0]) + .35
            out.add(key, mesh)
    for px in (left+1.2, right-1.2):
        z = upper_street(px) + .35
        out.block("planters", px, y - 1.0, z, 0.97, 0.91, 0.62)
        for i in range(3):
            bush = scale(sphere(1, subdivisions=1), 0.64, 0.56, 0.55 + i * 0.13)
            out.add(
                "leaf_light" if i == 2 else "leaf_dark",
                translate(
                    bush, px + 0.24 * np.sin(i * 2.5), y - 1 + 0.21 * np.cos(i * 2.1), z + 0.65 + 0.17 * i
                ),
            )


def sign_tower(site, letters):
    """Asymmetric stepped west restaurant frontage and its double-faced illuminated corner finial."""
    x = -73.0
    street = street_z(x)
    for center, front, w, d, base, h, floors, kind in [
        (x, 27, 33, 18, street, 12, 3, "street"),
        (x - 1, 17, 29, 18, street + 12, 12.8, 3, "gallery"),
        (x - 2, 8, 26, 21, street + 24.8, 12.7, 3, "balcony"),
        (x - 3, 1, 21, 17, street + 37.5, 10.5, 2, "balcony"),
    ]:
        house(site, center, front, w, d, base, h, floors, kind, hip=True)
    head = street + 48.0
    cx = x - 4.8
    front = -0.8
    w = 17.0
    d = 12.6
    site.block("tower_walls", cx, front - d / 2, head, w, d, 7.0)
    for key, m in [
        ("sign_board", box(w - 0.8, 0.39, 4.6, (cx, front + 0.18, head + 4.3))),
        ("sign_board", box(0.39, d - 0.6, 4.6, (cx - w / 2 - 0.13, front - d / 2, head + 4.3))),
    ]:
        site.add(key, m)
    legend(site, letters, "洪崖洞", "sign_red", cx, front + 0.405, head + 4.28, 4.05)
    legend(site, letters, "洪崖洞", "sign_red", cx - w / 2 - 0.35, front - d / 2, head + 4.3, 3.45, turn=90)
    # The lantern-like sign wraps the west/front corner and rises above the two red fascias.
    tx = cx - w / 2 - 0.53
    ty = front + 0.52
    low = head - 4.9
    top = 71.6
    site.block("sign_corner", tx, ty, low, 2.95, 2.85, top - low)
    for side in (-1, 1):
        site.block("marker_bulbs", tx + side * 1.38, ty + 1.45, low + 0.15, 0.068, 0.048, top - low - 0.36)
        site.block("marker_bulbs", tx - 1.50, ty + side * 1.32, low + 0.15, 0.05, 0.069, top - low - 0.36)
    legend(site, letters, "重庆小天鹅", "sign_gold", tx, ty + 1.46, (low + top) / 2, 2.10, True)
    legend(site, letters, "重庆小天鹅", "sign_gold", tx - 1.505, ty, (low + top) / 2, 2.10, True, 90)
    tiled_roof(site, cx, front - d / 2, head + 7.04, w, d, 0.15, True)
    roof = shape_pavilion_roof(
        [(-2.35, -2.35), (2.35, -2.35), (2.35, 2.35), (-2.35, 2.35)], 2.15, upturn=0.75, finial=0.48
    )
    for k, m in roof.items():
        site.add(ROOF_KEYS[k], translate(m, tx, ty, top))
    for q in (-1, 1):
        site.block("eave_lights", tx, ty + q * 2.35, top - 0.005, 4.45, 0.084, 0.09)


def passage_stair(site, x, street, upper):
    """Two flights turn on a stone landing behind the open gate and meet the upper street on its roof."""
    depth = 10.5
    run = 0.35
    steps = 30
    rise = (upper - street) / (2 * steps)
    y_north = 17.45
    y_south = y_north - depth
    site.block("terrace_paving", x, 11.8, street - 0.28, 8.1, 13.8, 0.28)
    for k in range(steps):
        for xx, yy, level in [
            (x - 2.00, y_north - (k + 0.5) * run, k + 1),
            (x + 2.00, y_south + (k + 0.5) * run, steps + k + 1),
        ]:
            site.block("street_portal", xx, yy, street - 0.05, 3.88, run + 0.006, 0.05 + level * rise)
    site.block("street_portal", x, y_south - 0.8, street - 0.1, 8.08, 1.65, steps * rise + 0.10)
    for side in (-1, 1):
        xx = x + side * 4.01
        for yy, zz in [(y_south, street + steps * rise), (y_north, street if side < 0 else upper)]:
            site.block("gallery_rails", xx, yy, zz, 0.09, 0.09, 0.94)
        site.add(
            "gallery_rails",
            beam(
                (xx, y_south, street + steps * rise + 0.93),
                (xx, y_north, (street if side < 0 else upper) + 0.93),
                0.095,
            ),
        )
    site.block("stone_coping", x + 2, y_north + 0.3, upper - 0.22, 4, 0.64, 0.22)


def gallery_people(out, sites):
    for i, (x, y, z) in enumerate(sites):
        for j in range(1 + i % 3):
            xx = x + j * 0.79
            yy = y + 0.22 * np.sin(i * 3 + j)
            height = 1.54 + 0.14 * np.cos(i + j)
            for side in (-1, 1):
                step = 0.11 * np.cos(i * 1.3 + j) * side
                out.add(
                    "visitors",
                    beam(
                        (xx + 0.11 * side, yy + step, z + 0.06),
                        (xx + 0.075 * side, yy, z + height * 0.51),
                        0.115,
                        0.15,
                    ),
                )
            out.add(
                "visitors_coats" if (i + j) % 3 else "visitors",
                translate(scale(sphere(1, subdivisions=1), 0.23, 0.145, 0.38), xx, yy, z + height * 0.64),
            )
            out.add(
                "visitors_heads",
                translate(scale(sphere(1, subdivisions=0), 0.14, 0.13, 0.16), xx, yy, z + height - 0.14),
            )


def gallery_bearings(site, x, front, width, level):
    """Stone shoes on the slope, timber posts, tie beam and knee braces below a gallery."""
    left, right = x-width*.43, x+width*.43
    site.block("gallery_slabs", x, front, level-.66, width, .52, .50)
    for i, s in enumerate(np.linspace(left, right, max(3, round(width/5.2)))):
        # Set these two uphill supports back from the mapped stair cut below the terrace.
        post_v = front - 2.7 if front < -12 and 7 < s < 20 else front
        floor = min(level-.95, float(bearing_height(s, post_v)))
        if post_v != front:
            site.block("gallery_slabs", s, (front+post_v)/2, level-.68, .48, front-post_v+.65, .5)
            # The mapped stair excavation lowers the rock under these two columns.
            floor = min(floor, float(np.interp(s, [9.,16.], [31.3,29.])))
        embed = 4.7 if front < -12 else 4.
        site.block("base_stone", s, post_v, floor-embed, .97, .93, embed+.67)
        site.block("stilts", s, post_v, floor+.35, .48, .48, level-floor-.62)
        if level-floor > 2.3:
            side = 1 if i == 0 else -1
            site.add("stilts", beam((s,post_v,level-2.0),(s+side*1.36,post_v,level-.53),.26,.28))


def build_building(spec):
    b = Building(spec)
    frame = face_frame(b)
    site = Assembly()
    letters = make_letters(spec)
    # Transform the cadastral outline just once. It clips the foundations of the two high terraces.
    boundary = (np.asarray(b.footprint.exterior.coords) - frame.o) @ np.column_stack([frame.u, frame.v])
    outline = Polygon(boundary)
    for x0, x1, y0, y1, z in [
        (-98, 98, -28.0, -13, 46.7),
        (-98, 95, -16, 3, 32.0),
        (-96, 20, 2, 16, 20.2),
        (34, 95, 2, 16, 18.6),
    ]:
        area = outline.intersection(Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]))
        # The uphill edge sits in sandstone. Leave the downhill edge open beneath its floor.
        breaks = UPPER_STATIONS[(UPPER_STATIONS > x0) & (UPPER_STATIONS < x1)] if y0 == -28.0 else []
        ends = np.r_[x0, breaks, x1]
        for a, b_end in zip(ends, ends[1:]):
            patch = area.intersection(Polygon([(a,y0),(b_end,y0),(b_end,y1),(a,y1)]))
            if patch.is_empty or patch.area < .02:
                continue
            slab = extrude(patch, .61, z-.44)
            if y0 == -28.0:
                slab.vertices[:,2] += upper_street(slab.vertices[:,0]) + .16-z
            site.add("terrace_paving", slab)
        if y0 == -28.0:
            for s in (-71,-48,-25,0,25,50,75,90):
                gallery_bearings(site, s, -14.1, 12 if s==90 else 21, upper_street(s)+.25)
    # The forecourt follows the existing sloping road. The two storey datums meet at each doorstep.
    us = np.linspace(-94, 98, 33)
    ys = (15.0, 38.6)
    for y in ys:
        top = [(t, y, street_z(t) + 0.18) for t in us]
        base = [(t, y, -2.1) for t in us]
        site.add("base_stone", grid_mesh([top, base]))
    site.add("terrace_paving", grid_mesh([[(t, y, street_z(t) + 0.18) for t in us] for y in ys]))
    site.add("stone_coping", grid_mesh([[(t, y, street_z(t) + 0.21) for t in us] for y in (38.28, 38.59)]))
    for t in np.arange(-90, 98, 5.0):
        site.add(
            "base_stone", grid_mesh([[(t + dx, y, street_z(t + dx) + 0.19) for y in ys] for dx in (0, 0.035)])
        )
    # Jiabin Road houses: an open arcade between projecting closed gables, including a true gap at the portal.
    front = [
        (-46, 26, 16.0, 14, 4, True),
        (-31.8, 29, 11, 14, 5, True),
        (-15, 27.6, 20.9, 13.8, 3, False),
        (3.25, 28, 15.1, 14, 4, True),
        (16.5, 29, 10.2, 13, 4, True),
        (39.5, 29, 14.3, 12, 5, True),
        (56.7, 25.7, 19.2, 14.3, 4, False),
        (73.1, 28, 12.6, 14, 4, True),
        (88, 26.6, 14.8, 13, 3, False),
    ]
    for i, (x, y, w, d, n, gable) in enumerate(front):
        base = street_z(x) + 0.32
        site.block("base_stone", x, y - d / 2, -1.6, w, d, base + 1.6)
        house(site, x, y, w, d, base, n * (3.75 if i % 3 else 4.10), n, "gable" if gable else "street", gable)
        if i in (1, 4, 6):
            for xx in (x - w * 0.37, x + w * 0.37):
                lantern(site, xx, y + 0.43, base + 3.4, 0.29)
    sign_tower(site, letters)
    # Middle galleries and pavilions break the silhouette at different setbacks. The paths between them remain open.
    middle = [
        (-45, 11.5, 22, 14, 21.7, 3, "gallery", False),
        (-23, 9.0, 18, 13, 21.8, 4, "oriel", True),
        (-1, 12.5, 22.5, 17, 20.3, 3, "gallery", False),
        (16, 9.1, 12.2, 13, 21.0, 4, "oriel", True),
        (42.6, 12, 22.8, 15, 19.5, 3, "gallery", False),
        (67.3, 9.2, 23.6, 16, 19.1, 4, "gallery", False),
        (89, 8.3, 16.5, 16, 18.95, 4, "oriel", True),
        (-40, -6.5, 22, 12.8, 33.9, 4, "gallery", False),
        (-14, -5.0, 25.4, 15.6, 33.0, 3, "gallery", False),
        (11, -3.5, 18.2, 13.5, 32.8, 4, "oriel", True),
        (38, -5.5, 28.0, 14, 32.25, 4, "gallery", False),
        (68, -3.8, 24, 15.8, 32.25, 4, "oriel", True),
        (89, -6.5, 15.8, 15, 32.3, 3, "gallery", False),
    ]
    for x, y, w, d, z, n, kind, peak in middle:
        site.block("gallery_slabs", x, y - d / 2, z-.46, w+.38, d+.40, .47)
        gallery_bearings(site, x, y-.95, w, z)
        # A narrow uphill abutment steps into the rock, behind the open post bays.
        rear = y-d+1.0
        base = min(float(bearing_height(x,rear))-1.8, z-1.0)
        site.block("base_stone", x, rear, base, w-.2, 1.8, z-base)
        house(site, x, y, w, d, z, n * 3.72, n, kind, peak)
    # Real through-arch and the raised street above it. Preserve a clear framed view through the passage.
    px = 26.5
    floor = street_z(px) + 0.2
    front_v = 29.2
    soffit = 10.35
    arch(site, px, front_v, floor, 8.0, 3.75, 11.45, soffit)
    site.block("stone_coping", px, front_v - 5.725, floor + soffit, 10.7, 11.45, 0.27)
    rail(site, 10.64, front_v - 0.22, floor + soffit + 0.27, px)
    passage_stair(site, px, floor, floor + soffit + 0.27)
    for y in (18.2, 21.7, 27.4):
        site.block("brass_fittings", px + 3.91, y, floor + 3.17, 0.15, 0.62, 0.21)
    # Top street in back: balustrades, arcaded masonry and the bridge-end lookout.
    for left, right in [(-44., -15.), (-15., 18.), (18., 49.), (49., 82.5)]:
        roof_balcony(site, left, right)
    for x in (46, 51.8, 57.6, 63.4, 69.2, 75.0, 80.8, 86.6):
        arch(site, x, -16.7, upper_street(x)+.28, 4.47, 2.35, 5.6, 5.52)
        site.block("stone_coping", x, -19.5, upper_street(x)+5.80, 5.82, 5.9, .40)
    house(site, 83.9, -18.3, 8.8, 8.9, upper_street(83.9)+6.20, 4.85, 1, "balcony", hip=True)
    # Glass observation lift. Its centre is the OSM lift node, projected in this frontage frame.
    lx, ly = -59.32, -5.62
    lbase = 19.7
    ltop = 54.40
    site.block("lift_glass", lx, ly, lbase, 6.9, 5.05, ltop - lbase)
    for side in (-1, 1):
        for dy in (-2.49, 0, 2.49):
            site.block("lift_mullions", lx + side * 3.51, ly + dy, lbase, 0.26, 0.21, ltop - lbase)
        for dz in np.arange(lbase + 0.15, ltop, 3.85):
            site.block("lift_mullions", lx + side * 3.52, ly, dz, 0.28, 5.17, 0.22)
    for dx in (-3.54, -1.19, 1.19, 3.54):
        site.block("lift_mullions", lx + dx, ly + 2.62, lbase, 0.31, 0.36, ltop - lbase)
    for dz in np.arange(lbase + 0.15, ltop, 3.85):
        site.block("lift_mullions", lx, ly + 2.62, dz, 7.4, 0.34, 0.23)
    site.block("arch_stones", lx, ly, ltop, 8.45, 6.0, 3.15)
    legend(site, letters, "重庆洪崖洞", "sign_red", lx, ly + 3.065, ltop + 1.60, 1.45)
    for end in (-1, 1):
        site.block("eave_lights", lx + end * 3.56, ly + 2.82, lbase, 0.065, 0.058, ltop - lbase)
    # Small shops and stone terraces at the lower west wing; grade up to the adjoining west gorge.
    for x in (-89.0, -55.7, -7.0, 51.0):
        z = street_z(x) + 0.23
        site.block("planters", x, 35.4, z, 1.56, 0.78, 0.62)
        site.add("leaf_dark", translate(scale(sphere(1, subdivisions=1), 0.87, 0.49, 0.65), x, 35.4, z + 0.77))
    gallery_people(
        site,
        [(x, 34.1, street_z(x) + 0.19) for x in (-78, -55, -41, -18, 3, 16, 31, 54, 74, 90)]
        + [(-29, -15.2, upper_street(-30)+.52), (33, -15.1, upper_street(33)+.52),
           (px - 1, 27.2, floor + soffit + 0.29)],
    )
    # A stilt-supported awning at the foot of the long middle gallery.
    site.absorb(facade(19.1, 3.68, 1, "gallery_shop"), -15, 32.05, street_z(-15) + 0.23)
    stilt = shape_stilts(19.2, 3.85, 1.8, bay=3.6, post=0.22, rows=2, tie_levels=0, brace=1.1)["stilts"]
    site.add("stilts", place(stilt, -15, 32.02, street_z(-15) + 0.17, 180))
    site.block("gallery_slabs", -15, 31.37, street_z(-15) + 3.87, 19.4, 5.3, 0.26)
    # One transform per material preserves the model frame in all export paths.
    for key, pieces in site.groups.items():
        colour, semantic = MATERIALS[key]
        b.add(key, frame.put(merge(pieces), 0, 0), hex_color(colour), semantic)
    # Clip just the DEM terrain that is covered by new paving, including the stairwell.
    b.terrain_openings = [
        list(frame.rect(-93.85, 97.85, 15.10, 38.48).exterior.coords),
        list(frame.rect(px - 3.93, px + 3.93, 5.22, 17.90).exterior.coords),
    ]
    # Original two movable leaves sit in a shop bay under the arcade, away from the open stone arch.
    corner = frame.xy(-16.8, 32.18)
    edge = Edge(corner, frame.u, frame.v, 3.6, 0)
    add_double_door(b, "door_main", edge, 1.8, 2.25, 2.76, hex_color("#614338"), z=street_z(-15) + 0.26)
    return b


def run_tests(b):
    assert b.storey_count == 11 and len(b.joints) == 2
    for name in (
        "street_portal",
        "arch_stones",
        "roundel_rims",
        "roof_tiles",
        "lift_glass",
        "sign_red",
        "sign_gold",
        "lanterns",
        "gallery_posts",
        "stilts",
        "door_main_left",
    ):
        assert name in b.parts, name
    assert 72 < b.bounds()[1][2] < 78
    assert b.triangle_count() < 120000, b.triangle_count()
