"""Architectural lighting carried in the scene's existing one-byte glow channel.

Values below 120 belong to light pools on pavement. These codes select individual
surfaces in viewer/lighting.js; the per-part daylight colour stays independent.
"""
AMBER_WASH = 130
STONE_GRAZE = 134
AMBER_EDGE = 138
CHAMPAGNE_EDGE = 142
ICE_EDGE = 146
BRIDGE_TRUSS = 154
JADE_GLASS = 162
SAIL_FINS = 166
SAIL_SCREEN = 170
CRYSTAL_GLASS = 174
SHOP_WINDOW = 178
CEREMONIAL_WINDOW = 186
CROWN = 194
FIXTURE = 204
CURTAIN_WALL = 239
WINDOW = 255

# Only modeled surfaces corresponding to the architectural feature are tagged.
LANDMARKS = {
    "raffles_city": (
        (("sail_screen_",), SAIL_SCREEN), (("sail_fins_",), SAIL_FINS),
        (("sail_light_", "crystal_rim_light", "crystal_ribs"), CHAMPAGNE_EDGE),
        (("crystal_glass",), CRYSTAL_GLASS),
        (("podium_terrace_1_shopfront", "podium_terrace_2_shopfront", "podium_terrace_3_shopfront"), SHOP_WINDOW),
        (("podium_wall", "podium_terrace_2_wall", "podium_terrace_3_wall"), STONE_GRAZE),
    ),
    "w230583762": (
        (("wall_ashlar_", "arch_stones", "string_courses", "inscription_tablets"), STONE_GRAZE),
    ),
    "w939578294": (
        (("roof_eaves", "roof_ridges"), AMBER_EDGE),
        (("gallery_posts", "gallery_slabs", "gallery_rails", "stilts"), AMBER_WASH),
        (("lit_windows",), CEREMONIAL_WINDOW),
    ),
    "w486221629": (
        (("shard_glass", "shard_strips"), JADE_GLASS), (("shard_ribs",), ICE_EDGE),
        (("foyer_glass",), SHOP_WINDOW),
    ),
    "w412742035": (
        (("tower_e_crown", "tower_w_crown", "tower_e_spire", "tower_w_spire"), AMBER_EDGE),
        (("tower_e_corners", "tower_w_corners", "podium_cornice"), AMBER_WASH),
    ),
}
BRIDGES = {
    "qiansimen_bridge": ((("truss", "railings"), BRIDGE_TRUSS), (("tower",), AMBER_WASH), (("cables",), AMBER_EDGE)),
    "dongshuimen_bridge": ((("truss", "railings"), BRIDGE_TRUSS), (("tower",), AMBER_WASH), (("cables",), AMBER_EDGE)),
    "chaotianmen_bridge": ((("arch_chords", "tie_girders", "arch_webs"), BRIDGE_TRUSS), (("hangers",), AMBER_WASH)),
}
DEFAULT = {"sign": FIXTURE, "glass": CURTAIN_WALL, "window": WINDOW}


def surface_code(building, part):
    bid = building.id
    for prefixes, code in LANDMARKS.get(bid, BRIDGES.get(bid, ())):
        if part.name.startswith(prefixes):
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
