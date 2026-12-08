"""Modern towers, L4 crowns: what ends a tower above its last floor. Every crown stands on the
roof of the zone (zone.top) and rises `height` above it; give the last tier of a setback top or
the tower zone itself. Also the clock face and the roof lantern taken from the Liberation Monument.
"""
from cityagent.sdk import *
from cityagent.skills.modern_common import *


def add_crown_fins(b, zone_name, height=6.0, spacing=3.0, fin_depth=0.5, fin_width=0.25, rails=1, inset=0.0,
                   color=_METAL, name=None):
    """Open crown: vertical fins rising `height` m above the roof edge about every `spacing` m, tied
    by `rails` horizontal rings (the top one is the head rail). With more rails and an `inset` it
    reads as a louvred plant screen. Follows curved outlines.
    Parts: <name>, default "<zone>_crown_fins". Cost: 12 triangles per fin + about 32 per rail (about 500 round a
    36 x 22 m roof at 3 m spacing; raise `spacing` to save)."""
    z = b.zone(zone_name)
    poly = _inset(z.polygon, inset) if inset > 0 else z.polygon
    edges = _walls(z, 0.5, 0.05, poly)
    ms = []
    for e, u in _stations(edges, spacing):
        p = e.point(u, z.top + height / 2, -fin_depth / 2)
        ms.append(translate(rotate_z(box(fin_width, fin_depth, height), e.angle), *p))
    t = min(0.3, height * 0.2)
    for r in range(max(int(rails), 0)):
        zr = z.top + height * (r + 1) / max(int(rails), 1) - t
        ms.append(_ring_wall(poly, min(fin_depth, 0.3), zr, t))
    return _add(b, name or f"{zone_name}_crown_fins", ms, color, "structure")


def add_crown_screen(b, zone_name, height=6.0, glass_color=_GLASS, frame_color=_METAL, thickness=0.4,
                     fin_spacing=3.0, transom_spacing=2.5, coping=0.4, deck_lift=0.0, deck_color=_ROOF, name=None):
    """Flat-roof crown: the facade carries on `height` m above the roof as a glass screen wall,
    divided by fins every `fin_spacing` m and a transom every `transom_spacing` m and capped by a
    coping. `deck_lift` > 0 adds a raised roof deck inside the screen. Returns the z of the roof
    inside the screen. Parts: <name>_screen, <name>_frame (, <name>_roof); name defaults to "<zone>_crown".
    Cost: about 8 triangles per corner + 8 per fin + 2 per wall per transom (about 450 on a 36 x 22 m roof)."""
    z = b.zone(zone_name)
    name = name or f"{zone_name}_crown"
    z0, z1 = z.top, z.top + height
    b.add(f"{name}_screen", _ring_wall(z.polygon, thickness, z0, height), glass_color, "glass")
    edges = _walls(z, 0.5)
    frame = []
    if fin_spacing > 0:
        frame += [_fin(e, u, z0, z1, 0.3, 0.18) for e, u in _stations(edges, fin_spacing)]
    n = max(int(round(height / max(transom_spacing, 0.5))), 1)
    frame.append(_ribbons(z.polygon, [(z0 + k * height / n - 0.15, z0 + k * height / n + 0.15) for k in range(n)], 0.1))
    if coping > 0:
        frame.append(_ring_wall(z.polygon.buffer(0.15, join_style=1, resolution=2), thickness + 0.3, z1 - coping, coping))
    _add(b, f"{name}_frame", frame, frame_color, "structure")
    if deck_lift > 0:
        b.add(f"{name}_roof", extrude(_inset(z.polygon, thickness * 0.5), deck_lift, z0), deck_color, "roof")
    return z0 + max(deck_lift, 0.0)


def _radial_ring(poly, n, center):
    """n boundary points of a plan, one per equal angle step seen from `center`: rings of different
    plans made this way line up point for point and can be lofted onto each other."""
    c = np.asarray(center, dtype=float)
    pts = np.asarray(poly.exterior.coords)[:, :2]
    a, e = pts[:-1], pts[1:] - pts[:-1]
    w = a - c
    out = []
    for th in np.linspace(0, 2 * math.pi, n, endpoint=False):
        d = np.array([math.cos(th), math.sin(th)])
        den = d[0] * e[:, 1] - d[1] * e[:, 0]
        den = np.where(np.abs(den) < 1e-12, 1e-12, den)
        t = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den
        s = (w[:, 0] * d[1] - w[:, 1] * d[0]) / den
        ok = (t > 0) & (s >= -1e-9) & (s <= 1 + 1e-9)
        out.append(c + d * (t[ok].max() if ok.any() else 0.5))
    return np.array(out)


