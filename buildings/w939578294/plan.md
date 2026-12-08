# Hongyadong (洪崖洞) — plan

## Site reading (L0)
- Footprint 200 x 69 m strip. The 188 m straight side faces N-NNW: that is the Jialing River face
  (`river_frame` picks the longest wall facing N/NW/NE and builds plan axes u along it, v out of it).
- Terrain rises 49 m under the footprint: z=0 is Jiabin Road at the river foot, the south (Cangbai Road)
  side is buried up to about level 9. Only levels 10-11 show on the uphill side.

## Massing (L1) — revised
- Draft spec said 20 m / 6 storeys (default). Revised to 60 m / 11 storeys (Wikipedia: 11 storeys;
  trip.com: ~75 m of height difference); roof pavilions take the model top to about 75 m.
- The single mapped zone is kept and refined in code with `add_zone` into 7 bays x 4 terraces that step
  back and up from the river face, plus a rear street row facing the upper street:
  T1 river front (levels 1-3/4, stilts on levels 1-2), T2 (to level 5-7), T3 (to level 8-10),
  T4 (to level 10-11), rear row (level 10-11). Setbacks and top levels vary per bay so the elevation is a
  jumble, not a staircase. Every terrace mass runs back to the cliff, so nothing floats.
- Three pavilion towers (2-3 diminishing storeys with skirt roofs) on bays 2, 3, 5 make the skyline.

## Facade system (L3)
- River face of every terrace, every visible storey: `shape_timber_gallery` (floor slab, dark posts at
  ~3.6 m, top beam, railing, bracket plates, red lanterns) in front of a recessed wall carrying
  `shape_lattice_windows` (warm lit panels with dark lattice bars).
- Levels 1-2 of T1: `shape_stilts` (two rows of tall posts, ties, diagonal braces) in front of a recessed
  stone base with lit shopfronts.
- Pent eaves (`shape_wall_eave`) at the floor lines inside a terrace.
- End walls (east, west) and the uphill street face: flat lit window panels, storeys above the buried part only.

## Elements (L4)
- `shape_chinese_roof`: hip-and-gable roof with sagging slopes and upturned corners over each terrace
  (ridge along the river; where a bay is deeper than wide the ridge turns and the gable faces the river).
- `shape_pavilion_roof` skirt roofs + `shape_chinese_roof` cap on the towers (`add_pavilion_tower`).
- Gable-fronted cross roofs on selected terraces (LAYOUT "cross") break the long eaves.
- Sign board on the central bay, main double door at the riverside road (two revolute joints).
- Night mode: lit_windows are semantic "window", lanterns and sign_gold are "sign"; the lattice bars are
  "structure" so they stay dark.
- The buried part of the uphill wall is faced in stone (retaining wall) in case terrain is not drawn.

## Palette (after critique: darker timber so the lit panels glow against it)
- timber #432a1f, rails/frieze #5c3b28, board walls #7a5236, lit windows #eeb652, lattice #4f3222
- tiles #555b60, tile ribs #42474b, ridges #9a9c98, eave boards #432a1f, gables #d8c8a2
- stone base / retaining wall #7d776d, lanterns #c9342a, sign gold #e0b040, doors #6b2a1e

## Parts
mass_T*/rear (wall), base_stone, stilts, gallery_posts, gallery_rails, gallery_slabs, lit_windows, lattice,
roof_tiles, roof_ribs, roof_ridges, roof_eaves, roof_gables, tower_walls, lanterns, sign_board, sign_gold,
door_main_left, door_main_right.

## Joints
door_main_left_hinge, door_main_right_hinge (revolute about z, 0..1.4 rad).

## Budget
120 000 triangles. Roofs are the cost (~40 roofs): coarse sampling (n_up 4), tile ribs at 1.4 m.

## Critique log
1. Round 1: facade one flat yellow sheet, timber unreadable, base weak, eaves all parallel, towers small.
   -> board walls made dark brown, thicker posts/slabs, stilt posts 0.55 m with longer braces, shopfronts
   only on level 1, cross gables added, towers enlarged, end bay tops varied.
2. Round 2: lit panels still dominated each 5.5 m storey. -> railing raised to 1.3 m solid panel, 0.9 m
   lattice frieze under a deeper beam, so each storey reads rail / lit band / frieze between dark posts.
3. Round 3: uphill side was 49 m of blank board wall. -> stone retaining facing below the upper street.
4. Round 4 (az 180 el 3, az 200, az 240): reads as stacked stilted tiers; kept.
5. Round 5: tower skirts were hip roofs hidden inside the next storey; replaced by `shape_skirt_roof`
   (proper ring eave) and re-checked in a tower close-up.
