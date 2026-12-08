"""Modern towers, L4 street-level elements: canopies, doors (with joints), entrance stairs, stepped bases.

All of them pick a wall with `facing` (None = longest wall, compass point(s), or a bearing in
degrees) and sit at `position` (0..1) along it. `out` moves them off the wall when the foot of the
building is wrapped in a plinth (add_lobby_base(proud=...)); `lift` raises a door to a landing.
"""
from cityagent.sdk import *
from cityagent.skills.modern_common import *


def add_entrance_canopy(b, zone_name, facing=None, position=0.5, width=12.0, depth=4.5, height=None, thickness=0.35,
                        support="rods", count=2, color=_METAL, support_color=_STEEL, rod_rise=3.5, out=0.0,
                        name=None):
    """Flat entrance canopy projecting `depth` m from a wall at `height` above the zone's foot
    (default: just over the ground storey). support="rods": hung on `count` tie rods from the wall
    above; "columns": a hotel drop-off (porte cochere) carried on `count` round columns along its
    outer edge; "none": plain cantilever.
    Parts: <name>, <name>_rods or <name>_columns; name defaults to "<zone>_canopy".
    Cost: 12 triangles + 12 per rod / 32 per column."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    st = _storeys(z)
    zc = z.base + (height if height is not None else min(st[0].height + 0.2, 6.0))
    zc = min(zc, z.top - thickness)
    u0, u1 = _span(e, position, width=width, margin=0.3)
    w = u1 - u0
    depth = max(depth, 0.6)
    name = name or f"{zone_name}_canopy"
    b.add(name, wall_slab(e, u0, u1, zc, zc + thickness, depth + out), color, "roof")
    n = max(int(count), 0)
    if support == "rods" and n:
        top = min(zc + rod_rise, z.top)
        rods = [tube([e.point(u0 + (k + 0.5) * w / n, top, out), e.point(u0 + (k + 0.5) * w / n, zc + thickness, out + depth * 0.85)], 0.06, 6)
                for k in range(n)]
        if top - zc > 0.6:
            b.add(f"{name}_rods", merge(rods), support_color, "structure")
    elif support == "columns" and n:
        r = min(0.35, depth * 0.1)
        m = min(0.6, w * 0.1)
        us = [u0 + w / 2] if n == 1 else [u0 + m + k * (w - 2 * m) / (n - 1) for k in range(n)]
        cols = [cylinder(r, zc - z.base, 8, base=tuple(e.point(u, z.base, out + depth - m))) for u in us]
        b.add(f"{name}_columns", merge(cols), support_color, "column")
    return e


def _sector(r_in, r_out, deg0, deg1, height, z=0.0, center=(0.0, 0.0), steps=6):
    a = np.radians(np.linspace(deg0, deg1, steps + 1))
    outer = [(center[0] + r_out * math.cos(t), center[1] + r_out * math.sin(t)) for t in a]
    inner = [(center[0] + r_in * math.cos(t), center[1] + r_in * math.sin(t)) for t in a[::-1]]
    return extrude(outer + inner, height, z)


def shape_annular_sector(r_in=1.5, r_out=1.6, deg0=0.0, deg1=45.0, height=2.8, z=0.0, center=(0.0, 0.0), steps=6):
    """Curved block: the part of a ring between two radii and two bearings (degrees from +x,
    counter-clockwise), extruded `height` from z. For drum shells, curved kerbs and planters.
    Cost: 4 x steps + 4 triangles."""
    return _sector(r_in, r_out, deg0, deg1, height, z, center, max(int(steps), 1))


def add_revolving_door(b, zone_name, facing=None, position=0.5, diameter=3.2, height=2.8, wings=4, recess=0.3,
                       frame_color=_STEEL, glass_color=_GLASS_DARK, out=0.0, lift=0.0, name="door_main"):
    """Revolving door on a wall: two curved glass drum shells, a round head and a rotor of `wings`
    leaves. `recess` is the share of the drum sunk into the wall (0 = standing against it).
    The rotor is its own part on a continuous vertical joint.
    Parts: <name> (rotor), <name>_drum, <name>_head; joint <name>_spin. Cost: about 230 triangles."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    r = max(min(diameter / 2.0, e.length * 0.4), 0.5)
    height = min(height, max(z.height - 0.4, 1.0))
    u = min(max(position * e.length, r), e.length - r)
    z0 = z.base + lift
    c = e.point(u, z0, out + r * (1.0 - 2.0 * min(max(recess, 0.0), 0.45)))
    shells = [_sector(r - 0.07, r, e.angle + s - 52, e.angle + s + 52, height, z0, (c[0], c[1]), 5) for s in (0, _HALF_TURN)]
    b.add(f"{name}_drum", merge(shells), glass_color, "glass")
    b.add(f"{name}_head", cylinder(r + 0.12, 0.3, 16, (c[0], c[1], z0 + height)), frame_color, "structure")
    n = max(int(wings), 2)
    rot = [cylinder(0.08, height, 6, (c[0], c[1], z0))]
    for k in range(n):
        w = box(r - 0.12, 0.05, height - 0.1, ((r - 0.12) / 2, 0, z0 + height / 2))
        rot.append(translate(rotate_z(w, e.angle + 45 + k * _TURN / n), c[0], c[1], 0))
    b.add(name, merge(rot), frame_color, "door")
    b.joint(f"{name}_spin", "continuous", name, (c[0], c[1], z0), (0, 0, 1))
    return e


