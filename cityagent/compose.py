"""Stage 4, city assembly: terrain + rivers + roads (deterministic, no LLM) + every building program.

    python -m cityagent.compose            # writes viewer/scene.json + viewer/scene-*.bin

Base buildings use shared recipes. A final pass fits hillside buildings and stair streets.
"""
from __future__ import annotations

import json
from itertools import chain
from pathlib import Path

import numpy as np
import trimesh
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree

from . import bank_infill, bridge_approaches, chaotianmen, dongshuimen_head, harbour, jiangbei, lighting, navigation, quarter_grounds, quarters, river_light, road_traffic, sdk, shoreline, theatre, waterfront
from .skills import hongya_frontage as hongya, hongya_hillside, qiansimen_landing
from . import jiefangbei, liziba, peninsula_banks, peoples_square, rail_transit, river_edge, river_islands, river_landings, road_bridges, road_details, road_graph, streets
from .compile import compile_building, validate, connectivity
from .skills.district import recipe_district
from .skills.river_quarters import build_frontage
from .stamp import freestanding, recipe_seed
from .ground import CELL, DATA, ROOT

OUT = ROOT / "viewer"
CHUNK = 12 * 1024 * 1024

ROAD_W = road_graph.WIDTH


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
    step = float(g.gx[1] - g.gx[0])
    built = np.zeros(g.Z.shape, bool)
    for (x, y) in footprints:
        c = int(round((x - g.gx[0]) / step)); r = int(round((y - g.gy[0]) / step))
        if 0 <= r < built.shape[0] and 0 <= c < built.shape[1]:
            built[r, c] = True
    d = distance_transform_edt(~built) * step
    urban = gaussian_filter(np.clip(1 - d / 110.0, 0, 1), 1.2)
    h = g.Z - g.level
    slope = np.hypot(*np.gradient(g.Z, step))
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
        c = np.clip(np.rint((xy[:, 0]-g.gx[0])/step).astype(int),0,len(g.gx)-1)
        r = np.clip(np.rint((xy[:, 1]-g.gy[0])/step).astype(int),0,len(g.gy)-1)
        sources = np.zeros_like(built)
        sources[r,c] = True
        lamp_distance = distance_transform_edt(~sources)*step
        light = .078*np.exp(-(lamp_distance/23.)**2) * np.clip((h-1)/6,0,1)
    return V, F, np.clip(col.reshape(-1, 3), 0, 1), light.ravel()


def water_mesh(g: Ground):
    """River surface on the terrain grid. The Jialing is jade green and the Yangtze ochre; at Chaotianmen
    the two run side by side before mixing (the "mandarin-duck hotpot" line).

    The split follows ideal-flow streamlines: solve Laplace's equation for a stream function that is
    0 on the Jiangbei bank, q on the peninsula bank and 1 on the Nan'an bank (q = the Jialing's share of
    the flow). Water with psi < q came down the Jialing. Downstream of the tip the edge is blurred."""
    from scipy import sparse
    from scipy.ndimage import label
    from scipy.sparse.csgraph import dijkstra
    from scipy.sparse.linalg import spsolve
    Q_JIALING = 0.36
    wet = g.Z < g.level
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
    return water_surface(g, wet, col)


def water_surface(g, wet, col):
    X, Y = np.meshgrid(g.gx, g.gy)
    nr, nc = wet.shape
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


def railway_parts(g, ways, rail_decks):
    """Cut only the portion of a rail way already modelled on a rail bridge."""
    bounds = box(g.gx[0],g.gy[0],g.gx[-1],g.gy[-1])
    parts = []
    for w in ways:
        if w["id"] in rail_transit.MONORAIL_IDS or w["kind"] != "rail" or w["class"] not in ("monorail","light_rail") or w["tunnel"]:
            continue
        path = LineString(w["pts"]).intersection(bounds)
        if w["bridge"]:
            path = path.difference(rail_decks)
        for line in road_graph.lines(path):
            coords = np.asarray(line.segmentize(7.).coords)
            pts = coords[np.r_[True,np.linalg.norm(np.diff(coords,axis=0),axis=1)>.01]]
            if len(pts)<2:
                continue
            tz = theatre.ground_height(g,pts)
            along = road_graph.stations(pts)
            ends = np.maximum(tz[[0,-1]],g.level+8)
            z = np.maximum(tz,np.interp(along,along[[0,-1]],ends))+9.
            v,f = ribbon(pts,z,3.)
            for dz,color in [(0.,(.50,.50,.52)),(-1.2,(.47,.47,.49))]:
                parts.append((sdk.mesh_from(v+[0,0,dz],f),color,0))
            for i in np.searchsorted(along,np.arange(28.,along[-1]-4,42.)):
                h = z[i]-tz[i]
                parts.append((sdk.box(1.6,1.6,h+1,(*pts[i],tz[i]+(h-1)/2)),(.53,.53,.52),0))
    return parts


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


