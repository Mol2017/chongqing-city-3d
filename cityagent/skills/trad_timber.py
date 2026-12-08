"""Traditional Chinese timber-frame elements: colonnades, bracket bands, lattice windows and
doors, timber galleries, stilts (diaojiao), lantern strings and name plaques.

Merged from Hongyadong (timber gallery kit, stilts, lattice windows), Mahavira Hall (colonnade,
bracket band, lattice doors, plaque, lanterns), the Great Hall of the People and Qianfo Temple
(wall colonnades, painted beam bands, door panels). All L4 skills read the zone's walls and
storeys; see trad_common for `facing`, `first_level` / `last_level` and `name`.
Night lighting: lattice windows are "window" (lit), lanterns and plaques are "sign" (always on).
"""
from cityagent.sdk import *
import math
import numpy as np
from cityagent.skills.trad_common import *


def add_colonnade(b, zone_name, bay=3.6, radius=0.28, out=0.3, z0=None, z1=None, facing=None, beam_depth=0.4,
                  base_height=0.3, sections=8, color=_RED, base_color=_STONE_DARK, name="colonnade"):
    """Round columns on stone drum bases along the walls of a zone, one about every `bay` metres
    (evenly re-spaced, one on every corner), their axis `out` metres in front of the wall, from
    z0 (default: the zone base) to z1 (default: the zone top), tied by a beam (efang) of
    `beam_depth` under z1 (0 = no beam). On a many-sided round zone this is a ring colonnade.
    Parts: <name>_columns, <name>_bases, <name>_beams.
    Cost: 4 x sections triangles per column (32) + 32 per base + 12 per wall for the beam;
    about 30 columns round a 36 x 22 m block."""
    zone = b.zone(zone_name)
    za = zone.base if z0 is None else z0
    zb = zone.top if z1 is None else z1
    h = zb - za
    if h < 0.6:
        return None
    radius = min(radius, 0.12 * h + 0.05)
    bh = min(base_height, 0.2 * h)
    spots, beams = [], []
    for e in _pick_edges(zone, facing, min_length=max(1.0, 2.5 * radius)):
        us = _bay_us(e.length, bay)
        for u in us:
            p = e.point(u, 0.0, out)
            if u == us[0]:
                p = p - np.r_[e.direction, 0] * out
            elif u == us[-1]:
                p = p + np.r_[e.direction, 0] * out
            if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > (1.5 * radius) ** 2 for q in spots):
                spots.append(p)
        if beam_depth > 0:
            m = box(e.length + 2 * out, radius * 1.2, beam_depth, (0, 0, -beam_depth / 2))
            beams.append(place_on_wall(m, e, e.length / 2, zb, out))
    if not spots:
        return None
    cols = [cylinder(radius, h - bh, sections, (p[0], p[1], za + bh)) for p in spots]
    bases = [cylinder(radius * 1.45, bh, sections, (p[0], p[1], za)) for p in spots]
    _put(b, f"{name}_columns", cols, color, "column")
    _put(b, f"{name}_bases", bases, base_color, "column")
    _put(b, f"{name}_beams", beams, color, "structure")
    return len(spots)


