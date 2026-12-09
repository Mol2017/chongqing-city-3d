"""Architectural lighting carried in the scene's existing one-byte glow channel.

Values below 120 belong to light pools on pavement. These codes select individual
surfaces in viewer/lighting.js; the per-part daylight colour stays independent.
"""
APARTMENT_BAY = 120
BALCONY_DOOR = 121
LOUVRED_LANTERN = 122
GARDEN_LOBBY = 123
RECESSED_STRIP = 125
GREY_BRICK = 124
OCHRE_BRICK = 126
WEATHERED_STONE = 128
THEATRE_STONE = 132
THEATRE_RIB = 160
AMBER_WASH = 130
STONE_GRAZE = 134
AMBER_EDGE = 138
CHAMPAGNE_EDGE = 142
ICE_EDGE = 146
SILVER_GRAZE = 150
BRIDGE_TRUSS = 154
BRIDGE_GIRDER = 135
BRIDGE_PIER = 136
JADE_GLASS = 162
SAIL_FINS = 166
SAIL_SCREEN = 170
OBSERVATION_GLASS = 171
CRYSTAL_GLASS = 174
SHOP_WINDOW = 178
CEREMONIAL_WINDOW = 186
CROWN = 194
HALL_WINDOW = 176
MUSEUM_STONE = 190
HALL_TIMBER = 180
GLAZED_TILE = 182
ENAMEL_PAINT = 184
SIGN_ENAMEL = 188
CABIN_METAL = 196
CABIN_OUTLINE = 197
CABIN_PAINT = 198
CABIN_AMBER = 199
CABIN_INTERIOR = 200
CABIN_RED = 201
CABIN_CEILING = 202
FIXTURE = 204
# Day finishes on the Raffles envelope. The viewer maps each to its former
# night response before applying the architectural lighting.
RAFFLES_SPANDREL = 222
CRYSTAL_SOFFIT = 223
RAFFLES_GLAZING = 224
CRYSTAL_CANOPY = 225
CRYSTAL_FRAME = 226
RAFFLES_PODIUM_STONE = 227
CRYSTAL_FOLD = 228
MONUMENT_STONE = 229
CLOCK_OPAL = 230
RETAIL_DISPLAY = 232
RETAIL_UPPER = 233
RETAIL_OBJECT = 234
GUEST_GLASS = 231
SECONDARY_OFFICE = 235
CURTAIN_WALL = 239
WINDOW = 255

HAIKE_RESIDENCES = (
    (("apartments_bay_windows", "penthouses_bay_windows"), APARTMENT_BAY),
    (("apartments_balcony_doors", "penthouses_balcony_doors"), BALCONY_DOOR),
    (("apartments_pier_slots", "penthouses_pier_slots"), RECESSED_STRIP),
    (("penthouses_piers",), AMBER_WASH),
    (("rooftop_lantern",), LOUVRED_LANTERN),
    (("lantern_lip", "duplex_garden_rail_lamps", "roof_garden_rail_lamps"), CHAMPAGNE_EDGE),
    (("entrance_glazing",), GARDEN_LOBBY), (("entrance_downlights",), FIXTURE),
)

# Only modeled surfaces corresponding to the architectural feature are tagged.
RETAIL = (
    (("retail_glass",), RETAIL_DISPLAY), (("retail_upper",), RETAIL_UPPER),
    (("retail_ochre","retail_linen","retail_teal","retail_shelves","retail_brass"), RETAIL_OBJECT),
    (("retail_lamps",), CHAMPAGNE_EDGE), (("retail_piers", "retail_surround"), AMBER_WASH),
    (("retail_screen",), 0),
)

