"""Bake a small, independently renderable copy of the published scene.

    python -m cityagent.overview

The startup file is [uint32 JSON length, UTF-8 scene JSON, padding, mesh bytes].
Mesh offsets are relative to the mesh bytes. Arrays store ZigZag-encoded
per-channel deltas in byte planes. This preserves every quantized value.
Both buildings and scenery are independently refinable from the initial view.
"""
import gzip
import hashlib
import math
from collections import defaultdict
import json
from pathlib import Path
import struct

import meshoptimizer
import numpy as np


def append_array(buffer, array):
    """Pack unsigned arrays losslessly, with wraparound at their native width."""
    stride = array.shape[1] if array.ndim == 2 else 1
    delta = array.copy().reshape(-1, stride)
    delta[1:] -= delta[:-1]
    sign = delta >> (8 * array.itemsize - 1)
    encoded = (delta << 1) ^ (-sign)
    buffer.extend(b'\0' * (-len(buffer) % 4))
    offset = len(buffer)
    buffer.extend(encoded.view('u1').T.tobytes())
    return [0, offset, int(array.size), stride]


def pack(meta, buffer):
    header = json.dumps(meta, separators=(',', ':'), ensure_ascii=False).encode()
    data = struct.pack('<I', len(header)) + header + b'\0' * (-len(header) % 4) + buffer
    return gzip.compress(data, compresslevel=7, mtime=0)


def write_pack(folder, records, buffer):
    blob = pack(records, buffer)
    filename = hashlib.sha256(blob).hexdigest()[:20] + '.gz'
    (folder / filename).write_bytes(blob)
    return {'file': filename, 'bytes': len(blob)}


def detail_group(b):
    # Match viewer/district.js: separately pickable/animated landmarks do not
    # share a draw call with static ordinary buildings.
    if (b['stage'] == 'base' and not b.get('ship') and b.get('mesh') and
        not any(b.get(k) for k in ('daylightMesh', 'transparentMesh', 'displays', 'lamps', 'moving'))):
        return ','.join(str(math.floor(x / 360)) for x in b['o'][:2])
    return b['id']


