"""Chongqing World Financial Center (WFC): 72 storeys, 311 m roof line, 338.9 m to the spire tip.

The mapped polygon is the tower plate only. The shaft keeps that plate with chamfered corners,
two shallow tiers narrow the top, a faceted glass crown and a mast finish it.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import (add_setback_tiers, add_curtain_wall, add_corner_piers, add_belt_bands, add_lobby_base, add_tapered_crown, add_spire, add_entrance_canopy, add_revolving_door, add_roof_plant)   # replay: evolved skills

BODY = hex_color("#2c4763")        # spandrel glass
GLASS = hex_color("#4d7396")       # vision glass
CROWN_GLASS = hex_color("#6c93b3")
FIN = hex_color("#c3cad0")
RAIL = hex_color("#d5dadd")
GRANITE = hex_color("#8f9498")
LOBBY_GLASS = hex_color("#35556f")
CANOPY = hex_color("#d9dde0")
SPIRE = hex_color("#d8dcdf")
BEACON = hex_color("#c8372d")
DARK = hex_color("#3b4046")


# ----------------------------------------------------------------------------- shapes







# ----------------------------------------------------------------------------- L1 helper



# ----------------------------------------------------------------------------- L3 facade









# ----------------------------------------------------------------------------- L4 elements











# ----------------------------------------------------------------------------- building

SHAFT_LEVELS = 63
TIER1_LEVELS = 5
BELT_EVERY = 9
BASE_LEVELS = 4
CROWN_TOP = 327.0
ENTRANCE_BEARING = 135.0     # north-west: the long face the mapped podium leaves free
TIP = 338.9


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    (cx, cy), length, width, ang = oriented_box(b.footprint)
    st = main.storeys

    # L1: shaft + two tiers, each keeping the storey lines of the spec
    add_setback_tiers(b, "main", tier_storeys=(TIER1_LEVELS, len(st) - SHAFT_LEVELS - TIER1_LEVELS), step=1.3, corner_cut=4.0,
                      corner_step=3.0, corner_style="chamfer", names=["shaft", "tier1", "tier2"])

    # L3
    base_top = st[BASE_LEVELS - 1].z1
    for zn in ("shaft", "tier1", "tier2"):
        b.mass(zn, BODY, semantic="glass")
        add_curtain_wall(b, zn, GLASS, FIN, fin_spacing=3.1, fin_depth=0.35, fin_width=0.25, sill=1.0, spandrel=0.25,
                         first_storey=BASE_LEVELS if zn == "shaft" else 0, min_wall=3.0)
        add_corner_piers(b, zn, RAIL, width=0.45, proud=0.4, first_storey=BASE_LEVELS if zn == "shaft" else 0, name=f"rails_{zn}")
    add_belt_bands(b, "shaft", FIN, every=BELT_EVERY, height=1.3, proud=0.4, at_top=True, name="belt_bands")
    add_belt_bands(b, "tier2", FIN, every=0, height=1.3, proud=0.4, at_top=True, name="belt_bands_roof")
    add_lobby_base(b, "shaft", LOBBY_GLASS, GRANITE, storeys=BASE_LEVELS, bay=7.7, pier_width=1.1, pier_depth=0.5, fascia=1.6,
                   min_wall=6.0, name="base")

    # L4: crown and spire
    t2 = b.zone("tier2")
    add_roof_plant(b, "tier2", height=1.2, cover=1.0, inset=1.2, color=DARK, name="crown_plinth")
    add_tapered_crown(b, "tier2", height=CROWN_TOP - t2.top - 1.2, top_scale=0.38, inset=1.2, glass_color=CROWN_GLASS, rib_color=RAIL,
                      rib=0.45, ring_beams=3, lift=1.2, name="crown")
    add_spire(b, "tier2", height=TIP - CROWN_TOP, base_radius=1.7, tip_radius=0.22, collars=3, lift=CROWN_TOP - t2.top, color=SPIRE,
              beacon_color=BEACON, name="spire")

    # L4: street entrance on the face that the mapped podium leaves free (north-west)
    nw = 90.0 - ENTRANCE_BEARING          # compass bearing of the entrance face
    add_entrance_canopy(b, "shaft", facing=nw, width=16.0, depth=4.5, height=5.2, thickness=0.35, support="rods", count=5,
                        color=CANOPY, support_color=FIN, name="canopy_main")
    add_revolving_door(b, "shaft", facing=nw, diameter=3.2, height=2.8, recess=0.325, frame_color=FIN, glass_color=LOBBY_GLASS,
                       name="door_main")
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 338.9) < 0.6, "spire tip should be at 338.9 m"
    assert abs(b.zone("tier2").top - 311.0) < 0.1
    # storey lines are continuous across the setbacks
    n = sum(len(b.zone(z).storeys) for z in ("shaft", "tier1", "tier2"))
    assert n == 72
    # the top narrows: each tier is smaller in plan than the one below, the crown smaller again
    a = [b.zone(z).polygon.area for z in ("shaft", "tier1", "tier2")]
    assert a[0] > a[1] > a[2]
    cw = b.parts["crown_glass"].mesh.bounds
    assert (cw[1][0] - cw[0][0]) < (b.parts["mass_tier2"].mesh.bounds[1][0] - b.parts["mass_tier2"].mesh.bounds[0][0])
    # eight belts -> eight segments (the last belt is the roof line)
    assert len(b.parts["belt_bands"].mesh.split(only_watertight=False)) + len(b.parts["belt_bands_roof"].mesh.split(only_watertight=False)) == 8
    # slender: height to width about 6.7
    assert 6.0 < 311.0 / max(hi[0] - lo[0], hi[1] - lo[1]) * 1.25 < 9.5
    assert b.joints["door_main_spin"].kind == "continuous"
