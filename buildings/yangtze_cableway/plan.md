# Yangtze River Cableway (长江索道) — plan

Structure, not a building: built along `site.path` (arc length `s`, 0 = Xinhua Road end in Yuzhong, 1174 m =
Shangxin Street end on the south bank), z = 0 is the river surface. The `deck` zone of the spec is a
placeholder and is not used for geometry.

## Levels
`z_line` in the spec runs between the ground heights of the two ends. The real ropes enter the upper storeys of
the two station buildings, so the rope ends are raised (research note in facts.json):

| end | station ground (this frame) | platform | track ropes |
|---|---|---|---|
| Xinhua Road (s = 0) | 112.8 m | +12.54 m = 125.3 m | 131.5 m |
| Shangxin Street (s = L) | 55.2 m | +23.25 m = 78.5 m | 84.7 m |

Vertical interval 46.9 m (source: 47 m). The platform heights are the L4 / L7 floor levels of the two station
buildings (`w584370214`, `w584370215`), which are modelled separately with an open cable hall at these levels.
The plan position of the line (the path) is unchanged.

## Elements
- `Catenary` + `shape_rope`: every rope is level inside the stations and a true catenary between the two
  saddle frames (s = 14 and s = L - 10.5), mid-span sag 27 m. Two tracks at u = +-3.6 m, each with two track
  ropes 0.8 m apart and one haul rope 0.55 m below: 4 track ropes + 2 haul ropes. Tubes with 5 sections,
  sampled every ~20 m, radius 0.07 m (enlarged from ~0.03 m so they render).
- `shape_trestle_frame`: support frame at each end, standing on the station ground: four legs, X-braced below
  the station floor, tie beams 2 m below the platform (under the cabin pits of the station floor) and ring
  beams above the ropes; open above the platform so the cabins pass through. Saddle shoes hang from the two cross
  beams over each track; a horizontal return sheave per track sits at the back.
- `shape_cabin`: carriage riding the two track ropes (tilted to the rope slope), A-frame hanger, cabin body
  5.6 x 2.9 x 2.7 m with a window band; floor 6.2 m below the ropes.

## What belongs to the station buildings
Platform floors, cabin pits, walls and roofs of the two stations are in `w584370214` / `w584370215`. Here the
frames stand alone, so on their own they read as braced trestles; in the city they sit inside the halls.
Nothing in this model reaches z = 0 (the river): the frames stand on the station ground (z_terrain).

## Parts
track_ropes (root), haul_ropes, frame_xinhua, frame_shangxin, saddles, sheaves,
cabin_a (+ cabin_a_glass, cabin_a_hanger), cabin_b (+ cabin_b_glass, cabin_b_hanger).

## Joints
`cabin_a_run`, `cabin_b_run`: prismatic. Axis = unit tangent of the rope at the cabin, limits = rope arc length
back to the Xinhua dock (negative) and on to the Shangxin dock (positive). Jig-back: cabin A is 30 % of the way
down on the +u track, cabin B 70 % on the -u track. A prismatic joint is a straight line, so away from its
modelled position the cabin leaves the sagging rope; the limits still give the right travel.

## Palette
- ropes `#3f4247`, frames concrete `#c6c2b6`, saddles / sheaves / hangers steel `#8a8f94`
- cabin body red `#c23b30`, glass `#2f3e4d`
