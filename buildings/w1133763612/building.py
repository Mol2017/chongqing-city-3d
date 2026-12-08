"""International Commerce Financial Centre T1 (俊豪ICFC 1号楼; mapped as 平伟国际商业中心 T1), Jiangbeizui.

301.2 m, 65 storeys (CTBUH). The look is not documented in what was found, so this is a
plausible glass tower: rounded-square shaft, straight in its lower part and tapering smoothly
above, a crown cut on a slope, continuous vertical fins, and a low podium on the bumps of
the mapped outline.
"""
import math

import numpy as np

from cityagent.sdk import *

GLASS = hex_color("#55789a")
SPANDREL = hex_color("#b9c6d0")
FIN = hex_color("#dbe2e7")
REFUGE = hex_color("#2f3d4a")
CROWN_GLASS = hex_color("#6b8fb0")
PODIUM = hex_color("#a7a9a6")
PODIUM_GLASS = hex_color("#2f4a5e")
CANOPY = hex_color("#d9dcdd")
DOOR = hex_color("#3a5a70")

ROOF_Z = 281.0            # top of the occupied floors; the crown runs on to the spec height
PODIUM_Z = 15.0
TAPER_FROM = 0.45         # fraction of the roof height where the taper starts
TAPER_TO = 0.80           # width at the roof relative to the base
RING_N = 64
PLATE_INSET = 1.0         # the shaft stands this far inside the podium line
REFUGE_FLOORS = (16, 32, 48)


# ----------------------------------------------------------------------------- shapes

def tower_sections(base_ring, zs, scale_at, center=(0.0, 0.0)):
    """[(ring, z)] for a lofted tower: `base_ring` scaled about `center` by scale_at(z) at every z."""
    c = np.asarray(center, float)
    base = np.asarray(base_ring, float)
    return [((c + (base - c) * scale_at(z)).tolist(), float(z)) for z in zs]


def shape_ring_band(ring_a, z_a, ring_b, z_b, proud=0.0, center=(0.0, 0.0)):
    """Open strip of quads between two matching rings (no caps), pushed `proud` outward from
    `center`: spandrel lines, louvre bands and screens on a lofted tower at 2 triangles a facet."""
    c = np.asarray(center, float)

    def lift(ring, z):
        p = np.asarray(ring, float)
        d = p - c
        p = p + proud * d / np.linalg.norm(d, axis=1, keepdims=True)
        return np.column_stack([p, np.full(len(p), z)])

    a, bb = lift(ring_a, z_a), lift(ring_b, z_b)
    n = len(a)
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + j), (i, n + j, n + i)]
    return trimesh.Trimesh(vertices=np.vstack([a, bb]), faces=np.asarray(faces), process=False)


def shape_sloped_crown(ring_bottom, z0, ring_top, z_low, z_high, toward_deg):
    """Crown lofted from ring_bottom at z0 to ring_top, its top cut on a slope that rises from
    z_low to z_high towards `toward_deg` (0 = +x, 90 = +y)."""
    m = loft([(ring_bottom, z0), (ring_top, z_high)])
    v = m.vertices.copy()
    top = np.abs(v[:, 2] - z_high) < 1e-6
    d = np.array([math.cos(math.radians(toward_deg)), math.sin(math.radians(toward_deg))])
    t = v[top, :2] @ d
    v[top, 2] = z_low + (z_high - z_low) * (t - t.min()) / max(np.ptp(t), 1e-9)
    m.vertices = v
    return m


def sloped_top_z(ring, z_low, z_high, toward_deg):
    """Heights of the points of `ring` on the sloped cut made by shape_sloped_crown."""
    d = np.array([math.cos(math.radians(toward_deg)), math.sin(math.radians(toward_deg))])
    t = np.asarray(ring, float) @ d
    return z_low + (z_high - z_low) * (t - t.min()) / max(np.ptp(t), 1e-9)


# ----------------------------------------------------------------------------- elements

