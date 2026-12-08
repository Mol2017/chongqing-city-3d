# 成大·锦嘉国际大厦 (w1133763615)

Nothing but the map entry was found. Plausible office tower on the mapped outline; confidence low.

## Massing (L1)
- `main` kept at 198 m (map tag); levels revised 60 -> 46 (4.3 m office floors, assumption).
- The 2,600 m2 outline is larger than a tower plate, so it is split in code:
  `podium` 0-20 m (4 levels, full outline), `tower` 20-168 m (35 levels, set in 2.5 m),
  `upper` 168-188 m (5 levels, set in 6 m), `crown` 188-195 m (2 levels, set in 10 m)
  with fins to 198 m. 4 + 35 + 5 + 2 = 46 levels.

## Facade (L3)
- Tower and upper tier: stone-coloured wall, dark ribbon glazing per storey, projecting stone
  piers every 3 m (a masonry grid), solid corners.
- The central recess on each short side: full-height glass slot with fine mullions.
- Podium: darker stone, tall shopfront glazing, cornice line.
- Crown: glass lantern behind a comb of vertical fins.

## Elements (L4)
- `add_pier_grid`: wall + ribbon windows + piers for one zone.
- `recess_edges` / `add_recess_glazing`: glass slots in the re-entrant walls of an outline.
- `add_tier_cornice`: projecting cornice at the top of a zone (setback line).
- `add_crown_lantern`: glass box with a comb of fins.
- `add_canopy_doors`: entrance canopy and hinged doors.

## Palette
wall #b9ae9d, piers #d2c9b9, glass #2f4658, recess glass #40647e, podium #9c9384,
podium glass #263b4a, cornice #c9c0b0, crown glass #5a7f98, canopy #d9dcdb, door #2a4050

## Parts
podium_wall, podium_glass, podium_cornice, tower_wall, tower_windows, tower_piers, tower_cornice,
upper_wall, upper_windows, upper_piers, upper_cornice, recess_glass, recess_mullions,
crown_glass, crown_fins, canopy_main, door_main_l, door_main_r

## Joints
door_main_l_hinge, door_main_r_hinge (revolute)
