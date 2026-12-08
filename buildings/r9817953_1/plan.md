# 重庆科技馆 第二体量（推测为B区） Science and Technology Museum, second block (r9817953_1)

No facts were found for this block beyond its mapped outline; it is built as a plausible
companion of Area A with the same two materials. Confidence low.

## Massing (L1)
- Spec zone `main` revised 54.1 m -> 26 m, 5 levels (estimate from the total floor area).
- Parallelogram plan handled as a ribbon: s west -> east, t from the north wall (0) to the south wall (1).
- `stone`: north part and both ends, strata to 20 m, a low ridge to 26 m along the north side.
- `hall`: glass hall let into the south face (t 0.58..1, s 0.14..0.86), wall leaning out, roof 17 -> 21 m.

## Facade (L3)
- Stone strata in four tones, alternate layers set back; tall slot windows on the outside walls.
- Glass hall: leaning curtain wall with mullions and transoms, roof ribs.

## Elements (L4)
`shape_skin`, `add_strata_mass`, `add_leaning_curtain_wall`, `add_slot_windows`, `add_portal`
(same functions as Area A).

## Palette
stone #c2b59b, #a89c86, #d1c6ae, #8f8676; glass #4b8aa3; mullions #dfe6e8; slots #2f3b44

## Parts
stone_strata_0..3, stone_slots, hall_glass, hall_mullions, hall_roof_ribs, portal_frame,
portal_glass, portal_canopy, door_south_l, door_south_r

## Joints
door_south_l_hinge, door_south_r_hinge (revolute)
