# 现代两江观光游船 (modern two-river sightseeing boat) — plan

A ship. Modelled in the **ship frame** (`x` to the bow, `y` to port, `z` up, origin at the ship's
centre, `z = 0` the river surface) and turned once to `site.heading_deg`. Sizes come from
`site.length_m` (L = 56), `site.beam_m` (B = 13) and the storeys of zone `hull`
(deck levels 3.2 / 6.4 / 9.6 / 12.8). Type model (朝天门号 / 交运明珠 kind), not one vessel.

## Massing (L1), stern → bow

| what | x range (m) | half width | z |
|---|---|---|---|
| hull, pointed raked bow (taper over 15.7 m, rake 3.9 m), stern 88 % | −28 … +28 | 6.5 | −1.6 … 1.3 (+1.0 sheer at the stem) |
| deck 1 saloon, round nose | −24.6 … +16.8 | 5.85 | 1.3 … 3.2 |
| deck 2 saloon, round raked nose, overhangs deck 1 at the bow, terrace aft | −22.4 … +18.5 | 5.85 | 3.2 … 6.4 |
| deck 3 lounge, round raked nose, open terrace aft | −18.5 … +14 | 5.3 | 6.4 … 9.6 |
| deck 4 open sun deck: wheelhouse forward, canopy on posts, fin funnel aft | wheelhouse +5 … +11.5, canopy −12 … +3.9, fin −17.9 … −12.6 | 3.25 / 4.8 | 9.6 … 12.8 |
| mast on the wheelhouse | +7 | | to 15.5 |

## Facade (L3)

White lofted deckhouses (`shape_deckhouse`), ribbon glazing that follows the curved, raked noses
(`shape_skin_band`, split into 2.4 m bays so the white wall shows as mullions; only the nose
is raked, the side walls and their mullions stay vertical): deck 1 `window`
(low band), decks 2–3 and the wheelhouse `glass` (tall bands). White deck-edge slabs project
0.3 m at every level; open decks get railings, the sun deck a glass balustrade.

## Elements (L4)

`shape_hull`, `shape_bulwark`, `deckhouse_ring` + `shape_deckhouse`, `shape_skin_band`,
`shape_railing`, `add_sun_canopy` (roof slab on posts + edge light), `shape_fin_funnel`
(raked fin with an accent band), `add_mast` (pole, crosstree, radar bar, lights), `shape_tyre_fender` (old-tyre fenders along the
midbody, a Chongqing habit), `shape_standing_letters`, `shape_strip`.

## Night lighting (`sign`)

| part | colour |
|---|---|
| `deck_lights` LED strip round every deck-edge slab | cyan #3fe0ff |
| `canopy_lights` canopy edge + wheelhouse visor | warm white #ffe9b0 |
| `gunwale_lights` along the hull deck edge | cool white #cfe8ff |
| `name_glyphs` standing letters on both canopy edges | red #ff4636 |
| `fin_logo` disc on both sides of the fin | cyan |
| `mast_lights` | warm white |

Windows `window`, saloon glazing `glass` (lit by the viewer at night).

## Palette

white #e9ecea · glass #2a4458 · windows #33505f · accent blue #1f5fa8 · boot stripe #1d4f91 ·
bottom #5a2a26 · deck #a8865c · railings #c9cdcc · balustrade glass #7fa3b5

## Parts

hull_bottom (root), hull_stripe, hull_topsides, hull_deck, hull_bulwark, hull_fenders, gunwale_lights,
house_walls, house_windows, house_glass, deck_slabs, deck_floors, deck_lights, deck_railings,
sun_balustrade, sun_canopy, canopy_lights, sun_benches, wheelhouse, wheelhouse_glass, funnel_fin,
fin_band, fin_logo, lifebuoys, liferafts, mast, mast_lights, name_glyphs. No joints.

## Tests

Bow at the +heading end (hull narrower and higher there, wheelhouse forward, fin aft),
draught 1.5–2.5 m, everything inside the envelope, lights present, under 30 000 triangles.
