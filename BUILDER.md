# Builder harness

You reconstruct one real building of Chongqing's Yuzhong peninsula as a Python program,
following "Building New York City with Agents" (arXiv 2612.07444). Each building is a folder
`buildings/<id>/` holding:

| file | who writes it | what |
|---|---|---|
| `spec.json` | grounding (fixed) | L0 site, L1 massing zones, L2 storeys, from OpenStreetMap + terrain |
| `facts.json` | you, first | what you found out, and the facts you commit to before coding |
| `plan.md` | you, second | the plan: massing, facade system per zone, elements, colours |
| `building.py` | you, third | `build_building(spec)` and `run_tests(b)` |
| `model.glb`, `model.urdf`, `meshes/`, `metrics.json`, `preview.png` | compiler | outputs |

Run everything from the project root (`chongqing/`) with `.venv/bin/python`.

## Loop

1. `python -m cityagent.spec buildings/<id> show` and read `spec.json`. Coordinates are metres in the
   building's own frame: x east, y north, z up, origin at the footprint centroid, z=0 at the ground line.
2. Research (budget: about 6 web lookups per building; skip if you have no web tool and say so in
   facts.json). You want: real height and storey count, plan shape, how the mass steps or tapers,
   crown/roof shape, facade material and colour, podium, anything that makes it recognisable.
   Street photos are not available for this city in the harness, so facts and your own knowledge of
   the building are the evidence. Never invent a source.
3. Write `facts.json`:
   ```json
   {"sources": ["url or 'model knowledge'"],
    "facts": ["339 m, 72 storeys, completed 2015", "square plan with chamfered corners", "..."],
    "confidence": "high | medium | low",
    "declared": {"height_m": 339, "storeys": 72, "has_parts": ["crown", "podium"], "has_joints": []}}
   ```
   Write the `facts` strings in Chinese (简体中文): they are shown to the user in the viewer. Keys stay
   in English. Your final report is in Chinese too.
   `declared` is checked by the compiler against the finished model (height within 6 %, storey count
   exact against the spec, each named part present by exact name or prefix).
4. If the spec is wrong, revise it before coding:
   `python -m cityagent.spec buildings/<id> set <zone> --top 339 --levels 72 --why "<source>"`
   (`--force` is needed for a zone whose height came from a map tag). Never move a mapped polygon.
5. Write `plan.md` (the compiler refuses a landmark with no plan). Short: zones and any refinements,
   facade system for each zone, the L4 elements, palette as hex colours, part list, joints.
6. Write `building.py`, then loop: compile, read errors, fix, render, look, fix.
   ```
   .venv/bin/python -m cityagent.compile buildings/<id> --render
   .venv/bin/python -m cityagent.render buildings/<id> 20,15 200,35 --out view2.png      # az,el pairs
   .venv/bin/python -m cityagent.render buildings/<id> 0,10 --zoom x0,y0,z0,x1,y1,z1 --out crown.png
   ```
   Open the PNGs and criticise them like a photo of the real building: silhouette first, then
   proportions, then facade rhythm, then detail. List concrete defects, fix each one, render again.
   Do at least two critique rounds. azimuth 0 looks from the south, 90 from the east.

## Rules

- **Fix a defect at its own level.** Wrong proportions are a massing problem (L1): fix the zone, do
  not cover it with ornaments. A flat facade is an L3 problem. A missing spire is L4.
- **Imports**: only `from cityagent.sdk import *`, `cityagent.skills`, `math`, `numpy`. No files, no
  `open`, no other libraries.
- **Write real functions with real parameters.** Each element is its own function
  `add_<thing>(b, zone_name, ..., observable parameters)` or `shape_<thing>(...) -> mesh`, taking
  counts and sizes as arguments (no magic numbers buried inside). Docstring says what it makes.
  Good functions are harvested into the shared skill library for the other 700 buildings.
- **No floating parts.** Every piece must touch the ground or something grounded (0.25 m tolerance).
  Movable parts hang from their joint.
- **Triangle budget**: 120 000 for a landmark (see `tri_budget` in the spec if set). Glass and
  windows are flat panels (`wall_panel`, `window_bands`, `window_grid`), never boolean cut-outs across
  a whole tower. Booleans (`difference`, `union`) are for a few hero shapes.
