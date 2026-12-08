"""Stage 4, city assembly: terrain + rivers + roads (deterministic, no LLM) + every building program.

    python -m cityagent.compose            # writes viewer/scene.json + viewer/scene-*.bin

Base buildings use shared recipes. Elevated parts without a host remain visible as drafts.
"""
from __future__ import annotations

import json
from itertools import chain
from pathlib import Path

import numpy as np
import trimesh
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree

from . import bank_infill, chaotianmen, lighting, navigation, quarter_grounds, quarters, river_light, road_traffic, sdk, shoreline, theatre, waterfront
from .compile import compile_building, validate, connectivity
from .skills.district import recipe_district
from .skills.river_quarters import build_frontage
from .stamp import freestanding, recipe_seed
from .ground import CELL, DATA, ROOT

OUT = ROOT / "viewer"
CHUNK = 12 * 1024 * 1024

ROAD_W = {"motorway": 15, "trunk": 14, "primary": 13, "secondary": 10, "tertiary": 8, "unclassified": 6, "residential": 6,
          "motorway_link": 7, "trunk_link": 7, "primary_link": 7, "secondary_link": 6, "tertiary_link": 6, "living_street": 5,
          "service": 4, "pedestrian": 7, "footway": 2.4, "path": 2.0, "steps": 2.6, "cycleway": 2.4, "corridor": 2.4}
ROAD_C = {"pedestrian": (0.74, 0.70, 0.64), "footway": (0.70, 0.67, 0.62), "steps": (0.66, 0.62, 0.56), "path": (0.68, 0.66, 0.6)}
BUILT_BY_AGENTS = {"千厮门大桥", "Dongshuimen Bridge", "千厮门嘉陵江大桥", "Yangtze River Cableway"}


class Bin:
    """Append-only binary store split into chunks the page can fetch."""

    def __init__(self):
        self.chunks = [bytearray()]

    def add(self, arr):
        b = np.ascontiguousarray(arr).tobytes()
        if len(self.chunks[-1]) + len(b) > CHUNK and len(self.chunks[-1]) > 0:
            self.chunks.append(bytearray())
        c = self.chunks[-1]
        while len(c) % 4:
            c.append(0)
        off = len(c)
        c.extend(b)
        return [len(self.chunks) - 1, off, int(np.asarray(arr).size)]

    def write(self):
        for old in OUT.glob("scene-*.bin"):
            old.unlink()
        for i, c in enumerate(self.chunks):
            (OUT / f"scene-{i}.bin").write_bytes(bytes(c))
        return len(self.chunks)


def pack_mesh(store, V, F, C, G=None):
    """Quantise positions to uint16 inside the bbox; colours uint8; glow uint8."""
    V = np.asarray(V, dtype=np.float64)
    lo, hi = V.min(axis=0), V.max(axis=0)
    span = np.maximum(hi - lo, 1e-6)
    q = np.round((V - lo) / span * 65535).astype(np.uint16)
    rgba = np.zeros((len(V), 4), dtype=np.uint8)
    rgba[:, :3] = np.clip(np.asarray(C) * 255, 0, 255).astype(np.uint8)
    if G is not None:
        rgba[:, 3] = np.clip(np.asarray(G) * 255, 0, 255).astype(np.uint8)
    F = np.asarray(F)
    idx = F.astype(np.uint16 if len(V) < 65536 else np.uint32)
    return {"lo": [round(float(x), 3) for x in lo], "span": [round(float(x), 3) for x in span], "nv": int(len(V)), "nt": int(len(F)),
            "pos": store.add(q), "col": store.add(rgba), "idx": store.add(idx), "i32": bool(len(V) >= 65536)}


def weld(parts):
    """parts: [(mesh, color, glow)] -> V, F, C, G with vertices shared inside each part."""
    Vs, Fs, Cs, Gs, n = [], [], [], [], 0
    for m, col, glow in parts:
        m = trimesh.Trimesh(vertices=m.vertices, faces=m.faces, process=False)
        if np.isscalar(glow):
            m.merge_vertices(digits_vertex=3)
            glow = np.full(len(m.vertices), glow)
        Vs.append(m.vertices); Fs.append(m.faces + n)
        Cs.append(np.tile(col, (len(m.vertices), 1))); Gs.append(glow)
        n += len(m.vertices)
    return np.vstack(Vs), np.vstack(Fs), np.vstack(Cs), np.concatenate(Gs)