def cable_assemblies(b):
    """Partition the complete car assemblies by rigid body and glazing material."""
    cars = b.cableway['cars']
    result = {name: {} for name in cars}
    owners = {}
    for part in b.parts.values():
        # Parts are inserted after their parent by the landmark builder.
        car, group = owners.get(part.parent, (None, None))
        if part.name in cars:
            car = group = part.name
        elif car and part.name in cars[car]['groups']:
            group = part.name
        if car:
            owners[part.name] = (car, group)
            key = (group, part.semantic == 'glass')
            result[car].setdefault(key, []).append((part.mesh, part.color, lighting.surface_code(b, part)))
    return result, owners


def pack_cableway(b, entry, assemblies, store, offset):
    """Keep each accessory on its own moving parent and export the surveyed plan with its modelled sag."""
    rig = b.cableway
    route = np.array(rig['path']); route[:, 1:] += offset
    entry['cableway'] = {k: rig[k] for k in ('direction', 'travel', 'dwell', 'ramp')}
    if 'lighting' in rig:
        entry['cableway']['lighting'] = dict(rig['lighting'], emission=lighting.CABIN_LAMP_RGB)
    entry['cableway']['path'] = route.round(5).tolist()
    for name, parts in assemblies.items():
        info = rig['cars'][name]
        origin = np.asarray(b.joints[name+'_run'].origin) + offset
        car = dict(name=name, kind='cable_route', origin=origin.round(5).tolist(), lateral=info['lateral'],
                   restPitch=info['restPitch'], pieces=[])
        for (group, glass), material_parts in parts.items():
            v, f, colors, codes = weld(material_parts)
            mesh = pack_mesh(store, v + offset, f, colors, codes)
            if group == name and not glass:
                car['mesh'] = mesh
            else:
                motion = info['groups'].get(group, {'role':'body'})
                car['pieces'].append(dict(**motion, glass=glass, mesh=mesh))
        entry['moving'].append(car)


