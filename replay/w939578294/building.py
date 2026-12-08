"""Hongyadong (洪崖洞): stilted cliff complex on the Jialing River, Chongqing.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
The roof kit and the timber gallery kit below are written to be lifted into the shared
skill library unchanged (they depend only on the SDK).
"""
from cityagent.sdk import *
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


def bag_put(bag, parts, transform=None):
    """Collect a {material: mesh} dict into a bag {material: [meshes]}, optionally transformed."""
    for k, m in parts.items():
        bag.setdefault(k, []).append(transform(m) if transform else m)


def bag_flush(b, bag, styles, prefix=""):
    """Add one part per material in the bag. styles: {material: (part_name, colour, semantic)}."""
    for k, meshes in bag.items():
        name, color, sem = styles[k]
        b.add(prefix + name, merge(meshes), color, sem)

# ============================================================================
# Timber gallery kit (stilted / old-town buildings). All in the place_on_wall frame:
# x along the wall (centred on 0), wall plane y=0, outside is -y, z=0 at floor level.
# ============================================================================

def bay_positions(length, bay, margin=0.0):
    """Post positions along a wall of `length`, centred on 0, at about `bay` spacing."""
    n = max(1, int(round((length - 2 * margin) / bay)))
    step = (length - 2 * margin) / n
    return [-length / 2 + margin + k * step for k in range(n + 1)]


def shape_timber_gallery(length, height, depth, bay=3.6, post=0.3, rail_height=1.1, beam_depth=0.45,
                         slab=0.3, frieze=0.0, lantern_every=0, lantern_size=0.32):
    """One storey of open timber balcony in front of a wall: floor slab, posts on the outer
    edge every `bay` metres, a top beam, bracket plates under the beam, and a railing
    (top rail + solid lattice panel). `frieze` > 0 adds a carved lattice band of that height under
    the beam. lantern_every=n hangs a lantern in every n-th bay.
    Returns {"posts", "rails", "slabs"[, "lanterns"]}."""
    xs = bay_positions(length, bay, post / 2)
    yf = -depth + post / 2
    posts = [box(post, post, height, (x, yf, height / 2)) for x in xs]
    posts.append(box(length, post * 0.8, beam_depth, (0, yf, height - beam_depth / 2)))
    zb = height - beam_depth
    for x in xs:   # bracket plates (queti): flat triangles under the beam either side of a post
        for sx in (1, -1):
            if abs(x + sx * 0.9) < length / 2:
                posts.append(raw_mesh(vertices=[(x, yf, zb), (x + sx * 0.9, yf, zb), (x, yf, zb - 0.7)],
                                             faces=[[0, 1, 2]]))
    rails = [box(length, 0.12, 0.12, (0, yf, rail_height)),
             box(length, 0.06, rail_height - 0.3, (0, yf, 0.15 + (rail_height - 0.3) / 2))]
    if frieze > 0:
        rails.append(box(length, 0.06, frieze, (0, yf, height - beam_depth - frieze / 2)))
    slabs = [box(length, depth, slab, (0, -depth / 2, -slab / 2))]
    out = {"posts": merge(posts), "rails": merge(rails), "slabs": merge(slabs)}
    if lantern_every:
        lan = []
        for k in range(len(xs) - 1):
            if k % lantern_every == 0:
                lan.append(cylinder(lantern_size, lantern_size * 2.2, 5, ((xs[k] + xs[k + 1]) / 2, yf, zb - frieze - lantern_size * 2.2)))
        if lan:
            out["lanterns"] = merge(lan)
    return out


