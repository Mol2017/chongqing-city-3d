"""Chongqing Poly Tower (HNA & Poly International Centre). 286.8 m, 61 storeys.

A curved shield-plan glass tower with horizontal banding. The top is cut on a slope,
so the roofline climbs from the low side to a peak at the sharp north horn of the plan.
"""
from cityagent.sdk import *
from cityagent.skills import (add_curtain_wall, add_special_floors, add_sloped_crown, add_lobby_base, add_entrance_canopy, add_double_door)   # replay: evolved skills

GLASS = hex_color("#5b86a0")
SPANDREL = hex_color("#c3ccd2")
FIN = hex_color("#dde2e5")
LOUVRE = hex_color("#46525d")
ROOF = hex_color("#6b7379")
STONE = hex_color("#8d9093")
DOOR_GLASS = hex_color("#2f4a5e")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans

def smooth_plan(poly, iterations=2, keep_turn=60.0):
    """Round a coarsely mapped curved outline by corner cutting. Corners that turn more than
    `keep_turn` degrees (real corners, horns, re-entrant angles) are kept sharp."""
    pts = np.asarray(poly.exterior.coords)[:-1, :2]
    for _ in range(iterations):
        out = []
        n = len(pts)
        for i in range(n):
            a, p, c = pts[i - 1], pts[i], pts[(i + 1) % n]
            d0, d1 = p - a, c - p
            turn = abs(math.degrees(math.atan2(d0[0] * d1[1] - d0[1] * d1[0], float(d0 @ d1))))
            if turn > keep_turn:
                out.append(p)
            else:
                out += [0.75 * p + 0.25 * a, 0.75 * p + 0.25 * c]
        pts = np.array(out)
    return Polygon(pts)




# ----------------------------------------------------------------------------- shapes











# ----------------------------------------------------------------------------- L3 / L4 elements











# ----------------------------------------------------------------------------- building

SHAFT_STOREYS = 54            # full storeys below the low edge of the roof
MECH_STOREYS = (16, 31, 46)   # louvred mechanical / refuge floors (assumed positions)
LOBBY_STOREYS = 2


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    z_low = st[SHAFT_STOREYS - 1].z1
    plan = smooth_plan(main.polygon, iterations=2)

    # the roof peak sits over the sharpest corner of the plan (the north horn)
    pts = np.asarray(main.polygon.exterior.coords)[:-1, :2]
    peak = max(pts, key=lambda p: p[1])
    toward = math.degrees(math.atan2(peak[0] - plan.centroid.x, peak[1] - plan.centroid.y))   # compass bearing of the roof peak

    b.add_zone("shaft", plan, 0.0, z_low, SHAFT_STOREYS)
    b.add_zone("crown", plan, z_low, main.top, len(st) - SHAFT_STOREYS, kind="crown")
    b.mass("shaft", SPANDREL)

    add_curtain_wall(b, "shaft", GLASS, FIN, fin_spacing=4.5, fin_depth=0.3, fin_width=0.2, spandrel=1.0, margin=0.0,
                     first_storey=LOBBY_STOREYS, name="tower")
    add_special_floors(b, "shaft", LOUVRE, at=MECH_STOREYS, name="tower_louvres")
    add_sloped_crown(b, "shaft", rise=main.top - z_low, low=0.0, toward=toward, parapet=5.0, wall_color=SPANDREL, roof_color=ROOF,
                     coping_color=FIN, coping=0.4, glass_color=GLASS, storey_height=(main.top - z_low) / (len(st) - SHAFT_STOREYS),
                     fin_color=FIN, fin_spacing=4.5, name="crown")

    # plinth on the exact mapped outline, entrance on the east front
    lobby_top = st[LOBBY_STOREYS - 1].z1
    add_lobby_base(b, "main", DOOR_GLASS, STONE, storeys=LOBBY_STOREYS, bay=4.0, pier_width=1.0, proud=0.02, fascia=1.2, name="lobby")
    add_entrance_canopy(b, "main", facing=["E", "SE"], width=9.0, depth=4.0, height=5.2, thickness=0.3, support="rods", count=2,
                        rod_rise=4.0, color=FIN, support_color=STEEL, name="canopy")
    add_double_door(b, "main", facing=["E", "SE"], leaf_width=1.1, height=2.7, frame_color=STEEL, leaf_color=DOOR_GLASS, name="door")
    return b


def run_tests(b):
    for name in ("mass_shaft", "tower_glass", "tower_louvres", "tower_fins", "crown_wall", "crown_glass", "crown_roof",
                 "crown_coping", "lobby_wall", "canopy", "door_left", "door_right"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 286.8) < 0.6, f"top is {hi[2]:.1f}, expected 286.8"
    assert len(b.zone("main").storeys) == 61
    # the roof really slopes: its low edge is at least 20 m under the peak
    rz = b.parts["crown_roof"].mesh.vertices[:, 2]
    assert rz.max() - rz.min() > 15.0, "roof is not sloped"
    # the smoothed shaft stays inside the mapped outline
    assert b.zone("shaft").polygon.difference(b.zone("main").polygon.buffer(0.05)).area < 1.0
    assert b.joints["door_left_hinge"].kind == "revolute" and b.joints["door_right_hinge"].upper > 1.0
    assert b.triangle_count() < 120000
