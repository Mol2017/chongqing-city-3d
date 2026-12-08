"""Xinhua International Building, Chongqing. 239 m office slab, 56 storeys (estimate).

Only height, use and the mapped slab plan are sourced. Modelled as a plain slab office tower:
glazed long faces between solid end walls, ends stepping in near the top, louvre screen and helipad.
"""
from cityagent.sdk import *
from cityagent.skills import (add_setback_tiers, add_curtain_wall, add_bookend_walls, add_special_floors, add_crown_fins, add_helipad, add_lobby_base, add_entrance_canopy, add_revolving_door)   # replay: evolved skills

GLASS = hex_color("#3f6b7a")
SPANDREL = hex_color("#8fa3a8")
FIN = hex_color("#c5ccce")
END_WALL = hex_color("#d6d9d4")
JOINT = hex_color("#70797c")
LOUVRE = hex_color("#46525d")
STONE = hex_color("#77706a")
SCREEN = hex_color("#b4bbbd")
DECK = hex_color("#5f6668")
MARK = hex_color("#d9c979")
DOOR_GLASS = hex_color("#27404d")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans





# ----------------------------------------------------------------------------- L1



# ----------------------------------------------------------------------------- L3









# ----------------------------------------------------------------------------- L4











# ----------------------------------------------------------------------------- building

BODY_STOREYS = 48                    # full-length slab
TIER_STEPS = [(48, 5.0), (52, 10.0)]  # (first storey index, metres cut off each end)
PODIUM_STOREYS = 3
MECH_STOREYS = (18, 34)              # louvred refuge / plant floors (assumed positions)
HELIPAD_RADIUS = 8.0


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), L, W, ang = oriented_box(main.polygon)
    st = main.storeys
    roof_st = st[:-1]                 # the last storey is the open crown: screen and helipad
    roof_z = roof_st[-1].z1

    b.add_zone("slab", main.polygon, 0.0, roof_z, len(roof_st)).storeys = list(roof_st)      # every floor below the open crown
    names = add_setback_tiers(b, "slab", tier_storeys=(TIER_STEPS[1][0] - TIER_STEPS[0][0], len(roof_st) - TIER_STEPS[1][0]),
                              step=0.0, end_step=[cut for _, cut in TIER_STEPS], body_color=SPANDREL, names=["body", "tier_1", "tier_2"])
    b.add_zone("crown", b.zone("tier_2").polygon, roof_z, main.top, 1, kind="crown")

    for k, name in enumerate(names):
        first = PODIUM_STOREYS if k == 0 else 0
        add_curtain_wall(b, name, GLASS, FIN, fin_spacing=1.4, fin_depth=0.3, fin_width=0.2, spandrel=0.9, margin=2.5,
                         first_storey=first, faces="long", name=f"tower_{name}")
        add_bookend_walls(b, name, END_WALL, GLASS, wrap=2.5, depth=0.5, slot_width=4.5, joint_every=4 if k == 0 else 2,
                          joint_color=JOINT, first_storey=first)
    add_special_floors(b, "body", LOUVRE, at=MECH_STOREYS, faces="long", margin=2.5, proud=0.36, name="tower_louvres")

    add_crown_fins(b, "tier_2", height=main.top - roof_z - 0.4, spacing=3.0, fin_depth=0.3, fin_width=0.3, rails=5, inset=0.6,
                   color=SCREEN, name="crown_screen")
    add_helipad(b, "tier_2", radius=HELIPAD_RADIUS, lift=main.top - roof_z, support="drum", deck_color=DECK, mark_color=MARK,
                name="helipad")

    add_lobby_base(b, "body", DOOR_GLASS, STONE, storeys=PODIUM_STOREYS, bay=4.5, pier_width=1.1, proud=0.6, fascia=1.4, name="podium")
    add_entrance_canopy(b, "body", facing=["SE", "S", "E"], width=14.0, depth=5.0, height=5.6, thickness=0.3, support="rods", count=2,
                        rod_rise=4.0, out=0.6, color=FIN, support_color=STEEL, name="canopy")
    add_revolving_door(b, "body", facing=["SE", "S", "E"], diameter=3.2, height=3.0, recess=0.0, out=0.6, frame_color=STEEL,
                       glass_color=DOOR_GLASS, name="door_main")
    return b


def run_tests(b):
    for name in ("mass_body", "mass_tier_1", "mass_tier_2", "tower_body_glass", "body_end_wall", "tier_2_end_slot", "body_end_joints", "tower_louvres",
                 "crown_screen", "helipad", "helipad_mark", "podium_wall", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 239.0) < 0.5, f"top is {hi[2]:.1f}, expected 239"
    assert len(b.zone("main").storeys) == 56
    # the ends step in: each tier is shorter than the one below, same width
    lens = [oriented_box(b.zone(n).polygon)[1] for n in ("body", "tier_1", "tier_2")]
    assert lens[0] > lens[1] > lens[2], lens
    # helipad fits on the top roof
    assert 2 * HELIPAD_RADIUS < oriented_box(b.zone("tier_2").polygon)[2]
    assert "door_main_spin" in b.joints
    assert b.triangle_count() < 120000