def add_bracket_band(b, zone_name, z=None, height=0.7, depth=0.45, spacing=1.2, out=0.05, facing=None, detail=1,
                     band_color=_BAND, block_color=_RED, name="brackets"):
    """Painted beam band under an eave with dougong bracket blocks: a dark (blue-green) band
    `height` tall round the walls, its foot at z (default: `height` below the zone top), and at
    detail >= 1 a two-step bracket block every `spacing` metres projecting `depth`.
    detail 0 is the painted band alone.
    Parts: <name>_band, <name>_blocks. Cost: 12 triangles per wall for the band, 24 per bracket
    (about 2,300 round a 36 x 22 m block at 1.2 m spacing; use spacing=2.4 or detail=0 to save)."""
    zone = b.zone(zone_name)
    height = min(height, 0.3 * zone.height)
    z0 = zone.top - height if z is None else z
    bands, blocks = [], []
    for e in _pick_edges(zone, facing, min_length=1.0):
        bands.append(wall_slab(e, -out, e.length + out, z0, z0 + height, 0.12 + out))
        if detail >= 1:
            n = max(1, int(round(e.length / spacing)))
            for k in range(n + 1):
                u = k * e.length / n
                blk = merge(box(0.45, depth, height * 0.45, (0, -depth / 2, height * 0.3)),
                            box(0.68, depth * 1.5, height * 0.3, (0, -depth * 0.75, height * 0.82)))
                blocks.append(place_on_wall(blk, e, u, z0, out))
    _put(b, f"{name}_band", bands, band_color, "ornament")
    _put(b, f"{name}_blocks", blocks, block_color, "ornament")
    return z0


def add_lattice_windows(b, zone_name, bay=3.0, sill=0.9, head=0.6, frame=0.3, bars=1, first_level=1, last_level=None,
                        facing=None, proud=0.06, lit=_LIT, lattice=_LATTICE, name="lattice"):
    """Lit lattice windows of a timber house: on each storey and each `bay`, a warm flat panel
    from `sill` above the floor to `head` below the ceiling, with `bars` dark vertical lattice
    bars and a transom over it (bars=0: plain lit panels, 2 triangles each).
    Parts: <name>_lit (semantic "window": lit at night), <name>_bars.
    Cost: 2 + 2 x (bars + 1) triangles per bay per storey (6 with one bar)."""
    zone = b.zone(zone_name)
    lits, lat = [], []
    for e in _pick_edges(zone, facing, min_length=1.6):
        us = _bay_us(e.length, bay)
        for s in _levels(zone, first_level, last_level):
            z0, z1 = s.z0 + min(sill, 0.4 * s.height), s.z1 - min(head, 0.25 * s.height)
            if z1 - z0 < 0.4:
                continue
            for a, c in zip(us[:-1], us[1:]):
                x0, x1 = a + frame / 2, c - frame / 2
                if x1 - x0 < 0.4:
                    continue
                lits.append(wall_panel(e, x0, x1, z0, z1, proud))
                for k in range(1, int(bars) + 1):
                    xb = x0 + (x1 - x0) * k / (bars + 1)
                    lat.append(wall_panel(e, xb - 0.05, xb + 0.05, z0, z1, proud + 0.03))
                if bars:
                    zt = z0 + (z1 - z0) * 0.72
                    lat.append(wall_panel(e, x0, x1, zt - 0.05, zt + 0.05, proud + 0.03))
    _put(b, f"{name}_lit", lits, lit, "window")
    _put(b, f"{name}_bars", lat, lattice, "structure")
    return len(lits)


