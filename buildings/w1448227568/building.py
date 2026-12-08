"""Chongqing Financial Convention and Exhibition Center (重庆金融会展中心), Diamond Plaza, Jiangbeizui.

Described as "three diamonds standing by the river" with a faceted metal skin. Height and
storeys are not published: 24 m / 4 levels is an estimate from the floor area. The mapped
outline is cut into three plots and each carries one faceted gem.
"""
import math

import numpy as np

from cityagent.sdk import *

GLASS = hex_color("#5f9dbd")
METAL = hex_color("#cfd4d8")
RIB = hex_color("#e6e9ea")
TABLE = hex_color("#aeb6bd")
PLINTH = hex_color("#9a9d9c")
PORTAL = hex_color("#bfc4c7")
PORTAL_GLASS = hex_color("#2c4658")
DOOR = hex_color("#35607a")
CANOPY = hex_color("#dfe2e2")

PLINTH_H = 1.2
CUTS = (-24.0, 13.2)                  # x of the two cuts between the three plots
GEM_HEIGHTS = (21.0, 19.0, 24.0)      # west, middle, east
GEM_FACETS = (10, 10, 12)


# ----------------------------------------------------------------------------- shapes

def ring_at_phase(poly, n, phase=0.0, scale=1.0, about=None):
    """n points evenly spaced along the outline of `poly`, shifted by `phase` of one spacing and
    scaled about `about` (default: the centroid). Rings with phase 0 and 0.5 interlock."""
    ext = poly.exterior
    if not ext.is_ccw:
        ext = type(ext)(list(ext.coords)[::-1])
    c = np.asarray(about if about is not None else poly.centroid.coords[0], float)
    pts = np.array([ext.interpolate(((i + phase) / n) % 1.0, normalized=True).coords[0] for i in range(n)])
    return c + (pts - c) * scale


def shape_gem(poly, z0, z_top, n=10, girdle=0.45, base_scale=0.88, table_scale=0.5):
    """Cut-gem volume on a plot polygon: the base ring is set in (base_scale), the walls lean out
    to the girdle (the plot outline, at `girdle` of the height) and facets lean back in to a flat
    table (table_scale). The rings interlock, so every face is a triangle.
    Returns dict(glass, metal, table, edges): the triangles standing on the ground and hanging
    from the table (glass), the rhombi around the girdle (metal), the top, and the facet edges."""
    zg = z0 + (z_top - z0) * girdle
    A = np.column_stack([ring_at_phase(poly, n, 0.0, base_scale), np.full(n, z0)])
    G = np.column_stack([ring_at_phase(poly, n, 0.5, 1.0), np.full(n, zg)])
    T = np.column_stack([ring_at_phase(poly, n, 0.0, table_scale), np.full(n, z_top)])
    glass, metal, edges = [], [], []
    for i in range(n):
        j = (i + 1) % n
        glass += [(A[i], A[j], G[i]), (T[j], T[i], G[i])]
        metal += [(A[j], G[j], G[i]), (G[i], G[j], T[j])]
        edges += [(A[i], G[i]), (G[i], A[j]), (G[i], G[j]), (G[i], T[j]), (T[i], G[i]), (T[i], T[j])]

    def tri_mesh(tris):
        v = np.array(tris).reshape(-1, 3)
        return trimesh.Trimesh(vertices=v, faces=np.arange(len(v)).reshape(-1, 3), process=False)

    c = T.mean(axis=0)
    table = tri_mesh([(c, T[i], T[(i + 1) % n]) for i in range(n)])
    return dict(glass=tri_mesh(glass), metal=tri_mesh(metal), table=table, edges=edges)


def split_plots(poly, cuts):
    """Cut an outline into plots with vertical lines at the given x values (west to east)."""
    x0, y0, x1, y1 = poly.bounds
    xs = [x0 - 1] + list(cuts) + [x1 + 1]
    out = []
    for a, c in zip(xs[:-1], xs[1:]):
        p = poly.intersection(Polygon([(a, y0 - 1), (c, y0 - 1), (c, y1 + 1), (a, y1 + 1)]))
        out.append(max(p.geoms, key=lambda g: g.area) if p.geom_type != "Polygon" else p)
    return out


# ----------------------------------------------------------------------------- elements

def add_gems(b, plots, heights, facets, z0, glass, metal, rib, table, rib_size=0.28):
    """One faceted gem per plot (see shape_gem). Parts: gem_glass, gem_metal, gem_table, gem_ribs."""
    acc = dict(glass=[], metal=[], table=[], ribs=[])
    for poly, h, n in zip(plots, heights, facets):
        g = shape_gem(poly, z0, h, n)
        acc["glass"].append(g["glass"]); acc["metal"].append(g["metal"]); acc["table"].append(g["table"])
        acc["ribs"] += [beam(p, q, rib_size) for p, q in g["edges"]]
    b.add("gem_glass", merge(acc["glass"]), glass, "glass")
    b.add("gem_metal", merge(acc["metal"]), metal, "wall")
    b.add("gem_table", merge(acc["table"]), table, "roof")
    b.add("gem_ribs", merge(acc["ribs"]), rib, "structure")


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
    b.add("base_plinth", extrude(b.footprint, PLINTH_H), PLINTH, "ground")
    plots = split_plots(b.footprint.buffer(-0.3, join_style=2), CUTS)
    for name, p, h in zip(("gem_west", "gem_mid", "gem_east"), plots, GEM_HEIGHTS):
        b.add_zone(name, p, 0.0, h, levels=4 if h >= b.height else 3)
    add_gems(b, plots, GEM_HEIGHTS, GEM_FACETS, PLINTH_H - 0.1, GLASS, METAL, RIB, TABLE)

    # entrance on the north (city) side of the middle gem
    mid = plots[1]
    x0, y0, x1, y1 = mid.bounds
    add_portal(b, "main", ((x0 + x1) / 2, y1 - 0.4), 90.0, 12.0, 6.5, 4.0, 1.0, PORTAL, PORTAL_GLASS, DOOR, CANOPY,
               canopy_out=2.5, canopy_z=4.0)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - b.height) < 0.5, f"top {hi[2]:.1f}"
    assert len(GEM_HEIGHTS) == len(CUTS) + 1 == 3
    n_tri = len(b.parts["gem_glass"].mesh.faces)
    assert n_tri == 2 * sum(GEM_FACETS), n_tri
    assert len(b.parts["gem_metal"].mesh.faces) == 2 * sum(GEM_FACETS)
    assert len(b.joints) == 2
    assert b.triangle_count() < 120_000
