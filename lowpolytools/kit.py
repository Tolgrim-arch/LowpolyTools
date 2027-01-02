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


class Head:
    """Anime head: a deep skull, flat ground for the drawn eyes and mouth, and a nose that is one vertex of the skin.

    The geometry adapts to the drawing, never the other way round. The painted bounds of every expression of `drawing` give
    the size of three flat facets, one under each eye and one from the tip of the nose to the chin, and no edge of the head
    crosses them. From the side the line runs down the brow, out to the nose and straight back to a small chin: no lips,
    dents or steps, because the mouth is only drawn.

    outline: (row, half width) from crown to chin, seen from the front; the last one is the chin. The skull closes in a dome
    over the first row, up to `top`, so that row is not the top of the head.
    nose: row of its tip. front, back: depth of the brow and of the back of the head, from the centre of `to_space`.
    out: how far the nose stands in front of the brow; chin: how far the chin lies behind it. Both are in drawing units.
    turn: degrees that each eye looks outwards, which is what shows it from the side. unit: depth of one drawing unit.
    nape: how far back the head still goes at the height of the ears, as a share of `back`: less than 1 slopes in to the neck.
    neck: where the skull ends below, as a share of `back`: at the back of the neck there is no step between them."""

    def __init__(self, outline, to_space: Callable, from_space: Callable, drawing, nose: float, front: float, back: float,
                 out: float, chin: float, mid: float = 0.0, turn: float = 26, unit: float = 1.0, nape: float = .93, neck: float = .6):
        self.outline, self.to_space, self.from_space, self.mid = sorted(outline), to_space, from_space, mid
        painted, self.texel = drawing.painted(), drawing.texel
        eyes = [(abs(x - mid), y) for x, y in painted["eyes"]]
        mouth = [(abs(x - mid), y) for x, y in painted["mouth"]]
        tip, chin_half = self.outline[-1]
        above_mouth = min(y for _, y in mouth)
        front, back, tan = front / unit, back / unit, math.tan(math.radians(turn))

        # The flat ground of an eye: between the gap over the nose and the temple, from the highest brow to the lowest lash.
        top, low = min(y for _, y in eyes), max(y for _, y in eyes)
        gap, edge = min(x for x, _ in eyes) * .9, max(x for x, _ in eyes)
        wide = self.half((top + low) / 2)
        reach = edge
        edge = max(min(edge * 1.01, self.half(low)), .74 * wide)
        # The line leaves the brow at `inner`, high between the eyes, and slopes out to the nose. The lower edge of the
        # ground drops from there to (lash, under), just below the paint, and goes on to the temple at `outer`.
        inner, under = nose - out * 1.5, low + (above_mouth - low) * .12
        steep = max((y - inner) / (x - gap) for x, y in eyes)
        lash = min(gap + (under - inner) / max(steep, 1e-6), edge * .9)
        outer = min(low, under + max([(min(y + (low - top) * .1, under) - under) / (x - lash) for x, y in eyes if x > lash] or [0]) * (edge - lash))
        if max(edge, reach / 1.02) > min(self.half(top), self.half(outer), self.half(low)) or low >= above_mouth:
            raise ValueError(f"the eyes need a face {max(edge, reach):.1f} wide to each side from row {top:.1f} to {outer:.1f}, over the mouth ({above_mouth:.1f})")
        on_eye = lambda x, y: (x, y, front - max(x - gap, 0) * tan)
        # The flat ground of the mouth: a shield that hangs from the tip of the nose down to the chin.
        slope = (out + chin) / (tip - nose)
        on_mouth = lambda x, y: (x, y, front + out - (y - nose) * slope)
        side = max(x for x, _ in mouth) * 1.05
        above = nose + min((y - nose) / max(x, 1e-6) for x, y in mouth) * side * .96
        below = max(y for _, y in mouth)
        below += (tip - below) * .1
        above = min(above, (nose + below) / 2)
        narrow = max([side - (side - x) * (below - above) / (y - above) for x, y in mouth if y > above + .01] + [self.half(below) * .4]) * 1.03
        if above <= nose or below >= tip or narrow > self.half(below):
            raise ValueError(f"the mouth does not fit between nose ({nose:.1f}) and chin ({tip:.1f}), {side:.1f} to each side")

        # The skull, in rings of eleven: gap, edge, temple, behind the ear, back and the middle of the back, mirrored.
        def ring(y, half, deep, behind, flat=None):
            f, b = front * deep, back * behind
            one = (flat[0] if flat else (gap * half / wide, y, f)), (flat[1] if flat else (edge * half / wide, y, f - (edge - gap) * half / wide * tan * .9))
            return [*one, (half, y, min(one[1][2] - (half - one[1][0]) * .9, front * .5 * deep)), (half * .97, y, -b * .42), (half * .6, y, -b * .86), (0, y, -b)]
        brow = ring(top, self.half(top), 1, 1, (on_eye(gap, top), on_eye(edge, top)))
        lid = ring(outer, self.half(outer), 1, nape, (on_eye(gap, inner), on_eye(edge, outer)))
        upper = [(y, half) for y, half in self.outline if y < top - .04 * (tip - self.outline[0][0])]
        rings = [ring(y, half, min(half / wide, 1), min(half / wide, 1) ** .7) for y, half in upper] + [brow, lid]
        self.faces = []
        flip = lambda q: (-q[0], q[1], q[2])
        both = lambda q: self.faces.extend([list(q), [flip(p) for p in q]])
        drop = on_eye(lash, under)
        for a, b in zip(rings, rings[1:]):
            both([a[0], a[1], b[1], drop, b[0]] if b is lid else [a[0], a[1], b[1], b[0]])
            for i in range(1, 5):
                both([a[i], a[i + 1], b[i + 1], b[i]])
            self.faces.append([a[0], flip(a[0]), flip(b[0]), b[0]])
        # The dome goes on with the curve of the first rows up to one point, over the ears.
        (y0, h0), (y1, h1) = self.outline[:2]
        self.top = y0 - h0 * min(.28, .7 * (y1 - y0) / max(h1 - h0, 1e-6))
        rim, apex = [*rings[0], *map(flip, reversed(rings[0][:-1]))], (0, self.top, -back * .12)
        self.cap = [[p, q, apex] for p, q in zip(rim, rim[1:] + rim[:1])]

        # Under the eyes: cheeks, the shield of the mouth, and a jaw that rises to the ears.
        tip_of_nose = on_mouth(0, nose)
        high, deep = on_mouth(side, above), on_mouth(narrow, below)
        end = on_mouth(chin_half, tip)
        # From the side the jaw runs back from the chin, short and nearly level, breaks at `jaw` and rises to the ear.
        corner = nose + (tip - nose) * .42
        ear = (self.half(corner) * .97, corner, -back * .1)
        jaw = (self.half(below), below, end[2] + (ear[2] - end[2]) * .72)
        # The cheek is flat ground too, turned outwards a little more than the eyes. It is what keeps the face full when the head
        # turns: a face that falls straight back beside the mouth shows a step under the far eye and a beak for a chin.
        slant = math.tan(math.radians(turn + 12))
        wide = max(self.half(above) * .93 - side, 0), max(self.half(below) * .97 - narrow, 0)
        apple, jowl = ((q[0] + w, q[1], q[2] - w * slant) for q, w in zip((high, deep), wide))
        nape, hollow = (self.half(low) * .5, corner, -back * (neck - .1)), (0, corner, -back * neck)
        self.faces.append([lid[0], flip(lid[0]), tip_of_nose])
        both([lid[0], drop, tip_of_nose])
        both([drop, high, tip_of_nose])
        both([drop, apple, high])
        both([drop, lid[1], apple])
        both([lid[1], lid[2], apple])
        both([high, apple, jowl, deep])
        both([deep, jowl, end])
        both([jowl, jaw, end])
        both([apple, jaw, jowl])
        both([apple, ear, jaw])
        both([lid[2], ear, apple])
        both([lid[2], lid[3], ear])
        both([lid[3], lid[4], ear])
        both([lid[4], nape, ear])
        both([lid[4], lid[5], hollow, nape])
        self.shield = [tip_of_nose, high, deep, end, flip(end), flip(deep), flip(high)]
        self.faces.append(self.shield)
        self.under = [[end, flip(end), flip(jaw), jaw], [jaw, flip(jaw), flip(ear), ear], [ear, flip(ear), flip(nape), hollow, nape]]
        self.eyes = [[brow[0], brow[1], lid[1], drop, lid[0]], [flip(q) for q in (brow[0], brow[1], lid[1], drop, lid[0])]]
        # Seen from the side, half a mouth starts at the line of the face and runs back over the cheek.
        room = lambda y: wide[0] + (wide[1] - wide[0]) * min(max((y - above) / (below - above), 0), 1)
        k = min([PROFILE] + [room(y) / x for x, y in mouth if x > 0])
        on_cheek = lambda x, q: (x / k, q[1], (q[0] + x, q[1], q[2] - x * slant))
        self.profile = [on_cheek(0, high), on_cheek(wide[0], high), on_cheek(wide[1], deep), on_cheek(0, deep)]
        self.unit, self.centre, self.nose = unit, (top, inner), nose

    def half(self, y: float) -> float:
        """Half width of the face at a row of the drawing."""
        y = min(max(y, self.outline[0][0]), self.outline[-1][0])
        for a, b in zip(self.outline, self.outline[1:]):
            if y <= b[0]:
                return a[1] + (b[1] - a[1]) * (y - a[0]) / (b[0] - a[0])

    def _at(self, q) -> Point:
        return self.to_space(q[0] + self.mid, q[1], q[2] * self.unit)

    def depth(self, cx: float, cy: float) -> float:
        """Depth of the skin in front at a point of the drawing; beside the face, that of its edge."""
        x = min(abs(cx - self.mid), self.half(cy) * .995)
        best = None
        for f in self.faces:
            for k in range(1, len(f) - 1):
                a, b, c = f[0], f[k], f[k + 1]
                area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
                if abs(area) < 1e-9:
                    continue
                v = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (cy - a[1])) / area
                w = ((b[0] - a[0]) * (cy - a[1]) - (x - a[0]) * (b[1] - a[1])) / area
                if min(v, w, 1 - v - w) > -1e-6:
                    d = a[2] + v * (b[2] - a[2]) + w * (c[2] - a[2])
                    best = d if best is None else max(best, d)
        return (best or 0.0) * self.unit

    def over(self, cx: float, cy: float, lift: float = 1.5) -> Point:
        """Point just in front of the skin at (cx, cy). Locks that frame the face go through these: placed by eye from the
        front, they end up so far forward that they hide it from the side."""
        return self.to_space(cx, cy, self.depth(cx, cy) + lift)

    def around(self, angle: float, row: float, lift: float = 0.0, hang: float | None = None) -> Point:
        """Point over the skin seen from above: angle in degrees from the front, positive to the viewer's right. Below the
        row `hang` hair no longer follows the skin, but falls straight."""
        a, y = math.radians(angle), row if hang is None else min(row, hang)
        y = min(max(y, self.top + .5), self.outline[-1][0] - .5)
        sx, cz, far = math.sin(a), math.cos(a) / self.unit, 0.0
        for f in self.faces + self.cap:
            cut = [(p[0] + (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]), p[2] + (q[2] - p[2]) * (y - p[1]) / (q[1] - p[1]))
                   for p, q in zip(f, f[1:] + f[:1]) if (p[1] - y) * (q[1] - y) < 0]
            for (x0, z0), (x1, z1) in zip(cut[::2], cut[1::2]):
                area = sx * (z1 - z0) - cz * (x1 - x0)
                if abs(area) > 1e-9:
                    r, along = (x0 * z1 - z0 * x1) / area, (x0 * cz - z0 * sx) / area
                    if -1e-6 <= along <= 1 + 1e-6:
                        far = max(far, r)
        x, d = math.sin(a) * (far + lift), math.cos(a) * (far + lift)
        up = max(0, 1 - (row - self.top) / (.15 * (self.outline[-1][0] - self.top)))      # near the crown, out is upwards
        return self.to_space(self.mid + x, row - lift * .45 * up, d)

    def mesh(self, paint, under, crown, name: str = "HEAD") -> Part:
        part, spots = Part(name, skin="head"), {}
        for face, tone in [(f, paint) for f in self.faces] + [(f, under) for f in self.under] + [(f, crown) for f in self.cap]:
            if tone:
                self._add(part, face, tone, spots)
        return part

    def _add(self, part: Part, face, paint, spots: dict, lift: float = 0.0) -> None:
        points = [self._at(q) for q in face]
        n, mid = normal(points), [sum(c) / len(points) for c in zip(*points)]
        centre = self._at((0, min(max(sum(q[1] for q in face) / len(face), self.centre[0]), self.centre[1]), 0))
        if sum(a * (p - q) for a, p, q in zip(n, mid, centre)) < 0:
            face, n = face[::-1], tuple(-c for c in n)
        index = []
        for q in face:
            at = tuple(c + d * lift for c, d in zip(self._at(q), n))
            key = tuple(round(c, 6) for c in at)
            if key not in spots:
                spots[key] = len(part.verts)
                part.verts.append(at)
            index.append(spots[key])
        part.face(index, paint(face) if lift else paint)

    def neck(self, part: Part, rings, paint) -> Part:
        """Neck from the given rings (the last one under the jaw) up into the skull, to the row of the nose. The jaw rises
        towards the ears, so a neck that ends at the height of the chin leaves a gap behind it."""
        top = self._at((0, self.nose, 0))[2]
        return part.loft([*rings, [(x, y, top) for x, y, _ in rings[-1]]], paint)

    def planes(self, home: dict, lift: float) -> list[Part]:
        """EYES and MOUTH: flat planes, parallel to the flat ground that the head keeps for them. MOUTH_SIDE: the same mouth
        on each cheek, half of it, for the side view, where a flat MOUTH is edge-on. Only one of them shows at a time."""
        out = []
        for name, shapes in (("EYES", self.eyes), ("MOUTH", [self.shield])):
            region = home[name.lower()]
            left, top, right, bottom = region.world
            part, spots = Part(name, name.lower(), "head"), {}
            for shape in shapes:
                for axis, limit, side in ((0, left - self.mid, 1), (0, right - self.mid, -1), (1, top, 1), (1, bottom, -1)):
                    shape = _cut(shape, axis, limit, side)
                self._add(part, shape, lambda face: lambda pts, n: [region.uv(q[0] + self.mid, q[1]) for q in face], spots, lift)
            out.append(part)
        part, region = Part("MOUTH_SIDE", "mouth", "head"), home["mouth"]
        reach = min(region.world[2] - self.mid, self.mid - region.world[0]) * .97
        drawn = [(q[0], q[1], *q[2]) for q in self.profile]
        for axis, limit, side in ((0, reach, -1), (1, region.world[1], 1), (1, region.world[3], -1)):
            drawn = _cut(drawn, axis, limit, side)
        for k in (1, -1):
            uv = {(k * q[2], *q[3:]): region.uv(self.mid + k * q[0], q[1]) for q in drawn}
            self._add(part, list(uv), lambda face: lambda pts, n: [uv[q] for q in face], {}, lift)
        return [*out, part]


