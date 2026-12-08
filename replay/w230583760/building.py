"""Hyatt Regency Liberation Square (Metropolitan Chongqing; formerly Harbour Plaza), Chongqing. 137 m, 37 floors.

A hotel slab on the Metropolitan Plaza podium: 8 podium floors, a guest-room slab with one
punched window per room bay, two glazed sky floors, a roof plant box and a sign.
The facade materials are not sourced.
"""
from cityagent.sdk import *
from cityagent.skills import (add_podium_tower_split, add_setback_tiers, add_podium_facade, add_belt_bands, add_punched_facade, add_roof_plant, add_roof_sign, add_entrance_canopy, add_double_door)   # replay: evolved skills

STONE = hex_color("#d2ccbf")
WINDOW = hex_color("#3b5a5e")
CORNER_GLASS = hex_color("#4a7376")
PODIUM_STONE = hex_color("#9a9186")
SHOP_GLASS = hex_color("#26393d")
SKY_GLASS = hex_color("#4f7f86")
TRIM = hex_color("#e6e1d6")
PLANT = hex_color("#94989a")
SIGN = hex_color("#e8e6df")
STEEL = hex_color("#9aa3aa")




# ----------------------------------------------------------------------------- L1



# ----------------------------------------------------------------------------- L3









# ----------------------------------------------------------------------------- L4











# ----------------------------------------------------------------------------- building

PODIUM_STOREYS = 8                              # Metropolitan Plaza podium: 8 floors, about 33 m
TIER_STEPS = [(8, 2.5), (34, 5.0)]              # (first storey index, inset): guest-room slab, sky floors
TIER_NAMES = ["tower", "sky"]
CORNICE_H = 0.7


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    occupied = st[:-1]                           # floor 37 is the roof plant level
    _, _, _, ang = oriented_box(main.polygon)

    b.add_zone("occupied", main.polygon, 0.0, occupied[-1].z1, len(occupied)).storeys = list(occupied)   # all but the roof-plant storey
    add_podium_tower_split(b, "occupied", podium_storeys=PODIUM_STOREYS, plan="inset", inset=TIER_STEPS[0][1], names=("podium", "slab"))
    tower, sky = add_setback_tiers(b, "slab", tier_storeys=(len(occupied) - TIER_STEPS[1][0],), step=TIER_STEPS[1][1] - TIER_STEPS[0][1],
                                   names=TIER_NAMES)
    tower_st, sky_st = b.zone(tower).storeys, b.zone(sky).storeys
    b.add_zone("crown", b.zone(sky).inset(3.0), occupied[-1].z1, main.top, 1, kind="crown")

    b.mass("podium", PODIUM_STONE, name="podium_wall")
    add_podium_facade(b, "podium", SHOP_GLASS, PODIUM_STONE, shop_storeys=3, bay=6.0, pier_width=1.4, pier_depth=0.0, sill=1.0, head=0.7,
                      window_color=WINDOW, parapet=0.0)
    add_belt_bands(b, "podium", TRIM, every=0, height=CORNICE_H, proud=0.5, at_top=True, name="cornice_podium")

    b.mass(tower, STONE, name="tower_wall")
    add_punched_facade(b, tower, WINDOW, bay=4.0, window_width=2.4, sill=0.8, head=0.5, corner_glass_color=CORNER_GLASS,
                       corner_strip=3.0, course_color=TRIM, name="tower")
    add_belt_bands(b, tower, TRIM, every=0, height=CORNICE_H, proud=0.5, at_top=True, name="cornice_tower")

    b.mass(sky, STONE, name="sky_wall")
    b.window_bands(sky, SKY_GLASS, name="sky_lounge_glass", sill=0.3, head=0.5, margin=0.8, storeys=sky_st)
    add_belt_bands(b, sky, TRIM, every=0, height=CORNICE_H * 0.7, proud=0.4, at_top=True, name="cornice_sky")

    crown = b.zone("crown")
    _, cl, cw, _ = oriented_box(crown.polygon)
    add_roof_plant(b, sky, height=crown.height, cover=0.7, inset=3.0, color=PLANT, name="roof_plant")
    add_roof_sign(b, sky, facing=["S", "SW", "SE"], width=18.0, height=2.6, lift=0.8, setback=1.0, board_color=SIGN, post_color=STEEL,
                  name="roof_sign")

    add_entrance_canopy(b, "podium", facing=["S", "SW", "SE"], width=20.0, depth=8.0, height=6.0, thickness=0.5, support="columns",
                        count=4, color=TRIM, support_color=PODIUM_STONE, name="porte_cochere")
    add_double_door(b, "podium", facing=["S", "SW", "SE"], leaf_width=1.3, height=2.9, frame_color=STEEL, leaf_color=SHOP_GLASS, name="door")
    return b


def run_tests(b):
    for name in ("podium_wall", "podium_glass", "tower_wall", "tower_windows", "tower_corner_glass", "tower_courses", "sky_lounge_glass",
                 "cornice_podium", "roof_plant", "roof_sign", "porte_cochere", "porte_cochere_columns", "door_left", "door_right"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 137.0) < 0.5, f"top is {hi[2]:.1f}, expected 137"
    assert len(b.zone("main").storeys) == 37
    # podium about 33 m (8 floors), tower slab smaller than the podium, sky floors smaller again
    assert 27.0 < b.zone("podium").top < 35.0, b.zone("podium").top
    assert b.zone("main").polygon.area > b.zone("tower").polygon.area > b.zone("sky").polygon.area
    # one window per room bay on the long faces: at least 8 bays x 26 floors x 2 faces
    assert len(b.parts["tower_windows"].mesh.faces) // 2 >= 8 * 26 * 2
    # columns of the drop-off canopy reach the ground
    assert b.parts["porte_cochere_columns"].mesh.bounds[0][2] < 0.01
    assert b.joints["door_right_hinge"].kind == "revolute"
    assert b.triangle_count() < 120000
