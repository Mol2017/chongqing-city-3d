# Chongqing World Financial Center (WFC) — plan

## Massing (L1)
Mapped polygon = tower plate only (46.4 x 45.5 m rectangle turned 53°). Spec zone `main` revised to a
311 m roof line with 72 storeys (4.32 m floor to floor); the spire takes the model to 338.9 m.
| zone | plan | storeys | z |
|---|---|---|---|
| `shaft` | plate with 4 m corner chamfers | L1–L63 | 0 – 272.2 |
| `tier1` | inset 1.3 m, chamfer 7 m | L64–L68 | 272.2 – 293.7 |
| `tier2` | inset 2.6 m, chamfer 10 m | L69–L72 | 293.7 – 311 |
| crown (loft, not a zone) | tier2 outline tapering to 38 % | – | 312.2 – 327 |
| spire | tapered mast with collars | – | 327 – 338.9 |

## Facade (L3)
- all three zones: dark spandrel glass body, one ribbon of vision glass per storey per wall, silver fins every
  3.1 m standing 0.35 m proud, silver rails on the eight corners.
- belt band (1.3 m, 0.35 m proud) at every 9th floor line: 8 segments.
- base, L1–L4: grey granite piers every 7.7 m with a fascia, tall lobby glazing between.

## Elements (L4)
`add_setback_tier`, `add_curtain_wall`, `add_belt_bands`, `add_pier_base`, `add_faceted_crown` (glass loft, hip ribs,
ring beams, cap), `add_spire` (tapered mast, collars, beacon), `add_entrance_canopy` (slab on tie rods),
`add_revolving_door` (drum shells + rotor on a joint), roof plant screen.

## Palette
spandrel glass #2c4763, vision glass #4d7396, crown glass #6c93b3, fins / belts #c3cad0, corner rails #d5dadd,
granite #8f9498, lobby glass #35556f, canopy #d9dde0, spire #d8dcdf, beacon #c8372d.

## Joints
`door_main_spin`: revolving door rotor, continuous about the vertical.
