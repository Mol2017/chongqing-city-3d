# Chaotianmen Square (朝天门广场) — plan

## Reading
- A 21 900 m2 ship-prow terrace at the tip of the peninsula; the prow points north (slightly east).
- Mapped zones are kept as they are (heights come from level tags): `part1` central deck 11.1 m,
  `part2` crescent 7.8 m in front of it, `fill2` outer crescent 4.5 m at the tip, `fill1` 4.5 m on the
  city side. z=0 is the river bank at the tip; the city side is buried.
- No building here: the work is terraces, steps, railings and the prow outline.

## Massing (L1)
- Four stone terrace masses straight from the zones. No revision.
- Broad steps wrap the prow, as contour bands (`add_terrace_steps`): part1 -> part2, part2 -> fill2,
  and fill2 -> the river bank (these last ones lie outside the footprint, 9 m wide).

## Facade (L3)
- Terrace walls that are exposed (no higher terrace outside them): arcade openings as dark flat panels
  on the storeys that show (`add_arcades`), stone string course at each floor line.
- Deck: paving slab on every terrace.

## Elements (L4)
- Stone balustrade on every exposed deck edge without steps (`add_rim_railings`), lamp posts along it.
- Zero-kilometre marker: concentric paving rings on the central deck.
- Inscription stele near the prow end of the central deck; mast at the very tip (both schematic).

## Palette
walls #a39a8a, string courses #857d70, arcade openings #44474a, paving #cfc8b8, paving bands #b0a48f,
steps #8f8779, railings #e6e1d6, rings #8c5a3c / #d6cfc0 / #9a7b3c, stele #8e3b2e + gold #d8ad3c, lamp posts #3a3d40,
lamp globes #f2e6b8, mast #c9ced2, flag #c9342a.

## Parts
mass_part1 (root), mass_part2, mass_fill1, mass_fill2, paving, paving_bands, steps_part1, steps_part2, steps_river,
arcades, string_courses, railings, lamp_posts, lamp_globes, plaza_rings (3 parts), stele, stele_gold,
prow_mast, prow_flag.

## Joints
None: nothing on the square moves.

## Critique log
1. Round 1: bow direction was taken from the farthest footprint corner (the city-side corner) -> now from
   the highest terrace to the lowest. Deck, walls, steps and rails were one beige: -> separated tones,
   paving rings and an axial band towards the bow on the central deck.
2. Round 2 (az 200 el 30, az 160 el 8): terraces, wrapping steps and the marker read; kept.
