"""成大·锦嘉国际大厦, Jiangbeizui: 198 m by the map tag; nothing else could be found.

A plausible office tower on the mapped outline (59 m x 45 m with a central recess on each
short side): four-storey podium, a shaft with a masonry grid of stone piers and dark glass,
glass slots in the two recesses, two setbacks and a finned lantern at the top.
"""
import math

import numpy as np

from cityagent.sdk import *

WALL = hex_color("#b9ae9d")
PIER = hex_color("#d2c9b9")
GLASS = hex_color("#2f4658")
RECESS_GLASS = hex_color("#40647e")
PODIUM = hex_color("#9c9384")
PODIUM_GLASS = hex_color("#263b4a")
CORNICE = hex_color("#c9c0b0")
CROWN_GLASS = hex_color("#5a7f98")
CANOPY = hex_color("#d9dcdb")
DOOR = hex_color("#2a4050")

# tiers: (name, inset from the outline, base, top, levels)
TIERS = [("podium", 0.0, 0.0, 20.0, 4), ("tower", 2.5, 20.0, 168.0, 35), ("upper", 6.0, 168.0, 188.0, 5),
         ("crown", 10.0, 188.0, 195.0, 2)]
FIN_TOP = 198.0


# ----------------------------------------------------------------------------- helpers

def dist_to_ring(p, ring):
    """Distance from point p to a closed ring of xy points."""
    p = np.asarray(p, float)
    r = np.asarray(ring, float)
    a, c = r, np.roll(r, -1, axis=0)
    d = c - a
    t = np.clip(((p - a) * d).sum(1) / np.maximum((d * d).sum(1), 1e-12), 0, 1)
    return float(np.linalg.norm(a + d * t[:, None] - p, axis=1).min())


def recess_edges(zone, depth=1.0, min_length=1.0):
    """(outer, recessed) walls of a zone: a wall is recessed when its midpoint lies more than
    `depth` inside the convex hull of the outline (the back and sides of a notch or courtyard)."""
    hull = np.asarray(zone.polygon.convex_hull.exterior.coords)[:-1]
    outer, rec = [], []
    for e in zone.edges(min_length=min_length):
        (rec if dist_to_ring(e.point(e.length / 2)[:2], hull) > depth else outer).append(e)
    return outer, rec


# ----------------------------------------------------------------------------- elements

def add_pier_grid(b, zone_name, prefix, wall, glass, pier, bay=3.0, pier_depth=0.5, pier_width=0.7, edges=None):
    """Masonry-grid facade on one zone: solid wall colour, a dark ribbon window per storey and
    projecting piers every `bay` metres running the full height.
    Parts: <prefix>_wall, _windows, _piers."""
    b.mass(zone_name, wall, name=f"{prefix}_wall")
    b.window_bands(zone_name, glass, name=f"{prefix}_windows", sill=0.9, head=0.6, margin=0.9, edges=edges)
    b.mullions(zone_name, pier, spacing=bay, depth=pier_depth, width=pier_width, name=f"{prefix}_piers", edges=edges)


def add_recess_glazing(b, name, zones_edges, glass, mullion, spacing=1.2, min_length=5.0):
    """Full-height glass slots on recessed walls. `zones_edges` = [(zone, [edges])].
    Parts: <name>_glass, <name>_mullions."""
    panes, bars = [], []
    for z, edges in zones_edges:
        for e in edges:
            if e.length < min_length:
                continue
            panes.append(wall_panel(e, 0.15, e.length - 0.15, z.base, z.top, 0.08))
            n = max(int(e.length // spacing), 1)
            for k in range(1, n):
                m = rotate_z(box(0.1, 0.2, z.height), e.angle + 90)
                bars.append(translate(m, *e.point(k * e.length / n, (z.base + z.top) / 2, 0.15)))
    b.add(f"{name}_glass", merge(panes), glass, "glass")
    b.add(f"{name}_mullions", merge(bars), mullion, "structure")


def add_tier_cornice(b, zone_name, name, color, out=0.45, height=0.7):
    """Projecting cornice slab at the top of a zone: marks a setback line."""
    z = b.zone(zone_name)
    b.add(name, extrude(z.polygon.buffer(out, join_style=2), height, z.top - height / 2), color, "ornament")


def add_crown_lantern(b, zone_name, glass, fin, fin_top, spacing=1.5, depth=0.6, width=0.22):
    """Glass lantern on a zone behind a comb of vertical fins that rise to `fin_top`.
    Parts: crown_glass, crown_fins."""
    z = b.zone(zone_name)
    b.mass(zone_name, glass, "glass", name="crown_glass")
    b.mullions(zone_name, fin, spacing=spacing, depth=depth, width=width, name="crown_fins", z0=z.base, z1=fin_top)


def add_canopy_doors(b, zone_name, facing, width, depth, z, canopy_color, door_color, recess=0.0,
                     door_w=1.1, door_h=2.8, swing=1.4):
    """Flat entrance canopy at the middle of the wall of a zone that faces `facing`, with a pair
    of hinged doors under it (set back by `recess` when the entrance sits in a recess).
    Parts: canopy_main, door_main_l, door_main_r."""
    e = max((x for x in b.zone(zone_name).edges() if x.facing == facing), key=lambda x: x.length)
    u = e.length / 2
    b.add("canopy_main", wall_slab(e, u - width / 2, u + width / 2, z, z + 0.4, depth, inset=recess + 0.1), canopy_color, "roof")
    for side, sgn in (("l", -1), ("r", 1)):
        name = f"door_main_{side}"
        u0, u1 = sorted((u, u + sgn * door_w))
        b.add(name, wall_slab(e, u0, u1, 0.05, door_h, 0.08 - recess, inset=recess), door_color, "door")
        h = e.point(u + sgn * door_w, 0.05, 0.04 - recess)
        b.joint(f"{name}_hinge", "revolute", name, h, (0, 0, sgn), 0.0, swing)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    for name, inset, base, top, levels in TIERS:
        b.add_zone(name, main.inset(inset) if inset else main.polygon, base, top, levels=levels)

    b.mass("podium", PODIUM, name="podium_wall")
    b.window_bands("podium", PODIUM_GLASS, name="podium_glass", sill=0.5, head=1.1, margin=1.2)
    add_tier_cornice(b, "podium", "podium_cornice", CORNICE)

    slots = []
    for name in ("tower", "upper"):
        outer, rec = recess_edges(b.zone(name))
        add_pier_grid(b, name, name, WALL, GLASS, PIER, edges=[e for e in outer if e.length > 3.0])
        add_tier_cornice(b, name, f"{name}_cornice", CORNICE)
        slots.append((b.zone(name), rec))
    add_recess_glazing(b, "recess", slots, RECESS_GLASS, PIER)

    add_crown_lantern(b, "crown", CROWN_GLASS, PIER, FIN_TOP)
    add_canopy_doors(b, "podium", "SE", 14.0, 4.0, 5.2, CANOPY, DOOR)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - b.height) < 0.5, f"top {hi[2]:.1f}"
    assert sum(t[4] for t in TIERS) == len(b.zone("main").storeys) == 46
    assert b.zone("tower").polygon.area < b.zone("podium").polygon.area * 0.9
    assert b.zone("crown").polygon.area < b.zone("upper").polygon.area < b.zone("tower").polygon.area
    for n in ("tower_piers", "recess_glass", "crown_fins", "canopy_main"):
        assert n in b.parts, n
    assert len(b.joints) == 2
    assert b.triangle_count() < 120_000
