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


def jaw(top, tip, sharp: float = .7, steps: int = 4) -> list[tuple]:
    """Face rows from the cheeks `top` down to the chin `tip`, both (row, half width, centre x, front, back).
    sharp 0 is a round jaw, 1 a straight V. Leave `top` out of your own rows."""
    rows = []
    for i in range(steps + 1):
        t = 1 - (1 - i / steps) ** 1.25   # closer rows near the tip, where the outline turns
        t = i / steps if i in (0, steps) else t
        width = (1 - sharp) * math.sqrt(1 - t * t) + sharp * (1 - t) ** .8
        row, mid, front = (top[k] + (tip[k] - top[k]) * t for k in (0, 2, 3))
        back = tip[4] + (top[4] - tip[4]) * (1 - t) ** .7
        rows.append((row, tip[1] + (top[1] - tip[1]) * width, mid, front, back))
    return rows


def _relief(rows, brow: float, eyes: float, mouth: float, chin: float) -> list[tuple]:
    """Rows with the front pushed in or out at each feature, as a share of the depth of the face. Adds the rows that are missing."""
    tip, deep = rows[-1][0], max(r[3] for r in rows)
    marks = [(brow - (tip - brow) * .35, 0), (brow, .045), (eyes, -.055), (mouth - (mouth - eyes) * .3, .0), (mouth, .055),
             ((mouth + chin) / 2, -.035), (chin, .055), (tip, .0)]
    def between(points, y):
        for a, b in zip(points, points[1:]):
            if a[0] <= y <= b[0]:
                t = (y - a[0]) / ((b[0] - a[0]) or 1)
                return [p + (q - p) * t for p, q in zip(a, b)]
    rows, near = [tuple(r) for r in rows], .035 * (tip - rows[0][0])
    for y, _ in (marks[1], marks[2], marks[4], marks[5], marks[6]):
        close = [i for i, r in enumerate(rows[:-1]) if abs(r[0] - y) < near]
        if close:       # slide a row that is almost there, along the outline
            i = min(close, key=lambda i: abs(rows[i][0] - y))
            rows[i] = tuple(between(rows, y))
        else:
            rows = sorted([*rows, tuple(between(rows, y))])
    return [(y, half, mid, front + deep * (between(marks, y) or (0, 0))[1], back) for y, half, mid, front, back in rows]