def _cap_sections(low, high, z0, height, steps, profile, power):
    """[(ring, z)] from ring `low` at z0 to ring `high` at z0 + height along a profile."""
    a, c = np.asarray(low, float), np.asarray(high, float)
    steps = 1 if profile == "straight" else max(int(steps), 2)
    out = []
    for k in range(steps + 1):
        t = k / steps
        if profile == "shoulder":          # quarter ellipse: vertical at the foot, flat at the top
            f, g = 1 - math.cos(t * math.pi / 2), math.sin(t * math.pi / 2)
        elif profile == "ogive":           # stays near the foot plan, then sweeps in
            f, g = t ** power, t
        else:
            f, g = t, t
        out.append((a + (c - a) * f, z0 + height * g))
    return out


def _diagrid(sections, width=0.3):
    """Diamond lattice of bars over a lofted surface given as matching rings."""
    bars = []
    for k in range(len(sections) - 1):
        (r0, z0), (r1, z1) = sections[k], sections[k + 1]
        n = len(r0)
        for i in range(n):
            if (i + k) % 2:
                continue
            p0 = (r0[i][0], r0[i][1], z0)
            for j in ((i + 1) % n, (i - 1) % n):
                p1 = (r1[j][0], r1[j][1], z1)
                if math.dist(p0, p1) > 0.4:
                    bars.append(beam(p0, p1, width))
    return _merge(bars)


def shape_curved_cap(points=((-8, -6), (8, -6), (8, 6), (-8, 6)), top_points=None, top_scale=0.5, z0=0.0, height=6.0,
                     steps=6, profile="shoulder", power=2.0):
    """Closed cap lofted from the plan `points` at z0 to a smaller plan at z0 + height: `top_points`
    (same count) or `points` scaled by `top_scale` about their centre. profile "shoulder" (quarter
    round: a setback shoulder, a vault), "ogive" (bullet-shaped crown, `power` > 1) or "straight"
    (a faceted, hipped taper). Cost: 2 triangles per point per step."""
    low = np.asarray([p[:2] for p in points], float)
    if Polygon(low).exterior.is_ccw is False:
        low = low[::-1]
    if top_points is not None:
        high = np.asarray([p[:2] for p in top_points], float)
        if Polygon(high).exterior.is_ccw is False:
            high = high[::-1]
    else:
        c = np.asarray(_inner_point(Polygon(low)))
        high = c + (low - c) * max(top_scale, 0.03)
    return loft(_cap_sections(low, high, z0, height, steps, profile, power))


