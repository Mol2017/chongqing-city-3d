"""Tiny software renderer so agents can look at what they built (no GPU, no Blender).

    python -m cityagent.render buildings/<id> [az,el ...] [--zoom x0,y0,z0,x1,y1,z1]

Writes preview.png: four views by default (SW, SE, NE aerial + south elevation).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def _raster(tri, col, W, H):
    """tri: (n,3,3) screen x,y,depth. Painter-free z-buffer, flat colours."""
    zbuf = np.full((H, W), np.inf)
    img = np.zeros((H, W, 3), dtype=np.float32)
    img[:] = (0.86, 0.90, 0.95)
    x, y, z = tri[:, :, 0], tri[:, :, 1], tri[:, :, 2]
    x0 = np.clip(np.floor(x.min(1)).astype(int), 0, W - 1)
    x1 = np.clip(np.ceil(x.max(1)).astype(int), 0, W - 1)
    y0 = np.clip(np.floor(y.min(1)).astype(int), 0, H - 1)
    y1 = np.clip(np.ceil(y.max(1)).astype(int), 0, H - 1)
    area = (x[:, 1] - x[:, 0]) * (y[:, 2] - y[:, 0]) - (x[:, 2] - x[:, 0]) * (y[:, 1] - y[:, 0])
    for i in np.nonzero((np.abs(area) > 1e-9) & (x1 >= x0) & (y1 >= y0))[0]:
        xs = np.arange(x0[i], x1[i] + 1) + 0.5
        ys = np.arange(y0[i], y1[i] + 1) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        w0 = ((x[i, 1] - gx) * (y[i, 2] - gy) - (x[i, 2] - gx) * (y[i, 1] - gy)) / area[i]
        w1 = ((x[i, 2] - gx) * (y[i, 0] - gy) - (x[i, 0] - gx) * (y[i, 2] - gy)) / area[i]
        w2 = 1 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not inside.any():
            continue
        d = w0 * z[i, 0] + w1 * z[i, 1] + w2 * z[i, 2]
        sub = zbuf[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1]
        m = inside & (d < sub)
        sub[m] = d[m]
        img[y0[i]:y1[i] + 1, x0[i]:x1[i] + 1][m] = col[i]
    return img


def render_view(parts, az, el, size=(640, 520), bounds=None):
    """parts: list of (vertices, faces, rgb). Orthographic view from azimuth/elevation (degrees);
    azimuth 0 looks from the south towards north, 90 from the east."""
    W, H = size
    a, e = math.radians(az), math.radians(el)
    # camera direction (from scene towards the camera)
    cam = np.array([math.sin(a) * math.cos(e) * -1 * -1, -math.cos(a) * math.cos(e), math.sin(e)])
    cam = np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])
    right = np.cross([0, 0, 1], cam); right /= np.linalg.norm(right) + 1e-12
    up = np.cross(cam, right)
    V = np.vstack([p[0] for p in parts])
    if bounds is not None:
        lo, hi = np.asarray(bounds[0], float), np.asarray(bounds[1], float)
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    else:
        corners = V
    sx, sy = corners @ right, corners @ up
    cx, cy = (sx.min() + sx.max()) / 2, (sy.min() + sy.max()) / 2
    s = 0.92 * min(W / max(np.ptp(sx), 1e-6), H / max(np.ptp(sy), 1e-6))
    light = np.array([0.45, -0.55, 0.70]); light /= np.linalg.norm(light)
    tris, cols = [], []
    for v, f, rgb in parts:
        t = v[f]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        ln = np.linalg.norm(n, axis=1, keepdims=True)
        n = n / np.maximum(ln, 1e-12)
        shade = 0.45 + 0.55 * np.abs(n @ light) * 0.6 + 0.4 * np.clip(n @ light, 0, 1) * 0.55
        scr = np.stack([(t @ right - cx) * s + W / 2, H / 2 - (t @ up - cy) * s, -(t @ cam)], axis=2)
        tris.append(scr)
        cols.append(np.clip(np.asarray(rgb)[None, :] * shade[:, None], 0, 1))
    img = _raster(np.vstack(tris), np.vstack(cols), W, H)
    return Image.fromarray((img * 255).astype(np.uint8))


def building_parts(b):
    return [(np.asarray(p.mesh.vertices), np.asarray(p.mesh.faces), p.color) for p in b.parts.values()]


def render_building(b, out, views=None, bounds=None, size=(640, 520)):
    views = views or [(-35, 28), (55, 28), (145, 28), (0, 4)]
    parts = building_parts(b)
    lo, hi = b.bounds()
    # ground slab for context
    g = np.array([[lo[0] - 4, lo[1] - 4, -0.2], [hi[0] + 4, lo[1] - 4, -0.2], [hi[0] + 4, hi[1] + 4, -0.2], [lo[0] - 4, hi[1] + 4, -0.2]])
    if bounds is None:
        parts.append((g, np.array([[0, 1, 2], [0, 2, 3]]), (0.62, 0.64, 0.62)))
    ims = [render_view(parts, az, el, size, bounds) for az, el in views]
    cols = 2 if len(ims) > 1 else 1
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * size[0], rows * size[1]), "white")
    d = ImageDraw.Draw(sheet)
    for i, (im, (az, el)) in enumerate(zip(ims, views)):
        x, y = (i % cols) * size[0], (i // cols) * size[1]
        sheet.paste(im, (x, y))
        d.text((x + 8, y + 6), f"az {az} el {el}", fill=(20, 20, 20))
    sheet.save(out)
    return out


if __name__ == "__main__":
    from .compile import compile_building
    folder = Path(sys.argv[1])
    rest = sys.argv[2:]
    bounds = None
    if "--zoom" in rest:
        k = rest.index("--zoom")
        v = [float(x) for x in rest[k + 1].split(",")]
        bounds = (v[:3], v[3:])
        rest = rest[:k] + rest[k + 2:]
    name = "preview.png"
    if "--out" in rest:
        k = rest.index("--out"); name = rest[k + 1]; rest = rest[:k] + rest[k + 2:]
    views = [tuple(float(x) for x in a.split(",")) for a in rest] or None
    rep, b = compile_building(folder, write=False)
    if b is None or rep["status"] != "ok":
        from .compile import format_report
        print(format_report(rep)); sys.exit(1)
    print(render_building(b, folder / name, views, bounds))
