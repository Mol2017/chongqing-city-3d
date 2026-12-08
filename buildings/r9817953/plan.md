# 重庆科技馆 A区 Chongqing Science and Technology Museum, Area A (r9817953)

## Massing (L1)
- Spec zone `main` revised 16.9 m -> 57 m (highest point of Area A), 4 levels.
- The outline is a fan (ring sector). It is parametrised as a ribbon: s along the arc
  (SW end = 0, NE end = 1), t across it (inner arc = 0, outer arc = 1).
- "Water": glass hall on the outer part of the ribbon (t 0.42..1, s 0.05..0.87), outer wall
  leaning outward, roof rising 24 m -> 34 m. Zone `hall` 0-24 m, 4 levels.
- "Mountain": stone on the inner part and both ends, built as 3 m strata. Up to 24 m the
  strata fill the whole stone region; above, they shrink inside a kite-shaped contour that
  follows the arc (`ribbon_kite`): a ridge climbing from the SW shoulder to a 57 m peak near
  the NE end.

## Facade (L3)
- Glass hall: leaning curtain wall, mullions every ~3.2 m, transoms every 6 m, roof ribs.
- Stone: strata in four stone tones, alternate layers set back 0.25 m (错叠); vertical slot
  windows on the exterior stone walls.

## Elements (L4)
- `shape_skin`: mesh through a row of 3D sections (the curved, leaning glass hall).
- `add_strata_mass`: layered stone mass with an optional faceted peak.
- `add_leaning_curtain_wall`: mullions + transoms on a ruled leaning wall.
- `add_portal`: stone portal frame, glass, canopy and a pair of hinged doors.

## Palette
- stone #c2b59b, #a89c86, #d1c6ae, #8f8676; glass #4b8aa3; mullions #dfe6e8
- slot windows #2f3b44; portal stone #b8ac95; doors #35607a; canopy #d7dcdc

## Parts
stone_strata_0..3, stone_slots, hall_glass, hall_mullions, hall_roof_ribs,
portal_frame, portal_glass, portal_canopy, door_main_l, door_main_r

## Joints
door_main_l_hinge, door_main_r_hinge (revolute, 0..1.4 rad)
