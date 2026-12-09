"""Mapped frontages on the Nan'an bank and in the blocks behind the Grand Theatre."""

import json
from functools import lru_cache

from shapely.geometry import Point, Polygon

from .ground import DATA

WAREHOUSES = {f"w12254192{i:02d}" for i in (0, 1, 2, 3, 4, 6, 7, 8)}
OFFICES = {
    "w1453572943",
    "w486221627",
    "w1450814754",
    "w1453572949",
    "w703025185",
    "w705956169",
    "w1378918762",
    "w1156518226",
}


@lru_cache(maxsize=1)
def extract():
    return json.loads((DATA / "river_quarters.json").read_text())


@lru_cache(maxsize=1)
def areas():
    return [(Polygon(a["outer"]), a["style"], a["name"]) for a in extract()["areas"]]


def frontage(spec, archetype):
    if "quarter" in spec:
        style = "district"
        if "hall_roof" in spec:
            style = "factory_hall"
        elif archetype == "residential_tower":
            style = "housing"
        return style, spec["quarter"]
    if "slope_frontage" in spec:
        return spec["slope_frontage"], "千佛寺东侧坡地"
    bid = spec["id"]
    if bid in WAREHOUSES:
        return "warehouse", "安达森洋行仓库群"
    if bid in OFFICES:
        return "office", "江北嘴金融街区"
    x, y = spec["site"]["origin"]
    if (
        -1220 < x < -385
        and 1140 < y < 2090
        and archetype in ("office_tower", "hotel_tower")
    ):
        return "office", "江北嘴金融街区"
    if 80 < x < 1870 and 440 < y < 2850:
        point = Point(x, y)
        for poly, style, name in areas():
            if poly.covers(point):
                if style == "housing" and max(z["top"] for z in spec["massing"]) < 20:
                    return None, None
                return style, name
    return None, None
