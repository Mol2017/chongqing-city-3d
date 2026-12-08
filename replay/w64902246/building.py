"""World Trade Centre Chongqing (WTCC): 60 storeys, 262 m crown, 283.1 m to the spire tip.

The mapped block is split into a six-storey retail podium and the tower, whose plate (a triangle
with cut corners) is the second mapped outline inside the block.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import (add_setback_tiers, add_curtain_wall, add_corner_piers, add_belt_bands, add_podium_facade, add_media_screen, add_parapet, add_spire, add_entrance_canopy, add_revolving_door)   # replay: evolved skills

BODY = hex_color("#2b4f63")
GLASS = hex_color("#4f839c")
CROWN_GLASS = hex_color("#6a9bb2")
METAL = hex_color("#c9cfd2")
STONE = hex_color("#bdb6a8")
PIER = hex_color("#a39c8e")
SHOP_GLASS = hex_color("#3a5a6c")
SCREEN = hex_color("#18222e")
ROOF = hex_color("#6f7478")
SPIRE = hex_color("#d8dcdf")
BEACON = hex_color("#c8372d")
DARK = hex_color("#3b4046")


# ----------------------------------------------------------------------------- shapes







# ----------------------------------------------------------------------------- L1 helper



# ----------------------------------------------------------------------------- L3 facade









# ----------------------------------------------------------------------------- L4 elements

























# ----------------------------------------------------------------------------- building

# Tower plate: OSM way 1430534886, in this building's frame (metres).
TOWER_PLATE = [(-1.84, 13.75), (30.06, -1.88), (30.88, -17.19), (1.63, -35.37), (-11.99, -26.69), (-11.98, 8.83)]
PODIUM_LEVELS = 6
TOWER_TOP_LEVEL = 54
CROWN_SCALES = (0.84, 0.66, 0.48)
BELT_EVERY = 12
SPIRE_TIP = 283.1
SERVICE_YARD = [(-30.0, -8.0), (-18.0, -8.0), (-18.0, 26.0), (-27.0, 26.0)]   # plant enclosure on the podium roof, west of the tower
STREET_BEARING = 62.0        # the face of the block on Zourong Road (north-east)


def build_building(spec):
    b = Building(spec)
    st = b.zone("main").storeys

    # L1
    b.add_zone("podium", b.footprint, st[0].z0, st[PODIUM_LEVELS - 1].z1, levels=PODIUM_LEVELS).storeys = list(st[:PODIUM_LEVELS])
    # the mapped tower plate over all floors above the podium; the top three pairs of floors become the stepped crown
    b.add_zone("tower_all", TOWER_PLATE, st[PODIUM_LEVELS].z0, st[-1].z1, levels=len(st) - PODIUM_LEVELS).storeys = list(st[PODIUM_LEVELS:])
    tiers = add_setback_tiers(b, "tower_all", tier_storeys=(2, 2, 2), scales=CROWN_SCALES, names=["tower", "crown1", "crown2", "crown3"])
    crown = tiers[1:]
    b.add_zone("podium_plant", SERVICE_YARD, st[PODIUM_LEVELS - 1].z1, st[PODIUM_LEVELS - 1].z1 + 3.0, levels=1,
               kind="plant")

    # podium
    pod = b.zone("podium")
    b.mass("podium", STONE)
    add_podium_facade(b, "podium", SHOP_GLASS, PIER, band_color=PIER, shop_storeys=1, bay=8.5, pier_width=0.9, pier_depth=0.35,
                      sill=1.1, head=0.9, parapet=1.2, parapet_color=STONE, roof_color=ROOF)
    front = 90.0 - STREET_BEARING          # compass bearing of the street face
    add_media_screen(b, "podium", facing=front, position=0.74, width_ratio=0.36, first_storey=2, last_storey=5, frame_color=DARK,
                     screen_color=SCREEN, name="screen_main")
    add_entrance_canopy(b, "podium", facing=front, position=0.30, width=18.0, depth=5.0, thickness=0.4, support="rods", count=6,
                        color=METAL, support_color=METAL, name="canopy_main")
    add_revolving_door(b, "podium", facing=front, position=0.30, diameter=3.4, height=2.9, recess=0.325, frame_color=METAL,
                       glass_color=SHOP_GLASS, name="door_main")

    # tower
    tw = b.zone("tower")
    b.mass("tower", BODY, semantic="glass")
    add_curtain_wall(b, "tower", GLASS, METAL, fin_spacing=2.9, fin_depth=0.4, fin_width=0.3, sill=1.0, spandrel=0.25, min_wall=3.0)
    add_corner_piers(b, "tower", METAL, proud=0.8, clad_under=20.0, glass_color=GLASS, rise=6.0, name="pylons_tower")
    add_belt_bands(b, "tower", METAL, every=BELT_EVERY, height=1.2, proud=0.45, at_top=True, name="belt_bands")

    # crown and spire
    for nm in crown:
        b.mass(nm, BODY, semantic="glass")
        add_curtain_wall(b, nm, CROWN_GLASS, METAL, fin_spacing=2.9, fin_depth=0.4, fin_width=0.3, sill=1.0, spandrel=0.25, min_wall=3.0)
        add_parapet(b, nm, height=1.0, thickness=0.5, color=METAL, deck_color=ROOF)
    add_parapet(b, "tower", height=0.0, deck_color=ROOF)
    b.mass("podium_plant", DARK, semantic="equipment", name="podium_plant")
    b.mullions("podium_plant", METAL, spacing=1.2, depth=0.15, width=0.2, name="podium_plant_louvres")
    for nm in crown[:-1]:
        add_belt_bands(b, nm, METAL, every=0, height=1.0, proud=0.5, at_top=True, name=f"crown_coping_{nm}")
    top = b.zone(crown[-1])
    add_spire(b, crown[-1], height=SPIRE_TIP - top.top - 2.1, base_radius=1.5, tip_radius=0.2, collars=3, base_height=2.2,
              color=SPIRE, beacon_color=BEACON, name="spire")
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 283.1) < 0.7, "spire tip should be at 283.1 m"
    assert abs(b.zone("crown3").top - 262.0) < 0.1, "crown top should be at 262 m"
    assert sum(len(b.zone(z).storeys) for z in ("podium", "tower", "crown1", "crown2", "crown3")) == 60
    # podium / tower split: the tower plate is well under a third of the block
    assert b.zone("tower").polygon.area < 0.33 * b.zone("podium").polygon.area
    assert b.zone("podium").polygon.buffer(1.0).contains(b.zone("tower").polygon)
    # the tower plate is a cut-corner triangle: three long and three short faces
    L = sorted(e.length for e in b.zone("tower").edges(min_length=1.0, simplify=0))
    assert len(L) == 6 and L[2] < 20 < L[3]
    # crown steps in
    a = [b.zone(z).polygon.area for z in ("tower", "crown1", "crown2", "crown3")]
    assert a[0] > a[1] > a[2] > a[3]
    assert "door_main_spin" in b.joints
