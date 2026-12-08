# Mahavira Hall (大雄宝殿), Luohan Temple — plan

## Reading
- Footprint 24.8 x 23.4 m, traced from aerial imagery = the eave outline of the roof. Long side E-W
  (7 degrees off), so the ridge runs E-W. Front assumed south (not verified).
- Draft height 3.4 m (default) is wrong. Revised to 15 m (ridge); with the ridge finial about 16.5 m.
  No measured height exists in my sources: this follows from the plan size (see facts.json).

## Massing (L1/L2)
- `platform`: footprint inset 0.8 m, 0 -> 1.2 m, stone, steps on the south front, balustrade.
- `colonnade`: footprint inset 1.5 m: ring of red columns carrying the lower eave (eave line 6.0 m).
- `hall`: footprint inset 4.0 m, 1.2 -> 9.8 m: the walled core that rises through the lower eave.
- Roof: double-eaved hip-and-gable (chongyan xieshan) — an inference, see facts.json.
  Lower eave = `shape_skirt_roof` on the footprint rectangle, 4 m deep, rising 2 m to the core wall.
  Upper roof = `shape_chinese_roof` 20.6 x 19.2 m at 9.8 m, ridge +4.8 m, corners upturned 1.3 m.

## Facade (L3)
- South front of the core: lattice door screens in five bays (centre bay 1.35x wider) with a jointed
  double door in the centre bay.
- Sides and back: yellow plastered wall on a stone dado.
- Clerestory between the eaves: lattice window strip, bracket band, blue name plaque with gold field.
- Bracket (dougong) band under both eaves: dark band + projecting blocks.

## Elements (L4)
shape_steps, shape_balustrade, shape_colonnade, shape_bracket_band, shape_lattice_doors,
ridge finial (baoding), two lanterns under the front eave.

## Palette
stone #a8a296 / #8d877c, columns and beams #a3271c, doors #7d2419, walls #d0a646, lattice #c9a050,
bracket band #2f5a5c, tiles #4e5357, tile ribs #3b3f43, ridges #a3a6a4, gable #a3271c, plaque #1f3a6b,
gold #d8ad3c, lanterns #c9342a.

## Parts
platform (root), steps, platform_rail, hall_walls, columns, column_bases, tie_beams, bracket_band,
bracket_blocks, door_main_left/right, plaque, plaque_gold, wall_dado, door_screens, door_frames,
lattice_windows, roof_tiles, roof_ribs, roof_ridges, roof_eaves, roof_gables, ridge_finial, lanterns.

## Joints
door_main_left_hinge, door_main_right_hinge (revolute, vertical axis).

## Critique log
1. Round 1: centre door a blank dark slab; columns thin; stair cheeks dipped below ground; upper corners
   curled too hard. -> lattice child panels on the door leaves, column radius 0.33, cheeks lifted, upturn 1.1.
2. Round 2: bracket blocks covered the name plaque. -> plaque brought forward of the bracket band.
