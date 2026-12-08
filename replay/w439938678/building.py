"""金渝大厦 (Jinyu Building), Chongqing. Mapped at 228 m; the height tag is doubtful and nothing else is known.

Built as a generic podium-and-tower of the mapped size: granite podium, tile-clad tower with
chamfered glass corners and punched windows, two setbacks and a plant box at the top.
"""
from cityagent.sdk import *
from cityagent.skills import (add_podium_tower_split, add_setback_tiers, add_podium_facade, add_belt_bands, add_punched_facade, add_roof_plant, add_entrance_canopy, add_double_door)   # replay: evolved skills

TILE = hex_color("#c8c2b4")
WINDOW = hex_color("#3d5562")
CHAMFER_GLASS = hex_color("#486674")
TRIM = hex_color("#ddd8cc")
GRANITE = hex_color("#8c8478")
SHOP_GLASS = hex_color("#2c3f49")
PLANT = hex_color("#9a9d9c")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans





# ----------------------------------------------------------------------------- L1



# ----------------------------------------------------------------------------- L3









# ----------------------------------------------------------------------------- L4









# ----------------------------------------------------------------------------- building

PODIUM_STOREYS = 6
TOWER_LENGTH, TOWER_WIDTH, TOWER_CHAMFER = 50.0, 33.0, 5.0
TIER_STEPS = [(PODIUM_STOREYS, 0.0), (58, 3.0), (64, 6.0)]   # (first storey index, inset per side)
TIER_NAMES = ["tower", "tier_1", "tier_2"]
CORNICE_H = 0.8


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), L, W, ang = oriented_box(main.polygon)
    st = main.storeys
    occupied = st[:-1]            # the last storey is the roof plant

    b.add_zone("occupied", main.polygon, 0.0, occupied[-1].z1, len(occupied)).storeys = list(occupied)   # all but the roof-plant storey
    add_podium_tower_split(b, "occupied", podium_storeys=PODIUM_STOREYS, plan="chamfered", size=(TOWER_LENGTH, TOWER_WIDTH),
                           chamfer=TOWER_CHAMFER, names=("podium", "tower_all"))
    counts = [len(occupied) - TIER_STEPS[1][0] - (len(occupied) - TIER_STEPS[2][0]), len(occupied) - TIER_STEPS[2][0]]
    add_setback_tiers(b, "tower_all", tier_storeys=counts, step=[inset for _, inset in TIER_STEPS[1:]], names=TIER_NAMES)
    tiers = [(n, b.zone(n).storeys, max(TOWER_CHAMFER - inset * 0.6, 1.5)) for n, (_, inset) in zip(TIER_NAMES, TIER_STEPS)]
    top_zone = b.zone(TIER_NAMES[-1])
    b.add_zone("crown", top_zone.inset(4.0), top_zone.top, main.top, 1, kind="crown")

    b.mass("podium", GRANITE, name="podium_wall")
    add_podium_facade(b, "podium", SHOP_GLASS, GRANITE, shop_storeys=2, bay=6.0, pier_width=1.4, pier_depth=0.0, sill=1.0, head=0.7,
                      window_color=WINDOW, parapet=0.0)
    add_belt_bands(b, "podium", TRIM, every=0, height=CORNICE_H, proud=0.5, at_top=True, name="cornice_podium")
    for name, tst, ch in tiers:
        b.mass(name, TILE, name=f"tower_wall_{name}")
        add_punched_facade(b, name, WINDOW, bay=3.6, window_width=2.2, sill=0.9, head=0.6, pier_color=TRIM, pier_width=1.2,
                           pier_depth=0.4, corner_glass_color=CHAMFER_GLASS, short_face=ch * 1.6, name=f"tower_{name}")
        add_belt_bands(b, name, TRIM, every=0, height=CORNICE_H, proud=0.5, at_top=True, name=f"cornice_{name}")

    crown = b.zone("crown")
    _, cl, cw, _ = oriented_box(crown.polygon)
    add_roof_plant(b, TIER_NAMES[-1], height=crown.height, cover=0.8, inset=4.0, color=PLANT, name="roof_plant")

    add_entrance_canopy(b, "podium", facing=["SW", "S", "W"], width=14.0, depth=5.0, height=5.2, thickness=0.3, support="rods", count=2,
                        rod_rise=4.0, color=TRIM, support_color=STEEL, name="canopy")
    add_double_door(b, "podium", facing=["SW", "S", "W"], leaf_width=1.2, height=2.8, frame_color=STEEL, leaf_color=SHOP_GLASS, name="door")
    return b


def run_tests(b):
    for name in ("podium_wall", "podium_glass", "tower_wall_tower", "tower_tower_windows", "tower_tier_2_corner_glass",
                 "tower_tier_1_piers", "cornice_podium", "cornice_tier_2", "roof_plant", "canopy", "door_left", "door_right"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 228.0) < 0.5, f"top is {hi[2]:.1f}, expected 228"
    assert len(b.zone("main").storeys) == 69
    # podium is the whole mapped footprint, the tower is a smaller plate inside it
    assert b.zone("podium").polygon.equals(b.zone("main").polygon)
    assert b.zone("main").polygon.buffer(0.01).contains(b.zone("tower").polygon)
    assert b.zone("tower").polygon.area < 0.75 * b.zone("main").polygon.area
    # tiers nest
    assert b.zone("tower").polygon.contains(b.zone("tier_1").polygon) and b.zone("tier_1").polygon.contains(b.zone("tier_2").polygon)
    assert len(b.zone("tower").polygon.exterior.coords) - 1 == 8, "tower plan should be a chamfered rectangle"
    assert b.joints["door_left_hinge"].kind == "revolute"
    assert b.triangle_count() < 120000