def add_lattice_doors(b, zone_name, facing="front", bay=2.6, height=None, kick=0.9, transom=0.8, hinged=True,
                      centre_bay=1.3, swing=1.4, door=_DOOR_RED, lattice=_GOLD, frame=_RED, name="doors"):
    """Screen of traditional door leaves across the ground storey of a wall (the front of a hall,
    a shop front): posts at `bay` spacing (an odd number of bays, the centre one `centre_bay` times
    wider), two leaves per bay with a solid kick panel and a lattice panel above, and a lattice
    transom over the head. `lattice=None` gives plain plank doors. hinged=True makes the centre
    pair real door leaves on revolute joints (opening `swing` radians).
    Parts: <name>_leaves, <name>_lattice ("window"), <name>_frames, and <name>_left / <name>_right
    with joints <name>_left_hinge / <name>_right_hinge.
    Cost: about 40 triangles per bay + 24 for the hinged pair."""
    zone = b.zone(zone_name)
    s0 = _levels(zone)[0]
    H = min(height if height else s0.height - 0.5, zone.height - 0.2)
    if H < 1.6:
        return None
    z0 = zone.base
    transom = min(transom, 0.25 * H)
    head = H - transom
    fr = 0.14
    leaves, lat, frames = [], [], []
    hinged_done = False
    for e in _pick_edges(zone, facing, min_length=1.6):
        n = max(1, int(round((e.length - 0.6) / bay)))
        if n % 2 == 0:
            n = max(1, n - 1)
        unit = (e.length - 0.6) / (n - 1 + centre_bay)
        widths = [unit] * (n // 2) + [unit * centre_bay] + [unit] * (n // 2)
        xs = [0.3]
        for w in widths:
            xs.append(xs[-1] + w)
        for i, (a, c) in enumerate(zip(xs[:-1], xs[1:])):
            frames.append(wall_slab(e, a, c, z0 + head, z0 + head + fr, fr))
            if lattice is not None:
                lat.append(wall_panel(e, a + fr, c - fr, z0 + head + fr + 0.05, z0 + H - 0.05, 0.08))
            if hinged and not hinged_done and i == n // 2:
                mid, w = (a + c) / 2, (c - a) / 2 - fr
                for side, sgn in (("left", -1), ("right", 1)):
                    u0, u1 = sorted((mid, mid + sgn * w))
                    part = b.add(f"{name}_{side}", wall_slab(e, u0, u1, z0 + 0.03, z0 + head - 0.02, 0.1, inset=0.0), door, "door")
                    b.joint(f"{name}_{side}_hinge", "revolute", f"{name}_{side}", e.point(mid + sgn * w, z0, 0.05), (0, 0, 1),
                            0.0 if sgn > 0 else -swing, swing if sgn > 0 else 0.0)
                    if lattice is not None:
                        b.add(f"{name}_{side}_lattice", wall_panel(e, u0 + 0.15, u1 - 0.15, z0 + kick, z0 + head - 0.2, 0.12),
                              lattice, "window", parent=part.name)
                hinged_done = True
                continue
            w = (c - a) / 2
            for k in range(2):
                x0, x1 = a + k * w + fr / 2, a + (k + 1) * w - fr / 2
                leaves.append(wall_panel(e, x0, x1, z0 + 0.05, z0 + head - fr / 2, 0.08))
                if lattice is not None and head - 2 * fr > kick + 0.3:
                    lat.append(wall_panel(e, x0 + fr, x1 - fr, z0 + kick, z0 + head - fr * 2, 0.1))
        for x in xs:
            frames.append(wall_slab(e, x - fr * 0.8, x + fr * 0.8, z0, z0 + H, fr * 1.6))
    _put(b, f"{name}_leaves", leaves, door, "door")
    _put(b, f"{name}_lattice", lat, lattice if lattice is not None else door, "window")
    _put(b, f"{name}_frames", frames, frame, "structure")
    return H


def add_timber_gallery(b, zone_name, depth=1.4, bay=3.6, first_level=2, last_level=None, facing=None, post=0.3,
                       rail_height=1.1, beam_depth=0.4, slab=0.25, frieze=0.0, lantern_every=0, detail=0,
                       timber=_TIMBER, rail=_TIMBER_LIGHT, lantern=_LANTERN, name="gallery"):
    """Open timber balcony (zoumalou) hung in front of the walls on storeys first_level..last_level:
    per storey a floor slab `depth` deep, square posts on its outer edge every `bay` metres, a head
    beam, and a railing (top rail over a solid lattice panel). `frieze` > 0 adds a carved band of
    that height under the beam; detail >= 1 adds bracket plates (queti) beside every post;
    lantern_every=n hangs a red lantern (semantic "sign") in every n-th bay.
    Use first_level=1 for a ground-floor veranda. Combine with add_lattice_windows on the wall behind.
    Parts: <name>_posts, <name>_rails, <name>_slabs (, <name>_lanterns).
    Cost per wall per storey: 48 + 12 per post (about 180 on a 36 m wall), +24 per lantern."""
    zone = b.zone(zone_name)
    posts, rails, slabs, lans = [], [], [], []
    for e in _pick_edges(zone, facing, min_length=max(2.0, 1.2 * depth)):
        L = e.length
        xs = [u - L / 2 for u in _bay_us(L, bay, post / 2)]
        yf = -depth + post / 2
        for s in _levels(zone, first_level, last_level):
            h = s.height
            bd = min(beam_depth, 0.2 * h)
            rh = min(rail_height, 0.45 * h)
            ms_p = [box(post, post, h, (x, yf, h / 2)) for x in xs]
            ms_p.append(box(L, post * 0.8, bd, (0, yf, h - bd / 2)))
            zb = h - bd
            if detail >= 1:
                for x in xs:
                    for sx in (1, -1):
                        if abs(x + sx * 0.9) < L / 2:
                            ms_p.append(mesh_from([(x, yf, zb), (x + sx * 0.9, yf, zb), (x, yf, zb - 0.7)], [[0, 1, 2], [0, 2, 1]]))
            ms_r = [box(L, 0.12, 0.12, (0, yf, rh)), box(L, 0.06, rh - 0.3, (0, yf, 0.15 + (rh - 0.3) / 2))]
            if frieze > 0:
                ms_r.append(box(L, 0.06, frieze, (0, yf, zb - frieze / 2)))
            ms_s = [box(L, depth + 0.1, slab, (0, -depth / 2 + 0.05, -slab / 2))]
            for bag, ms in ((posts, ms_p), (rails, ms_r), (slabs, ms_s)):
                bag += [place_on_wall(m, e, L / 2, s.z0) for m in ms]
            if lantern_every:
                r = 0.32
                for k in range(len(xs) - 1):
                    if k % int(lantern_every) == 0 and zb - frieze - 2.4 * r > rh:
                        lans.append(place_on_wall(cylinder(r, r * 2.2, 5, ((xs[k] + xs[k + 1]) / 2, yf, zb - frieze - r * 2.2)), e, L / 2, s.z0))
    _put(b, f"{name}_posts", posts, timber, "column")
    _put(b, f"{name}_rails", rails, rail, "balcony")
    _put(b, f"{name}_slabs", slabs, timber, "floor")
    _put(b, f"{name}_lanterns", lans, lantern, "sign")
    return len(slabs)


def add_stilts(b, zone_name, levels=1, depth=3.0, bay=3.6, post=0.4, rows=2, tie_levels=1, brace=1.6, facing="front",
               height=None, color=_TIMBER, name="stilts"):
    """Stilt frame (diaojiao) of a hillside house: in front of the chosen walls, `rows` lines of
    tall posts every `bay` metres from the zone base up to the top of storey `levels` (or `height`
    metres), between the wall and `depth` out from it, with horizontal ties, a head beam, cross
    ties back to the wall and a diagonal brace from each outer post.
    The storeys above normally carry an add_timber_gallery of the same depth, so that the house
    appears to overhang the slope on its stilts.
    Parts: <name>. Cost: about 12 x (rows + 2) triangles per bay + 24 x rows per wall."""
    zone = b.zone(zone_name)
    st = _levels(zone, 1, max(int(levels), 1))
    H = height if height else st[-1].z1 - zone.base
    H = min(H, zone.height)
    if H < 1.0:
        return None
    post = min(post, 0.12 * H + 0.1)
    brace = min(brace, 0.4 * H, depth - post)
    ms = []
    for e in _pick_edges(zone, facing, min_length=2.0):
        L = e.length
        xs = [u - L / 2 for u in _bay_us(L, bay, post / 2)]
        loc = []
        for r in range(max(int(rows), 1)):
            y = -depth + post / 2 + r * (depth - post) / max(int(rows), 1)
            loc += [box(post, post, H, (x, y, H / 2)) for x in xs]
            for k in range(1, int(tie_levels) + 1):
                loc.append(box(L, post * 0.6, post * 0.6, (0, y, H * k / (tie_levels + 1))))
            loc.append(box(L, post * 0.8, post, (0, y, H - post / 2)))
        yf = -depth + post / 2
        for x in xs:
            if brace > 0.3:
                loc.append(beam((x, yf, H - post - brace), (x, yf + brace, H - post / 2), post * 0.55))
            loc.append(box(post * 0.6, depth, post * 0.6, (x, -depth / 2, H * 0.5)))
        ms += [place_on_wall(m, e, L / 2, zone.base) for m in loc]
    _put(b, name, ms, color, "column")
    return H


def add_hanging_lanterns(b, zone_name, spacing=3.6, size=0.32, z=None, out=0.6, facing="front", color=_LANTERN,
                         cord_color=_TIMBER, name="lanterns"):
    """String of red lanterns along a wall: one lantern (`size` = radius) about every `spacing`
    metres, hanging from a line `out` metres in front of the wall at height z (default: just under
    the first floor line). Semantic "sign": they glow at night.
    Parts: <name>, <name>_line. Cost: 20 triangles per lantern + 36 per wall."""
    zone = b.zone(zone_name)
    s0 = _levels(zone)[0]
    zl = (min(s0.z1, zone.base + 4.5) - 0.25) if z is None else z
    lans, cords = [], []
    for e in _pick_edges(zone, facing, min_length=1.5):
        us = _bay_us(e.length, spacing, min(0.9, 0.25 * e.length))
        mids = [(a + c) / 2 for a, c in zip(us[:-1], us[1:])] or [e.length / 2]
        cords.append(place_on_wall(box(e.length, 0.05, 0.05, (0, 0, 0)), e, e.length / 2, zl, out))
        for u in (0.15, e.length - 0.15):
            cords.append(place_on_wall(box(0.06, out + 0.1, 0.06, (0, (out + 0.1) / 2 - out, 0)), e, u, zl))
        for u in mids:
            lans.append(place_on_wall(cylinder(size, size * 2.2, 5, (0, 0, -size * 2.2 - 0.12)), e, u, zl, out))
            cords.append(place_on_wall(box(0.03, 0.03, 0.14, (0, 0, -0.07)), e, u, zl, out))
    _put(b, name, lans, color, "sign")
    _put(b, f"{name}_line", cords, cord_color, "structure")
    return len(lans)


def add_name_plaque(b, zone_name, width=None, height=1.1, z=None, proud=0.25, vertical=False, facing="front",
                    board=_PLAQUE, field=_GOLD, name="plaque"):
    """Name board (bian'e) over the middle of a wall: a dark framed board with a gilded field,
    `width` x `height` (default width: a fifth of the wall, 1.6 to 6 m), its foot at z (default:
    just under the first floor line; give the height of the eave or the arch for a hall or gate).
    vertical=True makes it a tall hanging sign. Semantic "sign": lit at night.
    Parts: <name>, <name>_field. Cost: 14 triangles per wall."""
    zone = b.zone(zone_name)
    s0 = _levels(zone)[0]
    boards, fields = [], []
    for e in _pick_edges(zone, facing, min_length=1.5):
        w = width if width else min(max(0.2 * e.length, 1.6), 6.0)
        w, h = min(w, 0.8 * e.length), min(height, 0.4 * zone.height)
        if vertical:
            w, h = min(h, 0.8 * e.length), min(w, 0.6 * zone.height)
        z0 = (min(s0.z1, zone.base + 5.0) - h - 0.15) if z is None else z
        z0 = max(min(z0, zone.top - h), zone.base)
        mid = e.length / 2
        boards.append(wall_slab(e, mid - w / 2, mid + w / 2, z0, z0 + h, proud))
        m = min(0.18 * h, 0.18 * w)
        fields.append(wall_panel(e, mid - w / 2 + m, mid + w / 2 - m, z0 + m, z0 + h - m, proud + 0.03))
    _put(b, name, boards, board, "sign")
    _put(b, f"{name}_field", fields, field, "sign")
    return len(boards)
