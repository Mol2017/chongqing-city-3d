# 黄花园嘉陵江大桥 — plan

A structure, not a building. Bridge frame: `s` metres along `site.path` from its first point
(south / Yuzhong end), `t` to the left (west), `z` up (0 = river surface). The `deck` zone of the
spec is a placeholder and is not used for geometry.

## Axis

The spec centreline is the long axis of the outline's bounding rectangle. The mapped outline and
the two carriageway centrelines run ~0.5° off it, so the bridge axis used here is shifted left by
1.2 m at s=0 and 10.7 m at s=1060 (`BridgeAxis(path, skew=(1.2, 10.7))`). Still inside the footprint.

## Layout along s (path length 1060 m)

| s (m) | what |
|---|---|
| 0 – 35.6 | south abutment and a short constant-depth approach span |
| 35.6 | transition pier (start of the continuous rigid frame) |
| 172.8 | main pier 1, in the river |
| 422.8 | main pier 2, in the river |
| 672.8 | main pier 3, north bank foreshore |
| 922.8 | main pier 4, on land (short) |
| 1059.9 | north abutment |

Spans 137.16 + 250 + 250 + 250 + 137.16 m.

## Massing (L1)

Two independent decks, each 15 m wide, centred at t = ±8 m (31 m overall, 1 m gap).
Deck top = `z_line(s)` of the spec (40.9 m → 68.4 m, a steady 2.6 % climb to the north).

## Elements (L4) and functions

- `shape_haunched_girder(...)` — variable-depth single-cell box girder for one span: slab 15 m,
  box 8 m → soffit 7 m, depth 13.7 m at the piers, 4.3 m at mid-span, soffit curve power 1.8.
  End spans: 13.7 m at the pier, 4.3 m over the last 12 m at the abutment end.
- `shape_twin_leg_pier(...)` — double thin-wall pier (two leaves 2.6 m thick, 7.5 m wide,
  10 m centre to centre), one per deck, from the pile cap to the girder soffit.
- `shape_pile_cap(...)` — one stadium-shaped cap per pier line under both decks, with a 1.6 m pedestal under each pair of leaves.
- `shape_deck_with_barriers(...)`, `shape_railing(...)`, `shape_lamp_post(...)` — asphalt, kerbs,
  walkway on the outer side of each deck, railings, lamps every 40 m, lane lines.
- `shape_wall_pier(...)`, abutment blocks.

## Palette

| part | colour |
|---|---|
| girders | `#c4c0b4` |
| piers, caps | `#b3afa4`, `#a09c92` |
| asphalt | `#4a4d52` |
| walkway | `#9a9b98` |
| kerbs | `#cfccc2` |
| railings / lamps | `#d5d3cb` / `#8b9096` |
| lane lines | `#e4e2da` |

## Parts

`girder` (both decks, all spans), `girder_slab`, `approach_girder`, `deck_asphalt`, `sidewalks`, `barriers`,
`railings`, `lane_lines`, `lamps`, `pier_legs`, `pile_caps`, `pier_transition`, `abutments`.

No joints: a rigid-frame girder bridge has no moving parts.

## Triangle budget

Girders 10 spans × ~40 stations × 16 tris ≈ 7 k; railings ≈ 9 k; the rest ≈ 3 k.
