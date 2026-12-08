# 仿古宫殿式两江游船 (palace-style night-cruise boat) — plan

A ship, not a building. Everything is modelled in the **ship frame**: `x` towards the bow,
`y` to port, `z` up, origin at the ship's centre, `z = 0` the river surface. The last step of
every part is one rotation by `site.heading_deg`, so the same program serves sister ships at
any heading. All sizes come from `site.length_m` (L = 68) and `site.beam_m` (B = 16) and from the
storeys of zone `hull` (deck levels 3.6 / 7.2 / 10.8 / 14.4).

Type model (金碧皇宫 / 朝天宫 kind), not a survey of one vessel.

## Massing (L1) — stern → bow, fractions of L

| what | x range (m) | half width | z |
|---|---|---|---|
| hull | −34 … +34, bow taper over the forward 17 m, stern narrowed to 84 % | 8.0 | −1.8 … 1.0 (+1.5 sheer at the stem, +0.3 at the stern) |
| tier 1 (main-deck hall, L1) | −29.2 … +20.4 | 6.4 | 1.0 … 3.6 |
| tier 2 (L2) | −26.5 … +16 | 5.2 | 3.6 … 7.2 |
| tier 3 (L3, wheelhouse at its front) | −22.1 … +10.2 | 4.2 | 7.2 … 10.8 |
| top deck (L4): three pavilions | aft kiosk −17.5, main hall −6.2, fore kiosk +5.2 | 3.0 / 2.2 | 10.8 … 14.4 eaves, ridge 17.5, top 18.3 |

Hull: flat-bottomed river hull, raked stem (3.4 m), raked transom (1.6 m), draught 1.8 m,
bilge level, waterline, red boot-top stripe, ivory topsides, bulwark round the bow.

## Facade (L3) per tier

Red wall, a ring of red columns 0.6 m outside it at 3 m bays tied by a teal painted architrave
(额枋), one window per bay (`window`), a yellow-tile skirt eave (腰檐) round the wall head with
corners turned up, the tier's roof used as a gallery deck with an open gilt railing. Tier 3's bow face is the wheelhouse window band.

## Elements (L4)

- `shape_hull` — hull skin from stations (bottom / stripe / topsides / deck) + deck edge line.
- `shape_eave_roof` — concave Chinese roof between an eave rectangle and an inner rectangle,
  corners lifted: used as skirt eave, hip roof (庑殿) and pyramidal roof (攒尖).
- `add_palace_tier` — one storey of hall: wall, columns, windows, skirt eave, balustrade, lights.
- `add_pavilion` — column ring, body, single or double eave, ridge, finial.
- `shape_figurehead` — dragon (port) and phoenix (starboard) prow figures.
- `shape_strip` — thin bar along a polyline for every light line.
- `shape_railing` — posts, mid rail and a separate (lit) top rail along any deck edge.
- `shape_lantern`, `shape_name_board`.

## Night lighting (semantic `sign`, always lit)

| part | colour |
|---|---|
| `eave_lights` eave outlines of all tiers and pavilions, hip and main ridges | gold #ffd24a |
| `column_lights` strip on the outside of every column | red-orange #ff5a2a |
| `lanterns` under every eave bay | red #ff3020 |
| `gunwale_lights` along the deck edge of the hull | warm gold #ffc040 |
| `rail_lights` top rails of all gallery and stern railings | amber #ffb040 |
| `name_board` / `name_glyphs` plaques on both sides of the main hall | red #e0281c / gold #ffd24a |

Windows are semantic `window` (lit by the viewer at night).

## Palette

hull ivory #e6e1d4 · boot-top red #b3261e · bottom #4a2f2c · deck teak #8f6f4c · walls #a3271f ·
columns #b82a20 · architrave teal #2f6f78 · tiles #d2a02c · ridge #b8801e · balustrade #e3c77a · window glass #3f4c55 ·
dragon gold #d8aa2e · phoenix #d8642a

## Parts

hull_bottom (root), hull_stripe, hull_topsides, hull_deck, hull_bulwark, gunwale_lights,
tier_walls, tier_windows, tier_columns, tier_frieze, tier_eaves, deck_floors, deck_balustrades, eave_lights, column_lights,
lanterns, rail_lights, pavilion_walls, pavilion_windows, pavilion_columns, pavilion_roofs,
pavilion_ridges, name_board, name_glyphs, bow_dragon, bow_phoenix, stern_flag.

No joints (the scene moves the whole ship).

## Tests

Bow at the +heading end (hull narrower there), draught 1.5–2.5 m, everything inside the plan
envelope, light parts present, triangle count under 30 000.
