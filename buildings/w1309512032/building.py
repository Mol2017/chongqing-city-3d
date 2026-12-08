"""Mahavira Hall (大雄宝殿) of Luohan Temple, Chongqing: double-eaved hip-and-gable temple hall.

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
# Temple hall kit + Mahavira Hall of Luohan Temple
# ============================================================================

STONE, STONE_DARK = hex_color("#a8a296"), hex_color("#8d877c")
RED, DOOR_RED = hex_color("#a3271c"), hex_color("#7d2419")
WALL_YELLOW, DADO = hex_color("#d0a646"), hex_color("#8d877c")
LATTICE_GOLD, GOLD = hex_color("#c9a050"), hex_color("#d8ad3c")
BRACKET = hex_color("#2f5a5c")
TILE, RIB, RIDGE = hex_color("#4e5357"), hex_color("#3b3f43"), hex_color("#a3a6a4")
PLAQUE, LANTERN = hex_color("#1f3a6b"), hex_color("#c9342a")

STYLES = {
    "tiles": ("roof_tiles", TILE, "roof"), "ribs": ("roof_ribs", RIB, "roof"), "ridges": ("roof_ridges", RIDGE, "roof"),
    "eaves": ("roof_eaves", DOOR_RED, "roof"), "gables": ("roof_gables", RED, "wall"),
}


def face_edge(zone, toward):
    """Longest wall of a zone facing one of the compass directions in `toward`."""
    return max((e for e in zone.edges(min_length=2.0) if e.facing in toward), key=lambda e: e.length)


def shape_steps(width, rise, run, n, cheek=0.5):
    """Flight of `n` steps `width` wide, climbing `rise` over a plan length `run`, with a solid
    cheek wall each side. place_on_wall frame: top landing at the wall (y=0, z=rise), foot at
    y=-run, z=0. Returns one mesh."""
    h, d = rise / n, run / n
    ms = [box(width, d * (n - i), h, (0, -d * (n - i) / 2, h * i + h / 2)) for i in range(n)]
    for sx in (1, -1):
        ms.append(beam((sx * (width / 2 + cheek / 2), -run, 0.3), (sx * (width / 2 + cheek / 2), 0, rise + 0.1), cheek, 0.3))
        ms.append(box(cheek, run, 0.3, (sx * (width / 2 + cheek / 2), -run / 2, 0.15)))
    return merge(ms)


def shape_balustrade(length, height=1.0, post_spacing=2.0, post=0.22, panel=0.12):
    """Stone balustrade: square posts with caps every `post_spacing`, a top rail and a solid
    panel between. Along x, centred on 0, standing on z=0, centred on y=0."""
    n = max(1, int(round(length / post_spacing)))
    ms = [box(length, panel, height * 0.62, (0, 0, height * 0.31)), box(length, panel * 1.6, 0.12, (0, 0, height * 0.78))]
    for k in range(n + 1):
        x = -length / 2 + k * length / n
        ms += [box(post, post, height, (x, 0, height / 2)), box(post * 1.3, post * 1.3, 0.14, (x, 0, height + 0.07))]
    return merge(ms)


def shape_colonnade(length, height, bays, radius=0.33, base=0.25, beam_depth=0.45, sections=10):
    """Row of round columns on stone drum bases with a tie beam (efang) across their tops.
    Along x, centred on 0, feet at z=0, column axis on y=0. `bays` may be an int (equal bays) or
    a list of bay widths (wider centre bay). Returns ({"columns", "bases", "beams"}, column x positions)."""
    widths = [length / bays] * bays if isinstance(bays, int) else list(bays)
    xs = [-sum(widths) / 2]
    for w in widths:
        xs.append(xs[-1] + w)
    cols = [cylinder(radius, height - base, sections, (x, 0, base)) for x in xs]
    bases = [cylinder(radius * 1.5, base, sections, (x, 0, 0)) for x in xs]
    beams = [box(sum(widths) + 2 * radius, radius * 1.2, beam_depth, (0, 0, height - beam_depth / 2))]
    return {"columns": merge(cols), "bases": merge(bases), "beams": merge(beams)}, xs


def shape_bracket_band(length, height=0.7, depth=0.5, spacing=1.2, block=0.45):
    """Dougong zone under an eave, simplified: a recessed dark band with projecting bracket
    blocks every `spacing`. place_on_wall frame (wall y=0, outside -y, z=0 at the band foot).
    Returns {"band", "blocks"}."""
    n = max(1, int(round(length / spacing)))
    blocks = []
    for k in range(n + 1):
        x = -length / 2 + k * length / n
        blocks.append(box(block, depth, height * 0.45, (x, -depth / 2, height * 0.3)))
        blocks.append(box(block * 1.5, depth * 1.5, height * 0.3, (x, -depth * 0.75, height * 0.82)))
    return {"band": box(length, 0.12, height, (0, -0.06, height / 2)), "blocks": merge(blocks)}


def shape_lattice_doors(xs, height, proud=0.08, kick=0.9, transom=0.8, frame=0.14):
    """Screen of traditional lattice door leaves between posts at positions `xs` (two leaves
    per bay): solid kick panel below, gilded lattice above, lattice transom over the head.
    place_on_wall frame. Returns {"doors": panels, "lattice": lattice panels, "frames": mesh}."""
    def quad(x0, x1, z0, z1, y):
        return raw_mesh([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)], [[0, 1, 2], [0, 2, 3]])

    doors, lattice, frames = [], [], []
    head = height - transom
    for a, c in zip(xs[:-1], xs[1:]):
        frames.append(box(c - a, frame, frame, ((a + c) / 2, -frame / 2, head)))
        lattice.append(quad(a + frame, c - frame, head + frame, height - frame, -proud))
        w = (c - a) / 2
        for k in range(2):
            x0, x1 = a + k * w + frame / 2, a + (k + 1) * w - frame / 2
            doors.append(quad(x0, x1, 0.05, head - frame / 2, -proud))
            lattice.append(quad(x0 + frame, x1 - frame, kick, head - frame * 2, -proud - 0.02))
    for x in xs:
        frames.append(box(frame * 1.6, frame * 1.6, height, (x, -frame * 0.8, height / 2)))
    return {"doors": merge(doors), "lattice": merge(lattice), "frames": merge(frames)}


def add_double_door(b, name, edge, u, width, height, color, z=0.0, proud=0.1, swing=1.4, lattice_color=None, kick=0.9):
    """Two door leaves on a wall centred at `u`, each hinged on its outer edge
    (revolute joints about the vertical, limits in radians). With `lattice_color` each leaf
    carries a lattice panel above `kick` as a child part, so it swings with the leaf."""
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u + min(0, sgn * width / 2), u + max(0, sgn * width / 2), z, z + height, proud, inset=0.0)
        b.add(f"{name}_{side}", leaf, color, "door")
        hinge = edge.point(u + sgn * width / 2, z, proud / 2)
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", hinge, (0, 0, 1),
                0.0 if sgn > 0 else -swing, swing if sgn > 0 else 0.0)
        if lattice_color is not None:
            u0, u1 = u + min(0, sgn * width / 2) + 0.15, u + max(0, sgn * width / 2) - 0.15
            b.add(f"{name}_{side}_lattice", wall_panel(edge, u0, u1, z + kick, z + height - 0.2, proud + 0.02),
                  lattice_color, "window", parent=f"{name}_{side}")


def add_platform(b, zone_name, front, height, steps_width, steps_run, steps_n, rail_height=1.0, color=STONE, rail_color=STONE_DARK):
    """Stone platform (taiji) filling a zone, a flight of steps centred on the `front` edge and a
    balustrade round the rim, open at the steps."""
    z = b.zone(zone_name)
    b.add("platform", merge([extrude(z.polygon, height - 0.25, 0), extrude(z.polygon.buffer(0.15, join_style=2), 0.25, height - 0.25)]), color, "floor")
    b.add("steps", place_on_wall(shape_steps(steps_width, height, steps_run, steps_n), front, front.length / 2, 0.0), color, "floor")
    rails = []
    for e in z.edges(min_length=2.0):
        spans = [(0.0, e.length)]
        if e.index == front.index:
            spans = [(0.0, e.length / 2 - steps_width / 2 - 0.5), (e.length / 2 + steps_width / 2 + 0.5, e.length)]
        for u0, u1 in spans:
            rails.append(place_on_wall(shape_balustrade(u1 - u0, rail_height), e, (u0 + u1) / 2, height, -0.2))
    b.add("platform_rail", merge(rails), rail_color, "balcony")


def add_hall_body(b, hall_zone, colonnade_zone, front, z0, eave_z, upper_eave_z, skirt_top_z, bay_count=5,
                  centre_bay=1.35):
    """Timber hall between platform (z0) and eaves: a ring of red columns with tie beams and a
    bracket band on `colonnade_zone`, plastered walls with a stone dado on `hall_zone`, a full
    front of lattice doors with a jointed pair in the centre bay, a clerestory band with lattice
    windows between the lower and the upper eave, and a name plaque over the door."""
    hall, ring = b.zone(hall_zone), b.zone(colonnade_zone)
    b.add("hall_walls", extrude(hall.polygon, upper_eave_z - z0, z0), WALL_YELLOW, "wall")
    h = eave_z - z0 - 0.3
    parts = {"columns": [], "bases": [], "beams": [], "band": [], "blocks": []}
    for e in ring.edges(min_length=2.0):
        unit = e.length / (bay_count - 1 + centre_bay)
        widths = [unit] * (bay_count // 2) + [unit * centre_bay] + [unit] * (bay_count // 2)
        col, _ = shape_colonnade(e.length, h - 0.6, widths)
        for k, m in col.items():
            parts[k].append(place_on_wall(m, e, e.length / 2, z0))
        for k, m in shape_bracket_band(e.length + 0.6, 0.6).items():
            parts[k].append(place_on_wall(m, e, e.length / 2, z0 + h - 0.6, 0.1))
    for e in hall.edges(min_length=2.0):   # upper bracket band under the main eave
        for k, m in shape_bracket_band(e.length + 0.4, 0.6).items():
            parts[k].append(place_on_wall(m, e, e.length / 2, upper_eave_z - 0.9, 0.05))
    b.add("columns", merge(parts["columns"]), RED, "column")
    b.add("column_bases", merge(parts["bases"]), STONE_DARK, "column")
    b.add("tie_beams", merge(parts["beams"]), RED, "structure")
    b.add("bracket_band", merge(parts["band"]), BRACKET, "ornament")
    b.add("bracket_blocks", merge(parts["blocks"]), RED, "ornament")

    # walls: dado on sides and back, doors on the front, clerestory lattice all round
    f = next(e for e in hall.edges(min_length=2.0) if e.facing == front.facing)
    dado, lattice, doors, frames = [], [], [], []
    door_h = eave_z - z0 - 1.2
    for e in hall.edges(min_length=2.0):
        n = max(3, int(round(e.length / 2.6)))
        xs = [-e.length / 2 + 0.4 + k * (e.length - 0.8) / n for k in range(n + 1)]
        for a, c in zip(xs[:-1], xs[1:]):
            lattice.append(place_on_wall(raw_mesh([(a + 0.25, -0.06, 0), (c - 0.25, -0.06, 0), (c - 0.25, -0.06, 0.55), (a + 0.25, -0.06, 0.55)],
                                                  [[0, 1, 2], [0, 2, 3]]), e, e.length / 2, skirt_top_z + 0.35))
        if e.index == f.index:
            unit = (e.length - 0.6) / (bay_count - 1 + centre_bay)
            widths = [unit] * (bay_count // 2) + [unit * centre_bay] + [unit] * (bay_count // 2)
            xs = [-(e.length - 0.6) / 2]
            for w in widths:
                xs.append(xs[-1] + w)
            side_xs = [xs[:bay_count // 2 + 1], xs[bay_count // 2 + 1:]]
            for seg in side_xs:
                d = shape_lattice_doors(seg, door_h)
                doors.append(place_on_wall(d["doors"], e, e.length / 2, z0))
                lattice.append(place_on_wall(d["lattice"], e, e.length / 2, z0))
                frames.append(place_on_wall(d["frames"], e, e.length / 2, z0))
            c0, c1 = xs[bay_count // 2], xs[bay_count // 2 + 1]
            mid = e.length / 2 + (c0 + c1) / 2
            head = door_h - 0.8
            add_double_door(b, "door_main", e, mid, c1 - c0 - 0.3, head, DOOR_RED, z=z0, lattice_color=LATTICE_GOLD)
            frames.append(wall_slab(e, mid - (c1 - c0) / 2, mid + (c1 - c0) / 2, z0 + head, z0 + head + 0.2, 0.2))
            lattice.append(wall_panel(e, mid - (c1 - c0) / 2 + 0.2, mid + (c1 - c0) / 2 - 0.2, z0 + head + 0.3, z0 + door_h - 0.1, 0.08))
            # plaque on the clerestory over the centre bay
            b.add("plaque", wall_slab(e, mid - 2.2, mid + 2.2, skirt_top_z + 0.25, skirt_top_z + 1.55, 0.95), PLAQUE, "sign")
            b.add("plaque_gold", wall_panel(e, mid - 1.8, mid + 1.8, skirt_top_z + 0.5, skirt_top_z + 1.3, 0.98), GOLD, "sign")
        else:
            dado.append(wall_slab(e, 0, e.length, z0, z0 + 1.1, 0.12))
    b.add("wall_dado", merge(dado), DADO, "wall")
    b.add("door_screens", merge(doors), DOOR_RED, "door")
    b.add("door_frames", merge(frames), RED, "structure")
    b.add("lattice_windows", merge(lattice), LATTICE_GOLD, "window")
    return f


def add_double_eave_roof(b, bag, centre, angle, length, width, eave_z, skirt_depth, skirt_rise, upper_eave_z,
                         upper_overhang, ridge_height, upturn=1.1, rib_spacing=0.6):
    """Double-eaved hip-and-gable roof (chongyan xieshan): a skirt roof at `eave_z` over the
    eave rectangle length x width, and a hip-and-gable roof at `upper_eave_z` over the core
    plus `upper_overhang`. Fills the bag; returns the ridge level."""
    skirt = shape_skirt_roof(length, width, skirt_depth, skirt_rise, upturn=upturn, rib_spacing=rib_spacing)
    bag_put(bag, skirt, lambda m: place(m, centre[0], centre[1], eave_z, angle))
    ul, uw = length - 2 * skirt_depth + 2 * upper_overhang, width - 2 * skirt_depth + 2 * upper_overhang
    top = shape_chinese_roof(ul, uw, ridge_height, upturn=upturn, overhang=upper_overhang, ridge_size=0.45,
                             rib_spacing=rib_spacing, n_up=6, n_mid=6, n_corner=4)
    bag_put(bag, top, lambda m: place(m, centre[0], centre[1], upper_eave_z, angle))
    return upper_eave_z + ridge_height


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    centre, length, width, angle = oriented_box(main.polygon)
    plat_h, eave_z, skirt_depth, skirt_rise = 1.2, 6.0, 4.0, 2.0
    upper_eave_z, ridge_h = 9.8, 4.8
    front_dir = ("S", "SE", "SW")

    b.add_zone("platform", main.inset(0.8), 0.0, plat_h, levels=1)
    b.add_zone("colonnade", main.inset(1.5), plat_h, eave_z, levels=1)
    b.add_zone("hall", main.inset(skirt_depth), plat_h, upper_eave_z, levels=1)
    front = face_edge(b.zone("platform"), front_dir)
    add_platform(b, "platform", front, plat_h, steps_width=7.0, steps_run=2.4, steps_n=7)
    hall_front = add_hall_body(b, "hall", "colonnade", front, plat_h, eave_z, upper_eave_z, eave_z + skirt_rise)

    bag = {}
    b.ridge_z = add_double_eave_roof(b, bag, centre, angle, length, width, eave_z, skirt_depth, skirt_rise,
                                     upper_eave_z, 1.9, ridge_h)
    bag_flush(b, bag, STYLES)
    # ridge finial (baoding) and a pair of lanterns under the front eave
    b.add("ridge_finial", merge([cylinder(0.3, 0.4, 10, (centre[0], centre[1], b.ridge_z + 0.5)),
                                 sphere(0.4, (centre[0], centre[1], b.ridge_z + 1.2), 1),
                                 cone(0.16, 0.6, 8, (centre[0], centre[1], b.ridge_z + 1.5))]), GOLD, "ornament")
    col_front = face_edge(b.zone("colonnade"), front_dir)
    lan = [translate(cylinder(0.35, 0.8, 8), *col_front.point(col_front.length / 2 + s * 2.6, eave_z - 2.0, 0.0)) for s in (1, -1)]
    lan += [translate(cylinder(0.03, 0.9, 4), *col_front.point(col_front.length / 2 + s * 2.6, eave_z - 1.25, 0.0)) for s in (1, -1)]
    b.add("lanterns", merge(lan), LANTERN, "sign")
    return b


def run_tests(b):
    for name in ("platform", "steps", "columns", "roof_tiles", "roof_ridges", "roof_gables", "door_main_left", "plaque"):
        assert name in b.parts, name
    lo, hi = b.bounds()
    assert 14.0 < hi[2] < 18.0, f"top {hi[2]:.1f}"
    # two eaves: tiles span from the lower eave to the ridge
    t = b.parts["roof_tiles"].mesh.bounds
    assert t[0][2] < 6.5 and t[1][2] > 14.0
    # the roof oversails the platform on every side
    p = b.parts["platform"].mesh.bounds
    assert t[0][0] < p[0][0] and t[1][0] > p[1][0] and t[0][1] < p[0][1] and t[1][1] > p[1][1]
    # columns stand on the platform
    assert abs(b.parts["column_bases"].mesh.bounds[0][2] - 1.2) < 0.05
    assert len(b.joints) == 2 and b.storey_count == 1
    assert b.triangle_count() < 60000
