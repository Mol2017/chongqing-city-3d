"""Chongqing Great Hall of the People (重庆市人民大礼堂), 1954, 65 m.

Round hall under a three-tier green glazed conical roof with a gold finial (after the Temple of
Heaven), a gate pavilion in front, two colonnaded wings with pavilion towers, a grand stair between
the wings. The mapped circles (r 24.7 m and r 17.1 m) are the lower and the upper drum of the hall.

Composition is laid out in a local frame (x = depth axis from the front to the back, y = lateral)
found from the mapped outline, then rotated into the map frame.
"""
import math

import numpy as np

from cityagent.sdk import *

TILE = hex_color("#387e73")
TILE_RIDGE = hex_color("#2f6763")
BAND = hex_color("#2b6486")
GOLD = hex_color("#d6ae3a")
RED = hex_color("#b12a20")
WALL = hex_color("#e5dabf")
STONE = hex_color("#c8c2b0")
STONE_DARK = hex_color("#aaa594")
RAIL = hex_color("#efece2")
WINDOW = hex_color("#3a2f2d")
DOOR = hex_color("#8c1f18")
TERRACE = hex_color("#b9b4a4")


# ----------------------------------------------------------------------------- frame helpers

def frame_angle(outline, towards):
    """Depth-axis bearing (degrees from +x) of a long building: perpendicular to the long side of
    `outline`, pointing from the outline centroid towards the point `towards`."""
    _, _, _, ang = oriented_box(outline)
    c = outline.centroid
    for a in (ang - 90.0, ang + 90.0):
        if (towards[0] - c.x) * math.cos(math.radians(a)) + (towards[1] - c.y) * math.sin(math.radians(a)) > 0:
            return a
    return ang - 90.0


