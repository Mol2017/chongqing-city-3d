# w704006708 — Baixiangjie heritage-style shop building (unnamed) — plan

Type exemplar: rebuilt Republican-era (民国风) grey-brick commercial street building, low-rise.

## Massing (L1/L2)
- `main`: mapped rectangle 32.1 x 15.7 m. Revised from 1 storey / 4.5 m to 2 storeys / 8.1 m
  (4.5 m shop floor + 3.6 m upper floor): the levels=1 tag is a batch placeholder (a hotel next door
  carries it too). Inference only, confidence low.
- Roof (L4): two parallel double-pitch tile roofs (spans=2) along the long axis, pitch 0.5,
  rise about 2 m -> model top about 10.6 m.

## Facade (L3)
- Bay 4.0 m on the two long (street) walls, brick piers on every bay line running to the cornice.
- Ground storey: timber shopfront per bay (frame, glass, lattice transom, door every other bay), name board above.
- Storey line: tiled pent eave (腰檐) on timber brackets.
- Upper storey: two lattice windows per bay with stone lintel and sill.
- Gable walls: plain brick with two windows per storey.

## Elements (L4)
- `add_stone_plinth_with_steps` (0.45 m base, 3 steps at the main door)
- `add_shopfront_row` (bay, pier width, door rhythm, sign palette)
- `add_pent_eave` (depth, drop, bracket spacing)
- `add_lattice_windows` (per_bay=2, lintels)
- `add_brick_quoins_and_cornice` (quoin size, cornice steps, string course)
- `add_gable_tile_roof` (spans=2, eave 0.8, verge 0.25, tile ribs 0.8)
- `add_double_door` (main door, revolute joints)

## Palette
brick #7d8284, dark brick #6a6f72, stone #a39e92, timber #4b2f25, timber red #6a2f25, glass #33464d,
transom pane #bda66f, window glass #55676d, tile #41454a, rib #2e3135, sign boards #2a2420 #3b1f1a #1f2f2a with gold #c9a14a

## Parts
mass_main, plinth_stone, steps_stone, piers_brick, shopfront_frames, shopfront_glass, shopfront_transoms,
shopfront_doors, sign_shop*, pent_eave, pent_eave_brackets, windows_upper*, windows_gable*, quoins,
cornice, string_course, roof_gable, roof_tiles, roof_ribs, roof_ridge, door_main_*

## Joints
door_main_left_hinge, door_main_right_hinge (revolute)
