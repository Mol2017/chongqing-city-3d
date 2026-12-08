"""Evergrande Liberation Monument Centre Tower 1, Chongqing. 223 m, 46 storeys (map tags).

Only the tags are sourced: glass, flat roof, rounded-square plan. Modelled as a rounded-corner
glass shaft with a fin curtain wall, three louvre bands and an open glass screen round the roof.
"""
from cityagent.sdk import *
from cityagent.skills import (add_curtain_wall, add_special_floors, add_crown_screen, add_roof_plant, add_bmu_crane, add_lobby_base, add_entrance_canopy, add_revolving_door)   # replay: evolved skills

GLASS = hex_color("#486f84")
SPANDREL = hex_color("#6d8b9a")
FIN = hex_color("#cfd6d9")
LOUVRE = hex_color("#3f4a54")
SCREEN_GLASS = hex_color("#4f788d")
ROOF = hex_color("#6a7175")
PLANT = hex_color("#8b9296")
STONE = hex_color("#6f6f6c")
BMU = hex_color("#c9a23c")
DOOR_GLASS = hex_color("#27404d")
STEEL = hex_color("#9aa3aa")


# ----------------------------------------------------------------------------- shapes











# ----------------------------------------------------------------------------- L3 / L4 elements















# ----------------------------------------------------------------------------- building

CROWN_STOREYS = 2             # top storeys taken by the open screen
LOBBY_STOREYS = 2
MECH_STOREYS = (12, 24, 36)   # refuge / plant floors (assumed positions)
DECK_LIFT = 2.0


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    st = main.storeys
    n_shaft = len(st) - CROWN_STOREYS
    z_shaft = st[n_shaft - 1].z1
    _, _, _, ang = oriented_box(main.polygon)

    b.add_zone("shaft", main.polygon, 0.0, z_shaft, n_shaft)
    b.add_zone("crown", main.polygon, z_shaft, main.top, CROWN_STOREYS, kind="crown")
    b.mass("shaft", SPANDREL)

    add_curtain_wall(b, "shaft", GLASS, FIN, fin_spacing=1.5, fin_depth=0.3, fin_width=0.18, spandrel=0.9, margin=0.0,
                     first_storey=LOBBY_STOREYS, name="tower")
    add_special_floors(b, "shaft", LOUVRE, at=MECH_STOREYS, name="tower_louvres")
    add_crown_screen(b, "shaft", height=main.top - z_shaft, glass_color=SCREEN_GLASS, frame_color=FIN, thickness=0.4,
                     fin_spacing=1.5, transom_spacing=2.5, deck_lift=DECK_LIFT, deck_color=ROOF, name="crown")
    add_roof_plant(b, "shaft", height=5.0, size=(16.0, 12.0), lift=DECK_LIFT, color=PLANT, name="roof_plant")
    add_bmu_crane(b, "shaft", mast_height=6.5, jib_length=9.0, corner=0, lift=DECK_LIFT, color=BMU, name="bmu")

    add_lobby_base(b, "shaft", DOOR_GLASS, STONE, storeys=LOBBY_STOREYS, bay=4.5, pier_width=0.8, proud=0.3, fascia=1.0, name="lobby")
    add_entrance_canopy(b, "shaft", facing=["SW", "S", "W"], width=11.0, depth=4.5, height=5.6, thickness=0.3, support="rods", count=2,
                        rod_rise=4.0, out=0.3, color=FIN, support_color=STEEL, name="canopy")
    add_revolving_door(b, "shaft", facing=["SW", "S", "W"], diameter=3.2, height=3.0, recess=0.0, out=0.3, frame_color=STEEL,
                       glass_color=DOOR_GLASS, name="door_main")
    return b


def run_tests(b):
    for name in ("mass_shaft", "tower_glass", "tower_louvres", "tower_fins", "crown_screen", "crown_roof", "roof_plant",
                 "bmu_crane", "lobby_glass", "canopy", "door_main"):
        assert name in b.parts, f"missing part {name}"
    lo, hi = b.bounds()
    assert abs(hi[2] - 223.0) < 2.5, f"top is {hi[2]:.1f}, expected about 223"
    assert len(b.zone("main").storeys) == 46
    # flat roof: the deck is level and below the screen top
    rz = b.parts["crown_roof"].mesh.vertices[:, 2]
    assert rz.max() < b.zone("crown").top - 5.0
    # roof equipment stands on the deck, inside the screen
    for name in ("roof_plant", "bmu_base"):
        m = b.parts[name].mesh
        assert abs(m.bounds[0][2] - rz.max()) < 0.05, name
        assert all(b.zone("crown").polygon.contains(Polygon([(x, y) for x, y, _ in m.vertices]).convex_hull.centroid) for _ in (0,))
    assert b.joints["bmu_slew"].kind == "continuous" and "door_main_spin" in b.joints
    assert b.triangle_count() < 120000
