# 复星国际中心 Fosun International Center (w1309512033) — plan

## Massing (L1)
Spec zone `main` is the whole 6,034 m2 boomerang outline at 213 m; that is podium plus tower, so it is split.

| zone | storeys | z | plan |
|---|---|---|---|
| `podium_1` | 1-2 | 0-9.3 m | full mapped outline |
| `podium_2` | 3-4 | 9.3-19 m | outline with a 9 m strip removed on the sides facing Luohan Temple (south-east) |
| `podium_3` | 5 | 19-23.9 m | 18 m strip removed |
| `tower` | 1-43 | 0-208 m | faceted octagon about 40 x 37 m in the north lobe, long side parallel to the lobe's south-east edge |
| `crown` | 44 | 208-213 m | parapet screen round the roof, plant box |

The tower is a loft through four octagonal sections whose corner chamfers swap from corner to corner with height
(large on NE/SW at the foot, on NW/SE at 45 % height, back again at 85 %), with a slight taper to the top: flat
inclined facets, the "polyhedral" form the designers describe. Which lobe holds the tower is a guess.

## Facade (L3)
- Tower: ribbon glazing per storey following the facets, light metal ridge lines on the eight facet edges,
  slim fins on straight lines up each facet.
- Podium: warm grey stone, two-storey shopfront bays at street level, ribbon windows above.

## Elements (L4)
- `terrace_deck_*` planted decks on each podium step, `terrace_rail_*` glass balustrades.
- `crown_parapet`, `roof_plant`.
- `canopy` + revolving door `door_main` on the north-west street front.

## Palette
tower glass #557f93, spandrel #89a3b0, ridges/fins #e1e6e8, podium stone #b9b2a6, podium glass #3e5a66,
shopfront glass #2b3d47, terrace deck #8d9a7c, rail glass #a9c4cb, plant #8b9296.

## Parts
podium_wall_1/2/3, podium_glass, podium_bands_1/2/3, terrace_deck_1/2, terrace_rail_1/2, tower_body, tower_glass,
tower_ridges, tower_fins, podium_roof, crown_parapet, crown_roof, roof_plant, canopy, canopy_rods, door_main_drum, door_main.

## Joints
`door_main_spin`: continuous, vertical axis.

## Critique log
Round 1: silhouette right at the first try (low stepped podium, slender faceted shaft). Defects: fins and ridge bars lay
in the wall plane and were half hidden by the glass ribbons; the top podium roof had the wall colour. Fixed: bars pushed
0.2 m proud, `podium_roof` deck added. A test now checks that no part of the leaning tower body leaves the mapped outline.
Remaining dashes on the fins in far views are renderer aliasing (0.22 m bars at 0.3 m per pixel); close views are continuous.