LANDMARKS = {
    "w412612156": (
        (("bars_red","bar_ends_red"), ENAMEL_PAINT),
        (("lobby_mullions",), SILVER_GRAZE),
    ),
    "jiangbeizui_financial_city_9": (
        (("t1_glass", "t2_glass", "t3_glass", "hotel_glass", "terrace_lounge"), SECONDARY_OFFICE),
        (("diamond_roof", "crown_lantern_glass"), OBSERVATION_GLASS),
        (("diagonal_crown_steel",), SILVER_GRAZE), (("terrace_handrails",), CHAMPAGNE_EDGE),
    ),
    "huguang_guild": (
        (("ochre_walls", "fire_gables", "court_screens"), MUSEUM_STONE), (("terrace_stone", "court_stairs", "gate_stone_posts"), WEATHERED_STONE),
        (("stage_columns", "arcade_beams", "timber_eaves"), HALL_TIMBER), (("court_lanterns",), FIXTURE),
        (("yuwang_grey_tiles", "qian_grey_tiles", "guangdong_grey_tiles"), GLAZED_TILE),
        (("lattice_windows",), 0), (("gate_tablet",), AMBER_WASH),
    ),
    "w1379109699": (
        (("main_vermilion", "west_vermilion", "east_vermilion"), MUSEUM_STONE),
        (("gate_roof_tiles", "main_roof_tiles", "west_roof_tiles", "east_roof_tiles"), GLAZED_TILE),
        (("painted_beams", "teal_lattice"), ENAMEL_PAINT), (("screen_windows",), HALL_WINDOW),
        (("stone_balustrade", "entry_steps"), STONE_GRAZE), (("gate_tablet",), HALL_TIMBER),
        (("gate_lanterns",), FIXTURE),
    ),
    "w1453572943": (
        (("tower_window_bays", "blue_glass_channels"), SECONDARY_OFFICE),
        (("stone_pilasters", "river_colonnade", "pediment_coping"), STONE_GRAZE),
        (("podium_ashlar", "portico_pediment", "crown_attic"), MUSEUM_STONE), (("portico_glass",), SHOP_WINDOW),
        (("podium_windows",), HALL_WINDOW), (("crown_cornices",), AMBER_WASH),
    ),
    "w249650423": (
        (("panorama_windows",), OBSERVATION_GLASS), (("panorama_light",), CHAMPAGNE_EDGE),
        (("silver_spandrels",), SILVER_GRAZE), (("hillside_base",), MUSEUM_STONE),
    ),
    "w809713509": (
        (("sash_glass_0",), 209), (("sash_glass_1",), 219), (("sash_glass_2",), 216),
        (("fired_tiles", "gallery_pent_roofs"), 207), (("porch_lanterns",), 213),
        (("recessed_storey", "stone_footing"), 215), (("landing_lenses",), FIXTURE),
    ),
    "w809713507": ((("reflecting_windows",), GUEST_GLASS), (("opening_lights",), 0)),
    "w412612153": RETAIL,
    "w412612145": RETAIL,
    "w923829979": RETAIL,
    "w412612144": (
        (("sign_main_fascia", "screen_square", "screen_minzu"), 0), (("sign_main",), CHAMPAGNE_EDGE),
    ),
    "w589752618": (
        (("clock_dial_",), CLOCK_OPAL), (("shaft_windows", "pedestal_tablets"), 0),
        (("shaft", "pedestal", "clock_stage", "lantern_core", "lantern_columns", "lantern_roof",
          "balcony_slab", "relief"), MONUMENT_STONE),
        (("floodlights_lens", "crown_lamps"), FIXTURE), (("inscription",), AMBER_WASH),
    ),
    "w486221620": HAIKE_RESIDENCES,
    "w1466350771": HAIKE_RESIDENCES,
    "w1466350770": HAIKE_RESIDENCES,
    "w302764526": (
        (("illuminated_eave_", "hall_bandline_", "entry_brass_line"), CHAMPAGNE_EDGE),
        (("hall_roof_tier","gate_roof","central_skirt_roof","wing_s_roof","wing_n_roof",
          "tower_s_inner_roof","tower_n_inner_roof","tower_s_end_roof","tower_n_end_roof"), GLAZED_TILE),
        (("hall_columns","gate_columns","wing_s_columns","wing_n_columns","tower_","hall_finial",
          "entry_brackets","hall_band_"), HALL_TIMBER),
        (("gate_windows","hall_windows_","wing_s_windows","wing_n_windows"), HALL_WINDOW),
        (("gate_wall","central_base","balustrade","wing_s_wall","wing_n_wall","hall_drum_"), STONE_GRAZE),
    ),
    "renmin_pailou": (
        (("gilded_borders","gilded_petals","side_medallions","lit_ridge"), ENAMEL_PAINT),
        (("painted_","eave_fascia","corbel_","cloud_panels","central_plaque","side_tablets"), ENAMEL_PAINT),
        (("pier_bodies","pier_stiles"), HALL_TIMBER), (("roof_tiles",), GLAZED_TILE),
        (("plinth_courses",), STONE_GRAZE),
    ),
    "w230584222": (
        (("sandstone_wings","stone_reveals","stone_courses"), MUSEUM_STONE),
        (("atrium_glazing","oculus_glass"), JADE_GLASS),
        (("atrium_mullions","lantern_ribs"), THEATRE_RIB),
        (("entrance_doors",), SHOP_WINDOW),
    ),
    "w1278988189": (
        (("office_glass",), CURTAIN_WALL), (("hotel_glass",), GUEST_GLASS),
        (("shop_glass",), SHOP_WINDOW), (("crown_rim",), CHAMPAGNE_EDGE),
        (("crown_glazing",), SECONDARY_OFFICE),
    ),
    "w1278748727": (
        (("station_windows",), CEREMONIAL_WINDOW), (("platform_piers",), STONE_GRAZE),
    ),
    "guohua_center": (
        (("tower_b_glass",), SECONDARY_OFFICE), (("cornice_light_",), CHAMPAGNE_EDGE), (("stone_blades_",), STONE_GRAZE),
        (("podium_shopfront_", "lobby_glass_"), SHOP_WINDOW), (("link_glazing",), CRYSTAL_GLASS),
    ),
    "w302764528": (
        (("west_crown_ribs", "east_crown_ribs"), CROWN),
        (("west_crown_coping", "east_crown_coping"), CHAMPAGNE_EDGE),
        (("west_shaft_glazing", "west_shoulder_glazing", "west_lantern_glazing"), GUEST_GLASS),
        (("west_silver_corners", "east_silver_corners"), SILVER_GRAZE), (("podium_lobby",), SHOP_WINDOW),
    ),
    "w572053580": (
        (("portal_surrounds", "saint_figures", "clock_dial", "cross"), AMBER_WASH),
        (("nave", "aisles", "gables", "portal_arcade", "porch_upper_wall", "belfry"), GREY_BRICK),
        (("pilasters", "stone_verges", "tablet_letters"), STONE_GRAZE),
        (("aisle_windows",), CEREMONIAL_WINDOW),
    ),
    "w1307905734": (
        (("masonry_faces",), STONE_GRAZE), (("drip_courses", "octagonal_cap"), AMBER_WASH),
    ),
    "french_naval_barracks": (
        (("west_arcades", "rear_arcades", "gate_cheeks", "south_wing"), OCHRE_BRICK),
        (("west_arch_trim", "rear_arch_trim"), STONE_GRAZE),
        (("gate_drum",), AMBER_WASH), (("west_inner_windows", "rear_inner_windows"), SHOP_WINDOW),
    ),
    "raffles_city": (
        (("sail_screen_",), SAIL_SCREEN), (("sail_fins_",), SAIL_FINS),
        (("sail_light_", "crystal_rim_light"), CHAMPAGNE_EDGE),
        (("crystal_ribs",), CRYSTAL_FRAME), (("crystal_glass", "crystal_outer_glazing"), CRYSTAL_CANOPY),
        (("crystal_folded_returns",), CRYSTAL_FOLD),
        (("crystal_hull",), CRYSTAL_SOFFIT), (("tower_spandrels_",), RAFFLES_SPANDREL),
        (("tower_glass_", "tower_north_glass_"), RAFFLES_GLAZING),
        (("podium_terrace_1_shopfront", "podium_terrace_2_shopfront", "podium_terrace_3_shopfront"), SHOP_WINDOW),
        (("podium_wall", "podium_terrace_2_wall", "podium_terrace_3_wall"), RAFFLES_PODIUM_STONE),
    ),
    "w230583762": (
        (("wall_ashlar_", "arch_stones", "string_courses", "inscription_tablets"), STONE_GRAZE),
    ),
    "w939578294": (
        (("terrace_paving",), 205),
        (("gallery_posts", "gallery_rails", "gallery_slabs", "tower_walls", "terrace_walls",
          "timber_frames", "window_lattice", "lift_mullions", "stilts", "sign_board", "sign_corner"), 206),
        (("roof_tiles",), 207),
        (("lime_plaster", "spandrel_panels", "roof_gables"), 208),
        (("lit_windows",), 209), (("shop_windows", "shop_amber", "shop_transoms"), 210),
        (("eave_lights",), 211), (("roundel_", "brass_fittings"), 212),
        (("lanterns", "lantern_tassels"), 213), (("column_wash",), 214),
        (("base_stone", "street_portal", "arch_stones", "stone_coping", "portal_reveals"), 215),
        (("lift_glass",), 216), (("sign_gold", "sign_red"), 217),
        (("marker_bulbs",), 218), (("screen_windows",), 219),
        (("roof_ribs", "roof_ridges"), 220), (("roof_eaves",), 221),
    ),
    "w1271204042": (
        (("arch_stones", "jamb_stones", "gate_tablet", "face_ashlar", "wall_core", "stone_cap"), WEATHERED_STONE),
    ),
    "w486221629": (
        (("stairs_west_lights", "stairs_east_lights"), FIXTURE),
        (("plinth_slot",), WINDOW),
        (("plinth", "stairs_west", "stairs_east"), THEATRE_STONE),
        (("shard_glass", "shard_strips"), JADE_GLASS), (("shard_ribs",), THEATRE_RIB),
        (("foyer_glass",), SHOP_WINDOW),
    ),
    "w412742035": (
        (("tower_e_crown", "tower_w_crown", "tower_e_spire", "tower_w_spire"), AMBER_EDGE),
        (("tower_e_corners", "tower_w_corners", "podium_cornice"), AMBER_WASH),
    ),
}
BRIDGES = {
    "huanghuayuan_bridge": ((("girder", "approach_girder"), BRIDGE_GIRDER),
                            (("pier_legs", "pier_transition"), BRIDGE_PIER),
                            (("parapet_lights",), CHAMPAGNE_EDGE)),
    "qiansimen_bridge": ((("truss", "railings"), BRIDGE_TRUSS), (("tower",), AMBER_WASH), (("cables",), AMBER_EDGE)),
    "dongshuimen_bridge": ((("truss", "railings"), BRIDGE_TRUSS), (("tower",), AMBER_WASH), (("cables",), AMBER_EDGE)),
    "chaotianmen_bridge": ((("arch_chords", "tie_girders", "arch_webs"), BRIDGE_TRUSS), (("hangers",), AMBER_WASH)),
}
DEFAULT = {"sign": FIXTURE, "glass": CURTAIN_WALL, "window": WINDOW}

