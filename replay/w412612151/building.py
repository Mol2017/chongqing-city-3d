"""The Westin Chongqing Liberation Square (Forebase Financial Plaza): 54 storeys, helipad at 245.3 m.

The mapped plot is split into a five-storey podium and a rounded glass slab tower. The tower's
position and plan are inferred (not mapped): see facts.json.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import (add_podium_tower_split, add_podium_facade, add_entrance_canopy, add_revolving_door, add_curtain_wall, add_special_floors, add_parapet, add_crown_fins, add_helipad)   # replay: evolved skills

BODY = hex_color("#2e4860")
GLASS = hex_color("#54809f")
LOBBY_GLASS = hex_color("#7fa6bf")
FIN = hex_color("#cfd4d8")
DARK = hex_color("#3b4046")
STONE = hex_color("#aaa69c")
PIER = hex_color("#8f8b82")
SHOP_GLASS = hex_color("#38566b")
ROOF = hex_color("#6f7478")
PAD = hex_color("#5d6266")
PAD_MARK = hex_color("#e8d24a")


# ----------------------------------------------------------------------------- shapes





def face_edge(zone, bearing_deg, min_length=3.0):
    """The wall of a zone whose outward normal is closest to `bearing_deg` (degrees from +x)."""
    n = np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
    return max(zone.edges(min_length=min_length, simplify=0), key=lambda e: float(e.normal @ n))


# ----------------------------------------------------------------------------- L1 helper



# ----------------------------------------------------------------------------- L3 facade









# ----------------------------------------------------------------------------- L4 elements

























# ----------------------------------------------------------------------------- curved-plan facade













# ----------------------------------------------------------------------------- building

PODIUM_LEVELS = 5
TOWER_HALF = (28.0, 17.0)          # half length / half width of the tower slab
TOWER_CENTER = (23.2, -13.9)       # inferred: 5 m back from the Xinhua Road (south-east) edge
TOWER_FACETS = 56
MECH_LEVEL = 33                    # between office floors and the hotel (floors 34-55)
SKY_LOBBY = (50, 51)
CROWN_HEIGHT = 8.5
HELIPAD_Z = 245.3
STREET_BEARING = -35.0             # outward normal of the Xinhua Road face


def build_building(spec):
    b = Building(spec)
    st = b.zone("main").storeys
    street = face_edge(b.zone("main"), STREET_BEARING, min_length=20)

    # L1
    rel = np.array(TOWER_CENTER) - street.origin                     # where the inferred plate sits behind the street wall
    along, back = float(rel @ street.direction), float(-(rel @ street.normal))
    add_podium_tower_split(b, "main", podium_storeys=PODIUM_LEVELS, plan="rounded", size=(2 * TOWER_HALF[0], 2 * TOWER_HALF[1]),
                           facets=TOWER_FACETS, align=90.0 - STREET_BEARING, setback=back - TOWER_HALF[1],
                           shift=((along - street.length / 2) / ((street.length - 2 * TOWER_HALF[0]) / 2), 0.0),
                           names=("podium", "tower"))
    tw = b.zone("tower")
    core = ring(8.0, 5.5, 16, center=TOWER_CENTER, rotation=math.radians(street.angle), power=6)
    b.add_zone("core_top", core, tw.top, HELIPAD_Z - 2.3, levels=2, kind="plant")

    # podium
    b.mass("podium", STONE)
    add_podium_facade(b, "podium", SHOP_GLASS, PIER, band_color=PIER, shop_storeys=1, bay=8.4, pier_width=0.9, pier_depth=0.35,
                      sill=1.1, head=0.9, parapet=1.2, parapet_color=STONE, roof_color=ROOF)
    front = 90.0 - STREET_BEARING
    add_entrance_canopy(b, "podium", facing=front, position=0.45, width=22.0, depth=7.5, height=st[0].z1 + 0.4, thickness=0.5,
                        support="columns", count=4, color=FIN, support_color=FIN, name="canopy_main")
    add_revolving_door(b, "podium", facing=front, position=0.45, diameter=3.4, height=2.9, recess=0.325, frame_color=FIN,
                       glass_color=SHOP_GLASS, name="door_main")

    # tower
    b.mass("tower", BODY, semantic="glass")
    add_curtain_wall(b, "tower", GLASS, FIN, fin_spacing=3.0, fin_depth=0.4, fin_width=0.25, sill=1.0, spandrel=0.25, margin=0.0)
    add_special_floors(b, "tower", DARK, at=(MECH_LEVEL - PODIUM_LEVELS,), trim_color=FIN, name="belt_mech")
    add_special_floors(b, "tower", LOBBY_GLASS, at=(SKY_LOBBY[0] - PODIUM_LEVELS,), span=len(SKY_LOBBY), glazed=True, trim_color=FIN,
                       name="sky_lobby_glass")

    # roof, crown, helipad
    add_parapet(b, "tower", height=0.0, deck_color=ROOF, deck_inset=0.6)
    add_crown_fins(b, "tower", height=CROWN_HEIGHT, spacing=3.0, fin_depth=0.5, fin_width=0.25, rails=2, color=FIN, name="crown_fins")
    b.mass("core_top", DARK, semantic="equipment", name="core_top")
    b.mullions("core_top", FIN, spacing=1.5, depth=0.15, width=0.2, name="core_top_louvres",
               edges=b.zone("core_top").edges(min_length=0.5, simplify=0))
    add_helipad(b, "core_top", radius=11.0, lift=HELIPAD_Z - b.zone("core_top").top, support="legs", legs=8, deck_color=PAD,
                mark_color=PAD_MARK, name="helipad")
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 245.3) < 0.5, "helipad should top out at 245.3 m"
    assert abs(b.zone("tower").top - 233.5) < 0.1
    assert len(b.zone("podium").storeys) + len(b.zone("tower").storeys) == 54
    # podium / tower split: tower plate inside the plot and under a third of it
    assert b.zone("podium").polygon.contains(b.zone("tower").polygon)
    assert 1500 < b.zone("tower").polygon.area < 0.33 * b.zone("podium").polygon.area
    # sky lobby band sits on floors 50-51, above 200 m
    g = b.parts["sky_lobby_glass"].mesh.bounds
    assert g[0][2] > 200 and (g[1][2] - g[0][2]) > 7.5
    # helipad is the highest thing and sits over the tower
    hp = b.parts["helipad"].mesh.bounds
    assert abs(hp[1][2] - 245.3) < 0.1 and b.zone("tower").polygon.contains(Polygon(
        [(hp[0][0], hp[0][1]), (hp[1][0], hp[0][1]), (hp[1][0], hp[1][1]), (hp[0][0], hp[1][1])]).centroid)
    assert "door_main_spin" in b.joints
