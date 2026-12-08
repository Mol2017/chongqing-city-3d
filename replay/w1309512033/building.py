"""复星国际中心 (Fosun International Center), Chongqing. 213 m by the map, 44 storeys.

A low commercial podium that steps back in planted terraces toward Luohan Temple, and a
faceted ("polyhedral") glass office tower whose corner chamfers swap sides with height.
"""
from cityagent.sdk import *
from cityagent.skills import (add_faceted_shaft, add_terraced_podium, add_lobby_base, add_parapet, add_roof_plant, add_entrance_canopy, add_revolving_door)   # replay: evolved skills

GLASS = hex_color("#557f93")
SPANDREL = hex_color("#89a3b0")
RIDGE = hex_color("#e1e6e8")
STONE = hex_color("#b9b2a6")
PODIUM_GLASS = hex_color("#3e5a66")
SHOP_GLASS = hex_color("#2b3d47")
DECK = hex_color("#8d9a7c")
RAIL = hex_color("#a9c4cb")
PLANT = hex_color("#8b9296")
ROOF = hex_color("#6a7175")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- plans









# ----------------------------------------------------------------------------- shapes











# ----------------------------------------------------------------------------- L1 / L3 / L4 elements













# ----------------------------------------------------------------------------- building

TOWER_CENTER = (11.0, 37.0)          # centre of the north lobe (largest inscribed circle of the outline)
TOWER_LENGTH, TOWER_WIDTH, TOWER_ANGLE = 39.0, 36.0, 28.0   # long side parallel to the lobe's south-east edge
# (height fraction, scale, chamfers SE/NE/NW/SW): the big chamfers swap corners twice on the way up
TOWER_KEYS = [(0.00, 1.00, (11.0, 3.0, 11.0, 3.0)),
              (0.45, 1.00, (3.0, 12.0, 3.0, 12.0)),
              (0.85, 0.96, (12.0, 3.5, 12.0, 3.5)),
              (1.00, 0.90, (8.0, 8.0, 8.0, 8.0))]
PODIUM_STEPS = [(0, 0.0), (2, 9.0), (4, 18.0)]   # (first storey index, strip cut toward the temple)
PODIUM_STOREYS = 5
TEMPLE_DIRECTION = (46.0, -49.5)     # from this building's origin to the Luohan Temple hall (map)


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    tower_st = st[:-1]                       # the last storey is the crown parapet
    roof_z = tower_st[-1].z1

    # the tower stands in a rectangle of TOWER_LENGTH x TOWER_WIDTH; the skill fits the faceted octagon shaft into it
    plate = affinity.translate(affinity.rotate(Polygon([(-TOWER_LENGTH / 2, -TOWER_WIDTH / 2), (TOWER_LENGTH / 2, -TOWER_WIDTH / 2),
                                                        (TOWER_LENGTH / 2, TOWER_WIDTH / 2), (-TOWER_LENGTH / 2, TOWER_WIDTH / 2)]),
                                               TOWER_ANGLE, origin=(0, 0)), *TOWER_CENTER)
    b.add_zone("tower_box", plate, 0.0, roof_z, len(tower_st)).storeys = list(tower_st)
    keys = [(f, s, ch[0] / (TOWER_WIDTH * s), ch[1] / (TOWER_WIDTH * s)) for f, s, ch in TOWER_KEYS]

    b.add_zone("podium", main.polygon, 0.0, st[PODIUM_STOREYS - 1].z1, PODIUM_STOREYS).storeys = list(st[:PODIUM_STOREYS])
    steps = [PODIUM_STEPS[2][0] - PODIUM_STEPS[1][0], PODIUM_STOREYS - PODIUM_STEPS[2][0]]
    add_terraced_podium(b, "podium", steps=2, step_storeys=steps, depth=PODIUM_STEPS[1][1],
                        toward=math.degrees(math.atan2(TEMPLE_DIRECTION[0], TEMPLE_DIRECTION[1])), keep_zone="tower_box",
                        wall_color=STONE, glass_color=PODIUM_GLASS, deck_color=DECK, rail_color=RAIL, rail_height=1.2, prefix="podium")
    top_tier = b.zone(f"podium_{len(PODIUM_STEPS)}")
    b.add("podium_roof", extrude(top_tier.inset(0.6), 0.3, top_tier.top), ROOF, "roof")
    add_lobby_base(b, "podium_1", SHOP_GLASS, STONE, storeys=1, bay=6.0, pier_width=1.4, fascia=0.6, min_wall=8.0, name="podium")

    foot, top_ring = add_faceted_shaft(b, "tower_box", GLASS, SPANDREL, RIDGE, keys=keys, spandrel=1.0, fin_spacing=4.5, name="tower")
    b.add_zone("tower", Polygon(foot), 0.0, roof_z, len(tower_st)).storeys = list(tower_st)
    b.add_zone("crown", Polygon(top_ring), roof_z, main.top, 1, kind="crown")
    b.add_zone("tower_top", Polygon(top_ring), tower_st[-1].z0, roof_z, 1)          # the last floor plate: carries the roof elements
    add_parapet(b, "tower_top", height=main.top - roof_z, thickness=0.5, color=GLASS, deck_color=ROOF, deck_inset=0.3, name="crown")
    add_roof_plant(b, "tower_top", height=3.5, size=(16.0, 12.0), lift=0.15, color=PLANT, name="roof_plant")

    add_entrance_canopy(b, "podium_1", facing=["NW", "W", "N"], width=16.0, depth=5.0, height=5.4, thickness=0.3, support="rods",
                        count=2, rod_rise=4.0, color=RIDGE, support_color=STEEL, name="canopy")
    add_revolving_door(b, "podium_1", facing=["NW", "W", "N"], diameter=3.6, height=3.0, recess=0.0, frame_color=STEEL,
                       glass_color=SHOP_GLASS, name="door_main")
    return b


def run_tests(b):
    for name in ("podium_wall_1", "podium_wall_3", "podium_bands_2", "podium_deck_1", "podium_deck_2", "podium_rail_1",
                 "tower_body", "tower_glass", "tower_ridges", "tower_fins", "crown_parapet", "roof_plant", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 213.0) < 0.5, f"top is {hi[2]:.1f}, expected 213"
    assert len(b.zone("main").storeys) == 44
    fp = b.zone("main").polygon
    # the tower plate is a fraction of the mapped outline and stands inside it
    assert b.zone("tower").polygon.area < 0.3 * fp.area
    assert b.zone("tower").polygon.difference(fp.buffer(0.5)).area < 1.0, "tower foot leaves the mapped outline"
    # the widest tower section anywhere up the shaft also stays over the podium outline
    body = b.parts["tower_body"].mesh.vertices
    assert sum(not fp.buffer(1.5).contains(Polygon([(x, y), (x + .01, y), (x, y + .01)]).centroid) for x, y, _ in body[::7]) == 0, \
        "tower body leans out past the mapped outline"
    # podium steps away from the temple: each tier is smaller and its centroid moves away
    a1, a2, a3 = (b.zone(f"podium_{k}").polygon for k in (1, 2, 3))
    assert a1.area > a2.area > a3.area
    d = np.array(TEMPLE_DIRECTION) / np.linalg.norm(TEMPLE_DIRECTION)
    assert (np.array(a3.centroid.coords[0]) - np.array(a1.centroid.coords[0])) @ d < 0
    # podium is low compared with the tower
    assert b.zone("podium_3").top < 0.15 * b.height
    assert "door_main_spin" in b.joints
    assert b.triangle_count() < 120000