def shape_lattice_windows(length, height, bay=3.6, sill=0.2, head=0.6, frame=0.3, bars=2, proud=0.06):
    """Lit window wall for one storey: a warm panel per bay with dark vertical lattice bars
    and a transom, all flat quads standing `proud` off the wall plane (y=0, outside -y).
    Returns {"lit", "lattice"}."""
    xs = bay_positions(length, bay)
    lit, lat = [], []

    def quad(x0, x1, z0, z1, y):
        return raw_mesh(vertices=[(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], faces=[[0, 1, 2], [0, 2, 3]])

    for a, c in zip(xs[:-1], xs[1:]):
        x0, x1, z0, z1 = a + frame / 2, c - frame / 2, sill, height - head
        if x1 - x0 < 0.4 or z1 - z0 < 0.4:
            continue
        lit.append(quad(x0, x1, z0, z1, -proud))
        for k in range(1, bars + 1):
            xb = x0 + (x1 - x0) * k / (bars + 1)
            lat.append(quad(xb - 0.05, xb + 0.05, z0, z1, -proud - 0.03))
        zt = z0 + (z1 - z0) * 0.72
        lat.append(quad(x0, x1, zt - 0.05, zt + 0.05, -proud - 0.03))
    out = {}
    if lit:
        out["lit"] = merge(lit)
        out["lattice"] = merge(lat)
    return out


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


def shape_pavilion_storey(size_x, size_y, height, bay=3.2, post=0.28, rail_height=0.0):
    """One storey of a free-standing pavilion / tower: a core box with posts round the outside
    at `bay` spacing, a head beam, lit lattice panels between the posts and (optionally) a
    railing. Centred on the origin, z from 0 to height.
    Returns {"walls", "posts", "lit", "lattice"[, "rails"]}."""
    out = {"walls": [box(size_x, size_y, height, (0, 0, height / 2))], "posts": [], "lit": [], "lattice": [], "rails": []}
    for L, off, ang in ((size_x, size_y / 2, 180), (size_x, size_y / 2, 0), (size_y, size_x / 2, 90), (size_y, size_x / 2, 270)):
        side = {"posts": [box(post, post, height, (x, -post / 4, height / 2)) for x in bay_positions(L, bay, post / 2)]}
        side["posts"].append(box(L, post * 0.7, 0.35, (0, -post / 4, height - 0.175)))
        side.update({k: [m] for k, m in shape_lattice_windows(L, height, bay, sill=0.9 if rail_height else 0.25, head=0.55).items()})
        if rail_height:
            side["rails"] = [box(L, 0.1, rail_height, (0, -post / 2, rail_height / 2))]
        for k, ms in side.items():
            # a side modelled on the wall plane y=0 (outside -y) is pushed out to the face and turned
            out[k] += [rotate_z(translate(m, 0, -off, 0), ang + 180) for m in ms]
    return {k: merge(v) for k, v in out.items() if v}

# ============================================================================
# Hongyadong
# ============================================================================

TIMBER, TIMBER_LIGHT = hex_color("#432a1f"), hex_color("#5c3b28")
WALL, STONE = hex_color("#7a5236"), hex_color("#7d776d")
LIT, LATTICE = hex_color("#eeb652"), hex_color("#4f3222")
TILE, RIB, RIDGE, GABLE = hex_color("#555b60"), hex_color("#42474b"), hex_color("#9a9c98"), hex_color("#d8c8a2")
LANTERN, GOLD, DOOR = hex_color("#c9342a"), hex_color("#e0b040"), hex_color("#6b2a1e")

STYLES = {
    "mass": ("terrace_walls", WALL, "wall"), "stone": ("base_stone", STONE, "wall"),
    "tiles": ("roof_tiles", TILE, "roof"), "ribs": ("roof_ribs", RIB, "roof"), "ridges": ("roof_ridges", RIDGE, "roof"),
    "eaves": ("roof_eaves", TIMBER, "roof"), "gables": ("roof_gables", GABLE, "wall"),
    "posts": ("gallery_posts", TIMBER, "column"), "rails": ("gallery_rails", TIMBER_LIGHT, "balcony"),
    "slabs": ("gallery_slabs", TIMBER, "floor"), "lanterns": ("lanterns", LANTERN, "sign"),
    "lit": ("lit_windows", LIT, "window"), "lattice": ("window_lattice", LATTICE, "structure"),
    "stilts": ("stilts", TIMBER, "column"), "walls": ("tower_walls", WALL, "wall"),
}

# Bays along the river face, west to east. u in metres along the face from the footprint centre.
# setbacks: metres back from the river face of terraces T1..T4 and of the rear street row.
# tops: top storey of T1..T4 and of the rear row. tower: storey heights of a pavilion tower on T4.
LAYOUT = [
    {"u": (-102, -64), "setbacks": (0, 9, 19, 30, 46), "tops": (3, 5, 8, 9, 10), "cross": (2,)},
    {"u": (-64, -36), "setbacks": (2, 12, 23, 34, 50), "tops": (4, 7, 9, 11, 10), "cross": (1,)},
    {"u": (-36, -10), "setbacks": (0, 8, 20, 32, 48), "tops": (3, 6, 9, 11, 10), "tower": (4.5, 4.0), "cross": (0, 2)},
    {"u": (-10, 22), "setbacks": (0, 11, 24, 36, 52), "tops": (4, 7, 10, 11, 11), "tower": (4.5, 4.0, 3.5), "cross": (1,)},
    {"u": (22, 48), "setbacks": (3, 9, 21, 33, 49), "tops": (3, 6, 9, 11, 10), "cross": (0, 2)},
    {"u": (48, 76), "setbacks": (0, 12, 22, 31, 47), "tops": (4, 7, 9, 11, 10), "tower": (4.5, 4.0), "cross": (1,)},
    {"u": (76, 102), "setbacks": (2, 9, 20, 29, 45), "tops": (3, 5, 8, 10, 10), "cross": (2,)},
]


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


def biggest(poly):
    """Largest polygon of a (multi)polygon result."""
    polys = [p for p in getattr(poly, "geoms", [poly]) if p.geom_type == "Polygon" and p.area > 1.0]
    return max(polys, key=lambda p: p.area) if polys else None


def edges_facing(zone, direction, tol=0.9, min_length=3.0):
    """Walls of a zone whose outward normal points along `direction` (unit xy)."""
    return [e for e in zone.edges(min_length=min_length, simplify=0.2) if float(np.dot(e.normal, direction)) > tol]


def on_boundary(edge, outline, tol=0.8):
    """True if a wall lies on the outline of `outline` (i.e. it is an outside wall of the site)."""
    p = edge.point(edge.length / 2)[:2]
    ring = np.asarray(outline.exterior.coords)[:, :2]
    a, d = ring[:-1], ring[1:] - ring[:-1]
    t = np.clip(((p - a) * d).sum(axis=1) / np.maximum((d * d).sum(axis=1), 1e-9), 0, 1)
    return float(np.linalg.norm(a + d * t[:, None] - p, axis=1).min()) < tol


def add_gallery_face(bag, edge, storeys, depth, bay=3.6, eave_depth=1.3, eave_rise=0.7, eave_upturn=0.5,
                     eaves_between=True, lantern_every=2):
    """Dress one wall with a timber gallery on each of `storeys`: posts, rails, slab, lit lattice
    wall behind, lanterns, and a pent eave at each floor line between storeys."""
    mid = edge.length / 2
    for i, s in enumerate(storeys):
        bag_put(bag, shape_timber_gallery(edge.length, s.height, depth, bay, post=0.45, rail_height=1.3, beam_depth=0.6,
                                                 slab=0.45, frieze=0.9, lantern_every=lantern_every),
                lambda m: place_on_wall(m, edge, mid, s.z0))
        bag_put(bag, shape_lattice_windows(edge.length, s.height, bay, sill=0.25, head=0.7),
                lambda m: place_on_wall(m, edge, mid, s.z0))
        if eaves_between and i < len(storeys) - 1:
            bag_put(bag, shape_wall_eave(edge.length, eave_depth, eave_rise, eave_upturn, hip_ends=False),
                    lambda m: place_on_wall(m, edge, mid, s.z1 - 0.4, depth))


def add_roof_over(bag, frame, u0, u1, v0, v1, z, pitch=0.3, upturn=1.0, rib_spacing=1.4, **roof_args):
    """Hip-and-gable roof whose eave rectangle is (u0..u1, v0..v1) in a PlanFrame, eave line at z.
    Ridge height is `pitch` x the shorter side."""
    L, W = u1 - u0, v1 - v0
    roof = shape_chinese_roof(L, W, pitch * min(L, W), upturn=upturn, rib_spacing=rib_spacing, **roof_args)
    bag_put(bag, roof, lambda m: frame.put(m, (u0 + u1) / 2, (v0 + v1) / 2, z))
    return z + pitch * min(L, W)


def add_pavilion_tower(bag, frame, u, v, z0, size_u, size_v, storey_heights, shrink=1.4, overhang=1.5,
                       roof_pitch=0.34, upturn=1.1, rib_spacing=1.2):
    """Multi-storey pavilion (louge): storeys shrinking by `shrink` per side, a hipped skirt roof
    between storeys and a hip-and-gable roof on top. Returns the ridge height."""
    z, sx, sy = z0, size_u, size_v
    for j, h in enumerate(storey_heights):
        bag_put(bag, shape_pavilion_storey(sx, sy, h, rail_height=1.0 if j else 0.0), lambda m: frame.put(m, u, v, z))
        z += h
        ex, ey = sx + 2 * overhang, sy + 2 * overhang
        if j < len(storey_heights) - 1:
            skirt = shape_skirt_roof(ex, ey, overhang + shrink, 0.5 * (overhang + shrink), upturn=upturn,
                                     rib_spacing=rib_spacing, n_up=2)
            bag_put(bag, skirt, lambda m: frame.put(m, u, v, z))
            sx, sy = sx - 2 * shrink, sy - 2 * shrink
        else:
            top = shape_chinese_roof(ex, ey, roof_pitch * min(ex, ey), upturn=upturn, rib_spacing=rib_spacing)
            bag_put(bag, top, lambda m: frame.put(m, u, v, z))
            z += roof_pitch * min(ex, ey)
    return z


def add_cliff_terraces(b, bag, frame, layout, zone_name="main", gallery_depth=1.6, stilt_depth=3.6, stilt_levels=2,
                       roof_depth=8.5, overhang=1.6, side_overhang=0.9, uphill_level=10,
                       cross_width=9.0, cross_projection=1.4):
    """Refine one mapped zone into bays x terraces stepping back and up from the frame's face.

    For every bay of `layout`: terraces T1..T4 and a rear street row are registered as zones
    (`bay<i>_T<k>`, `bay<i>_rear`), given a solid mass back to the cliff, timber galleries on every
    storey that shows above the terrace in front, and a hip-and-gable roof over the exposed strip.
    T1 stands on stilts for its first `stilt_levels` storeys. Storeys below `uphill_level` are
    buried on the uphill side. A terrace index listed in a bay's "cross" gets an extra
    gable-fronted cross roof `cross_width` wide, projecting `cross_projection` past the eave."""
    main = b.zone(zone_name)
    fp = main.polygon
    st = main.storeys
    zs = [main.base] + [s.z1 for s in st]
    _, _, v_back, v_face = frame.extent(fp)
    v_face -= 0.2
    zones = []
    for i, bay in enumerate(layout):
        u0, u1 = bay["u"]
        sb, tops = bay["setbacks"], bay["tops"]
        fronts = [v_face - s for s in sb]            # T1..T4 fronts, then the T4 / rear split line
        for k in range(4):
            v_front, top = fronts[k], tops[k]
            lo = tops[k - 1] if k else 0
            back = fronts[4] if k == 3 else v_back - 1
            poly = biggest(frame.rect(u0, u1, back, v_front - gallery_depth).intersection(fp))
            if poly is None:
                continue
            zone = b.add_zone(f"bay{i}_T{k + 1}", poly, main.base, zs[top], levels=top)
            zone.storeys = st[:top]
            zones.append((zone, lo, top))
            if k == 0:   # stone base recessed behind the stilts, timber storeys above
                base = biggest(frame.rect(u0, u1, back, v_front - stilt_depth).intersection(fp))
                bag.setdefault("stone", []).append(extrude(base, zs[stilt_levels] - main.base, main.base))
                bag.setdefault("mass", []).append(extrude(poly, zs[top] - zs[stilt_levels], zs[stilt_levels]))
                base_zone = Zone("base", base, main.base, zs[stilt_levels], st[:stilt_levels])
                for e in edges_facing(base_zone, frame.v):
                    bag_put(bag, shape_stilts(e.length, zs[stilt_levels] - main.base, stilt_depth, post=0.55, brace=2.4),
                            lambda m: place_on_wall(m, e, e.length / 2, main.base))
                    for s in st[:1]:
                        bag_put(bag, shape_lattice_windows(e.length, s.height, sill=0.6, head=1.2, frame=1.4, bars=1),
                                lambda m: place_on_wall(m, e, e.length / 2, s.z0))
                lo = stilt_levels
            else:
                bag.setdefault("mass", []).append(extrude(poly, zs[top] - main.base, main.base))
            # galleries on the face
            for e in edges_facing(zone, frame.v):
                add_gallery_face(bag, e, st[lo:top], gallery_depth)
            # roof over the strip that shows in front of the next terrace
            a0, a1, _, _ = frame.extent(biggest(frame.rect(u0, u1, v_front - roof_depth, v_front).intersection(fp.buffer(2.0))))
            a0, a1 = max(a0, u0), min(a1, u1)
            r_back = fronts[4] if k == 3 else v_front - roof_depth
            add_roof_over(bag, frame, a0 - side_overhang, a1 + side_overhang, r_back, v_front + overhang, zs[top])
            if k in bay.get("cross", ()):   # gable-fronted cross roof breaking the long eave
                c = (a0 + a1) / 2
                add_roof_over(bag, frame, c - cross_width / 2, c + cross_width / 2, v_front - roof_depth + 1.0,
                              v_front + overhang + cross_projection, zs[top] + 0.25, pitch=0.42, upturn=1.2, rib_spacing=1.2)
        # rear row on the upper street
        poly = biggest(frame.rect(u0, u1, v_back - 1, fronts[4]).intersection(fp))
        if poly is not None:
            top = tops[4]
            zone = b.add_zone(f"bay{i}_rear", poly, main.base, zs[top], levels=top)
            zone.storeys = st[:top]
            zones.append((zone, uphill_level - 1, top))
            bag.setdefault("mass", []).append(extrude(poly, zs[top] - main.base, main.base))
            a0, a1, b0, _ = frame.extent(poly)
            add_roof_over(bag, frame, a0 - side_overhang, a1 + side_overhang, b0 - overhang, fronts[4], zs[top])
    return zones


def add_boundary_windows(bag, zones, outline, face_dir, uphill_level, bay=3.6):
    """Flat lit windows on the outside walls that are not gallery faces (ends, uphill street):
    only the storeys that show above the terrace in front and above the buried part. The buried
    part of the uphill wall is faced in stone (it reads as a retaining wall if terrain is absent)."""
    for zone, lo, top in zones:
        for e in zone.edges(min_length=4.0, simplify=0.2):
            if float(np.dot(e.normal, face_dir)) > 0.9 or not on_boundary(e, outline):
                continue
            uphill = float(np.dot(e.normal, face_dir)) < -0.5
            first = max(lo, uphill_level - 1) if uphill else lo
            if uphill and lo >= uphill_level - 1 and first > 0:   # retaining wall below the upper street
                bag.setdefault("stone", []).append(wall_panel(e, 0, e.length, zone.base, zone.storeys[first].z0, 0.08))
            for s in zone.storeys[first:top]:
                bag_put(bag, shape_lattice_windows(e.length, s.height, bay, sill=0.9, head=0.9, frame=1.2, bars=1),
                        lambda m: place_on_wall(m, e, e.length / 2, s.z0))


def add_double_door(b, name, edge, u, width, height, color, z=0.0, proud=0.1, swing=1.4):
    """Two door leaves on a wall centred at `u`, each hinged on its outer edge
    (revolute joints about the vertical, limits in radians)."""
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u + min(0, sgn * width / 2), u + max(0, sgn * width / 2), z, z + height, proud, inset=0.0)
        b.add(f"{name}_{side}", leaf, color, "door")
        hinge = edge.point(u + sgn * width / 2, z, proud / 2)
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", hinge, (0, 0, 1),
                0.0 if sgn > 0 else -swing, swing if sgn > 0 else 0.0)


