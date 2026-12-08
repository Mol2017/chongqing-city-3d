# 江北福音堂 Gospel Church of Jiangbeicheng (w585362964)

Known: Gothic-style church rebuilt 2006-2009, 1,430 m2 on two floors. Not found: height,
tower, materials. Built as a plausible small Gothic-revival church on the mapped fan-shaped
outline; confidence low.

## Massing (L1)
- `main` revised 85.1 m -> 13 m (eaves), 2 levels: low ground floor + tall sanctuary.
- `tower`: 5.6 m square bell tower at the narrow south tip, 0-22 m.
- `spire`: octagonal spire 22 -> 33.2 m, cross to 35 m.
- Roof: two slate planes from the side eaves (13 m) to a ridge that climbs from the tower
  (16 m) to the peak of the north gable (22 m).

## Facade (L3)
- Side walls: five bays between stepped buttresses; in each bay a tall pointed (lancet)
  window on the sanctuary floor and a small square window below.
- North gable: three stepped lancets and a rose window in the gable.
- Tower: pointed portal with double doors (south), lancet above, louvred belfry lancets on
  all four faces, string courses, four corner pinnacles.

## Elements (L4)
- `shape_wall_poly`, `shape_lancet`, `shape_rose`: flat elements in a wall-local frame.
- `add_lancet_bays`: lancet windows + lower windows + buttresses on a wall.
- `shape_ridge_roof`: roof from any eave outline to a (sloping) ridge line.
- `add_bell_tower`: shaft, string courses, belfry lancets, pinnacles, spire and cross.
- `add_pointed_portal`: pointed doorway with hinged double doors.

## Palette
wall #d6cfbf, trim #b9b1a0, glass #2c3e50, roof slate #4d5560, louvre #3a3f45,
door #5a3d28, cross #c9a227

## Parts
nave_wall, nave_plinth, nave_eaves, nave_roof, nave_lancets, nave_lancet_trim, nave_low_windows,
nave_buttresses, gable_wall, gable_lancets, gable_lancet_trim, rose_window, rose_tracery,
tower_shaft, tower_courses, tower_belfry, tower_belfry_trim, tower_pinnacles, tower_spire,
spire_cross, portal_trim, portal_recess, door_main_l, door_main_r

## Joints
door_main_l_hinge, door_main_r_hinge (revolute)
