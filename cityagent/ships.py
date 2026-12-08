"""Specs for the river cruise ships (structures on the water; z=0 is the river surface).

    python -m cityagent.ships

Each ship is a folder ships get like any other program. `site.heading_deg` is the direction the bow
points (degrees counter-clockwise from east) and the hull rectangle in `site.footprint` is already
turned to that heading. Sailing ships carry `site.cruise`: the scene steers the whole ship around a
closed circuit at its own cruising speed.
"""
import json
import math

import numpy as np

from .ground import DATA, ROOT
from .navigation import cruise_spec
from .sdk import storeys_for

TYPES = {
    "palace": {"zh": "仿古宫殿式两江游船", "en": "Palace-style two-river cruise boat", "length": 68.0, "beam": 16.0, "decks": 4, "deck_h": 3.6},
    "sight": {"zh": "现代两江观光游船", "en": "Two-river sightseeing cruise boat", "length": 56.0, "beam": 13.0, "decks": 4, "deck_h": 3.2},
    "liner": {"zh": "长江三峡豪华游轮", "en": "Yangtze Three Gorges cruise ship", "length": 150.0, "beam": 22.0, "decks": 6, "deck_h": 3.4},
}
# Model frame: type, name, mesh origin, heading reference or None, fixed berth heading.
SHIPS = {
    "ship_palace_a": ("palace", "两江游船（嘉陵江，洪崖洞前）", (-1150, 760), (-450, 770), None),
    "ship_palace_b": ("palace", "两江游船（朝天门嘉陵江侧码头）", (376.97, 1038.73), None, (0.38, 0.92)),
    "ship_sight_a": ("sight", "观光游船（两江交汇处）", (500, 1440), (780, 1220), None),
    "ship_sight_b": ("sight", "观光游船（长江，东水门大桥下）", (420, -820), (720, -260), None),
    "ship_sight_c": ("sight", "观光游船（长江，南滨路前）", (-520, -1440), (260, -1060), None),
    "ship_liner_a": ("liner", "三峡游轮（朝天门长江侧码头）", (848.21, 769.71), None, (-0.31, 0.95)),
    "ship_liner_b": ("liner", "三峡游轮（下行，驶向朝天门大桥）", (500, 1440), (240, 1840), None),
}


def main():
    level = float(np.load(DATA / "terrain.npz")["water_level"])
    for sid, (kind, name, a, b, hv) in SHIPS.items():
        t = TYPES[kind]
        if b is not None:
            d = np.array(b, float) - np.array(a, float)
            rng = float(np.linalg.norm(d)); u = d / rng
        else:
            u = np.array(hv, float); u /= np.linalg.norm(u); rng = 0.0
        n = np.array([-u[1], u[0]])
        L, B = t["length"], t["beam"]
        rect = [(u * sx * L / 2 + n * sy * B / 2) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        poly = {"outer": [[round(float(p[0]), 2), round(float(p[1]), 2)] for p in rect], "inners": []}
        top = t["decks"] * t["deck_h"]
        spec = {"id": sid, "name": t["en"], "name_zh": name, "tier": "landmark", "structure": True, "ship": True, "ship_type": kind,
                "tri_budget": 30000, "osm": [{"id": sid, "tags": {"ship": kind}}],
                "site": {"footprint": poly, "origin": [float(a[0]), float(a[1])], "ground_z": round(level, 2),
                         "heading_deg": round(math.degrees(math.atan2(u[1], u[0])), 2), "length_m": L, "beam_m": B,
                         "note": "z=0 is the river surface. The bow points along heading_deg. The hull rectangle is the plan envelope (bow at the +heading end); shape the real hull inside it."},
                "massing": [{"name": "hull", "kind": "mass", "certain": False, "height_source": "default", "polygon": poly,
                             "base": 0.0, "top": round(top, 2), "storeys": storeys_for(0.0, top, t["decks"], ground=t["deck_h"])}]}
        if rng:
            spec["site"]["cruise"] = cruise_spec(sid)
        f = ROOT / "buildings" / sid
        f.mkdir(exist_ok=True)
        path = f / "spec.json"
        if not path.exists():
            path.write_text(json.dumps(spec, indent=1, ensure_ascii=False))
        elif rng:
            existing = json.loads(path.read_text())
            if "axis" in existing["site"].get("cruise", {}):
                existing["site"]["cruise"] = spec["site"]["cruise"]
                path.write_text(json.dumps(existing, indent=1, ensure_ascii=False))
        print(sid, kind, "heading", spec["site"]["heading_deg"], "sailing" if rng else "moored")


if __name__ == "__main__":
    main()
