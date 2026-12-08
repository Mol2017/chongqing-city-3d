# 山城记忆馆（十八梯）— plan

Type exemplar: small two-storey Bayu (巴渝) timber-frame building on a stepped lane.

## Massing (L1/L2)
- `main`: mapped rectangle 18.1 x 10.0 m, 0 -> 8.0 m (eave line), 2 storeys (4.5 + 3.5). Not revised.
- Roof is an L4 element on top of `main`: double-pitch, ridge along the long axis, pitch 0.5,
  ridge about 2.5 m above the eave -> model top about 10.9 m.
- Site falls 2.6 m to the south; the stone base (1.2 m) takes up the slope, front = south long wall.

## Facade (L3)
- Walls: white lime-plaster infill (the mass), divided by a dark timber chuandou frame:
  posts every 3.0 m on the eave walls, every 2.0 m on the gable walls, tie beams at floor and eave
  lines, two rows of ties inside each gable triangle with the posts running up to the roof slope.
- One lattice window per bay per storey (warm paper-coloured pane, dark frame, lattice bars).

## Elements (L4)
- `add_stone_plinth_with_steps`: stone base 1.2 m, proud 0.25 m, flight of 7 steps with cheek walls at the door.
- `add_chuandou_frame`: posts, ties, gable frame.
- `add_lattice_windows`: bay windows with lattice density parameter.
- `add_timber_gallery`: upper-floor gallery on the front, posts up to the eave, struts below.
- `add_gable_tile_roof`: 小青瓦 double-pitch roof, eave depth 1.2 m, verge 0.7 m, tile ribs every 0.7 m, ridge with upturned ends.
- `add_double_door`: two hinged timber leaves (revolute joints), plaque above (sign), two red lanterns (sign).

## Palette
stone #8f8a7e, plaster #e2ddcf, timber #4a3326, light timber #6e4c36, tile #41454a, tile rib #2e3135,
window paper #c8b488, lantern #b3261e, plaque #2a2420 / gold #c9a14a

## Parts
mass_main, plinth_stone, steps_stone, frame_timber, windows_lattice (+frames, bars), gallery_timber,
roof_gable, roof_tiles, roof_ribs, roof_ridge, door_frame, door_main_left/right, sign_plaque, sign_lanterns

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, 0..1.4 rad)
