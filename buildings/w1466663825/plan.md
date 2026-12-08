# 弹子石钟楼（长嘉汇）— plan

Square clock tower, mapped 10.9 × 10.4 m, 9 storeys by tag (eave 30.9 m, unchanged), pyramidal roof by tag.
Facade details are generic for an open-port-style brick clock tower (confidence low).

## Massing (L1)
| zone | source | polygon | base–top | storeys |
|---|---|---|---|---|
| main | map tag, untouched | square, turned 42° | 0–30.9 | 9 |
In code the shaft is drawn in three stages inside that zone: stone base 0–7.8 (2 storeys), brick shaft
7.8–20.9 (4 storeys, inset 0.35 m), belfry + clock stage 20.9–30.9 (3 storeys, inset 0.35 m, cornices
below and above). Pyramid roof 30.9–37.5, finial to 39.5.

## Facade (L3)
- Base: rusticated stone courses, arched door on the south-east face, arched blind panels on the others.
- Shaft: grey brick, red-brick corner quoins and string courses per storey, one slit window per face per storey.
- Belfry: one tall louvred arched opening per face (storeys 7); clock stage above (storeys 8–9).

## Elements (L4)
- `add_clock_faces`: dial, rim, 12 hour marks and two hands per face; minute hands on continuous joints
- `shape_arched_panel`: flat arched panel for openings and the door
- `add_corner_quoins`, cornices (`shape_cornice_ring`), `shape_pyramid_roof` with a small flare, finial with ball and vane rod

## Palette
grey brick #9aa09d, red brick #a5563f, stone #cdc4ae, louvre #3b3f42, dial #f1ecdb, rim #2c2f33,
hands #1e2023, roof slate #4a545b, finial #c9a43a, door #5b3d28

## Parts
tower_base, tower_base_courses, tower_shaft, tower_quoins, tower_strings, shaft_windows, belfry_openings,
belfry_stage, cornice_low, cornice_top, clock_dial, clock_rim, clock_marks, clock_hand_hour_<i>, clock_hand_minute_<i>,
roof_pyramid, roof_finial, door_main, door_arch

## Joints
door_main_hinge (revolute), clock_minute_0..3 (continuous, axis = face normal)