PROFILE = 1.3    # width of half a mouth on the cheek next to its width from the front, where there is room for it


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


def lock(part: Part, head: Head, root: float, tip: tuple[float, float], width: float, region, inside, lift: float = 4.0,
         body: float = 5.0, hang: float | None = None, bend: float = 0.0) -> Part:
    """One big lock of hair: it starts at the crown, runs over the skull and ends in a sharp point. Build a head of hair from
    a few, of different widths, each over the next: fringe last.

    root: angle at the crown; tip: (angle, row) of the point. Angles are those of `Head.around`. width: of its widest part, lift:
    of its edges over the skin, body: how much more its ridge stands out, all in units of the drawing. bend: degrees that
    the middle of the lock swings to one side. region: its texture, in (units from the ridge, row), shared by all the locks."""
    top, end = head.top, tip[1]
    middle = head.to_space(head.mid, 0, 0)
    heart = head.to_space(head.mid, top + (head.outline[-1][0] - top) * .5, 0)[2]
    crown = head.to_space(head.mid, top - .034 * (head.outline[-1][0] - top), -6)      # one point for every lock
    tall = head.outline[-1][0] - top       # the same rows for every lock, so that their edges meet
    rows = [top, top + tall * .03, top + tall * .08, top + tall * .19, top + tall * .36, (top + tall * .36 + end * 1.5) / 2.5, end]
    sections = []
    for row, share in zip(rows, (0, .45, .65, .85, 1, .75, 0)):
        t = (row - top) / (end - top)
        angle = root + (tip[0] - root) * min(t * 1.5, 1) ** .8 + bend * math.sin(math.pi * t)
        rise = 4 + (lift - 4) * min((row - top) / (tall * .3), 1)       # all at one height near the crown, or slits show between them
        out = head.around(angle, row, rise, hang)
        radius = math.hypot(out[0] - middle[0], out[1] - middle[1]) / math.dist(head.to_space(0, 0, 0), head.to_space(1, 0, 0))
        half = min(math.degrees(width * share / 2 / max(radius, 1)), 50)
        places = [(head.around(angle + s * half, row, rise + (body if not s else 0), hang), s * width * share / 2, row) for s in (-1, 0, 1)]
        sections.append(places if share else [(crown if row == top else out, 0.0, row)] * 3)
    for a, b in zip(sections, sections[1:]):
        for i in (0, 1):
            quad = [a[i], a[i + 1], b[i + 1], b[i]]
            quad = [q for k, q in enumerate(quad) if q[0] != quad[k - 1][0]]
            pts = [q[0] for q in quad]
            n, away = normal(pts), [sum(p[k] for p in pts) - len(pts) * middle[k] for k in range(2)]
            if n[0] * away[0] + n[1] * away[1] + n[2] * (pts[0][2] - middle[2]) * .01 < 0:
                quad = quad[::-1]
            uvs = [region.uv(u, v) for _, u, v in quad]
            # Two sides at the same place get mixed up by renderers: the inner one is a little closer to the middle.
            under = [(p[0] + (middle[0] - p[0]) * .03, p[1] + (middle[1] - p[1]) * .03, p[2] - .03 * max(p[2] - heart, 0)) for p, _, _ in quad[::-1]]
            for side, paint in (([q[0] for q in quad], lambda _, n: uvs), (under, inside)):
                base = len(part.verts)
                part.verts += side
                part.face(range(base, base + len(side)), paint)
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
