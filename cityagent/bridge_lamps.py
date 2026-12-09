"""Road lighting on bridge approaches, sampled on their own graded carriageways."""

import numpy as np
from scipy.spatial import cKDTree
from .road_details import xyz
from .road_graph import unit


def arm_tips(mesh, offset):
    """Find the free ends of the actual modelled lamp arms, including the four rows on Shibanpo."""
    tri = mesh.triangles + offset
    vertical = tri[np.ptp(tri[:, :, 2], axis=1) > 5.0]
    if not len(vertical):
        return np.empty((0, 3))
    poles = cKDTree(vertical[:, :, :2].mean(axis=1))
    upper = tri[mesh.face_normals[:, 2] > 0.8]
    upper = upper[np.max(np.ptp(upper[:, :, :2], axis=1), axis=1) > 1.0]
    heads = {}
    for face in upper:
        _, idx = poles.query(face[:, :2].mean(axis=0))
        pole = vertical[idx, :, :2].mean(axis=0)
        dist = np.linalg.norm(face[:, :2] - pole, axis=1)
        tip = face[dist > dist.max() - 0.28].mean(axis=0)
        key = tuple(np.round(pole))
        heads.setdefault(key, []).append(tip)
    return np.asarray([np.mean(v, axis=0) for v in heads.values()]).reshape(-1, 3)


class Pavement:
    def __init__(self):
        self.grids = []
        self.lights = []

    def add_strip(self, left, right):
        # A grid across each individual carriageway preserves the darker median.
        n = max(
            3,
            int(np.ceil(np.linalg.norm(left[:, :2] - right[:, :2], axis=1).max() / 2.5))
            + 1,
        )
        u = np.linspace(0, 1, n)[None, :, None]
        grid = left[:, None, :] * (1 - u) + right[:, None, :] * u
        self.grids.append(grid)

    def mesh(self):
        if not self.grids or not self.lights:
            return None
        vertices = []
        faces = []
        offset = 0
        for grid in self.grids:
            m, n, _ = grid.shape
            idx = np.arange(m * n).reshape(m, n)
            a, b, c, d = (
                idx[:-1, :-1].ravel(),
                idx[:-1, 1:].ravel(),
                idx[1:, 1:].ravel(),
                idx[1:, :-1].ravel(),
            )
            vertices.append(grid.reshape(-1, 3))
            faces.append(np.vstack([np.c_[a, b, c], np.c_[a, c, d]]) + offset)
            offset += m * n
        v = np.vstack(vertices)
        f = np.vstack(faces)
        e = np.zeros(len(v))
        for pos, reach in self.lights:
            # No streetlight can illuminate through the roadway above it.
            dz = pos[2] - v[:, 2]
            distance = np.linalg.norm(pos[:2] - v[:, :2], axis=1)
            e += (
                np.maximum(0, 1 - (distance / reach) ** 2) ** 2
                * np.clip((dz - 1) / 3, 0, 1)
                * np.clip((14 - dz) / 3, 0, 1)
            )
        e = np.minimum(e, 1.55)
        color = np.power(e[:, None] * [0.067, 0.050, 0.032], 1 / 2.2)
        return v, f, color, np.zeros(len(v))


def streetlamp(site, point, z, tangent, outward):
    base = point + outward * 0.39
    site.block(base, z + 0.15, tangent, (0.56, 0.56, 0.30), (0.50, 0.51, 0.47), 0.09)
    site.block(base, z + 3.95, tangent, (0.19, 0.19, 7.7), (0.42, 0.46, 0.46), 0.09)
    cross = unit(outward)
    site.block(
        base - cross * 1.18,
        z + 7.74,
        cross,
        (2.52, 0.16, 0.18),
        (0.52, 0.54, 0.54),
        0.1,
    )
    tip = base - cross * 2.36
    site.block(tip, z + 7.73, tangent, (0.96, 0.43, 0.19), (0.35, 0.38, 0.37), 0.12)
    site.beacon(tip, z + 7.61, tangent, (0.78, 0.36, 0.075), 8.5)
    site.pavement.lights.append((np.r_[tip, z + 7.61], 18.5))


def profile_strip(p, origin, inward, light, offset=0):
    from .road_graph import interpolate

    s = np.unique(np.r_[p.along, np.arange(0, p.along[-1], 4)])
    xy = interpolate(s, p.along, p.xy)
    d = xy - origin
    mask = (
        (d @ inward <= 1.2) & (d @ inward >= -118) & (np.linalg.norm(d, axis=1) < 121)
    )
    normal = unit(interpolate(s, p.along, p.right))
    z = np.interp(s, p.along, p.z) + offset + 0.031
    left = (
        np.interp(s, p.along, p.left_z) + offset + 0.031 if hasattr(p, "left_z") else z
    )
    right = (
        np.interp(s, p.along, p.right_z) + offset + 0.031
        if hasattr(p, "right_z")
        else z
    )
    for a, b in np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2):
        if b - a < 2:
            continue
        j = slice(a, b)
        delta = normal[j] * (p.width / 2 - 0.09)
        light.add_strip(xyz(xy[j] - delta, left[j]), xyz(xy[j] + delta, right[j]))
