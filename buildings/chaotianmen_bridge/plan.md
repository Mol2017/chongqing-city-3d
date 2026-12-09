# 朝天门长江大桥 — plan

A structure, not a building. Everything is laid out in the bridge frame: `s` metres along
`site.path` from its first point (east / Nan'an end), `t` to the left, `z` up (0 = river surface).
The `deck` zone of the spec is a placeholder and is not used for geometry.

## Layout along s (path length 1485 m)

| s (m) | what |
|---|---|
| 0 – 291 | east approach viaduct, double deck, piers every 45 m where the ground is low enough |
| 291 | east side pier (end support of the steel truss) |
| 481 | east main pier, in the water (middle support) |
| 757 | centre of the 552 m main span, arch crown |
| 1033 | west main pier (on the small island the terrain shows there) |
| 1223 | west side pier |
| 1223 – 1485 | west approach viaduct, double deck |

Main bridge = 190 + 552 + 190 m, centred on the narrow part of the mapped outline (s 212…1302).

## Vertical datum

Upper deck top = `z_line(s)` of the spec (78.4 m at the east end, 93.7 m at the west end).
All truss heights are written relative to the upper deck and sheared onto that line (1 % grade).

| level | height relative to upper deck |
|---|---|
| arch crown, upper chord | +89.52 |
| arch crown, lower chord | +75.52 (truss depth 14) |
| upper chord over the main pier | +20.65 (truss depth 73.13) |
| upper deck / upper tie | 0 |
| lower deck / lower tie | −11.83 |
| middle support (bearing) | −52.48 (= 40.65 + 11.83) |

Lower chord: parabola, rise 128 m over 552 m. Upper chord: parabola at the crown, tangent to an
R = 700 m reverse curve that passes over the main pier and lands flat on the deck ~21 m before the
side pier. Side-span lower chord = lower tie, except the "stiffened leg" that drops to the support
over 3 panels.

## Elements (L4) and functions

- `arch_chord_profiles(...)` — the two chord curves from the published dimensions.
- `truss_panel_nodes(...)` — panel points (12 / 14 / 16 m panels).
- `shape_truss_plane(...)` — one N-truss plane: chords, verticals, diagonals; the tie splits the bay where the lower chord dips under it.
- `shape_lateral_bracing(...)`, `shape_sway_frames(...)` — struts and X bracing between the two planes (29 m apart), kept clear of both roadways.
- `shape_hangers(...)` — a pair of hangers per panel point and plane from the lower arch chord to the lower tie.
- `shape_deck_with_barriers(...)` — slab, kerb barriers, railings with posts.
- `shape_box_girder(...)`, `shape_portal_pier(...)`, `add_double_deck_approach(...)` — concrete approaches.
- `shape_main_pier(...)` — pile cap, twin shafts, cross beam, bearings.
- `shape_metro_train(...)` — 6-car train on the lower deck, prismatic joint `metro_run` along the bridge.

## Palette

| part | colour |
|---|---|
| steel truss, ties, bracing | `#c0392b` red |
| hangers | `#e6e2d8` |
| asphalt | `#4a4d52` |
| walkway / lower deck plate | `#8d8f8e` |
| concrete piers, approach girders | `#b9b5aa`, caps `#a39f95` |
| railings, lamp posts | `#d5d3cb`, `#8b9096` |
| track bed / rails | `#6b675f` / `#a9a9a4` |
| train | `#e3e5e6` body, `#f0c419` Loop-line yellow stripe, `#35424f` glass |

## Parts

`arch_chords`, `arch_webs`, `arch_bracing`, `hangers`, `tie_girders`, `deck_upper`, `deck_upper_walk`,
`deck_lower`, `deck_beams`, `barriers`, `railings`, `lamps`, `rail_tracks`, `pier_main`, `pier_side`,
`pier_bearings`, `rail_steel`, `approach_deck_upper`, `approach_deck_lower`, `approach_asphalt`, `approach_walk`, `approach_tracks`,
`approach_railings`, `approach_barriers`, `approach_piers`, `abutments`, `portal_dark`,
`metro_train` (+ `metro_train_glass`, `metro_train_stripe`).

## Joint

`metro_run`: prismatic, child `metro_train`, axis = bridge direction, ±330 m.

## Triangle budget

Truss ≈ 1 400 box members × 12 = 17 k; decks, railings, piers, approaches, train ≈ 15 k. Well under 120 k.
