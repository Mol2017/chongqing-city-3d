# Raffles City Chongqing: plan

## L1 massing

Spec revisions (done with `cityagent.spec set`, sources in the spec):
T1 and T6 228 m / 52 storeys, T2 57, T3S 48, T4S 51, T5 58, T3N 79, T4N 74 storeys (CTBUH).
Podium lowest terrace 26 m / 5 storeys (estimate, after ground_z was corrected to 188.22).

What the polygons say:
- Six 250 m class towers are 54-58 x 31 m slabs. T3N and T4N are 39 m squares aligned with T3S / T4S.
- Sail bearings fan from 8 degrees (T1, T2) through 17 (T3) and 26 (T4) to 35 (T5, T6).
- The two mapped rims lie about 31 m apart, with roughly 280 m of arc between the mapped end faces. It covers T2, T3S, T4S, T5 from 13 m south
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

The Crystal follows an arc through T2, T3S, T4S and T5. The two long edges of its mapped footprint
are fitted as concentric arcs. Their mean radius is about 491 m. The public overall dimensions are
300 m along the axis including observation platforms, 32.5 m wide and 26.5 m high. The elevation
stays level while the plan bows towards the rivers. The floor cuts a continuous elliptical section
about two fifths of the way up. Local elevations follow the existing building datum.

The outer arch keeps its full width and depth at both ends. A half-round glass floor projects beyond
each open arch. Recessed partitions separate the terraces from the interior. The section shows a
garden followed by the west clubhouse and its 50 m pool. Two enclosed walkways link the north
towers to this floor. Four tower-head saddles meet the underside while leaving the three spans clear.
The terrace radius, individual folds, exposed bays and saddle profiles are estimates from photographs
and sections. [Safdie Architects photographs and section](https://www.safdiearchitects.com/projects/raffles-city-chongqing)
· [Design team, figures 6–9](https://s3.amazonaws.com/safdie-staging/57819988-e2c3-4c10-91eb-2080d79b915e/Journal2020_IssueIII.pdf#page=16)
· [CapitaLand dimensions](https://www.capitaland.com/en/about-capitaland/newsroom/news-releases/international/2020/jun/CapitaLand-opens-250-metre-high-glass-bottom-Exploration-Deck-at-RCCQ.html)

## L3 facade

| zone | system |
|---|---|
| tower east / west / south | pale silvery glass shell, fine pale band at every floor line |
| tower north | sail screen 1.5 m in front of the glass, wrapping 4.5 m round both corners: light veil, one white fin per floor, slim ribs, rising past the roof into a tip |
| Crystal | transverse elliptical hoops, recessed folds between hoops and triangulated steelwork at the open ends |
| podium | pale stone, solid: a fine joint line per floor, parapet band, shopfront glazing only on the first storey of each terrace, four large glazed atrium fronts |

In each enclosed bay the metal and glass panels meet along an inset valley. The same roof geometry is
visible under both lighting conditions. A narrow access track follows the crown between the glazed
end partitions. [Arup shell detail, figure 14](https://www.arup.com/globalassets/downloads/arup-journal/the-arup-journal-2021-issue-1.pdf#page=6)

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
