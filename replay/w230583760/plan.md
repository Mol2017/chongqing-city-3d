# Hyatt Regency Liberation Square / Metropolitan Chongqing (w230583760) — plan

Sourced: 137 m (136.65 m), 37 numbered floors with guest rooms on 17-37, an 8-storey / 33 m podium belonging to
Metropolitan Plaza, slab plan 55.2 x 32 m. The look of the facade is not sourced.

## Massing (L1)
Spec zone `main` (parallelogram, 0-137 m, 37 storeys of 3.68 m) is kept as the envelope.

| zone | storeys | z | plan |
|---|---|---|---|
| `podium` | 1-8 | 0-30 m | mapped outline (the part of the Metropolitan Plaza podium under the hotel) |
| `tower` | 9-34 | 30-126 m | mapped outline pulled in 2.5 m on every side: guest-room slab |
| `sky` | 35-36 | 126-133 m | pulled in 5 m: glazed club / restaurant floors |
| `crown` | 37 | 133-137 m | roof plant box, hotel sign |

## Facade (L3)
- Tower: light stone wall, punched room windows on a 4.0 m bay (one room per bay), a full-height vertical glass strip
  at both ends of each long face, floor-line string courses every storey on the long faces.
- Podium: darker stone, three-storey shopfront bays, ribbon windows above.
- Sky floors: continuous glazing.

## Elements (L4)
- `porte_cochere`: hotel drop-off canopy on four columns over the entrance, double swing doors.
- `roof_plant` box and a fixed `roof_sign` board on posts at the roof edge.
- `cornice_*` bands at the podium top, tower top and sky top.

## Palette
stone #d2ccbf, windows #3b5a5e, corner glass #4a7376, podium stone #9a9186, shop glass #26393d, sky glass #4f7f86,
trim #e6e1d6, plant #94989a, sign board #e8e6df (neutral; real sign colour not sourced).

## Parts
podium_wall, podium_glass, podium_bands, tower_wall, tower_windows, corner_glass, tower_courses, sky_wall, sky_lounge_glass,
cornice_podium, cornice_tower, cornice_sky, roof_plant, roof_sign_posts, roof_sign, porte_cochere, porte_cochere_columns,
door_frame, door_left, door_right.

## Joints
`door_left_hinge`, `door_right_hinge`: revolute about the vertical jamb.

## Critique log
Round 1: massing reads as a hotel slab on a podium with a glazed top and plant box, clearly different from the glass
office towers. Defects: string courses 0.25 m high broke into dashes; the sign board was an invented red. Fixed: courses
0.4 m high and 0.18 m proud; sign board made neutral off-white. A rotating sign joint in the first plan was dropped
before coding because nothing says the real sign turns.