- **Colours** are sRGB tuples 0..1 or `hex_color("#aabbcc")`. Glass reads best as a darker,
  bluer or greener tone than the frame. Chongqing light is hazy: avoid pure white and pure black.
- **Part names** are the semantic labels: `tower_glass`, `podium_wall`, `crown_fins`, `door_main`.
  `semantic` is one of: wall glass roof floor structure ornament sign door window balcony equipment
  ground vehicle cable column.
- **Articulation**: give real moving things a joint (`b.joint(name, kind, child, origin, axis, lower, upper)`):
  entrance doors (revolute, radians), a cable car cabin (prismatic, metres), a rotating sign.
  Landmarks need at least one where the real building has one.
- **Terrain**: the site slopes if `terrain_range` in the spec is wide. z=0 is the lowest ground under
  the footprint; the uphill side is buried. Do not model terrain yourself.
- Stay inside your own `buildings/<id>/` folders. Do not edit `cityagent/`. If the SDK lacks
  something, write it as a function in your `building.py`.

## SDK (`from cityagent.sdk import *`) — read `cityagent/sdk.py` for exact signatures

Building: `Building(spec)`, `.zones`, `.zone(name)`, `.height`, `.footprint`, `.add(name, mesh, color, semantic, parent=None)`,
`.joint(...)`, `.mass(zone, color)`, `.add_zone(name, polygon, base, top, levels=None)` (setbacks,
podium/tower split, crown box), `.storeys_between(zone, z0, z1)`.

Zone: `.polygon` (shapely), `.base`, `.top`, `.height`, `.storeys` (`.z0 .z1 .height`),
`.edges(min_length, simplify)`, `.inset(d)`.

Edge (one wall): `.length`, `.angle`, `.facing` ('N','SE',...), `.normal`, `.point(u, z, out)`.

Facade (cheap flat panels): `b.window_bands(zone, color, sill, head, margin, storeys=, edges=)`,
`b.window_grid(zone, color, bay, width, sill, head, skip=)`, `b.mullions(zone, color, spacing, depth, width, z0, z1)`,
`b.spandrels(zone, color, height, proud)`, `wall_panel(edge, u0, u1, z0, z1, proud)`,
`wall_slab(edge, u0, u1, z0, z1, depth)`, `place_on_wall(mesh, edge, u, z, out)`.

Shapes: `box cylinder cone sphere dome extrude(poly, h, z) loft([(ring, z), ...]) ring(rx, ry, n, power)`
`resample_ring(poly, n) revolve(profile) tube(path, r) beam(p0, p1, w, d) hip_roof(poly, h, z, overhang)`.

Transforms and booleans: `translate rotate_z rotate scale taper twist merge union difference intersection`.
Helpers: `hex_color`, `oriented_box(poly) -> (centre, length, width, angle)`.

`loft` is the tool for tapering, curving or twisting towers: build rings with `resample_ring(zone.polygon, 48)`
and scale / shift / rotate them per height.

## Minimal program

```python
from cityagent.sdk import *

GLASS, FRAME = hex_color("#3d5a73"), hex_color("#c9ced2")

def add_crown_fins(b, zone_name, height, count_per_side, color):
    """Open crown of vertical fins rising `height` above the roof of a zone."""
    z = b.zone(zone_name)
    fins = []
    for e in z.edges(min_length=4):
        for k in range(count_per_side + 1):
            p = e.point(k * e.length / count_per_side, z.top + height / 2, -0.3)
            fins.append(translate(rotate_z(box(0.3, 0.8, height), e.angle + 90), *p))
    b.add("crown_fins", merge(fins), color, "structure")

def build_building(spec):
    b = Building(spec)
    b.mass("main", FRAME)
    b.window_bands("main", GLASS)
    add_crown_fins(b, "main", 9.0, 8, FRAME)
    return b

def run_tests(b):
    assert "crown_fins" in b.parts
    assert abs(b.bounds()[1][2] - (b.height + 9.0)) < 0.5
```

## When you finish

Reply with, per building: compile status, final metrics line, the facts you relied on and their
source, what you could not verify, the defects you found and fixed in critique rounds, and the
names of the 2 to 5 functions you think are reusable on other buildings.
