# 南纪门轨道大桥 — plan

A structure, not a building. Bridge frame: `s` metres along `site.path` from its first point
(south / Nan'an end), `t` to the left (west), `z` up (0 = river surface). The `deck` zone of the
spec is a placeholder and is not used for geometry.

## Layout along s (path length 1209 m)

| s (m) | what |
|---|---|
| 0 | south abutment on the hillside (the 34.5 m end span is cut to 19.5 m by the mapped length) |
| 19.5 | P1 auxiliary pier (short, on the slope) |
| 200 | **P2 low pylon, 160 m**, at the south bank water line |
| 680 | **P3 high pylon, 229 m**, in the river |
| 895.5 | P4 auxiliary pier, in the river |
| 990 | P5 transition pier at the north bank water line (end of the 1005 m main bridge) |
| 1044.9, 1099.7, 1154.6 | north approach piers (4 concrete spans of ~55 m) |
| 1209.4 | north abutment |

Spans 34.5 + 180.5 + **480** + 215.5 + 94.5 m.

## Vertical datum

Rail deck top = `z_line(s)` of the spec (88.5 m → 65.1 m). Pylons stand on pile caps whose top is
1 m above the river: high pylon top z = 230, low pylon top z = 161.

## Pylons (L4, `shape_diamond_pylon`)

Diamond: two legs spread from 9 m (half spacing) at the cap to 17.5 m at the cross beam just under
the girder, then lean inwards and merge into a single anchor column.

| | low P2 | high P3 |
|---|---|---|
| deck top at pylon | 84.6 | 75.3 |
| cross beam top | 79.0 | 69.7 |
| legs merge | 126 | 158 |
| top | 161 | 230 |
| stays per side and plane | 16 | 27 |

## Stays (`shape_stay_fan`)

Two cable planes anchored at the deck edges (t = ±11.0) and on the pylon faces; semi-fan, anchors
on the pylon every 2.2–2.4 m below the top. Main span spacing 10.38 m, first stay 22 m from the
pylon; back-span spacing 10 m (low) and 7.2 m (high). 172 cables, `tube()` with 5 sections.

## Other elements

- `shape_streamlined_girder(...)` — steel-composite box, 23.6 m wide, 3.6 m deep, hexagonal section with wind noses.
- `shape_frame_pier(...)` — two-column auxiliary piers with tie beams; `shape_wall_pier(...)` for the approach.
- `shape_ocs_gantry(...)` — catenary portal frames every 48 m, contact wires over the two main tracks.
- Track beds and rails: main tracks at t = ±5.3 for the whole length, a middle siding at t = 0 for s 53…467.
- `shape_metro_train(...)` — 6-car Line 10 train, prismatic joint `metro_run` along the bridge.

## Palette

| part | colour |
|---|---|
| pylons | `#d2cfc6` |
| caps, piers | `#aeaaa0`, `#bdb9af` |
| girder (painted steel) | `#b9bec2` |
| deck plate / walkway | `#8f9192` |
| track bed / rails | `#6b675f` / `#a9a9a4` |
| stays | `#ecebe6` |
| parapets, gantries | `#d5d3cb`, `#7f858b` |
| train | `#e3e5e6`, stripe `#6a3d9a` (Line 10 purple), glass `#35424f` |

## Parts

`pylon_high`, `pylon_low`, `pylon_anchor_zone`, `pylon_caps`, `stay_cables`, `stay_anchors`, `girder`, `approach_girder`, `deck_plate`,
`track_beds`, `rails`, `parapets`, `ocs_gantries`, `contact_wires`, `piers`, `abutments`,
`metro_train` (+ `metro_train_glass`, `metro_train_stripe`).

## Joint

`metro_run`: prismatic, child `metro_train`, axis = bridge direction, ±420 m.

## Triangle budget

Cables 172 × 20 ≈ 3.5 k; pylons ≈ 0.3 k; girder, tracks, parapets, gantries ≈ 4 k; train ≈ 0.5 k.