class Face:
    """Head made of rings: (row, half width, centre x, front depth, back depth), in drawing coordinates.
    `square` is how flat the front of the face is; `chin` is the same at the tip of the jaw, where 2 is round and less
    is a wedge. A flat chin looks narrow from the front and wide from three quarters.
    `features` are the rows of brow, eyes, mouth and chin in the drawing. With them the face gets relief from the side (brow,
    eye hollow, lips, dent and chin) where rows of equal depth would make a wall; the front view does not change."""

    def __init__(self, rows, to_space: Callable, from_space: Callable, sides: int = 14, square: float = 2.6,
                 chin: float = 1.5, features: Sequence[float] | None = None):
        if features:
            rows = _relief(sorted(rows), *features)
        self.rows, self.to_space, self.from_space = sorted(rows), to_space, from_space
        self.sides, self.square, self.chin = sides, square, chin

    def bend(self, cy: float, half: float) -> float:
        wide = max(self.rows, key=lambda r: r[1])
        return self.square if cy <= wide[0] else self.chin + (self.square - self.chin) * min(half / wide[1], 1) ** 1.5

    def _along(self, cy: float, front: float, back: float) -> tuple[float, float, float]:
        """Middle and the two radii of a ring, front to back. Under the cheeks the ring moves forward with the chin,
        so a negative `back` (the ring ends in front of the neck) makes the jaw rise towards the ears."""
        if cy <= max(self.rows, key=lambda r: r[1])[0]:
            return 0.0, front, back
        return (front - back) / 2, (front + back) / 2, (front + back) / 2

    def depth(self, cx: float, cy: float) -> float:
        cy = min(max(cy, self.rows[0][0]), self.rows[-1][0])
        for a, b in zip(self.rows, self.rows[1:]):
            if a[0] <= cy <= b[0]:
                t = (cy - a[0]) / (b[0] - a[0])
                half, mid, front, back = (a[i] + (b[i] - a[i]) * t for i in (1, 2, 3, 4))
                middle, front, _ = self._along(cy, front, back)
                u = min(abs(cx - mid) / half, 1.0)
                k = self.bend(cy, half)
                return middle + front * (1 - u ** k) ** (1 / k)
        return 0.0

    def over(self, cx: float, cy: float, lift: float = 1.5) -> Point:
        """Point just in front of the skin at (cx, cy). Locks that frame the face go through these: placed by eye from the
        front, they end up so far forward that they hide it from the side."""
        return self.to_space(cx, cy, self.depth(cx, cy) + lift)

    def _ring(self, row) -> list[tuple[float, float]]:
        """(x, depth) of the points of one ring, in drawing coordinates."""
        cy, half, mid, front, back = row
        out, k = [], 2 / self.bend(cy, half)
        middle, front, back = self._along(cy, front, back)
        for i in range(self.sides):
            a = 2 * math.pi * (i + .5) / self.sides - math.pi / 2
            c, s = math.cos(a), math.sin(a)
            out.append((mid + half * math.copysign(abs(c) ** k, c),
                        middle - math.copysign(abs(s) ** k, s) * (front if s < 0 else back)))
        return out

    def mesh(self, paint, chin, crown, name: str = "HEAD") -> Part:
        rings = [[self.to_space(x, row[0], depth) for x, depth in self._ring(row)] for row in reversed(self.rows)]
        return Part(name, skin="head").loft(rings, paint, cap_start=chin, cap_end=crown)

    def plane(self, name: str, region, lift: float) -> Part:
        """The front facets of the head themselves, cut to `region` and floating `lift` over the skin. As it bends where
        the skin bends, the paint never sinks into the face nor hangs beyond the cheek when the head turns.
        Its UVs cover `region`, the default expression."""
        left, top, right, bottom = region.world
        part, spots, facing = Part(name, name.lower(), "head"), {}, {}
        facets = []
        front = sorted((i for i in range(self.sides) if math.sin(2 * math.pi * (i + .5) / self.sides - math.pi / 2) < 1e-9),
                       key=lambda i: math.cos(2 * math.pi * (i + .5) / self.sides - math.pi / 2))
        for low, high in zip(self.rows, self.rows[1:]):
            one, two = self._ring(low), self._ring(high)
            for i, j in zip(front, front[1:]):
                quad = [(one[i][0], low[0], one[i][1]), (one[j][0], low[0], one[j][1]),
                        (two[j][0], high[0], two[j][1]), (two[i][0], high[0], two[i][1])]
                for axis, limit, side in ((0, left, 1), (0, right, -1), (1, top, 1), (1, bottom, -1)):
                    quad = _cut(quad, axis, limit, side)
                quad = [q for k, q in enumerate(quad) if math.dist(q, quad[k - 1]) > 1e-6]
                if len(quad) > 2 and abs(normal([self.to_space(*q) for q in quad])[2]) < .85:   # not under the jaw
                    facets.append(quad)
        facets = _joined(facets, self.to_space, lift * .3)
        for facet in facets:
            n = normal([self.to_space(*q) for q in facet])
            if n[1] > 0:
                facet.reverse()
                n = tuple(-c for c in n)
            for q in facet:
                key = tuple(round(c, 4) for c in q)
                facing[key] = tuple(x + y for x, y in zip(facing.get(key, (0, 0, 0)), n))
        for key, n in facing.items():
            size, at = math.hypot(*n), self.to_space(*key)
            spots[key] = len(part.verts)
            part.verts.append(tuple(c + d / size * lift for c, d in zip(at, n)))
        for facet in facets:
            part.face([spots[tuple(round(c, 4) for c in q)] for q in facet],
                      lambda pts, n, facet=facet: [region.uv(q[0], q[1]) for q in facet])
        return part


