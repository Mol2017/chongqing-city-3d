# 重庆市规划展览馆（弹子石新馆）— plan

Facts are thin (confidence low): the mapped free-form outline is kept exactly, the height is an estimate,
the facade is a plausible contemporary exhibition-hall treatment, not a verified one.

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| main | map (height revised 26.2 → 24) | three-armed free-form outline, 148 × 82 m | 0–24 | 4 |

## Facade (L3)
- Glass body: the outline inset 1.2 m, dark blue-grey glass, full height (`hall_glass`).
- White ribbons: one continuous band at the plinth, at each floor line and at the roof, each the
  outline buffered outward by a different overhang so the bands flow in and out (`add_ribbon_bands`).
- Slim white vertical fins every 2.4 m between the ribbons, following the curve (`add_outline_fins`).

## Elements (L4)
- `add_roof_terrace`: roof deck, glass rail set back from the edge, planted area
- `shape_skylight`: low elliptical glass dome over the centre
- `add_entrance_portal`: white frame, glass infill and a two-leaf door on the south-west bay facing the river

## Palette
ribbon white #e8e8e2, glass #48656f, fin #d5d8d4, plinth stone #b7b1a3, deck #a9aaa2, garden #6c8c58,
rail glass #8fb0b8, skylight #7fa5b0, door #2f4148

## Parts
plinth, hall_glass, ribbon_bands, facade_fins, roof_deck, roof_garden, roof_rail, skylight,
skylight_ring, entrance_portal, entrance_glass, door_main_left, door_main_right

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, 0–1.4 rad)