def build_building(spec):
    b = Building(spec)
    frame = face_frame(b, "main", toward=("N", "NW", "NE"))
    main = b.zone("main")
    st = main.storeys
    bag = {}
    zones = add_cliff_terraces(b, bag, frame, LAYOUT)
    drop = spec["site"]["terrain_range"][1] - spec["site"]["terrain_range"][0]
    uphill_level = next(i + 1 for i, s in enumerate(st) if s.z0 >= drop - 1.0)
    add_boundary_windows(bag, zones, main.polygon, frame.v, uphill_level)

    # pavilion towers on the top terrace
    _, _, _, v_face = frame.extent(main.polygon)
    tower_tops = []
    for bay in LAYOUT:
        if "tower" in bay:
            u = sum(bay["u"]) / 2
            v = v_face - (bay["setbacks"][3] + bay["setbacks"][4]) / 2
            big = len(bay["tower"]) > 2
            tower_tops.append(add_pavilion_tower(bag, frame, u, v, st[bay["tops"][3] - 1].z1, 17.0 if big else 13.0,
                                                 14.0 if big else 11.0, bay["tower"], shrink=1.7 if big else 1.5))
    b.add("terrace_walls", merge(bag.pop("mass")), WALL, "wall")
    bag_flush(b, bag, STYLES)

    # sign board on the central bay, second terrace
    mid = LAYOUT[len(LAYOUT) // 2]
    zone = b.zone(f"bay{len(LAYOUT) // 2}_T2")
    e = edges_facing(zone, frame.v)[0]
    s = zone.storeys[mid["tops"][1] - 1]
    b.add("sign_board", wall_slab(e, e.length / 2 - 5.0, e.length / 2 + 5.0, s.z0 + 1.6, s.z0 + 4.4, 1.6 + 0.35), TIMBER, "sign")
    b.add("sign_gold", wall_panel(e, e.length / 2 - 4.4, e.length / 2 + 4.4, s.z0 + 2.0, s.z0 + 4.0, 1.6 + 0.4), GOLD, "sign")

    # main entrance on the riverside road: double door in the stone base of the central bay
    base = biggest(frame.rect(mid["u"][0], mid["u"][1], -200, v_face - 0.2 - mid["setbacks"][0] - 3.6).intersection(main.polygon))
    e = edges_facing(Zone("b", base, 0, 1), frame.v)[0]
    add_double_door(b, "door_main", e, e.length / 2, 3.4, 3.6, DOOR)
    b.add("door_frame", merge([wall_slab(e, e.length / 2 - 2.2, e.length / 2 + 2.2, 3.6, 4.2, 0.25),
                               wall_slab(e, e.length / 2 - 2.2, e.length / 2 - 1.7, 0, 3.6, 0.25),
                               wall_slab(e, e.length / 2 + 1.7, e.length / 2 + 2.2, 0, 3.6, 0.25)]), TIMBER, "structure")
    b.tower_tops = tower_tops
    return b


def run_tests(b):
    assert b.storey_count == 11, b.storey_count
    for name in ("roof_tiles", "roof_ridges", "gallery_posts", "stilts", "lit_windows", "tower_walls", "door_main_left"):
        assert name in b.parts, name
    lo, hi = b.bounds()
    assert 70 < hi[2] < 80, f"top {hi[2]:.1f}"
    assert max(b.tower_tops) > b.height + 10, "towers must stand above the top terrace"
    # terraces step back: every bay's T4 front is behind its T1 front
    assert all(b.zone(f"bay{i}_T4").polygon.area < b.zone(f"bay{i}_T1").polygon.area for i in range(len(LAYOUT)))
    assert b.triangle_count() < 120000, b.triangle_count()
    assert len(b.joints) == 2
