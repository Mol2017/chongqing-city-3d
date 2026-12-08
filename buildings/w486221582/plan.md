# Chongqing Poly Tower / HNA & Poly International Centre (w486221582) — plan

## Massing (L1)
Spec zone `main` (mapped 20-point shield plan, 0-286.8 m, 61 storeys of 4.7 m) is kept.
Refinements in code:
- `shaft`: the mapped plan with its gentle corners smoothed into a curve (corner cutting; the two sharp horns are kept),
  0 m to the low edge of the roof (storey 54 top, about 254 m).
- `crown`: same plan, from the shaft top up to a roof plane that slopes from the low (south) side to 286.8 m at the
  sharp north horn. The peak side is not verified.

## Facade (L3)
- Horizontal curtain wall: one glass ribbon per storey around the whole curved perimeter, light silver spandrel
  1.0 m at each slab, slim mullion fins every 4.5 m of perimeter.
- Three dark louvre bands (mechanical / refuge floors) at storeys 16, 31, 46.
- The ribbons carry on into the crown wedge, clipped under the sloping roofline.
- Base: storeys 1-2 as a stone plinth on the exact mapped outline with tall glass bays.

## Elements (L4)
- `crown_wall` / `crown_glass` / `crown_fins` wedge walls rising as a 5 m screen above `crown_roof`, a recessed sloping deck;
  `crown_coping` metal tube along the slanted roofline.
- `canopy` with tie rods on the east front, double swing doors `door_left`, `door_right` (revolute).

## Palette
glass #5b86a0, spandrel #c3ccd2, fins #dde2e5, louvres #46525d, roof #6b7379, plinth stone #8d9093, door glass #2f4a5e.

## Parts
mass_shaft, tower_glass, tower_louvres, tower_fins, crown_wall, crown_glass, crown_fins, crown_roof, crown_coping,
lobby_wall, lobby_glass, canopy, canopy_rods, door_frame, door_left, door_right.

## Joints
`door_left_hinge`, `door_right_hinge`: revolute about the vertical jamb, 0..1.4 rad.

## Critique log
Round 1: the sloping roof was one flat grey lid (a sliced tube with a cap); glass in the wedge ended in a coarse
staircase under the roofline; spandrels too heavy against the glass. Fixed: roof deck recessed 5 m behind a wall screen,
ribbons now cut along the roofline (sloped top edge per wall segment), spandrel 1.3 -> 1.0 m.
Round 2: the wedge had no vertical fins while the shaft did. Fixed: `crown_fins` continue the shaft fins to the roofline.
Left as is: the shaft is a straight extrusion of the mapped plan; no source for any taper.
