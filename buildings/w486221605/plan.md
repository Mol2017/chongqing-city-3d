# w486221605 — residential tower of 日月光中心 (ASE / SML Center), 55 storeys, 194 m — plan

Which tower of the complex this is could not be established; the facade is modelled as typical of a 2010s
super-tall residential tower in Chongqing.

## Massing (L1)
`main`: mapped rectangle 34.1 x 23.1 m. Spec revised: roof 182 m, 55 storeys (4.5 m ground, 3.29 m above);
the map's 194 m is taken as the top of the crown. Crown in code: plant room set back 3 m (7.2 m) inside an open
frame of posts and a ring beam, 12 m, top 194 m.

## Facade (L3) — bay grid 3.1 m (W window, Y bay window, B balcony, A louvred AC niche, N recess slot)
| wall | bays | pattern |
|---|---|---|
| SW / NE 34.1 m | 11 | `BYWAWNWAWYB` |
| SE / NW 23.1 m | 7 | `BYWAWYB` |
Storeys 1–5: stone base with ribbon glazing (the tower stands against the 6-storey mall podium).
Storeys 6–55: `add_window_strips` (1.8 m panes), light piers on every bay line running past the roof.
Refuge floors at storeys 15, 29, 43: dark louvre bands (`add_refuge_floor_bands`).

## Elements (L4)
`add_balcony_stacks` (corner balconies, glass-fronted), `add_bay_window_ribbons`, `add_ac_niche_stacks`,
`add_recess_slots`, `add_pier_strips`, `add_refuge_floor_bands`, `add_roof_parapet`,
`add_residential_crown(style="frame")`.

## Palette
wall #d3ccbc, piers / frames #e4dfd1, glass #3a5266, lit pane #8d948c, slot shadow #5b5e60, louvre #6f7477,
refuge band #4a4f53, base stone #9b9588, base glass #33464f, balcony void #55585a.

## Joints
None.
