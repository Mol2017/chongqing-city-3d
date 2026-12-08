"""Try a recipe on the real buildings of its archetype before stamping the district.

    python -m cityagent.recipecheck <archetype> [--n 60] [--sheet 12] [--all]

Runs recipe_<archetype>(b, seed) on a spread of real base-tier specs of that archetype (smallest,
largest, tallest, most zones, plus a random spread), through the compiler's validation and
connectivity checks, and prints failures and triangle statistics. --sheet N also writes a contact
sheet data/recipe_<archetype>.png of N samples so the results can be looked at.
"""
from functools import partial
import json
import sys
import traceback

import numpy as np
from PIL import Image, ImageDraw

from . import sdk
from .stamp import freestanding, recipe_seed
from .compile import CompileError, connectivity, validate
from .ground import DATA, ROOT
from .render import building_parts, render_view

BUDGET = 6000


def specs_for(archetype):
    arche = {}
    for name in ("archetypes.json", "archetypes_banks.json"):
        if (DATA / name).exists():
            arche.update(json.loads((DATA / name).read_text()))
    out = []
    for bid, a in arche.items():
        if archetype != "generic" and a.get("archetype") != archetype:
            continue
        f = ROOT / "buildings" / bid / "spec.json"
        if f.exists():
            s = json.loads(f.read_text())
            if s.get("tier") == "base" and freestanding(s):
                out.append(s)
    return out


def area(s):
    from shapely.geometry import Polygon
    return sum(Polygon(z["polygon"]["outer"]).area for z in s["massing"])


def pick(specs, n):
    if len(specs) <= n:
        return specs
    by_area = sorted(specs, key=area)
    by_top = sorted(specs, key=lambda s: max(z["top"] for z in s["massing"]))
    by_zones = sorted(specs, key=lambda s: len(s["massing"]))
    by_pts = sorted(specs, key=lambda s: max(len(z["polygon"]["outer"]) + 10 * len(z["polygon"].get("inners") or []) for z in s["massing"]))
    by_base = sorted(specs, key=lambda s: max(z["base"] for z in s["massing"]))
    chosen = {}
    for lst in (by_area, by_top, by_zones, by_pts, by_base):
        for s in lst[:3] + lst[-4:]:
            chosen[s["id"]] = s
    rng = np.random.default_rng(11)
    for i in rng.permutation(len(specs)):
        if len(chosen) >= n:
            break
        chosen[specs[i]["id"]] = specs[i]
    return list(chosen.values())


def main():
    import cityagent.skills as skills
    args = sys.argv[1:]
    archetype = args[0]
    n = int(args[args.index("--n") + 1]) if "--n" in args else 60
    sheet = int(args[args.index("--sheet") + 1]) if "--sheet" in args else 0
    fn = getattr(skills, f"recipe_{archetype}", partial(skills.recipe_district, archetype=archetype))
    specs = specs_for(archetype)
    sample = specs if "--all" in args else pick(specs, n)
    tris, fails, built = [], [], []
    for s in sample:
        seed = recipe_seed(s["id"])
        try:
            b = sdk.Building(s)
            fn(b, seed=seed)
            validate(b)
            connectivity(b)
            t = b.triangle_count()
            tris.append(t)
            top = float(b.bounds()[1][2])
            if t > BUDGET:
                fails.append((s["id"], f"{t} triangles (budget {BUDGET})"))
            if top > 1.45 * b.height + 3 or top < 0.7 * b.height:
                fails.append((s["id"], f"model top {top:.1f} m vs spec {b.height:.1f} m"))
            built.append((s, b, t))
        except CompileError as e:
            fails.append((s["id"], f"{e.stage}: {str(e)[:240]}"))
        except Exception:
            fails.append((s["id"], traceback.format_exc(limit=3)[-360:]))
    print(f"recipe_{archetype}: {len(specs)} buildings of this archetype, tried {len(sample)}, built {len(built)}, problems {len(fails)}")
    if tris:
        print(f"  triangles: median {int(np.median(tris))}, mean {int(np.mean(tris))}, max {max(tris)}, over budget {sum(t > BUDGET for t in tris)}")
    for bid, msg in fails[:40]:
        print(f"  PROBLEM {bid}: {msg}")
    if sheet and built:
        step = max(1, len(built) // sheet)
        tiles = built[::step][:sheet]
        cols = 4
        W, H = 420, 340
        img = Image.new("RGB", (cols * W, ((len(tiles) + cols - 1) // cols) * H), "white")
        d = ImageDraw.Draw(img)
        for i, (s, b, t) in enumerate(tiles):
            im = render_view(building_parts(b), -35 + 90 * (i % 2), 24, (W, H))
            x, y = (i % cols) * W, (i // cols) * H
            img.paste(im, (x, y))
            d.text((x + 6, y + 5), f"{s['id']}  {int(area(s))} m2  {b.storey_count} st  {t} tri", fill=(20, 20, 20))
        out = DATA / f"recipe_{archetype}.png"
        img.save(out)
        print(f"  contact sheet: {out}")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
