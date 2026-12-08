"""长江汇当代美术馆 (Changjianghui Modern Arts), Danzishi: art museum on an irregular mapped outline,
about 30 m, 6 storeys (estimated).

No verified facts on the exterior, so this is a plausible contemporary museum: a stone body with a
few slot windows, a recessed glass clerestory, a dark metal top box, saw-tooth roof lights and a deep
entrance portal on the road side.
"""
import math

import numpy as np

from cityagent.sdk import *

STONE = hex_color("#cfc8b7")
JOINT = hex_color("#b2ab9b")
SLOT = hex_color("#2f3d45")
CLERESTORY = hex_color("#5a7884")
ZINC = hex_color("#57585a")
SEAM = hex_color("#6c6d70")
ROOF = hex_color("#8e8f8a")
MONITOR_GLASS = hex_color("#86a6b0")
PORTAL = hex_color("#3a3b3d")
DOOR = hex_color("#6f8690")
SIGN = hex_color("#c7402d")


# ----------------------------------------------------------------------------- facade systems

def add_stone_joints(b, zone_name, name, color, z0, z1, course=1.2, panel=3.0, line=0.06):
    """Stone cladding pattern: thin horizontal joint lines every `course` metres and vertical ones
    every `panel` metres (offset on alternate courses is skipped: straight grid), flat on the wall."""
    z = b.zone(zone_name)
    ms = []
    for e in z.edges(min_length=2.0):
        for zz in np.arange(z0 + course, z1 - 0.2, course):
            ms.append(wall_panel(e, 0, e.length, zz, zz + line, 0.03))
        n = max(int(round(e.length / panel)), 1)
        for k in range(1, n):
            u = k * e.length / n
            ms.append(wall_panel(e, u - line / 2, u + line / 2, z0, z1, 0.03))
    return b.add(name, merge(ms), color, "wall")


def add_slot_windows(b, zone_name, name, color, storeys, bay=3.0, width=0.7, density=4, seed=3):
    """Sparse tall slot windows: on a `bay` grid, one bay in `density` gets a slot the full clear
    height of the storey. The pattern is deterministic (depends on wall, bay and storey index)."""
    def skip(e, k, si):
        return (k * 7 + si * 5 + e.index * 3 + seed) % density != 0
    return b.window_grid(zone_name, color, bay=bay, width=width, name=name, sill=0.5, head=0.5, storeys=storeys,
                         skip=skip, semantic="window")


def add_recessed_glass_band(b, zone_name, name, z0, z1, inset, glass, mullion, spacing=1.5):
    """Recessed clerestory: the zone outline inset by `inset`, glazed from z0 to z1 with slim
    mullions. Adds zone <name> and parts <name>_glass, <name>_mullions."""
    z = b.zone(zone_name)
    c = b.add_zone(name, z.inset(inset), z0, z1, levels=1)
    b.add(name + "_glass", extrude(c.polygon, z1 - z0, z0), glass, "glass")
    b.mullions(name, mullion, spacing=spacing, depth=0.15, width=0.08, name=name + "_mullions")
    return c


def add_floating_box(b, zone_name, name, z0, z1, overhang, color, seam_color, seam_spacing=1.5, parapet=1.0):
    """Top volume that reads as a box floating over a recessed band: the zone outline pushed out by
    `overhang`, from z0 to z1 plus a parapet, with standing seams every `seam_spacing` metres.
    Adds zone <name> and parts <name>, <name>_seams."""
    z = b.zone(zone_name)
    poly = z.polygon.buffer(overhang, join_style=2) if overhang else z.polygon
    t = b.add_zone(name, poly, z0, z1 + parapet, levels=1)
    b.add(name, extrude(poly, z1 + parapet - z0, z0), color, "wall")
    b.mullions(name, seam_color, spacing=seam_spacing, depth=0.08, width=0.06, name=name + "_seams")
    return t


def shape_sawtooth_monitor(length, width, height):
    """One north-light roof monitor: a wedge `length` long (along y, centred), `width` deep (x from 0
    to width) with its vertical glazed face at x = 0 and the roof sloping down to x = width."""
    m = rotate(extrude([(0, 0), (width, 0), (0, height)], length), 90, (1, 0, 0))
    return translate(m, 0, length / 2, 0)


