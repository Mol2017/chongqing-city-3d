# 皇冠国际 (Crown International) — plan

Facts: use and location only (confidence low). Mapped zones kept; all three heights are estimates.

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| part1 (east tower) | map (height revised 91.3 → 102) | slab 37 × 24 m | 0–102 | 31 |
| part2 (west tower) | map (height revised 47.9 → 102) | slab 37 × 21 m | 0–102 | 31 |
| fill1 (podium link) | map (height revised 29.3 → 22.5) | 37 × 34 m | 0–22.5 | 5 |
Roof: 3.5 m penthouse (inset 4 m) and an open crown frame of fins 8 m above each tower roof.

## Facade (L3)
- Towers (`add_slab_tower_facade`): beige wall, punched blue-grey windows on a 3.7 m grid, light piers
  between bays, darker base band over the podium height, full-height glass strip on the middle of the
  river-facing (north) and south short sides, stone-coloured cornice.
- Podium: stone wall, glass bands, piers, cornice, sign band over the entrance.

## Elements (L4)
- `add_crown_frame`: fins + ring beam crown (the "crown" of the name; shape is an assumption)
- `add_roof_penthouse`
- `add_double_door` on the north podium wall, `sign_name`

## Palette
wall #d8cfbb, pier #e6dfcf, window #4a6272, glass strip #5f7f90, base #b9ad95, crown #cdb469,
penthouse #a7a79f, podium stone #c2b79f, podium glass #3f5360, sign #b23a2e, door #5a6f78

## Parts
tower_{e,w}_{wall,windows,piers,glass_strip,cornice,penthouse,crown}, podium_wall, podium_glass,
podium_piers, podium_cornice, podium_roof, sign_name, door_main_left, door_main_right

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, 0–1.4 rad)
