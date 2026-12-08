"""Chongqing Science and Technology Museum (重庆科技馆), Area A: the fan-shaped main block.

"Mountain and water": a leaning glass hall ("water") sweeps along the outer arc of the fan,
held by stratified stone ("mountain") on the inner arc and both ends; the stone strata pile
up to a 57 m peak near the north-east end. The fan is handled as a ribbon: s runs along the
arc (0 = south-west end, 1 = north-east end), t across it (0 = inner arc, 1 = outer arc).
"""
import math

import numpy as np

from cityagent.sdk import *

STONES = [hex_color("#c2b59b"), hex_color("#a89c86"), hex_color("#d1c6ae"), hex_color("#8f8676")]
GLASS = hex_color("#4b8aa3")
MULLION = hex_color("#dfe6e8")
SLOT = hex_color("#2f3b44")
PORTAL = hex_color("#b8ac95")
DOOR = hex_color("#35607a")
CANOPY = hex_color("#d7dcdc")

# corners of the mapped fan (indices into the outline, which runs inner arc -> NE end -> outer arc)
SW_INNER, NE_INNER, NE_OUTER, SW_OUTER = 0, 9, 11, 18

T_SPLIT = 0.42            # stone | glass boundary across the ribbon
S_HALL = (0.05, 0.87)     # extent of the glass hall along the arc
HALL_LOW, HALL_HIGH = 24.0, 34.0
PEAK_Z = 57.0
PEAK_S, PEAK_T = 0.84, 0.2   # where the stone ridge culminates (ribbon coordinates)
LAYER_H = 3.0


# ----------------------------------------------------------------------------- ribbon geometry

def polyline_at(pts, s):
    """Point at normalised length s (0..1) along a polyline."""
    pts = np.asarray(pts, float)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    cum = np.r_[0.0, np.cumsum(seg)]
    d = float(np.clip(s, 0, 1)) * cum[-1]
    k = min(int(np.searchsorted(cum, d, side="right")) - 1, len(seg) - 1)
    return pts[k] + (pts[k + 1] - pts[k]) * ((d - cum[k]) / max(seg[k], 1e-9))


def polyline_params(pts):
    """Normalised length of every vertex of a polyline."""
    seg = np.linalg.norm(np.diff(np.asarray(pts, float), axis=0), axis=1)
    cum = np.r_[0.0, np.cumsum(seg)]
    return cum / cum[-1]


def ribbon_point(inner, outer, s, t):
    """Point of a ribbon-shaped plan: s along it, t from the inner side (0) to the outer side (1)."""
    a, c = polyline_at(inner, s), polyline_at(outer, s)
    return a + (c - a) * t


def ribbon_stations(inner, outer, s0, s1, step):
    """Sorted s values between s0 and s1: evenly spaced about `step` metres apart on the outer
    side, plus every vertex of both sides, so patches follow the mapped outline exactly."""
    length = float(np.linalg.norm(np.diff(np.asarray(outer, float), axis=0), axis=1).sum())
    n = max(int(round((s1 - s0) * length / step)), 1)
    ss = set(np.round(np.linspace(s0, s1, n + 1), 5))
    for p in (inner, outer):
        ss |= {round(float(v), 5) for v in polyline_params(p) if s0 < v < s1}
    return sorted(ss)


def ribbon_patch(inner, outer, s0, s1, t0, t1, step=12.0):
    """Polygon covering s0..s1 along and t0..t1 across a ribbon."""
    ss = ribbon_stations(inner, outer, s0, s1, step)
    return Polygon([ribbon_point(inner, outer, s, t0) for s in ss] + [ribbon_point(inner, outer, s, t1) for s in ss[::-1]])


# ----------------------------------------------------------------------------- shapes

