"""Guotai Arts Center (重庆国泰艺术中心), Chongqing: a pile of interlocking red and black tubes.

Program for the cityagent harness: build_building(spec) -> Building, run_tests(b).
"""
from cityagent.sdk import *
import math
import numpy as np

RED, RED_MOUTH = hex_color("#d02b1d"), hex_color("#8e1f17")
BLACK, BLACK_MOUTH = hex_color("#34363a"), hex_color("#17181a")
GLASS, MULLION, DOOR_GLASS = hex_color("#33424d"), hex_color("#5b6064"), hex_color("#4a6475")
ROOF = hex_color("#4a4c4e")


def raw_mesh(vertices, faces):
    """Mesh from explicit vertices and triangles (the SDK has no primitive for this)."""
    return trimesh.Trimesh(vertices=np.asarray(vertices, dtype=float), faces=np.asarray(faces), process=False)


def place(mesh, x, y, z=0.0, angle=0.0):
    """Rotate a locally modelled mesh by `angle` degrees about z and move its origin to (x, y, z)."""
    return translate(rotate_z(mesh, angle), x, y, z)


class PlanFrame:
    """Plan axes at an angle: u along `angle_deg`, v 90 degrees to its left."""

    def __init__(self, origin, angle_deg):
        a = math.radians(angle_deg)
        self.o = np.asarray(origin, float)
        self.u = np.array([math.cos(a), math.sin(a)])
        self.v = np.array([-self.u[1], self.u[0]])
        self.angle = angle_deg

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


def dominant_axis(poly):
    """Angle (degrees, 0..90) that most of an outline's wall length runs along, modulo 90:
    the building's own grid, even when some walls are diagonal."""
    pts = np.asarray(poly.exterior.coords)[:, :2]
    d = pts[1:] - pts[:-1]
    w = np.linalg.norm(d, axis=1)
    a = np.arctan2(d[:, 1], d[:, 0]) * 4
    return math.degrees(math.atan2((w * np.sin(a)).sum(), (w * np.cos(a)).sum()) / 4) % 90


def biggest(poly):
    """Largest polygon of a (multi)polygon result, or None."""
    polys = [p for p in getattr(poly, "geoms", [poly]) if p.geom_type == "Polygon" and p.area > 1.0]
    return max(polys, key=lambda p: p.area) if polys else None


def hash01(*keys):
    """Deterministic pseudo-random number in [0, 1) from integer keys."""
    x = math.sin(sum(k * c for k, c in zip(keys, (12.9898, 78.233, 37.719, 4.581)))) * 43758.5453
    return x - math.floor(x)


def envelope_inset(t, steps=((0.2, 11.0), (0.45, 7.5), (0.7, 4.0), (1.01, 0.5))):
    """How far the pile stays inside the mapped outline at relative height t (0 ground, 1 top).
    `steps` is ((t_upto, inset_m), ...): the pile widens upward in a few tiers, like the
    arms of a dougong bracket set."""
    for t_upto, inset in steps:
        if t < t_upto:
            return inset
    return steps[-1][1]


def end_stagger(line, layer, end, t, short=-2.5, long=4.5, burst=4.0, burst_above=0.4):
    """How far one tube end sticks out past the envelope (m). Mostly between `short` and `long`;
    above relative height `burst_above` a few ends shoot out by `burst` more."""
    r = hash01(line, layer, end)
    out = short + (long - short) * r
    if t > burst_above and hash01(line, layer, end, 3) > 0.88:
        out += burst
    return out


def shape_tube(length, section, mouth=0.72):
    """Square tube lying along x, centred on the origin. Returns (tube, mouths): the mouths are
    two flat panels just proud of the ends, `mouth` x the section wide (the dark open ends)."""
    tube = box(length, section, section)
    h, x = section * mouth / 2, length / 2 + 0.03
    caps = raw_mesh([(x, -h, -h), (x, h, -h), (x, h, h), (x, -h, h), (-x, -h, -h), (-x, h, -h), (-x, h, h), (-x, -h, h)],
                    [[0, 1, 2], [0, 2, 3], [4, 6, 5], [4, 7, 6]])
    return tube, caps


