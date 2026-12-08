# 重庆农村商业银行大厦 Chongqing Rural Commercial Bank Financial Building (w486221628)

Height, storeys, glass colour and the red roof sign are sourced; the massing is a plausible guess.

## Massing (L1)
- `main` kept: 218 m, 42 levels (map tag = CTBUH). The mapped square is the tower itself, no podium.
- Split along the long axis of the square into two slabs with a 4.5 m slot between them:
  `slab_a` and `slab_b`, both 0-193 m with 42 levels (4.6 m floors).
- Crowns: `crown_a` 193 -> 218 m on the higher slab, `crown_b` 193 -> 206 m on the lower one.
- `slot`: recessed dark glass core between the slabs, set back 2 m, 0 -> 199 m.

## Facade (L3)
- Light blue glass body, ribbon glazing in a deeper blue per storey, white-grey mullions every
  1.5 m, thin spandrel line per floor. Crowns: glass screens with denser mullions and a cap line.

## Elements (L4)
- `split_slabs`: cut a rectangular plate into two slabs and a slot.
- `add_curtain_wall`: body + bands + mullions + spandrels for one prismatic zone.
- `add_crown_screen`: glass crown box with mullions and a coping.
- `add_roof_sign`: sign panel on the crown walls facing given directions.
- `add_canopy_doors`: entrance canopy with a pair of hinged doors.

## Palette
body #b4d3e6, bands #86b6d6, mullions #e3eaee, spandrel #c9d6de, slot glass #2b4a63,
crown glass #a6cae2, sign red #c8242b, canopy #d8dde0, door #2f4f66

## Parts
slab_a_glass, slab_a_bands, slab_a_mullions, slab_a_spandrels (same for slab_b), slot_glass,
crown_a_glass, crown_a_mullions, crown_a_coping (same for crown_b), sign_bank,
canopy_main, door_main_l, door_main_r

## Joints
door_main_l_hinge, door_main_r_hinge (revolute)
