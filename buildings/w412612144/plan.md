# Chongqing Times Square (重庆时代广场) — plan

## Height check
The 195 m map tag could not be verified (no CTBUH / Wikipedia entry found). It is plausible for a 6-level mall
podium plus about 45 tower floors and a crown, so the tag is kept; the storey count (54) is an estimate.

## Massing (L1)
Mapped polygon (6841 m²) = whole block with the mall podium.
| zone | plan | storeys | z |
|---|---|---|---|
| `podium` | mapped block | 6 x 5.0 m | 0 – 30 |
| `tower` | 44 x 30 m rectangle with 3.5 m chamfers, long side parallel to Qingnian Road (north-west edge), 5 m in from it | 45 | 30 – 181 |
| `crown1`, `crown2` | tower plate scaled 0.86 / 0.70 | 2 + 1 | 181 – 191.5 |
| crown fins | open fin screen on crown2 | – | 191.5 – 195 |
Tower position and plate are inferred from the address of the tower lobby (7 Qingnian Road), not mapped.

## Facade (L3)
- podium: light stone body, shopfront glazing between piers at street level, ribbon windows and bands above,
  parapet; on the square (south) face a glazed atrium front, a media screen, raised 重庆时代广场 lettering, canopy and revolving
  door; a second screen on the Minzu Road (south-east) face. Both screens carry original city artwork in the viewer.
- tower: pale spandrel body with a blue-green ribbon window per storey, solid piers every 7.3 m, solid chamfered
  corners.
- crown tiers: same ribbon facade; coping on each step; fin screen on top.

## Elements (L4)
`add_podium_facade`, `add_atrium_front`, `add_media_screen` x2, `add_sign_letters`, `add_entrance_canopy`,
`add_revolving_door`, `add_ribbon_facade`, `add_stepped_crown`, `add_edge_fins`, `add_parapet`, `add_roof_deck`,
podium roof plant.

## Palette
tower wall #d5d3ca, tower glass #4c7f8e, piers #c2c0b6, podium stone #c9c2b3, podium piers #a8a195,
shop glass #35586a, atrium glass #5a8ea6, screen #18222e, sign #c7a23a, metal #cfd4d8, roof #6f7478, plant #3b4046.

## Joints
`door_main_spin`: revolving door rotor at the square entrance.
