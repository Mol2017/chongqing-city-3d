# 重庆金融会展中心 Chongqing Financial Convention and Exhibition Center (w1448227568)

Known: three diamond-like volumes with a faceted metal skin, about 14,300 m2 of floor area.
Unknown: height, storeys, the real facet pattern. Confidence low.

## Massing (L1)
- `main` revised 88.2 m -> 24 m, 4 levels (floor area / footprint; estimate).
- The mapped outline (two lobes with a waist) is cut into three plots at x = -24 and at the
  waist (x = 13.2). Each plot carries one gem: west 21 m, middle 19 m, east 24 m high.
- Each gem: base ring set in (walls lean out to the girdle), girdle = plot outline at 45 % of
  the height, then facets lean in to a flat table on top. A 1.2 m plinth ties the three together.

## Facade (L3)
- Triangular facets between the rings (antiprism bands). Upward triangles are glass, downward
  triangles are metal panels; light metal ribs on every facet edge.

## Elements (L4)
- `shape_gem`: faceted gem volume from any plot polygon (glass facets, metal facets, table, rib lines).
- `add_gems`: several gems as shared parts.
- `add_portal`: entrance portal with canopy and hinged doors (north side of the middle gem).

## Palette
glass #5f9dbd, metal #cfd4d8, ribs #e6e9ea, table #aeb6bd, plinth #9a9d9c,
portal #bfc4c7, portal glass #2c4658, door #35607a, canopy #dfe2e2

## Parts
base_plinth, gem_glass, gem_metal, gem_ribs, gem_table, portal_frame, portal_glass,
portal_canopy, door_main_l, door_main_r

## Joints
door_main_l_hinge, door_main_r_hinge (revolute)
