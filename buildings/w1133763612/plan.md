# 俊豪ICFC 1号楼（地图名：平伟国际商业中心 T1） International Commerce Financial Centre T1 (w1133763612)

Height and storeys are confirmed (CTBUH 301.2 m / 65). The look is not: plausible glass tower, low confidence.

## Massing (L1)
- `main` kept: 301.2 m, 65 levels (map tag = CTBUH).
- `podium`: whole footprint, 0-15 m, 3 levels (the small east and west bumps of the outline).
- `tower`: rounded-square shaft 46 m x 47.6 m on the core rectangle of the outline, 0-281 m,
  65 levels; straight to 45 % of its height, then tapering smoothly to 80 % width at the roof.
- Crown 281 -> 301.2 m: the taper continues, top cut on a slope (high side north-east).

## Facade (L3)
- Glass shaft (lofted through one ring per storey), a thin light spandrel line at every floor,
  vertical fins on every ring vertex following the taper, three dark refuge-floor bands.
- Podium: stone-grey walls with tall ribbon glazing.

## Elements (L4)
- `tower_sections`, `shape_ring_band`, `add_loft_spandrels`, `add_loft_fins`: facade for any lofted tower.
- `shape_sloped_crown`: crown lofted between two rings and cut on a slope.
- `add_entrance_canopy` with a revolving door (continuous joint).

## Palette
glass #55789a, spandrel #b9c6d0, fins #dbe2e7, refuge band #2f3d4a, crown glass #6b8fb0,
podium #a7a9a6, podium glass #2f4a5e, canopy #d9dcdd, door #3a5a70

## Parts
podium_wall, podium_glass, tower_glass, tower_spandrels, tower_refuge_bands, tower_fins,
crown_glass, crown_fins, crown_cap, canopy_main, canopy_posts, door_revolving

## Joints
door_revolving_spin (continuous, vertical axis)
