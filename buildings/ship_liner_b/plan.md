# 长江三峡豪华游轮 (Yangtze Three Gorges cruise ship) — plan

A ship. Modelled in the **ship frame** (`x` to the bow, `y` to port, `z` up, origin at the ship's
centre, `z = 0` the river surface) and turned once to `site.heading_deg`. Sizes come from
`site.length_m` (L = 150), `site.beam_m` (B = 22) and the storeys of zone `hull`
(deck floors 3.4 / 6.8 / 10.2 / 13.6 / 17.0, top line 20.4).
Type model (世纪传奇 / 长江黄金 kind), not one vessel.

## Massing (L1), stern → bow

| what | x range (m) | half width | z |
|---|---|---|---|
| hull: long, low, full; bow taper over 24 m, rake 5 m, stern 90 % | −75 … +75 | 11 | −2.5 … 3.4 (+1.4 sheer at the stem) |
| deck 1 = inside the hull (row of hull windows) | −60 … +45 | | 0 … 3.4 |
| decks 2–5 cabin block, aft end stepping forward one terrace per deck | −68 / −66 / −64 / −61.5 … +30 | wall 9.5, balcony edge 10.7 | 3.4 … 17.0 |
| atrium bay, glazed over four decks, both sides | −4.5 … +7.5 | 10.7 | 3.4 … 17.0 |
| forward public block, round nose stepping back per deck, raked | +30 … +60.8 / 58.5 / 56.3 / 54 | 10.7 | 3.4 … 17.0 |
| deck 6 sun deck: wheelhouse +40 … +52, sky lounge −7.5 … +16.5, canopy −36 … −13.5, funnel −46.5 (top 24.1) | 6.6 / 6.8 / 7.7 | 17.0 … 20.4 |
| mast on the wheelhouse | | | to 25.0 |

## Facade (L3)

- Cabin decks: recessed white wall, one glazed balcony door per 3.9 m cabin bay (`window`),
  floor slabs out to the balcony edge, a glass balustrade strip with handrail (`balcony`), a
  white partition fin between neighbouring balconies.
- Public block and sky lounge: lofted white houses with ribbon glazing in bays (`glass`).
- Atrium bay: full-height curtain glass in 2 m bays (`glass`).
- Hull: one row of rectangular windows (`window`) along the parallel midbody.

## Elements (L4)

`shape_hull`, `shape_bulwark`, `add_balcony_deck` (one cabin deck: wall, slab, doors, fins,
balustrade, edge light), `add_lounge_tier` (one level of the round-nosed public block),
`deckhouse_ring` / `shape_deckhouse` / `shape_skin_band`, `add_sun_canopy`, `shape_fin_funnel`,
`add_mast`, `shape_standing_letters`, `shape_railing`, `shape_strip`.

## Night lighting (`sign`)

| part | colour |
|---|---|
| `deck_lights` strip along every balcony slab edge and round the public-block slabs | warm white #ffe6a8 |
| `sun_deck_lights` top-deck rail line; `canopy_lights` canopy, sky-lounge and wheelhouse roof edges | blue #58b8ff |
| `gunwale_lights` along the hull deck edge | warm white |
| `name_glyphs` standing letters on both sides of the sky lounge | red #ff4636 |
| `funnel_logo` disc on both sides of the funnel | gold #ffc83a |
| `mast_lights` | warm white |

## Palette

white #eceeed · hull white #e6e9e8 · cabin glass #34516a · lounge glass #3f6a86 ·
balustrade glass #a9c6d2 · accent blue #1c4f9a · boot stripe #1c3f7a · bottom #5a2a26 ·
deck #9c8463 · sun deck green-grey #7f9a8a

## Parts

hull_bottom (root), hull_stripe, hull_topsides, hull_deck, hull_bulwark, hull_line, hull_windows,
gunwale_lights, cabin_walls, cabin_windows, balcony_slabs, balcony_fins, balcony_glass,
balcony_rails, deck_lights, atrium_frame, atrium_glass, lounge_walls, lounge_glass, lounge_slabs,
deck_railings, sun_deck_floor, sun_deck_lights, wheelhouse, wheelhouse_glass, sky_lounge,
sky_lounge_glass, sun_canopy, canopy_lights, sun_loungers, funnel, funnel_band, funnel_logo, liferafts, mast,
mast_lights, name_glyphs. No joints.

## Tests

Bow at the +heading end (hull narrower and higher there, wheelhouse forward, funnel aft),
draught 1.5–2.5 m, everything inside the envelope, lights present, under 30 000 triangles.
