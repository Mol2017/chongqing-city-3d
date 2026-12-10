"""Bake a small, independently renderable copy of the published scene.

    python -m cityagent.overview

The startup file is [uint32 JSON length, UTF-8 scene JSON, padding, mesh bytes].
Mesh offsets are relative to the mesh bytes. Full resolution geometry stays in
the original scene-N.bin files. Near buildings are also grouped into small,
independent geographic packs so a phone needs one request per neighbourhood.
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
    buffer.extend(b'\0' * (-len(buffer) % 4))
    offset = len(buffer)
    buffer.extend(array.tobytes())
    return [0, offset, int(array.size)]


def pack(meta, buffer):
    header = json.dumps(meta, separators=(',', ':'), ensure_ascii=False).encode()
    data = struct.pack('<I', len(header)) + header + b'\0' * (-len(header) % 4) + buffer
    return gzip.compress(data, compresslevel=7, mtime=0)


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

    def read(self, ref, dtype):
        chunk, offset, count = ref
        return np.frombuffer(self.sources[chunk], dtype, count, offset)

    def append(self, array):
        return append_array(self.buffer, array)

    def mesh(self, mesh, target, window_bays=None, surface=False, roads=False):
        quantized = self.read(mesh['pos'], '<u2').reshape(-1, 3)
        colors = self.read(mesh['col'], 'u1').reshape(-1, 4)
        indices = self.read(mesh['idx'], '<u4' if mesh['i32'] else '<u2')
        chosen = indices
        if mesh['nt'] > target:
            # Simplify in metres: a flat bridge deck and a tall tower have very
            # different proportions even though both are stored as uint16s.
            meters = np.ascontiguousarray(quantized * (np.asarray(mesh['span']) / 65535), dtype='f4')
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
                        target_index_count=min(len(merged), 3 * target), target_error=1.0)
                if 0 < count <= target * 6:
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
        vertices, local_indices = np.unique(chosen, return_inverse=True)
        overview = dict(mesh, nv=len(vertices), nt=chosen.size // 3, i32=len(vertices) >= 65536,
                        pos=self.append(quantized[vertices]), col=self.append(colors[vertices]),
                        idx=self.append(local_indices.astype('<u4' if len(vertices) >= 65536 else '<u2')))
        bays = None
        if window_bays is not None:
            bays = self.append(self.read(window_bays, '<u2').reshape(-1, 3)[vertices])
        return overview, bays

    def layer(self, value, target, surface=False, roads=False):
        if isinstance(value, dict):
            if 'nv' in value and 'idx' in value:
                return self.mesh(value, target, surface=surface, roads=roads)[0]
            return {key: self.layer(item, target, surface, roads) for key, item in value.items()}
        if isinstance(value, list):
            return [self.layer(item, target, surface, roads) for item in value]
        return value

    def building(self, building):
        target = 1200 if building['stage'] == 'strong' else 24
        record = dict(building)
        for key in ('mesh', 'daylightMesh', 'transparentMesh'):
            if key not in building:
                continue
            bays = building.get('windowBays') if key == 'mesh' else None
            record[key], reduced_bays = self.mesh(building[key], target, bays, surface=building['stage'] == 'strong')
            if bays is not None:
                record['windowBays'] = reduced_bays
            if record[key]['nt'] < building[key]['nt']:
                full = self.groups[detail_group(building)].setdefault(building['id'], {})
                full[key] = building[key]
                if bays is not None:
                    full['windowBays'] = bays
        if 'moving' in record:
            record['moving'] = self.layer(record['moving'], 450)
        return record

    def write_groups(self, folder):
        folder.mkdir(exist_ok=True)
        index = {}
        for group, members in self.groups.items():
            buffer = bytearray()
            records = {}
            for ident, source in members.items():
                record = records[ident] = {}
                for key, mesh in source.items():
                    if key == 'windowBays':
                        record[key] = append_array(buffer, self.read(mesh, '<u2'))
                        continue
                    info = record[key] = dict(mesh)
                    for field, dtype in [('pos', '<u2'), ('col', 'u1'),
                                         ('idx', '<u4' if mesh['i32'] else '<u2')]:
                        info[field] = append_array(buffer, self.read(mesh[field], dtype))
            blob = pack(records, buffer)
            filename = hashlib.sha256(blob).hexdigest()[:20] + '.gz'
            (folder / filename).write_bytes(blob)
            index[group] = {'file': filename, 'bytes': len(blob)}
        return index


def write_overview(folder):
    folder = Path(folder)
    raw = (folder / 'scene.json').read_bytes()
    scene = json.loads(raw)
    baker = Overview(folder, scene)
    # Land, water and roads span the whole city. Smaller site layers use a
    # local budget, keeping each named viewpoint usable in the startup scene.
    budgets = {'terrain': 23000, 'water': 5500, 'roads': 25000, 'lizibaTerrain': 6500,
               'lizibaStreets': 5500, 'shoreline': 7000, 'streetPaving': 160,
               'streetDetails': 4500, 'hongyaRavine': 3500, 'bridgeApproaches': 280, 'bridgeJoints': 100}
    result = {key: baker.layer(value, budgets.get(key, 1400), surface=True, roads=key == 'roads')
              for key, value in scene.items() if key != 'buildings'}
    result['buildings'] = [baker.building(b) for b in scene['buildings']]
    detail_dir = folder / 'nearby'
    result['detailPacks'] = baker.write_groups(detail_dir)
    out = folder / 'overview.gz'
    temp = out.with_suffix('.tmp')
    temp.write_bytes(pack(result, baker.buffer))
    temp.replace(out)
    current = {entry['file'] for entry in result['detailPacks'].values()}
    for old in detail_dir.glob('*.gz'):
        if old.name not in current and len(old.stem) == 20 and all(c in '0123456789abcdef' for c in old.stem):
            old.unlink()
    return out


if __name__ == '__main__':
    print(write_overview(Path(__file__).resolve().parents[1] / 'viewer'))