def add_loft_spandrels(b, name, sections, color, height=0.7, proud=0.12, center=(0.0, 0.0)):
    """Thin spandrel line at every section (floor) of a lofted tower."""
    b.add(name, merge([shape_ring_band(r, z - height / 2, r, z + height / 2, proud, center) for r, z in sections]),
          color, "wall")


def add_loft_bands(b, name, sections, floors, color, proud=0.2, center=(0.0, 0.0)):
    """Full-storey bands (refuge / plant floors) between section k and k+1 for k in `floors`."""
    ms = [shape_ring_band(sections[k][0], sections[k][1], sections[k + 1][0], sections[k + 1][1], proud, center)
          for k in floors if k + 1 < len(sections)]
    b.add(name, merge(ms), color, "equipment")


def add_loft_fins(b, name, sections, color, every=1, size=0.3, proud=0.2, step=1, center=(0.0, 0.0)):
    """Vertical fins on a lofted tower: one on every `every`-th ring vertex, following the
    sections (sampled every `step` sections; straight runs are merged) so they lean and curve with the taper."""
    c = np.asarray(center, float)
    keep = sorted(set(range(0, len(sections), step)) | {len(sections) - 1})
    bars = []
    for i in range(0, len(sections[0][0]), every):
        pts = []
        for k in keep:
            p = np.asarray(sections[k][0][i], float)
            p = p + proud * (p - c) / np.linalg.norm(p - c)
            pts.append((p[0], p[1], sections[k][1]))
        # merge straight runs: keep a point only where the direction changes
        path = [pts[0]]
        for p, q in zip(pts[1:], pts[2:] + [None]):
            if q is None or abs(math.dist(path[-1][:2], p[:2]) * (q[2] - p[2]) - math.dist(p[:2], q[:2]) * (p[2] - path[-1][2])) > 1e-3:
                path.append(p)
        bars += [beam(p, q, size) for p, q in zip(path[:-1], path[1:])]
    b.add(name, merge(bars), color, "structure")


def plate_rect(poly, bump=3.0):
    """Bounds (x0, y0, x1, y1) of the main body of an outline after dropping bumps and wings
    narrower than 2 * bump: the tower plate inside a footprint that also maps canopies or annexes."""
    body = poly.buffer(-bump, join_style=2).buffer(bump, join_style=2)
    if body.geom_type != "Polygon":
        body = max(body.geoms, key=lambda g: g.area)
    return body.bounds


def edge_facing(zone, facing):
    """Longest wall of a zone that faces the given compass direction ('S', 'NE', ...)."""
    es = [e for e in zone.edges(min_length=2.0) if e.facing == facing]
    return max(es, key=lambda e: e.length) if es else max(zone.edges(), key=lambda e: e.length)


