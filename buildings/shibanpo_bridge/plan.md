# 重庆长江大桥（石板坡）+ 复线桥 — plan

A structure, not a building. Bridge frame: `s` metres along `site.path` from its first point
(south / Nan'an end), `t` to the left (west = upstream), `z` up (0 = river surface). The `deck`
zone of the spec is a placeholder and is not used for geometry.

## Two bridges side by side

| | old bridge (1980) | second bridge (2006) |
|---|---|---|
| side | east, centre t = −12.2 | west / upstream, centre t = +13.2 |
| deck width | 21 m | 19 m |
| system | T-frames + 35 m suspended spans | continuous rigid frame, steel box in the main span |
| gap between decks | 5 m | |

Deck top of both = `z_line(s)` of the spec (57.2 m at the south end → 37.8 m at the north end).

## Layout along s (path length 1072.6 m)

| s (m) | old bridge | second bridge |
|---|---|---|
| 0 | south abutment | south abutment (span cut to the mapped length) |
| 104.5 | T1, arms 69.5 m, root 11.0 m | main pier (twin thin walls), root 16 m |
| 278.5 | T2, arms 69.5 m, root 11.0 m | — (330 m span passes over) |
| 434.5 | T3, arms 51.5 m | main pier (twin thin walls), root 16 m |
| 572.5, 710.5, 848.5, 986.5 | T4–T7, arms 51.5 m, root 8.2 m | wall piers, root 8 m |
| 1072.6 | north abutment | north abutment |

Old spans 104.5 + 174 + 156 + 4×138 + 86.5; every gap between arm tips is a 35 m suspended span
(drawn slightly shallower so the hinges read). Second bridge spans 104.5 + 330 + 4×138 + 86.1;
the middle 108 m of the 330 m span is the steel box (different colour).

The main channel is under the 174 / 156 m spans (water at s 95–455); T4–T6 stand on the
Shanhuba sandbar, T7 at the north bank.

## Elements (L4) and functions

- `shape_haunched_girder(...)` — variable-depth box girder between two stations (also used for
  single cantilever arms).
- `add_t_frame_bridge(...)` — old bridge: per pier two arms × two boxes, suspended spans, slab.
- `add_rigid_frame_bridge(...)` — second bridge: haunched spans + steel closure segment.
- `shape_twin_leg_pier(...)`, `shape_hollow_pier(...)`, `shape_pile_cap(...)`.
- `shape_deck_furniture(...)` — asphalt, walkways, kerbs, railings, lane lines; `shape_lamp_post(...)`.
- `shape_season_figure(...)` + `shape_plinth(...)` — the four aluminium bridgehead statues, as
  stylised horizontal figures on stone plinths (each pose slightly different).

## Palette

| part | colour |
|---|---|
| old concrete (weathered) | `#b8b3a6` |
| new concrete | `#c6c3b9` |
| steel box segment | `#aeb4b8` |
| piers / caps | `#b0aca1` / `#9e9a90` |
| asphalt, walkway, kerbs | `#4a4d52`, `#9a9b98`, `#cfccc2` |
| railings / lamps | `#d5d3cb` / `#8b9096` |
| statues (cast aluminium) | `#c9ccce` |
| plinths (stone) | `#a79f90` |

## Parts

`old_girder`, `old_suspended_spans`, `old_slab`, `old_expansion_joints`, `old_piers`, `new_girder`, `new_steel_box`,
`new_slab`, `new_piers`, `pile_caps`, `deck_asphalt`, `sidewalks`, `barriers`, `railings`,
`lane_lines`, `lamps`, `abutments`, `statue_plinths`, `statue_spring`, `statue_summer`,
`statue_autumn`, `statue_winter`.

No joints: girder bridges have no moving parts.

## Triangle budget

Girders ≈ 50 sweeps × ~250 tris ≈ 12 k; railings ≈ 9 k; statues ≈ 3 k; the rest ≈ 3 k.
