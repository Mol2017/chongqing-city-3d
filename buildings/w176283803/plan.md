# 日月光中心广场 (SML Center) — shopping-mall podium — plan

Type exemplar: large mall podium on a sloping site. Towers on top are separate buildings and are not built here.

## Massing (L1/L2)
- `main`: mapped 38-point outline (224 x 128 m), 0 -> 30 m, 6 storeys (4.5 + 5 x 5.1). Not revised (no source for the podium height).
- Solid built from the simplified outline that `zone.edges()` walks, so panels sit on the walls.
- Site rises about 21 m from the east end to the north-west (Jiaochangkou). `GRADE` gives the ground level
  along each wall; `grade_storey` picks the street-level storey per wall (L1 in the east, L2-L3 on the south,
  L4-L5 on the west). Below it the wall is a blank base (buried in the city model).
- Three tower outlines (`TOWERS`, podium frame) are keep-out areas for roof elements.

## Facade (L3)
- Above street level: cladding panels 8 m wide in the rhythm A B A G (main cream panel, accent panel, main, glazed
  panel with mullions and floor lines), joint lines at panel edges and floors; the rounded west corner is all glass.
- Street storey: continuous shopfronts (8 m bay) with coloured fascia signs, canopy ledge above.

## Elements (L4)
- `add_entrance_portal` x4: west (main, Jiaochangkou), south, east, north plaza. Pylons + lintel, glass infill, canopy, sign, hinged doors.
- `add_media_screen` x2: west wall beside the main portal, east wall.
- `add_signboards`: brand light boxes along the top band; `add_letter_sign`: mall name over the main portal.
- `add_carpark_entry`: vehicle entrance on the low south wall with a barrier arm (joint).
- `add_skylight_roof`: roof slab, parapet, ridge skylights over the atrium along the long axis.
- `add_roof_garden`, `add_cooling_plant`, `add_roof_units`: roof garden beds with shrubs, cooling towers, air-handling units.

## Palette
cladding #d9d2c2, accent #a89f92, base stone #5b534c, glass #3e5c66, joints #8c867b, mullion #9aa3a8,
portal frame #3a3c40, canopy #9aa3a8, shop frame #7d8387, shop glass #2c3d44,
signs #c0392b #1f5fa8 #e2b33c #2e8b57 #e8e4d8 #7b3fa0, screen pixels #e04a3a #2a7fd4 #f2c14e #36b37e #f5f1e6,
roof #606466, skylight glass #6f97a6, garden #5d7f4a, shrubs #3f6b3a, cooling towers #b9bdbd

## Parts
mass_main, base_wall, facade_accent, facade_glass, facade_joints, facade_mullions, shopfront_*, sign_shop_*,
shop_ledge, portal_<side>_frame/_glass/_mullions/_canopy/_sign/_door_*, screen_<side>_frame/_px*, sign_brand_*,
sign_name, carpark_entry*, carpark_barrier, roof_slab, roof_parapet, skylight_glass, skylight_frame,
roof_garden, roof_shrubs, cooling_towers, cooling_base, roof_units

## Joints
portal_<side>_door_left_hinge / _right_hinge (revolute) for the four portals, carpark_barrier_hinge (revolute)
