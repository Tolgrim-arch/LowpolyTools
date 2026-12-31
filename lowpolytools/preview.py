"""Quick software preview: orthographic z-buffer render with flat Lambert shading.

Used for self-checks by eye (front, 3/4, side, back). It is not a renderer for final output.
Angle 0 = front (camera on +z), 90 = side, 180 = back. Y is up.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .mesh import Mesh

VIEWS = {"front": 0.0, "three_quarter": 35.0, "side": 90.0, "back": 180.0}
LIGHT = np.array([0.35, 0.55, 0.75]) / np.linalg.norm([0.35, 0.55, 0.75])


def _rotation_y(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def render(mesh: Mesh, angle_deg: float = 0.0, size: tuple[int, int] = (480, 640),
           background: tuple[int, int, int] = (236, 236, 240)) -> Image.Image:
    if not mesh.tris:
        raise ValueError("mesh has no triangles")
    w, h = size
    R = _rotation_y(angle_deg)
    A = np.array([t[0] for t in mesh.tris], dtype=float) @ R.T
    B = np.array([t[1] for t in mesh.tris], dtype=float) @ R.T
    C = np.array([t[2] for t in mesh.tris], dtype=float) @ R.T
    cols = np.array([t[3] for t in mesh.tris], dtype=float)

    normals = np.cross(B - A, C - A)
    lengths = np.linalg.norm(normals, axis=1)
    lengths[lengths == 0] = 1.0
    normals = normals / lengths[:, None]
    shade = 0.45 + 0.55 * np.abs(normals @ LIGHT)
    colours = np.clip(cols * shade[:, None], 0, 1)

    pts = np.concatenate([A, B, C])
    lo = pts[:, :2].min(axis=0)
    hi = pts[:, :2].max(axis=0)
    margin = 0.06
    scale = min(w * (1 - 2 * margin) / max(hi[0] - lo[0], 1e-6), h * (1 - 2 * margin) / max(hi[1] - lo[1], 1e-6))
    offset = np.array([w / 2 - scale * (lo[0] + hi[0]) / 2, h / 2 + scale * (lo[1] + hi[1]) / 2])

    def to_screen(P: np.ndarray) -> np.ndarray:
        return np.stack([offset[0] + scale * P[:, 0], offset[1] - scale * P[:, 1]], axis=1)

    SA, SB, SC = to_screen(A), to_screen(B), to_screen(C)
    depth_a, depth_b, depth_c = A[:, 2], B[:, 2], C[:, 2]

    img = np.empty((h, w, 3), dtype=float)
    img[:] = np.array(background, dtype=float) / 255.0
    zbuf = np.full((h, w), -np.inf)

    order = np.argsort(-(depth_a + depth_b + depth_c))  # not required for correctness; helps early reject
    for i in order:
        p0, p1, p2 = SA[i], SB[i], SC[i]
        x0 = max(int(math.floor(min(p0[0], p1[0], p2[0]))), 0)
        x1 = min(int(math.ceil(max(p0[0], p1[0], p2[0]))), w - 1)
        y0 = max(int(math.floor(min(p0[1], p1[1], p2[1]))), 0)
        y1 = min(int(math.ceil(max(p0[1], p1[1], p2[1]))), h - 1)
        if x1 < x0 or y1 < y0:
            continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        den = (p1[1] - p2[1]) * (p0[0] - p2[0]) + (p2[0] - p1[0]) * (p0[1] - p2[1])
        if abs(den) < 1e-9:
            continue
        l0 = ((p1[1] - p2[1]) * (xs - p2[0]) + (p2[0] - p1[0]) * (ys - p2[1])) / den
        l1 = ((p2[1] - p0[1]) * (xs - p2[0]) + (p0[0] - p2[0]) * (ys - p2[1])) / den
        l2 = 1.0 - l0 - l1
        inside = (l0 >= -1e-6) & (l1 >= -1e-6) & (l2 >= -1e-6)
        if not inside.any():
            continue
        z = l0 * depth_a[i] + l1 * depth_b[i] + l2 * depth_c[i]
        region = (slice(y0, y1 + 1), slice(x0, x1 + 1))
        closer = inside & (z > zbuf[region])
        if not closer.any():
            continue
        zbuf[region][closer] = z[closer]
        img[region][closer] = colours[i]

    out = Image.fromarray((img * 255).astype(np.uint8))
    return out


def sheet(mesh: Mesh, out_dir: str | Path, size: tuple[int, int] = (360, 480)) -> Path:
    """Render the four standard views and join them in one labelled sheet."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tiles = []
    for name, angle in VIEWS.items():
        tile = render(mesh, angle, size)
        tile.save(out_dir / f"{mesh.name}_{name}.png")
        tiles.append((name, tile))
    W = size[0] * len(tiles)
    canvas = Image.new("RGB", (W, size[1] + 24), (255, 255, 255))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.load_default()
    except Exception:  # pragma: no cover
        font = None
    for k, (name, tile) in enumerate(tiles):
        canvas.paste(tile, (k * size[0], 24))
        draw.text((k * size[0] + 8, 6), f"{name} ({mesh.name}, {len(mesh.tris)} tris)", fill=(0, 0, 0), font=font)
    path = out_dir / f"{mesh.name}_sheet.png"
    canvas.save(path)
    return path
