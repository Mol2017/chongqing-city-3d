"""Museum, exhibition-hall and plaza elements: sparse slot windows, a top volume floating over a
recessed glass band, saw-tooth roof lights, a monumental framed portal, plaza paving patterns.

Merged from the Changjianghui art museum (add_slot_windows, add_recessed_glass_band +
add_floating_box, add_roof_monitors, add_wall_portal), the Planning Exhibition Hall
(add_entrance_portal), the Gospel Church (add_pointed_portal), Qianfo Temple (gate frame) and
Chaotianmen Square (add_plaza_rings, add_paving_pattern).
Roof terraces, roof gardens, skylight vaults, belt bands, fins and plain door pairs are in the
modern family and are not repeated here.
"""
from cityagent.sdk import *
import math
import numpy as np
from cityagent.skills.trad_common import *
from cityagent.skills.trad_gate import shape_arch_panel


def add_slot_windows(b, zone_name, bay=3.0, width=0.7, density=4, seed=3, first_level=1, last_level=None, facing=None,
                     color=_GLASS, name="slots"):
    """Sparse tall slot windows on an otherwise blank stone wall (museum, archive, substation):
    on a `bay` grid, one bay in `density` gets a slot `width` wide over the full clear height of
    the storey. The pattern is deterministic (it depends on wall, bay, storey and `seed`).
    Parts: <name> (semantic "window"). Cost: 2 triangles per slot."""
    zone = b.zone(zone_name)
    ms = []
    dens = max(int(density), 1)
    for e in _pick_edges(zone, facing, min_length=3.0):
        n = int((e.length - 2.0) // bay)
        if n < 1:
            continue
        start = (e.length - n * bay) / 2
        for si, s in enumerate(_levels(zone, first_level, last_level)):
            if s.height < 1.6:
                continue
            for k in range(n):
                if (k * 7 + si * 5 + e.index * 3 + int(seed)) % dens:
                    continue
                u = start + k * bay + (bay - width) / 2
                ms.append(wall_panel(e, u, u + width, s.z0 + 0.5, s.z1 - 0.5, 0.06))
    _put(b, name, ms, color, "window")
    return len(ms)


def add_floating_box(b, zone_name, levels=1, band_height=None, inset=1.0, overhang=0.6, parapet=1.0, seam_spacing=1.5, detail=0,
                     wall=_STONE_LIGHT, glass=_GLASS, box_color=_STONE_LIGHT, seam_color=_STONE, name="floating"):
    """Top volume that reads as a box floating over a recessed glass band (museum, gallery). Builds
    the whole zone itself (do not add a mass): the body up to the band, a clerestory band of glass
    pulled in by `inset` with slim mullions, and above it the top `levels` storeys as a blank box
    pushed out by `overhang`, `parapet` taller than the zone, with standing seams every
    `seam_spacing` metres. `band_height` defaults to the storey under the box. detail 0 draws
    mullions and seams as flat lines, detail 1 as real fins (they read from further away).
    Parts: <name>_body, <name>_glass, <name>_mullions, <name>_box, <name>_seams. Also registers the
    zones <name>_band and <name>_box (for windows or signs on them).
    Cost: about 40 triangles + 2 per seam and 2 per mullion (about 350 on a 36 x 22 m block);
    12 per seam / mullion at detail 1 (about 1,900)."""
    zone = b.zone(zone_name)
    st = _levels(zone)
    k = min(max(int(levels), 1), max(len(st) - 2, 1))
    if len(st) >= 3:
        z_box = st[-k].z0
        bh = band_height if band_height else st[-k - 1].height
    else:
        z_box = zone.top - 0.4 * zone.height
        bh = band_height if band_height else 0.2 * zone.height
    bh = min(bh, 0.6 * (z_box - zone.base))
    z_band = z_box - bh
    inner = zone.inset(min(inset, 0.2 * oriented_box(zone.polygon)[2]))
    outer = zone.polygon.buffer(overhang, join_style=2) if overhang > 0 else zone.polygon
    _put(b, f"{name}_body", extrude(zone.polygon, z_band - zone.base, zone.base), wall, "wall")
    _put(b, f"{name}_glass", extrude(inner, bh, z_band), glass, "glass")
    mull, seams = [], []
    for e in Zone(name, inner, z_band, z_box).edges(min_length=1.0):
        for u in _bay_us(e.length, 1.5):
            mull.append(wall_slab(e, u - 0.04, u + 0.04, z_band, z_box, 0.15) if detail >= 1 else wall_panel(e, u - 0.05, u + 0.05, z_band, z_box, 0.05))
    _put(b, f"{name}_mullions", mull, seam_color, "structure")
    top = zone.top + parapet
    for zn, zp, za, zb in ((f"{name}_band", inner, z_band, z_box), (f"{name}_box", outer, z_box, top)):
        if zn not in b.zones:
            b.add_zone(zn, zp, za, zb, levels=1)
    _put(b, f"{name}_box", extrude(outer, top - z_box, z_box), box_color, "wall")
    if seam_spacing > 0:
        for e in Zone(name, outer, z_box, top).edges(min_length=1.0):
            for u in _bay_us(e.length, seam_spacing)[1:-1]:
                seams.append(wall_slab(e, u - 0.03, u + 0.03, z_box, top, 0.08) if detail >= 1 else wall_panel(e, u - 0.03, u + 0.03, z_box, top, 0.04))
    _put(b, f"{name}_seams", seams, seam_color, "structure")
    return top


def add_roof_monitors(b, zone_name, count=None, width=3.0, height=2.0, length_ratio=0.7, pitch=None, toward="N",
                      body=_STONE_LIGHT, glass=_GLASS, name="monitors"):
    """Row of saw-tooth roof lights (north-light monitors) on the roof of a zone: wedges `width`
    deep and `height` tall with one vertical glazed face, lined up along the long axis of the plan
    every `pitch` metres (default 1.6 x width), each spanning `length_ratio` of the short side.
    The glazed faces look towards the end of the long axis nearest the compass point `toward`.
    `count` defaults to what fits (12 at most).
    Parts: <name>, <name>_glass. Cost: 20 triangles per monitor."""
    zone = b.zone(zone_name)
    (cx, cy), L, W, ang = _main_rect(zone.polygon)
    width = min(width, 0.3 * L)
    step = pitch if pitch else 1.6 * width
    n = int(count) if count else max(1, min(int((L - 2.0) // step), 12))
    length = max(length_ratio * W, 1.0)
    dirs = {"N": (0, 1), "NE": (1, 1), "E": (1, 0), "SE": (1, -1), "S": (0, -1), "SW": (-1, -1), "W": (-1, 0), "NW": (-1, 1)}
    want = dirs.get(toward, (0, 1))
    a = math.radians(ang)
    turn = ang + _HALF if (-math.cos(a)) * want[0] + (-math.sin(a)) * want[1] < 0 else ang
    wedge = rotate(extrude([(0, 0), (width, 0), (0, height)], length), _QUARTER, (1, 0, 0))
    wedge = translate(wedge, 0, length / 2, 0)
    pane = box(0.08, max(length - 0.6, 0.4), max(height - 0.5, 0.3), (-0.05, 0, height / 2))
    bodies, panes = [], []
    for k in range(n):
        off = (k - (n - 1) / 2) * step - width / 2
        for mesh, bag in ((wedge, bodies), (pane, panes)):
            bag.append(translate(rotate_z(translate(mesh, off, 0, 0), turn), cx, cy, zone.top))
    _put(b, name, bodies, body, "roof")
    _put(b, f"{name}_glass", panes, glass, "glass")
    return n


def add_framed_portal(b, zone_name, facing="front", width=6.0, height=4.5, depth=1.0, pointed=0.0, canopy=0.0,
                      leaf_width=1.2, leaf_height=2.6, swing=1.4, frame=_STONE_LIGHT, glass=_GLASS, door=_TIMBER_LIGHT,
                      name="entrance"):
    """Monumental entrance in the middle of a wall: a deep box frame `width` x `height` standing
    `depth` proud of the wall, glass infill, and a pair of hinged door leaves (revolute joints).
    `canopy` > 0 adds a flat canopy reaching that much further out above the doors.
    `facing` may also be a bearing in degrees (from east, counter-clockwise): the portal then stands
    where a ray from the middle of the plan at that bearing meets the outline, on a straight
    stand-in wall. This is used automatically on curved / many-sided outlines whose wall segments
    are shorter than the portal.
    pointed > 0 makes it a pointed (Gothic) doorway instead: a moulded arch surround with a dark
    tympanum, `pointed` = arch rise / width. Sizes shrink to fit a short wall or a low zone.
    Parts: <name>_portal, <name>_glass (, <name>_canopy), <name>_left, <name>_right; joints
    <name>_left_hinge, <name>_right_hinge. Cost: about 80 triangles (pointed: 130)."""
    zone = b.zone(zone_name)
    sink = 0.0
    if isinstance(facing, (int, float)):
        e, sink = _wall_at_bearing(zone.polygon, float(facing), width), 1.0
    else:
        e = _one_edge(zone, facing, 1.5)
        if e.length < 0.8 * width and len(zone.polygon.exterior.coords) > 12:
            e, sink = _wall_at_bearing(zone.polygon, math.degrees(math.atan2(e.normal[1], e.normal[0])), width), 1.0
    if sink:                               # set the stand-in wall back into the curve
        e = Edge(e.origin - e.normal * sink, e.direction, e.normal, e.length, e.index)
    w = min(width, 0.8 * e.length) if not sink else width
    h = min(height, zone.height - 0.2)
    z0 = zone.base
    u = e.length / 2
    lw = min(leaf_width, 0.5 * w - 0.05)
    lh = min(leaf_height, 0.8 * h)
    if pointed and pointed > 0:
        _put(b, f"{name}_portal", place_on_wall(shape_arch_panel(w + 0.9, h + 0.5, 0.22, pointed), e, u, z0), frame, "ornament")
        _put(b, f"{name}_glass", place_on_wall(shape_arch_panel(w, h, 0.28, pointed), e, u, z0), glass, "window")
        lw, front = min(lw, w / 2 - 0.05), 0.3 + sink
    else:
        t = min(max(0.12 * w, 0.3), 0.7)
        d = max(depth, 0.2) + sink
        ms = [wall_slab(e, u - w / 2, u - w / 2 + t, z0, z0 + h, d), wall_slab(e, u + w / 2 - t, u + w / 2, z0, z0 + h, d),
              wall_slab(e, u - w / 2, u + w / 2, z0 + h - t, z0 + h, d)]
        _put(b, f"{name}_portal", ms, frame, "structure")
        _put(b, f"{name}_glass", wall_slab(e, u - w / 2 + t, u + w / 2 - t, z0, z0 + h - t, 0.5 * depth + sink if sink else 0.15), glass, "glass")
        if canopy > 0:
            _put(b, f"{name}_canopy", wall_slab(e, u - w / 2 - 0.5, u + w / 2 + 0.5, z0 + lh + 0.6, z0 + lh + 0.9, d + canopy), frame, "structure")
        lw, front = min(lw, (w - 2 * t) / 2), (0.5 * depth + sink + 0.02 if sink else 0.17)
    for side, sgn in (("left", -1), ("right", 1)):
        u0, u1 = sorted((u, u + sgn * lw))
        leaf = translate(wall_slab(e, u0, u1, z0 + 0.03, z0 + lh, 0.08, inset=0.0), e.normal[0] * front, e.normal[1] * front, 0)
        b.add(f"{name}_{side}", leaf, door, "door")
        b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", e.point(u + sgn * lw, z0, front + 0.04), (0, 0, 1),
                0.0 if sgn > 0 else -swing, swing if sgn > 0 else 0.0)
    return e


def add_paving_pattern(b, zone_name, rings=3, ring_width=0.8, spacing=None, first_radius=None, axis_width=0.0,
                       axis_bearing=None, centre_radius=0.0, z=None,
                       color=_STONE_DARK, centre_color=_STONE_LIGHT, name="paving"):
    """Paving pattern flush on the deck of a plaza or terrace zone (at z, default the zone top):
    `rings` thin concentric bands round the middle of the zone, `spacing` apart (default: evenly
    out to the edge), the first at `first_radius` (default: one spacing), an axial band `axis_width` wide through the middle along the long axis, or along
    `axis_bearing` degrees from east (0 = none), and a centre
    disc of `centre_radius` (0 = none; a marker such as a zero-kilometre plate). Everything is
    clipped to the zone outline.
    Parts: <name>_bands (, <name>_centre). Cost: about 250 triangles per full ring."""
    zone = b.zone(zone_name)
    zt = zone.top if z is None else z
    (ox, oy), L, W, ang = oriented_box(zone.polygon)
    cx, cy = _centre_inside(zone.polygon)
    deck = zone.inset(min(0.3, 0.05 * W))
    step = spacing if spacing else W / (2.0 * (max(int(rings), 0) + 1))
    rw = min(ring_width, 0.4 * step)
    ms = []

    def lay(shape, lift):
        for p in getattr(shape, "geoms", [shape]):
            if p.geom_type == "Polygon" and p.area > 0.3:
                ms.append(extrude(p, 0.03, zt + lift))

    for k in range(1, int(rings) + 1):
        r = (first_radius if first_radius else step) + (k - 1) * step
        band = Polygon(ring(r + rw / 2, n=32, center=(cx, cy)), [ring(r - rw / 2, n=32, center=(cx, cy))[::-1]])
        lay(band.intersection(deck), 0.0)
    if axis_width > 0:
        strip = Polygon(_rect_points((cx, cy), 2 * L, axis_width, ang if axis_bearing is None else axis_bearing))
        lay(strip.intersection(deck), 0.01)
    _put(b, f"{name}_bands", ms, color, "floor")
    if centre_radius > 0:
        _put(b, f"{name}_centre", cylinder(min(centre_radius, 0.4 * W), 0.06, 24, (cx, cy, zt)), centre_color, "floor")
    return len(ms)