def add_tapered_crown(b, zone_name, height=10.0, top_scale=0.4, profile="straight", inset=0.0, glass_color=_GLASS,
                      rib_color=_METAL, rib=0.4, ring_beams=2, lattice=0, pinnacle=0.0, upper_zone=None, steps=6,
                      power=2.0, lift=0.0, name=None):
    """Glazed crown that draws in as it rises from the roof outline of a zone to a smaller copy
    (`top_scale`) `height` m higher. profile "straight": a faceted, hipped crown with a rib on every
    hip and `ring_beams` horizontal beams; "ogive": curves inward to a near point (use a small
    top_scale); "shoulder": a quarter-round cap. `upper_zone` names a zone whose plan the crown
    lands on instead (the curved shoulder that closes a setback). `lattice` = number of diamonds
    round the plan of a diagrid wrap (0 = none); `pinnacle` = height of a finial on the tip; `inset`
    pulls the foot in from the roof edge and `lift` raises it (onto a plinth built first).
    Returns the z of the top. Parts: <name>_glass, <name>_ribs, <name>_diagrid, <name>_pinnacle;
    name defaults to "<zone>_crown". Cost: about 180 triangles (straight, rectangle); a lattice
    adds 24 per diamond per step."""
    z = b.zone(zone_name)
    poly = _inset(z.polygon, inset) if inset > 0 else z.polygon
    name = name or f"{zone_name}_crown"
    hips = None
    if upper_zone:
        up = b.zone(upper_zone).polygon
        c = np.array([up.centroid.x, up.centroid.y])
        n = 48
        low, high = _radial_ring(poly, n, c), _radial_ring(up, n, c)
    else:
        c = np.asarray(_inner_point(poly))
        pts = np.asarray(poly.simplify(0.2).exterior.coords)[:-1, :2]
        if lattice and lattice > 0:
            low = _radial_ring(poly, 2 * max(int(lattice), 3), c)
        elif len(pts) > 16:
            low = np.asarray(resample_ring(poly, 32))
        else:
            low = pts if poly.simplify(0.2).exterior.is_ccw else pts[::-1]
            hips = range(len(low))
        high = c + (low - c) * min(max(top_scale, 0.03), 1.0)
    foot = z.top + lift
    sections = _cap_sections(low, high, foot, height, steps, profile, power)
    b.add(f"{name}_glass", loft(sections), glass_color, "glass")
    top_z = foot + height
    ribs = []
    if rib > 0 and not upper_zone:
        hips = hips if hips is not None else range(0, len(low), max(len(low) // 8, 1))
        if not (lattice and lattice > 0):
            for i in hips:
                for (r0, za), (r1, zb) in zip(sections[:-1], sections[1:]):
                    ribs.append(beam((r0[i][0], r0[i][1], za), (r1[i][0], r1[i][1], zb), rib))
        if profile == "straight":
            for k in range(1, max(int(ring_beams), 0) + 1):
                t = k / (int(ring_beams) + 1)
                ribs.append(_ring_wall(Polygon(low + (high - low) * t).buffer(0.08, join_style=2), rib * 0.8, foot + height * t - rib * 0.35, rib * 0.7))
        ribs.append(extrude(Polygon(c + (low - c) * 1.01), rib * 0.6, foot - rib * 0.3))
        ribs.append(extrude(Polygon(c + (high - c) * 1.04).buffer(0.05, join_style=2), rib, top_z - rib * 0.5))
        _add(b, f"{name}_ribs", ribs, rib_color, "structure")
    if lattice and lattice > 0 and not upper_zone:
        _add(b, f"{name}_diagrid", _diagrid(sections, max(rib, 0.2) * 0.8), rib_color, "structure")
    if pinnacle > 0:
        r = max(min(float(np.linalg.norm(high - c, axis=1).mean()), max(0.1 * pinnacle, 0.3)), 0.25)
        b.add(f"{name}_pinnacle", cone(r, pinnacle, 10, base=(c[0], c[1], top_z - 0.05)), rib_color, "ornament")
        top_z += pinnacle
    return top_z


def add_spire(b, zone_name, height=15.0, base_radius=None, tip_radius=0.2, collars=2, base_height=0.0, lift=0.0,
              color=_METAL, beacon_color=_BEACON, name=None):
    """Tapered mast on the roof of a zone, standing over a point well inside the plan: `collars`
    ring platforms and a beacon on the tip. `base_height` > 0 puts it on a drum; `lift` raises its
    foot (to the top of a crown built first). Returns the z of the tip.
    Parts: <name>, <name>_beacon; name defaults to "<zone>_spire". Cost: about 200 triangles."""
    z = b.zone(zone_name)
    c = _inner_point(z.polygon)
    room = max(_inner_radius(z.polygon, c), 0.5)
    r0 = base_radius if base_radius is not None else max(0.04 * height, 0.4)
    r0 = min(r0, 0.5 * room)
    r1 = min(tip_radius, r0 * 0.6)
    z0 = z.top + lift
    name = name or f"{zone_name}_spire"
    ms = []
    if base_height > 0:
        ms.append(cylinder(min(2.1 * r0, 0.9 * room), base_height, 12, (c[0], c[1], z0)))
        z0 += base_height - 0.1
    ms.append(revolve([(0, 0), (r0, 0), (r1, height), (0, height)], 10, (c[0], c[1], z0)))
    n = max(int(collars), 0)
    for k in range(1, n + 1):
        t = k / (n + 1)
        ms.append(cylinder((r0 + (r1 - r0) * t) * 1.7, 0.35, 8, (c[0], c[1], z0 + height * t)))
    b.add(name, merge(ms), color, "structure")
    b.add(f"{name}_beacon", sphere(max(r1 * 2.2, 0.3), (c[0], c[1], z0 + height - 0.1), 1), beacon_color, "equipment")
    return z0 + height


def add_sloped_crown(b, zone_name, rise=8.0, low=1.5, toward=None, parapet=1.5, wall_color=_GLASS, roof_color=_ROOF,
                     coping_color=_METAL, coping=0.3, glass_color=None, storey_height=0.0, fin_color=None,
                     fin_spacing=4.5, name=None):
    """Wedge crown: the walls of the zone carry on above the roof and are cut off by a sloping
    plane, `low` m above the roof at the low end and `rise` m higher at the far end, which lies in
    the direction `toward` (compass point or bearing; None = along the long axis of the plan). The
    walls end as a screen `parapet` m above a recessed roof deck, with a coping tube along the
    slanted roofline. `glass_color` glazes the wedge walls: one tall pane per wall, or ribbons every
    `storey_height` m that are clipped under the roofline; `fin_color` carries facade fins every
    `fin_spacing` m up to the roofline. Any outline, curved included.
    Returns (z of low end, z of high end). Parts: <name>_wall, <name>_roof, <name>_coping
    (, <name>_glass, <name>_fins); name defaults to "<zone>_crown".
    Cost: about 10 triangles per outline corner, + 2 per wall per glass ribbon."""
    z = b.zone(zone_name)
    poly = _largest(z.polygon.simplify(0.05))
    poly = z.polygon if poly is None else poly
    name = name or f"{zone_name}_crown"
    c = np.array([poly.centroid.x, poly.centroid.y])
    d = _long_axis(poly) if toward is None else _compass_vec(toward)
    s = (np.asarray(poly.exterior.coords)[:, :2] - c) @ d
    s0, s1 = float(s.min()), float(s.max())
    za, zb = z.top + max(low, 0.0), z.top + max(low, 0.0) + rise

    def roof_z(x, y):
        t = ((np.array([x, y]) - c) @ d - s0) / max(s1 - s0, 1e-6)
        return za + (zb - za) * min(max(float(t), 0.0), 1.0)

    def deck_z(x, y):
        return max(roof_z(x, y) - parapet, z.top + 0.1)

    verts, faces = [], []

    def skin(ring_poly, lo, hi, outward):
        pts = np.asarray(ring_poly.exterior.coords)[:, :2]
        if ring_poly.exterior.is_ccw != outward:
            pts = pts[::-1]
        for p, q in zip(pts[:-1], pts[1:]):
            k = len(verts)
            verts.extend([(p[0], p[1], lo(*p)), (q[0], q[1], lo(*q)), (q[0], q[1], hi(*q)), (p[0], p[1], hi(*p))])
            faces.extend([(k, k + 1, k + 2), (k, k + 2, k + 3)])

    skin(poly, lambda x, y: z.top, roof_z, True)
    deck = poly
    if parapet > 0:
        deck = _inset(poly, 1.0)
        if deck is not poly:
            skin(deck, deck_z, roof_z, False)
            rim = _largest(poly.difference(deck.buffer(-0.01)))
            if rim is not None:
                v2, f2 = trimesh.creation.triangulate_polygon(rim)
                k = len(verts)
                verts.extend([(x, y, roof_z(x, y)) for x, y in np.asarray(v2)[:, :2]])
                faces.extend([(k + f[0], k + f[1], k + f[2]) for f in np.asarray(f2)])
    b.add(f"{name}_wall", trimesh.Trimesh(vertices=verts, faces=faces, process=False), wall_color, "wall")
    v2, f2 = trimesh.creation.triangulate_polygon(deck)
    top = deck_z if (parapet > 0 and deck is not poly) else roof_z
    roof = trimesh.Trimesh(vertices=[(x, y, top(x, y)) for x, y in np.asarray(v2)[:, :2]], faces=np.asarray(f2), process=False)
    if roof.face_normals[:, 2].mean() < 0:
        roof.invert()
    b.add(f"{name}_roof", roof, roof_color, "roof")
    outline = np.asarray(poly.simplify(0.3).exterior.coords)[:, :2]
    if coping > 0:
        b.add(f"{name}_coping", tube([(x, y, roof_z(x, y) - coping * 0.5) for x, y in outline], coping, 6), coping_color, "ornament")
    if glass_color is not None:
        g = _largest(poly.buffer(0.08, join_style=2).simplify(0.05))
        g = poly if g is None else g
        pts = np.asarray(g.exterior.coords)[:, :2]
        if not g.exterior.is_ccw:
            pts = pts[::-1]
        if storey_height and storey_height > 1.5:
            n = int(math.ceil((zb - z.top) / storey_height))
            bands = [(z.top + i * storey_height, z.top + (i + 1) * storey_height - 1.0) for i in range(n)]
        else:
            bands = [(z.top + 0.3, zb)]
        gv, gf = [], []
        for g0, g1 in bands:
            for p, q in zip(pts[:-1], pts[1:]):
                hp, hq = max(g0, min(g1, roof_z(*p) - 0.6)), max(g0, min(g1, roof_z(*q) - 0.6))
                if hp - g0 < 0.05 and hq - g0 < 0.05:
                    continue
                k = len(gv)
                gv += [(p[0], p[1], g0), (q[0], q[1], g0), (q[0], q[1], hq), (p[0], p[1], hp)]
                gf += [(k, k + 1, k + 2), (k, k + 2, k + 3)]
        if gv:
            b.add(f"{name}_glass", trimesh.Trimesh(vertices=gv, faces=gf, process=False), glass_color, "glass")
    if fin_color is not None and fin_spacing > 0:
        fins = []
        for e, u in _stations(_walls(z, 0.5, 0.05, poly), fin_spacing):
            p = e.point(u)
            if roof_z(p[0], p[1]) - z.top > 0.5:
                fins.append(_fin(e, u, z.top, roof_z(p[0], p[1]), 0.3, 0.2))
        _add(b, f"{name}_fins", fins, fin_color, "structure")
    return za, zb


def _ngon(sides, across_flats, face_deg=0.0, center=(0.0, 0.0)):
    """Regular polygon (xy list), `across_flats` wide, one face looking along `face_deg` (from +x)."""
    r = across_flats / 2.0 / math.cos(math.pi / sides)
    return [(center[0] + r * math.cos(math.radians(face_deg) + math.pi / sides + k * 2 * math.pi / sides),
             center[1] + r * math.sin(math.radians(face_deg) + math.pi / sides + k * 2 * math.pi / sides)) for k in range(sides)]


def shape_helmet_cap(sides=8, across=4.0, height=1.5, bulge=0.35, levels=6, rotation=0.0, z=0.0, center=(0.0, 0.0)):
    """Helmet roof: a polygonal dome of `sides` faces, `across` m over the flats, whose profile
    swells out before closing to a point. bulge=0 gives a plain pyramid, about 0.35 a helmet
    (kui ding), more an onion. `rotation` turns it (degrees). Cost: 2 x sides x levels triangles."""
    sides = max(int(sides), 3)
    secs = []
    for i in range(max(int(levels), 1) + 1):
        t = i / max(int(levels), 1)
        s = (1 - t) ** (1 - bulge) * (1 + bulge * math.sin(math.pi * t) * 0.35)
        secs.append((_ngon(sides, across * max(s, 0.04), rotation, center), z + height * t))
    return loft(secs)


def add_roof_lantern(b, zone_name, sides=8, width=None, height=3.0, cap_height=1.5, eaves=0.6, column_width=0.2,
                     column_offset=0.3, facing=None, wall_color=_TRIM, opening_color=_DARK, cap_color=_ROOF,
                     bulge=0.35, lift=0.0, name=None):
    """Lantern / cupola on the roof of a zone: a polygonal core of `sides` faces with a dark opening
    in each, a slim column outside every corner (column_width 0 = none), an eaves slab and a helmet
    cap of `cap_height` (bulge 0 = pyramid). `width` is the core across its flats (default: a third
    of the roof); one face looks the way of `facing`. Returns the z of the apex.
    Parts: <name>_core, <name>_openings, <name>_columns, <name>_eaves, <name>_roof; name defaults to
    "<zone>_lantern". Cost: about 35 triangles per side (280 for an octagon)."""
    z = b.zone(zone_name)
    c = _inner_point(z.polygon)
    room = max(_inner_radius(z.polygon, c), 0.6)
    w = width if width is not None else min(max(0.7 * room, 1.2), 8.0)
    w = min(w, 1.7 * room)
    n = max(int(sides), 3)
    e0 = _pick_edge(z, facing, 1.0)
    face_deg = math.degrees(math.atan2(e0.normal[1], e0.normal[0]))
    z0, z1 = z.top + lift, z.top + lift + height
    name = name or f"{zone_name}_lantern"
    core = Polygon(_ngon(n, w, face_deg, c))
    b.add(f"{name}_core", extrude(core, height, z0), wall_color, "wall")
    faces = Zone("_", core, z0, z1).edges(min_length=0.1, simplify=0)
    opens = [wall_panel(e, e.length * 0.22, e.length * 0.78, z0 + min(0.25, height * 0.1), z1 - min(0.45, height * 0.2), 0.03) for e in faces]
    b.add(f"{name}_openings", merge(opens), opening_color, "window")
    if column_width > 0:
        rc = w / 2.0 / math.cos(math.pi / n) + column_offset
        cols = []
        for k in range(n):
            a = math.radians(face_deg) + math.pi / n + k * 2 * math.pi / n
            m = rotate_z(box(column_width, column_width, height), math.degrees(a))
            cols.append(translate(m, c[0] + rc * math.cos(a), c[1] + rc * math.sin(a), z0 + height / 2))
        b.add(f"{name}_columns", merge(cols), wall_color, "column")
    over = w + 2 * max(eaves, 0.0)
    b.add(f"{name}_eaves", extrude(Polygon(_ngon(n, over, face_deg, c)), 0.18, z1 - 0.02), wall_color, "ornament")
    b.add(f"{name}_roof", shape_helmet_cap(n, over * 0.94, max(cap_height - 0.16, 0.2), bulge, 6, face_deg, z1 + 0.16, c), cap_color, "roof")
    return z1 + max(cap_height, 0.36)


def add_clock_face(b, zone_name, facing=None, diameter=None, level=0.85, dial_color=_TRIM, rim_color=_GOLD,
                   hand_color=_DARK, hour=10.0, minute=9.0, depth=0.1, marks=True, name="clock"):
    """Round clock on a wall of a zone: dial, raised rim, 12 hour marks, hour and minute hands. The
    hands are separate parts on continuous joints about the wall normal. `facing` picks the wall
    (a list of compass points, or "all", puts a clock on each); `level` is the height of the centre
    on the zone, 0 (foot) to 1 (top); `diameter` defaults to what fits the wall.
    Parts per clock, tagged with the wall's compass point: <name>_dial_S, <name>_rim_S,
    <name>_marks_S, <name>_hand_hour_S, <name>_hand_minute_S; joints <name>_hour_S, <name>_minute_S.
    Cost: about 440 triangles per clock (300 without marks)."""
    z = b.zone(zone_name)
    used = set()
    for e in _pick_edges(z, facing, 0.3):
        r = (diameter if diameter is not None else min(0.7 * e.length, 0.25 * z.height, 4.0)) / 2.0
        r = max(min(r, 0.48 * e.length, 0.45 * z.height), 0.1)
        zc = min(max(z.base + level * z.height, z.base + 1.15 * r), z.top - 1.15 * r)
        u = e.length / 2.0
        tag = e.facing
        while tag in used:
            tag = f"{tag}{e.index}"
        used.add(tag)

        def put(mesh, e=e, u=u, zc=zc):
            return place_on_wall(mesh, e, u, zc)

        b.add(f"{name}_dial_{tag}", put(_disc_on_wall(r, 0.0, depth, 20)), dial_color, "ornament")
        rim = revolve([(r * 0.96, 0.0), (r * 1.1, 0.0), (r * 1.1, depth + 0.05), (r * 0.96, depth + 0.05), (r * 0.96, 0.0)], 20)
        b.add(f"{name}_rim_{tag}", put(rotate(rim, _RIGHT, (1, 0, 0))), rim_color, "ornament")
        if marks:
            ms = []
            for k in range(12):
                big = k % 3 == 0
                m = box(r * (0.07 if big else 0.04), 0.03, r * (0.2 if big else 0.12), (0, -depth - 0.015, r * (0.78 if big else 0.82)))
                ms.append(rotate(m, k * 30.0, (0, 1, 0)))
            b.add(f"{name}_marks_{tag}", put(merge(ms)), hand_color, "ornament")

        def hand(length, width, clock_deg, y):
            m = box(width, 0.03, length * 1.15, (0, y, length * 1.15 / 2 - length * 0.15))
            return rotate(m, clock_deg, (0, 1, 0))

        hub = _disc_on_wall(r * 0.07, depth, depth + 0.09, 8)
        origin = e.point(u, zc, depth)
        axis = (-e.normal[0], -e.normal[1], 0.0)
        b.add(f"{name}_hand_hour_{tag}", put(merge(hand(r * 0.5, r * 0.09, (hour % 12 + minute / 60.0) * 30.0, -depth - 0.045), hub)),
              hand_color, "ornament")
        b.add(f"{name}_hand_minute_{tag}", put(hand(r * 0.78, r * 0.06, minute * 6.0, -depth - 0.08)), hand_color, "ornament")
        b.joint(f"{name}_hour_{tag}", "continuous", f"{name}_hand_hour_{tag}", origin, axis)
        b.joint(f"{name}_minute_{tag}", "continuous", f"{name}_hand_minute_{tag}", origin, axis)
    return sorted(used)
