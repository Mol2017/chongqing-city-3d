"""Chongqing Grand Theatre (重庆大剧院), gmp, 2009: a 64 m faceted jade-glass "ship" on a stone plinth.

The mapped outline is a stepped lens. It is read as 11 parallel strips along the long axis;
each strip is one glass shard (a side profile swept across the strip). Two fly towers stand
back to back amidships, the roofline falls to bow and stern, and the three centre shards
overhang the entrance stairs at both ends.
"""
import math

import numpy as np

from cityagent.sdk import *

GLASS = hex_color("#7db19b")
STRIP = hex_color("#c3e1d1")
RIB = hex_color("#4f8572")
JOINT = hex_color("#2e4a43")
FOYER = hex_color("#2f5a5a")
STONE = hex_color("#aaa598")
COPING = hex_color("#c2beb2")
SLOT = hex_color("#4a4f4c")
FRAME = hex_color("#d5d8d2")
DOOR = hex_color("#3b5552")

PLINTH_H = 7.0
GAP = 0.6            # shadow joint between neighbouring shards
Y_BREAKS = [-49.2, -41.6, -33.3, -25.7, -16.5, -7.0, 3.5, 13.0, 22.6, 31.2, 42.1, 50.3]

# Roofline of each strip, south to north: (x, z) control points; the first and last x are
# snapped to the strip ends. `west` / `east` describe the end faces, see shape_shard_profile.
PROW = dict(inset=14.0, undercut=11.0)
LEAN = 0.10          # tumblehome of the long faces (horizontal metres per metre of height)
SHARDS = [
    dict(top=[(0, 16), (20, 27), (0, 18)], west=dict(inset=-5), east=dict(inset=4)),
    dict(top=[(0, 20), (-5, 36), (58, 31), (0, 22)], west=dict(inset=5), east=dict(inset=-6)),
    dict(top=[(0, 22), (-25, 38), (55, 45), (0, 24)], west=dict(inset=-7), east=dict(inset=6)),
    dict(top=[(0, 30), (5, 52), (66, 44), (0, 27)], west=dict(inset=8), east=dict(inset=-5)),
    dict(top=[(0, 29), (-34, 48), (38, 57), (0, 31)], trim=(7, 5),
         west=dict(inset=7, undercut=11, nose=23), east=dict(inset=9, undercut=11, nose=24)),
    dict(top=[(0, 39), (-14, 46), (-9, 64), (50, 64), (57, 44), (0, 41)],
         west=dict(nose=27, **PROW), east=dict(nose=29, **PROW)),
    dict(top=[(0, 27), (-47, 49), (-42, 58), (4, 58), (9, 46), (0, 33)], trim=(5, 8),
         west=dict(inset=9, undercut=11, nose=22), east=dict(inset=6, undercut=11, nose=25)),
    dict(top=[(0, 31), (-22, 45), (48, 52), (0, 26)], west=dict(inset=-6), east=dict(inset=8)),
    dict(top=[(0, 24), (0, 44), (68, 37), (0, 22)], west=dict(inset=7), east=dict(inset=-6)),
    dict(top=[(0, 21), (22, 37), (0, 18)], west=dict(inset=-6), east=dict(inset=5)),
    dict(top=[(0, 18), (30, 29), (0, 15)], west=dict(inset=4), east=dict(inset=-5)),
]


# ----------------------------------------------------------------------------- shapes

def shape_shard_profile(x0, x1, z_base, top, west=None, east=None):
    """Side view (x-z polygon) of one crystalline shard between x0 and x1.

    `top` is the roofline as (x, z) points from west to east; its first and last x are snapped
    to the ends. An end is a dict: inset > 0 = the face leans outward (foot set back by `inset`),
    inset < 0 = the face leans back (top set back). With `undercut` (and `nose`) the foot is a
    vertical wall `undercut` high set back by `inset`, and a soffit runs out to the nose at
    height `nose`: a prow hanging over an entrance."""
    west, east = west or {}, east or {}
    top = [list(p) for p in top]

    def end(e, x_end, sign, z_top):
        ins = e.get("inset", 0.0)
        if ins < 0:                                   # leaning back
            return [(x_end, z_base)], x_end + sign * -ins
        if e.get("undercut"):
            xf = x_end + sign * ins
            return [(xf, z_base), (xf, z_base + e["undercut"]), (x_end, min(e.get("nose", z_top - 4), z_top - 1))], x_end
        return [(x_end + sign * ins, z_base)], x_end

    wpts, top[0][0] = end(west, x0, +1, top[0][1])
    epts, top[-1][0] = end(east, x1, -1, top[-1][1])
    # counter-clockwise: west foot (bottom-up reversed), east foot, roofline east to west
    ring = [wpts[0]] + [epts[0]] + epts[1:] + [tuple(p) for p in top[::-1]] + wpts[:0:-1]
    return Polygon(ring)


