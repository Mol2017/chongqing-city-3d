# Dongshuimen Yangtze River Bridge (东水门长江大桥) — plan

Structure, not a building: built along `site.path` (arc length `s`, 0 = Nan'an end, 1200 m = Yuzhong end),
z = 0 is the river surface. The `deck` zone of the spec is a placeholder and is not used for geometry.
Sister of the Qiansimen bridge; pylon, stay fan, truss and sweep functions are the same.

## Layout along the path (s in metres)
| s | element |
|---|---|
| 0 – 175 | Nan'an approach: low concrete box-girder viaduct, piers at 45 / 90 / 135 (metro already underground) |
| 175 | end pier of the main bridge (the truss runs into the hillside) |
| 175 – 1033 | main bridge 858 m: double-deck steel truss, 13 m deep, 15 m between truss planes |
| 397.5 | south pylon (real height 172.61 m), in the water |
| 842.5 | north pylon (real height 162.49 m), in the water |
| 1033 | end pier of the main bridge |
| 1033 – 1200 | Yuzhong approach: curved concrete viaduct, piers at 1066 / 1134 |
| 1033 – 1100 | lower metro viaduct, tunnel portal at 1100 |

The curved Yuzhong approach has a low concrete parapet and an open metal handrail along the
footways. The traffic barriers carry alternating blue and pale panels, as seen above the
covered pedestrian escalator in the park photographs. Panel spacing and the locations of the
expansion-joint seals at the modelled supports are estimates. [Yuzhong District photographs](https://www.cqyz.gov.cn/zjyz/lyyz/lswh/tk/202110/t20211012_9797281.html)

Spans 222.5 + 445 + 190.5 = 858 m. The deck follows `z_line` (90.1 m -> 78.3 m), unchanged.

## Pylons
`shape_shuttle_pylon` as on Qiansimen: 18 m wide at the base, 35 m at the deck, 10 m neck 46 m above the deck,
7 m at the top; eye 26.4 m wide with a flat sill 14.6 m below the road and a pointed arch 34 m above it.
Tops are deck + 100 m (186.2 m and 181.8 m). The spec deck line is ~20 m higher above this river level than
the real deck is above low water, so both shuttles are lengthened below the deck by the same 12.6 m: the
south pylon stands 1 m above the water, the north one 6.7 m, each on a pile cap that reaches the river bed.

## Cables
`shape_stay_fan`, twice per pylon: 9 cables per side, pylon anchors from deck + 48 m at 5.5 m spacing, deck
anchors on the centreline from 60 m at 16 m spacing (reach 188 m, leaving a 69 m cable-free gap at mid span).
Tubes with 5 sections, radius 0.25 m (about 2x real).

## Parts
deck_road (root), road_surface, sidewalks, median, railings, truss, deck_rail, rail_tracks,
tower_s / tower_n, tower_cap_*, tower_bearings_*, cables_s / cables_n, cable_anchors_*, pier_end_s, pier_end_n,
approach_s_deck, approach_s_piers, approach_n_deck, approach_n_piers, approach_n_rail_viaduct,
approach_n_rail_portal, abutments, lamps, metro_train (+ metro_train_windows).

## Joint
`metro_run`: prismatic, the Line 6 train slides along the lower deck (axis = unit tangent of the deck line,
limits in metres so the train stays on the truss).

## Palette
- pylon / piers concrete `#cdc8bb`, pile cap `#b3afa4`
- truss and steel deck orange-red `#b5553a`
- asphalt `#4b4e53`, sidewalk `#a6a59f`, railing `#d6d3c8`
- cables `#ebe6d6`
- train body `#dfe1e3`, windows `#39475a`, track bed `#6f6c66`
