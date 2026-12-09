"""Hierarchical building SDK (after "Building New York City with Agents", arXiv 2612.07444).

Levels
  L0 site      footprint + local frame            (fixed by spec.json)
  L1 massing   zones: polygon + base/top heights  (fixed by spec.json)
  L2 storeys   floor bands per zone               (fixed by spec.json)
  L3 facade    how each zone's walls are divided  (written by the agent)
  L4 elements  crowns, canopies, balconies, ...    (written by the agent / skills)
  L5 shapes    primitive solids                   (this file)

Frame: metres, x east, y north, z up. z=0 is the building's ground line.
Geometry kernel: numpy + trimesh + manifold3d + shapely only.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import trimesh
from shapely import affinity
from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

# --------------------------------------------------------------------------- L5 shapes


def _col(c):
    c = np.asarray(c, dtype=float).ravel()
    if c.max() > 1.0:
        c = c / 255.0
    return tuple(float(x) for x in c[:3])


def hex_color(s: str):
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def box(sx, sy, sz, center=(0, 0, 0)):
    """Axis-aligned box of size (sx, sy, sz) centred at `center`."""
    m = trimesh.creation.box(extents=(sx, sy, sz))
    m.apply_translation(center)
    return m


def cylinder(radius, height, sections=24, base=(0, 0, 0)):
    """Vertical cylinder standing on `base`."""
    m = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    m.apply_translation((base[0], base[1], base[2] + height / 2))
    return m


def cone(radius, height, sections=24, base=(0, 0, 0)):
    m = trimesh.creation.cone(radius=radius, height=height, sections=sections)
    m.apply_translation(base)
    return m


def sphere(radius, center=(0, 0, 0), subdivisions=2):
    m = trimesh.creation.icosphere(subdivisions=subdivisions, radius=radius)
    m.apply_translation(center)
    return m


def dome(radius, height=None, sections=24, base=(0, 0, 0)):
    """Half ellipsoid standing on `base`."""
    height = radius if height is None else height
    pts = [(radius * math.cos(a), height * math.sin(a)) for a in np.linspace(0, math.pi / 2, 9)]
    return revolve([(0, 0)] + pts[:-1] + [(0, height)], sections=sections, base=base)


def _as_polys(poly):
    if isinstance(poly, (list, tuple, np.ndarray)):
        poly = Polygon(poly)
    if isinstance(poly, MultiPolygon):
        return [p for p in poly.geoms if p.area > 0.05]
    if poly.geom_type == "GeometryCollection":
        return [p for p in poly.geoms if p.geom_type == "Polygon" and p.area > 0.05]
    return [poly] if poly.area > 0.05 else []


def extrude(poly, height, z=0.0):
    """Extrude a shapely polygon (or list of xy points) upward from z by height."""
    out = []
    for p in _as_polys(poly):
        if not p.is_valid:
            p = p.buffer(0)
            if p.geom_type != "Polygon":
                out += [extrude(q, height, z) for q in _as_polys(p)]
                continue
        m = trimesh.creation.extrude_polygon(p, height)
        m.apply_translation((0, 0, z))
        out.append(m)
    if not out:
        raise ValueError("extrude: empty polygon")
    return trimesh.util.concatenate(out) if len(out) > 1 else out[0]


def loft(sections):
    """Loft through [(polygon_or_points, z), ...]. All rings need the same vertex
    count and winding; use `ring()` / `resample_ring()` to make matching rings."""
    rings = []
    for pts, z in sections:
        if isinstance(pts, Polygon):
            pts = list(pts.exterior.coords)[:-1]
        pts = np.asarray(pts, dtype=float)[:, :2]
        if Polygon(pts).exterior.is_ccw is False:
            pts = pts[::-1]
        rings.append(np.column_stack([pts, np.full(len(pts), z)]))
    n = len(rings[0])
    if any(len(r) != n for r in rings):
        raise ValueError("loft: all sections need the same number of points")
    verts = np.vstack(rings)
    faces = []
    for k in range(len(rings) - 1):
        a, b = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces += [(a + i, a + j, b + j), (a + i, b + j, b + i)]
    for k, flip in ((0, True), (len(rings) - 1, False)):
        tri = trimesh.creation.triangulate_polygon(Polygon(rings[k][:, :2]))
        v2, f2 = tri
        # map triangulated verts back onto ring indices
        idx = [int(np.argmin(np.linalg.norm(rings[k][:, :2] - p, axis=1))) + k * n for p in v2]
        for f in f2:
            t = [idx[f[0]], idx[f[1]], idx[f[2]]]
            faces.append(t[::-1] if flip else t)
    m = trimesh.Trimesh(vertices=verts, faces=np.asarray(faces), process=True)
    m.fix_normals()
    return m


def ring(radius_x, radius_y=None, n=32, center=(0, 0), rotation=0.0, power=2.0):
    """Closed xy ring of n points. power=2 ellipse, larger -> rounded rectangle."""
    radius_y = radius_x if radius_y is None else radius_y
    out = []
    for a in np.linspace(0, 2 * math.pi, n, endpoint=False):
        c, s = math.cos(a), math.sin(a)
        x = radius_x * np.sign(c) * abs(c) ** (2 / power)
        y = radius_y * np.sign(s) * abs(s) ** (2 / power)
        xr = x * math.cos(rotation) - y * math.sin(rotation)
        yr = x * math.sin(rotation) + y * math.cos(rotation)
        out.append((center[0] + xr, center[1] + yr))
    return out


def resample_ring(poly, n=48):
    """n points evenly spaced along a polygon outline (for loft sections)."""
    if not isinstance(poly, Polygon):
        poly = Polygon(poly)
    ext = poly.exterior
    if not ext.is_ccw:
        ext = type(ext)(list(ext.coords)[::-1])
    return [ext.interpolate(t, normalized=True).coords[0] for t in np.linspace(0, 1, n, endpoint=False)]


def revolve(profile, sections=24, base=(0, 0, 0)):
    """Revolve a (radius, z) profile around the vertical axis."""
    m = trimesh.creation.revolve(np.asarray(profile, dtype=float), sections=sections)
    m.apply_translation(base)
    m.fix_normals()
    return m


def tube(path, radius, sections=8):
    """Round bar following a 3D polyline (cables, rails, struts)."""
    path = np.asarray(path, dtype=float)
    segs = []
    for a, b in zip(path[:-1], path[1:]):
        if np.linalg.norm(b - a) < 1e-6:
            continue
        segs.append(trimesh.creation.cylinder(radius=radius, segment=np.array([a, b]), sections=sections))
    return trimesh.util.concatenate(segs)


def beam(p0, p1, width, depth=None):
    """Rectangular bar from p0 to p1."""
    depth = width if depth is None else depth
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float)
    d = p1 - p0
    L = float(np.linalg.norm(d))
    m = trimesh.creation.box(extents=(width, depth, L))
    T = trimesh.geometry.align_vectors([0, 0, 1], d / L)
    m.apply_transform(T)
    m.apply_translation((p0 + p1) / 2)
    return m


def hip_roof(poly, height, z=0.0, overhang=0.0, ridge_inset=None):
    """Hipped / pyramidal roof over a polygon: lofts the outline to a shrunken copy."""
    if not isinstance(poly, Polygon):
        poly = Polygon(poly)
    outer = poly.buffer(overhang, join_style=2) if overhang else poly
    mrr = outer.minimum_rotated_rectangle
    c = list(mrr.exterior.coords)
    short = min(math.dist(c[0], c[1]), math.dist(c[1], c[2]))
    inset = short * 0.48 if ridge_inset is None else ridge_inset
    inner = outer.buffer(-inset, join_style=2)
    if inner.is_empty or inner.area < 0.05:
        inner = outer.centroid.buffer(0.05)
    if inner.geom_type != "Polygon":
        inner = max(inner.geoms, key=lambda g: g.area)
    n = 48
    return loft([(resample_ring(outer, n), z), (_match_ring(resample_ring(outer, n), resample_ring(inner, n)), z + height)])


def _match_ring(a, b):
    """Rotate ring b so its points line up with ring a (min total distance)."""
    a, b = np.asarray(a), np.asarray(b)
    best = min(range(len(b)), key=lambda s: np.linalg.norm(a - np.roll(b, -s, axis=0), axis=1).sum())
    return np.roll(b, -best, axis=0)


def mesh_from(vertices, faces):
    """Mesh from raw vertices (n,3) and triangle indices (m,3): for skins and strips."""
    m = trimesh.Trimesh(vertices=np.asarray(vertices, dtype=float), faces=np.asarray(faces, dtype=np.int64), process=False)
    return m


# ---- transforms -------------------------------------------------------------

def translate(mesh, dx=0.0, dy=0.0, dz=0.0):
    m = mesh.copy(); m.apply_translation((dx, dy, dz)); return m


def rotate_z(mesh, degrees, about=(0, 0, 0)):
    m = mesh.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(degrees), (0, 0, 1), about)); return m


def rotate(mesh, degrees, axis, about=(0, 0, 0)):
    m = mesh.copy()
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(degrees), axis, about)); return m


def scale(mesh, sx=1.0, sy=None, sz=None, about=(0, 0, 0)):
    sy = sx if sy is None else sy
    sz = sx if sz is None else sz
    m = mesh.copy()
    m.apply_translation(-np.asarray(about, float))
    m.apply_scale((sx, sy, sz))
    m.apply_translation(about)
    return m


def taper(mesh, top_scale, z0=None, z1=None, about=None):
    """Scale xy linearly from 1 at z0 to top_scale at z1."""
    m = mesh.copy()
    v = m.vertices.copy()
    z0 = v[:, 2].min() if z0 is None else z0
    z1 = v[:, 2].max() if z1 is None else z1
    c = v[:, :2].mean(axis=0) if about is None else np.asarray(about, float)
    t = np.clip((v[:, 2] - z0) / max(z1 - z0, 1e-9), 0, 1)
    s = 1 + (top_scale - 1) * t
    v[:, :2] = c + (v[:, :2] - c) * s[:, None]
    m.vertices = v
    return m


def twist(mesh, degrees, z0=None, z1=None, about=None):
    m = mesh.copy()
    v = m.vertices.copy()
    z0 = v[:, 2].min() if z0 is None else z0
    z1 = v[:, 2].max() if z1 is None else z1
    c = v[:, :2].mean(axis=0) if about is None else np.asarray(about, float)
    a = np.radians(degrees) * np.clip((v[:, 2] - z0) / max(z1 - z0, 1e-9), 0, 1)
    d = v[:, :2] - c
    v[:, 0] = c[0] + d[:, 0] * np.cos(a) - d[:, 1] * np.sin(a)
    v[:, 1] = c[1] + d[:, 0] * np.sin(a) + d[:, 1] * np.cos(a)
    m.vertices = v
    return m


def merge(*meshes):
    ms = [m for m in (meshes[0] if len(meshes) == 1 and isinstance(meshes[0], (list, tuple)) else meshes) if m is not None]
    return trimesh.util.concatenate(ms)


def union(*meshes):
    return trimesh.boolean.union(list(meshes), engine="manifold")


def difference(a, *cutters):
    return trimesh.boolean.difference([a, *cutters], engine="manifold")


def intersection(*meshes):
    return trimesh.boolean.intersection(list(meshes), engine="manifold")


# --------------------------------------------------------------------------- L0-L2


@dataclass
class Storey:
    name: str
    z0: float
    z1: float

    @property
    def height(self):
        return self.z1 - self.z0


@dataclass
class Edge:
    """One straight wall of a zone. `origin` is the left end seen from outside."""
    origin: np.ndarray
    direction: np.ndarray  # unit, along the wall
    normal: np.ndarray     # unit, pointing out of the building
    length: float
    index: int

    def point(self, u, z=0.0, out=0.0):
        """World point at distance u along the wall, height z, `out` metres outward."""
        p = self.origin + self.direction * u + self.normal * out
        return np.array([p[0], p[1], z])

    @property
    def angle(self):
        return math.degrees(math.atan2(self.direction[1], self.direction[0]))

    @property
    def facing(self):
        """Compass direction the wall faces: N, NE, E, SE, S, SW, W, NW."""
        a = (math.degrees(math.atan2(self.normal[0], self.normal[1])) + 360) % 360
        return ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][int((a + 22.5) // 45) % 8]


@dataclass
class Zone:
    name: str
    polygon: Polygon
    base: float
    top: float
    storeys: list = field(default_factory=list)
    kind: str = "mass"

    @property
    def height(self):
        return self.top - self.base

    def edges(self, min_length=1.0, simplify=0.4):
        """Outer walls, counter-clockwise, short jogs dropped."""
        poly = self.polygon.simplify(simplify) if simplify else self.polygon
        ext = poly.exterior
        pts = np.asarray(ext.coords)[:, :2]
        if not ext.is_ccw:
            pts = pts[::-1]
        out = []
        for i, (a, b) in enumerate(zip(pts[:-1], pts[1:])):
            d = b - a
            L = float(np.linalg.norm(d))
            if L < min_length:
                continue
            d = d / L
            out.append(Edge(a, d, np.array([d[1], -d[0]]), L, i))
        return out

    def storey_bands(self):
        return list(self.storeys)

    def inset(self, d):
        """Polygon shrunk by d metres (largest piece)."""
        p = self.polygon.buffer(-d, join_style=2)
        if p.is_empty:
            return self.polygon.centroid.buffer(0.5)
        return max(p.geoms, key=lambda g: g.area) if p.geom_type != "Polygon" else p


@dataclass
class Joint:
    name: str
    kind: str           # 'revolute' | 'prismatic' | 'continuous'
    parent: str
    child: str
    origin: tuple
    axis: tuple
    lower: float | None = None
    upper: float | None = None


@dataclass
class Part:
    name: str
    mesh: trimesh.Trimesh
    color: tuple
    semantic: str
    parent: str | None


SEMANTICS = {"wall", "glass", "roof", "floor", "structure", "ornament", "sign", "door", "window",
             "balcony", "equipment", "ground", "vehicle", "cable", "column"}


class Building:
    def __init__(self, spec: dict):
        self.spec = spec
        self.id = spec["id"]
        self.name = spec.get("name") or spec["id"]
        self.footprint = _poly(spec["site"]["footprint"])
        self.zones: dict[str, Zone] = {}
        for z in spec["massing"]:
            st = [Storey(s["name"], s["z0"], s["z1"]) for s in z.get("storeys", [])]
            self.zones[z["name"]] = Zone(z["name"], _poly(z["polygon"]), z["base"], z["top"], st, z.get("kind", "mass"))
        self.parts: dict[str, Part] = {}
        self.joints: dict[str, Joint] = {}
        self.root: str | None = None

    # ---- L1 helpers
    def zone(self, name) -> Zone:
        return self.zones[name]

    def add_zone(self, name, polygon, base, top, levels=None, kind="mass"):
        """Refine the massing in code: a setback tier, a podium/tower split, a crown box.
        Storeys are laid out for you. Never use this to move a zone the map is sure about."""
        if name in self.zones:
            raise ValueError(f"zone {name} exists")
        if not isinstance(polygon, Polygon):
            polygon = Polygon(polygon)
        st = [Storey(s["name"], s["z0"], s["z1"]) for s in storeys_for(base, top, levels, ground=4.5 if base < 1 else 3.6)]
        self.zones[name] = Zone(name, polygon, float(base), float(top), st, kind)
        return self.zones[name]

    def storeys_between(self, zone_name, z0, z1):
        """Storeys of a zone that lie inside [z0, z1]."""
        return [s for s in self.zones[zone_name].storeys if s.z0 >= z0 - 1e-6 and s.z1 <= z1 + 1e-6]

    @property
    def height(self):
        return max(z.top for z in self.zones.values())

    @property
    def storey_count(self):
        return max((len(z.storeys) for z in self.zones.values()), default=0)

    # ---- parts
    def add(self, name, mesh, color=(0.7, 0.7, 0.7), semantic="wall", parent=None):
        """Add a named part. The first part added is the root; others default to it."""
        if name in self.parts:
            raise ValueError(f"duplicate part name: {name}")
        if semantic not in SEMANTICS:
            raise ValueError(f"unknown semantic '{semantic}', use one of {sorted(SEMANTICS)}")
        if isinstance(mesh, (list, tuple)):
            mesh = merge(list(mesh))
        if mesh is None or len(mesh.faces) == 0:
            raise ValueError(f"part {name}: empty mesh")
        if self.root is None:
            self.root = name
            parent = None
        elif parent is None:
            parent = self.root
        self.parts[name] = Part(name, mesh, _col(color), semantic, parent)
        return self.parts[name]

    def joint(self, name, kind, child, origin, axis, lower=None, upper=None, parent=None):
        """Make `child` movable about `origin` along/around `axis`.
        revolute: limits in radians; prismatic: limits in metres."""
        if name in self.joints:
            raise ValueError(f"duplicate joint name: {name}")
        self.joints[name] = Joint(name, kind, parent or self.parts[child].parent or self.root, child,
                                  tuple(map(float, origin)), tuple(map(float, axis)), lower, upper)

    def mass(self, zone_name, color, semantic="wall", name=None, inset=0.0, simplify=None):
        """Solid block for a zone, from its base to its top.
        zone.edges() runs on the outline simplified by 0.4 m, so on an irregular footprint flat
        facade panels can sink into the exact solid. Pass simplify=0.4 here (the same value edges()
        uses) to make the solid from the same outline the panels sit on."""
        z = self.zones[zone_name]
        poly = z.inset(inset) if inset else z.polygon
        if simplify:
            q = poly.simplify(simplify)
            poly = q if q.is_valid and q.area > 0 else poly
        return self.add(name or f"mass_{zone_name}", extrude(poly, z.height, z.base), color, semantic)

    # ---- L3 facade helpers (cheap: flat panels, no booleans)
    def window_bands(self, zone_name, color, name=None, sill=0.9, head=0.5, margin=0.6, proud=0.06,
                     storeys=None, edges=None, semantic="glass"):
        """Continuous ribbon glazing: one strip per storey per wall."""
        z = self.zones[zone_name]
        ms = []
        for e in (edges if edges is not None else z.edges(min_length=3.0)):
            if e.length < 2 * margin + 1:
                continue
            for s in (storeys if storeys is not None else z.storeys):
                h = s.height - sill - head
                if h <= 0.3:
                    continue
                ms.append(wall_panel(e, margin, e.length - margin, s.z0 + sill, s.z0 + sill + h, proud))
        if ms:
            return self.add(name or f"bands_{zone_name}", merge(ms), color, semantic)

    def window_grid(self, zone_name, color, bay=3.6, width=1.6, name=None, sill=0.9, head=0.6, proud=0.06,
                    storeys=None, edges=None, semantic="window", margin=1.0, skip=None):
        """Punched windows on a bay grid. skip(edge, bay_index, storey_index) -> True to leave blank."""
        z = self.zones[zone_name]
        ms = []
        for e in (edges if edges is not None else z.edges(min_length=3.0)):
            n = int((e.length - 2 * margin) // bay)
            if n < 1:
                continue
            start = (e.length - n * bay) / 2
            for si, s in enumerate(storeys if storeys is not None else z.storeys):
                h = s.height - sill - head
                if h <= 0.3:
                    continue
                for k in range(n):
                    if skip and skip(e, k, si):
                        continue
                    u = start + k * bay + (bay - width) / 2
                    ms.append(wall_panel(e, u, u + width, s.z0 + sill, s.z0 + sill + h, proud))
        if ms:
            return self.add(name or f"windows_{zone_name}", merge(ms), color, semantic)

    def mullions(self, zone_name, color, spacing=1.5, depth=0.25, width=0.12, name=None, z0=None, z1=None,
                 edges=None, semantic="structure"):
        """Vertical fins running the height of the zone."""
        z = self.zones[zone_name]
        z0 = z.base if z0 is None else z0
        z1 = z.top if z1 is None else z1
        ms = []
        for e in (edges if edges is not None else z.edges(min_length=3.0)):
            n = max(int(e.length // spacing), 1)
            for k in range(n + 1):
                u = k * e.length / n
                p = e.point(u, (z0 + z1) / 2, depth / 2)
                m = box(width, depth, z1 - z0)
                m = rotate_z(m, e.angle + 90)
                m.apply_translation(p)
                ms.append(m)
        if ms:
            return self.add(name or f"mullions_{zone_name}", merge(ms), color, semantic)

    def spandrels(self, zone_name, color, height=0.5, proud=0.12, name=None, storeys=None, edges=None,
                  semantic="wall"):
        """Horizontal band at each floor line."""
        z = self.zones[zone_name]
        ms = []
        for e in (edges if edges is not None else z.edges(min_length=3.0)):
            for s in (storeys if storeys is not None else z.storeys):
                ms.append(wall_slab(e, 0, e.length, s.z1 - height / 2, s.z1 + height / 2, proud))
        if ms:
            return self.add(name or f"spandrels_{zone_name}", merge(ms), color, semantic)

    # ---- output
    def triangle_count(self):
        return int(sum(len(p.mesh.faces) for p in self.parts.values()))

    def bounds(self):
        b = np.array([p.mesh.bounds for p in self.parts.values()])
        return b[:, 0].min(axis=0), b[:, 1].max(axis=0)


def wall_panel(edge: Edge, u0, u1, z0, z1, proud=0.06):
    """Flat quad on a wall between (u0..u1) along it and (z0..z1) in height,
    standing `proud` metres off the wall. 2 triangles: use for glass and signs."""
    a, b = edge.point(u0, z0, proud), edge.point(u1, z0, proud)
    c, d = edge.point(u1, z1, proud), edge.point(u0, z1, proud)
    return trimesh.Trimesh(vertices=[a, b, c, d], faces=[[0, 1, 2], [0, 2, 3]], process=False)


def wall_slab(edge: Edge, u0, u1, z0, z1, depth=0.3, inset=0.05):
    """Box attached to a wall: runs u0..u1 along it, z0..z1 high, sticks out `depth`."""
    L = u1 - u0
    m = box(L, depth + inset, z1 - z0)
    m = rotate_z(m, edge.angle)
    m.apply_translation(edge.point((u0 + u1) / 2, (z0 + z1) / 2, (depth - inset) / 2))
    return m


def place_on_wall(mesh, edge: Edge, u, z, out=0.0):
    """Take a mesh modelled with +x along the wall, -y pointing out of the building
    (i.e. its back at y=0, front at y<0) and put its origin at wall position (u, z)."""
    m = rotate_z(mesh, edge.angle)
    m.apply_translation(edge.point(u, z, out))
    return m


def wall_lettering(edge, text, outlines, centres, glyph_size, proud):
    """Extrude 100-unit glyph outlines on a wall; centres are (along-wall, elevation)."""
    meshes = []
    for char, (u, z) in zip(text, centres, strict=True):
        for outer, *holes in outlines[char]:
            glyph = extrude(Polygon(outer, holes), 2.5)
            raised = rotate(scale(glyph, glyph_size / 100), 90, (1, 0, 0))
            meshes.append(place_on_wall(raised, edge, u, z, proud))
    return merge(meshes)


def storeys_for(base, top, levels=None, ground=4.5):
    """Lay out floor bands between base and top (a taller ground floor, equal floors above)."""
    H = top - base
    if H <= 0.5:
        return []
    if levels and levels >= 1:
        n = int(round(levels))
    else:
        n = max(1, int(round((H - ground) / 3.3)) + 1) if H > ground + 1.5 else max(1, int(round(H / 3.3)))
    if n == 1:
        return [{"name": "L1", "z0": round(base, 2), "z1": round(top, 2)}]
    g = min(ground, H / n * 1.6)
    if H / n < 3.0:
        g = H / n
    t = (H - g) / (n - 1)
    out, z = [], base
    for i in range(n):
        z1 = z + (g if i == 0 else t)
        out.append({"name": f"L{i + 1}", "z0": round(z, 2), "z1": round(z1, 2)})
        z = z1
    return out


def _poly(coords):
    if isinstance(coords, Polygon):
        return coords
    if isinstance(coords, dict):
        return Polygon(coords["outer"], coords.get("inners") or [])
    return Polygon(coords)


def oriented_box(poly: Polygon):
    """(centre_xy, length, width, angle_degrees) of the minimum rotated rectangle."""
    r = poly.minimum_rotated_rectangle
    c = np.asarray(r.exterior.coords)[:4]
    e0, e1 = c[1] - c[0], c[2] - c[1]
    l0, l1 = np.linalg.norm(e0), np.linalg.norm(e1)
    long = e0 if l0 >= l1 else e1
    return (r.centroid.x, r.centroid.y), float(max(l0, l1)), float(min(l0, l1)), math.degrees(math.atan2(long[1], long[0]))


__all__ = [n for n in dir() if not n.startswith("_")]
