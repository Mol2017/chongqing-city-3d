# Evergrande Liberation Monument Centre Tower 1 (w809271290) — plan

Sourced: 223 m, 46 levels, glass, flat roof (all from map tags), rounded-square plan about 36 x 36 m.
Nothing else was found, so this is a plain rounded-corner glass tower of that size.

## Massing (L1)
Spec zone `main` (rounded square, 0-223 m, 46 storeys of 4.86 m) is kept and used as is.
- `shaft`: mapped plan, storeys 1-44 (0-213 m).
- `crown`: storeys 45-46 (213-223 m): the curtain wall carries on as an open glass screen round a flat roof at 215 m.

## Facade (L3)
- Curtain wall on the whole perimeter including the round corners: glass ribbon per storey, 0.9 m spandrel-glass strip,
  fins every 1.5 m of perimeter (straight faces and corners alike).
- Three dark louvre bands (refuge / plant floors, assumed) at storeys 12, 24, 36.
- Lobby: storeys 1-2 as a double-height glass band with stone piers.

## Elements (L4)
- `crown_screen`: glass screen wall with fins to 223 m, `crown_roof` deck 2 m above the shaft top.
- `roof_plant`: plant box; `bmu_crane`: window-cleaning crane on a slewing base (continuous joint `bmu_slew`).
- `canopy`, revolving door `door_main` (continuous joint `door_main_spin`).

## Palette
glass #486f84, spandrel glass #6d8b9a, fins #cfd6d9, louvres #3f4a54, crown screen glass #5d8296, roof #6a7175,
plant #8b9296, lobby stone #6f6f6c, BMU #c9a23c.

## Parts
mass_shaft, tower_glass, tower_louvres, tower_fins, crown_screen, crown_screen_fins, crown_roof, roof_plant,
bmu_base, bmu_crane, lobby_wall, lobby_glass, canopy, canopy_rods, door_main_drum, door_main.

## Joints
`door_main_spin` continuous (vertical); `bmu_slew` continuous (vertical, crane jib turns on its mast).

## Critique log
Round 1: the crown screen was a blank lighter band, an abrupt change from the shaft; nothing else wrong at this level
of evidence. Fixed: screen glass brought close to the shaft glass, transom rails every 2.5 m and a coping added.
Not changed: the shaft is a pure prism. The tags say flat roof and nothing supports setbacks or a taper.
