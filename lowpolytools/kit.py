"""Ready-made character pieces. Characters pass their own numbers; the construction lives here.

Heads and faces are described in "drawing" coordinates (pixels of a reference close-up, or any flat sketch space)
through a pair of functions: to_space(cx, cy, depth) -> point, and from_space(point) -> (cx, cy).
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

from .geometry import Part, Point, normal, ring_along, ring_x, ring_z


def scale(parts: Sequence[Part], k: float) -> None:
    for part in parts:
        part.verts = [(x * k, y * k, z * k) for x, y, z in part.verts]


def pair(part: Part) -> list[Part]:
    """The part and its mirror. The part must be the right one: name ending in _R."""
    if not part.name.endswith("_R"):
        raise ValueError(f"{part.name}: the name of a mirrored part must end in _R")
    return [part, part.mirrored()]


class Face:
    """Head made of rings: (row, half width, centre x, front depth, back depth), in drawing coordinates."""

    def __init__(self, rows, to_space: Callable, from_space: Callable, sides: int = 14, square: float = 2.6):
        self.rows, self.to_space, self.from_space = sorted(rows), to_space, from_space
        self.sides, self.square = sides, square

    def depth(self, cx: float, cy: float) -> float:
        cy = min(max(cy, self.rows[0][0]), self.rows[-1][0])
        for a, b in zip(self.rows, self.rows[1:]):
            if a[0] <= cy <= b[0]:
                t = (cy - a[0]) / (b[0] - a[0])
                half, mid, front = (a[i] + (b[i] - a[i]) * t for i in (1, 2, 3))
                u = min(abs(cx - mid) / half, 1.0)
                return front * (1 - u ** self.square) ** (1 / self.square)
        return 0.0

    def mesh(self, paint, chin, crown, name: str = "HEAD") -> Part:
        rings, k = [], 2 / self.square
        for cy, half, mid, front, back in reversed(self.rows):
            ring = []
            for i in range(self.sides):
                a = 2 * math.pi * (i + .5) / self.sides - math.pi / 2
                c, s = math.cos(a), math.sin(a)
                x = mid + half * math.copysign(abs(c) ** k, c)
                ring.append(self.to_space(x, cy, -math.copysign(abs(s) ** k, s) * (front if s < 0 else back)))
            rings.append(ring)
        return Part(name, skin="head").loft(rings, paint, cap_start=chin, cap_end=crown)

    def plane(self, name: str, region, lift: float, columns: int, rows: int) -> Part:
        """Curved plane that floats `lift` in front of the skin. Its UVs cover `region`, the default expression."""
        l, t, r, b = region.world
        rings = []
        for j in range(rows + 1):
            cy = b + (t - b) * j / rows
            xs = [l + (r - l) * i / columns for i in range(columns + 1)]
            rings.append([self.to_space(x, cy, self.depth(x, cy) + lift) for x in xs])
        return Part(name, name.lower(), "head").loft(rings, region.project(self.from_space), closed=False)


def skull_cap(part: Part, arcs, light, end) -> Part:
    """Hair over the skull: half loops from the forehead to the nape, (y, top z, half width, lowest z)."""
    rings = []
    for y, top, half, low in arcs:
        ring = []
        for i in range(9):
            a = math.pi * (8 - i) / 8
            c = math.cos(a)
            ring.append((half * math.copysign(abs(c) ** .8, c), y, low + (top - low) * math.sin(a) ** .8))
        rings.append(ring)
    return part.loft(rings, light, closed=False, cap_end=end)


def spike(part: Part, base: Point, tip: Point, width: float, depth: float, light, shade) -> Part:
    """Pointed four-sided lock from a base to a tip. Faces that look down or inward take the shade tone."""
    d = [t - b for t, b in zip(tip, base)]
    size = math.sqrt(sum(c * c for c in d))
    d = [c / size for c in d]
    ref = (0.0, 1.0, 0.0) if abs(d[1]) < .8 else (0.0, 0.0, 1.0)
    u = [d[1] * ref[2] - d[2] * ref[1], d[2] * ref[0] - d[0] * ref[2], d[0] * ref[1] - d[1] * ref[0]]
    n = math.sqrt(sum(c * c for c in u))
    u = [c / n for c in u]
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    ring = lambda c, k: [tuple(c[i] + (u[i] * width * a + v[i] * depth * b) * k for i in range(3))
                         for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    middle = [b + (t - b) * .45 for b, t in zip(base, tip)]
    paint = lambda pts, nn: (shade if nn[2] < -.35 else light)(pts, nn)
    return part.loft([ring(base, .8), ring(middle, 1.0), ring(tip, 0)], paint, cap_start=shade)


def tail(part: Part, spine, paint, cap) -> Part:
    """Ponytail or braid along the YZ plane: (y, z, half width, half thickness), root to tip."""
    rings = []
    for i, (y, z, rx, ry) in enumerate(spine):
        a, b = spine[max(i - 1, 0)], spine[min(i + 1, len(spine) - 1)]
        rings.append(ring_along((0, a[0], a[1]), (0, b[0], b[1]), (0, y, z), rx, ry, 6))
    return part.loft(rings, paint, cap_start=cap)


def wrapped_sleeve(part: Part, rows, z: float, y: float, region, inside, n: int = 8) -> Part:
    """Sleeve along +X with rows (x, radius z, radius y). The region is painted with x across and facets down:
    0 front, 1 upper front, 2 top, 3 upper back, 4 back, 5 lower back, 6 underside, 7 lower front."""
    rings = [ring_x(x, rz, ry, z, y, n) for x, rz, ry in rows]
    base = len(part.verts)
    part.verts += [q for ring in rings for q in ring]
    for r in range(len(rings) - 1):
        for i in range(n):
            j, facet = (i + 1) % n, (3 - i) % n
            part.faces.append((base + r * n + i, base + r * n + j, base + (r + 1) * n + j, base + (r + 1) * n + i))
            part.uvs.append([region.uv(rows[q][0], facet + dv) for q, dv in
                             ((r, .49), (r, -.49), (r + 1, -.49), (r + 1, .49))])
    # Closed at the shoulder: a gap to the garment beside it shows cloth, not the background.
    part.faces.append(tuple(base + i for i in reversed(range(n))))
    part.uvs.append([region.uv(rows[0][0], 4)] * n)
    x, rz, ry = rows[-1]
    return part.loft([rings[-1], ring_x(x - .06, rz * .85, ry * .85, z, y, n)], inside, cap_end=inside)


def mitten(part: Part, x: float, z: float, size: float, light, shade) -> Part:
    """Hand along +X, palm down: four fingers as one wedge, and a thumb. `size` is wrist to fingertip."""
    paint = lambda pts, n: (shade if n[2] < -.5 else light)(pts, n)
    s = size / .34
    part.loft([ring_x(x + dx * s, rz * s, ry * s, z + dz * s, 0, 6) for dx, rz, ry, dz in
               ((0, .038, .050, -.01), (.09, .040, .066, -.005), (.17, .036, .070, 0), (.28, .026, .052, .004),
                (.34, .010, .024, .004))], paint, cap_end=paint)
    return part.loft([[(x + (cx + a * w) * s, (cy + b * w) * s, z + (cz + a * w * .5) * s)
                       for a, b in ((-1, 0), (0, -1), (1, 0), (0, 1))]
                      for cx, cy, cz, w in ((.09, -.050, -.01, .034), (.135, -.080, -.075, .028),
                                            (.175, -.095, -.135, .012))], paint, cap_end=paint)


def pump(part: Part, x: float, paint) -> Part:
    """High-heeled shoe, heel .16 high."""
    prof = [(-.265, .000, .020, .022), (-.225, .000, .050, .048), (-.150, .000, .078, .062), (-.080, .020, .075, .058),
            (.000, .080, .130, .050), (.070, .125, .215, .048), (.105, .150, .260, .030)]
    _shoe(part, x, prof, paint)
    return part.loft([[(x + sx * w, y + sy * w, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                      for w, y, z in ((.014, .100, .0), (.017, .098, .08), (.036, .075, .165))], paint, cap_start=paint)


def _shoe(part: Part, x: float, profile, paint) -> Part:
    """Side profile, toe to heel: (y, sole z, top z, half width)."""
    rings = [[(x - w, y, lo), (x + w, y, lo), (x + w, y, (lo + hi * 2) / 3), (x + w * .55, y, hi),
              (x - w * .55, y, hi), (x - w, y, (lo + hi * 2) / 3)] for y, lo, hi, w in reversed(profile)]
    return part.loft(rings, paint, cap_start=paint, cap_end=paint)


def sneaker(part: Part, x: float, upper, sole, size: float = 1.0) -> Part:
    """Chunky flat shoe with a separate sole."""
    s = size
    _shoe(part, x, [(y * s, .045 * s, hi * s, w * s) for y, hi, w in
                    ((-.30, .10, .060), (-.25, .15, .095), (-.12, .19, .105), (-.02, .27, .092), (.10, .28, .085),
                     (.15, .22, .070))], upper)
    return _shoe(part, x, [(y * s, 0, .055 * s, w * s) for y, w in
                           ((-.33, .065), (-.27, .108), (-.10, .116), (.10, .100), (.17, .080))], sole)


def limb(part: Part, rows, paint, start=None, end=None, n: int = 8) -> Part:
    """Vertical limb or trunk: (z, centre x, half width, front, back, centre y), bottom to top."""
    return part.loft([ring_z(z, a, f, b, n, cx, cy) for z, cx, a, f, b, cy in rows], paint, cap_start=start, cap_end=end)


def sheet(part: Part, rings, outside, lining, edge=None, border: float = .12) -> Part:
    """Open cloth (coat, cape, skirt) with a lining. The lining lies a hair's breadth inside the cloth, and the
    material hides faces that look away, so it can never come through the outside when the cloth bends.
    `edge` paints a narrow border along both ends of the lining: the folded hem."""
    if edge:
        near = lambda a, b: tuple(x + (y - x) * border for x, y in zip(a, b))
        rings = [[r[0], near(r[0], r[1]), *r[1:-1], near(r[-1], r[-2]), r[-1]] for r in rings]
    first, start = len(part.faces), len(part.verts)
    part.loft(rings, outside, closed=False)
    out = [[0.0, 0.0, 0.0] for _ in part.verts]
    for face in part.faces[first:]:
        n = normal([part.verts[i] for i in face])
        for i in face:
            out[i] = [a + b for a, b in zip(out[i], n)]
    points = part.verts[start:]
    gap = .0015 * max(max(p[i] for p in points) - min(p[i] for p in points) for i in range(3))
    inside = []
    for p, n in zip(points, out[start:]):
        size = math.sqrt(sum(c * c for c in n)) or 1
        inside.append(tuple(a - b / size * gap for a, b in zip(p, n)))
    width = len(rings[0])
    back = [inside[i:i + width][::-1] for i in range(0, len(inside), width)]
    if not edge:
        return part.loft(back, lining, closed=False)
    part.loft([r[:2] for r in back], edge, closed=False)
    part.loft([r[1:-1] for r in back], lining, closed=False)
    return part.loft([r[-2:] for r in back], edge, closed=False)


def ear(part: Part, at: Point, height: float, light, shade, point: float = 0.0) -> Part:
    """Right ear with rim and hollow. `at` is where its middle meets the head; point > 0 makes it pointed."""
    #           back, up, out, as shares of the height; lobe first, then up the back
    outline = [(-.04, -.50, .03), (.15, -.46, .11), (.36, -.08, .27), (.46 + point * .5, .24 + point, .36),
               (.28, .47 + point * .3, .30), (.02, .42, .12), (-.10, .08, .04)]
    x, y, z = at
    place = lambda b, u, o: (x + o * height, y + b * height, z + u * height)
    rim = [place(*q) for q in outline]
    root = [place(b * .7, u * .75, -.12) for b, u, _ in outline]
    mid = [sum(q[i] for q in outline) / len(outline) for i in range(3)]
    hollow = [place(*(m + (c - m) * .60 for c, m in zip((b, u), mid)), mid[2] - .06 + (o - mid[2]) * .6) for b, u, o in outline]
    part.loft([root, rim, hollow], light, cap_end=shade)
    # A larger copy behind, in the shade tone, reads as the drawn line that parts the ear from the head.
    base = len(part.verts)
    part.verts += [place(mid[0] + (b - mid[0]) * 1.22, mid[1] + (u - mid[1]) * 1.16, o * .55) for b, u, o in outline]
    part.face(range(base, base + len(outline)), shade)
    return part


def nose(part: Part, face: Face, cx: float, cy: float, size: float, light, shade) -> Part:
    """Small wedge that gives the profile a nose. (cx, cy) is its tip in the drawing; size is its length there."""
    depth = lambda px, py: face.depth(px, py) - .003 * abs(face.rows[0][3])
    unit = abs(face.to_space(cx + size, cy, 0)[0] - face.to_space(cx, cy, 0)[0])
    top, left, right, low = ((cx, cy - size), (cx - size * .34, cy + size * .12), (cx + size * .34, cy + size * .12),
                             (cx, cy + size * .28))
    base = len(part.verts)
    part.verts += [face.to_space(*q, depth(*q)) for q in (top, left, right, low)]
    part.verts.append(face.to_space(cx, cy, face.depth(cx, cy) + unit * .6))
    for a, b, paint in ((0, 1, light), (1, 3, shade), (3, 2, shade), (2, 0, light)):
        part.face((base + a, base + b, base + 4), paint)
    return part


def combed(region, centre, locks, light, dark):
    """Painter for the back of the head: long triangles drawn from the hairline toward a tie, crown or parting.
    The region is in (x, z) and already filled with the light tone. locks: [(x, z, width)] at the hairline."""
    for x, z, width in locks:
        region.poly([(x - width / 2, z), (x + width / 2, z), centre], dark)
    return lambda pts, n: [region.uv(q[0], q[2]) for q in pts] if n[1] > .05 else light(pts, n)
