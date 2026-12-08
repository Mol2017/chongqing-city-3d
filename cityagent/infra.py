"""Specs for the three structures that are not OSM buildings: two bridges and the cableway.
Frame: origin at the path midpoint, z=0 at the river surface."""
import json
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, MultiLineString
from shapely.ops import linemerge

from .ground import DATA, ROOT
from .sdk import storeys_for

ITEMS = {
    "qiansimen_bridge": {"name": "Qiansimen Jialing River Bridge", "name_zh": "千厮门嘉陵江大桥", "match": ["千厮门大桥"], "classes": {"primary"}, "width": 37.0},
    "dongshuimen_bridge": {"name": "Dongshuimen Yangtze River Bridge", "name_zh": "东水门长江大桥", "match": ["Dongshuimen Bridge"], "classes": {"primary"}, "width": 24.0},
    "yangtze_cableway": {"name": "Yangtze River Cableway", "name_zh": "长江索道", "match": ["Yangtze River Cableway"], "classes": {"cable_car"}, "width": 8.0},
    # second batch: centreline taken from the mapped bridge outline (man_made=bridge)
    "chaotianmen_bridge": {"name": "Chaotianmen Yangtze River Bridge", "name_zh": "朝天门长江大桥", "area": "朝天门长江大桥"},
    "huanghuayuan_bridge": {"name": "Huanghuayuan Jialing River Bridge", "name_zh": "黄花园嘉陵江大桥", "area": "黄花园嘉陵江大桥"},
    "shibanpo_bridge": {"name": "Chongqing (Shibanpo) Yangtze River Bridge", "name_zh": "重庆长江大桥（石板坡）", "area": "重庆长江大桥"},
    "nanjimen_bridge": {"name": "Nanjimen Rail Transit Bridge", "name_zh": "南纪门轨道大桥", "area": "南纪门轨道大桥"},
}


def outline_axis(poly):
    """Centreline and width of a long bridge outline: the long axis of its minimum rotated rectangle."""
    c = np.asarray(poly.minimum_rotated_rectangle.exterior.coords)[:4]
    if np.linalg.norm(c[1] - c[0]) < np.linalg.norm(c[2] - c[1]):
        c = np.roll(c, -1, axis=0)
    a, b = (c[0] + c[3]) / 2, (c[1] + c[2]) / 2
    return LineString([a, b]), float(np.linalg.norm(c[3] - c[0]))


def main():
    d = json.loads((DATA / "district.json").read_text())
    t = np.load(DATA / "terrain.npz")
    gx, gy, Z, level = t["gx"], t["gy"], t["Z"], float(t["water_level"])

    def tz(x, y):
        c = int(round((x - gx[0]) / 20)); r = int(round((y - gy[0]) / 20))
        return float(Z[np.clip(r, 0, Z.shape[0] - 1), np.clip(c, 0, Z.shape[1] - 1)])

    for sid, it in ITEMS.items():
        if "area" in it:
            from shapely.geometry import Polygon
            outl = [Polygon(w["pts"]) for w in d["ways"] if w["kind"] == "bridge_area" and w["name"] == it["area"]]
            line, it["width"] = outline_axis(max(outl, key=lambda q: q.area))
        else:
            lines = [LineString(w["pts"]) for w in d["ways"] if w["name"] in it["match"] and w["class"] in it["classes"]]
            m = linemerge(MultiLineString(lines))
            line = max(m.geoms, key=lambda g: g.length) if m.geom_type == "MultiLineString" else m
            line = line.simplify(1.0)
        n = max(int(line.length // 20), 2)
        pts = [line.interpolate(k / n, normalized=True).coords[0] for k in range(n + 1)]
        ox, oy = line.interpolate(0.5, normalized=True).coords[0]
        ground = [tz(x, y) - level for x, y in pts]
        z_a, z_b = max(ground[0], 8.0), max(ground[-1], 8.0)
        path = [[round(x - ox, 1), round(y - oy, 1), round(z_a + (z_b - z_a) * k / n, 1), round(g, 1)] for k, ((x, y), g) in enumerate(zip(pts, ground))]
        fp = line.buffer(it["width"] / 2, cap_style=2)
        poly = {"outer": [[round(x - ox, 2), round(y - oy, 2)] for x, y in list(fp.exterior.coords)[:-1]], "inners": []}
        dz = min(z_a, z_b)
        spec = {"id": sid, "name": it["name"], "name_zh": it["name_zh"], "tier": "landmark", "structure": True, "tri_budget": 120000,
                "osm": [{"id": sid, "tags": {"man_made": "bridge" if "bridge" in sid else "cableway"}}],
                "site": {"footprint": poly, "origin": [round(ox, 2), round(oy, 2)], "ground_z": round(level, 2),
                         "length_m": round(line.length, 1), "deck_width_m": round(it["width"], 1),
                         "path_note": "path = [x, y, z_line, z_terrain] every ~20 m; z=0 is the river surface; z_line is a straight line between the two ends (a first guess for the deck / cable), z_terrain is the ground or river bed under that point (<=0 means over water)",
                         "path": path},
                "massing": [{"name": "deck", "kind": "mass", "certain": False, "height_source": "default", "polygon": poly,
                             "base": round(dz - 3, 1), "top": round(dz, 1), "storeys": storeys_for(dz - 3, dz, 1)}]}
        f = ROOT / "buildings" / sid
        f.mkdir(exist_ok=True)
        if not (f / "spec.json").exists():
            (f / "spec.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False))
        print(sid, "length", round(line.length), "ends z", round(z_a, 1), round(z_b, 1), "origin", spec["site"]["origin"])


if __name__ == "__main__":
    main()