# ----------------------------------------------------------------------------- terrain

class Ground:
    def __init__(self):
        t = np.load(DATA / "terrain.npz")
        self.gx, self.gy, self.Z, self.level = t["gx"], t["gy"], t["Z"].astype(float), float(t["water_level"])

    def z(self, x, y):
        from scipy.ndimage import map_coordinates
        c = (np.asarray(x, float) - self.gx[0]) / CELL
        r = (np.asarray(y, float) - self.gy[0]) / CELL
        return map_coordinates(self.Z, [np.atleast_1d(r), np.atleast_1d(c)], order=1, mode="nearest")


def terrain_mesh(g: Ground, footprints, ground_lights):
    X, Y = np.meshgrid(g.gx, g.gy)
    built = np.zeros(g.Z.shape, bool)
    for (x, y) in footprints:
        c = int(round((x - g.gx[0]) / CELL)); r = int(round((y - g.gy[0]) / CELL))
        if 0 <= r < built.shape[0] and 0 <= c < built.shape[1]:
            built[r, c] = True
    d = distance_transform_edt(~built) * CELL
    urban = gaussian_filter(np.clip(1 - d / 110.0, 0, 1), 1.2)
    h = g.Z - g.level
    slope = np.hypot(*np.gradient(g.Z, CELL))
    rng = np.random.default_rng(7)
    noise = gaussian_filter(rng.normal(size=g.Z.shape), 1.5)
    green = np.array([0.33, 0.40, 0.29]) + 0.04 * noise[..., None]
    paved = np.array([0.60, 0.59, 0.57]) + 0.02 * noise[..., None]
    bank = np.array([0.62, 0.57, 0.47])
    bed = np.array([0.34, 0.36, 0.30])
    col = green * (1 - urban[..., None]) + paved * urban[..., None]
    wbank = np.clip(1 - (h - 1.0) / 9.0, 0, 1)[..., None] * (1 - 0.6 * urban[..., None])
    col = col * (1 - wbank) + bank * wbank
    from shapely import contains_xy
    park = contains_xy(theatre.site_polygons()["park"], X, Y) & (h > .5)
    leaf = np.array([.385,.455,.322]) + noise[...,None]*.07
    gravel = np.array([.57,.55,.44]) + noise[...,None]*.04
    cover = np.clip((h-3)/9,0,1)[...,None]
    col = np.where(park[...,None], leaf*cover+gravel*(1-cover), col)
    col = np.where((h < 0)[..., None], bed, col)
    col = quarter_grounds.tint(X,Y,col)
    col = col * (1 - 0.25 * np.clip(slope, 0, 1))[..., None]
    V = np.column_stack([X.ravel(), Y.ravel(), g.Z.ravel()])
    nr, nc = g.Z.shape
    i = np.arange(nr * nc).reshape(nr, nc)
    a, b, c_, d_ = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    F = np.vstack([np.column_stack([a, b, c_]), np.column_stack([a, c_, d_])])
    # Soft ground spill is tied to non-elevated fixtures. Keep open river, parks
    # and unlit slopes distinct from the streets at the foot of the buildings.
    light = np.zeros_like(g.Z)
    if len(ground_lights):
        xy = np.asarray(ground_lights)
        c = np.clip(np.rint((xy[:, 0]-g.gx[0])/CELL).astype(int),0,len(g.gx)-1)
        r = np.clip(np.rint((xy[:, 1]-g.gy[0])/CELL).astype(int),0,len(g.gy)-1)
        sources = np.zeros_like(built)
        sources[r,c] = True
        lamp_distance = distance_transform_edt(~sources)*CELL
        light = .078*np.exp(-(lamp_distance/23.)**2) * np.clip((h-1)/6,0,1)
    return V, F, np.clip(col.reshape(-1, 3), 0, 1), light.ravel()


