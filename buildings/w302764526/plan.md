# 重庆市人民大礼堂 — plan

Local frame: x = depth axis (front/west → back/east, -13° from map east), y = lateral. All symmetric
composition is laid out in this frame and rotated into the map frame; nothing mapped is moved.

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| part1 | map (revised height) | circle r 24.7 m | 0–33 | 5 (四楼一底) |
| part2 | map (revised height) | circle r 17.1 m, same centre | 33–48 | 2 |
| fill1 | map (revised height) | wings + square block round the hall | 0–14 | 3 |
| drum_low / drum_mid / drum_top | code, 36-gons on the mapped circles (r 24.7 / 21 / 17.1) | | 16.2–31.5 / 33–40.2 / 40–48.2 | facade carriers |
| wing_s, wing_n | code, the two arms of fill1 | 14.2 m deep, 62 m and 55 m long | 0–14 | 3 |
| central | code, the square of fill1 round the hall | 75 × 59 m | 0–14 | 3 |

Roof tiers of the hall (Temple-of-Heaven scheme): eave r 27.4 @31.5 → r 21.3 @36.3; eave r 23.4 @40.2 →
r 17.3 @44.6; eave r 19.4 @48.2 → apex @59.1; gold finial (r 2.3 m, 6.2 m) to 65.0.

## Facade (L3)
- Hall drums: cream wall, one dark lattice window per 10° facet, red column on every vertex (36 per
  ring), blue-green painted beam band with gold line under each eave.
- Wings: stone ground storey, two gallery storeys with red columns at 4 m bays on both long sides,
  white balustrade bands at each gallery floor, dark windows behind, beam band under the eave.
- Central block: stone base to platform level (5 m), cream wall with red pilaster-columns, green
  skirt roof round the parapet, flat terrace at 16.2 m with white balustrade.

## Elements (L4)
- `shape_ribbed_cone_roof` ×3 (green glazed conical tiers with tile ribs), `shape_finial` (gold 宝顶)
- `add_ring_colonnade` ×3, ring balustrade on the terrace
- `add_gate_pavilion`: front gate tower, two colonnaded storeys, double-eave curved hip roof
- `add_pavilion_tower` ×4: inner and end towers of each wing, double-eave pyramidal roof + gold finial
- `shape_curved_hip_roof` on both wings
- `add_grand_stairs`: three flights + landings in the court between the wings, stepped cheek terraces,
  white balustrades (`shape_balustrade`)
- doors: `door_main_left/right`, revolute hinges

## Palette
tile green #35936b, ridge green #226a4b, beam band #2b6486, gold #d6ae3a, column red #b12a20,
wall cream #e5dabf, stone #c8c2b0, balustrade #efece2, window #3a2f2d, door #8c1f18

## Parts
platform_base, stairs_main, balustrade_*, mass_central, central_*, wing_{s,n}_{wall,base,windows,columns,rails,band,roof},
tower_{s,n}_{inner,end}_*, gate_*, hall_drum_{low,mid,top}, hall_windows_*, hall_columns_*, hall_band_*,
hall_roof_tier{1,2,3}, hall_finial, door_main_left, door_main_right

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, vertical axis, 0–1.4 rad)