def shape_skin(sections):
    """Closed mesh through a row of 3D sections (each a ring of the same number of points):
    side quads between neighbours, flat fans on the two end rings. For curved or leaning
    volumes that `loft` (horizontal rings only) cannot make."""
    secs = [np.asarray(s, float) for s in sections]
    n = len(secs[0])
    verts = np.vstack(secs)
    faces = []
    for k in range(len(secs) - 1):
        a, c = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces += [(a + i, a + j, c + j), (a + i, c + j, c + i)]
    last = (len(secs) - 1) * n
    for i in range(1, n - 1):
        faces += [(0, i + 1, i), (last, last + i, last + i + 1)]
    m = trimesh.Trimesh(vertices=verts, faces=np.asarray(faces), process=True)
    m.fix_normals()
    return m


def ribbon_kite(inner, outer, s_peak, t_peak, ds_tail, ds_front, dt, f=1.0, samples=6):
    """Kite-shaped contour on a ribbon plan around (s_peak, t_peak): it reaches ds_tail back along
    the ribbon, ds_front forward and dt to either side, all scaled by f. Its edges follow the
    curve of the ribbon. Used as the shrinking contour of a ridge that climbs along an arc."""
    corners = [(s_peak - ds_tail * f, t_peak), (s_peak, t_peak - dt * f), (s_peak + ds_front * f, t_peak), (s_peak, t_peak + dt * f)]
    pts = []
    for (s0, t0), (s1, t1) in zip(corners, corners[1:] + corners[:1]):
        for u in np.linspace(0, 1, samples, endpoint=False):
            pts.append(ribbon_point(inner, outer, s0 + (s1 - s0) * u, t0 + (t1 - t0) * u))
    return Polygon(pts).buffer(0)


# ----------------------------------------------------------------------------- elements

