"""Stage 4, district deployment for buildings no agent wrote by hand.

    python -m cityagent.stamp [--force]

Writes a short building.py per base-tier building: one call to the recipe of its archetype
(data/archetypes.json), seeded by the building id so that neighbours differ. Files written
here start with the marker line below; files written by an agent are never overwritten.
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
    {fn}(b, seed={seed})
    return b


def run_tests(b):
    assert b.parts, "recipe produced nothing"
    assert b.triangle_count() <= 6000, "over the district triangle budget"
'''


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
        if spec.get("tier") != "base" or spec["id"] in skip:
            continue
        prog = f / "building.py"
        if prog.exists() and not prog.read_text().startswith(MARK) and "--force" not in sys.argv:
            kept += 1
            continue
        a = (arche.get(spec["id"]) or {}).get("archetype", "generic")
        fn = f"recipe_{a}"
        if not hasattr(skills, fn):
            missing[a] = missing.get(a, 0) + 1
            fn = "recipe_generic"
        seed = int(hashlib.md5(spec["id"].encode()).hexdigest()[:8], 16)
        prog.write_text(TEMPLATE.format(fn=fn, seed=seed))
        n += 1
    print(f"stamped {n} programs, kept {kept} agent-written ones; archetypes without a recipe: {missing or 'none'}")


if __name__ == "__main__":
    main()