def shape_profile_slab(profile, y0, y1, lean=0.0, z_ref=0.0):
    """Prism: a polygon drawn in the x-z plane swept from y0 to y1 (a wall-like slab seen in
    elevation). `lean` shears it sideways: y shifts by lean * (z - z_ref), so both long faces tilt."""
    m = rotate(extrude(profile, y1 - y0), 90, (1, 0, 0))     # (x, y, z) -> (x, -z, y)
    m = translate(m, 0, y1, 0)
    if lean:
        v = m.vertices.copy()
        v[:, 1] += lean * (v[:, 2] - z_ref)
        m.vertices = v
    return m


def shape_slab_strips(profile, y0, y1, z_from, z_to, pitch, band, proud, lean=0.0, z_ref=0.0, roof_clear=0.35):
    """Horizontal strips wrapping the long faces and the ends of a profile slab (not its roof):
    one flat prism every `pitch` metres, `band` high, standing `proud` off the faces.
    Reads as layered glass / louvres / strata."""
    low = affinity.translate(profile, 0, -roof_clear)
    fat = affinity.translate(low, proud, 0).union(affinity.translate(low, -proud, 0))
    x0, _, x1, _ = fat.bounds
    out = []
    z = z_from
    while z + band <= z_to:
        cut = fat.intersection(Polygon([(x0 - 1, z), (x1 + 1, z), (x1 + 1, z + band), (x0 - 1, z + band)]))
        for g in getattr(cut, "geoms", [cut]):
            if g.geom_type == "Polygon" and g.area > 0.3:
                out.append(shape_profile_slab(g, y0 - proud, y1 + proud, lean, z_ref))
        z += pitch
    return out