class Overview:
    def __init__(self, folder, scene):
        self.sources = [np.memmap(folder / f"scene-{i}.bin", mode="r", dtype="u1")
                        for i in range(scene["chunks"])]
        self.buffer = bytearray()
        self.groups = defaultdict(dict)
        self.surface_packs = {}
        self.cell_part = defaultdict(int)

    def read(self, ref, dtype):
        chunk, offset, count = ref
        return np.frombuffer(self.sources[chunk], dtype, count, offset)

    def mesh(self, mesh, target, window_bays=None, surface=False, roads=False):
        quantized = self.read(mesh['pos'], '<u2').reshape(-1, 3)
        colors = self.read(mesh['col'], 'u1').reshape(-1, 4)
        indices = self.read(mesh['idx'], '<u4' if mesh['i32'] else '<u2')
        chosen = self.simplify(quantized, colors, indices, mesh['span'], target, surface, roads)
        return self.store_mesh(mesh, quantized, colors, chosen, window_bays)

    @staticmethod
    def simplify(quantized, colors, indices, span, target, surface, roads, terrain=False):
        chosen = indices
        if len(indices) > 3 * target:
            # Simplify in metres: a flat bridge deck and a tall tower have very
            # different proportions even though both are stored as uint16s.
            meters = np.ascontiguousarray(quantized * (np.asarray(span) / 65535), dtype='f4')
            result = np.empty(len(indices), dtype='u4')
            count = 0
            if surface:
                # A spatial cluster can bridge two disconnected banks or road decks.
                # Weld coincident vertices and collapse existing edges instead.
                points = quantized.astype('u8')
                keys = points[:, 0] | (points[:, 1] << 16) | (points[:, 2] << 32)
                _, first, welded = np.unique(keys, return_index=True, return_inverse=True)
                surface_indices = indices
                if roads:
                    faces = indices.reshape(-1, 3)
                    a, b, c = (meters[faces[:, i]] for i in range(3))
                    cross = np.cross(b - a, c - a)
                    plan_area = np.abs(cross[:, 2])
                    rgb = colors[faces[:, 0], :3].astype('u4')
                    swatches = rgb[:, 0] << 16 | rgb[:, 1] << 8 | rgb[:, 2]
                    _, color_index = np.unique(swatches, return_inverse=True)
                    areas = np.bincount(color_index, weights=plan_area)
                    # Keep continuous pavement colours; omit tiny lane fixtures
                    # and railings before reducing the overview road surfaces.
                    keep = (areas[color_index] > areas.max() * .035) & (plan_area > .75 * np.linalg.norm(cross, axis=1))
                    if keep.any():
                        surface_indices = faces[keep].ravel()
                merged = welded[surface_indices].astype('u4')
                count = meshoptimizer.simplify(result, merged, np.ascontiguousarray(meters[first]),
                        target_index_count=min(len(merged), 3 * target), target_error=.012 if terrain else 1.0)
                # Keep the error-bounded result on the riverbanks, even when
                # it exceeds the triangle budget. Spatial clustering here can
                # span open water with large triangles on the first frame.
                if terrain and not count:
                    return indices
                if count and (terrain or count <= target * 6):
                    chosen = first[result[:count]]
                else:
                    count = 0
            if not count:
                for budget in (target, target * 4):
                    count = meshoptimizer.simplify_sloppy(result, indices, meters,
                            target_index_count=min(indices.size, 3 * budget), target_error=1.0)
                    if count:
                        break
                if not count:
                    count = meshoptimizer.simplify(result, indices, meters,
                            target_index_count=target * 3, target_error=1.0)
                if count:
                    chosen = result[:count]
        return chosen

    def store_mesh(self, mesh, quantized, colors, chosen, window_bays=None):
        vertices, local_indices = np.unique(chosen, return_inverse=True)
        overview = dict(mesh, nv=len(vertices), nt=chosen.size // 3, i32=len(vertices) >= 65536,
                        pos=append_array(self.buffer, quantized[vertices]), col=append_array(self.buffer, colors[vertices]),
                        idx=append_array(self.buffer, local_indices.astype('<u4' if len(vertices) >= 65536 else '<u2')))
        bays = None
        if window_bays is not None:
            bays = append_array(self.buffer, self.read(window_bays, '<u2').reshape(-1, 3)[vertices])
        return overview, bays

    def layer(self, value, target, surface=False, roads=False):
        if isinstance(value, dict):
            if 'nv' in value and 'idx' in value:
                return self.mesh(value, target, surface=surface, roads=roads)[0]
            return {key: self.layer(item, target, surface, roads) for key, item in value.items()}
        if isinstance(value, list):
            return [self.layer(item, target, surface, roads) for item in value]
        return value

    def scenery(self, value, path, target):
        if isinstance(value, list):
            return [self.scenery(item, f"{path}/{i}", target) if isinstance(item, (list, dict)) else item
                    for i, item in enumerate(value)]
        if not isinstance(value, dict):
            return value
        if 'nv' not in value or 'idx' not in value:
            return {key: self.scenery(item, f"{path}/{key}", target) for key, item in value.items()}
        # The reflection geometry is rotated into its own plane at runtime.
        # The station glass has ordered material groups. Keep both lossless.
        if path in ('water', 'dongshuimenHead/glass') or value['nt'] <= target:
            return self.mesh(value, value['nt'])[0]
        return self.tiled_surface(value, path, target)

    def tiled_surface(self, mesh, path, target):
        pos = self.read(mesh['pos'], '<u2').reshape(-1, 3)
        col = self.read(mesh['col'], 'u1').reshape(-1, 4)
        faces = self.read(mesh['idx'], '<u4' if mesh['i32'] else '<u2').reshape(-1, 3)
        # Assign triangles before simplifying. Both resolutions of a tile then
        # cover the same original faces, without layering two road decks.
        xy = pos[:, :2] * (np.asarray(mesh['span'][:2]) / 65535) + mesh['lo'][:2]
        cells = np.floor((xy[faces[:, 0]] + xy[faces[:, 1]] + xy[faces[:, 2]]) / (3 * 420)).astype('i4')
        keys = (cells[:, 0].astype('i8') << 32) | cells[:, 1].astype('u4')
        order = np.argsort(keys, kind='stable')
        cuts = np.flatnonzero(np.diff(keys[order])) + 1
        indices, ranges, offset = [], [], 0
        for region in np.split(order, cuts):
            cell = tuple(int(n) for n in cells[region[0]])
            for group in np.array_split(region, math.ceil(len(region) / 90000)):
                vertices, local = np.unique(faces[group], return_inverse=True)
                local = local.ravel().astype('u4')
                points, colors = pos[vertices], col[vertices]
                budget = max(3, round(target * len(group) / len(faces)))
                # Stairs and kerbs already have their base ribbons in roads. A
                # simplified overlay could span gaps at crossings or between flights.
                low = (local[:0] if path in ("hillStairs", "streetEdges") else
                       self.simplify(points, colors, local, mesh['span'], budget, True,
                                     path == 'roads', terrain=path == 'terrain'))
                if len(low) < len(local):
                    key, slot = self.save_surface_piece(cell, mesh, points, colors, local)
                    ranges.append([key, slot, offset, len(low)])
                indices.append(vertices[low])
                offset += len(low)
        coarse = self.store_mesh(mesh, pos, col, np.concatenate(indices))[0]
        if ranges:
            coarse['refinements'] = ranges
        return coarse

    def save_surface_piece(self, cell, mesh, points, colors, local):
        triangles = len(local) // 3
        part = self.cell_part[cell]
        key = f"ground/{cell[0]},{cell[1]}/{part}"
        if key in self.surface_packs and self.surface_packs[key]['tris'] + triangles > 110000:
            self.cell_part[cell] += 1
            key = f"ground/{cell[0]},{cell[1]}/{self.cell_part[cell]}"
        payload = self.surface_packs.setdefault(key, {
            'data': bytearray(), 'meshes': [], 'tris': 0, 'low': None, 'high': None})
        buffer = payload['data']
        high = dict(mesh, nv=len(points), nt=triangles, i32=len(points) >= 65536,
                    pos=append_array(buffer, points), col=append_array(buffer, colors),
                    idx=append_array(buffer, local.astype('<u4' if len(points) >= 65536 else '<u2')))
        slot = len(payload['meshes'])
        payload['meshes'].append(high)
        payload['tris'] += triangles
        scale = np.asarray(mesh['span']) / 65535
        lo = points.min(axis=0) * scale + mesh['lo']
        hi = points.max(axis=0) * scale + mesh['lo']
        payload['low'] = lo if payload['low'] is None else np.minimum(payload['low'], lo)
        payload['high'] = hi if payload['high'] is None else np.maximum(payload['high'], hi)
        return key, slot

    def district_shell(self, mesh):
        # Keep the actual wall and roof faces. Collapsing separate window
        # panels together otherwise connects windows across different floors.
        pos = self.read(mesh['pos'], '<u2').reshape(-1, 3)
        col = self.read(mesh['col'], 'u1').reshape(-1, 4)
        faces = self.read(mesh['idx'], '<u4' if mesh['i32'] else '<u2').reshape(-1, 3)
        rgba = col[faces[:, 0]]
        if not (rgba[:, 3] == 255).any():
            return None
        p = pos * (np.asarray(mesh['span']) / 65535)
        normal = np.cross(p[faces[:, 1]] - p[faces[:, 0]], p[faces[:, 2]] - p[faces[:, 0]])
        vertical = np.hypot(normal[:, 0], normal[:, 1])
        opaque = rgba[:, 3] == 0
        if not opaque.any():
            return None
        colors, groups = np.unique(rgba[:, :3], axis=0, return_inverse=True)
        wall = np.bincount(groups, weights=vertical * opaque).argmax()
        is_wall = (groups == wall) & opaque
        if not is_wall.any():
            return None
        # Include the actual roof surface. Omit coincident slab bottoms and
        # tiny balcony fittings that disappear below one pixel at this level.
        top = normal[:, 2] > 0
        roof_area = np.bincount(groups, weights=normal[:, 2] * top * opaque * ~is_wall,
                                minlength=len(colors))
        roof = (groups == roof_area.argmax()) & top & opaque if roof_area.max() > 0 else False
        keep = (is_wall & (vertical > 0)) | roof | (is_wall & top)
        # The downhill foundations must support the opening shell as well.
        keep |= rgba[:, 3] == 128
        if not keep.any():
            return None
        colors = col.copy()
        colors[(col[:, :3] == rgba[is_wall][0, :3]).all(axis=1) & (col[:, 3] == 0), 3] = 119
        return self.store_mesh(mesh, pos, colors, faces[keep].ravel())[0]

    def building(self, building):
        # The default skyline and Hongyadong close-ups would otherwise briefly
        # display collapsed towers or roofs before their first detail request.
        target = 1200 if building['stage'] == 'strong' else 24
        if building.get('detailed') or building['id'] in ('raffles_city', 'w939578294'):
            target = math.inf
        record = dict(building)
        for key in ('mesh', 'daylightMesh', 'transparentMesh'):
            if key not in building:
                continue
            bays = building.get('windowBays') if key == 'mesh' else None
            shell = self.district_shell(building[key]) if key == 'mesh' and building['stage'] == 'base' and not building.get('detailed') and bays is None and not building.get('moving') else None
            if shell is None:
                record[key], reduced_bays = self.mesh(building[key], target, bays, surface=building['stage'] == 'strong')
            else:
                record[key], reduced_bays = shell, None
            if bays is not None:
                record['windowBays'] = reduced_bays
            if record[key]['nt'] < building[key]['nt']:
                full = self.groups[detail_group(building)].setdefault(building['id'], {})
                full[key] = building[key]
                if bays is not None:
                    full['windowBays'] = bays
        if 'moving' in record:
            # Moving components have their own transforms and may travel across
            # tile boundaries. Their original geometry fits in the starter.
            record['moving'] = self.layer(record['moving'], math.inf)
        return record

    def detail_groups(self):
        # Keep the paging unit independent of the rendering/culling unit.
        # Adjacent small districts share a download, but retain their own
        # triangle ranges, bounds, materials and selection behaviour.
        for group, members in self.groups.items():
            buffer = bytearray()
            records = {}
            for ident, source in members.items():
                record = records[ident] = {}
                for key, mesh in source.items():
                    if key == 'windowBays':
                        bays = self.read(mesh, '<u2').reshape(-1, 3)
                        record[key] = append_array(buffer, bays)
                        continue
                    info = record[key] = dict(mesh)
                    for field, dtype, width in [('pos', '<u2', 3), ('col', 'u1', 4),
                                                 ('idx', '<u4' if mesh['i32'] else '<u2', 1)]:
                        array = self.read(mesh[field], dtype).reshape(-1, width)
                        info[field] = append_array(buffer, array)
            if ',' in group:
                x, y = map(int, group.split(','))
                region = ('blocks', x // 3, y // 3)
            else:
                region = ('landmark', group)
            yield region, group, records, buffer, {}
        for key, tile in self.surface_packs.items():
            x, y = map(int, key.split('/')[1].split(','))
            bounds = [tile['low'].round(2).tolist(), tile['high'].round(2).tolist()]
            yield ('ground', x // 3, y // 3), key, tile['meshes'], tile['data'], {'bounds': bounds}

    def write_groups(self, folder):
        folder.mkdir(exist_ok=True)
        index = {}
        regions = defaultdict(list)
        for region, key, records, data, attrs in self.detail_groups():
            regions[region].append((key, records, data))
            index[key] = attrs

        for pieces in regions.values():
            batch, buffer = {}, bytearray()
            for key, records, data in pieces:
                # Bound the burst of CPU/GPU work when a response arrives.
                if batch and len(buffer) + len(data) > 2 * 1024 * 1024:
                    save_bundle(folder, index, batch, buffer)
                    batch, buffer = {}, bytearray()
                buffer.extend(b'\0' * (-len(buffer) % 4))
                batch[key] = [len(buffer), records]
                buffer.extend(data)
            save_bundle(folder, index, batch, buffer)
        return index


def save_bundle(folder, index, batch, buffer):
    file_info = write_pack(folder, batch, buffer)
    for key in batch:
        index[key].update(file_info)


def write_overview(folder):
    folder = Path(folder)
    raw = (folder / 'scene.json').read_bytes()
    scene = json.loads(raw)
    baker = Overview(folder, scene)
    # Land, water and roads span the whole city. Smaller site layers use a
    # local budget, keeping each named viewpoint usable in the startup scene.
    budgets = {'terrain': 33000, 'water': 5500, 'roads': 25000, 'lizibaTerrain': 6500,
               'lizibaStreets': 5500, 'shoreline': 7000, 'streetPaving': 160,
               'streetDetails': 4500, 'hongyaRavine': 3500, 'bridgeApproaches': 280, 'bridgeJoints': 100}
    result = {key: baker.scenery(value, key, budgets.get(key, 1400))
              for key, value in scene.items() if key not in ('buildings', 'roadTraffic')}
    result['buildings'] = [baker.building(b) for b in scene['buildings']]
    detail_dir = folder / 'nearby'
    result['detailPacks'] = baker.write_groups(detail_dir)
    # The same indexed primitives recur throughout the tree, lamp and railing
    # batches. The viewer only instances exact topology matches.
    from . import sdk
    templates = [sdk.box(1, 1, 1), sdk.cylinder(.2, 6, 6), sdk.sphere(1, subdivisions=1)]
    result['propTemplates'] = []
    for mesh in templates:
        mesh.merge_vertices(digits_vertex=3)
        result['propTemplates'].append(mesh.faces.ravel().tolist())
    if scene.get('roadTraffic'):
        result['trafficPack'] = write_pack(detail_dir, scene['roadTraffic'], b'')
    out = folder / 'overview-v5.gz'
    temp = out.with_suffix('.tmp')
    temp.write_bytes(pack(result, baker.buffer))
    temp.replace(out)
    current = {entry['file'] for entry in result['detailPacks'].values()}
    if 'trafficPack' in result:
        current.add(result['trafficPack']['file'])
    # Cached HTML and in-progress visits may still reference earlier manifests.
    for legacy in (folder / 'overview.gz', folder / 'overview-v2.gz', folder / 'overview-v3.gz', folder / 'overview-v4.gz'):
        if not legacy.exists():
            continue
        data = gzip.decompress(legacy.read_bytes())
        size, = struct.unpack_from('<I', data)
        old_scene = json.loads(data[4:4 + size])
        current.update(entry['file'] for entry in old_scene.get('detailPacks', {}).values())
        if 'trafficPack' in old_scene:
            current.add(old_scene['trafficPack']['file'])
    for old in detail_dir.glob('*.gz'):
        if old.name not in current and len(old.stem) == 20 and all(c in '0123456789abcdef' for c in old.stem):
            old.unlink()
    return out


if __name__ == '__main__':
    print(write_overview(Path(__file__).resolve().parents[1] / 'viewer'))