def add_entrance_canopy(b, zone_name, facing, width, depth, z, color, door_color, post_r=0.25, door_r=1.7, door_h=3.0):
    """Flat canopy on two posts over the main entrance of a zone, on its wall facing `facing`,
    with a revolving door (continuous joint) under it.
    Parts: canopy_main, canopy_posts, door_revolving."""
    e = edge_facing(b.zone(zone_name), facing)
    u = e.length / 2
    b.add("canopy_main", wall_slab(e, u - width / 2, u + width / 2, z, z + 0.4, depth), color, "roof")
    posts = [cylinder(post_r, z, 12, e.point(u + s * (width / 2 - 0.6), 0.0, depth - 0.6)) for s in (-1, 1)]
    b.add("canopy_posts", merge(posts), color, "column")
    c = e.point(u, 0.0, door_r * 0.5)
    wings = [rotate_z(box(2 * door_r, 0.08, door_h, (0, 0, door_h / 2)), a) for a in (0, 90)]
    drum = merge(wings + [cylinder(door_r, 0.15, 20, (0, 0, door_h))])
    b.add("door_revolving", translate(drum, c[0], c[1], 0.0), door_color, "door")
    b.joint("door_revolving_spin", "continuous", "door_revolving", (c[0], c[1], 0.0), (0, 0, 1))


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    top = b.height

    # L1: the core rectangle of the outline carries the tower; the bumps are a low podium
    x0, y0, x1, y1 = plate_rect(b.footprint, 3.0)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    rx, ry = (x1 - x0) / 2, (y1 - y0) / 2

    b.add_zone("podium", b.footprint, 0.0, PODIUM_Z, levels=3)
    b.mass("podium", PODIUM, name="podium_wall")
    b.window_bands("podium", PODIUM_GLASS, name="podium_glass", sill=0.5, head=0.9, margin=0.8)

    tower = b.add_zone("tower", Polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]), 0.0, ROOF_Z, levels=65)
    z_t = TAPER_FROM * ROOF_Z

    def scale_at(z):
        if z <= z_t:
            return 1.0
        return 1.0 - (1.0 - TAPER_TO) * ((z - z_t) / (ROOF_Z - z_t)) ** 2

    # rounded square, set in 1 m from the podium line, points evenly spaced along the outline
    base = resample_ring(Polygon(ring(rx - PLATE_INSET, ry - PLATE_INSET, 4 * RING_N, (cx, cy), power=6.0)), RING_N)
    zs = [s.z0 for s in tower.storeys] + [ROOF_Z]
    secs = tower_sections(base, zs, scale_at, (cx, cy))
    b.add("tower_glass", loft(secs), GLASS, "glass")
    add_loft_spandrels(b, "tower_spandrels", secs[1:], SPANDREL, center=(cx, cy))
    add_loft_bands(b, "tower_refuge_bands", secs, REFUGE_FLOORS, REFUGE, center=(cx, cy))
    add_loft_fins(b, "tower_fins", secs, FIN, every=1, center=(cx, cy))

    # crown: the taper carries on, top cut on a slope rising to the north-east
    ring0 = secs[-1][0]
    ring1 = tower_sections(base, [top], scale_at, (cx, cy))[0][0]
    z_low = ROOF_Z + 4.0
    b.add("crown_glass", shape_sloped_crown(ring0, ROOF_Z, ring1, z_low, top, 45.0), CROWN_GLASS, "glass")
    zt = sloped_top_z(ring1, z_low, top, 45.0)
    c = np.array([cx, cy])
    fins, rim = [], []
    for i, (p0, p1) in enumerate(zip(np.asarray(ring0), np.asarray(ring1))):
        q0 = p0 + 0.2 * (p0 - c) / np.linalg.norm(p0 - c)
        q1 = p1 + 0.2 * (p1 - c) / np.linalg.norm(p1 - c)
        fins.append(beam((q0[0], q0[1], ROOF_Z), (q1[0], q1[1], zt[i] - 0.1), 0.3))
        rim.append((q1[0], q1[1], zt[i] - 0.2))
    b.add("crown_fins", merge(fins), FIN, "structure")
    b.add("crown_cap", merge([beam(p, q, 0.5) for p, q in zip(rim, rim[1:] + rim[:1])]), FIN, "ornament")

    add_entrance_canopy(b, "podium", "S", 16.0, 4.0, 5.2, CANOPY, DOOR)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - b.height) < 0.5, f"top {hi[2]:.1f} vs {b.height}"
    g = b.parts["tower_glass"].mesh
    v = g.vertices
    w_base = np.ptp(v[v[:, 2] < 1.0][:, 0])
    w_roof = np.ptp(v[v[:, 2] > ROOF_Z - 1.0][:, 0])
    assert abs(w_roof / w_base - TAPER_TO) < 0.02, (w_base, w_roof)
    assert len(b.zone("tower").storeys) == 65
    assert "crown_glass" in b.parts and "tower_fins" in b.parts and "door_revolving_spin" in b.joints
    assert b.triangle_count() < 120_000