def shape_slab_ribs(profile, y0, y1, spacing, width, proud, lean=0.0, z_ref=0.0):
    """Thin ribs wrapping a profile slab over both long faces and the roof, one every `spacing`
    metres along it: the seams of a panelled glass (or metal) skin."""
    x0, zb, x1, zt = profile.bounds
    fat = affinity.translate(profile, 0, proud).union(profile)
    out = []
    n = int((x1 - x0) // spacing)
    start = x0 + ((x1 - x0) - n * spacing) / 2
    for k in range(n + 1):
        x = start + k * spacing
        cut = fat.intersection(Polygon([(x - width / 2, zb - 1), (x + width / 2, zb - 1), (x + width / 2, zt + 1), (x - width / 2, zt + 1)]))
        for g in getattr(cut, "geoms", [cut]):
            if g.geom_type == "Polygon" and g.area > 0.2:
                out.append(shape_profile_slab(g, y0 - proud, y1 + proud, lean, z_ref))
    return out


def footprint_strips(poly, y_breaks):
    """Split an axis-aligned stepped outline into strips: [(y0, y1, x0, x1)] using the extent of
    the outline along the mid-line of every strip."""
    out = []
    for y0, y1 in zip(y_breaks[:-1], y_breaks[1:]):
        ym = (y0 + y1) / 2
        hit = poly.intersection(Polygon([(-1e4, ym - 0.2), (1e4, ym - 0.2), (1e4, ym + 0.2), (-1e4, ym + 0.2)]))
        bx = hit.bounds
        out.append((y0, y1, bx[0], bx[2]))
    return out


def shape_stair(width, run, rise, steps):
    """Solid stair flight: climbs along +x from (0, 0) to (run, rise), `width` wide, centred on y=0."""
    t, r = run / steps, rise / steps
    return merge([box(run - k * t, width, r, (k * t + (run - k * t) / 2, 0, k * r + r / 2)) for k in range(steps)])


# ----------------------------------------------------------------------------- elements

def add_plinth(b, zone_name, color, coping_color, slot_color, coping_h=0.5, slot_z=2.6, slot_h=1.1):
    """Stone plinth for a zone with a thin projecting coping and a recessed dark slot band."""
    z = b.zone(zone_name)
    b.add("plinth", extrude(z.polygon, z.height - coping_h, z.base), color, "wall")
    b.add("plinth_coping", extrude(z.polygon.buffer(0.25, join_style=2), coping_h, z.top - coping_h), coping_color, "ornament")
    slots = [wall_panel(e, 1.5, e.length - 1.5, z.base + slot_z, z.base + slot_z + slot_h, 0.05)
             for e in z.edges(min_length=12.0)]
    b.add("plinth_slot", merge(slots), slot_color, "window")


def add_glass_shards(b, strips, specs, z_base, gap, glass, strip_color, joint_color, pitch=2.0, band=1.45,
                     proud=0.12, lean=0.0, axis_y=0.0, rib_color=None, rib_spacing=6.0, rib_width=0.3):
    """Faceted glass shell made of parallel shards. `strips` = [(y0, y1, x0, x1)], `specs` = one
    dict(top, west, east, trim) per strip (see shape_shard_profile; trim shortens the strip at
    its west / east end). Strips south of `axis_y` lean north by `lean`, those north of it lean
    south (a hull-like tumblehome); the strip on the axis stands upright. Adds the glass bodies,
    the frosted horizontal strips, the dark shadow joints between neighbours and (with
    `rib_color`) the panel seams that wrap faces and roofs."""
    profiles, leans, bodies, bands, joints, ribs = [], [], [], [], [], []
    for (y0, y1, x0, x1), s in zip(strips, specs):
        tw, te = s.get("trim", (0.0, 0.0))
        p = shape_shard_profile(x0 + tw, x1 - te, z_base, s["top"], s.get("west"), s.get("east"))
        ln = 0.0 if y0 < axis_y < y1 else (lean if y1 <= axis_y else -lean)
        profiles.append(p); leans.append(ln)
        bodies.append(shape_profile_slab(p, y0 + gap / 2, y1 - gap / 2, ln, z_base))
        bands += shape_slab_strips(p, y0 + gap / 2, y1 - gap / 2, z_base + 0.4, p.bounds[3], pitch, band, proud, ln, z_base)
        if rib_color is not None:
            ribs += shape_slab_ribs(p, y0 + gap / 2, y1 - gap / 2, rib_spacing, rib_width, proud + 0.05, ln, z_base)
    for k, (y0, y1, _, _) in enumerate(strips[:-1]):
        core = profiles[k].intersection(profiles[k + 1]).buffer(-0.9, join_style=2)
        ln = leans[k] if abs(leans[k]) >= abs(leans[k + 1]) else leans[k + 1]
        for g in getattr(core, "geoms", [core]):
            if g.geom_type == "Polygon" and g.area > 1:
                joints.append(shape_profile_slab(g, y1 - gap / 2 - 0.15, y1 + gap / 2 + 0.15, ln, z_base))
    b.add("shard_glass", merge(bodies), glass, "glass")
    b.add("shard_strips", merge(bands), strip_color, "glass")
    b.add("shard_joints", merge(joints), joint_color, "structure")
    if ribs:
        b.add("shard_ribs", merge(ribs), rib_color, "structure")
    return profiles


def add_stair_flight(b, name, foot, heading_deg, width, run, rise, steps, color):
    """Entrance stair starting at `foot` (x, y, z) and climbing towards `heading_deg` (0 = +x)."""
    m = translate(rotate_z(shape_stair(width, run, rise, steps), heading_deg), *foot)
    b.add(name, m, color, "ground")
    def on_stair(mesh):
        return translate(rotate_z(mesh, heading_deg), *foot)
    rails, nosings = [], []
    for y in (-width * .37, 0, width * .37):
        for f in np.linspace(.035, .97, 7):
            z = rise * f
            rails.append(cylinder(.047, .93, 8, (run*f, y, z)))
        rails.append(beam((run*.035,y,rise*.035+.91), (run*.97,y,rise*.97+.91), .09))
    for i in range(3, steps, 5):
        x = i*run/steps+.035
        for y in (-width*.27,width*.27):
            nosings.append(box(.065,1.3,.055,(x,y,(i+1)*rise/steps+.001)))
    b.add(name + "_rails", on_stair(merge(rails)), hex_color("#7b8580"), "structure")
    b.add(name + "_lights", on_stair(merge(nosings)), hex_color("#e5cd9d"), "ornament")



def add_foyer_wall(b, tag, centre, facing_deg, width, z0, height, bay, glass, frame, door_color,
                   door_w=1.1, door_h=2.8, swing=1.4):
    """Glazed foyer wall `width` wide and `height` high whose outside looks towards `facing_deg`
    (0 = +x). Adds glass, a mullion frame and a pair of hinged doors at the centre.
    Parts: foyer_glass_<tag>, foyer_frame_<tag>, door_<tag>_l, door_<tag>_r (+ hinges)."""
    a = math.radians(facing_deg)
    n = np.array([math.cos(a), math.sin(a)])          # outward
    d = np.array([-n[1], n[0]])                       # along the wall

    def at(u, z, out=0.0):
        p = np.asarray(centre[:2]) + d * u + n * out
        return (p[0], p[1], z)

    def slab(u0, u1, za, zb, depth, out):
        m = rotate_z(box(depth, u1 - u0, zb - za), facing_deg)
        return translate(m, *at((u0 + u1) / 2, (za + zb) / 2, out))

    b.add(f"foyer_glass_{tag}", slab(-width / 2, width / 2, z0, z0 + height, 0.2, 0.0), glass, "glass")
    n_bay = max(int(round(width / bay)), 1)
    fr = [slab(-width / 2 + k * width / n_bay - 0.09, -width / 2 + k * width / n_bay + 0.09, z0, z0 + height, 0.3, 0.12)
          for k in range(n_bay + 1)]
    fr += [slab(-width / 2, width / 2, z0 + zz - 0.1, z0 + zz + 0.1, 0.3, 0.12) for zz in (0.1, door_h + 0.3, height - 0.1)]
    b.add(f"foyer_frame_{tag}", merge(fr), frame, "structure")
    for side, sgn in (("l", -1), ("r", +1)):
        leaf = slab(sgn * door_w / 2 - door_w / 2, sgn * door_w / 2 + door_w / 2, z0 + 0.2, z0 + 0.2 + door_h, 0.08, 0.32)
        name = f"door_{tag}_{side}"
        b.add(name, leaf, door_color, "door")
        b.joint(f"{name}_hinge", "revolute", name, at(sgn * door_w, z0 + 0.2, 0.32), (0, 0, sgn), 0.0, swing)


# ----------------------------------------------------------------------------- building

def build_building(spec):
    b = Building(spec)
    strips = footprint_strips(b.footprint, Y_BREAKS)
    prow = [i for i, s in enumerate(SHARDS) if s["west"].get("undercut")]
    ys, yn = strips[prow[0]][0], strips[prow[-1]][1]
    xw, xe = strips[prow[0]][2], strips[prow[0]][3]
    stair_run = PROW["inset"] - 3.0

    # L1: stone plinth = footprint minus the two stair wells under the prows
    wells = [Polygon([(xw - 1, ys), (xw + stair_run, ys), (xw + stair_run, yn), (xw - 1, yn)]),
             Polygon([(xe + 1, ys), (xe - stair_run, ys), (xe - stair_run, yn), (xe + 1, yn)])]
    outline = b.footprint.buffer(-0.3, join_style=2)
    for w in wells:
        outline = outline.difference(w)
    b.add_zone("plinth", outline, 0.0, PLINTH_H, levels=2)
    add_plinth(b, "plinth", STONE, COPING, SLOT)
    ym = (ys + yn) / 2
    add_stair_flight(b, "stairs_west", (xw + 0.3, ym, 0.0), 0.0, yn - ys - 1.0, stair_run - 0.3, PLINTH_H, 37, COPING)
    add_stair_flight(b, "stairs_east", (xe - 0.3, ym, 0.0), 180.0, yn - ys - 1.0, stair_run - 0.3, PLINTH_H, 37, COPING)

    # L3/L4: the glass shards
    add_glass_shards(b, strips, SHARDS, PLINTH_H, GAP, GLASS, STRIP, JOINT, lean=LEAN, axis_y=-1.75, rib_color=RIB)

    # foyers under the prows
    add_foyer_wall(b, "west", (xw + PROW["inset"] - 0.2, ym), 180.0, yn - ys - GAP - 0.6, PLINTH_H, PROW["undercut"] - 0.3,
                   3.6, FOYER, FRAME, DOOR)
    add_foyer_wall(b, "east", (xe - PROW["inset"] + 0.2, ym), 0.0, yn - ys - GAP - 0.6, PLINTH_H, PROW["undercut"] - 0.3,
                   3.6, FOYER, FRAME, DOOR)
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 64.0) < 0.6, f"top {hi[2]:.1f}"
    fx0, fy0, fx1, fy1 = b.footprint.bounds
    assert lo[0] > fx0 - 1 and hi[0] < fx1 + 1 and lo[1] > fy0 - 1 and hi[1] < fy1 + 1, "shell leaves the footprint"
    assert len(SHARDS) == len(Y_BREAKS) - 1 == 11
    for n in ("plinth", "shard_glass", "shard_strips", "shard_joints", "foyer_glass_west", "foyer_glass_east"):
        assert n in b.parts, n
    assert len(b.joints) == 4
    assert b.triangle_count() < 120_000
