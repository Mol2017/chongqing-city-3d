# Sheraton Chongqing Hotel (喜来登) — plan

Local frame: x along the long south bar of the footprint (5° from east), y towards the river (north).

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| main | map (height revised) | whole footprint | 0–24 | 5 |
| podium | code: main minus the north porch | L-shaped | 0–24 | 5 |
| tower_w / tower_e | code (add_zone) | 29 m square, 4.5 m chamfers, side by side on the south bar, 9.5 m apart | 0–165 | 42 |
| tower_*_tier1 | code | shaft inset 3 m | 144–156 | 3 |
| tower_*_tier2 | code | shaft inset 6 m | 156–165 | 2 |
Above 165 m: octagonal lantern (9 m), concave gold cap (22 m), spire to 218 m.

## Facade (L3)
- Towers: gold reflective glass mass, dark-gold spandrel line at every floor, light-gold mullions
  at 1.5 m plus two wide ribs per face (`add_gold_curtain_wall`), light-gold corner strips on the chamfers.
- Setback tiers: same wall, gold parapet and corner pinnacles (`add_setback_tier`).
- Podium: beige stone, bronze glass bands, stone piers at 6 m, cornice.

## Elements (L4)
- `add_tower_crown`: lantern with fins, cornice, concave octagonal cap, ball and spire
- `add_porte_cochere`: canopy slab on columns over the mapped north porch
- entrance doors (two leaves, revolute), `sign_hotel` band on the porch front

## Palette
glass gold #cfa63a, spandrel #9a7626, mullion #e8cf80, crown gold #e3bb44, stone #cdb994,
stone light #dfd1b3, podium glass #55492c, roof #8f8b80, canopy #b39450, door #6d6648

## Parts
podium_wall, podium_glass, podium_piers, podium_cornice, podium_roof, tower_{w,e}_glass,
tower_{w,e}_spandrels, tower_{w,e}_mullions, tower_{w,e}_corners, tower_{w,e}_tier{1,2}_*,
tower_{w,e}_crown_{lantern,fins,cornice,cap}, tower_{w,e}_spire, canopy_roof, canopy_columns,
door_main_left, door_main_right, sign_hotel

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, 0–1.4 rad)
