# Xinhua International Building (w486221602) — plan

Evidence is thin: height (239 m), use (office), address and the mapped slab plan are sourced; nothing about the
look of the building was found. This is a plausible slab office tower of the mapped size, not a portrait.

## Massing (L1)
Spec zone `main` (57.1 x 23.4 m rectangle, 0-239 m; 56 storeys is an estimate at 4.27 m) is kept.
Refinements in code, slab ends stepping in near the top:

| zone | storeys | z | plan |
|---|---|---|---|
| `body` | 1-48 | 0-205 m | full slab |
| `tier_1` | 49-52 | 205-222 m | 5 m cut off each end |
| `tier_2` | 53-56 | 222-239 m | 10 m cut off each end |

## Facade (L3)
- Long faces (NW, SE): glass curtain wall, ribbon glazing per storey, vertical fins at 1.4 m.
- Two dark louvre bands on the long faces at storeys 18 and 34 (refuge / plant floors, positions assumed).
- Short ends: solid light metal "bookend" walls wrapping 2.5 m round the corners, a 4.5 m central vertical glass slot,
  dark horizontal panel joints every 4 storeys.
- Podium levels 1-3: stone plinth 0.4 m proud with tall shopfront bays.

## Elements (L4)
- `crown_screen`: open louvre screen (posts + rails) 6 m high round the top roof.
- `helipad`: round deck on a short drum, centred on the top roof.
- `canopy` with tie rods and revolving door `door_main` on the SE face.

## Palette
glass #3f6b7a, spandrel #8fa3a8, fins #c5ccce, end walls #d6d9d4, joints #70797c, louvres #46525d, stone #77706a, screen #b4bbbd, helipad deck #5f6668, marking #d9c979.

## Parts
mass_body, mass_tier_1, mass_tier_2, tower_glass_*, tower_fins_*, end_wall_*, end_slot_*, end_joints_*, tower_louvres, podium_wall, podium_glass,
crown_screen, helipad, helipad_marking, canopy, canopy_rods, door_drum, door_main.

## Joints
`door_main_spin`: continuous, vertical axis.

## Critique log
Round 1: the two end walls were blank 239 m slabs with one thin slot; long faces had a uniform grid with no plant floors;
end-wall grey read too dark. Fixed: slot widened 3 -> 4.5 m, panel joints every 4 storeys, lighter end-wall colour,
two louvre bands.
Round 2: checked crown and ends again; tiers, screen and helipad read correctly. No further change. The slab is 10:1
slender seen from the end because the mapped plan is 23.4 m deep; left as mapped.
