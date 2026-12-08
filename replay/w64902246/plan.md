# World Trade Centre Chongqing (WTCC) — plan

## Massing (L1)
The mapped polygon (5113 m²) is the whole block. The tower plate is the second mapped outline inside it
(OSM way 1430534886, 1487 m², a triangle with its three corners cut off). Storey lines are those of the spec
(60 storeys over 262 m).
| zone | plan | storeys | z |
|---|---|---|---|
| `podium` | mapped block | L1–L6 | 0 – 26.3 |
| `tower` | mapped tower plate | L7–L54 | 26.3 – 235.8 |
| `crown1..3` | tower plate scaled 0.84 / 0.66 / 0.48 | L55–56, L57–58, L59–60 | 235.8 – 262 |
| spire | tapered mast, 3 collars | – | 262 – 283.1 |

## Facade (L3)
- podium: beige stone body, shopfront glazing between piers at street level, ribbon windows and floor bands
  above, parapet; media screen and canopy on the Zourong Road (north-east) face.
- tower: blue curtain wall (dark spandrel body, vision ribbon per storey), light metal fins every 2.9 m on the
  three long faces; the three short faces are solid metal pylons with one window strip, rising 6 m above the roof.
- belt band every 12 storeys of the tower.
- crown tiers: same curtain wall in a lighter glass, metal coping on each step.

## Elements (L4)
`add_podium_facade`, `add_media_screen`, `add_entrance_canopy`, `add_revolving_door`, `add_corner_pylons`,
`add_stepped_crown`, `add_parapet`, `add_roof_deck`, `add_spire`, louvred plant enclosure on the podium roof west of the tower (zone `podium_plant`).

## Palette
tower spandrel #2b4f63, vision glass #4f839c, crown glass #6a9bb2, metal #c9cfd2, podium stone #bdb6a8,
podium piers #a39c8e, shop glass #3a5a6c, screen #18222e, roof #6f7478, spire #d8dcdf, beacon #c8372d.

## Joints
`door_main_spin`: revolving door rotor at the podium entrance.