def local_to_world(deg, x, y):
    """Map a local (x, y) into the map frame for a local frame turned by `deg`."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (x * c - y * s, x * s + y * c)


def shape_rect(deg, x0, y0, x1, y1):
    """Rectangle given by local corners (x0, y0)-(x1, y1) in a frame turned by `deg`; map-frame points, CCW."""
    return [local_to_world(deg, x, y) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]


def place(mesh, deg, x=0.0, y=0.0, z=0.0, turn=0.0):
    """Put a mesh modelled at the local origin at local (x, y, z), turned by `turn`, into the map frame."""
    m = rotate_z(mesh, turn) if turn else mesh
    return rotate_z(translate(m, x, y, z), deg)


# ----------------------------------------------------------------------------- roof shapes

def shape_ribbed_cone_roof(r_eave, r_top, rise, curve=1.4, ribs=72, rib_depth=0.2, steps=6):
    """Conical glazed-tile roof tier (圆攒尖顶): from the eave circle `r_eave` at z=0 up to `r_top` at
    z=`rise`. `curve` > 1 makes the slope concave (flat at the eave, steep at the top); `ribs` tile
    ridges run down the slope, `rib_depth` metres deep at the eave."""
    n = 2 * ribs
    ang = np.linspace(0, 2 * math.pi, n, endpoint=False)
    secs = []
    for i in range(steps + 1):
        t = i / steps
        r = r_eave + (r_top - r_eave) * t
        d = rib_depth * r / r_eave
        rr = np.where(np.arange(n) % 2 == 0, r, r - d)
        secs.append((list(zip(rr * np.cos(ang), rr * np.sin(ang))), rise * t ** curve))
    return loft(secs)


def shape_rect_ring(half_x, half_y, fractions=(0.0, 0.07, 0.18, 0.5, 0.82, 0.93)):
    """Rectangle outline (CCW from the -x,-y corner) with points bunched near the corners."""
    c = [(-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y)]
    out = []
    for k in range(4):
        a, b = np.array(c[k]), np.array(c[(k + 1) % 4])
        out += [tuple(a + (b - a) * f) for f in fractions]
    return out


def shape_curved_hip_roof(length, width, rise, overhang=1.5, curve=1.6, upturn=0.5, top_frac=1.0, steps=6,
                          flare=3.0):
    """Chinese hipped roof with a concave slope and upturned corners, base at z=0, long side along x.
    length == width gives a pyramidal roof (攒尖顶); `top_frac` < 1 stops the slope early and leaves a
    flat top, which makes the skirt roof of a double-eave building (重檐). `upturn` lifts the eave
    corners by that many metres over `flare` metres of eave."""
    hx, hy = length / 2 + overhang, width / 2 + overhang
    short = min(hx, hy)
    secs = []
    for i in range(steps + 1):
        t = top_frac * i / steps
        d = short * min(t, 0.985)
        secs.append((shape_rect_ring(hx - d, hy - d), rise * t ** curve))
    m = loft(secs)
    v = m.vertices.copy()
    t = np.clip(v[:, 2] / rise, 0, 1) ** (1 / curve)
    dist = np.clip((hx - short * t) - np.abs(v[:, 0]), 0, None) + np.clip((hy - short * t) - np.abs(v[:, 1]), 0, None)
    v[:, 2] += upturn * np.clip(1 - dist / flare, 0, 1) ** 2 * (1 - t) ** 3
    m.vertices = v
    return m


def shape_finial(radius, height, sections=16):
    """Gilded roof finial (宝顶): lotus plinth, bulb, neck and spike, standing on z=0."""
    r, h = radius, height
    prof = [(0, 0), (r, 0), (r, 0.10 * h), (0.62 * r, 0.16 * h), (0.80 * r, 0.24 * h), (0.95 * r, 0.34 * h),
            (0.80 * r, 0.45 * h), (0.38 * r, 0.54 * h), (0.50 * r, 0.60 * h), (0.22 * r, 0.68 * h),
            (0.10 * r, 0.80 * h), (0.04 * r, h), (0, h)]
    return revolve(prof, sections=sections)


def shape_ridge_beam(length, height, thickness, end_height):
    """Roof ridge (正脊) along x with a raised ornament (鸱吻) at each end, standing on z=0."""
    parts = [box(length, thickness, height, (0, 0, height / 2))]
    for s in (-1, 1):
        parts.append(box(thickness * 2.2, thickness * 1.3, end_height, (s * (length / 2 - thickness), 0, end_height / 2)))
    return merge(parts)


# ----------------------------------------------------------------------------- colonnades, rails, stairs

def shape_column(radius, height, sections=8, base_ratio=1.35, base_height=0.35):
    """Round column on a low drum base, standing on z=0."""
    return merge(cylinder(radius, height, sections), cylinder(radius * base_ratio, base_height, sections))


def add_ring_colonnade(b, name, center, radius, count, col_radius, z0, z1, color, phase=0.0):
    """Ring of `count` round columns on a circle of `radius` round `center`, from z0 to z1."""
    col = shape_column(col_radius, z1 - z0)
    ms = []
    for k in range(count):
        a = math.radians(phase) + 2 * math.pi * k / count
        ms.append(translate(col, center[0] + radius * math.cos(a), center[1] + radius * math.sin(a), z0))
    return b.add(name, merge(ms), color, "column")


def shape_wall_colonnade(edges, z0, z1, bay, col_radius, out=0.0, sections=8):
    """Columns along walls: one every `bay` metres (evenly re-spaced), from z0 to z1, their axis `out`
    metres in front of the wall."""
    col = shape_column(col_radius, z1 - z0, sections)
    ms = []
    for e in edges:
        n = max(int(round(e.length / bay)), 1)
        for k in range(n + 1):
            p = e.point(k * e.length / n, z0, out)
            ms.append(translate(col, p[0], p[1], p[2]))
    return merge(ms)


def shape_balustrade(p0, p1, z, height=1.1, post_spacing=2.4, thickness=0.18):
    """Stone balustrade between two xy points at level z: posts with caps, a panel and a top rail."""
    p0, p1 = np.asarray(p0[:2], float), np.asarray(p1[:2], float)
    d = p1 - p0
    L = float(np.linalg.norm(d))
    deg = math.degrees(math.atan2(d[1], d[0]))
    mid = (p0 + p1) / 2
    ms = [translate(rotate_z(box(L, thickness, height * 0.62, (0, 0, height * 0.41)), deg), mid[0], mid[1], z),
          translate(rotate_z(box(L, thickness * 1.6, height * 0.1, (0, 0, height * 0.8)), deg), mid[0], mid[1], z)]
    n = max(int(round(L / post_spacing)), 1)
    for k in range(n + 1):
        q = p0 + d * k / n
        ms.append(box(thickness * 1.7, thickness * 1.7, height, (q[0], q[1], z + height / 2)))
    return merge(ms)


def shape_ring_balustrade(center, radius, z, height=1.1, posts=48, thickness=0.18):
    """Circular balustrade of `radius` at level z."""
    ms = []
    pts = [(center[0] + radius * math.cos(2 * math.pi * k / posts), center[1] + radius * math.sin(2 * math.pi * k / posts))
           for k in range(posts)]
    for k in range(posts):
        ms.append(shape_balustrade(pts[k], pts[(k + 1) % posts], z, height, post_spacing=1e9, thickness=thickness))
    return merge(ms)


def shape_stair_flight(width, run, rise, steps):
    """Solid flight of `steps` steps climbing in +x from (0, z=0) to (run, z=rise), centred on y=0."""
    ms = []
    for i in range(steps):
        h = (i + 1) * rise / steps
        ms.append(box(run / steps, width, h, ((i + 0.5) * run / steps, 0, h / 2)))
    return merge(ms)


def add_grand_stairs(b, deg, x_foot, x_top, y_mid, width, rise, flights, steps_per_flight, landing,
                     cheek_width, stone, rail):
    """Grand stair in a court: `flights` flights climbing in local +x from x_foot (z=0) to x_top
    (z=rise) with landings of `landing` metres, stepped cheek terraces of `cheek_width` each side and
    balustrades on the cheeks. Adds stairs_main, platform_cheeks, balustrade_stairs."""
    run = (x_top - x_foot - landing * (flights - 1)) / flights
    stairs, cheeks, rails = [], [], []
    x = x_foot
    for f in range(flights):
        z0, z1 = f * rise / flights, (f + 1) * rise / flights
        fl = shape_stair_flight(width, run, z1 - z0, steps_per_flight)
        stairs.append(place(fl, deg, x, y_mid, z0))
        x_end = x_top if f == flights - 1 else x + run + landing
        if z0 > 0:
            stairs.append(place(box(x_end - x, width, z0, ((x_end - x) / 2, 0, z0 / 2)), deg, x, y_mid))
        if f < flights - 1:
            stairs.append(place(box(landing, width, z1 - z0, (run + landing / 2, 0, (z1 - z0) / 2)), deg, x, y_mid, z0))
        for s in (-1, 1):
            yc = y_mid + s * (width / 2 + cheek_width / 2)
            cheeks.append(place(box(x_end - x, cheek_width, z1, ((x_end - x) / 2, 0, z1 / 2)), deg, x, yc))
            for yy in (yc - s * (cheek_width / 2 - 0.2), yc + s * (cheek_width / 2 - 0.2)):
                rails.append(shape_balustrade(local_to_world(deg, x + 0.2, yy), local_to_world(deg, x_end - 0.2, yy), z1))
            rails.append(shape_balustrade(local_to_world(deg, x + 0.2, yc - cheek_width / 2 + 0.2),
                                          local_to_world(deg, x + 0.2, yc + cheek_width / 2 - 0.2), z1))
        x = x_end
    b.add("stairs_main", merge(stairs), stone, "ground")
    b.add("platform_cheeks", merge(cheeks), stone, "structure")
    b.add("balustrade_stairs", merge(rails), rail, "ornament")


# ----------------------------------------------------------------------------- pavilions

def add_pavilion_tower(b, name, center, size_x, size_y, deg, base_h, upper_h, roof_rise, finial_h,
                       cols_per_side=3, colors=None):
    """Square pavilion tower with a double-eave pyramidal roof (重檐攒尖): a body `base_h` tall, a skirt
    roof, a set-back upper storey `upper_h` tall with columns, a curved pyramidal roof and a finial.
    `deg` is the bearing of its local x axis. Adds <name>_wall/_columns/_windows/_band/_roof/_finial."""
    c = dict(wall=WALL, column=RED, window=WINDOW, band=BAND, roof=TILE, finial=GOLD)
    c.update(colors or {})
    cx, cy = center
    lower = Zone(name, Polygon([(cx + x, cy + y) for x, y in
                                (local_to_world(deg, sx * size_x / 2, sy * size_y / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)))]), 0, base_h)
    inset = min(size_x, size_y) * 0.11
    upper = Zone(name + "_up", lower.inset(inset), base_h, base_h + upper_h)
    walls = [extrude(lower.polygon, base_h), extrude(upper.polygon, upper_h + 0.6, base_h - 0.5)]
    wins, bands = [], []
    for e in lower.edges():
        bay = e.length / cols_per_side
        nrow = max(int(base_h // 4.2), 1)
        for r in range(nrow):
            z0 = r * base_h / nrow
            for k in range(cols_per_side):
                wins.append(wall_panel(e, k * bay + bay * 0.22, (k + 1) * bay - bay * 0.22, z0 + 1.1, z0 + base_h / nrow - 0.9, 0.08))
        bands.append(wall_slab(e, 0, e.length, base_h - 0.8, base_h, 0.15))
    for e in upper.edges():
        bay = e.length / cols_per_side
        for k in range(cols_per_side):
            wins.append(wall_panel(e, k * bay + bay * 0.2, (k + 1) * bay - bay * 0.2, base_h + 1.2, base_h + upper_h - 1.0, 0.08))
        bands.append(wall_slab(e, 0, e.length, base_h + upper_h - 0.9, base_h + upper_h, 0.2))
    cols = [shape_wall_colonnade(lower.edges(), 0, base_h - 0.8, size_x / cols_per_side, 0.32, 0.12),
            shape_wall_colonnade(upper.edges(), base_h + 0.6, base_h + upper_h - 0.9, (size_x - 2 * inset) / cols_per_side, 0.28, 0.3)]
    skirt = shape_curved_hip_roof(size_x, size_y, upper_h * 0.55, overhang=1.3, top_frac=0.42, upturn=0.5)
    top = shape_curved_hip_roof(size_x - 2 * inset, size_y - 2 * inset, roof_rise, overhang=1.6, curve=1.5, upturn=0.7)
    roofs = [translate(rotate_z(skirt, deg), cx, cy, base_h), translate(rotate_z(top, deg), cx, cy, base_h + upper_h)]
    b.add(name + "_wall", merge(walls), c["wall"], "wall")
    b.add(name + "_windows", merge(wins), c["window"], "window")
    b.add(name + "_columns", merge(cols), c["column"], "column")
    b.add(name + "_band", merge(bands), c["band"], "ornament")
    b.add(name + "_roof", merge(roofs), c["roof"], "roof")
    b.add(name + "_finial", translate(shape_finial(0.55, finial_h, 10), cx, cy, base_h + upper_h + roof_rise - 0.5), c["finial"], "ornament")
    return base_h + upper_h + roof_rise - 0.5 + finial_h


def add_gate_pavilion(b, name, deg, x_front, x_back, y0, y1, z_floor, z_eave1, upper_h, roof_rise, bays,
                      colors=None):
    """Gate tower (门楼) in front of a block: a ground colonnade from z_floor to z_eave1 standing in
    front of the wall at local x_front, a skirt roof, an upper colonnaded storey `upper_h` tall and a
    double-eave curved hip roof with a ridge. y0..y1 is its width in the local frame turned by `deg`.
    Adds <name>_wall/_columns/_windows/_band/_roof/_ridge."""
    c = dict(wall=WALL, column=RED, window=WINDOW, band=BAND, roof=TILE, ridge=TILE_RIDGE)
    c.update(colors or {})
    width, depth = y1 - y0, x_back - x_front
    ym, xm = (y0 + y1) / 2, (x_front + x_back) / 2
    body = Zone(name, Polygon(shape_rect(deg, x_front - 1.2, y0, x_back, y1)), z_floor, z_eave1)
    upper = Zone(name + "_up", Polygon(shape_rect(deg, x_front + 0.3, y0 + 1.5, x_back - 1.5, y1 - 1.5)), z_eave1, z_eave1 + upper_h)
    front = max(body.edges(), key=lambda e: -(e.normal[0] * math.cos(math.radians(deg)) + e.normal[1] * math.sin(math.radians(deg))))
    front_up = max(upper.edges(), key=lambda e: -(e.normal[0] * math.cos(math.radians(deg)) + e.normal[1] * math.sin(math.radians(deg))))
    walls = [extrude(body.polygon, z_eave1 - z_floor, z_floor), extrude(upper.polygon, upper_h + 0.5, z_eave1 - 0.5)]
    cols = [shape_wall_colonnade([front], z_floor, z_eave1 - 1.0, front.length / bays, 0.5, 0.9),
            shape_wall_colonnade(upper.edges(), z_eave1 + 0.7, z_eave1 + upper_h - 1.0, front_up.length / bays, 0.38, 0.45)]
    wins, bands = [], []
    bay = front.length / bays
    for k in range(bays):
        if abs(k - (bays - 1) / 2) > 1.1:
            wins.append(wall_panel(front, k * bay + bay * 0.2, (k + 1) * bay - bay * 0.2, z_floor + 0.9, z_eave1 - 2.0, 0.08))
    for e in body.edges():
        bands.append(wall_slab(e, 0, e.length, z_eave1 - 1.0, z_eave1, 0.25))
    for e in upper.edges():
        nb = max(int(round(e.length / (front_up.length / bays))), 1)
        for k in range(nb):
            bw = e.length / nb
            wins.append(wall_panel(e, k * bw + bw * 0.18, (k + 1) * bw - bw * 0.18, z_eave1 + 1.3, z_eave1 + upper_h - 1.3, 0.08))
        bands.append(wall_slab(e, 0, e.length, z_eave1 + upper_h - 1.0, z_eave1 + upper_h, 0.25))
    # the roof shapes are long along x; the pavilion is long along local y, hence turn=90
    skirt = shape_curved_hip_roof(width, depth + 1.2, upper_h * 0.5, overhang=1.8, top_frac=0.4, upturn=0.7)
    top = shape_curved_hip_roof(width - 3.0, depth - 1.8, roof_rise, overhang=2.2, curve=1.5, upturn=0.9)
    roofs = [place(skirt, deg, xm - 0.6, ym, z_eave1, turn=90), place(top, deg, xm - 0.6, ym, z_eave1 + upper_h, turn=90)]
    ridge_len = (width - 3.0 + 4.4) - (depth - 1.8 + 4.4) * 0.985
    ridge = place(shape_ridge_beam(ridge_len + 1.0, 0.9, 0.45, 2.0), deg, xm - 0.6, ym, z_eave1 + upper_h + roof_rise - 0.45, turn=90)
    b.add(name + "_wall", merge(walls), c["wall"], "wall")
    b.add(name + "_windows", merge(wins), c["window"], "window")
    b.add(name + "_columns", merge(cols), c["column"], "column")
    b.add(name + "_band", merge(bands), c["band"], "ornament")
    b.add(name + "_roof", merge(roofs), c["roof"], "roof")
    b.add(name + "_ridge", ridge, c["ridge"], "ornament")
    return front


def add_gallery_wing(b, name, zone_name, roof_rect, deg, roof_rise, bay, stone_h, colors=None):
    """Colonnaded gallery wing (柱廊楼) on a zone: stone ground storey, red columns at `bay` metres on
    every wall from the first floor to the eave, white balustrade band at each gallery floor, dark
    windows, painted beam band under the eave and a curved hip roof over the local rectangle
    `roof_rect` = (x0, y0, x1, y1) of the frame turned by `deg`.
    Adds <name>_wall/_base/_windows/_columns/_rails/_band/_roof/_ridge."""
    c = dict(wall=WALL, stone=STONE, column=RED, window=WINDOW, band=BAND, roof=TILE, rail=RAIL, ridge=TILE_RIDGE)
    c.update(colors or {})
    z = b.zone(zone_name)
    edges = z.edges(min_length=3.0)
    b.mass(zone_name, c["wall"], name=name + "_wall")
    b.add(name + "_base", merge([wall_slab(e, 0, e.length, 0, stone_h, 0.3) for e in edges]), c["stone"], "wall")
    b.window_grid(zone_name, c["window"], bay=bay, width=bay * 0.5, name=name + "_windows", sill=1.0, head=0.9, edges=edges)
    b.add(name + "_columns", shape_wall_colonnade(edges, stone_h, z.top - 1.0, bay, 0.3, 0.25), c["column"], "column")
    rails = [wall_slab(e, 0, e.length, s.z0, s.z0 + 1.0, 0.22) for e in edges for s in z.storeys[1:]]
    b.add(name + "_rails", merge(rails), c["rail"], "balcony")
    b.add(name + "_band", merge([wall_slab(e, 0, e.length, z.top - 1.0, z.top, 0.3) for e in edges]), c["band"], "ornament")
    x0, y0, x1, y1 = roof_rect
    long_y = (y1 - y0) >= (x1 - x0)
    L, W = max(x1 - x0, y1 - y0), min(x1 - x0, y1 - y0)
    roof = shape_curved_hip_roof(L, W, roof_rise, overhang=1.6, curve=1.5, upturn=0.6)
    b.add(name + "_roof", place(roof, deg, (x0 + x1) / 2, (y0 + y1) / 2, z.top, turn=90 if long_y else 0), c["roof"], "roof")
    ridge = shape_ridge_beam(L - W + 1.5, 0.6, 0.35, 1.4)
    b.add(name + "_ridge", place(ridge, deg, (x0 + x1) / 2, (y0 + y1) / 2, z.top + roof_rise - 0.35, turn=90 if long_y else 0), c["ridge"], "ornament")


# ----------------------------------------------------------------------------- the round hall

def add_drum_tier(b, name, center, radius, z0, z1, band_h, facets, wall, window, column, band, gold,
                  col_radius=0.5, window_rows=1, phase=0.0):
    """One drum of a round hall as a `facets`-sided prism: wall, one window per facet in
    `window_rows` rows, a column on every vertex and a painted beam band `band_h` tall with a gold
    line under the eave at z1. Adds hall_drum_<name>, hall_windows_<name>, hall_columns_<name>,
    hall_band_<name>."""
    pts = ring(radius, n=facets, center=center, rotation=math.radians(phase))
    z = b.add_zone("drum_" + name, pts, z0, z1, levels=1)
    b.add("hall_drum_" + name, extrude(z.polygon, z1 - z0, z0), wall, "wall")
    rows = [Storey(f"r{i}", z0 + i * (z1 - band_h - z0) / window_rows, z0 + (i + 1) * (z1 - band_h - z0) / window_rows)
            for i in range(window_rows)]
    edges = z.edges(min_length=0.5, simplify=0)
    L = edges[0].length
    b.window_grid("drum_" + name, window, bay=L, width=L * 0.52, name="hall_windows_" + name, sill=0.9, head=0.8,
                  storeys=rows, edges=edges, margin=0.0)
    add_ring_colonnade(b, "hall_columns_" + name, center, radius + col_radius * 0.5, facets, col_radius, z0, z1 - band_h, column, phase)
    bandm = merge(translate(cylinder(radius + col_radius * 1.1, band_h, 72), center[0], center[1], z1 - band_h),
                  translate(cylinder(radius + col_radius * 1.3, band_h * 0.14, 72), center[0], center[1], z1 - band_h * 0.6))
    b.add("hall_band_" + name, bandm, band, "ornament")
    b.add("hall_bandline_" + name, translate(cylinder(radius + col_radius * 1.35, band_h * 0.1, 72), center[0], center[1], z1 - band_h * 0.25), gold, "ornament")
    return z


def add_tiered_cone_roof(b, center, tiers, finial_radius, finial_height, tile, gold, ribs=72):
    """Tiered conical glazed roof of a round hall. `tiers` is a list of (z_eave, r_eave, r_top, rise);
    the last tier runs to the apex and carries the finial. Adds hall_roof_tier<i> and hall_finial."""
    top = 0.0
    for i, (z_eave, r_eave, r_top, rise) in enumerate(tiers, 1):
        last = i == len(tiers)
        m = shape_ribbed_cone_roof(r_eave, r_top, rise, curve=1.3 if last else 1.5, ribs=ribs, steps=8 if last else 5)
        b.add(f"hall_roof_tier{i}", translate(m, center[0], center[1], z_eave), tile, "roof")
        rim = np.asarray(ring(r_eave-.06, n=144, center=center))
        b.add(f"illuminated_eave_{i}", tube(np.column_stack([np.vstack([rim,rim[0]]),
              np.full(len(rim)+1,z_eave+.045)]), .115, 8), hex_color("#d7c9a4"), "ornament")
        top = z_eave + rise
    b.add("hall_finial", translate(shape_finial(finial_radius, finial_height), center[0], center[1], top - 0.3), gold, "ornament")
    return top - 0.3 + finial_height


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    fill = b.zone("fill1")
    hall = b.zone("part1")
    hc = (hall.polygon.centroid.x, hall.polygon.centroid.y)
    r_low = math.sqrt(hall.polygon.area / math.pi)
    r_top = math.sqrt(b.zone("part2").polygon.area / math.pi)
    r_mid = (r_low + r_top) / 2 + 0.1
    deg = frame_angle(fill.polygon, hc)

    # local extents of the mapped outline
    loc = np.array([local_to_world(-deg, x, y) for x, y in fill.polygon.exterior.coords])
    hx, hy = local_to_world(-deg, *hc)
    x_wing0 = loc[:, 0].min()                      # front face of the wings
    x_back = loc[:, 0].max()                       # back of the central block
    y_s, y_n = loc[:, 1].min(), loc[:, 1].max()    # wing tips
    front_pts = loc[np.abs(loc[:, 0] - x_wing0) < 1.0]
    court = sorted(front_pts[:, 1])                # y of the wing front corners: tip, inner, inner, tip
    y_court0, y_court1 = court[1], court[2]
    x_front = float(np.median(loc[(loc[:, 0] > x_wing0 + 3) & (loc[:, 0] < hx - r_low), 0]))   # front wall of the block
    blk = loc[loc[:, 0] > hx]
    y_blk0, y_blk1 = blk[:, 1].min(), blk[:, 1].max()
    y_mid = (y_court0 + y_court1) / 2
    wing_depth = x_front - x_wing0

    H_PLAT = 5.0          # platform / hall floor level above the forecourt
    H_BLOCK = fill.top    # eave of wings and central block
    Z_TERR = H_BLOCK + 2.2

    # ---- stepped platform and grand stair in the court between the wings
    stair_w = (y_court1 - y_court0) - 9.0
    land_x0 = x_front - 4.5
    b.add("platform_base", place(box(4.5 + 1.0, y_court1 - y_court0, H_PLAT, (0, 0, H_PLAT / 2)), deg, land_x0 + 2.75, y_mid), STONE, "structure")
    add_grand_stairs(b, deg, x_wing0 - 6.0, land_x0, y_mid, stair_w, H_PLAT, flights=3, steps_per_flight=10, landing=2.0,
                     cheek_width=4.5, stone=STONE_DARK, rail=RAIL)

    # ---- central block round the hall
    central = b.add_zone("central", shape_rect(deg, x_front, y_blk0, x_back, y_blk1), 0, H_BLOCK, levels=3)
    b.mass("central", WALL)
    ce = central.edges()
    b.add("central_base", merge([wall_slab(e, 0, e.length, 0, H_PLAT, 0.35) for e in ce]), STONE, "wall")
    b.window_grid("central", WINDOW, bay=4.6, width=2.2, name="central_windows", sill=1.0, head=0.9, storeys=central.storeys[1:])
    b.add("central_columns", shape_wall_colonnade(ce, H_PLAT, H_BLOCK - 1.0, 4.6, 0.32, 0.2), RED, "column")
    b.add("central_band", merge([wall_slab(e, 0, e.length, H_BLOCK - 1.0, H_BLOCK, 0.3) for e in ce]), BAND, "ornament")
    b.add("central_skirt_roof", hip_roof(central.polygon, Z_TERR - H_BLOCK, H_BLOCK, overhang=1.5, ridge_inset=4.5), TILE, "roof")
    terr = Polygon(shape_rect(deg, x_front + 3.2, y_blk0 + 3.2, x_back - 3.2, y_blk1 - 3.2))
    b.add("central_terrace", extrude(terr, 0.15, Z_TERR - 0.05), TERRACE, "floor")
    tp = list(terr.exterior.coords)[:-1]
    b.add("balustrade_terrace", merge([shape_balustrade(tp[k], tp[(k + 1) % 4], Z_TERR) for k in range(4)]), RAIL, "ornament")

    # ---- the round hall: three drums, three roof tiers, finial
    Z1, Z2, Z3 = 31.5, 40.2, b.zone("part2").top + 0.2
    add_drum_tier(b, "low", hc, r_low, Z_TERR, Z1, 1.7, 36, WALL, WINDOW, RED, BAND, GOLD, col_radius=0.55, window_rows=2)
    add_drum_tier(b, "mid", hc, r_mid, hall.top, Z2, 1.3, 36, WALL, WINDOW, RED, BAND, GOLD, col_radius=0.42)
    add_drum_tier(b, "top", hc, r_top, Z2, Z3, 1.2, 36, WALL, WINDOW, RED, BAND, GOLD, col_radius=0.36)
    b.add("hall_core", translate(cylinder(r_low - 0.5, hall.top - 0.5, 36), hc[0], hc[1], 0.0), WALL, "wall")
    b.add("balustrade_hall", shape_ring_balustrade(hc, r_low + 3.6, Z_TERR, posts=60), RAIL, "ornament")
    top = add_tiered_cone_roof(b, hc, [(Z1, r_low + 2.7, r_mid + 0.3, 4.8), (Z2, r_mid + 2.4, r_top + 0.3, 4.4),
                                       (Z3, r_top + 2.3, 1.9, 10.9)], 2.3, 6.2, TILE, GOLD)

    # ---- gate pavilion in front of the hall, with the main doors
    gate_w = stair_w + 2.0
    front = add_gate_pavilion(b, "gate", deg, x_front, x_front + 13.0, y_mid - gate_w / 2, y_mid + gate_w / 2,
                              H_PLAT, H_BLOCK + 0.5, 6.5, 6.5, bays=9)
    # Dark lattice set inside the red portico bays, with paired transoms and a painted eave.
    bay = front.length / 9
    lattice, gilding, brackets = [], [], []
    for col in range(9):
        u = (col+.5)*bay
        if abs(col-4)>1:
            for d in (-.20,0,.20):
                lattice.append(wall_slab(front,u+bay*d-.045,u+bay*d+.045,6.0,12.55,.14))
            for z in (8.3,10.75,12.3):
                lattice.append(wall_slab(front,u-bay*.315,u+bay*.315,z,z+.075,.14))
        for x in (-.29,.29):
            axis = u+x*bay
            for j in range(3):
                brackets.append(wall_slab(front,axis-.14-.07*j,axis+.14+.07*j,
                                          13.02+.19*j,13.22+.19*j,.30+.17*j))
        gilding.append(wall_slab(front,u-bay*.43,u+bay*.43,13.71,13.80,.35))
    b.add("entry_lattice",merge(lattice),hex_color("#57372e"),"ornament")
    b.add("entry_brackets",merge(brackets),hex_color("#548779"),"ornament")
    b.add("entry_brass_line",merge(gilding),GOLD,"ornament")
    dw, dh = 1.9, 5.2
    um = front.length / 2
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(front, um + (sgn - 1) / 2 * dw, um + (sgn + 1) / 2 * dw, H_PLAT, H_PLAT + dh, 0.12)
        b.add(f"door_main_{side}", leaf, DOOR, "door")
        b.joint(f"door_main_{side}_hinge", "revolute", f"door_main_{side}", front.point(um + sgn * dw, H_PLAT, 0.06), (0, 0, 1),
                0.0, 1.4)

    # ---- wings with inner and end pavilion towers
    tower_len = min(wing_depth * 0.92, 13.0)
    xw = (x_wing0 + x_front) / 2
    for nm, y_in, y_tip, y_blk in (("s", y_court0, y_s, y_blk0), ("n", y_court1, y_n, y_blk1)):
        sgn = 1 if y_tip > y_in else -1
        y_join = (y_in + y_blk) / 2                       # inner tower sits where the wing meets the block
        y_end = y_tip - sgn * tower_len / 2
        lo, hi = sorted((y_blk, y_tip))
        b.add_zone("wing_" + nm, shape_rect(deg, x_wing0, lo, x_front, hi), 0, H_BLOCK, levels=3)
        r0, r1 = sorted((y_join + sgn * tower_len / 2 - sgn * 1.0, y_end - sgn * tower_len / 2 + sgn * 1.0))
        add_gallery_wing(b, "wing_" + nm, "wing_" + nm, (x_wing0, r0, x_front, r1), deg, 4.6, 4.0, 4.5)
        for tn, yc, bh in (("inner", y_join, H_BLOCK + 4.0), ("end", y_end, H_BLOCK + 2.5)):
            add_pavilion_tower(b, f"tower_{nm}_{tn}", local_to_world(deg, xw, yc), wing_depth + 0.8, tower_len, deg,
                               bh, 4.6, 5.6, 2.2)
    b.hall_top = top
    return b


def run_tests(b):
    top = b.bounds()[1][2]
    assert abs(top - 65.0) < 1.0, f"finial tip should be at 65 m, is {top:.1f}"
    for n in ("hall_roof_tier1", "hall_roof_tier2", "hall_roof_tier3", "hall_finial", "gate_roof", "stairs_main"):
        assert n in b.parts, n
    # the three roof tiers step inwards and upwards
    r = [float(np.ptp(b.parts[f"hall_roof_tier{i}"].mesh.bounds[:, 0])) / 2 for i in (1, 2, 3)]
    z = [float(b.parts[f"hall_roof_tier{i}"].mesh.bounds[0][2]) for i in (1, 2, 3)]
    assert r[0] > r[1] > r[2] and z[0] < z[1] < z[2], (r, z)
    # the hall sits on the mapped circle
    c = b.zone("part1").polygon.centroid
    m = b.parts["hall_roof_tier3"].mesh.bounds
    assert abs((m[0][0] + m[1][0]) / 2 - c.x) < 0.5 and abs((m[0][1] + m[1][1]) / 2 - c.y) < 0.5
    # wings stay low
    assert b.parts["wing_s_roof"].mesh.bounds[1][2] < 22 and b.parts["tower_s_end_roof"].mesh.bounds[1][2] < 32
    assert len(b.joints) == 2
