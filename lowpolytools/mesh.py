"""Triangle mesh with one flat colour per face, plus the primitives used to block out characters.

Design rules (from the project style and the reference repos):
- Every triangle is stored explicitly; the triangle count is the real count, nothing hidden.
- Primitives are oriented outward (or inward with flip=True) so normals are correct for flat shading.
- Shapes come from a few primitives with parameters, not from subdivision.
"""
from __future__ import annotations

import math
from typing import Callable, Iterable, Optional, Sequence

import numpy as np

Vec = tuple  # (x, y, z)
Color = tuple  # (r, g, b) in 0..1
Tri = tuple  # (a, b, c, color)


def _v(p: Sequence[float]) -> Vec:
    return (float(p[0]), float(p[1]), float(p[2]))


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def _scale(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    length = math.sqrt(_dot(a, a))
    return (0.0, 0.0, 0.0) if length == 0 else _scale(a, 1.0 / length)


def _in_arc(angle: float, lo: float, hi: float) -> bool:
    """True if angle (radians) lies in the arc from lo to hi (radians, going counter-clockwise)."""
    span = (hi - lo) % (2 * math.pi)
    return ((angle - lo) % (2 * math.pi)) <= span


class Mesh:
    """Flat list of triangles. Each entry is (a, b, c, colour)."""

    def __init__(self, name: str = "mesh"):
        self.name = name
        self.tris: list[Tri] = []

    def __len__(self) -> int:
        return len(self.tris)

    # ----- editing -------------------------------------------------------------------------
    def add_tris(self, tris: Iterable[Tri]) -> "Mesh":
        self.tris.extend(tris)
        return self

    def add_mesh(self, other: "Mesh") -> "Mesh":
        self.tris.extend(other.tris)
        return self

    def keep(self, predicate: Callable[[Tri], bool]) -> "Mesh":
        self.tris = [t for t in self.tris if predicate(t)]
        return self

    def translate(self, dx: float, dy: float, dz: float) -> "Mesh":
        d = (dx, dy, dz)
        self.tris = [(_add(a, d), _add(b, d), _add(c, d), col) for a, b, c, col in self.tris]
        return self

    def mirror_x(self) -> "Mesh":
        """Return a copy mirrored across the x=0 plane (winding is flipped to keep normals outward)."""
        flip = lambda p: (-p[0], p[1], p[2])
        out = Mesh(self.name + "_mirror")
        out.tris = [(flip(a), flip(c), flip(b), col) for a, b, c, col in self.tris]
        return out

    # ----- reporting -----------------------------------------------------------------------
    def bounds(self) -> tuple[Vec, Vec]:
        pts = np.array([p for t in self.tris for p in t[:3]], dtype=float)
        return tuple(pts.min(axis=0)), tuple(pts.max(axis=0))

    def colours(self) -> dict[Color, int]:
        counts: dict[Color, int] = {}
        for *_, col in self.tris:
            counts[col] = counts.get(col, 0) + 1
        return counts


# ----- internal helpers ------------------------------------------------------------------------
def _orient(tris: list[Tri], centre: Vec, flip: bool = False) -> list[Tri]:
    """Drop degenerate triangles and make every normal point away from centre (toward it if flip)."""
    out: list[Tri] = []
    for a, b, c, col in tris:
        n = _cross(_sub(b, a), _sub(c, a))
        if _dot(n, n) < 1e-18:
            continue
        centroid = _scale(_add(_add(a, b), c), 1.0 / 3.0)
        outward = _dot(n, _sub(centroid, centre)) >= 0
        if outward != flip:
            out.append((a, c, b, col))
        else:
            out.append((a, b, c, col))
    return out


def _loft(ring_a: list[Vec], ring_b: list[Vec], col: Color, skip: Optional[Callable[[int], bool]] = None) -> list[Tri]:
    n = len(ring_a)
    tris: list[Tri] = []
    for i in range(n):
        if skip is not None and skip(i):
            continue
        j = (i + 1) % n
        tris.append((ring_a[i], ring_a[j], ring_b[j], col))
        tris.append((ring_a[i], ring_b[j], ring_b[i], col))
    return tris


def _fan(centre: Vec, ring: list[Vec], col: Color, reverse: bool = False) -> list[Tri]:
    n = len(ring)
    out = []
    for i in range(n):
        a, b = ring[i], ring[(i + 1) % n]
        out.append((centre, b, a, col) if reverse else (centre, a, b, col))
    return out


def _basis(direction: Vec) -> tuple[Vec, Vec]:
    d = _norm(direction)
    helper = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = _norm(_cross(d, helper))
    v = _cross(d, u)
    return u, v


# ----- primitives ------------------------------------------------------------------------------
def box(centre: Sequence[float], size: Sequence[float], colour: Color, name: str = "box") -> Mesh:
    cx, cy, cz = _v(centre)
    hx, hy, hz = (s / 2.0 for s in size)
    p = lambda sx, sy, sz: (cx + sx * hx, cy + sy * hy, cz + sz * hz)
    faces = [
        [p(-1, -1, 1), p(1, -1, 1), p(1, 1, 1), p(-1, 1, 1)],     # +z
        [p(1, -1, -1), p(-1, -1, -1), p(-1, 1, -1), p(1, 1, -1)],  # -z
        [p(1, -1, 1), p(1, -1, -1), p(1, 1, -1), p(1, 1, 1)],      # +x
        [p(-1, -1, -1), p(-1, -1, 1), p(-1, 1, 1), p(-1, 1, -1)],  # -x
        [p(-1, 1, 1), p(1, 1, 1), p(1, 1, -1), p(-1, 1, -1)],      # +y
        [p(-1, -1, -1), p(1, -1, -1), p(1, -1, 1), p(-1, -1, 1)],  # -y
    ]
    tris: list[Tri] = []
    for q in faces:
        tris += [(q[0], q[1], q[2], colour), (q[0], q[2], q[3], colour)]
    return Mesh(name).add_tris(_orient(tris, (cx, cy, cz)))


def tube(p0: Sequence[float], p1: Sequence[float], r0: float, r1: float, colour: Color,
         sides: int = 8, cap: bool = True, flip: bool = False, name: str = "tube") -> Mesh:
    """Tapered prism/cylinder from p0 (radius r0) to p1 (radius r1). sides=3 or 4 gives spikes and blades."""
    a, b = _v(p0), _v(p1)
    u, v = _basis(_sub(b, a))

    def ring(centre: Vec, r: float) -> list[Vec]:
        return [_add(centre, _scale(_add(_scale(u, math.cos(t)), _scale(v, math.sin(t))), r))
                for t in (2 * math.pi * i / sides for i in range(sides))]

    ra, rb = ring(a, r0), ring(b, r1)
    tris = _loft(ra, rb, colour)
    if cap:
        tris += _fan(a, ra, colour, reverse=True)
        tris += _fan(b, rb, colour)
    centre = _scale(_add(a, b), 0.5)
    return Mesh(name).add_tris(_orient(tris, centre, flip))


def lathe(profile: Sequence[tuple[float, float]], colour: Color, sides: int = 10,
          centre: tuple[float, float] = (0.0, 0.0), cut: Optional[tuple[float, float]] = None,
          cap: bool = True, flip: bool = False, name: str = "lathe") -> Mesh:
    """Surface of revolution around the vertical axis at (x=centre[0], z=centre[1]).

    profile: list of (y, radius) from bottom to top. Angle 0 points to +z (the character's front).
    cut: (lo, hi) in degrees; segments whose middle lies in that arc are left out (open front of a coat).
    """
    cx, cz = centre
    angles = [2 * math.pi * i / sides for i in range(sides)]
    rings = [[(cx + r * math.sin(t), y, cz + r * math.cos(t)) for t in angles] for y, r in profile]
    cut_rad = None
    if cut is not None:
        cut_rad = (math.radians(cut[0]), math.radians(cut[1]))
    tris: list[Tri] = []
    for k in range(len(profile) - 1):
        skip = None
        if cut_rad is not None:
            skip = lambda i: _in_arc(angles[i] + math.pi / sides, *cut_rad)
        tris += _loft(rings[k], rings[k + 1], colour, skip)
    if cap and cut is None:
        bottom_y, top_y = profile[0][0], profile[-1][0]
        tris += _fan((cx, bottom_y, cz), rings[0], colour, reverse=True)
        tris += _fan((cx, top_y, cz), rings[-1], colour)
    mid_y = sum(y for y, _ in profile) / len(profile)
    return Mesh(name).add_tris(_orient(tris, (cx, mid_y, cz), flip))


def ellipsoid(centre: Sequence[float], radii: Sequence[float], colour: Color,
              segs: int = 12, rings: int = 7, name: str = "ellipsoid") -> Mesh:
    cx, cy, cz = _v(centre)
    rx, ry, rz = radii
    grid = []
    for k in range(rings + 1):
        phi = math.pi * k / rings
        row = []
        for i in range(segs):
            th = 2 * math.pi * i / segs
            row.append((cx + rx * math.sin(phi) * math.sin(th),
                        cy + ry * math.cos(phi),
                        cz + rz * math.sin(phi) * math.cos(th)))
        grid.append(row)
    tris: list[Tri] = []
    for k in range(rings):
        tris += _loft(grid[k], grid[k + 1], colour)
    return Mesh(name).add_tris(_orient(tris, (cx, cy, cz)))


def decal(points: Sequence[tuple[float, float]], colour: Color, head: Sequence[float],
          lift: float = 0.012, name: str = "decal") -> Mesh:
    """Flat polygon painted on the front of an ellipsoid head.

    points: (x, y) offsets from the head centre, inside the front of the ellipsoid. The polygon is
    raised off the surface by `lift` along the surface normal, so facets never hide it.
    head: (cx, cy, cz, rx, ry, rz).
    """
    hx, hy, hz, rx, ry, rz = head
    lifted: list[Vec] = []
    for x, y in points:
        u, w = x / rx, (y) / ry
        z_front = hz + rz * math.sqrt(max(0.0, 1.0 - u * u - w * w))
        p = (hx + x, hy + y, z_front)
        n = _norm((x / (rx * rx), y / (ry * ry), (p[2] - hz) / (rz * rz)))
        lifted.append(_add(p, _scale(n, lift)))
    tris: list[Tri] = []
    if len(lifted) >= 3:
        centre = _scale(tuple(sum(p[i] for p in lifted) for i in range(3)), 1.0 / len(lifted))
        tris = _fan(centre, lifted, colour)
    return Mesh(name).add_tris(_orient(tris, (hx, hy, hz)))


def flat_polygon(points: Sequence[Sequence[float]], colour: Color, centre: Sequence[float],
                 name: str = "poly") -> Mesh:
    """Convex 3D polygon fanned from its centroid, oriented away from `centre` (e.g. the body centre)."""
    pts = [_v(p) for p in points]
    c = _scale(tuple(sum(p[i] for p in pts) for i in range(3)), 1.0 / len(pts))
    return Mesh(name).add_tris(_orient(_fan(c, pts, colour), _v(centre)))


def polygon_points(cx: float, cy: float, rx: float, ry: float, n: int = 10,
                   start: float = 0.0, span: float = 2 * math.pi) -> list[tuple[float, float]]:
    """Points on an ellipse arc (or full ellipse), used to draw eyes and mouths."""
    if span >= 2 * math.pi - 1e-9:
        steps = n
    else:
        steps = n - 1
    return [(cx + rx * math.cos(start + span * i / steps), cy + ry * math.sin(start + span * i / steps))
            for i in range(n)]