def water_mesh(g: Ground):
    """River surface on the terrain grid. The Jialing is jade green and the Yangtze ochre; at Chaotianmen
    the two run side by side before mixing (the "mandarin-duck hotpot" line).

    The split follows ideal-flow streamlines: solve Laplace's equation for a stream function that is
    0 on the Jiangbei bank, q on the peninsula bank and 1 on the Nan'an bank (q = the Jialing's share of
    the flow). Water with psi < q came down the Jialing. Downstream of the tip the edge is blurred."""
    from scipy import sparse
    from scipy.ndimage import binary_dilation, distance_transform_edt, label
    from scipy.sparse.csgraph import dijkstra
    from scipy.sparse.linalg import spsolve
    Q_JIALING = 0.36
    wet = g.Z < g.level
    X, Y = np.meshgrid(g.gx, g.gy)
    nr, nc = wet.shape

    def cell(x, y):
        return int(round((y - g.gy[0]) / CELL)), int(round((x - g.gx[0]) / CELL))

    lab, _ = label(wet)
    sizes = np.bincount(lab.ravel()); sizes[0] = 0
    river = lab == sizes.argmax()
    land, _ = label(~river)
    banks = {land[cell(-900, 2600)]: 0.0, land[cell(-600, 0)]: Q_JIALING, land[cell(1800, -1200)]: 1.0}
    psi_land = np.full(wet.shape, np.nan)
    for k, v in banks.items():
        psi_land[land == k] = v
    dom = river | (~river & np.isnan(psi_land))          # river plus islands and sandbars
    idx = -np.ones(wet.shape, dtype=np.int64); idx[dom] = np.arange(dom.sum())
    rows, cols, vals, rhs = [], [], [], np.zeros(dom.sum())
    diag = np.zeros(dom.sum())
    rr, cc = np.nonzero(dom)
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        r2, c2 = rr + dr, cc + dc
        ok = (r2 >= 0) & (r2 < nr) & (c2 >= 0) & (c2 < nc)       # outside the grid: zero flux
        i = idx[rr[ok], cc[ok]]
        inside = dom[r2[ok], c2[ok]]
        diag[i] += 1
        rows += list(i[inside]); cols += list(idx[r2[ok][inside], c2[ok][inside]]); vals += [-1.0] * int(inside.sum())
        np.add.at(rhs, i[~inside], psi_land[r2[ok][~inside], c2[ok][~inside]])
    A = sparse.csr_matrix((vals + list(diag), (rows + list(range(len(diag))), cols + list(range(len(diag))))), shape=(len(diag), len(diag)))
    psi = np.full(wet.shape, np.nan); psi[dom] = spsolve(A.tocsc(), rhs)
    # how far downstream of the tip (through the water): blur grows with it
    G = sparse.csr_matrix((np.ones(len(rows)), (rows, cols)), shape=A.shape)
    out_cells = idx[-1, :][dom[-1, :]]
    d_out = dijkstra(G, indices=out_cells, min_only=True) * CELL
    tr, tc = cell(640, 1130)
    near_tip = np.argmin(np.hypot(rr - tr, cc - tc))
    s = np.clip((d_out[near_tip] - d_out) / 2600.0, 0, 1)
    w = 0.004 + 0.30 * s * s
    t_dom = np.clip(0.5 + (psi[dom] - Q_JIALING) / (2 * w), 0, 1)
    t_dom = t_dom * t_dom * (3 - 2 * t_dom)
    t = np.full(wet.shape, 0.1); t[dom] = t_dom           # ponds off the river: green
    near_idx = distance_transform_edt(~(dom | wet), return_distances=False, return_indices=True)
    t = t[near_idx[0], near_idx[1]]                       # extend under the banks
    jialing, yangtze = np.array([0.16, 0.37, 0.38]), np.array([0.53, 0.44, 0.31])
    col = jialing * (1 - t[..., None]) + yangtze * t[..., None]
    near = binary_dilation(wet, iterations=2)
    i = np.arange(nr * nc).reshape(nr, nc)
    use = near[:-1, :-1] | near[:-1, 1:] | near[1:, 1:] | near[1:, :-1]
    a, b, c_, d_ = i[:-1, :-1][use], i[:-1, 1:][use], i[1:, 1:][use], i[1:, :-1][use]
    F = np.vstack([np.column_stack([a, b, c_]), np.column_stack([a, c_, d_])])
    used = np.unique(F)
    remap = np.zeros(nr * nc, dtype=np.int64); remap[used] = np.arange(len(used))
    V = np.column_stack([X.ravel()[used], Y.ravel()[used], np.full(len(used), g.level)])
    return V, remap[F], col.reshape(-1, 3)[used]


