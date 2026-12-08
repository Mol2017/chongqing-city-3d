"""Revise a draft spec (L0-L2) before code is written.

    python -m cityagent.spec buildings/<id> show
    python -m cityagent.spec buildings/<id> set <zone> [--top M] [--base M] [--levels N] --why "source / reason"

Rule from the paper: a zone the map is certain about is never deleted or moved. Heights
of a certain zone may only be changed with --force and a stated source.
"""
import argparse
import json
from pathlib import Path

from .sdk import storeys_for


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder"); ap.add_argument("cmd", choices=["show", "set"]); ap.add_argument("zone", nargs="?")
    ap.add_argument("--top", type=float); ap.add_argument("--base", type=float); ap.add_argument("--levels", type=int)
    ap.add_argument("--why", default=""); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    f = Path(a.folder) / "spec.json"
    s = json.loads(f.read_text())
    if a.cmd == "show":
        print(s["id"], "|", s.get("name"), "| tier", s["tier"], "| ground", s["site"]["ground_z"], "terrain", s["site"].get("terrain_range"))
        for z in s["massing"]:
            xs = [p[0] for p in z["polygon"]["outer"]]; ys = [p[1] for p in z["polygon"]["outer"]]
            print(f"  zone {z['name']:16s} {z['kind']:5s} base {z['base']:7.1f} top {z['top']:7.1f} storeys {len(z['storeys']):3d} "
                  f"src {z['height_source']:11s} bbox x[{min(xs):.0f},{max(xs):.0f}] y[{min(ys):.0f},{max(ys):.0f}] pts {len(xs)}")
        return
    z = next(q for q in s["massing"] if q["name"] == a.zone)
    if z.get("certain") and not a.force:
        raise SystemExit(f"zone {a.zone} comes from a map tag ({z['height_source']}); pass --force with --why <source> to override")
    if not a.why:
        raise SystemExit("--why is required")
    if a.base is not None: z["base"] = a.base
    if a.top is not None: z["top"] = a.top
    z["storeys"] = storeys_for(z["base"], z["top"], a.levels, ground=4.5 if z["base"] < 1 else 3.6)
    z["height_source"] = "revised"; z["revision"] = a.why
    f.write_text(json.dumps(s, indent=1, ensure_ascii=False))
    print(f"{a.zone}: base {z['base']} top {z['top']} storeys {len(z['storeys'])}")


if __name__ == "__main__":
    main()
