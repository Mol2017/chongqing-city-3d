# 千佛寺 — plan

Facts: history and hall names only (confidence low for the form). The mapped irregular outline is kept
as a two-storey podium; halls are placed on the largest rectangles that fit inside it.

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| main | map (height revised 35.5 → 18) | irregular, 37 × 55 m | 0–18 | 4 |
| podium | code | same outline | 0–9 | storeys 1–2 |
| hall_main | code: largest inscribed rectangle, inset 2 m | on the terrace (10.5) | upper eave ≈ 18.8, ridge ≈ 23.6, finial 25.3 | 2 (double eave) |
| hall_side, pavilion | code: next inscribed rectangles | on the terrace | single eave | 1 |

## Facade (L3)
- Podium: ochre-yellow wall, stone base band, lattice windows on a 3.6 m grid, red pilaster columns, painted band,
  grey-tile pent eave round the top, stone balustrade on the terrace edge.
- Halls: red columns round a gallery, yellow wall behind, dark-red lattice doors on the front, painted beam band.

## Elements (L4)
- `largest_inscribed_rect`: fits a hall into an irregular outline
- `add_temple_hall`: plinth, colonnade, wall, optional skirt roof (double eave), curved hip roof, ridge, finial
- `shape_curved_hip_roof`, `shape_ridge_beam`, `shape_balustrade`, `shape_wall_colonnade` (as on the Great Hall)
- gate: two hinged door leaves with a small tiled hood in the podium wall facing south-west

## Palette
wall yellow #d9a13c, column red #9f2b22, tile grey #50565a, ridge #8b8f8c, band #2c5f6e, stone #bdb6a4,
rail #d9d5c8, lattice #6e2a20, window #3b2c28, gold #d1a93a, terrace #a9a497

## Parts
podium_wall, podium_base, podium_windows, podium_columns, podium_band, podium_eave, terrace_floor,
balustrade_terrace, hall_{main,side}_{plinth,wall,columns,doors,band,roof,ridge,finial}, pavilion_*,
gate_hood, door_main_left, door_main_right

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, 0–1.4 rad)
