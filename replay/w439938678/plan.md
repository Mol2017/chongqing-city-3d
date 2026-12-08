# 金渝大厦 Jinyu Building (w439938678) — plan

Evidence: only the map (name, 228 m, 62.8 x 39.6 m rectangle). The 228 m tag is doubtful (the building is missing from
the zh.wikipedia list of Chongqing towers, which goes down to 145 m) but no other figure was found, so the mapped
height is built. Everything about the look is a generic podium-and-tower, not a portrait.

## Massing (L1)
Spec zone `main` (rectangle, 0-228 m, 69 storeys of 3.3 m, unsourced default) is kept as the envelope.

| zone | storeys | z | plan |
|---|---|---|---|
| `podium` | 1-6 | 0-21 m | full mapped rectangle |
| `tower` | 7-58 | 21-193 m | 50 x 33 m, corners chamfered 5 m, centred |
| `tier_1` | 59-64 | 193-212 m | 3 m in on every side |
| `tier_2` | 65-68 | 212-225 m | 6 m in on every side |
| `crown` | 69 | 225-228 m | roof plant box |

## Facade (L3)
- Tower and tiers: beige-grey tile wall with punched windows on a 3.6 m bay grid on the four main faces; each chamfer
  face is a vertical glass strip (one pane per storey); corner piers 0.4 m proud at the ends of the main faces.
- Podium: granite, two-storey shopfront bays, ribbon windows on storeys 3-6.

## Elements (L4)
- `cornice_*`: projecting bands at the podium top and under each setback.
- `roof_plant`: plant box on the top tier.
- `canopy` with tie rods, double swing doors `door_left` / `door_right`.

## Palette
tile #c8c2b4, window glass #3d5562, chamfer glass #486674, piers/cornice #ddd8cc, podium granite #8c8478,
shopfront glass #2c3f49, plant #9a9d9c.

## Parts
podium_wall, podium_glass, podium_bands, tower_wall_*, tower_windows_*, chamfer_glass_*, tower_piers_*, cornice_*,
roof_plant, canopy, canopy_rods, door_frame, door_left, door_right.

## Joints
`door_left_hinge`, `door_right_hinge`: revolute about the vertical jamb.

## Critique log
Round 1: silhouette (podium, chamfered shaft, two setbacks, plant box) reads as intended. A few punched windows
rendered half-covered by the wall (0.06 m proud is too little at this size): raised to 0.1 m. Nothing else changed;
with no evidence about the real building, more detail would be invention.