def add_strata_mass(b, name, region, z0, z_shoulder, z_peak, layer_h, colors, stagger=0.25,
                    peak_xy=None, contour=None, top_scale=0.08):
    """Stone mass built as horizontal strata `layer_h` thick in alternating tones, every other
    layer set back by `stagger`. Up to z_shoulder the strata fill `region`; above it they are
    clipped by a contour that shrinks to top_scale at z_peak: a stepped peak or ridge. `contour`
    is a polygon (scaled about `peak_xy`) or a function f -> polygon for f in (top_scale..1).
    Parts: <name>_0 .. <name>_{len(colors)-1}, one per tone."""
    groups = [[] for _ in colors]
    n = int(math.ceil(((z_peak if contour is not None else z_shoulder) - z0) / layer_h))
    for k in range(n):
        za = z0 + k * layer_h
        zb = za + layer_h
        reg = region
        if za >= z_shoulder - 1e-6:
            u = min((zb - z_shoulder) / (z_peak - z_shoulder), 1.0)
            f = 1 - (1 - top_scale) * u
            reg = region.intersection(contour(f) if callable(contour) else affinity.scale(contour, f, f, origin=tuple(peak_xy)))
            zb = min(zb, z_peak)
        if k % 2:
            reg = reg.buffer(-stagger, join_style=2)
        if reg.is_empty or reg.area < 4:
            continue
        groups[(k * 3 + k // 2) % len(colors)].append(extrude(reg, zb - za, za))
    for i, (g, c) in enumerate(zip(groups, colors)):
        if g:
            b.add(f"{name}_{i}", merge(g), c, "wall")


def add_leaning_curtain_wall(b, name, feet, heads, color, transom_step=6.0, bar=0.3):
    """Mullions and transoms on a ruled wall given by matching rows of foot and head points
    (3D); the wall may lean and curve. One mullion per point pair, transoms every transom_step."""
    feet, heads = np.asarray(feet, float), np.asarray(heads, float)
    bars = [beam(f, h, bar) for f, h in zip(feet, heads)]
    zmax = heads[:, 2].max()
    z = feet[:, 2].min() + transom_step
    while z < zmax:
        row = []
        for f, h in zip(feet, heads):
            u = (z - f[2]) / (h[2] - f[2])
            row.append(f + (h - f) * u if u < 0.97 else None)
        bars += [beam(p, q, bar * 0.8) for p, q in zip(row[:-1], row[1:]) if p is not None and q is not None]
        z += transom_step
    bars += [beam(p, q, bar * 1.6) for p, q in zip(heads[:-1], heads[1:])]
    b.add(name, merge(bars), color, "structure")


def add_slot_windows(b, zone_name, name, color, bay, width, tiers, edges=None, min_length=9.0):
    """Tall narrow slot windows on a bay grid. `tiers` = [(z0, z1), ...] heights of each row."""
    z = b.zone(zone_name)
    ms = []
    for e in (edges if edges is not None else z.edges(min_length=min_length)):
        n = int((e.length - 3.0) // bay)
        start = (e.length - n * bay) / 2
        for k in range(n):
            u = start + (k + 0.5) * bay
            ms += [wall_slab(e, u - width / 2, u + width / 2, z0, z1, 0.1, 0.45) for z0, z1 in tiers]
    if ms:
        b.add(name, merge(ms), color, "window")


def exterior_edges(zone, footprint, min_length=9.0):
    """Walls of a zone that lie on the outside of the building (not against another zone)."""
    out = []
    for e in zone.edges(min_length=min_length):
        p = e.point(e.length / 2, 0.0, 1.0)
        if not footprint.buffer(0.3).contains(Polygon([(p[0] - .1, p[1] - .1), (p[0] + .1, p[1] - .1), (p[0] + .1, p[1] + .1), (p[0] - .1, p[1] + .1)])):
            out.append(e)
    return out


def add_portal(b, tag, centre, facing_deg, width, height, depth, pier, stone, glass, door_color, canopy_color,
               canopy_out=3.0, canopy_z=4.4, door_w=1.2, door_h=3.0, swing=1.4):
    """Entrance portal: two piers and a lintel (`width` x `height`, `depth` deep) whose front is at
    `centre` and looks towards `facing_deg` (0 = +x); dark glass infill at the back, a thin canopy
    and a pair of hinged doors. Parts: portal_frame, portal_glass, portal_canopy, door_<tag>_l/_r."""
    a = math.radians(facing_deg)
    n = np.array([math.cos(a), math.sin(a)])
    d = np.array([-n[1], n[0]])

    def blk(u0, u1, o0, o1, z0, z1):
        m = rotate_z(box(o1 - o0, u1 - u0, z1 - z0), facing_deg)
        p = np.asarray(centre[:2]) + d * (u0 + u1) / 2 + n * (o0 + o1) / 2
        return translate(m, p[0], p[1], (z0 + z1) / 2)

    w = width / 2
    b.add("portal_frame", merge([blk(-w, -w + pier, -depth, 0, 0, height), blk(w - pier, w, -depth, 0, 0, height),
                                 blk(-w, w, -depth, 0, height - pier, height)]), stone, "wall")
    b.add("portal_glass", blk(-w + pier, w - pier, -depth, -depth + 0.25, 0, height - pier), glass, "glass")
    b.add("portal_canopy", blk(-w + pier, w - pier, -depth + 0.25, canopy_out, canopy_z, canopy_z + 0.3), canopy_color, "roof")
    for side, sgn in (("l", -1), ("r", 1)):
        name = f"door_{tag}_{side}"
        u0, u1 = sorted((0.0, sgn * door_w))
        b.add(name, blk(u0, u1, -depth + 0.3, -depth + 0.4, 0.05, door_h), door_color, "door")
        hinge = np.asarray(centre[:2]) + d * sgn * door_w + n * (-depth + 0.35)
        b.joint(f"{name}_hinge", "revolute", name, (hinge[0], hinge[1], 0.05), (0, 0, sgn), 0.0, swing)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    ring = np.asarray(b.footprint.exterior.coords)[:-1]
    inner = ring[SW_INNER:NE_INNER + 1]
    outer = ring[NE_OUTER:SW_OUTER + 1][::-1]

    # L1: stone region = inner part of the ribbon + both ends; glass hall = the rest
    stone = unary_union([ribbon_patch(inner, outer, 0, 1, 0, T_SPLIT),
                         ribbon_patch(inner, outer, 0, S_HALL[0], 0, 1),
                         ribbon_patch(inner, outer, S_HALL[1], 1, 0, 1)]).buffer(0)
    b.add_zone("stone", stone, 0.0, HALL_LOW, levels=4)
    b.add_zone("hall", ribbon_patch(inner, outer, S_HALL[0], S_HALL[1], T_SPLIT, 1), 0.0, HALL_LOW, levels=4)

    # the ridge: its crest follows the arc from the SW shoulder up to the peak near the NE end
    add_strata_mass(b, "stone_strata", stone, 0.0, HALL_LOW, PEAK_Z, LAYER_H, STONES,
                    contour=lambda f: ribbon_kite(inner, outer, PEAK_S, PEAK_T, 0.74, 0.2, 0.9, f), top_scale=0.12)
    add_slot_windows(b, "stone", "stone_slots", SLOT, 8.0, 1.1, [(3.0, 10.5), (13.5, 21.0)],
                     edges=exterior_edges(b.zone("stone"), b.footprint))

    # the glass hall: quad sections swept along the arc, outer wall leaning out, roof rising
    lean = 3.2
    ss = ribbon_stations(inner, outer, S_HALL[0] - 0.01, S_HALL[1] + 0.01, 3.2)
    secs, feet, heads, backs = [], [], [], []
    for s in ss:
        pin, pout = ribbon_point(inner, outer, s, T_SPLIT - 0.03), ribbon_point(inner, outer, s, 1.0)
        u = (pout - pin) / np.linalg.norm(pout - pin)
        h = HALL_LOW + (HALL_HIGH - HALL_LOW) * (s - S_HALL[0]) / (S_HALL[1] - S_HALL[0])
        foot = pout - u * lean
        secs.append([(pin[0], pin[1], 0), (foot[0], foot[1], 0), (pout[0], pout[1], h), (pin[0], pin[1], h + 3.0)])
        feet.append((foot[0] + u[0] * 0.16, foot[1] + u[1] * 0.16, 0.0))
        heads.append((pout[0] + u[0] * 0.16, pout[1] + u[1] * 0.16, h))
        backs.append((pin[0], pin[1], h + 3.1))
    b.add("hall_glass", shape_skin(secs), GLASS, "glass")
    add_leaning_curtain_wall(b, "hall_mullions", feet[1:-1], heads[1:-1], MULLION)
    b.add("hall_roof_ribs", merge([beam((h[0], h[1], h[2] + 0.3), (k[0], k[1], k[2] + 0.2), 0.3) for h, k in list(zip(heads, backs))[1:-1:2]]),
          MULLION, "structure")

    # main entrance in the middle of the glass wall
    pc = ribbon_point(inner, outer, 0.46, 1.0)
    un = pc - ribbon_point(inner, outer, 0.46, 0.0)
    add_portal(b, "main", pc, math.degrees(math.atan2(un[1], un[0])), 26.0, 11.0, 4.5, 1.8, PORTAL, SLOT, DOOR, CANOPY,
               canopy_out=4.0, canopy_z=5.0, door_w=1.5, door_h=3.2)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - PEAK_Z) < 0.6, f"top {hi[2]:.1f}"
    assert "hall_glass" in b.parts and "hall_mullions" in b.parts
    assert sum(1 for k in b.parts if k.startswith("stone_strata")) == len(STONES)
    glass_top = b.parts["hall_glass"].mesh.bounds[1][2]
    assert HALL_HIGH <= glass_top <= HALL_HIGH + 4, glass_top
    assert len(b.joints) == 2
    assert b.triangle_count() < 120_000
