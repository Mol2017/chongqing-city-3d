"""千佛寺 (Qianfo Temple), Danzishi: Buddhist temple on an irregular mapped outline, upper eave about 18 m, finial about 25 m.

The outline becomes a two-storey podium with a tiled pent eave and a balustraded terrace; the halls
stand on the largest rectangles that fit inside it: a double-eave main hall (大雄宝殿), a single-eave
side hall and a small pavilion. The layout of the halls is an assumption (see facts.json).
"""
import math

import numpy as np

from cityagent.sdk import *

WALL = hex_color("#d9a13c")
RED = hex_color("#9f2b22")
TILE = hex_color("#50565a")
RIDGE = hex_color("#8b8f8c")
BAND = hex_color("#2c5f6e")
STONE = hex_color("#bdb6a4")
RAIL = hex_color("#d9d5c8")
LATTICE = hex_color("#6e2a20")
WINDOW = hex_color("#3b2c28")
GOLD = hex_color("#d1a93a")
TERRACE = hex_color("#a9a497")


# ----------------------------------------------------------------------------- frame helpers

def long_edge_angle(poly):
    """Bearing (degrees, folded into -45..45) of the longest edge of a polygon: the building's grid."""
    pts = np.asarray(poly.exterior.coords)[:, :2]
    d = pts[1:] - pts[:-1]
    k = int(np.argmax(np.linalg.norm(d, axis=1)))
    a = math.degrees(math.atan2(d[k][1], d[k][0]))
    while a > 45:
        a -= 90
    while a <= -45:
        a += 90
    return a