def add_double_door(b, zone_name, facing=None, position=0.5, leaf_width=1.1, height=2.7, pairs=1, frame_color=_STEEL,
                    leaf_color=_GLASS_DARK, swing=1.4, out=0.0, lift=0.0, name="door"):
    """Pair(s) of swing doors in a portal frame on a wall. Each leaf is its own part, hinged on its
    outer jamb with a revolute joint and opening outward; `pairs` > 1 sets several pairs side by
    side. Parts: <name>_frame, <name>_left, <name>_right (then <name>_left_2, ...); joints
    <name>_left_hinge, <name>_right_hinge (..._2). Cost: 60 triangles per pair."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    n = max(int(pairs), 1)
    w = min(leaf_width, (e.length - 0.6) / (2.4 * n))
    w = max(w, 0.2)
    height = min(height, max(z.height - 0.5, 1.0))
    z0 = z.base + lift
    pitch = 2 * w + 0.6
    uc0 = min(max(position * e.length, n * pitch / 2), e.length - n * pitch / 2) - (n - 1) * pitch / 2
    frame = []
    for k in range(n):
        u = uc0 + k * pitch
        sfx = "" if k == 0 else f"_{k + 1}"
        frame += [wall_slab(e, u - w - 0.2, u + w + 0.2, z0 + height, z0 + height + 0.3, 0.3 + out),
                  wall_slab(e, u - w - 0.2, u - w, z0, z0 + height, 0.3 + out), wall_slab(e, u + w, u + w + 0.2, z0, z0 + height, 0.3 + out)]
        left = translate(wall_slab(e, u - w, u - 0.02, z0 + 0.05, z0 + height, 0.12), *(e.normal * out), 0.0)
        right = translate(wall_slab(e, u + 0.02, u + w, z0 + 0.05, z0 + height, 0.12), *(e.normal * out), 0.0)
        b.add(f"{name}_left{sfx}", left, leaf_color, "door")
        b.add(f"{name}_right{sfx}", right, leaf_color, "door")
        b.joint(f"{name}_left_hinge{sfx}", "revolute", f"{name}_left{sfx}", e.point(u - w, z0, 0.1 + out), (0, 0, 1), -swing, 0.0)
        b.joint(f"{name}_right_hinge{sfx}", "revolute", f"{name}_right{sfx}", e.point(u + w, z0, 0.1 + out), (0, 0, 1), 0.0, swing)
    b.add(f"{name}_frame", merge(frame), frame_color, "structure")
    return e


def shape_stair(width=8.0, rise=1.5, steps=8, tread=0.35, landing=2.5):
    """Straight flight of steps with a top landing, as one solid. Local frame for place_on_wall:
    +x along the wall, the wall at y=0, the stair descending toward -y; the landing is `landing`
    deep at height `rise`, then `steps` treads go down to z=0. Cost: about 8 triangles per step."""
    n = max(int(steps), 1)
    h = rise / (n + 1)
    prof = [(0.0, 0.0), (0.0, rise), (landing, rise)]
    for k in range(1, n + 1):
        a = landing + (k - 1) * tread
        prof += [(a, rise - k * h), (a + tread, rise - k * h)]
    prof.append((landing + n * tread, 0.0))
    m = extrude(Polygon(prof), width)                 # (out, up, along)
    v = m.vertices.copy()
    m.vertices = np.column_stack([v[:, 2] - width / 2, -v[:, 0], v[:, 1]])
    m.invert()
    return m


def add_entrance_stair(b, zone_name, facing=None, position=0.5, rise=1.5, steps=8, width=10.0, landing=2.5,
                       tread=0.35, color=_STONE, out=0.0, name=None):
    """Flight of steps up to a raised entrance: a landing `rise` m above the zone's foot against the
    chosen wall and `steps` treads down to the ground in front of it. Pair it with
    add_double_door(lift=rise) and add_entrance_canopy(height=rise + 3.5).
    Parts: <name>, default "<zone>_stair". Cost: about 8 triangles per step."""
    z = b.zone(zone_name)
    e = _pick_edge(z, facing)
    u0, u1 = _span(e, position, width=width, margin=0.2)
    rise = min(max(rise, 0.2), max(z.height - 0.5, 0.3))
    m = shape_stair(u1 - u0, rise, steps, tread, landing + out)
    name = name or f"{zone_name}_stair"
    b.add(name, place_on_wall(m, e, (u0 + u1) / 2, z.base, -0.05), color, "floor")
    return e


def add_stepped_base(b, zone_name, steps=4, tread=0.3, height=1.2, outward=True, color=_STONE, landing_color=None,
                     name=None):
    """Concentric flight of `steps` risers round a whole zone, `height` m high in total.
    outward=True: the steps spread outward from the foot of the zone's walls (a building standing on
    a stepped plinth). outward=False: the zone outline is the foot of the flight and every riser
    steps in by `tread` (a stepped platform; then `landing_color` paves its top). Returns the plan
    of the top landing. Parts: <name> (, <name>_landing); default "<zone>_steps".
    Cost: about 12 triangles per step on a rectangle."""
    z = b.zone(zone_name)
    n = max(int(steps), 1)
    height = min(height, z.height) if not outward else height
    rise = height / n
    name = name or f"{zone_name}_steps"
    if outward:
        ms = [extrude(z.polygon.buffer((n - k) * tread, join_style=2), rise, z.base + k * rise) for k in range(n)]
        top = z.polygon
    else:
        ms = [extrude(_inset(z.polygon, k * tread), rise, z.base + k * rise) for k in range(n)]
        top = _inset(z.polygon, (n - 1) * tread)
    b.add(name, merge(ms), color, "ground")
    if not outward and landing_color is not None:
        b.add(f"{name}_landing", extrude(_inset(top, 0.25), 0.04, z.base + height), landing_color, "floor")
    return top
