# Yingli International Finance Centre (w704026256) — plan

## Massing (L1)
Spec zone `main` (34.8 x 31.1 m rectangle, 0-288 m, 58 storeys of 4.97 m) is kept as the envelope.
Refined in code into a stepped shaft whose corners retreat as it rises:

| zone | storeys | z | plan |
|---|---|---|---|
| `tier_a` | 1-27 | 0-134 m | full rectangle, corners rounded r = 3 m |
| `tier_b` | 28-39 | 134-194 m | corners notched 5 m, notch refilled by a convex round (r = 11 m) |
| `tier_c` | 40-49 | 194-243 m | corners notched 9 m, round r = 15 m |
| `crown` | 50-58 | 243-288 m | glazed ogive: tier_c plan curving inward to a pinnacle at 279 m, 9 m finial |

Each setback ends in a curved glass shoulder (quarter-ellipse loft, 9 m high) from the lower plan to the upper one.

## Facade (L3)
- Curtain wall on all tiers: ribbon glazing per storey (0.8 m spandrel-glass strip at each slab), silver vertical fins at 1.6 m,
  and a pair of full-height pilasters on each face marking the central shaft (`tower_pilasters`).
- Lobby: storeys 1-2 in grey stone with tall glass bays.

## Elements (L4)
- `crown_glass` lofted ogive + `crown_diagrid` diamond lattice (the "tessellated diamonds") + `crown_pinnacle` finial to 288 m.
- `shoulder_b`, `shoulder_c` curved setback caps.
- `canopy` glass entrance canopy with tie rods, revolving door `door_main` (continuous joint `door_main_spin`).

## Palette
glass #4d7693, crown glass #3f6682, spandrel glass #7d98ab, fins #d6dce0, base stone #8a8e92, diagrid #e3e7ea, door glass #2f4a5e.

## Parts
mass_tier_a/b/c, tower_glass_a/b/c, tower_fins_a/b/c, shoulder_b, shoulder_c, crown_glass, crown_diagrid, crown_pinnacle, tower_pilasters,
lobby_wall, lobby_glass, canopy, canopy_rods, door_main_drum, door_main.

## Joints
`door_main_spin`: continuous, vertical axis through the revolving door.

## Critique log
Round 1: crown read as an onion dome; setbacks too faint (area test failed at first: tier c was 87 % of tier a);
first setback too high (58 % of height); light spandrels made a horizontal grid where the real tower is vertical;
shoulders darker than the wall read as blobs; no central shaft. Fixed: deeper notches, lower tiers, spandrel glass
colour, thinner spandrel, pilasters, shoulders in wall glass.
Round 2: crown still a low dome (21 m on a 31 m shaft). Fixed: crown starts at storey 50 (243 m), profile power 1.35,
9 m finial; fins made shallower so faces do not turn solid grey at grazing angles.
