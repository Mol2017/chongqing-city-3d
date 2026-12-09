# People's Liberation Monument (解放碑) — plan

## Massing (L1 refinement, all with `b.add_zone`)
The mapped polygon (432 m², r ≈ 11.8 m) is the foot of the stepped platform, not the shaft.
| zone | plan | z |
|---|---|---|
| `platform` | mapped footprint, stepped in 8 risers | 0 – 1.6 |
| `pedestal` | octagon, side 2.55 m (6.16 m across flats) | 1.6 – 6.0 |
| `shaft` | octagon 4.6 m across flats | 6.0 – 21.6 |
| `clock_stage` | octagon 4.9 m across flats | 21.6 – 24.0 |
| `lantern` | octagon 2.5 m across flats | 24.0 – 26.3 |
Helmet cap to 27.5 m (declared height); instrument mast above it to about 29.3 m.
Octagon faces are turned 54° so four faces look down Minzu / Minquan / Zourong roads.

## Facade (L3)
- pedestal: bluestone plinth course, eight dark stone tablets, eight bluestone corner columns, cornice.
- shaft: cream render, recessed panel on every face, cream-yellow tile ribs on the eight corners,
  lattice windows per level on the four diagonal faces, seven-character relief 人民解放纪念碑 on the northeast face towards Minzu Road.
- clock stage: four clock faces (cardinal faces), four relief panels in low relief (diagonal faces), string courses.

## Elements (L4)
`add_stepped_base`, `add_planter_ring`, `add_corner_ribs`, `add_inscription_column`, `add_lattice_windows`,
`add_relief_panels`, `add_floodlights`, `add_clock_face` (dial, rim, 12 markers, two hands on joints), `add_balcony_ring` (slab, corbels, posts, rails),
`add_lantern` (core, columns, helmet cap), `add_instrument_mast` (mast, compass arms, wind vane on a joint),
`add_hinged_door`, lamps.

## Palette
render #e9e0c8, corner tile #e2d09c, pedestal stone #b7ae9a, bluestone #7d888b, tablets #4a4640,
gold #c9a227, dial #f3efe2, hands/metal #23262b, lattice glass #39424a, relief ground #cbbd9c with figures #b3a27c,
cap #98a093 (weathered grey-green), planting #4f7f3a, red and yellow flower drifts, clipped evergreens in four planters, door #6b4a2b.

## Joints
`door_main_hinge` (revolute), `clock_minute_<face>` and `clock_hour_<face>` (continuous, about the face normal),
`wind_vane_spin` (continuous, vertical).
