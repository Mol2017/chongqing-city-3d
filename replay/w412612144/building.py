"""Chongqing Times Square: six-level mall podium filling the mapped block and a 195 m tower
(Times Palace offices / flats) on its Qingnian Road side.

The tower's position, plate and appearance are inferred, and the 195 m map tag is unverified:
see facts.json.
"""
import math

import numpy as np

from cityagent.sdk import *
from cityagent.skills import (add_podium_tower_split, add_setback_tiers, add_podium_facade, add_atrium_front, add_media_screen, add_sign_letters, add_entrance_canopy, add_revolving_door, add_curtain_wall, add_parapet, add_belt_bands, add_crown_fins)   # replay: evolved skills

WALL = hex_color("#d5d3ca")
GLASS = hex_color("#4c7f8e")
TOWER_PIER = hex_color("#c2c0b6")
STONE = hex_color("#c9c2b3")
PIER = hex_color("#a8a195")
SHOP_GLASS = hex_color("#35586a")
ATRIUM_GLASS = hex_color("#5a8ea6")
SCREEN = hex_color("#18222e")
SIGN = hex_color("#c7a23a")
METAL = hex_color("#cfd4d8")
ROOF = hex_color("#6f7478")
DARK = hex_color("#3b4046")


# ----------------------------------------------------------------------------- shapes

def shape_chamfered_rect(length, width, chamfer, angle_deg=0.0, center=(0.0, 0.0)):
    """Rectangle `length` x `width` with 45-degree corner cuts of `chamfer`, turned by `angle_deg`.
    Always 8 points, counter-clockwise, so rings of different chamfer loft onto each other."""
    hx, hy, c = length / 2.0, width / 2.0, max(chamfer, 0.01)
    pts = [(hx - c, -hy), (hx, -hy + c), (hx, hy - c), (hx - c, hy),
           (-hx + c, hy), (-hx, hy - c), (-hx, -hy + c), (-hx + c, -hy)]
    ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    return [(center[0] + x * ca - y * sa, center[1] + x * sa + y * ca) for x, y in pts]




def face_edge(zone, bearing_deg, min_length=3.0):
    """The wall of a zone whose outward normal is closest to `bearing_deg` (degrees from +x)."""
    n = np.array([math.cos(math.radians(bearing_deg)), math.sin(math.radians(bearing_deg))])
    return max(zone.edges(min_length=min_length, simplify=0), key=lambda e: float(e.normal @ n))


# ----------------------------------------------------------------------------- L1 helper



# ----------------------------------------------------------------------------- L3 facade









# ----------------------------------------------------------------------------- L4 elements

























# ----------------------------------------------------------------------------- facade systems









# ----------------------------------------------------------------------------- building