def main():
    OUT.mkdir(exist_ok=True)
    g = Ground()
    store = Bin()
    district = json.loads((DATA / "district.json").read_text())
    shopping_square = jiefangbei.Layout(g, district["ways"])
    railways = {w["id"]: w for w in district["ways"] if w["kind"] == "rail"}
    west = liziba.WestDistrict(g)
    monorail = rail_transit.LineTwo(railways,west.gx[0],west.data["tracks"])
    west.clear_track(monorail)
    arche = {}
    for name in ("archetypes.json", "archetypes_banks.json"):
        if (DATA / name).exists():
            arche.update(json.loads((DATA / name).read_text()))
    folders = sorted(p for p in (ROOT / "buildings").iterdir() if (p / "spec.json").exists())
    building_openings = []
    material_layers = []
    blds, cents, structures, stats = [], [], [], {"strong": 0, "base": 0, "draft": 0, "failed": []}
    skip = absorbed_ids()
    stats["absorbed"] = len(skip)
    obstacles = []
    bluff_footings = []
    fleet = []
    traffic = road_traffic.Traffic()
    bridges = road_bridges.Bridges()
    terraced = []
    mapped = (json.loads((f / "spec.json").read_text()) for f in folders)
    stats["bank_infill"] = {}
    stats["quarters"] = {}
    port = harbour.plan(*chaotianmen.shore_samples(g,district),district,g.level)
    moorings = port[1]
    for spec in chain(mapped, bank_infill.specs(), west.buildings(), (m.spec for m in moorings.values())):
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
        elif spec["id"] in moorings:
            b = harbour.build(moorings[spec["id"]])
            validate(b)
            connectivity(b)
            stage = "base"
        elif spec.get("tier") == "base" and freestanding(spec):
            b = sdk.Building(spec)
            archetype = spec.get("archetype") or (arche.get(b.id) or {}).get("archetype", "generic")
            style, quarter = quarters.frontage(spec, archetype)
            if style:
                build_frontage(b, recipe_seed(b.id), style)
                stats["quarters"][quarter] = stats["quarters"].get(quarter, 0) + 1
            else:
                recipe_district(b, recipe_seed(b.id), archetype)
            if b.id in jiefangbei.SHOPS:
                jiefangbei.dress_frontage(b, shopping_square)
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
        for opening in getattr(b, "terrain_openings", ()):
            building_openings.append(Polygon(np.asarray(opening) + off[:2]))
        cruise = spec["site"].get("cruise")
        cable = getattr(b, "cableway", None)
        assemblies, cable_parts = cable_assemblies(b) if cable else ({}, {})
        movable = {} if cruise or cable else {j.child: j for j in b.joints.values()}
        # Bridge-local preview trains are replaced by the connected Line 6 service.
        # On other bridges the windows and livery travel with the original joint.
        train_parts = [p for p in b.parts.values() if p.parent == "metro_train"]
        moving_parts = {p.name for p in train_parts}
        if b.id in rail_transit.BRIDGES:
            movable.pop("metro_train", None)
            moving_parts.add("metro_train")
        daylight_parts = getattr(b, "daylight_parts", ())
        clear_parts = getattr(b, "transparent_parts", ())
        excluded_parts = set(movable).union(cable_parts, moving_parts, daylight_parts, clear_parts)
        static = [(p.mesh, p.color, lighting.surface_code(b, p)) for p in b.parts.values() if p.name not in excluded_parts]
        entry = {"id": spec["id"], "name": spec.get("name"), "zh": spec.get("name_zh"), "stage": stage,
                 "o": [round(ox, 2), round(oy, 2), round(gz, 2)], "h": round(float(b.bounds()[1][2]), 1),
                 "lv": b.storey_count, "parts": len(b.parts), "tris": b.triangle_count(), "structure": bool(spec.get("structure")),
                 "arch": spec.get("archetype") or (arche.get(spec["id"]) or {}).get("archetype"),
                 "src": sorted({z.get("height_source", "") for z in spec["massing"]})}
        if b.id in moorings:
            entry["facts"] = ["靠泊在朝天门浮动码头，船型、尺度和停靠位置为场景布置。"]
        if "courtyard_grade" in spec["site"]:
            entry["tallestHall"] = round(max(z.height for z in b.zones.values()), 1)
        if hasattr(b, "span_count"):
            entry["spanCount"] = b.span_count
            path = spec["site"]["path"]
            entry["deckLine"] = [(np.asarray(point[:3]) + off).round(3).tolist()
                                 for point in (path[0], path[-1])]
        if hasattr(b, 'facade_levels'):
            entry['facadeLevels'] = list(b.facade_levels)
        for key, names in (("daylightMesh", daylight_parts), ("transparentMesh", clear_parts)):
            if names:
                parts = [b.parts[name] for name in names]
                material_layers.append((entry, key, off, [
                    (p.mesh, p.color, lighting.surface_code(b, p)) for p in parts
                ]))
        if getattr(b, "displays", None):
            entry["displays"] = [dict(s, at=(np.array(s["at"])+off).round(4).tolist()) for s in b.displays]
        if hasattr(b, 'lettering'):
            entry['lettering'] = [dict(s, at=(np.array(s['at'])+off).round(5).tolist()) for s in b.lettering]
        if hasattr(b, "facade_lamps"):
            entry["lamps"] = [[*(off+lamp[:3]),lamp[3]] for lamp in b.facade_lamps]
        if hasattr(b, 'platform_lamps'):
            entry['platformLighting'] = True
            entry['lamps'] = [[*(off+lamp[:3]),lamp[3]] for lamp in b.platform_lamps]
        if quarter:
            entry["quarter"] = quarter
        if b.id == "w230583762":
            entry["lamps"] = lighting.plaza_fixtures(b, off)
        if "bank" in spec:
            bank = spec["bank"]
            stats["bank_infill"][bank] = stats["bank_infill"].get(bank, 0) + 1
            entry["bank"] = bank
            if "outline_source" in spec:
                entry["outline_source"] = spec["outline_source"]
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
            if hasattr(b, 'window_bays'):
                coordinates = [b.window_bays.get(tuple(p), (0, 0, 0)) for p in V.round(3)]
                entry['windowBays'] = store.add(np.asarray(coordinates, dtype=np.uint16))
            V = V + off
            if b.id in rail_transit.PASSAGES:
                V,F,C,G = monorail.open_passage(spec["site"],V,F,C,G)
            entry["mesh"] = pack_mesh(store, V, F, C, G)
            if spec.get("ship"):
                fleet.append((b.id, np.linalg.norm(V[:,:2] - off[:2], axis=1).max(), [[ox,oy]]))
        if cable:
            pack_cableway(b, entry, assemblies, store, off)
        for name, j in movable.items():
            p = b.parts[name]
            pieces = [p] + (train_parts if name == "metro_train" else [])
            V, F, C, G = weld([(part.mesh, part.color, lighting.surface_code(b, part)) for part in pieces])
            entry["moving"].append({"name": name, "kind": j.kind, "origin": [round(float(a + o), 3) for a, o in zip(j.origin, off)],
                                    "axis": list(j.axis), "lo": j.lower, "hi": j.upper, "mesh": pack_mesh(store, V + off, F, C, G)})
        blds.append(entry)
        if spec.get("structure"):
            bridges.add(b,spec)
            if b.id in {"qiansimen_bridge","dongshuimen_bridge","chaotianmen_bridge","nanjimen_bridge"}:
                path = np.asarray(spec["site"]["path"])[:,:2] + [ox,oy]
                structures.append(LineString(path).buffer(16.,cap_style="flat"))
        else:
            # The guild's surveyed precinct includes public paths and open courtyards.
            footprints = ([z.polygon for z in b.zones.values()] if "courtyard_grade" in spec["site"]
                          else [Polygon(spec["site"]["footprint"]["outer"])])
            from shapely import affinity
            u, v = hongya_hillside.local(np.array([ox, oy]))
            for fp in footprints:
                world_fp = affinity.translate(fp, ox, oy)
                obstacles.append(world_fp)
                if -335 < u < -73 and -42 < v < 51:
                    bluff_footings.append((world_fp, gz))
                if quarter and style in ("oldstreet","retail","warehouse","temple"):
                    terraced.append((world_fp, gz, style))
                for x, y in list(fp.exterior.coords)[::2] + [fp.centroid.coords[0]]:
                    cents.append((x + ox, y + oy))
    plaza = json.loads((ROOT / "buildings" / "w230583762" / "spec.json").read_text())
    river_lamps = []
    access = []
    reaches = peninsula_banks.layout(g, district)
    quay_parts, stats["chaotianmen"] = chaotianmen.build(g, district, plaza, river_lamps,access,port)
    quay = pack_mesh(store, *weld(quay_parts))
    obstacle_index = STRtree(obstacles)
    grounds_parts, stats["theatre"], ground_lights, site_signs, theatre_lights = theatre.build(g, district, obstacle_index, river_lamps)
    for building in blds:
        if building["id"] in theatre_lights:
            building["lamps"] = theatre_lights[building["id"]]
    grounds = pack_mesh(store, *weld(grounds_parts))
    V, F, C = water_mesh(g)
    wv, wf, wc = water_surface(west, west.Z < west.level,
                               np.broadcast_to([.16,.37,.38], (*west.Z.shape,3)))
    water = pack_mesh(store, np.vstack([V,wv]), np.vstack([F,wf+len(V)]), np.vstack([C,wc]))
    from shapely.ops import unary_union
    banks = shoreline.Banks(g, district, obstacles, [r.protected for r in reaches.values()])
    islets, mark = river_islands.load(g, district)
    # Include the full mapped shorelines and the cobble toes in the swept-hull check.
    emerged = unary_union([isle.land.buffer(1.8) for isle in islets])
    stats["navigation"] = navigation.check_fleet(fleet, banks.water.difference(emerged))
    banks.wet_margin(district, obstacle_index)
    road_stats = {"carriageway_m": {}, "trees": 0, "lamps": 0}
    civic_layout = peoples_square.Layout()
    civic_layout.grade(g)
    shopping_square.grade(g)

    def tunnel_cover(p):
        civic_layout.limit_tunnels(p)
        shopping_square.limit_tunnels(p)

    network = road_graph.RoadGraph(g,bridges,port_access=access,tunnel_cover=tunnel_cover,profile_limit=monorail.limit_roads)
    shopping_parts, stats["jiefangbei"], shopping_lamps, shopping_signs, _ = jiefangbei.build(
        g, shopping_square, network, obstacle_index
    )
    ground_lights.extend(shopping_lamps)
    civic, stats["peoples_square"], civic_lamps, civic_signs = peoples_square.build(g,civic_layout,network,obstacle_index)
    civic_grounds = pack_mesh(store,*weld(civic))
    ground_lights.extend(civic_lamps)
    walks, quay_cuts, stats["quay_walks"], walk_lamps = peninsula_banks.build(g, reaches, network, river_lamps)
    ground_lights.extend(walk_lamps)
    building_openings.extend(quay_cuts)
    boarding, berth_sign, stats["river_landings"], dock_lines = river_landings.build(g, network, banks, fleet)
    parts,cuts = streets.assemble(g,network,obstacle_index,road_stats,ground_lights,river_lamps,banks,traffic,monorail.fixture_ceiling,shopping_square)
    north_streets, north_lamps, stats["jiangbei_streets"] = jiangbei.build(g, network, obstacle_index, river_lamps)
    parts.extend(north_streets)
    ground_lights.extend(north_lamps)
    paving_tiles = traffic.crossings(obstacle_index, river_lamps, monorail.fixture_ceiling)
    parts.extend(hongya.viaduct_supports(g))
    parts.extend(railway_parts(g,district["ways"],unary_union(structures)))
    V,F,C,G = weld(parts)
    stats["road_network"] = dict(network.stats)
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
    boarding_parts = [(sdk.merge(group),sdk.hex_color(color),emit) for (color,emit),group in boarding.items()]
    bv,bf,bc,be = weld(boarding_parts)
    boarding_mesh = pack_mesh(store,bv,bf,bc,np.maximum(be,bank_light.sample(bv)))
    shingle, banks.stats["gravel_bars"] = river_edge.shingle(banks,west,obstacle_index,dock_lines,network.profiles)
    sv,sf,sc,se = shingle
    gravel_mesh = pack_mesh(store,sv,sf,sc,np.maximum(se,bank_light.sample(sv)))
    stats["shoreline"] = banks.stats
    terrain_data = banks.terrain(bank_light, *terrain_mesh(g, cents, ground_lights))
    terrain_data = road_details.grade_terrain(g,terrain_data,network.profiles)
    terrain_data = monorail.cut_ground(terrain_data)
    terrain_data = river_islands.cover_old_dem(terrain_data, islets, banks.channel)
    gate_layers, stats["dongshuimen_head"], gate_signs, gate_cuts, park_terrain = dongshuimen_head.build(
        g, terrain_data, network, obstacle_index)
    building_openings.extend(gate_cuts)
    bridgehead, screens, work_cut, stats["qiansimen_landing"], portal_signs, landing_lamps = qiansimen_landing.build(g, terrain_data, network)
    building_openings.append(work_cut)
    traffic.signs.extend(portal_signs)
    hongya_grounds = {}
    cliff_access = next(p for p in network.profiles if p.way["id"] == 809713506)
    cliff_cut, cliff, cliff_detail, falls = hongya.ravine(g, terrain_data, hongya_grounds, cliff_access)
    hillside_cut, hillside, hill_detail, walk_lamps = hongya_hillside.build(
        g, terrain_data, network, obstacle_index, bluff_footings, cliff_cut, building_openings, hongya_grounds)
    hongya_grounds.update({"cliff": pack_mesh(store,*cliff), "hillside": pack_mesh(store,*hillside),
                     "details": pack_mesh(store,*weld(cliff_detail + hill_detail)), "walkLamps": walk_lamps + hongya_grounds.pop("courtLamps"),
                     "water": pack_mesh(store,*falls)})
    building_openings.extend([cliff_cut, hillside_cut, shopping_square.domain.buffer(-.04)])
    west_roads, west_profiles = west.streets(monorail)
    rail_site = json.loads((ROOT / "buildings/nanjimen_bridge/spec.json").read_text())["site"]
    heads, head_signs, rail_cuts, local_joints, transitions = bridge_approaches.build(
        g, bridges, network, west, west_profiles, rail_site, railways, river_lamps, terrain_data)
    building_openings.extend(rail_cuts)
    v,f,c,glow = road_details.cut_terrain(terrain_data,cuts + building_openings)
    pv,pf,pc,pg = park_terrain
    terrain = pack_mesh(store,np.vstack([v,pv]),np.vstack([f,pf+len(v)]),np.vstack([c,pc]),np.r_[glow,pg])
    spill, stats["river_lamps"] = river_light.bake(g, banks, near_lamps, OUT / "river-lamps.png")
    island_meshes, beacon = river_islands.build(islets, mark, bank_light, lambda *a: pack_mesh(store, *a))
    shallows = river_islands.bake_shallows(islets, OUT / "river-islands.png")
    shallows["beacon"] = beacon
    rail = rail_transit.build(monorail,rail_transit.line_six(railways),west,[*network.profiles,*west_profiles],lambda parts: pack_mesh(store,*weld(parts)))
    west_land = west.tint_slopes(terrain_mesh(west,cents,[]))
    west_land = road_details.cut_terrain(west_land,west.approach_cuts)
    west_terrain = pack_mesh(store,*west_land)
    # Only the retaining courses crossing the datum contribute to the mainland edge.
    # Boat hulls and pontoon fenders are free-standing objects on the water.
    masonry = {sdk.hex_color(c) for c in ("#8b816e", peninsula_banks.WET, peninsula_banks.JOINT)}
    edges = [(v,f), (pv,pf), west_land[:2], *((i.vertices,i.faces) for i in islets)]
    edges.extend((m.vertices,m.faces) for m,color,_ in [*quay_parts,*walks] if tuple(color) in masonry)
    river_edge_map = river_edge.bake(g.level,edges,OUT / "river-edge.png")
    west_streets = pack_mesh(store, *weld(west_roads.parts()+west.surroundings(monorail).parts()))
    for entry, key, origin, parts in material_layers:
        vertices, faces, colours, codes = weld(parts)
        entry[key] = pack_mesh(store, vertices + origin, faces, colours, codes)
    shopping_grounds = pack_mesh(store, *weld(shopping_parts))
    quay_walks = pack_mesh(store, *weld(walks))
    gate = {key: pack_mesh(store, *weld(parts)) for key, parts in gate_layers.items()}
    landing = pack_mesh(store, *weld(bridgehead))
    landing_glass = pack_mesh(store, *weld(screens))
    approaches = []
    for info,parts,pavement in heads:
        entry = dict(info,mesh=pack_mesh(store,*weld(parts)))
        if pavement is not None:
            entry["pavementLight"] = pack_mesh(store,*pavement)
        approaches.append(entry)
    joints = [pack_mesh(store,*weld(parts)) for parts in local_joints]
    stats["bridge_approaches"] = {"banks": len(heads), "street_transitions": transitions}
    street_paving = []
    for parts in paving_tiles:
        if parts:
            v, f, colors, codes = weld(parts)
            street_paving.append(pack_mesh(store, v, f, colors, road_traffic.street_light(v, codes, river_lamps)))
    n = store.write()
    scene = {"origin": district["origin"], "water_level": g.level, "chunks": n, "terrain": terrain, "water": water, "roads": roads, "quay": quay, "quayWalks": quay_walks,
             "bridgeApproaches": approaches, "bridgeJoints": joints, "bridgeSigns": head_signs,
             "qiansimenLanding": landing, "qiansimenScreens": landing_glass, "qiansimenLamps": landing_lamps,
             "dongshuimenHead": gate, "dongshuimenSigns": gate_signs,
             "railTransit": rail, "lizibaTerrain": west_terrain, "lizibaStreets": west_streets,
             "streetPaving": street_paving, "roadTraffic": lanes, "streetSignals": traffic.signals, "streetDetails": street_furniture, "streetSigns": traffic.signs,
             "theatreGrounds": grounds, "theatreSigns": site_signs, "peoplesSquare": civic_grounds, "squareSigns": civic_signs, "jiefangbeiGrounds": shopping_grounds, "jiefangbeiSigns": shopping_signs, "shoreline": margins, "riverLight": spill,
             "riverEdge": river_edge_map, "gravelBars": gravel_mesh,
             "riverLandings": {"mesh": boarding_mesh, "sign": berth_sign},
             "riverIslands": island_meshes, "islandWater": shallows, "hongyaRavine": hongya_grounds,
             "stats": {k: v for k, v in stats.items()}, "buildings": blds,
             "tris": int(sum(b["tris"] for b in blds))}
    from . import relief, street_fit
    relief.finish(scene, OUT)
    street_fit.finish(scene, OUT)
    (OUT / "scene.json").write_text(json.dumps(scene, ensure_ascii=False, separators=(",", ":")))
    from .overview import write_overview
    write_overview(OUT)
    print(f"{len(blds)} buildings: strong {stats['strong']}, base {stats['base']}, draft {stats['draft']}, failed {len(stats['failed'])}; "
          f"{scene['tris']:,} building triangles; {n} chunk(s), {sum(len(c) for c in store.chunks) / 1e6:.1f} MB")
    for x in stats["failed"]:
        print("  FAILED", x)


if __name__ == "__main__":
    main()
