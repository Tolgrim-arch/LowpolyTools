"""Low-poly mesh building blocks. Pure Python, no Blender.

Axes follow Blender: +X is the viewer's right, -Y is the character's front, +Z is up.
A Part is one object with shared vertices, polygon faces and one UV per face corner.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Sequence

Point = tuple[float, float, float]
UV = tuple[float, float]
# Receives the face's corner points and its unit normal, returns one UV per corner.
Painter = Callable[[list[Point], Point], list[UV]]


def normal(pts: Sequence[Point]) -> Point:
    """Newell normal: also right for concave or slightly bent polygons."""
    nx = ny = nz = 0.0
    for (x0, y0, z0), (x1, y1, z1) in zip(pts, list(pts[1:]) + [pts[0]]):
        nx += (y0 - y1) * (z0 + z1)
        ny += (z0 - z1) * (x0 + x1)
        nz += (x0 - x1) * (y0 + y1)
    size = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    return nx / size, ny / size, nz / size


@dataclass
class Part:
    name: str
    texture: str = "body"
    # Bones that move the part: one name, a chain such as "upper_arm_r>lower_arm_r", or a function
    # point -> {bone: weight} (see rig.panels).
    skin: str | Callable = ""
    verts: list[Point] = field(default_factory=list)
    faces: list[tuple[int, ...]] = field(default_factory=list)
    uvs: list[list[UV]] = field(default_factory=list)

    def triangles(self) -> int:
        return sum(len(f) - 2 for f in self.faces)

    def face(self, idx: Sequence[int], paint: Painter) -> None:
        clean = [i for k, i in enumerate(idx) if self.verts[i] != self.verts[idx[k - 1]]]
        if len(clean) < 3:
            return
        pts = [self.verts[i] for i in clean]
        self.faces.append(tuple(clean))
        self.uvs.append(paint(pts, normal(pts)))

    def loft(self, rings: Sequence[Sequence[Point]], paint: Painter, closed: bool = True,
             cap_start: Painter | None = None, cap_end: Painter | None = None) -> "Part":
        """Join rings of equal length with quads. Rings run counter-clockwise seen from the end side."""
        base, n = len(self.verts), len(rings[0])
        for ring in rings:
            if len(ring) != n:
                raise ValueError(f"{self.name}: rings must have the same number of points")
            self.verts += [tuple(map(float, p)) for p in ring]
        for r in range(len(rings) - 1):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                a, b = base + r * n, base + (r + 1) * n
                self.face((a + i, a + j, b + j, b + i), paint)
        if cap_start:
            self.face([base + i for i in reversed(range(n))], cap_start)
        if cap_end:
            self.face([base + (len(rings) - 1) * n + i for i in range(n)], cap_end)
        return self

    def slab(self, outline: Sequence[Point], thickness: float, front: Painter, side: Painter,
             shrink: float = 0.75) -> "Part":
        """Angular block from a front outline (may be concave), closed toward the back. Used for hair locks."""
        pts = [tuple(map(float, p)) for p in outline]
        if normal(pts)[1] > 0:
            pts.reverse()
        n, base = len(pts), len(self.verts)
        # Shrink across, not along, so tips stay long.
        self.verts += pts
        back = []
        for i, (x, y, z) in enumerate(pts):
            px, _, pz = pts[i - 1]
            qx, _, qz = pts[(i + 1) % n]
            tx, tz = qx - px, qz - pz
            size = math.hypot(tx, tz) or 1.0
            inset = thickness * (1 - shrink)
            back.append((x - tz / size * inset, y + thickness, z + tx / size * inset))
        self.verts += back
        self.face(range(base, base + n), front)
        self.face([base + n + i for i in reversed(range(n))], side)
        for i in range(n):
            j = (i + 1) % n
            self.face((base + j, base + i, base + n + i, base + n + j), side)
        return self

    def repaint(self, paint: Painter) -> "Part":
        """Paint every face again. For a mirrored part whose drawing differs from the other side."""
        self.uvs = [paint(pts, normal(pts)) for pts in ([self.verts[i] for i in f] for f in self.faces)]
        return self

    def mirrored(self) -> "Part":
        """The left copy of a right part, across X = 0. UVs are kept, so the painting is mirrored too."""
        out = Part(self.name[:-1] + "L", self.texture, mirrored_skin(self.skin), [(-x, y, z) for x, y, z in self.verts])
        out.faces = [tuple(reversed(f)) for f in self.faces]
        out.uvs = [list(reversed(u)) for u in self.uvs]
        return out


def mirrored_skin(right):
    if hasattr(right, "mirrored"):   # rig.Soft
        return right.mirrored()
    if callable(right):
        return lambda p: {_other_side(b): w for b, w in right((-p[0], p[1], p[2])).items()}
    return ">".join(_other_side(b) for b in right.split(">"))


def _other_side(bone: str) -> str:
    return bone[:-1] + {"r": "l", "l": "r"}[bone[-1]] if bone[-2:] in ("_r", "_l") else bone


def ring_z(z: float, half: float, front: float, back: float, n: int = 10, cx: float = 0.0, cy: float = 0.0,
           square: float = 1.0) -> list[Point]:
    """Horizontal ring. front/back are depths from cy; square < 1 makes it boxier."""
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n - math.pi / 2
        c, s = math.cos(a), math.sin(a)
        c, s = math.copysign(abs(c) ** square, c), math.copysign(abs(s) ** square, s)
        out.append((cx + half * c, cy + (front if s < 0 else back) * s, z))
    return out


def ring_x(x: float, r_z: float, r_y: float, cz: float, cy: float = 0.0, n: int = 8) -> list[Point]:
    """Ring around the X axis (arms). Has a flat facet toward the front."""
    k = 1 / math.cos(math.pi / n)
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        out.append((x, cy + r_y * k * math.cos(a), cz + r_z * k * math.sin(a)))
    return out


def ring_along(p: Point, q: Point, at: Point, rx: float, ry: float, n: int = 6) -> list[Point]:
    """Ring at `at`, square to the direction p -> q that lies in the YZ plane (feet, ponytail)."""
    dy, dz = q[1] - p[1], q[2] - p[2]
    size = math.hypot(dy, dz) or 1.0
    uy, uz = -dz / size, dy / size
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + 0.5) / n
        out.append((at[0] - rx * math.cos(a), at[1] + ry * math.sin(a) * uy, at[2] + ry * math.sin(a) * uz))
    return out
