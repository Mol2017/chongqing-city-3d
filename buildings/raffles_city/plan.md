# Raffles City Chongqing: plan

## L1 massing

Spec revisions (done with `cityagent.spec set`, sources in the spec):
T1 and T6 228 m / 52 storeys, T2 57, T3S 48, T4S 51, T5 58, T3N 79, T4N 74 storeys (CTBUH).
Podium lowest terrace 26 m / 5 storeys (estimate, after ground_z was corrected to 188.22).

What the polygons say:
- Six 250 m class towers are 54-58 x 31 m slabs. T3N and T4N are 39 m squares aligned with T3S / T4S.
- Sail bearings fan from 8 degrees (T1, T2) through 17 (T3) and 26 (T4) to 35 (T5, T6).
- The Crystal polygon is a 31 m wide, 284 m long arc. It covers T2, T3S, T4S, T5 from 13 m south
  to 18 m north of each tower centre. T1 and T6 are 48-52 m clear of it.

Tower form (one function, `add_sail_tower`, called per zone), after the visual review:
- local frame from the footprint: u = footprint axis nearest bearing 15, v across.
- loft of 41 sections. North face: convex in plan (4 m bulge) and a strong arc in elevation,
  fullest at one third of the height, sweeping back so the roof is 43 % of the footprint depth
  (45-48 % of the widest section). South face: vertical low down, leaning forward 3 to 14 m at the
  roof. Width tapers to 80 % (74 % on the tall pair).
- Crystal towers: flat roof at 250 m whose south edge sits under the Crystal's south edge.
- T1, T6: roof cut on a slope, 222 m at the north edge and 15 m lower at the south; screen tip 228 m.
- T3N, T4N: sloped cut from 347 m, 22 m lower at the south; screen tip 354.5 m.

Podium (`add_podium_terraces`): rounded corners (6 m), terraces stepping up toward the south-west:
26 m (whole footprint), 40 m (inset 10 m, west of the T4S/T5 line, south of the tall towers),
54 m (inset 20 m, the south-west lobe). Terrain is not modelled.

Crystal (`add_sky_tube`): centre line fitted to the mapped polygon (quadratic), egg section
31 m wide, 250 to 276.5 m: pale metal hull below the deck line at 259.5 m, glass gridshell above.
East end is a rounded nose 23 m past T5; the west end is a full steel arch with a cantilevered glass floor, splayed windscreen and garden.
The 50 m pool is in the enclosed club beyond the trees (CTBUH 2020, figures 7–9). Two small enclosed
links (6 m wide) run from the north side to T3N and T4N at deck level.

## L3 facade

| zone | system |
|---|---|
| tower east / west / south | pale silvery glass shell, fine pale band at every floor line |
| tower north | sail screen 1.5 m in front of the glass, wrapping 4.5 m round both corners: light veil, one white fin per floor, slim ribs, rising past the roof into a tip |
| Crystal | light glass canopy with a diagrid of white ribs, end arches |
| podium | pale stone, solid: a fine joint line per floor, parapet band, shopfront glazing only on the first storey of each terrace, four large glazed atrium fronts |

The daytime Crystal has an outer glazed skin over the diagrid. Folded aluminium returns follow
the curved centreline and taper with the shell. Their approximate spacing and depth are based
on the design architect's exterior photographs. [Safdie Architects project gallery](https://www.safdiearchitects.com/projects/raffles-city-chongqing)

## L4 elements

roof garden on each terrace (lawn, trees), skylight vaults, glass atrium prow at the north
between T3N and T4N, sloped tower roofs, cradles under the Crystal, glazed atrium fronts
(east, north, west, south), east entrance with steps, canopy and four door leaves.

Night outline (semantic "sign", warm white): the two edges and the head of every sail screen
(`sail_light_<t>`), and the Crystal's rim at the deck line (`crystal_rim_light`).

## Palette

tower glass #9eb2c0, north glass #8fa5b2, floor band #c6d1d8, sail veil #ecefee, fins #fdfdfa,
edge light #fff0cc, Crystal glass #b3d6dc, Crystal hull #dadddc, ribs #f6f7f3, podium stone #e1dbce,
joints #c9c2b2, parapet #ece8dd, shopfront glass #7d9aa6, atrium glass #9cc3cf, lawn #7d9a63,
tree #557c49, deck #c4bcaa, pool #4aa3b8, door #3a525c.

## Parts

podium_wall, podium_terrace_N_wall, *_joints, *_parapet, *_shopfront, roof_garden_N, garden_trees_N,
skylights, atrium_glass, atrium_ribs, atrium_<side>_glass / _frame; per tower: tower_glass_<t>,
tower_north_glass_<t>, tower_spandrels_<t>, sail_screen_<t>, sail_fins_<t>, sail_light_<t>,
tower_roof_<t>; crystal_hull, crystal_glass, crystal_ribs, crystal_rim_light, crystal_deck,
crystal_pool, crystal_clear_canopy, crystal_viewing_windscreen, crystal_viewing_deck, sky_link_3n, sky_link_4n,
entrance_stair, entrance_canopy, door_main_1..4.

## Joints

door_main_1..4_hinge: revolute about the vertical hinge edge of each leaf, 0 to 1.45 rad outward.
