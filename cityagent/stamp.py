"""Stage 4, district deployment for buildings no agent wrote by hand.

    python -m cityagent.stamp [--force]

Writes a short building.py per base-tier building: one call to the recipe of its archetype
(data/archetypes.json), seeded by the building id so that neighbours differ. Files written
here start with the marker line below; agent-written files are preserved unless --force is supplied.
"""
import hashlib
import json
import sys

from .ground import DATA, ROOT

MARK = "# stamped by cityagent.stamp: archetype recipe + seed (not individually written by an agent)\n"
TEMPLATE = MARK + '''from cityagent.sdk import *
from cityagent.skills import {fn}


def build_building(spec):
    b = Building(spec)
    {fn}(b, seed={seed}{extra})
    return b


def run_tests(b):
    assert b.parts, "recipe produced nothing"
    assert b.triangle_count() <= 6000, "over the district triangle budget"
'''


def recipe_seed(building_id):
    return int(hashlib.md5(building_id.encode()).hexdigest()[:8], 16)


def freestanding(spec):
    """An all-elevated OSM part needs its host podium before it can stand on its own."""
    return any(z["base"] <= 0.25 for z in spec["massing"])


def main():
    import cityagent.skills as skills
    arche = {}
    for name in ("archetypes.json", "archetypes_banks.json"):
        if (DATA / name).exists():
            arche.update(json.loads((DATA / name).read_text()))
    from .compose import absorbed_ids
    skip = absorbed_ids()
    n, kept, missing = 0, 0, {}
    for f in sorted((ROOT / "buildings").iterdir()):
        sp = f / "spec.json"
        if not sp.exists():
            continue
        spec = json.loads(sp.read_text())
        if spec.get("tier") != "base" or spec["id"] in skip or not freestanding(spec):
            continue
        prog = f / "building.py"
        if prog.exists() and not prog.read_text().startswith(MARK) and "--force" not in sys.argv:
            kept += 1
            continue
        a = (arche.get(spec["id"]) or {}).get("archetype", "generic")
        fn = f"recipe_{a}"
        extra = ""
        if not hasattr(skills, fn):
            missing[a] = missing.get(a, 0) + 1
            fn = "recipe_district"
            extra = f", archetype={a!r}"
        seed = recipe_seed(spec["id"])
        prog.write_text(TEMPLATE.format(fn=fn, seed=seed, extra=extra))
        n += 1
    print(f"stamped {n} programs, kept {kept} agent-written ones; archetypes using the shared district recipe: {missing or 'none'}")


if __name__ == "__main__":
    main()
