# w704024921 — typical 1980s 7-storey walk-up (624 m², staggered plan) — plan

Unnamed: modelled as typical of its type and era, not from evidence about this building.

## Massing (L1)
`main`: mapped 18-point staggered outline, 0 – 24.3 m, 7 storeys. Flat site. No refinement.

## Facade (L3) — bay grid 3.2 m, pattern per wall
| wall | pattern |
|---|---|
| long S wall (edge 9, 17.9 m) | `BWWWB` |
| S wall (edge 5, 9.2 m) | `WBW` |
| long W wall (edge 4, 15.4 m) | `WwBwW` |
| S notch (edge 7) and N walls (edges 13, 17) | stair cores: `S`, `wSw`, `wSw` |
| every other wall | `Ww` tiled |
Separate punched windows with light surrounds (`add_punched_windows`), storeys 2–7; ground storey shops on the
S and W walls, plain windows on the others.

## Elements (L4)
`add_stair_core_strip(style="grille")` x 3 with roof bulkheads, `add_balcony_stacks` (55 % enclosed),
`add_security_cages` (40 %), `add_awnings` (30 %), `add_ac_units` (40 %), `add_laundry_rails`, `add_drain_pipes`,
`add_weather_streaks` (heavy), `add_shopfront_ground_floor`, `add_roof_parapet`,
`add_rooftop_clutter` (2 tanks, 3 sheds with blue sheet roofs, 3 clothes rails).

## Palette
render #a8a59b, window surrounds #c4c1b5, glass #4b5a58, balcony #b7b3a6, void #45423c, stair strip #9c988d,
grille shadow #3b3936, streaks #96938a, cages #8a8780, awnings #56789b / #5e8a72 / #8b6248, AC #d4d4cc,
pipes #6f7275, canopy #8d8a82, signs #b8433a / #d1a93a / #3f68a0 / #3f8a5c, shutter #7c7f80,
tank #a3a9ad, shed #b9b4a8, shed roof #4a74a6.

## Joints
None.
