# Dongshuimen (东水门) — plan

## Reading
- 48 m2 footprint, 7.6 x 6.7 m: the gate block only, no adjoining wall.
- The gate opens to the north (ctrip guide) and the footprint is about 7 m deep north-south, matching
  the quoted 6.6 m thickness: the passage runs through the north and south faces.
- Draft: 7.56 m, 2 storeys (default). Revised to 7.6 m, 1 storey: a solid stone gate with one passage.

## Massing (L1)
- One block on the footprint, wall-walk at 6.6 m, battlements to 7.6 m.
- Arched passage cut through with one boolean (`shape_arch_tunnel`): 3.1 m wide, 4.5 m to the crown.

## Facade (L3)
- Stone coursing: thin dark course lines every 0.45 m on all four faces, interrupted at the arch.

## Elements (L4)
- Voussoir ring round the arch on both faces, name tablet over the outer (north) arch.
- Battlements (merlons on a low parapet) on the north and east faces, plain parapet on the others.
- Paving slab through the passage.

## Palette
stone #8e8474, course lines #6f675a, arch ring #a39986, tablet #b7ae9b, tablet field #5c4a3a, paving #77705f, plinth #6d6a5c, wall-walk #9d9584.

## Parts
gate_stone (root), stone_courses, plinth, walk_paving, arch_ring, name_tablet, name_tablet_field, battlements, parapet, passage_paving.

## Joints
None (no door leaves modelled; not verified whether any survive).

## Critique log
1. Round 1: passage, ring, tablet and merlons read, but the block was one flat tone and sat on the
   ground like a cube. -> darker projecting plinth course, lighter wall-walk paving.
2. Round 2: checked from the north (az 170) and from above; kept. The block still looks stubby because
   the mapped footprint holds only the gate, not the wall it sits in.
