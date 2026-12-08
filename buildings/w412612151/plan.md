# The Westin Chongqing Liberation Square (Forebase Financial Plaza) — plan

## Massing (L1)
Mapped polygon (6282 m²) = whole plot with podium. Spec revised: roof line 233.5 m, 54 storeys (4.32 m floor
to floor); the helipad carries the model to 245.3 m (CTBUH).
| zone | plan | storeys | z |
|---|---|---|---|
| `podium` | mapped plot | L1–L5 | 0 – 21.8 |
| `tower` | rounded slab 56 x 34 m (superellipse, 56 equal facets of about 2.9 m), long axis parallel to Xinhua Road, 5 m back from the south-east edge | L6–L54 | 21.8 – 233.5 |
| `core_top` | 16 x 11 m core drum | – | 233.5 – 243.0 |
The tower position and plan shape are inferred, not mapped.

## Facade (L3)
- podium: warm grey stone, shopfront glazing between piers at street level, ribbon windows and bands above, parapet.
- tower: faceted curtain wall on all 56 facets (dark spandrel body, vision ribbon per storey), a silver fin on every
  facet joint.
- mechanical belt (dark louvre band + metal trim) at L33 between office and hotel; sky lobby L50–L51 as one tall
  clear band.

## Elements (L4)
`add_faceted_curtain_wall`, `add_louvre_belt`, `add_tall_glass_band`, `add_crown_fins` (open screen 8.5 m above the roof),
`add_helipad` (disc on struts at 245.3 m), `add_podium_facade`, porte-cochère `add_entrance_canopy` on columns,
`add_revolving_door`, podium roof deck.

## Palette
spandrel #2e4860, vision glass #54809f, lobby glass #7fa6bf, fins #cfd4d8, louvre #3b4046, podium stone #aaa69c,
piers #8f8b82, shop glass #38566b, roof #6f7478, helipad deck #5d6266, helipad mark #e8d24a.

## Joints
`door_main_spin`: revolving door rotor under the porte-cochère.
