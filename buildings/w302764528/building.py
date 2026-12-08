"""长江国际 | two separate towers on the mapped five-storey podium."""

import numpy as np
from cityagent.sdk import Building, Zone, extrude, wall_panel, wall_slab
from cityagent.skills.modern_entrances import add_entrance_canopy

STEEL = (148, 162, 167)
GLAZING = (114, 150, 168)


def tower(b, z):
    name = z.name
    p = z.polygon
    levels = z.storeys
    # Setbacks occur on floor lines; retain the mapped chamfers at every step.
    for tag, first, last, inset in [
        ("shaft", 5, 36, 0),
        ("shoulder", 36, 39, 1.35),
        ("lantern", 39, 41, 2.9),
        ("crown", 41, 43, 4.6),
    ]:
        plate = z.inset(inset) if inset else p
        z0, z1 = levels[first].z0, levels[last - 1].z1
        b.add(name + "_" + tag, extrude(plate, z1 - z0, z0), (104, 126, 139))
        glazing, fins, corners, cap = [], [], [], []
        for e in Zone(tag, plate, z0, z1).edges(min_length=0.7, simplify=0):
            margin = min(0.16, 0.09 * e.length)
            for floor in levels[first:last]:
                glazing.append(wall_panel(e, margin, e.length - margin, floor.z0 + 0.30, floor.z1 - 0.49, 0.08))
            if e.length >= 3.0:
                for u in np.linspace(0.40, e.length - 0.40, max(2, round(e.length / 2.3))):
                    fins.append(wall_slab(e, u - 0.095, u + 0.095, z0, z1, 0.31))
                if tag == "shaft":
                    corners.append(wall_slab(e, 0, min(0.48, e.length / 4), z0, z1, 0.37))
            cap.append(wall_panel(e, 0, e.length, z1 - 0.32, z1, 0.18))
        b.add(f"{name}_{tag}_glazing", glazing, GLAZING, "glass")
        b.add(f"{name}_{tag}_ribs", fins, STEEL, "structure")
        if corners:
            b.add(f"{name}_silver_corners", corners, (165, 177, 179), "structure")
        b.add(f"{name}_{tag}_coping", cap, (166, 176, 177), "ornament")

    belts, slots = [], []
    for floor in (levels[14], levels[29]):
        for e in z.edges(min_length=1, simplify=0):
            belts.append(wall_panel(e, 0, e.length, floor.z0 + 0.15, floor.z1 - 0.18, 0.38))
            for lift in (0.75, 1.48, 2.21, 2.94):
                slots.append(wall_panel(e, 0, e.length, floor.z0 + lift, floor.z0 + lift + 0.12, 0.41))
    b.add(name + "_service_belts", belts, (75, 96, 109), "equipment")
    b.add(name + "_louvres", slots, (138, 153, 157), "ornament")


def build_building(spec):
    b = Building(spec)
    podium = b.zone("podium")
    b.mass("podium", (135, 143, 142))
    lobby, piers, windows = [], [], []
    for e in podium.edges():
        lobby.append(wall_panel(e, 0.85, e.length - 0.85, 0.8, 11.8, 0.08))
        for u in np.linspace(0.85, e.length - 0.85, max(3, round(e.length / 5.0))):
            piers.append(wall_slab(e, u - 0.25, u + 0.25, 0.2, 12.15, 0.28))
        for floor in podium.storeys[2:]:
            windows.append(wall_panel(e, 0.35, e.length - 0.35, floor.z0 + 0.56, floor.z1 - 0.55, 0.08))
    b.add("podium_lobby", lobby, (87, 119, 130), "glass")
    b.add("podium_piers", piers, (170, 169, 153), "column")
    b.add("podium_glass", windows, (97, 128, 140), "glass")
    b.add("terrace_paving", extrude(podium.polygon, 0.25, 23.75), (146, 146, 135), "floor")
    add_entrance_canopy(
        b,
        "podium",
        facing="N",
        width=17,
        depth=3.6,
        height=7.2,
        support="columns",
        color=(145, 150, 144),
        name="hotel_canopy",
    )
    for name in ("west", "east"):
        tower(b, b.zone(name))
    return b


def run_tests(b):
    west, east = b.zone("west"), b.zone("east")
    assert west.polygon.distance(east.polygon) > 12
    for z in (west, east):
        assert b.zone("podium").polygon.buffer(0.01).covers(z.polygon)
        assert len(z.storeys) == 43 and b.parts[z.name + "_shaft"].mesh.bounds[0, 2] == 24
        assert b.parts[z.name + "_crown"].mesh.bounds[1, 2] == 192
