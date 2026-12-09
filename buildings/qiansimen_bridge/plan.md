# Qiansimen Jialing River Bridge (千厮门嘉陵江大桥) — plan

Structure, not a building: built along `site.path` (arc length `s`, 0 = Yuzhong end, 875 m = Jiangbei end),
z = 0 is the river surface. The `deck` zone of the spec is a placeholder and is not used for geometry.

## Layout along the path (s in metres)
| s | element |
|---|---|
| 0 | Yuzhong abutment (road meets the ground, metro runs into the cliff) |
| 0 – 720 | main bridge: double-deck steel truss, 13 m deep, 15 m between truss planes |
| 80 | side pier (also anchors the last back stay) |
| 320 | shuttle pylon standing on the river bed (z_terrain = -6) |
| 632, 720 | side pier and transition pier on the Jiangbei bank |
| 720 – 875 | approach viaduct: concrete box girder for the road, piers at 760 / 800 / 840 |
| 720 – 805 | lower metro viaduct until it meets the ground, tunnel portal at 805 |

Spans 80 + 240 | 312 + 88 = 720 m. The deck follows `z_line` (66.8 m -> 74.2 m), unchanged.

## Elements (L4)
- `shape_shuttle_pylon`: parametric spindle. Outline half-width: 9 m at the base, swelling (sine ease) to 17.5 m at
  deck level, pinching (smoothstep) to a 10 m neck 46 m above the deck, then a straight needle to 7 m at the top
  (deck + 100 m). Eye: 26.4 m wide at deck level, flat sill 14.6 m below the road (the truss sits on it), pointed
  arch closing 34 m above the road. Depth along the bridge 12 m at the base to 5.5 m at the top. Three lofts (solid body, two legs, shaft) with chamfered sections, no boolean.
- `shape_stay_fan`: `count` cables per side, tower anchors from deck + 48 m at 5.5 m spacing, deck anchors on the
  centreline from 112 m at 16 m spacing (9 + 9 cables). Tubes with 5 sections, radius 0.25 m (about 2x real, so
  they survive rendering).
- `shape_warren_truss`: two truss planes, chords swept along the path, diagonals as square bars, 16 m panels.
- `shape_sweep`: generic cross-section sweep along the centreline (decks, chords, railings, box girders).
- `shape_twin_pier`, `shape_pile_cap`, lamp posts, metro train (6 cars).

## Parts
deck_road (root), road_surface, sidewalks, median, railings, truss, deck_rail, rail_tracks, tower, tower_cap,
tower_bearings, cables, cable_anchors, pier_side_s, pier_side_n, pier_transition, approach_deck, approach_piers,
rail_viaduct, rail_portal, abutments, lamps, metro_train (+ metro_train_windows).

## Joint
`metro_run`: prismatic, the Line 6 train slides along the lower deck (axis = unit tangent of the deck line,
limits in metres so the train stays on the truss).

## Palette
- pylon / piers concrete `#cdc8bb`, pile cap `#b3afa4`
- truss and steel deck orange-red `#b5553a`
- asphalt `#4b4e53`, sidewalk `#a6a59f`, railing `#d6d3c8`
- cables `#ebe6d6`
- train body `#dfe1e3`, windows `#39475a`, track bed `#6f6c66`

### Yuzhong landing at Cangbai Road

The approach flares on the east for the merging slip lane. Its sidewalk follows the outside of that flare. On the Hongyadong side the 2024 steel stair enters the west sidewalk beside station 1.65 m. Its 2.92 m tread and the opening in the guard share the same transverse alignment. The abutment carries the upper deck on jambs either side of the two metro tracks.

The earlier longitudinal profile joined two DEM samples and placed the road well below the balcony seen in the opening photographs. The revised southern profile fits the pedestrian stair and tunnel clearance and blends into the original by station 480 m. Road vehicles, the lower tracks and moving Line 6 trains all use this shared profile. The local heights are a photographic reconstruction. [2023 balcony photographs](https://www.cqnews.net/1/detail/1156348754877140992/web/content_1156348754877140992.html) · [2024 stair photograph and dimensions](https://www.cqyz.gov.cn/bm_229/qzfcsjw/zwxx_97154/dt/202407/t20240724_13397637.html)