def _joined(facets: list, to_space: Callable, tolerance: float) -> list:
    """Neighbouring facets that lie on one plane, made one, as long as the result has no hollow corner."""
    facets = [[tuple(round(c, 6) for c in q) for q in f] for f in facets]
    space = lambda f: [to_space(*q) for q in f]
    turn = lambda p, q, r: (q[0] - p[0]) * (r[1] - q[1]) - (q[1] - p[1]) * (r[0] - q[0])
    def union(f, g):
        for i in range(len(f)):
            p, q = f[i], f[(i + 1) % len(f)]
            if q in g and g[(g.index(q) + 1) % len(g)] == p:
                k = g.index(p)
                n, one = normal(space(f)), space(f)[0]
                if any(abs(sum(a * (x - y) for a, x, y in zip(n, v, one))) > tolerance for v in space(g)):
                    return None
                whole = f[i + 1:] + f[:i + 1] + (g[k:] + g[:k])[1:-1]
                used = {v for h in facets if h is not f and h is not g for v in h}
                size = max(math.dist(u[:2], v[:2]) for u in whole for v in whole)
                corners = [turn(whole[j - 1], v, whole[(j + 1) % len(whole)]) / size ** 2 for j, v in enumerate(whole)]
                if min(corners) < -.03 and max(corners) > .03:
                    return None
                return [v for v, c in zip(whole, corners) if v in used or abs(c) > 1e-3]
        return None
    done = False
    while not done:
        done = True
        for f, g in ((f, g) for f in facets for g in facets if f is not g):
            whole = union(f, g)
            if whole:
                facets, done = [h for h in facets if h is not f and h is not g] + [whole], False
                break
    for v in sorted({v for f in facets for v in f}):   # points on a straight edge, for every facet that uses them
        at = [(f, f.index(v)) for f in facets if v in f]
        if all(len(f) > 3 and _off(space(f)[i - 1], to_space(*v), space(f)[(i + 1) % len(f)]) < tolerance / 2 for f, i in at):
            for f, i in at:
                del f[i]
    return facets


def _off(a, m, b) -> float:
    """Distance from m to the segment a-b."""
    ab = [q - p for p, q in zip(a, b)]
    t = sum((p - q) * d for p, q, d in zip(m, a, ab)) / (sum(d * d for d in ab) or 1)
    return math.dist(m, [p + d * min(max(t, 0), 1) for p, d in zip(a, ab)])


def _cut(polygon, axis: int, limit: float, side: int) -> list:
    """The part of a polygon on one side of a limit along an axis."""
    out, inside = [], lambda p: (p[axis] - limit) * side >= 0
    for p, q in zip(polygon, polygon[1:] + polygon[:1]):
        if inside(p):
            out.append(p)
        if inside(p) != inside(q):
            t = (limit - p[axis]) / (q[axis] - p[axis])
            out.append(tuple(a + (b - a) * t for a, b in zip(p, q)))
    return out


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
    """Ponytail or braid along the YZ plane: (y, z, half width, half thickness), root to tip. End in 0, 0 for a point."""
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


