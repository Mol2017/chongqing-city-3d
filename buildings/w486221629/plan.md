# 重庆大剧院 Chongqing Grand Theatre (w486221629)

## Massing (L1)
- Spec zone `main` revised 25 m -> 64 m, 7 levels (Wikipedia / official page).
- The mapped outline is a stepped lens: read as 11 parallel strips along x (the long axis).
  Each strip becomes one glass shard: a side profile (x-z polygon) swept across the strip.
- Code zones: `plinth` (footprint, 0-7 m, stone). Shards stand on it, 7 m -> their own roofline.
- Roofline: two fly towers back to back amidships (spine 64 m, next strip 58 m), falling to
  30-38 m at bow and stern; outer strips step down to about 28 m at the long sides.
- The three centre strips end in prows that overhang the entrance stairs at both ends.

## Facade (L3)
- Shard body: jade glass. Light frosted strips every 2.0 m (flat prisms 0.12 m proud) give the
  horizontal layering of the glass skin; darker ribs every 6 m wrap faces and roofs as panel
  seams. Dark shadow joints between neighbouring shards. The long faces lean inward by 0.10
  (tumblehome), the spine shard stands upright.
- Plinth: stone, with a recessed dark slot band and a coping line.
- Foyer walls under both prows: clear dark glass with mullions, 11 m high.

## Elements (L4)
- `shape_shard_profile` / `shape_profile_slab` / `shape_slab_strips` / `shape_slab_ribs`,
  assembled by `add_glass_shards`: faceted glass shell.
- `add_shard_joints`: recessed dark core between shards.
- `add_stair_flight`: entrance stairs cut into the plinth at west and east ends.
- `add_foyer_wall`: glazed wall + frame + a pair of hinged doors.

## Palette
- glass body #7db19b, frosted strips #c3e1d1, ribs #4f8572, joints #2e4a43, foyer glass #2f5a5a
- plinth stone #aaa598, coping #c2beb2, slot #4a4f4c, frame #d5d8d2, door #3b5552

## Parts
plinth, plinth_coping, plinth_slot, stairs_west, stairs_east, shard_glass, shard_strips,
shard_joints, shard_ribs, foyer_glass_west/east, foyer_frame_west/east, door_west_l/r, door_east_l/r

## Joints
door_west_l_hinge, door_west_r_hinge, door_east_l_hinge, door_east_r_hinge (revolute, 0..1.4 rad)
