"""Compiler + verifier for one building program.

    python -m cityagent.compile buildings/<id> [--render] [--quiet]

Checks run in order; the first failing stage stops the run (as in the paper):
  1 imports        only the SDK, the skill library, math and numpy
  2 execution      build_building(spec) returns a Building
  3 validation     storeys exist, part names unique, joints well formed
  4 connectivity   every part touches the ground or a part that does
  5 tests          run_tests(building) and the facts declared in facts.json
  6 export         model.glb, model.urdf + OBJ meshes, metrics.json
Warnings (footprint mismatch, height off spec, triangle budget) never block.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import sys
import traceback
from pathlib import Path

import numpy as np
import trimesh
from shapely.geometry import MultiPoint
from shapely.ops import unary_union

from . import lighting, sdk

ALLOWED = {"math", "numpy", "cityagent", "cityagent.sdk", "cityagent.skills", "__future__"}
TOUCH_TOL = 0.25
TRI_BUDGET = {"landmark": 120_000, "base": 6_000}


class CompileError(Exception):
    def __init__(self, stage, msg):
        super().__init__(msg)
        self.stage = stage


def check_imports(src):
    tree = ast.parse(src)
    for node in ast.walk(tree):
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mods = [node.module or ""]
        for m in mods:
            if m not in ALLOWED and not m.startswith("cityagent.skills"):
                raise CompileError("imports", f"line {node.lineno}: import of '{m}' is not allowed "
                                              f"(allowed: cityagent.sdk, cityagent.skills, math, numpy)")
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in {"open", "exec", "eval", "__import__"}:
            raise CompileError("imports", f"line {node.lineno}: call to {node.func.id}() is not allowed")
    names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    for need in ("build_building", "run_tests"):
        if need not in names:
            raise CompileError("imports", f"missing required function {need}()")


def load_module(path):
    spec = importlib.util.spec_from_file_location(f"building_{path.parent.name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def validate(b: sdk.Building):
    if not b.parts:
        raise CompileError("validation", "the building has no parts")
    if b.storey_count < 1:
        raise CompileError("validation", "spec has no storeys")
    for j in b.joints.values():
        for end in (j.parent, j.child):
            if end not in b.parts:
                raise CompileError("validation", f"joint {j.name}: part '{end}' does not exist")
        if j.kind not in ("revolute", "prismatic", "continuous"):
            raise CompileError("validation", f"joint {j.name}: unknown kind {j.kind}")
        if j.kind != "continuous":
            if j.lower is None or j.upper is None:
                raise CompileError("validation", f"joint {j.name}: movable joints need lower and upper limits")
            if not j.upper > j.lower:
                raise CompileError("validation", f"joint {j.name}: zero or negative range")
        if np.linalg.norm(j.axis) < 1e-6:
            raise CompileError("validation", f"joint {j.name}: zero axis")
    for p in b.parts.values():
        if p.parent is not None and p.parent not in b.parts:
            raise CompileError("validation", f"part {p.name}: parent '{p.parent}' does not exist")
        if not np.isfinite(p.mesh.vertices).all():
            raise CompileError("validation", f"part {p.name}: non-finite vertices")


def _pieces(mesh):
    """Bounding boxes of the connected pieces of a mesh (cheap, vertex-welded)."""
    m = trimesh.Trimesh(vertices=mesh.vertices, faces=mesh.faces, process=False)
    m.merge_vertices(digits_vertex=3)
    lab = trimesh.graph.connected_component_labels(m.face_adjacency, node_count=len(m.faces))
    out = []
    tri = m.vertices[m.faces]
    lo, hi = tri.min(axis=1), tri.max(axis=1)
    for k in range(lab.max() + 1):
        s = lab == k
        out.append((lo[s].min(axis=0), hi[s].max(axis=0)))
    return out


def connectivity(b: sdk.Building):
    """A piece is grounded if its box reaches z<=TOUCH_TOL or overlaps a grounded piece."""
    boxes, owner = [], []
    for p in b.parts.values():
        for bb in _pieces(p.mesh):
            boxes.append(bb)
            owner.append(p.name)
    lo = np.array([x[0] for x in boxes]) - TOUCH_TOL
    hi = np.array([x[1] for x in boxes]) + TOUCH_TOL
    n = len(boxes)
    grounded = lo[:, 2] <= 0.0
    # jointed parts are attached through their joint
    jointed = {j.child for j in b.joints.values()}
    for i in range(n):
        if owner[i] in jointed:
            grounded[i] = True
    frontier = list(np.nonzero(grounded)[0])
    while frontier:
        i = frontier.pop()
        hit = np.all((lo <= hi[i]) & (hi >= lo[i]), axis=1) & ~grounded
        idx = np.nonzero(hit)[0]
        grounded[idx] = True
        frontier.extend(idx)
    bad = {}
    for i in np.nonzero(~grounded)[0]:
        bad.setdefault(owner[i], []).append(boxes[i])
    if bad:
        lines = []
        for name, bbs in list(bad.items())[:12]:
            c = np.mean([(a + c_) / 2 for a, c_ in bbs], axis=0)
            lines.append(f"  {name}: {len(bbs)} floating piece(s), e.g. around ({c[0]:.1f}, {c[1]:.1f}, {c[2]:.1f})")
        raise CompileError("connectivity", "floating parts (not touching the ground or any grounded part):\n" + "\n".join(lines))


def plan_polygon(b: sdk.Building):
    polys = []
    for p in b.parts.values():
        tri = p.mesh.vertices[p.mesh.faces][:, :, :2]
        step = max(1, len(tri) // 4000)
        for t in tri[::step]:
            polys.append(MultiPoint(t).convex_hull)
    polys = [q.buffer(0.01) for q in polys if q.geom_type == "Polygon" and q.area > 1e-4]
    return unary_union(polys) if polys else None


def facts_check(b, facts):
    errs = []
    d = facts.get("declared", {})
    top = b.bounds()[1][2]
    if "height_m" in d and abs(top - d["height_m"]) > max(0.06 * d["height_m"], 2.0):
        errs.append(f"declared height {d['height_m']} m but model top is {top:.1f} m")
    if "storeys" in d and b.storey_count != d["storeys"]:
        errs.append(f"declared {d['storeys']} storeys but spec has {b.storey_count}")
    for name in d.get("has_parts", []):
        if not any(k == name or k.startswith(name) for k in b.parts):
            errs.append(f"declared part '{name}' is missing")
    for name in d.get("has_joints", []):
        if name not in b.joints:
            errs.append(f"declared joint '{name}' is missing")
    if errs:
        raise CompileError("tests", "declared facts do not hold:\n  " + "\n  ".join(errs))


def export(b: sdk.Building, out: Path):
    scene = trimesh.Scene()
    movable = {j.child: j for j in b.joints.values()}
    cableway = bool(getattr(b, 'cableway', None))

    clear_parts = set(getattr(b, "transparent_parts", ()))

    def clear_glass(part):
        return part.name in clear_parts or (cableway and part.semantic == "glass")

    def link_origin(name):
        # SDK meshes share one modelling frame. In URDF each fixed accessory
        # inherits its nearest moving parent's frame at the assembled pose.
        seen = set()
        while name is not None and name not in movable:
            if name in seen:
                raise CompileError('export', f'cyclic fixed links at {name}')
            seen.add(name)
            name = b.parts[name].parent
        return np.array(movable[name].origin) if name is not None else np.zeros(3)

    def xyz(values):
        return ' '.join(f'{v:.12g}' for v in values)

    for p in b.parts.values():
        m = p.mesh.copy()
        emission = None
        if cableway and p.semantic == 'sign' and p.name.startswith('cabin_'):
            code = round(255 * lighting.surface_code(b, p))
            emission = lighting.CABIN_LAMP_RGB.get(code)
        if emission is not None:
            rgba = np.r_[np.array(p.color) * 255, 255].astype(np.uint8)
            material = trimesh.visual.material.PBRMaterial(baseColorFactor=rgba, emissiveFactor=emission,
                                                          metallicFactor=0., roughnessFactor=.40)
            m.visual = trimesh.visual.TextureVisuals(material=material)
        elif clear_glass(p):
            rgba = np.r_[np.array(p.color)*255, 58].astype(np.uint8)
            material = trimesh.visual.material.PBRMaterial(baseColorFactor=rgba, alphaMode='BLEND',
                                                          metallicFactor=0., roughnessFactor=.23, doubleSided=True)
            m.visual = trimesh.visual.TextureVisuals(material=material)
        else:
            m.visual = trimesh.visual.ColorVisuals(m, face_colors=np.tile(np.r_[np.array(p.color) * 255, 255].astype(np.uint8), (len(m.faces), 1)))
        scene.add_geometry(m, node_name=p.name, geom_name=p.name)
    (out / "model.glb").write_bytes(scene.export(file_type="glb"))
    mesh_dir = out / "meshes"
    mesh_dir.mkdir(exist_ok=True)
    for old in mesh_dir.glob("*.obj"):
        old.unlink()
    lines = [f'<robot name="{b.id}">']
    for p in b.parts.values():
        p.mesh.export(mesh_dir / f"{p.name}.obj")
        r, g, bl = p.color
        alpha = .23 if clear_glass(p) else 1
        frame = link_origin(p.name)
        lines += [f'  <link name="{p.name}">', "    <visual>"]
        if np.any(frame):
            lines.append(f'      <origin xyz="{xyz(-frame)}"/>')
        lines += [
                  f'      <geometry><mesh filename="meshes/{p.name}.obj"/></geometry>',
                  f'      <material name="{p.name}_mat"><color rgba="{r:.3f} {g:.3f} {bl:.3f} {alpha}"/></material>',
                  "    </visual>", "  </link>"]
    for p in b.parts.values():
        if p.parent is None:
            continue
        j = movable.get(p.name)
        if j:
            lim = "" if j.kind == "continuous" else f'<limit lower="{j.lower}" upper="{j.upper}" effort="1" velocity="1"/>'
            lines += [f'  <joint name="{j.name}" type="{j.kind}">', f'    <parent link="{j.parent}"/><child link="{j.child}"/>',
                      f'    <origin xyz="{xyz(np.asarray(j.origin) - link_origin(j.parent))}"/><axis xyz="{j.axis[0]} {j.axis[1]} {j.axis[2]}"/>{lim}',
                      "  </joint>"]
        else:
            lines += [f'  <joint name="fix_{p.name}" type="fixed"><parent link="{p.parent}"/><child link="{p.name}"/></joint>']
    lines.append("</robot>")
    (out / "model.urdf").write_text("\n".join(lines))


def compile_building(folder, render=False, write=True):
    folder = Path(folder)
    spec = json.loads((folder / "spec.json").read_text())
    facts = json.loads((folder / "facts.json").read_text()) if (folder / "facts.json").exists() else {}
    report = {"id": spec["id"], "status": "error", "stage": None, "errors": [], "warnings": [], "metrics": {}}
    b = None
    try:
        src_path = folder / "building.py"
        if not src_path.exists():
            raise CompileError("imports", "building.py not found")
        if spec.get("tier") == "landmark" and not (folder / "plan.md").exists():
            raise CompileError("imports", "plan.md is missing: write the plan before the program")
        check_imports(src_path.read_text())
        try:
            mod = load_module(src_path)
            b = mod.build_building(spec)
        except CompileError:
            raise
        except Exception:
            raise CompileError("execution", traceback.format_exc(limit=6))
        if not isinstance(b, sdk.Building):
            raise CompileError("execution", "build_building(spec) must return a cityagent.sdk.Building")
        validate(b)
        connectivity(b)
        try:
            mod.run_tests(b)
        except AssertionError as e:
            raise CompileError("tests", f"run_tests failed: {e}\n{traceback.format_exc(limit=3)}")
        except Exception:
            raise CompileError("tests", traceback.format_exc(limit=6))
        facts_check(b, facts)
        # metrics + warnings
        lo, hi = b.bounds()
        tris = b.triangle_count()
        plan = plan_polygon(b)
        fp = b.footprint
        iou = float(plan.intersection(fp).area / plan.union(fp).area) if plan is not None else 0.0
        report["metrics"] = {"triangles": tris, "parts": len(b.parts), "joints": len(b.joints),
                             "height_m": round(float(hi[2]), 2), "spec_height_m": round(b.height, 2),
                             "storeys": b.storey_count, "footprint_iou": round(iou, 3),
                             "bounds": [[round(float(x), 2) for x in lo], [round(float(x), 2) for x in hi]]}
        tier = spec.get("tier", "base")
        budget = spec.get("tri_budget") or TRI_BUDGET.get(tier, 12_000)
        if tris > budget:
            report["warnings"].append(f"{tris} triangles is over the budget of {budget}; use panels instead of boxes/booleans")
        if iou < 0.6:
            report["warnings"].append(f"plan outline matches the map footprint poorly (IoU {iou:.2f})")
        if hi[2] < 0.7 * b.height or hi[2] > 1.45 * b.height:
            report["warnings"].append(f"model top {hi[2]:.1f} m is far from the spec height {b.height:.1f} m")
        if lo[2] < -12:
            report["warnings"].append(f"geometry reaches {lo[2]:.1f} m below the ground line")
        if write:
            try:
                export(b, folder)
            except Exception:
                raise CompileError("export", traceback.format_exc(limit=6))
        report["status"] = "ok"
    except CompileError as e:
        report["stage"] = e.stage
        report["errors"].append(str(e))
    if write:
        (folder / "metrics.json").write_text(json.dumps(report, indent=1))
    if render and b is not None and report["status"] == "ok":
        from .render import render_building
        render_building(b, folder / "preview.png")
    return report, b


def format_report(r):
    out = [f"== {r['id']}: {'COMPILED' if r['status'] == 'ok' else 'FAILED at stage ' + str(r['stage'])}"]
    if r["metrics"]:
        out.append("metrics: " + json.dumps(r["metrics"]))
    for e in r["errors"]:
        out.append("ERROR: " + e)
    for w in r["warnings"]:
        out.append("warning: " + w)
    return "\n".join(out)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ok = True
    for f in args:
        rep, _ = compile_building(f, render="--render" in sys.argv)
        if "--quiet" not in sys.argv or rep["status"] != "ok":
            print(format_report(rep))
        ok &= rep["status"] == "ok"
    sys.exit(0 if ok else 1)
