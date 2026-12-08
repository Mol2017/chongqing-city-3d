# 长江汇当代美术馆 — plan

No verified facts on the exterior (confidence low): mapped outline kept, height estimated, a plausible
contemporary art museum treatment.

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| main | map (height revised 75.8 → 30) | irregular decagon 50 × 64 m | 0–30 | 6 |
| body | code | same outline | 0–19.8 | storeys 1–4 |
| clerestory | code | outline inset 2 m | 19.8–24.9 | storey 5 |
| top_box | code | same outline | 24.9–30 | storey 6 |

## Facade (L3)
- Body: warm grey stone, joint lines every 1.2 m in height and 3 m along the wall, sparse tall slot windows (deterministic pattern).
- Clerestory: recessed continuous glass with slim mullions.
- Top box: dark zinc panels with standing seams at 1.5 m, 1 m parapet.

## Elements (L4)
- `add_roof_monitors`: row of north-light sawtooth skylights across the roof
- `add_wall_portal`: deep framed entrance on the longest road-facing wall, glass infill, two hinged leaves
- `sign_museum`: vertical sign blade beside the portal

## Palette
stone #cfc8b7, joint #b2ab9b, slot glass #2f3d45, clerestory glass #5a7884, zinc #57585a, seam #6c6d70,
roof #8e8f8a, monitor glass #86a6b0, portal #3a3b3d, door #6f8690, sign #c7402d

## Parts
gallery_wall, stone_joints, slot_windows, clerestory_glass, clerestory_mullions, top_box, top_box_seams,
roof_slab, roof_monitors, roof_monitor_glass, entrance_portal, entrance_glass, door_main_left, door_main_right, sign_museum

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, 0–1.4 rad)