def local_to_world(deg, x, y):
    """Map a local (x, y) into the map frame for a local frame turned by `deg`."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (x * c - y * s, x * s + y * c)


def shape_rect(center, size_x, size_y, deg):
    """Rectangle size_x (along bearing `deg`) by size_y centred on `center`; map-frame points, CCW."""
    out = []
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        x, y = local_to_world(deg, sx * size_x / 2, sy * size_y / 2)
        out.append((center[0] + x, center[1] + y))
    return out


def largest_inscribed_rect(poly, deg, step=1.0, max_aspect=2.6):
    """Largest rectangle with sides along bearing `deg` / `deg`+90 that fits inside a polygon.
    Scan-line search (rows every `step` metres), checked against the polygon and shrunk if needed.
    Returns (center_xy, size_along_deg, size_across) in the map frame."""
    loc = affinity.rotate(poly, -deg, origin=(0, 0))
    x0, y0, x1, y1 = loc.bounds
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
    best = (0.0, None)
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
    for _ in range(12):                       # shrink until it really fits
        r = Polygon([(cx - w / 2, cy - h / 2), (cx + w / 2, cy - h / 2), (cx + w / 2, cy + h / 2), (cx - w / 2, cy + h / 2)])
        if loc.contains(r):
            break
        w, h = w * 0.95, h * 0.95
    return local_to_world(deg, cx, cy), w, h


# ----------------------------------------------------------------------------- roofs, columns, rails

def shape_rect_ring(half_x, half_y, fractions=(0.0, 0.07, 0.18, 0.5, 0.82, 0.93)):
    """Rectangle outline (CCW from the -x,-y corner) with points bunched near the corners."""
    c = [(-half_x, -half_y), (half_x, -half_y), (half_x, half_y), (-half_x, half_y)]
    out = []
    for k in range(4):
        a, b = np.array(c[k]), np.array(c[(k + 1) % 4])
        out += [tuple(a + (b - a) * f) for f in fractions]
    return out


def shape_curved_hip_roof(length, width, rise, overhang=1.5, curve=1.6, upturn=0.5, top_frac=1.0, steps=6, flare=3.0):
    """Chinese hipped roof with a concave slope and upturned corners, base at z=0, long side along x.
    length == width gives a pyramidal roof (攒尖顶); `top_frac` < 1 stops the slope early and leaves a
    flat top (the skirt roof of a double-eave hall). `upturn` lifts the eave corners over `flare` m."""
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


def shape_ridge_beam(length, height, thickness, end_height):
    """Roof ridge (正脊) along x with a raised ornament (鸱吻) at each end, standing on z=0."""
    parts = [box(length, thickness, height, (0, 0, height / 2))]
    for s in (-1, 1):
        parts.append(box(thickness * 2.2, thickness * 1.3, end_height, (s * (length / 2 - thickness), 0, end_height / 2)))
    return merge(parts)


def shape_column(radius, height, sections=8, base_ratio=1.35, base_height=0.35):
    """Round column on a low drum base, standing on z=0."""
    return merge(cylinder(radius, height, sections), cylinder(radius * base_ratio, base_height, sections))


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
    """Stone balustrade between two xy points at level z: posts, a panel and a top rail."""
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


# ----------------------------------------------------------------------------- temple elements

def add_temple_hall(b, name, center, length, width, deg, z0, column_h, roof_rise, upper_h=0.0, bay=3.6,
                    front_sign=1, plinth_h=0.9, finial_h=1.5, colors=None):
    """Temple hall on a `length` x `width` rectangle (long side along bearing `deg`) standing on z0:
    stone plinth, red columns round a gallery, wall behind, lattice doors on the front long side
    (`front_sign` = +1 / -1 picks which), painted beam band, curved hip roof with ridge and finial.
    `upper_h` > 0 adds a skirt roof and an upper storey (double eave, 重檐).
    Adds <name>_plinth/_wall/_columns/_doors/_band/_roof/_ridge/_finial. Returns the top height."""
    c = dict(wall=WALL, column=RED, door=LATTICE, band=BAND, roof=TILE, ridge=RIDGE, stone=STONE, finial=GOLD)
    c.update(colors or {})
    cx, cy = center
    zf = z0 + plinth_h
    gallery = min(1.8, width * 0.14)
    outer = Zone(name, Polygon(shape_rect(center, length, width, deg)), zf, zf + column_h)
    inner = Zone(name + "_in", Polygon(shape_rect(center, length - 2 * gallery, width - 2 * gallery, deg)), zf, zf + column_h)
    b.add(name + "_plinth", extrude(Polygon(shape_rect(center, length + 1.6, width + 1.6, deg)), plinth_h, z0), c["stone"], "structure")
    walls = [extrude(inner.polygon, column_h, zf)]
    cols = [shape_wall_colonnade(outer.edges(), zf, zf + column_h - 0.8, bay, 0.26, -0.3)]
    bands = [wall_slab(e, 0, e.length, zf + column_h - 0.8, zf + column_h, 0.05, inset=0.5) for e in outer.edges()]
    fx, fy = local_to_world(deg, 0, -front_sign)
    front = max(inner.edges(), key=lambda e: e.normal[0] * fx + e.normal[1] * fy)
    n = max(int(round(front.length / bay)), 1)
    doors = []
    for k in range(n):
        bw = front.length / n
        doors.append(wall_panel(front, k * bw + bw * 0.14, (k + 1) * bw - bw * 0.14, zf + 0.15, zf + column_h - 1.5, 0.07))
    z_eave = zf + column_h
    roofs = []
    if upper_h > 0:
        roofs.append(shape_curved_hip_roof(length, width, upper_h * 0.6, overhang=1.5, top_frac=0.4, upturn=0.6))
        up = Zone(name + "_up", Polygon(shape_rect(center, length - 2 * gallery - 0.6, width - 2 * gallery - 0.6, deg)), z_eave, z_eave + upper_h)
        walls.append(extrude(up.polygon, upper_h + 0.4, z_eave - 0.4))
        cols.append(shape_wall_colonnade(up.edges(), z_eave + 0.5, z_eave + upper_h - 0.7, bay, 0.2, 0.15))
        bands += [wall_slab(e, 0, e.length, z_eave + upper_h - 0.7, z_eave + upper_h, 0.2) for e in up.edges()]
        top_l, top_w, z_top = length - 2 * gallery - 0.6, width - 2 * gallery - 0.6, z_eave + upper_h
        roofs = [translate(rotate_z(roofs[0], deg), cx, cy, z_eave)]
    else:
        top_l, top_w, z_top = length, width, z_eave
    top = shape_curved_hip_roof(top_l, top_w, roof_rise, overhang=1.7, curve=1.5, upturn=0.8)
    roofs.append(translate(rotate_z(top, deg), cx, cy, z_top))
    b.add(name + "_wall", merge(walls), c["wall"], "wall")
    b.add(name + "_columns", merge(cols), c["column"], "column")
    b.add(name + "_doors", merge(doors), c["door"], "door")
    b.add(name + "_band", merge(bands), c["band"], "ornament")
    b.add(name + "_roof", merge(roofs), c["roof"], "roof")
    ridge_len = max(top_l - top_w, 0.0) + 2.0
    b.add(name + "_ridge", translate(rotate_z(shape_ridge_beam(ridge_len, 0.6, 0.35, 1.3), deg), cx, cy, z_top + roof_rise - 0.3),
          c["ridge"], "ornament")
    fin = merge(sphere(0.42, (0, 0, 0.5), 1), cylinder(0.14, finial_h, 8), cone(0.2, finial_h * 0.3, 8, (0, 0, finial_h * 0.7)))
    b.add(name + "_finial", translate(fin, cx, cy, z_top + roof_rise + 0.2), c["finial"], "ornament")
    return z_top + roof_rise + 0.2 + finial_h


def add_temple_podium(b, zone_name, z_top, storeys, wall, stone, window, column, band, tile, terrace, rail,
                      bay=3.6, eave_rise=1.5, rail_inset=2.6):
    """Podium of a hillside temple on a zone outline: wall with a stone base, lattice windows,
    pilaster columns, painted band, a tiled pent eave round the top and a balustraded terrace.
    Adds podium_wall/_base/_windows/_columns/_band/_eave, terrace_floor, balustrade_terrace.
    Returns the terrace level."""
    z = b.zone(zone_name)
    b.add("podium_wall", extrude(z.polygon, z_top), wall, "wall")
    edges = z.edges(min_length=3.0)
    b.add("podium_base", merge([wall_slab(e, 0, e.length, 0, 1.4, 0.25) for e in edges]), stone, "wall")
    b.window_grid(zone_name, window, bay=bay, width=bay * 0.42, name="podium_windows", sill=1.6, head=1.0, storeys=storeys, edges=edges)
    b.add("podium_columns", shape_wall_colonnade(edges, 1.4, z_top - 0.8, bay, 0.24, 0.12), column, "column")
    b.add("podium_band", merge([wall_slab(e, 0, e.length, z_top - 0.8, z_top, 0.25) for e in edges]), band, "ornament")
    b.add("podium_eave", hip_roof(z.polygon, eave_rise, z_top, overhang=1.2, ridge_inset=rail_inset), tile, "roof")
    z_terr = z_top + eave_rise
    tp = z.inset(rail_inset - 1.2 + 0.4)
    b.add("terrace_floor", extrude(tp, 0.12, z_terr - 0.02), terrace, "floor")
    pts = list(tp.simplify(0.5).exterior.coords)
    b.add("balustrade_terrace", merge([shape_balustrade(pts[k], pts[k + 1], z_terr) for k in range(len(pts) - 1)]), rail, "ornament")
    return z_terr


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    deg = long_edge_angle(z.polygon)
    z_pod = z.storeys[1].z1
    z_terr = add_temple_podium(b, "main", z_pod, z.storeys[:2], WALL, STONE, WINDOW, RED, BAND, TILE, TERRACE, RAIL)

    # main hall on the largest rectangle that fits, long side along the longest map edge
    room = z.inset(3.2)
    c1, w1, h1 = largest_inscribed_rect(room, deg)
    long_deg = deg if w1 >= h1 else deg + 90
    L1, W1 = max(w1, h1), min(w1, h1)
    # front = the long side that looks towards the river (south-west)
    fx, fy = local_to_world(long_deg, 0, -1)
    sign1 = 1 if (fx * -1 + fy * -1) > 0 else -1
    top = add_temple_hall(b, "hall_main", c1, L1, W1, long_deg, z_terr, column_h=4.8, roof_rise=4.8, upper_h=2.6,
                          front_sign=sign1)

    # side hall and pavilion on what is left of the terrace
    rest = room.difference(Polygon(shape_rect(c1, L1 + 5.0, W1 + 5.0, long_deg)))
    pieces = sorted([g for g in getattr(rest, "geoms", [rest]) if g.area > 30], key=lambda g: -g.area)
    names = [("hall_side", 4.0, 3.2), ("pavilion", 3.4, 2.6)]
    for (nm, ch, rr), piece in zip(names, pieces):
        c2, w2, h2 = largest_inscribed_rect(piece, deg, max_aspect=2.0)
        if min(w2, h2) < 4.5:
            continue
        d2 = deg if w2 >= h2 else deg + 90
        fx, fy = local_to_world(d2, 0, -1)
        to_main = (c1[0] - c2[0], c1[1] - c2[1])
        add_temple_hall(b, nm, c2, max(w2, h2), min(w2, h2), d2, z_terr, column_h=ch, roof_rise=rr,
                        front_sign=1 if fx * to_main[0] + fy * to_main[1] > 0 else -1, bay=3.0, plinth_h=0.6, finial_h=1.0)

    # gate in the podium wall on the river side, with a tiled hood
    gate_e = max(z.edges(min_length=8.0), key=lambda e: -(e.normal[0] + e.normal[1]) + e.length * 0.01)
    um = gate_e.length / 2
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(gate_e, um + (sgn - 1) / 2 * 1.5, um + (sgn + 1) / 2 * 1.5, 0, 3.6, 0.32)
        b.add(f"door_main_{side}", leaf, RED, "door")
        b.joint(f"door_main_{side}_hinge", "revolute", f"door_main_{side}", gate_e.point(um + sgn * 1.5, 0, 0.3), (0, 0, 1), 0.0, 1.4)
    hood = shape_curved_hip_roof(6.0, 1.6, 1.4, overhang=0.6, upturn=0.4, flare=1.5)
    p = gate_e.point(um, 4.3, 0.6)
    b.add("gate_hood", translate(rotate_z(hood, gate_e.angle), p[0], p[1], p[2]), TILE, "roof")
    b.add("gate_frame", merge(wall_slab(gate_e, um - 2.4, um - 1.6, 0, 4.4, 0.45), wall_slab(gate_e, um + 1.6, um + 2.4, 0, 4.4, 0.45),
                              wall_slab(gate_e, um - 2.4, um + 2.4, 3.7, 4.4, 0.45)), STONE, "structure")
    b.hall_top = top
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 4 and abs(z.top - 18.0) < 0.01
    top = b.bounds()[1][2]
    assert 21.0 < top < 26.1, top
    assert abs(top - b.hall_top) < 0.05, "the main hall finial is the highest point"
    foot = z.polygon.buffer(2.5)
    for nm in ("hall_main_wall", "hall_main_columns"):
        m = b.parts[nm].mesh
        hull = Polygon([(m.bounds[0][0], m.bounds[0][1]), (m.bounds[1][0], m.bounds[0][1]), (m.bounds[1][0], m.bounds[1][1]), (m.bounds[0][0], m.bounds[1][1])])
        assert foot.buffer(8).contains(hull), nm
    assert b.parts["hall_main_plinth"].mesh.bounds[0][2] >= z.storeys[1].z1, "halls stand on the terrace"
    assert "hall_side_roof" in b.parts and len(b.joints) == 2