PODIUM_LEVELS, PODIUM_STOREY = 6, 5.0
TOWER_LEVELS = 45
TOWER_TOP = 181.0
CROWN_TOP = 191.5
TOP = 195.0
TOWER_SIZE = (44.0, 30.0, 3.5)       # length, width, corner chamfer
TOWER_SETBACK = 5.0                  # from the Qingnian Road edge
TOWER_SHIFT = 16.0                   # along that edge from its middle, towards the north
ROAD_BEARING = 146.0                 # outward normal of the Qingnian Road (north-west) face
SQUARE_BEARING = -82.0               # face on Jiefangbei square (south)
MINZU_BEARING = -34.0                # face on Minzu Road (south-east)
PLANT_SIZE, PLANT_CENTER = (20.0, 9.0), (22.0, 8.0)   # cooling plant enclosure on the mall roof


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")

    # L1: podium with mall storeys, tower set against the Qingnian Road edge
    # this program lays out its own floors (5 m mall storeys): one site zone carries them, the skills split it
    pod_top = PODIUM_LEVELS * PODIUM_STOREY
    h, ch = (TOWER_TOP - pod_top) / TOWER_LEVELS, (CROWN_TOP - TOWER_TOP) / 3
    floors = [Storey(f"L{i + 1}", i * PODIUM_STOREY, (i + 1) * PODIUM_STOREY) for i in range(PODIUM_LEVELS)]
    floors += [Storey(f"L{PODIUM_LEVELS + i + 1}", pod_top + i * h, pod_top + (i + 1) * h) for i in range(TOWER_LEVELS)]
    floors += [Storey(f"L{PODIUM_LEVELS + TOWER_LEVELS + i + 1}", TOWER_TOP + i * ch, TOWER_TOP + (i + 1) * ch) for i in range(3)]
    b.add_zone("site", b.footprint, 0.0, CROWN_TOP, levels=len(floors)).storeys = floors
    road = face_edge(main, ROAD_BEARING, min_length=30)
    north = 1.0 if road.direction[1] > 0 else -1.0
    add_podium_tower_split(b, "site", podium_storeys=PODIUM_LEVELS, plan="chamfered", size=TOWER_SIZE[:2], chamfer=TOWER_SIZE[2],
                           align=90.0 - ROAD_BEARING, setback=TOWER_SETBACK,
                           shift=(north * TOWER_SHIFT / ((road.length - TOWER_SIZE[0]) / 2), 0.0), names=("podium", "tower_all"))
    tiers = add_setback_tiers(b, "tower_all", tier_storeys=(2, 1), scales=(0.86, 0.70), names=["tower", "crown1", "crown2"])
    crown = tiers[1:]
    pod, tw = b.zone("podium"), b.zone("tower")

    # podium
    b.mass("podium", STONE)
    add_podium_facade(b, "podium", SHOP_GLASS, PIER, band_color=PIER, shop_storeys=1, bay=8.4, pier_width=0.9, pier_depth=0.35,
                      sill=1.6, head=1.4, parapet=1.2, parapet_color=STONE, roof_color=ROOF)
    sq, mz, rd = 90.0 - SQUARE_BEARING, 90.0 - MINZU_BEARING, 90.0 - ROAD_BEARING      # compass bearings of the three fronts
    add_atrium_front(b, "podium", facing=sq, position=0.27, width_ratio=0.38, glass_color=ATRIUM_GLASS, frame_color=METAL,
                     name="atrium_square")
    add_media_screen(b, "podium", facing=sq, position=0.74, width_ratio=0.40, first_storey=1, last_storey=5, frame_color=DARK,
                     screen_color=SCREEN, name="screen_square")
    add_sign_letters(b, "podium", letters=11, height=2.4, facing=sq, position=0.74, width_ratio=0.36, level=(pod.top - 2.8) / pod.top,
                     color=SIGN, name="sign_main")
    add_entrance_canopy(b, "podium", facing=sq, position=0.27, width=16.0, depth=4.5, height=PODIUM_STOREY + 0.3, thickness=0.4,
                        support="rods", count=5, color=METAL, support_color=METAL, name="canopy_main")
    add_revolving_door(b, "podium", facing=sq, position=0.27, diameter=3.4, height=2.9, recess=0.325, frame_color=METAL,
                       glass_color=SHOP_GLASS, name="door_main")
    add_media_screen(b, "podium", facing=mz, position=0.5, width_ratio=0.40, first_storey=2, last_storey=5, frame_color=DARK,
                     screen_color=SCREEN, name="screen_minzu")
    add_entrance_canopy(b, "podium", facing=rd, position=0.5 + north * TOWER_SHIFT / road.length, width=10.0, depth=3.5,
                        height=PODIUM_STOREY + 0.3, thickness=0.35, support="rods", count=3, color=METAL, support_color=METAL,
                        name="canopy_tower")
    plant = b.add_zone("podium_plant", shape_chamfered_rect(PLANT_SIZE[0], PLANT_SIZE[1], 0.5, face_edge(pod, SQUARE_BEARING, min_length=30).angle, PLANT_CENTER), pod.top, pod.top + 3.5,
                       levels=1, kind="plant")
    b.mass("podium_plant", DARK, semantic="equipment", name="podium_plant")
    b.mullions("podium_plant", METAL, spacing=1.5, depth=0.15, width=0.2, name="podium_plant_louvres")

    # tower and crown
    for nm in ["tower"] + crown:
        b.mass(nm, WALL)
        # the ribbon facade: a ribbon window per storey, cut into bays by wide shallow piers; chamfer faces stay solid
        add_curtain_wall(b, nm, GLASS, TOWER_PIER, fin_spacing=7.3, fin_depth=0.25, fin_width=0.8, sill=1.05, spandrel=0.45,
                         margin=0.5, min_wall=6.0)
        add_parapet(b, nm, height=0.0 if nm == "tower" else 0.9, thickness=0.4, color=WALL, deck_color=ROOF)
    for nm in ["tower", crown[0]]:
        add_belt_bands(b, nm, METAL, every=0, height=0.8, proud=0.4, at_top=True, name=f"crown_coping_{nm}")
    add_crown_fins(b, crown[-1], height=TOP - CROWN_TOP, spacing=3.0, fin_depth=0.6, fin_width=0.25, rails=1, color=METAL,
                   name="crown_fins")
    return b


def run_tests(b):
    lo, hi = b.bounds()
    assert abs(hi[2] - 195.0) < 0.5, "top should be at the tagged 195 m"
    # podium / tower split
    pod, tw = b.zone("podium"), b.zone("tower")
    assert abs(pod.top - 30.0) < 0.1 and len(pod.storeys) == 6
    assert pod.polygon.contains(tw.polygon), "tower plate must sit inside the mapped block"
    assert 1100 < tw.polygon.area < 0.25 * pod.polygon.area
    assert len(pod.storeys) + len(tw.storeys) + len(b.zone("crown1").storeys) + len(b.zone("crown2").storeys) == 54
    # the tower stands on the Qingnian Road (north-west) half of the block
    c = tw.polygon.centroid
    assert c.x < 0 and c.y > 0
    # crown steps in
    assert tw.polygon.area > b.zone("crown1").polygon.area > b.zone("crown2").polygon.area
    assert "door_main_spin" in b.joints
