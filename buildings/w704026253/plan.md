# w704026253 — 11-storey commercial / office block, Jiefangbei core (unnamed) — plan

Type exemplar: 1990s Chongqing mid-rise commercial block (tile cladding, strip windows, shop floors, rooftop signs).

## Massing (L1/L2)
- `main`: mapped polygon (69 x 27 m, rounded north-west end), 0 -> 37.5 m, 11 storeys (4.5 + 10 x 3.3). Not revised.
- Site climbs about 11 m from the south-east end to the north-west end. `GRADE` holds the outside ground
  level along each wall (sampled from the project terrain grid); the shop storey of each wall is the first
  storey at street level (`grade_storey`), two shop storeys at the low end. Storeys below grade stay blank.
- Roof: parapet 1.2 m, lift machine room, stair head, water tank, rooftop billboard -> top about 42.5 m.

## Facade (L3)
- Straight walls: one ribbon window per office storey (sill 0.9, head 0.6), flat tile piers every 3.8 m,
  slim aluminium mullion in each bay, tile spandrels (the mass).
- Rounded north-west tip (the 4 short walls): blue glass curtain wall with mullions and spandrel lines.
- Shop storeys: aluminium shopfronts 4.2 m bay, coloured fascia signs, a continuous ledge above.
- AC units under about 10 % of the office windows.

## Elements (L4)
- `add_strip_window_facade` (bay, pier width, mullions per bay, storeys_of)
- `add_curtain_wall` (mullion spacing, spandrel lines)
- `add_shopfront_row` (storeys_of for the sloping street)
- `add_ac_units` (density)
- `add_roof_plant` (parapet, machine room, stair head, tank; placed with `roof_spots`)
- `add_rooftop_billboard`, `add_blade_sign`, `add_entrance_canopy`, `add_double_door`

## Palette
tile #d2cec0, pier tile #c1bcad, glass #48646f, curtain glass #3f6a7d, aluminium #a9afb1, base granite #6e6964,
shop glass #2f4148, signs #c0392b #1f5fa8 #e2b33c #2e8b57 #e8e4d8, roof #5c5f60, AC #c8c8c2, billboard #b8322a

## Parts
mass_main, base_wall, strip_glass, strip_piers, strip_mullions, curtain_glass, curtain_mullions, shopfront_*,
sign_shop_*, shop_ledge, ac_units, roof_slab, roof_parapet, roof_plant, roof_tank, sign_rooftop*, sign_blade*,
canopy_main, door_main_*

## Joints
door_main_left_hinge, door_main_right_hinge (revolute)