# ----------------------------------------------------------------------------- roads

def ribbon(pts, zs, width):
    pts = np.asarray(pts, float)
    d = np.gradient(pts, axis=0)
    n = np.column_stack([-d[:, 1], d[:, 0]])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    L = np.column_stack([pts + n * width / 2, zs]); R = np.column_stack([pts - n * width / 2, zs])
    V = np.vstack([L, R]); k = len(pts)
    F = []
    for i in range(k - 1):
        F += [(i, k + i, k + i + 1), (i, k + i + 1, i + 1)]
    return V, np.asarray(F)


def roads_mesh(g: Ground, ways, built, obstacles, stats, ground_lights, banks, river_lamps, traffic):
    """built: union of the footprints of agent-built crossings; mapped bridge ways inside it are skipped."""
    bounds = box(g.gx[0]+12, g.gy[0]+12, g.gx[-1]-12, g.gy[-1]-12)
    parts = []
    for w in ways:
        if w["id"] in chaotianmen.PIERS or w["id"] in (chaotianmen.SERVICE_LANE, theatre.GANGWAY):
            continue
        if built is not None and w["kind"] in ("road", "rail") and (w["bridge"] or w["kind"] == "rail"):
            mid = LineString(w["pts"]).interpolate(0.5, normalized=True)
            if built.contains(mid):
                continue
        if w["kind"] == "road":
            if w["tunnel"] or w["name"] in BUILT_BY_AGENTS or w["class"] in ("construction", "proposed", "abandoned", "disused", "platform", "elevator"):
                continue
            width = ROAD_W.get(w["class"], 5)
            col = ROAD_C.get(w["class"], (0.27, 0.28, 0.30))
            lift = 0.5
        elif w["kind"] == "rail" and w["class"] in ("monorail", "light_rail") and not w["tunnel"]:
            width, col, lift = 3.0, (0.50, 0.50, 0.52), 9.0
        else:
            continue
        clipped = LineString(w["pts"]).intersection(bounds)
        if w["id"] in theatre.REPLACED:
            clipped = clipped.difference(theatre.WINDOW)
        lines = list(clipped.geoms) if hasattr(clipped, "geoms") else [clipped]
        original = []
        for line in lines:
            if line.geom_type != "LineString" or line.length < 4:
                continue
            walks, rest = banks.split_walk(w, line)
            for walk in walks:
                banks.walk(w, walk, width, obstacles, ground_lights)
            original.extend(rest)
        for line in original:
            if line.geom_type != "LineString" or line.length < 4:
                continue
            name = waterfront.corridor(w)
            if name:
                stats["carriageway_m"][name] = round(stats["carriageway_m"].get(name, 0.) + line.length, 2)
                parts.extend(waterfront.road_parts(g, w, line, obstacles, stats, ground_lights, river_lamps, traffic))
                continue
            lit = w["kind"] == "road" and w["class"] in waterfront.STREET_LAMPS
            if lit or w["id"] in traffic.mapped_ways:
                coords = np.asarray(line.segmentize(6.).coords)
                pts = coords[np.r_[True, np.linalg.norm(np.diff(coords, axis=0), axis=1) > .01]]
            else:
                n = max(int(line.length // 12), 1)
                pts = np.array([line.interpolate(k / n, normalized=True).coords[0] for k in range(n + 1)])
            tz = g.z(pts[:, 0], pts[:, 1])
            if w["bridge"] or w["kind"] == "rail":
                z0, z1 = max(tz[0], g.level + 8), max(tz[-1], g.level + 8)
                zs = np.maximum(np.linspace(z0, z1, len(pts)), tz) + lift
                s = 10 if lit else 5
                for k in range(s, len(pts) - 1, s):          # piers
                    hgt = zs[k] - tz[k]
                    if hgt > 3:
                        p = sdk.box(1.6, 1.6, hgt + 2, (pts[k, 0], pts[k, 1], tz[k] + hgt / 2 - 1))
                        parts.append((p, (0.55, 0.55, 0.55), 0))
            else:
                zs = tz + lift
            tangent = road_traffic.unit(np.gradient(pts, axis=0))
            right = np.column_stack([tangent[:,1],-tangent[:,0]])
            if w["kind"] == "road" and (w["class"] in road_traffic.MAIN | {"residential", "unclassified"} or w["id"] in traffic.mapped_ways):
                # Cover both edges of a hillside carriageway. Vehicles, paint and the deck all
                # use this same surface, including where a street cuts across a steep contour.
                left_edge, right_edge = pts-right*width/2, pts+right*width/2
                zs = np.maximum.reduce([zs,g.z(*left_edge.T)+lift,g.z(*right_edge.T)+lift])
                traffic.add(w, pts, zs, right, width)
                if not w["bridge"]:
                    for xy in (left_edge, right_edge):
                        side = waterfront._strip(np.column_stack((xy,zs)), np.column_stack((xy,g.z(*xy.T)-.32)))
                        parts.append((side,(.48,.46,.42),0))
            V, F = ribbon(pts, zs, width)
            deck = trimesh.Trimesh(V, F, process=False)
            light = 0.
            if lit:
                fixtures, light = waterfront.street_lamps(w, pts, zs, width, obstacles, ground_lights, river_lamps)
                parts.extend(fixtures)
            parts.append((deck, col, light))
            if w["bridge"] or w["kind"] == "rail":
                under = deck.copy()
                under.vertices[:, 2] -= 1.2
                parts.append((under, (0.5, 0.5, 0.5), 0))
    return weld(parts)


# ----------------------------------------------------------------------------- buildings

def absorbed_ids():
    """Base-tier footprints that lie inside a landmark built by an agent (a tower outline mapped
    inside the complex an agent already modelled). They are not built a second time."""
    from shapely import affinity
    lms, base = [], []
    for f in sorted((ROOT / "buildings").iterdir()):
        if not (f / "spec.json").exists():
            continue
        spec = json.loads((f / "spec.json").read_text())
        if spec.get("structure"):
            continue
        ox, oy = spec["site"]["origin"]
        polys = [affinity.translate(sdk._poly(z["polygon"]), ox, oy) for z in spec["massing"]]
        if spec.get("tier") == "landmark":
            lms += [q.buffer(0) for q in polys]
        else:
            base.append((spec["id"], [q.buffer(0) for q in polys]))
    from shapely.strtree import STRtree
    tree = STRtree(lms)
    out = {}
    for bid, polys in base:
        area = sum(q.area for q in polys)
        inside = 0.0
        for q in polys:
            for k in tree.query(q):
                inside += q.intersection(lms[k]).area
        if area > 0 and inside / area > 0.7:
            out[bid] = round(inside / area, 2)
    (DATA / "absorbed.json").write_text(json.dumps(out, indent=0))
    return out


def draft_parts(spec):
    b = sdk.Building(spec)
    import hashlib
    h = (int(hashlib.md5(spec["id"].encode()).hexdigest()[:4], 16) % 100) / 100.0
    wall = np.array([0.66, 0.65, 0.62]) + 0.08 * (h - 0.5)
    for z in b.zones.values():
        if z.height > 0.5:
            b.add(f"draft_{z.name}", sdk.extrude(z.polygon, z.height, z.base), wall)
    return b


def main():
    OUT.mkdir(exist_ok=True)
    g = Ground()
    store = Bin()
    district = json.loads((DATA / "district.json").read_text())
    arche = {}
    for name in ("archetypes.json", "archetypes_banks.json"):
        if (DATA / name).exists():
            arche.update(json.loads((DATA / name).read_text()))
    folders = sorted(p for p in (ROOT / "buildings").iterdir() if (p / "spec.json").exists())
    blds, cents, structures, stats = [], [], [], {"strong": 0, "base": 0, "draft": 0, "failed": []}
    skip = absorbed_ids()
    stats["absorbed"] = len(skip)
    obstacles = []
    fleet = []
    traffic = road_traffic.Traffic()
    terraced = []
    mapped = (json.loads((f / "spec.json").read_text()) for f in folders)
    stats["bank_infill"] = {}
    stats["quarters"] = {}
    for spec in chain(mapped, bank_infill.specs()):
        f = ROOT / "buildings" / spec["id"]
        if spec["id"] in skip:
            continue
        b, stage, rep = None, "draft", None
        style, quarter = None, None
        if (f / "building.py").exists():
            rep, b = compile_building(f, write=False)
            if rep["status"] == "ok":
                stage = "strong" if spec.get("tier") == "landmark" else "base"
            else:
                stats["failed"].append([spec["id"], rep["stage"], rep["errors"][0][:200] if rep["errors"] else ""])
                b = None
        elif spec.get("tier") == "base" and freestanding(spec):
            b = sdk.Building(spec)
            archetype = spec.get("archetype") or (arche.get(b.id) or {}).get("archetype", "generic")
            style, quarter = quarters.frontage(spec, archetype)
            if style:
                build_frontage(b, recipe_seed(b.id), style)
                stats["quarters"][quarter] = stats["quarters"].get(quarter, 0) + 1
            else:
                recipe_district(b, recipe_seed(b.id), archetype)
            validate(b)
            connectivity(b)
            if b.triangle_count() > 6000:
                raise ValueError(f"{b.id}: district recipe exceeds 6000 triangles")
            stage = "base"
        if b is None:
            b = draft_parts(spec)
        stats[stage] += 1
        ox, oy = spec["site"]["origin"]; gz = spec["site"]["ground_z"]
        off = np.array([ox, oy, gz])
        cruise = spec["site"].get("cruise")
        movable = {} if cruise else {j.child: j for j in b.joints.values()}
        static = [(p.mesh, p.color, lighting.surface_code(b, p)) for p in b.parts.values() if p.name not in movable]
        entry = {"id": spec["id"], "name": spec.get("name"), "zh": spec.get("name_zh"), "stage": stage,
                 "o": [round(ox, 2), round(oy, 2), round(gz, 2)], "h": round(float(b.bounds()[1][2]), 1),
                 "lv": b.storey_count, "parts": len(b.parts), "tris": b.triangle_count(), "structure": bool(spec.get("structure")),
                 "arch": spec.get("archetype") or (arche.get(spec["id"]) or {}).get("archetype"),
                 "src": sorted({z.get("height_source", "") for z in spec["massing"]})}
        if quarter:
            entry["quarter"] = quarter
        if b.id == "w230583762":
            entry["lamps"] = lighting.plaza_fixtures(b, off)
        if "bank" in spec:
            bank = spec["bank"]
            stats["bank_infill"][bank] = stats["bank_infill"].get(bank, 0) + 1
            entry["bank"] = bank
            entry["source_height"] = spec["massing"][0]["top"]
        rev = [z.get("revision") for z in spec["massing"] if z.get("revision")]
        if rev:
            entry["rev"] = rev[0][:160]
        if (f / "facts.json").exists():
            try:
                fj = json.loads((f / "facts.json").read_text())
                entry["facts"] = fj.get("facts", [])[:6]; entry["conf"] = fj.get("confidence"); entry["sources"] = fj.get("sources", [])[:4]
            except Exception:
                pass
        if (f / "building.py").exists():
            src = (f / "building.py").read_text()
            import re
            entry["skills"] = sorted(set(re.findall(r"\b(?:skills\.)?((?:add|shape)_[a-z0-9_]+)\(", src)))[:14]
        entry["moving"] = []
        if spec.get("ship"):
            entry["ship"] = True
        if static and cruise:
            V, F, C, G = weld(static)
            route = navigation.route(spec)
            entry["moving"].append({"name": "ship", "kind": "river_route", "origin": off.tolist(), "route": route,
                                    "mesh": pack_mesh(store, V + off, F, C, G)})
            fleet.append((b.id, np.linalg.norm(V[:,:2], axis=1).max(), route["points"]))
        elif static:
            V, F, C, G = weld(static)
            entry["mesh"] = pack_mesh(store, V + off, F, C, G)
            if spec.get("ship"):
                fleet.append((b.id, np.linalg.norm(V[:,:2], axis=1).max(), [[ox,oy]]))
        for name, j in movable.items():
            p = b.parts[name]
            V, F, C, G = weld([(p.mesh, p.color, lighting.surface_code(b, p))])
            entry["moving"].append({"name": name, "kind": j.kind, "origin": [round(float(a + o), 3) for a, o in zip(j.origin, off)],
                                    "axis": list(j.axis), "lo": j.lower, "hi": j.upper, "mesh": pack_mesh(store, V + off, F, C, G)})
        blds.append(entry)
        if spec.get("structure"):
            traffic.bridge(b, spec)
            from shapely import affinity
            structures.append(affinity.translate(Polygon(spec["site"]["footprint"]["outer"]).buffer(14), ox, oy))
        else:
            fp = Polygon(spec["site"]["footprint"]["outer"])
            from shapely import affinity
            obstacles.append(affinity.translate(fp, ox, oy))
            if quarter and style in ("oldstreet","retail","warehouse","temple"):
                terraced.append((obstacles[-1],gz,style))
            for x, y in list(fp.exterior.coords)[::2] + [fp.centroid.coords[0]]:
                cents.append((x + ox, y + oy))
    plaza = json.loads((ROOT / "buildings" / "w230583762" / "spec.json").read_text())
    river_lamps = []
    quay_parts, stats["chaotianmen"] = chaotianmen.build(g, district, plaza, river_lamps)
    quay = pack_mesh(store, *weld(quay_parts))
    obstacle_index = STRtree(obstacles)
    grounds_parts, stats["theatre"], ground_lights, site_signs, theatre_lights = theatre.build(g, district, obstacle_index, river_lamps)
    for building in blds:
        if building["id"] in theatre_lights:
            building["lamps"] = theatre_lights[building["id"]]
    grounds = pack_mesh(store, *weld(grounds_parts))
    V, F, C = water_mesh(g)
    water = pack_mesh(store, V, F, C)
    from shapely.ops import unary_union
    banks = shoreline.Banks(g, district)
    stats["navigation"] = navigation.check_fleet(fleet, banks.water)
    banks.wet_margin(district, obstacle_index)
    road_stats = {"carriageway_m": {}, "trees": 0, "lamps": 0}
    V, F, C, G = roads_mesh(g, district["ways"], unary_union(structures) if structures else None,
                             obstacle_index, road_stats, ground_lights, banks, river_lamps, traffic)
    stats["waterfront"] = road_stats
    roads = pack_mesh(store, V, F, C, road_traffic.street_light(V,G,river_lamps))
    yards, stats["quarter_grounds"] = quarter_grounds.build(g, district["ways"], obstacle_index, terraced, ROAD_W)
    V, F, C, G = weld(traffic.marks()+traffic.street_objects(obstacle_index, g)+yards)
    street_furniture = pack_mesh(store, V,F,C,road_traffic.street_light(V,G,river_lamps))
    lanes = traffic.lanes()
    stats["road_traffic"] = dict(traffic.stats)
    near_lamps = river_lamps + banks.lights
    bank_light = river_light.BankLight(g, banks, near_lamps)
    margins = pack_mesh(store, *weld(banks.finish(bank_light)))
    stats["shoreline"] = banks.stats
    terrain = pack_mesh(store, *banks.terrain(bank_light, *terrain_mesh(g, cents, ground_lights)))
    spill, stats["river_lamps"] = river_light.bake(g, banks, near_lamps, OUT / "river-lamps.png")
    n = store.write()
    scene = {"origin": district["origin"], "water_level": g.level, "chunks": n, "terrain": terrain, "water": water, "roads": roads, "quay": quay,
             "roadTraffic": lanes, "streetSignals": traffic.signals, "streetDetails": street_furniture, "streetSigns": traffic.signs,
             "theatreGrounds": grounds, "theatreSigns": site_signs, "shoreline": margins, "riverLight": spill,
             "stats": {k: v for k, v in stats.items()}, "buildings": blds,
             "tris": int(sum(b["tris"] for b in blds))}
    (OUT / "scene.json").write_text(json.dumps(scene, ensure_ascii=False, separators=(",", ":")))
    print(f"{len(blds)} buildings: strong {stats['strong']}, base {stats['base']}, draft {stats['draft']}, failed {len(stats['failed'])}; "
          f"{scene['tris']:,} building triangles; {n} chunk(s), {sum(len(c) for c in store.chunks) / 1e6:.1f} MB")
    for x in stats["failed"]:
        print("  FAILED", x)


if __name__ == "__main__":
    main()
