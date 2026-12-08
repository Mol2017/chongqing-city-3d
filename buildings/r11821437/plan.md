# 白象居 (Baixiangju) — plan

1992 hillside housing, 24 storeys without lifts, entered at storeys 1, 10 and 15, linked to the hill by sky bridges.
Set-A exemplar for ordinary Chongqing housing: every element is a cheap parametric function (target < 5 000 triangles).

## Massing (L1)
One zone `main`: the mapped outline (two parallel slabs 42 x 9 m, 2.5 m light slot between them split into three
courts), 0 – 72 m, 24 storeys (L1 4.5 m, 2.93 m above). No refinement: the map is the massing.
Site falls to the south-east (river); the north-west wall is buried about 6 m.

## Facade (L3) — bay grid 3.5 m, pattern per wall (W window, w small kitchen/bath window, B balcony)
| wall | pattern | system |
|---|---|---|
| SE long wall (river) | `BWWB` tiled | window strips + deep balcony stacks, 65 % enclosed |
| NW long wall (hill) | `WwBw` tiled | window strips + shallow service balconies, open corridors at storeys 10 and 15 |
| end walls SW / NE | `WwW` | window strips |
| notch walls | `w` | small windows |
Windows: `add_window_strips` (glass strip per stack + spandrel band per storey), a share of lit / curtained panes.

## Elements (L4)
- `add_balcony_stacks` river side (depth 1.3) and hill side (depth 0.9)
- `add_gallery_access` at storey 10 and storey 15 on the NW wall (the public corridor levels)
- `add_sky_bridge` x 2 from those corridors to the hillside (13 m and 9 m, slab piers under a landing at the far end)
- `add_tile_banding` as thin floor lines on the two long walls
- `add_ac_units`, `add_security_cages`, `add_awnings`, `add_laundry_rails`, `add_drain_pipes` (densities are parameters)
- `add_weather_streaks`, `add_slope_base` on the downhill walls (ground storey)
- roof: `add_roof_parapet`, `add_roof_bulkheads` (2 per slab), `add_rooftop_clutter` (tanks, one shed, rails)

## Palette
wall #bdb8aa, balcony concrete #c8c1ad, spandrel = wall, glass #46585f, lit pane #8a8f7c, void #4a463f,
streaks / floor lines #a8a396, base stone #857d70, cages #8d908e, awnings #5f7f9e / #6d8f78 / #8a6a52, AC #d6d6cf,
pipes #74777a, bridge deck #a7a399, bridge rail #8e8b82, tank #9aa0a3, shed roof #4f7396.

## Parts
mass_main, windows(+_spandrels,+_lit), balconies_river*, balconies_hill*, corridor_10*, corridor_15*,
sky_bridge_10*, sky_bridge_15*, ac_units, security_cages, awnings_*, laundry_*, drain_pipes, weather_streaks,
slope_base*, roof_parapet, roof_bulkheads*, roof_*.

## Joints
None (nothing on this building moves: no lifts).
