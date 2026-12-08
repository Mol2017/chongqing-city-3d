"""Yingli International Finance Centre (Yingli Tower), Chongqing. 288 m, 58 storeys.

A stepped glass shaft: the corners retreat twice as the tower rises, each setback
closed by a curved glass shoulder, and the top curves inward to a single pinnacle
wrapped in a diamond lattice.
"""
from cityagent.sdk import *
from cityagent.skills import (add_setback_tiers, add_curtain_wall, add_tapered_crown, add_corner_piers, add_lobby_base, add_entrance_canopy, add_revolving_door)   # replay: evolved skills

GLASS = hex_color("#4d7693")
GLASS_CROWN = hex_color("#3f6682")
SPANDREL = hex_color("#7d98ab")
FIN = hex_color("#d6dce0")
STONE = hex_color("#8a8e92")
LATTICE = hex_color("#e3e7ea")
DOOR_GLASS = hex_color("#2f4a5e")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans







# ----------------------------------------------------------------------------- shapes













# ----------------------------------------------------------------------------- L3 / L4 elements















# ----------------------------------------------------------------------------- building

TIER_B_FROM = 27      # storeys in tier a
TIER_C_FROM = 39      # storeys in tiers a + b
CROWN_FROM = 49       # storeys below the crown
SHOULDER_H = 9.0
NOTCH_B, ROUND_B = 5.0, 11.0     # corner retreat of tier b: notch depth, radius of the round refill
NOTCH_C, ROUND_C = 9.0, 15.0
SPIRE_H = 9.0
ROUND_A = 3.0                    # corner radius of the full plan (tier a)


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), L, W, ang = oriented_box(main.polygon)
    st = main.storeys
    z_b, z_c, z_crown = st[TIER_B_FROM - 1].z1, st[TIER_C_FROM - 1].z1, st[CROWN_FROM - 1].z1

    # L1 refinement: three tiers with retreating corners, then the crown
    b.add_zone("body", main.polygon, 0.0, z_crown, CROWN_FROM).storeys = list(st[:CROWN_FROM])    # the floors below the crown
    add_setback_tiers(b, "body", tier_storeys=(TIER_C_FROM - TIER_B_FROM, CROWN_FROM - TIER_C_FROM), step=0.0,
                      corner_step=(NOTCH_B, NOTCH_C), corner_style="round", corner_radius=ROUND_A, body_color=SPANDREL,
                      names=["tier_a", "tier_b", "tier_c"])
    b.add_zone("crown", b.zone("tier_c").polygon, z_crown, main.top, len(st) - CROWN_FROM, kind="crown")

    # L3 curtain wall
    for tag in "abc":
        add_curtain_wall(b, f"tier_{tag}", GLASS, FIN, fin_spacing=1.6, fin_depth=0.25, fin_width=0.2, spandrel=0.8, margin=0.0,
                         first_storey=2 if tag == "a" else 0, name=f"tower_{tag}")

    # L4 setback shoulders and crown
    add_tapered_crown(b, "tier_a", height=SHOULDER_H, profile="shoulder", upper_zone="tier_b", glass_color=GLASS, name="shoulder_b")
    add_tapered_crown(b, "tier_b", height=SHOULDER_H, profile="shoulder", upper_zone="tier_c", glass_color=GLASS, name="shoulder_c")
    add_tapered_crown(b, "tier_c", height=main.top - SPIRE_H - z_crown, top_scale=0.9 / (0.25 * (L + W)), profile="ogive",
                      glass_color=GLASS_CROWN, rib_color=LATTICE, rib=0.44, lattice=20, pinnacle=SPIRE_H, steps=12, power=1.35,
                      name="crown")
    # the central shaft of each face reads through all tiers: pilasters on the lines where tier c's arms end
    add_corner_piers(b, "tier_a", FIN, width=0.9, proud=0.6, inset=NOTCH_C - ROUND_A, first_storey=2,
                     rise=z_crown - b.zone("tier_a").top, name="tower_pilasters")

    # lobby, canopy, door
    ta = b.zone("tier_a")
    lobby_top = st[1].z1
    add_lobby_base(b, "tier_a", DOOR_GLASS, STONE, storeys=2, bay=4.2, pier_width=1.0, proud=0.3, fascia=1.2, name="lobby")
    add_entrance_canopy(b, "tier_a", facing=["S", "SW"], width=12.0, depth=4.5, height=5.4, thickness=0.3, support="rods", count=2,
                        rod_rise=4.0, out=0.3, color=FIN, support_color=STEEL, name="canopy")
    add_revolving_door(b, "tier_a", facing=["S", "SW"], diameter=3.2, height=3.0, recess=0.0, out=0.3, frame_color=STEEL,
                       glass_color=DOOR_GLASS, name="door_main")
    return b


def run_tests(b):
    for name in ("mass_tier_a", "tower_a_glass", "tower_c_fins", "shoulder_b_glass", "shoulder_c_glass", "crown_glass",
                 "crown_diagrid", "crown_pinnacle", "tower_pilasters", "lobby_glass", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 288.0) < 1.0, f"top is {hi[2]:.1f}, expected 288"
    assert len(b.zone("main").storeys) == 58
    # the shaft must narrow upward: tier c plan is smaller than tier a
    assert b.zone("tier_c").polygon.area < 0.85 * b.zone("tier_a").polygon.area
    # crown starts where the last office storey ends
    assert abs(b.zone("crown").base - b.zone("tier_c").top) < 1e-6
    assert "door_main_spin" in b.joints and b.joints["door_main_spin"].kind == "continuous"
    assert b.triangle_count() < 120000
