"""Bake river illumination from the modelled lamp heads in the same metre grid as the water shader."""

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from shapely import intersects_xy

from .theatre import ground_height

# Relative output, colour group, maximum horizontal throw in metres.
LAMPS = {
    "road": (1.20, 1, 103.0),
    "street": (0.86, 1, 81.0),
    "walk": (0.76, 0, 72.0),
    "quay": (1.02, 0, 86.0),
    "low": (0.42, 0, 49.0),
    "dock": (0.60, 0, 58.0),
}


def bake(g, banks, fixtures, out):
    step = 4.0
    x0, y0, x1, y1 = banks.water.bounds
    lo = np.floor((np.array([x0, y0]) - 28) / step) * step
    hi = np.ceil((np.array([x1, y1]) + 28) / step) * step
    nx, ny = ((hi - lo) / step).astype(int)
    x = lo[0] + (np.arange(nx) + 0.5) * step
    y = lo[1] + (np.arange(ny) + 0.5) * step
    wet = intersects_xy(banks.water.buffer(26), x[None, :], y[:, None])
    field = np.zeros((ny, nx, 3), np.float32)
    direction = np.zeros((ny, nx, 3), np.uint8)
    counts = {k: 0 for k in LAMPS}
    for lamp, dist in zip(fixtures, banks.tree.query([f[:2] for f in fixtures])[0]):
        sx, sy, sz, kind = lamp
        power, channel, reach = LAMPS[kind]
        h = sz - g.level
        if h <= 0.15 or h > 79 or dist > reach:
            continue
        a, b = np.searchsorted(x, [sx - reach, sx + reach])
        c, d = np.searchsorted(y, [sy - reach, sy + reach])
        if b <= a or d <= c:
            continue
        dx, dy = np.meshgrid(x[a:b] - sx, y[c:d] - sy)
        r2 = dx * dx + dy * dy
        region = (r2 < reach**2) & wet[c:d, a:b]
        if not region.any():
            continue
        u, v, r2 = dx[region], dy[region], r2[region]
        # Sight lines from the emitting head to the water. A raised embankment can
        # screen an inland street. Test the lip too, before the ray clears the land.
        visibility = np.ones_like(u)
        for t in (0.12, 0.30, 0.55, 0.78, 0.92):
            terrain = ground_height(g, np.column_stack([sx + t * u, sy + t * v]))
            clearance = sz - t * h - terrain
            visibility = np.minimum(visibility, np.clip((clearance + 0.25) / 1.4, 0, 1))
        energy = power * (14**2 / (0.52 * r2 + 0.48 * h * h + 14**2)) ** 0.95
        energy *= visibility * (1 - (r2 / reach**2) ** 2) ** 2
        if energy.max() > 0.006:
            counts[kind] += 1
        field[c:d, a:b, channel][region] += energy
        # The most local source supplies concentrated ripple glints near each head.
        previous = field[c:d, a:b, 2][region]
        brighter = energy > previous
        vectors = direction[c:d, a:b][region]
        vectors[brighter] = np.clip(
            np.rint(
                np.column_stack([127.5 - u[brighter], 127.5 - v[brighter], h * np.ones(brighter.sum()) * 3])
            ),
            0,
            255,
        ).astype(np.uint8)
        direction[c:d, a:b][region] = vectors
        field[c:d, a:b, 2][region] = np.maximum(previous, energy)
    # Square-root storage preserves the faint tails under 8-bit quantization.
    rgb = np.rint(255 * np.sqrt(1 - np.exp(-field))).astype(np.uint8)
    Image.fromarray(rgb).save(out)
    heads = out.with_name("river-heads.png")
    Image.fromarray(direction).save(heads)
    return {"file": out.name, "heads": heads.name, "origin": lo.tolist(), "size": (hi - lo).tolist()}, counts


class BankLight:
    """Diffuse spill on the receiving terrain and shore furniture, including terrain screening."""

    def __init__(self, g, banks, fixtures):
        self.g = g
        near = banks.tree.query([p[:2] for p in fixtures])[0]
        lamps = [p for p, d in zip(fixtures, near) if d < 110]
        self.xyz = np.array([p[:3] for p in lamps])
        self.power = np.array([LAMPS[p[3]][0] for p in lamps])
        self.tree = cKDTree(self.xyz[:, :2])

    def sample(self, points):
        out = np.empty(len(points))
        for start in range(0, len(points), 24000):
            q = points[start : start + 24000]
            d, idx = self.tree.query(q[:, :2], k=4)
            src = self.xyz[idx]
            delta = src - q[:, None, :]
            mid = q[:, None, :] + delta * 0.58
            shadow = ground_height(self.g, mid[:, :, :2].reshape(-1, 2)).reshape(d.shape)
            clear = np.clip((mid[:, :, 2] - shadow + 0.09) / 1.1, 0, 1)
            dz = delta[:, :, 2]
            irradiance = (
                self.power[idx] * np.clip((dz + 0.35) / 2.0, 0, 1) / (1 + (d / 12) ** 2 + (dz / 16) ** 2)
            )
            out[start : start + len(q)] = np.minimum(0.23, (irradiance * clear).sum(axis=1) * 0.105)
        return out
