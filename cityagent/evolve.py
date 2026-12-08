"""Stage 3, harness evolving: tooling around the evolving agent.

    python -m cityagent.evolve candidates     # pre-pass, no LLM: harvest add_*/shape_* from strong programs
    python -m cityagent.evolve gate [name..]  # acceptance gates (a) function test and (b) form check

Skills live in cityagent/skills/<module>.py and are listed in cityagent/skills/MANIFEST_<family>.json:
  [{"name": "add_setback_crown", "module": "crowns", "level": "L4", "doc": "...",
    "merged_from": ["w123:add_crown", "w456:add_top"], "demo": {"height": 8.0, "tiers": 3},
    "replay": {"building": "w123", "result": "compiled, top within 0.4 m"}}]
Gate (c), replay in a copy of the strong program, is run by the evolving agent and recorded in "replay".
"""
from __future__ import annotations

import ast
import importlib
import json
import sys
import traceback
from pathlib import Path

import numpy as np

from . import sdk
from .compile import CompileError, connectivity, validate
from .ground import DATA, ROOT

SKILLS = ROOT / "cityagent" / "skills"


def test_specs():
    rect = [[-18, -11], [18, -11], [18, 11], [-18, 11]]
    ell = [[-20, -14], [20, -14], [20, 0], [2, 0], [2, 14], [-20, 14]]
    out = []
    for sid, poly, top, lv in (("test_tower", rect, 40.5, 12), ("test_ell", ell, 20.4, 6), ("test_small", [[-5, -4], [5, -4], [5, 4], [-5, 4]], 7.8, 2)):
        out.append({"id": sid, "name": sid, "tier": "base", "site": {"footprint": {"outer": poly, "inners": []}, "origin": [0, 0], "ground_z": 0},
                    "massing": [{"name": "main", "kind": "mass", "polygon": {"outer": poly, "inners": []}, "base": 0.0, "top": top,
                                 "storeys": sdk.storeys_for(0.0, top, lv)}]})
    return out


def candidates():
    out = []
    for f in sorted((ROOT / "buildings").glob("*/building.py")):
        spec = json.loads((f.parent / "spec.json").read_text())
        if spec.get("tier") != "landmark":
            continue
        src = f.read_text()
        tree = ast.parse(src)
        for n in tree.body:
            if isinstance(n, ast.FunctionDef) and n.name not in ("build_building", "run_tests"):
                seg = ast.get_source_segment(src, n)
                out.append({"building": spec["id"], "building_name": spec.get("name"), "function": n.name,
                            "args": [a.arg for a in n.args.args], "doc": (ast.get_docstring(n) or "").split("\n")[0],
                            "lines": len(seg.splitlines()), "source": seg})
    groups = {}
    for c in out:
        key = c["function"].split("_", 1)[-1] if c["function"].startswith(("add_", "shape_")) else c["function"]
        groups.setdefault(key, []).append(f"{c['building']}:{c['function']}")
    (DATA / "candidates.json").write_text(json.dumps({"count": len(out), "groups": groups, "candidates": out}, indent=1, ensure_ascii=False))
    print(f"{len(out)} candidate functions from {len({c['building'] for c in out})} strong programs, {len(groups)} name groups -> data/candidates.json")
    for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:40]:
        print(f"  {k:32s} {len(v)}  {', '.join(v[:4])}")


def form_check(mod_path, name, zone_names):
    src = mod_path.read_text()
    tree = ast.parse(src)
    fn = next((n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name), None)
    if fn is None:
        return [f"function {name} not found in {mod_path.name}"]
    errs = []
    if not ast.get_docstring(fn):
        errs.append("no docstring")
    args = [a.arg for a in fn.args.args]
    if name.startswith("add_") and args[:2] != ["b", "zone_name"]:
        errs.append(f"L4 skills take (b, zone_name, ...); got {args[:2]}")
    n_def = len(fn.args.defaults) + len([d for d in fn.args.kw_defaults if d is not None])
    if n_def < 2:
        errs.append("fewer than 2 parameters with defaults: expose the observable parameters")
    for node in ast.walk(fn):
        if isinstance(node, ast.Constant):
            if isinstance(node.value, str) and node.value in zone_names:
                errs.append(f"line {node.lineno}: hard-coded zone name '{node.value}'")
            if isinstance(node.value, (int, float)) and not isinstance(node.value, bool) and abs(node.value) > 60:
                errs.append(f"line {node.lineno}: fixed value {node.value} (a size taken from one building?)")
    return errs


def gate(only=None):
    man = []
    for mf in sorted(SKILLS.glob("MANIFEST*.json")):      # one manifest per skill family
        man += json.loads(mf.read_text())
    zone_names = set()
    for f in (ROOT / "buildings").glob("*/spec.json"):
        s = json.loads(f.read_text())
        if s.get("tier") == "landmark":
            zone_names |= {z["name"] for z in s["massing"]}
    zone_names -= {"main"}
    ok_all, rows = True, []
    for sk in man:
        if only and sk["name"] not in only:
            continue
        res = {"name": sk["name"], "form": [], "function": []}
        mod_path = SKILLS / f"{sk['module']}.py"
        try:
            res["form"] = form_check(mod_path, sk["name"], zone_names)
            mod = importlib.import_module(f"cityagent.skills.{sk['module']}")
            fn = getattr(mod, sk["name"])
            for spec in test_specs():
                if sk.get("demo_on") and spec["id"] not in sk["demo_on"]:
                    continue
                try:
                    if sk["name"].startswith("shape_"):
                        m = fn(**sk.get("demo", {}))
                        if m is None or len(m.faces) == 0 or not np.isfinite(m.vertices).all():
                            res["function"].append(f"{spec['id']}: empty or non-finite mesh")
                        break
                    b = sdk.Building(spec)
                    if not sk.get("makes_mass"):
                        b.mass("main", (0.7, 0.7, 0.7))
                    fn(b, "main", **sk.get("demo", {}))
                    validate(b)
                    connectivity(b)
                    if b.triangle_count() > 20000:
                        res["function"].append(f"{spec['id']}: {b.triangle_count()} triangles on a small test building")
                except CompileError as e:
                    res["function"].append(f"{spec['id']}: {e.stage}: {str(e)[:300]}")
                except Exception:
                    res["function"].append(f"{spec['id']}: {traceback.format_exc(limit=2)[-400:]}")
        except Exception:
            res["function"].append(traceback.format_exc(limit=2)[-400:])
        if not sk.get("replay"):
            res["form"].append("no replay record (gate c)")
        passed = not res["form"] and not res["function"]
        ok_all &= passed
        rows.append(res)
        print(("PASS " if passed else "FAIL ") + sk["name"])
        for e in res["form"]:
            print("     form: " + e)
        for e in res["function"]:
            print("     function: " + e)
    (DATA / "skill_gates.json").write_text(json.dumps(rows, indent=1))
    print(f"{sum(1 for r in rows if not r['form'] and not r['function'])}/{len(rows)} skills pass")
    return ok_all


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gate"
    if cmd == "candidates":
        candidates()
    else:
        sys.exit(0 if gate(set(sys.argv[2:]) or None) else 1)
