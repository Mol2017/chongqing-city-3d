"""REPLAY of Mahavira Hall (w1309512032) with the evolved skill library.

The local roof kit, colonnade, bracket band, lattice doors, platform, plaque and lanterns of the
strong program are replaced by skills from cityagent.skills; only the composition (zones, sizes,
colours) is kept. Compare with buildings/w1309512032.
"""
from cityagent.sdk import *
from cityagent.skills import (add_stone_platform, add_colonnade, add_bracket_band, add_lattice_doors,
                              add_lattice_windows, add_name_plaque, add_hanging_lanterns, add_double_eave_roof,
                              add_stone_courses, shape_roof_finial)

STONE, STONE_DARK = hex_color("#a8a296"), hex_color("#8d877c")
RED, DOOR_RED = hex_color("#a3271c"), hex_color("#7d2419")
WALL_YELLOW, DADO = hex_color("#d0a646"), hex_color("#8d877c")
LATTICE_GOLD, GOLD = hex_color("#c9a050"), hex_color("#d8ad3c")
BRACKET = hex_color("#2f5a5c")
TILE, RIDGE = hex_color("#4e5357"), hex_color("#a3a6a4")
PLAQUE, LANTERN = hex_color("#1f3a6b"), hex_color("#c9342a")
FRONT = ["S", "SE", "SW"]


def rename_part(b, old, new):
    """Replay only: give a part made by a skill (<name>_<role>) the name the original program and
    facts.json use, so that the declared facts can be checked unchanged."""
    if old not in b.parts or new in b.parts:
        return
    p = b.parts.pop(old)
    p.name = new
    b.parts[new] = p
    for q in b.parts.values():
        if q.parent == old:
            q.parent = new
    for j in b.joints.values():
        if j.child == old:
            j.child = new
        if j.parent == old:
            j.parent = new
    if b.root == old:
        b.root = new


def build_building(spec):
    b = Building(spec)
    main = b.zone("main")
    centre, length, width, angle = oriented_box(main.polygon)
    plat_h, eave_z, skirt_depth, skirt_rise = 1.2, 6.0, 4.0, 2.0
    upper_eave_z, ridge_h = 9.8, 4.8
    skirt_top_z = eave_z + skirt_rise

    b.add_zone("platform", main.inset(0.8), 0.0, plat_h, levels=1)
    b.add_zone("colonnade", main.inset(1.5), plat_h, eave_z, levels=1)
    hall = b.add_zone("hall", main.inset(skirt_depth), plat_h, upper_eave_z, levels=1)
    b.add_zone("clerestory", hall.polygon, skirt_top_z, upper_eave_z, levels=1)

    add_stone_platform(b, "platform", height=plat_h, margin=0.0, steps_width=7.0, steps=7, tread=2.4 / 7, rail_height=1.0,
                       facing=FRONT, color=STONE, rail_color=STONE_DARK, name="platform")
    rename_part(b, "platform_steps", "steps")
    b.mass("hall", WALL_YELLOW, name="hall_walls")
    col_top = eave_z - 0.9
    ring_front = max(e.length for e in b.zone("colonnade").edges())
    add_colonnade(b, "colonnade", bay=ring_front / 5, radius=0.33, out=0.0, z0=plat_h, z1=col_top, beam_depth=0.45,
                  base_height=0.25, sections=10, color=RED, base_color=STONE_DARK, name="columns")
    add_bracket_band(b, "colonnade", z=col_top, height=0.6, spacing=1.2, out=0.1, band_color=BRACKET, block_color=RED, name="bracket")
    add_bracket_band(b, "hall", z=upper_eave_z - 0.9, height=0.6, spacing=1.2, out=0.05, band_color=BRACKET, block_color=RED, name="bracket")

    hall_front = max(e.length for e in hall.edges())
    others = sorted({e.facing for e in hall.edges()} - set(FRONT))
    add_stone_courses(b, "hall", course=99.0, base_height=1.1, base_proud=0.12, facing=others, base_color=DADO, name="wall")
    add_lattice_doors(b, "hall", facing=FRONT, bay=(hall_front - 0.6) / 5.35, height=eave_z - plat_h - 1.2, centre_bay=1.35,
                      door=DOOR_RED, lattice=LATTICE_GOLD, frame=RED, name="door_main")
    add_lattice_windows(b, "clerestory", bay=2.6, sill=0.35, head=0.9, frame=0.5, bars=0, lit=LATTICE_GOLD, name="lattice_windows")
    add_name_plaque(b, "hall", width=4.4, height=1.3, z=skirt_top_z + 0.25, proud=0.95, facing=FRONT, board=PLAQUE, field=GOLD)

    b.ridge_z = add_double_eave_roof(b, "hall", skirt_z=eave_z, skirt_depth=skirt_depth, skirt_rise=skirt_rise, form="hip_gable",
                                     rise=ridge_h, overhang=1.9, upturn=1.1, detail=3, rib_spacing=0.6,
                                     tile=TILE, ridge=RIDGE, eave=DOOR_RED, gable=RED, name="roof")
    b.add("ridge_finial", translate(shape_roof_finial(1.9, 0.4, "ball"), centre[0], centre[1], b.ridge_z + 0.3), GOLD, "ornament")
    add_hanging_lanterns(b, "colonnade", spacing=10.0, size=0.35, z=eave_z - 0.95, out=0.0, facing=FRONT, color=LANTERN)
    return b


def run_tests(b):
    # skill part names: columns -> columns_columns, column_bases -> columns_bases
    for name in ("platform", "steps", "columns_columns", "roof_tiles", "roof_ridges", "roof_gables", "door_main_left", "plaque"):
        assert name in b.parts, name
    lo, hi = b.bounds()
    assert 14.0 < hi[2] < 18.0, f"top {hi[2]:.1f}"
    t = b.parts["roof_tiles"].mesh.bounds
    assert t[0][2] < 6.5 and t[1][2] > 14.0
    p = b.parts["platform"].mesh.bounds
    assert t[0][0] < p[0][0] and t[1][0] > p[1][0] and t[0][1] < p[0][1] and t[1][1] > p[1][1]
    assert abs(b.parts["columns_bases"].mesh.bounds[0][2] - 1.2) < 0.05
    assert len(b.joints) == 2 and b.storey_count == 1
    assert b.triangle_count() < 60000