CABIN_LENSES = {
    '_outline_lights': CABIN_OUTLINE, '_amber_corners': CABIN_AMBER, '_red_corners': CABIN_RED,
    '_ceiling_light': CABIN_CEILING, '_valance_lights': CABIN_CEILING,
}
# Linear RGB shared by the interactive night material and the standalone GLB lenses.
CABIN_LAMP_RGB = {
    CABIN_OUTLINE: (1.0, 0.73, 0.34), CABIN_AMBER: (1.0, 0.32, 0.074),
    CABIN_RED: (1.0, 0.012, 0.008), CABIN_CEILING: (1.0, 0.91, 0.77),
}


def surface_code(building, part):
    bid = building.id
    if bid in ('w584370214','w584370215') and part.name.startswith('sign_'):
        return SIGN_ENAMEL / 255 if part.semantic == 'sign' else 0.0
    if bid == 'yangtze_cableway' and part.name.startswith(('cabin_a', 'cabin_b')):
        if part.semantic == 'sign':
            for suffix, code in CABIN_LENSES.items():
                if part.name.endswith(suffix):
                    return code / 255
            return FIXTURE / 255
        interior = ('_coats_', '_trousers', '_skin', '_hair', '_interior', '_rails', '_straps')
        if any(k in part.name for k in interior):
            return CABIN_INTERIOR / 255
        metal = ('_roof','_hub','_bogie','_ladder','_hanger','_underside','_maintenance','_seals','_sashes','_light_channels')
        return (CABIN_METAL if any(k in part.name for k in metal) else CABIN_PAINT) / 255
    for prefixes, code in LANDMARKS.get(bid, BRIDGES.get(bid, ())):
        if part.name.startswith(prefixes):
            if code in (GREY_BRICK, OCHRE_BRICK) and part.semantic != "wall":
                continue
            return code / 255
    if part.name.endswith("_cornice_lamp") or (
        building.height > 85 and part.name.startswith(("crown_", "spire_beacon"))
    ):
        return CROWN / 255
    if part.name.endswith("_storefront"):
        return SHOP_WINDOW / 255
    return DEFAULT.get(part.semantic, 0) / 255


def plaza_fixtures(building, origin):
    """Read the rim lanterns, datum inlays and inscription fixtures from the model."""
    lamps = []
    for name, strength in (("lamp_globes", 32), ("marker_lights", 1.8), ("inscription_grazers", 5)):
        part = building.parts.get(name)
        if part is None:
            continue
        mesh = part.mesh.copy()
        mesh.merge_vertices()
        for fixture in mesh.split(only_watertight=False):
            centre = fixture.bounds.mean(axis=0) + origin
            lamps.append([*(round(float(v), 2) for v in centre), strength])
    return lamps