def add_roof_monitors(b, poly, z, count, bearing_deg, length, width, height, pitch, body, glass):
    """Row of `count` saw-tooth roof lights on a roof at height z, centred on the polygon centroid,
    glazed faces looking towards `bearing_deg` (degrees from +x), spaced `pitch` apart.
    Adds roof_monitors and roof_monitor_glass."""
    c = poly.centroid
    bodies, panes = [], []
    for k in range(count):
        off = (k - (count - 1) / 2) * pitch
        m = translate(shape_sawtooth_monitor(length, width, height), -off, 0, 0)
        g = translate(box(0.08, length - 0.6, height - 0.5, (-0.05, 0, height / 2)), -off, 0, 0)
        for mesh, out in ((m, bodies), (g, panes)):
            out.append(translate(rotate_z(mesh, bearing_deg + 180), c.x, c.y, z))
    b.add("roof_monitors", merge(bodies), body, "roof")
    b.add("roof_monitor_glass", merge(panes), glass, "glass")


def add_wall_portal(b, edge, u_mid, width, height, depth, frame, glass, door, leaf_w=1.6, leaf_h=3.0, name="entrance"):
    """Deep framed entrance on a wall: a box frame `width` x `height` standing `depth` proud, glass
    infill and a two-leaf hinged door. Adds <name>_portal, <name>_glass, door_main_left/right + joints."""
    t = 0.6
    u0, u1 = u_mid - width / 2, u_mid + width / 2
    b.add(name + "_portal", merge(wall_slab(edge, u0, u0 + t, 0, height, depth), wall_slab(edge, u1 - t, u1, 0, height, depth),
                                  wall_slab(edge, u0, u1, height - t, height, depth)), frame, "structure")
    b.add(name + "_glass", wall_slab(edge, u0 + t, u1 - t, 0, height - t, 0.15), glass, "glass")
    for side, sgn in (("left", -1), ("right", 1)):
        leaf = wall_slab(edge, u_mid + (sgn - 1) / 2 * leaf_w, u_mid + (sgn + 1) / 2 * leaf_w, 0, leaf_h, 0.25)
        b.add(f"door_main_{side}", leaf, door, "door")
        b.joint(f"door_main_{side}_hinge", "revolute", f"door_main_{side}", edge.point(u_mid + sgn * leaf_w, 0, 0.2), (0, 0, 1), 0.0, 1.4)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    z = b.zone("main")
    st = z.storeys
    z_body = st[-3].z1          # stone body: all but the top two storeys
    z_box = st[-2].z1           # clerestory: the storey below the top one

    b.add("gallery_wall", extrude(z.polygon, z_body), STONE, "wall")
    add_stone_joints(b, "main", "stone_joints", JOINT, 0.0, z_body)
    add_slot_windows(b, "main", "slot_windows", SLOT, st[:-2])
    add_recessed_glass_band(b, "main", "clerestory", z_body, z_box, 2.0, CLERESTORY, ZINC)
    box_zone = add_floating_box(b, "main", "top_box", z_box, z.top - 1.0, 0.0, ZINC, SEAM)
    b.add("roof_slab", extrude(z.inset(0.5), 0.12, z.top - 0.04), ROOF, "roof")

    # saw-tooth roof lights square to the longest wall, glazed side to the north
    long_e = max(z.edges(), key=lambda e: e.length)
    bearing = long_e.angle if math.sin(math.radians(long_e.angle)) > 0 else long_e.angle + 180
    add_roof_monitors(b, z.inset(6.0), z.top, count=5, bearing_deg=bearing, length=20.0, width=4.0, height=3.0,
                      pitch=5.0, body=ZINC, glass=MONITOR_GLASS)

    # entrance on the longest wall that looks towards the road on the south-east
    road = [e for e in z.edges(min_length=12.0) if e.facing in ("S", "SE", "E")]
    front = max(road or z.edges(), key=lambda e: e.length)
    add_wall_portal(b, front, front.length * 0.5, width=11.0, height=8.0, depth=2.4, frame=PORTAL, glass=CLERESTORY, door=DOOR)
    b.add("sign_museum", wall_slab(front, front.length * 0.5 + 8.0, front.length * 0.5 + 8.9, 3.0, 13.0, 0.5), SIGN, "sign")
    return b


def run_tests(b):
    z = b.zone("main")
    assert len(z.storeys) == 6 and abs(z.top - 30.0) < 0.01
    top = b.bounds()[1][2]
    assert z.top <= top <= z.top + 4.0, top
    c = b.zone("clerestory")
    assert z.polygon.contains(c.polygon), "the clerestory is recessed inside the outline"
    assert b.parts["top_box"].mesh.bounds[0][2] >= c.top - 0.01, "the top box floats above the clerestory"
    m = b.parts["roof_monitors"].mesh.bounds
    fb = z.polygon.bounds
    assert m[0][0] > fb[0] and m[1][0] < fb[2] and m[0][1] > fb[1] and m[1][1] < fb[3], "roof lights stay on the roof"
    assert len(b.joints) == 2
