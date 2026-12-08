# 法国领事馆旧址 (former French consulate, c. 1898) — plan

Type exemplar: arcaded colonial masonry building (券廊式), grey brick.

## Massing (L1/L2)
- `main`: mapped rectangle 31.5 x 17.7 m, 0 -> 13.5 m, 3 storeys of 4.5 m. Not revised (no source found).
- `core` (refinement in code): `main` inset by the veranda depth 2.6 m, same height; the solid building
  behind the arcades. The veranda ring between `core` and the footprint is open, with floor slabs.
- Hip roof 3.4 m over the whole footprint, eave overhang 0.7 m, two chimneys -> top about 18.2 m.

## Facade (L3)
- Arcade on all four sides, every storey: bay about 3.5 m (9 bays on the long walls, 5 on the short),
  piers 0.8 m wide (corner piers 1.0 m), round arches springing so that every crown sits 0.65 m under
  the floor line; upper storeys have a balustrade between the piers, the ground storey is open above the plinth.
- Back wall (core): one tall door per bay per storey.

## Elements (L4)
- `add_stone_plinth_with_steps`: 0.9 m stone base, 5 steps at the east entrance.
- `add_arcade_veranda`: piers, arches (segments = smoothness), archivolt rings, balustrades, floor slabs, back-wall doors.
- `add_brick_quoins_and_cornice`: quoins on the corner piers, corbelled cornice, string courses at floor lines.
- `add_hip_tile_roof`: hip roof, ridge, chimneys.
- `add_double_door`: main door on the core wall behind the centre bay (revolute joints).

## Palette
brick #84888a, shadowed back wall #5d6163, stone trim #b8b3a6, balustrade #aaa69b, plinth #8f8a7e,
tile #44474b, ridge #303336, door timber #3a2a22 / #5a3a2a, door glass #2f3b40, chimney #6f6660

## Parts
mass_core, plinth_stone, steps_stone, arcade_floors, arcade_piers, arcade_arches, arcade_rings,
arcade_balustrade, arcade_doors, quoins, cornice, string_course, roof_tiles, roof_ridge, chimneys, door_main_*

## Joints
door_main_left_hinge, door_main_right_hinge (revolute)