def hand(part: Part, wrist: Point, size: float, tall: float, deep: float, paint) -> Part:
    """Hand along +X, palm down: palm, index finger, the other three as one, and a thumb. It starts on a six-sided wrist
    of half height `tall` and half depth `deep`; `size` is wrist to fingertips. For a simpler one, see `mitten`."""
    x, y, z = wrist
    s = size
    ring = lambda dx, up, wide, dy, dz: [(x + dx * s, y + dy * s - wide * math.cos(a), z + dz * s + up * math.sin(a))
                                         for a in (math.pi / 2 - i * math.pi / 3 for i in range(6))]
    rings = [ring(0, tall, deep, 0, 0), ring(.20, .085 * s, .150 * s, -.01, 0), ring(.46, .070 * s, .195 * s, -.005, -.005)]
    part.loft(rings, paint, cap_end=paint)
    # Fingers: boxes from the knuckles, (along, middle in depth, half depth, middle height, half height).
    def finger(rows):
        part.loft([[(x + dx * s, y + (cy + a * w) * s, z + (cz + b * h) * s) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
                   for dx, cy, w, cz, h in rows], paint, cap_end=paint)
    finger([(.42, .068, .122, -.005, .055), (.72, .070, .112, -.030, .050), (.98, .055, .075, -.085, .030)])
    finger([(.42, -.130, .062, -.005, .055), (.72, -.150, .056, -.015, .048), (.97, -.155, .036, -.050, .028)])
    thumb = [(.10, -.10, -.03, .085), (.30, -.27, -.09, .070), (.52, -.36, -.15, .038)]
    return part.loft([[(x + (cx + a * w * .7) * s, y + (cy + a * w * .7) * s, z + (cz + b * w * .8) * s)
                       for a, b in ((-1, 0), (0, -1), (1, 0), (0, 1))] for cx, cy, cz, w in thumb], paint, cap_end=paint)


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


def ear(part: Part, at: Point, height: float, light, shade, point: float = 0.0, deep=None, small: bool = False, lean: float = 0.0) -> Part:
    """Right ear: lobe, a rim that is thicker at the lobe and folds over at the top, the ridge inside it, a sunk bowl
    and the flap in front of it. `at` is where its middle meets the head; point > 0 makes it pointed; `deep` is the
    colour of the bowl (default: shade). `small` leaves out the points that do not show on a head under a sixth of the height;
    `lean` tucks the lobe in, so that it follows a narrow jaw instead of hanging beside it."""
    #           back, up, out, as shares of the height; lobe first, then up the back and down the front
    outline = [(-.02, -.50, .04), (.14, -.46, .10), (.25, -.27, .17), (.41, .10, .29), (.45 + point * .5, .33 + point, .33),
               (.27, .49 + point * .4, .29), (.02, .44, .13), (-.09, .16, .04), (-.08, -.20, .03)]
    fold = [(.05, -.26, .07), (.11, -.27, .09), (.18, -.17, .13), (.29, .12, .22), (.31 + point * .3, .28 + point * .7, .25),
            (.20, .37 + point * .3, .22), (.05, .31, .13), (.00, .12, .06), (.00, -.10, .05)]
    if small:
        outline, fold = ([ring[i] for i in (0, 1, 3, 4, 5, 6, 8)] for ring in (outline, fold))
    x, y, z = at
    place = lambda b, u, o: (x + (o + min(u, 0) * lean) * height, y + b * height, z + u * height)
    root = [place(b * .7, u * .75, -.12) for b, u, _ in outline]
    rim, edge = [place(*q) for q in outline], [place(*q) for q in fold]
    part.loft([root, rim, edge], light)
    part.loft([edge, [place(b * .96 + .01, u * .94, o - .07) for b, u, o in fold]], shade, cap_end=deep or shade)
    # The ridge inside: a leaning wedge that leaves the upper bowl behind it and the lower one in front.
    ridge = [(.08, .24, .16), (.19, .20, .21), (.21, -.02, .18), (.12, -.17, .11), (.13, .02, .13)]
    base = len(part.verts)
    part.verts += [place(*q) for q in ridge]
    part.face([base + i for i in reversed(range(len(ridge)))], light)
    # The flap that covers the front of the bowl.
    base = len(part.verts)
    part.verts += [place(*q) for q in ((-.085, .10, .05), (.055, -.01, .11), (.02, -.16, .08), (-.08, -.20, .04))]
    part.face([base + i for i in reversed(range(4))], light)
    # A larger copy behind, in the shade tone, reads as the drawn line that parts the ear from the head.
    mid = [sum(q[i] for q in outline) / len(outline) for i in range(2)]
    base = len(part.verts)
    part.verts += [place(mid[0] + (b - mid[0]) * 1.13, mid[1] + (u - mid[1]) * (.97 if small and u < 0 else 1.09), o * .55) for b, u, o in outline]
    part.face(range(base, base + len(outline)), shade)
    return part


def nose(part: Part, face: Face, cx: float, cy: float, size: float, light, shade, out: float = .6, bridge: float = 1.0,
         sink: float | None = None) -> Part:
    """Small wedge that gives the profile a nose. (cx, cy) is its tip in the drawing; size is its length there, and `out`
    how far it stands out, as a share of it. `bridge` makes the ridge start that many lengths higher, near the eyes:
    with 1 it looks like a loose triangle in profile. `sink` is how deep its base goes under the skin: raise it if a gap
    shows behind the nose."""
    sink = .003 * abs(face.rows[0][3]) if sink is None else sink
    depth = lambda px, py: face.depth(px, py) - sink
    unit = abs(face.to_space(cx + size, cy, 0)[0] - face.to_space(cx, cy, 0)[0])
    deep = abs(face.to_space(cx, cy, 1)[1] - face.to_space(cx, cy, 0)[1])   # depth may be in pixels too
    top, left, right, low = ((cx, cy - size * bridge), (cx - size * .34, cy + size * .12), (cx + size * .34, cy + size * .12),
                             (cx, cy + size * .28))
    base = len(part.verts)
    part.verts += [face.to_space(*q, depth(*q)) for q in (top, left, right, low)]
    part.verts.append(face.to_space(cx, cy, face.depth(cx, cy) + unit * out / deep))
    for a, b, paint in ((0, 1, light), (1, 3, shade), (3, 2, shade), (2, 0, light)):
        part.face((base + a, base + b, base + 4), paint)
    return part


def combed(region, centre, locks, light, dark):
    """Painter for the back of the head: long triangles drawn from the hairline toward a tie, crown or parting.
    The region is in (x, z) and already filled with the light tone. locks: [(x, z, width)] at the hairline."""
    for x, z, width in locks:
        region.poly([(x - width / 2, z), (x + width / 2, z), centre], dark)
    return lambda pts, n: [region.uv(q[0], q[2]) for q in pts] if n[1] > .05 else light(pts, n)


def _frames(spine):
    """Two axes across a 3D path at each point, carried along it so that the tube does not twist."""
    unit = lambda v: tuple(c / (math.sqrt(sum(q * q for q in v)) or 1) for c in v)
    cross = lambda a, b: (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    ways = []
    for i in range(len(spine)):
        a, b = spine[max(i - 1, 0)], spine[min(i + 1, len(spine) - 1)]
        ways.append(unit(tuple(q - p for p, q in zip(a, b))))
    d = ways[0]
    u = unit(cross((0, 1, 0) if abs(d[1]) < .9 else (0, 0, 1), d))
    out = []
    for d in ways:
        k = sum(p * q for p, q in zip(u, d))
        u = unit(tuple(p - k * q for p, q in zip(u, d)))
        out.append((u, cross(d, u)))
    return out


def tube(part: Part, spine, paint=None, n: int = 6, region=None, start=None, end=None) -> Part:
    """Horn, tail, wing bone, loose strand: a path in space, [(x, y, z, radius)] or (x, y, z, radius, other radius).
    Radius 0 closes it to a point. With `region` the drawing runs along it: x from 0 (root) to 1 (tip), y from 0 to n round it."""
    rings, base = [], len(part.verts)
    for (x, y, z, *r), (u, v) in zip(spine, _frames([p[:3] for p in spine])):
        ring = []
        for i in range(n):
            a = 2 * math.pi * (i + .5) / n
            c, s = r[0] * math.cos(a), r[-1] * math.sin(a)
            ring.append(tuple(o + c * p + s * q for o, p, q in zip((x, y, z), u, v)))
        rings.append(ring)
    if region is None:
        return part.loft(rings, paint, cap_start=start, cap_end=end)
    size = [0.0]
    for a, b in zip(spine, spine[1:]):
        size.append(size[-1] + math.dist(a[:3], b[:3]))
    part.verts += [p for ring in rings for p in ring]
    for r in range(len(rings) - 1):
        for i in range(n):
            j, a, b = (i + 1) % n, size[r] / size[-1], size[r + 1] / size[-1]
            corners = [(r, i, a, i), (r, j, a, i + 1), (r + 1, j, b, i + 1), (r + 1, i, b, i)]
            if spine[r + 1][3] == 0:
                corners = corners[:2] + [(r + 1, i, b, i + .5)]
            part.faces.append(tuple(base + q * n + k for q, k, _, _ in corners))
            part.uvs.append([region.uv(t, f) for _, _, t, f in corners])
    if start:
        part.face([base + i for i in reversed(range(n))], start)
    if end:
        part.face([base + (len(rings) - 1) * n + i for i in range(n)], end)
    return part


def ribbon(part: Part, rows, paint, back, rim: float = 0.0, rim_rows: int | None = None) -> Part:
    """Lock of hair as a bent sheet: rows from root to tip, each the same number of points across (outer edge, ridge,
    inner edge). The ridge gives it volume with few triangles. A row whose points coincide is a tip.
    `back` paints the inside. rim > 0 shows that much of the inside along the outer edge, down to `rim_rows`: a drawn outline."""
    rows = [[tuple(map(float, p)) for p in r] for r in rows]
    a = normal([rows[0][0], rows[0][-1], rows[1][-1], rows[1][0]])
    gap = .003 * math.dist(rows[0][0], rows[-1][0])   # closer than this, renderers mix up both sides
    front = rows if a[1] < 0 else [r[::-1] for r in rows]
    part.loft(front, paint, closed=False)
    part.loft([[(x, y + gap, z) for x, y, z in r[::-1]] for r in front], back, closed=False)
    if rim:   # a flat strip outside the outer edge, turned to the viewer
        edge = [r[0] for r in rows[:rim_rows]]
        s = 1 if rows[len(rows) // 2][0][0] > rows[len(rows) // 2][-1][0] else -1
        strip = [[e, (e[0] + s * rim, e[1] + rim * .3, e[2] + rim * .5)] for e in edge]
        if normal([strip[0][0], strip[0][1], strip[1][1], strip[1][0]])[1] > 0:
            strip = [r[::-1] for r in strip]
        part.loft(strip, back, closed=False)
    return part


def frame(part: Part, corners, width: float, thickness: float, light, shade) -> Part:
    """Hollow plate with straight sides (buckle, ring, brooch, hair clip). corners: 3D points, in order; it faces the viewer."""
    pts = [tuple(map(float, p)) for p in corners]
    if normal(pts)[1] > 0:
        pts.reverse()
    n, middle = len(pts), [sum(p[i] for p in pts) / len(pts) for i in range(3)]
    inner = []
    for p in pts:
        far = math.dist(p, middle)
        inner.append(tuple(c + (m - c) * min(width * 1.4 / far, .8) for c, m in zip(p, middle)))
    base = len(part.verts)
    back = [(x, y + thickness, z) for x, y, z in pts]
    part.verts += pts + inner + back
    for i in range(n):
        j = (i + 1) % n
        part.face((base + i, base + j, base + n + j, base + n + i), light)
        part.face((base + j, base + i, base + 2 * n + i, base + 2 * n + j), shade)
    return part


def bar(part: Part, a: Point, b: Point, width: float, thickness: float, light, shade) -> Part:
    """Small block from a to b: belt loop, earring, hair pin, chain link. `trim` takes its back off where nobody sees it."""
    dx, dz = b[0] - a[0], b[2] - a[2]
    size = math.hypot(dx, dz) or 1
    u, w = -dz / size * width / 2, dx / size * width / 2
    pts = [(a[0] + u, a[1], a[2] + w), (a[0] - u, a[1], a[2] - w), (b[0] - u, b[1], b[2] - w), (b[0] + u, b[1], b[2] + w)]
    if normal(pts)[1] > 0:
        pts.reverse()
    base = len(part.verts)
    part.verts += pts + [(x, y + thickness, z) for x, y, z in pts]
    part.face(range(base, base + 4), light)
    for i in range(4):
        j = (i + 1) % 4
        part.face((base + j, base + i, base + 4 + i, base + 4 + j), shade)
    part.face([base + 4 + i for i in reversed(range(4))], shade)
    return part


def stud(part: Part, at: Point, out: Point, size: float, light, shade) -> Part:
    """Pointed stud: a square base at `at` and a tip at `at` + `out`."""
    tip = tuple(p + q for p, q in zip(at, out))
    (u, v), _ = _frames([at, tip])
    base = len(part.verts)
    part.verts += [tuple(p + size * (a * c + b * d) for p, c, d in zip(at, u, v)) for a, b in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    part.verts.append(tip)
    for i in range(4):
        part.face((base + i, base + (i + 1) % 4, base + 4), lambda pts, n: (light if n[2] > -.2 else shade)(pts, n))
    return part


def elf_ear(part: Part, top: Point, low: Point, tip: Point, depth: float, light, shade, dark) -> Part:
    """Long pointed ear (right side): a leaf with a hollow, from two points on the head to a tip."""
    mix = lambda a, b, t, dy=0.0: tuple(p + (q - p) * t + (dy if i == 1 else 0) for i, (p, q) in enumerate(zip(a, b)))
    middle = mix(top, low, .5)   # front and back have their own points: a thin leaf is not a fold
    fold, heel = mix(middle, tip, .42, depth * .55), mix(low, tip, .22, 0)
    back = mix(middle, tip, .25, depth)
    base = len(part.verts)
    part.verts += [top, low, tip, fold, heel, back, mix(middle, tip, 0, depth * .5), top, tip, low, heel]
    for idx, paint in (((0, 6, 3), dark), ((6, 1, 3), dark), ((0, 3, 2), light), ((1, 4, 3), shade), ((4, 2, 3), shade),
                       ((7, 8, 5), light), ((10, 5, 8), shade), ((9, 5, 10), shade)):
        part.face([base + i for i in idx], paint)
    return part


def claw_foot(part: Part, x: float, size: float, paint, shade, claw, toes: int = 3, spread: float = 1.0) -> Part:
    """Clawed foot on the floor, toes forward. `size` is heel to claw tip; its ankle is about .3 of it wide and .6 high.
    spread > 1 opens the toes and widens the sole."""
    s = size
    rows = [(.35, .04, .17, .07), (.17, 0, .46, .125), (-.04, 0, .56, .135), (-.22, 0, .36, .17 * spread), (-.42, .01, .19, .21 * spread)]
    rings = [[(x - w * s, y * s, lo * s), (x + w * s, y * s, lo * s), (x + w * .95 * s, y * s, (lo + hi) * .5 * s),
              (x + w * .5 * s, y * s, hi * s), (x - w * .5 * s, y * s, hi * s), (x - w * .95 * s, y * s, (lo + hi) * .5 * s)]
             for y, lo, hi, w in rows]
    part.loft(rings, paint, cap_start=shade, cap_end=shade)
    for i in range(toes):
        a = (i - (toes - 1) / 2) / max((toes - 1) / 2, 1)
        cx, wide = x + a * (.21 * spread - .06) * s, .075 * s * spread ** .5
        at = lambda y, z, w, h: [(cx + a * (-.42 - y) * .22 * spread * s + q * w, y * s, z * s + r * h) for q, r in ((-1, 0), (1, 0), (.55, 1), (-.55, 1))]
        long = .72 - .07 * abs(a)
        part.loft([at(-.34, 0, wide, .16 * s), at(-long + .06, 0, wide * .7, .10 * s)], paint,
                  cap_end=shade)
        root = (cx + a * (long - .48) * .22 * spread * s, (-long + .10) * s, .055 * s)
        tip = (cx + a * (long - .30) * .22 * spread * s, -(long + .10) * s, .004 * s)
        stud(part, root, tuple(q - p for p, q in zip(root, tip)), .046 * s, claw, claw)
    return part


def wing(bones: Part, skin: Part, arm, fingers, end: Point, paint, region_paint, radius: float) -> None:
    """Bat or dragon wing (right side), folded or open. arm: [root, elbow, top, ..., tip]; fingers: [[knuckle, end]...] from
    the outermost in, all of them starting at the elbow; end: where the skin meets the back again.
    `skin` is a flat sheet: put it on a texture with alpha to give its edge teeth."""
    r = radius
    tube(bones, [(*arm[0], r), (*arm[1], r * 1.15), *[(*p, r) for p in arm[2:-1]], (*arm[-1], 0)], paint, 4)
    for f in fingers:
        tube(bones, [(*arm[1], r * .8), (*f[0], r * .75), (*f[1], 0)], paint, 4)
    ends = [f[1] for f in fingers]
    sheets = [[arm[1], *arm[2:-1], fingers[0][0]], [arm[-2], arm[-1], ends[0], fingers[0][0]]]
    for a, b in zip(fingers, fingers[1:]):
        sheets.append([arm[1], a[0], a[1], b[1], b[0]])
    sheets.append([arm[0], arm[1], fingers[-1][0], ends[-1], end])
    for s in sheets:
        if normal(s)[1] > 0:
            s = s[::-1]
        for pts in (s, [(x, y + .15 * r, z) for x, y, z in s[::-1]]):
            base = len(skin.verts)
            skin.verts += pts
            skin.face(range(base, base + len(pts)), region_paint)