def add_bar_stack(b, frame, outline, z0, z1, section=1.4, pitch=3.0, inset_fn=envelope_inset, gap_chance=0.12,
                  top_layers=3, top_gap_chance=0.5, top_stub=13.0,
                  colors=(RED, BLACK), mouth_colors=(RED_MOUTH, BLACK_MOUTH), names=("red", "black")):
    """Log-pile ("ticou") of square tubes between z0 and z1.

    Layers are `section` thick and lie directly on each other; even layers run along the
    frame's v axis (colour 0), odd layers along u (colour 1). In each layer, lines every `pitch`
    metres are clipped to the outline shrunk by inset_fn(t) and each piece becomes one tube with
    staggered ends. `gap_chance` of the lines are left out (`top_gap_chance` in the last
    `top_layers`, where each tube is also cut to two `top_stub`-long ends so the roof stays
    open in the middle). Adds bars_<name> and bar_ends_<name>.
    Returns per-layer plan areas of the envelope (for tests)."""
    n_layers = int((z1 - z0) / section + 1e-6)
    tubes, mouths, areas = ([], []), ([], []), []
    for k in range(n_layers):
        z = z0 + k * section
        t = (z + section / 2) / z1
        env = biggest(outline.buffer(-inset_fn(t), join_style=2))
        if env is None:
            continue
        areas.append(env.area)
        which = k % 2
        u0, u1, v0, v1 = frame.extent(env)
        lo, hi, a_lo, a_hi = (u0, u1, v0, v1) if which == 0 else (v0, v1, u0, u1)   # across, then along
        for n in range(int(math.ceil(lo / pitch)), int(math.floor(hi / pitch)) + 1):
            c = n * pitch
            if hash01(n, k, 7) < (top_gap_chance if k >= n_layers - top_layers else gap_chance):
                continue
            strip = frame.rect(c - 0.05, c + 0.05, a_lo - 1, a_hi + 1) if which == 0 else frame.rect(a_lo - 1, a_hi + 1, c - 0.05, c + 0.05)
            cut = strip.intersection(env)
            for piece in getattr(cut, "geoms", [cut]):
                if piece.geom_type != "Polygon" or piece.is_empty:
                    continue
                e = frame.extent(piece)
                a0, a1 = (e[2], e[3]) if which == 0 else (e[0], e[1])
                a0 -= end_stagger(n, k, 0, t)
                a1 += end_stagger(n, k, 1, t)
                if a1 - a0 < 3 * section:
                    continue
                spans = [(a0, a1)]
                if k >= n_layers - top_layers and a1 - a0 > 2.5 * top_stub:
                    spans = [(a0, a0 + top_stub), (a1 - top_stub, a1)]
                for s0, s1 in spans:
                    tube, caps = shape_tube(s1 - s0, section)
                    mid = (s0 + s1) / 2
                    for m, dst in ((tube, tubes[which]), (caps, mouths[which])):
                        dst.append(frame.put(m, c, mid, z + section / 2, 90) if which == 0 else frame.put(m, mid, c, z + section / 2))
    for i in (0, 1):
        b.add(f"bars_{names[i]}", merge(tubes[i]), colors[i], "structure")
        b.add(f"bar_ends_{names[i]}", merge(mouths[i]), mouth_colors[i], "ornament")
    return areas


def add_stepped_core(b, outline, heights, inset_fn, behind=2.5, color=GLASS, roof_color=ROOF,
                     names=("core_low", "core_mid", "core_top")):
    """Glass core that follows the envelope `behind` metres inside it, as stacked zones between
    the given heights. Adds one merged part `core_glass`, a `roof_deck` slab on top, and
    registers the zones."""
    top = heights[-1]
    ms = []
    for name, za, zb in zip(names, heights[:-1], heights[1:]):
        poly = biggest(outline.buffer(-(inset_fn((za + zb) / 2 / top) + behind), join_style=2))
        b.add_zone(name, poly, za, zb, levels=max(1, int(round((zb - za) / 5.4))))
        ms.append(extrude(poly, zb - za, za))
    b.add("core_glass", merge(ms), color, "glass")
    b.add("roof_deck", extrude(poly.buffer(-0.5), 0.4, heights[-1]), roof_color, "roof")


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
    main = b.zone("main")
    H = main.top
    section, lobby = 1.4, 3.0   # 25 layers: the top one is red
    frame = PlanFrame(main.polygon.centroid.coords[0], dominant_axis(main.polygon))
    add_stepped_core(b, main.polygon, [0.0, H / 3, 2 * H / 3, H - section], envelope_inset)
    b.mullions("core_low", MULLION, spacing=3.0, depth=0.3, width=0.16, name="lobby_mullions", z0=0.0, z1=lobby)
    b.envelope_areas = add_bar_stack(b, frame, main.polygon, lobby, H, section=section, pitch=3.0)
    south = max((e for e in b.zone("core_low").edges(min_length=6.0) if e.facing in ("S", "SE", "SW")), key=lambda e: e.length)
    add_double_door(b, "door_main", south, south.length / 2, 3.6, 3.2, DOOR_GLASS)
    return b


def run_tests(b):
    for name in ("bars_red", "bars_black", "bar_ends_red", "bar_ends_black", "core_glass", "door_main_left"):
        assert name in b.parts, name
    assert b.storey_count == 7, b.storey_count
    top = b.bounds()[1][2]
    assert abs(top - b.height) < 1.5, f"top {top:.1f}"
    # the pile widens upward
    assert b.envelope_areas[-1] > 1.5 * b.envelope_areas[0]
    # both directions really cross: red and black tubes each number in the hundreds
    assert len(b.parts["bars_red"].mesh.faces) // 12 > 200 and len(b.parts["bars_black"].mesh.faces) // 12 > 200
    assert b.triangle_count() < 60000
    assert len(b.joints) == 2
