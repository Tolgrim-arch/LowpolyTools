"""A ready-made human body: one continuous mesh in a T-pose, its skeleton, its skin weights and clothes cut from it.

    body = Body(legs=1.1, hips=.9)
    SKELETON = body.skeleton()
    parts = body.mesh(paint) + [body.garment("SHIRT", keep, .008, paint)]

It was traced from a front and a side view, so its points are kept in that drawing's pixels: x from the middle, y down
from the crown, s from back to front. Every proportion is a factor (1 is the traced body) that moves mesh, joints, face
and clothes together. Skin weights depend only on the place, so parts that share a border never open when they bend.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable, Sequence

from . import kit
from .geometry import Painter, Part, Point, normal
from .painting import Atlas
from .rig import Skeleton, Soft, Worn, blend

NECK, CROTCH, ANKLE, SOLE = 186, 384, 695, 751
HEAD_AXIS = (150, 461)          # y and s of the point where the head turns
SHOULDER, ELBOW, WRIST, TIP = 48, 144, 231, 300
ARM = (213, 456)                # y and s of the arm's axis

# Right half of the trunk: (x, y, s). First letter: n neck, a armhole, b bust, m shoulder blade, u under the bust, w waist,
# h hip, g glutes, v crotch, l leg. Then: c centre front, f front, s side, b back, z centre back.
TRUNK = {
    "tc": (0, 152, 473), "tf": (10, 152, 470), "ts": (14.5, 138, 461), "tb": (9, 136, 452), "tz": (0, 136, 450),
    "nc": (0, 191, 471), "nf": (10, 186, 469), "ns": (16, 180, 461), "nb": (10, 180, 451), "nz": (0, 180, 448),
    "a0": (51, 199, 457), "a1": (42, 212, 477), "a2": (43, 228, 477), "a3": (42, 239, 460), "a4": (41, 229, 443), "a5": (42, 211, 442),
    "cc": (0, 212, 491),
    "bc": (0, 235, 512), "bf": (23, 236, 520), "bs": (41, 238, 501),
    "uc": (0, 253, 516), "uf": (25, 254, 515), "us": (37, 250, 485), "ub": (24, 250, 463), "uz": (0, 250, 462),
    "mb": (25, 222, 443), "mz": (0, 222, 447),
    "wc": (0, 286, 525), "wf": (21, 286, 519), "ws": (32, 286, 498), "wb": (20, 286, 480), "wz": (0, 286, 481),
    "hc": (0, 334, 536), "hf": (36, 346, 530), "hs": (60, 340, 498), "hb": (36, 334, 459), "hz": (0, 332, 467),
    "gb": (35, 366, 446), "gz": (0, 362, 459),
    "vc": (0, 374, 527), "vm": (0, 384, 492), "vz": (0, 377, 460),
}
# Faces of the trunk; l0..l5 is the top of the leg: outer, front outer, front inner, inner, back inner, back outer.
TRUNK_FACES = """tc tf nf nc|tf ts ns nf|ts tb nb ns|tb tz nz nb|nc nf a1 cc|nf ns a0 a1|ns nb a5 a0|nb nz mz mb|nb mb a5
 a5 mb a4|a4 mb a3|cc a1 bf bc|a1 a2 bs bf|a2 a3 bs|bc bf uf uc|bf bs us uf|bs a3 us|mb ub us a3|mb mz uz ub
 uc uf wf wc|uf us ws wf|us ub wb ws|ub uz wz wb|wc wf hf hc|wf ws hs hf|ws wb hb hs|wb wz hz hb
 hc hf l2 vc|hf l1 l2|hf hs l0 l1|vc l2 l3 vm|vm l3 l4 vz|hb hz gz gb|hs hb gb|hs gb l5 l0|gb l4 l5|gb gz vz l4"""
# Leg rings: y, inner x, outer x, back, front. The three at the knee let it bend without collapsing.
LEG = [(527, 10.5, 46, 451, 498), (552, 10, 47.5, 441, 491), (589, 8.5, 50.5, 431, 478), (ANKLE, 13, 35, 434, 467)]
LEG_TOP = [(68, 380, 492), (50, 384, 525), (22, 388, 525), (9, 394, 490), (16, 395, 458), (52, 392, 453)]
# Arm rings: x, half height, half depth, s of the middle.
ARM_RINGS = [(68, 14, 13, 457), (130, 12.5, 12.5, 454), (ELBOW, 12.6, 13, 452), (158, 11.5, 11.5, 453), (WRIST, 6.5, 7, 453)]
# Head rings under a rounded crown: y, half width, middle, front, back (from HEAD_AXIS).
DOT = 1.25   # size of a dot of the textures, in pixels of the drawing: about 75 across the face
CROWN = 36.25      # row of the top of the dome that `kit.Head` puts over the first row of the outline
OUTLINE = [(38.7, 12), (42.2, 24), (50.5, 35.5), (64, 44.5), (82, 48.5), (106, 46.5), (122, 43), (136, 38.5), (150, 25), (161, 5)]   # of the face, as kit.Head takes it


def _ramp(y: float, table) -> float:
    """Value between the rows (y, value) of a table, with soft corners."""
    if y <= table[0][0]:
        return table[0][1]
    for (a, p), (b, q) in zip(table, table[1:]):
        if y <= b:
            t = (y - a) / (b - a)
            return p + (q - p) * t * t * (3 - 2 * t)
    return table[-1][1]


@dataclass(frozen=True)
class Body:
    height: float = 1.60
    head: float = 1.0        # size of the head
    neck: float = 1.0        # length of the neck
    torso: float = 1.0       # neck to crotch
    legs: float = 1.0        # length
    arms: float = 1.0        # length
    shoulders: float = 1.0   # width
    bust: float = 1.0        # 0 is a flat chest
    waist: float = 1.0       # width and depth
    hips: float = 1.0        # width and depth, down to mid thigh
    limbs: float = 1.0       # thickness of arms and legs
    soft: bool = True        # bones for bust and glutes that lag behind the body

    # ----- from the drawing to the world ---------------------------------------------------------
    def _y(self, y: float) -> float:
        """Height in stretched pixels, down from the base of the neck."""
        out = (min(y, NECK) - NECK) * self.neck if y > HEAD_AXIS[0] else (HEAD_AXIS[0] - NECK) * self.neck + (y - HEAD_AXIS[0]) * self.head
        if y > NECK:
            out = (min(y, CROTCH) - NECK) * self.torso
        if y > CROTCH:
            out += (min(y, ANKLE) - CROTCH) * self.legs + max(y - ANKLE, 0)
        return out

    @property
    def unit(self) -> float:
        """Metres per pixel of the drawing."""
        return self.height / (self._y(SOLE) - self._y(CROWN))

    def at(self, x: float, y: float, s: float) -> Point:
        """Any place of the drawing, in metres. Give x > 0 for the character's side on the viewer's right."""
        side, x = math.copysign(1, x), abs(x)
        if x > 58 and y < 250:                                    # arm
            x = SHOULDER * self.shoulders + (x - SHOULDER) * self.arms
            z = self._y(ARM[0]) + (y - ARM[0]) * self.limbs
            s = ARM[1] + (s - ARM[1]) * self.limbs
        elif y <= HEAD_AXIS[0]:
            x, z, s = x * self.head, self._y(y), HEAD_AXIS[1] + (s - HEAD_AXIS[1]) * self.head
        else:
            z = self._y(y)
            swell = max(0, 1 - ((y - 238) / 24) ** 2) * min(max((s - 482) / 34, 0), 1)
            s += (self.bust - 1) * 20 * swell
            wide = _ramp(y, [(182, 1), (200, self.shoulders), (240, (1 + self.shoulders) / 2), (286, self.waist), (345, self.hips),
                             (400, self.hips), (527, 1)])
            deep = _ramp(y, [(240, 1), (286, self.waist), (345, self.hips), (400, self.hips), (527, 1)])
            x, s = x * wide, 492 + (s - 492) * (1 + (deep - 1) * .7)
            if CROTCH + 12 < y < ANKLE:                            # leg
                k = 1 + (self.limbs - 1) * min((y - CROTCH) / 60, (ANKLE - y) / 60 + .4, 1)
                cx, cs = _ramp(y, [(CROTCH, 38), (527, 28), (ANKLE, 24)]), _ramp(y, [(CROTCH, 490), (589, 455), (ANKLE, 450)])
                x, s = cx + (x - cx) * k, cs + (s - cs) * k
        k = self.unit
        return side * x * k, (476 - s) * k, (self._y(SOLE) - z) * k

    def row(self, z: float) -> float:
        """y of the drawing at a height in metres, for painting."""
        low, high = 0.0, float(SOLE)
        want = self._y(SOLE) - z / self.unit
        for _ in range(24):
            mid = (low + high) / 2
            low, high = (mid, high) if self._y(mid) < want else (low, mid)
        return (low + high) / 2

    # ----- skeleton and weights ------------------------------------------------------------------
    def skeleton(self, head_radius: float = 54) -> Skeleton:
        """`head_radius` is that of the head with its hair, in pixels of the drawing."""
        at = self.at
        arm = lambda x: at(x, *ARM)
        shoulder = arm(59)
        shoulder = (SHOULDER * self.shoulders * self.unit, shoulder[1], shoulder[2])
        s = Skeleton.humanoid(
            hips=at(0, 352, 492), spine=at(0, 312, 500), chest=at(0, 264, 486), neck=at(0, 186, 460), head=at(0, *HEAD_AXIS),
            top=at(0, 49, 461), shoulder=shoulder, elbow=arm(ELBOW), wrist=arm(WRIST), hand=arm(TIP - 6), hip=at(35, 364, 490),
            knee=at(29, 548, 468), ankle=at(24, 699, 450), toe=at(24, 744, 500), head_radius=head_radius * self.head * self.unit)
        if self.soft:
            s.add("bust_r", "chest", at(21, 232, 484), at(22, 238, 518), "bust", mirror=True)
            s.add("glutes_r", "hips", at(30, 356, 484), at(33, 364, 450), "glutes", mirror=True)
        object.__setattr__(self, "_rig", s)
        return s

    @property
    def skin(self) -> "Callable | Soft":
        """Weights for any point on the body or on clothes close to it."""
        return Soft(self._weights, ("bust_r", "bust_l", "glutes_r", "glutes_l"), 1.0, .8) if self.soft else self._weights

    def _weights(self, p: Point) -> dict[str, float]:
        rig = self.__dict__.get("_rig") or self.skeleton()
        out = rig.chain_weights("hips>spine>chest>neck>head", p, .3)
        side = "r" if p[0] >= 0 else "l"
        for trunk, names in (("chest", f"chest>upper_arm_{side}>lower_arm_{side}>hand_{side}"),
                             ("hips", f"hips>upper_leg_{side}>lower_leg_{side}")):
            share = out.pop(trunk)
            if share < 1e-6:
                continue
            own = rig.chain_weights(names, p, .24)
            if trunk == "hips":   # the middle of the crotch belongs to neither leg
                down = (self.at(0, CROTCH, 492)[2] - p[2]) / (30 * self.unit)
                far = min(max(abs(p[0]) / (26 * self.unit), down), 1)
                own = blend({"hips": 1.0}, own, far * far * (3 - 2 * far))
                # By height, not along the foot: the heel lies behind the ankle and would stay with the leg.
                low = min(max((rig.bones[f"foot_{side}"].head[2] - p[2]) / (18 * self.unit) + .5, 0), 1)
                own = blend(own, {f"foot_{side}": 1.0}, low * low * (3 - 2 * low))
            for bone, w in own.items():
                out[bone] = out.get(bone, 0) + w * share
        return out

    # ----- mesh ----------------------------------------------------------------------------------
    def mesh(self, paint: Painter, hands: bool = True, feet: bool = True, under: Sequence[list[Callable]] = ()) -> list[Part]:
        """Neck, trunk, arms and legs as one surface, then hands and feet, which gloves and shoes may replace.
        `under`: the limits of each garment worn. Skin well inside one is left out, so it can never come through."""
        spots = dict(TRUNK, **{f"l{i}": p for i, p in enumerate(LEG_TOP)})
        faces = [f.split() for f in TRUNK_FACES.replace("\n", "|").split("|")]
        last = [f"a{i}" for i in range(6)]
        for r, (x, tall, deep, s) in enumerate(ARM_RINGS):
            ring = [f"A{r}{i}" for i in range(6)]
            for i, key in enumerate(ring):
                a = math.radians(90 - 60 * i)
                spots[key] = (x, ARM[0] - tall * math.sin(a), s + deep * math.cos(a) * 1.12)
            faces += _band(last, ring)
            last = ring
        last = [f"l{i}" for i in range(6)]
        # Inside a shoe the ankle goes on: pointing the toes would open a gap above it.
        for r, row in enumerate(LEG if feet else [*LEG, (722, 15, 34, 437, 464)]):
            ring = [f"L{r}{i}" for i in range(6)]
            spots.update(zip(ring, _leg_ring(*row)))
            faces += _band(last, ring)
            last = ring
        covered = lambda f: any(all(limit(*spots[k]) >= 12 for k in f for limit in limits) for limits in under)
        faces = [f for f in faces if not covered(f)]
        part = self._sided(Part("BODY", skin=self.skin), spots, faces, paint, both=True)
        out = [part]
        if hands:
            hand = kit.hand(Part("HAND_R", skin=self._weights), self.at(WRIST, ARM[0], 453), (TIP - WRIST) * self.unit * (1 + self.arms) / 2,
                            self.unit * self.limbs * 6.5, self.unit * self.limbs * 7 * 1.12, paint)
            out += kit.pair(hand)
        if feet:
            out += kit.pair(self.foot(paint))
        return out

    def foot(self, paint: Painter) -> Part:
        """Bare or socked foot. Its toes are one wedge, longer on the inner side."""
        spots = dict(zip(("a0", "a1", "a2", "a3", "a4", "a5"), _leg_ring(*LEG[-1])))
        spots |= {"o": (42, 736, 470), "fo": (40, 733, 503), "fi": (11, 731, 506), "i": (8, 736, 470), "bi": (13, 738, 432), "bo": (35, 738, 432),
                  "to": (43, 740, 519), "ti": (9, 738, 528), "So": (46, 751, 482), "Sto": (45, 751, 520), "Sti": (7, 751, 529), "Si": (5, 751, 482),
                  "Bi": (15, 751, 439), "Bo": (33, 751, 439)}
        faces = _band(["a0", "a1", "a2", "a3", "a4", "a5"], ["o", "fo", "fi", "i", "bi", "bo"])
        faces += [f.split() for f in ("fo to ti fi|to Sto Sti ti|fo o So Sto to|i fi ti Sti Si|o bo Bo So|bi i Si Bi|bo bi Bi Bo|"
                                      "So Bo Bi Si|Sto So Si Sti").split("|")]
        return self._sided(Part("FOOT_R", skin=self._weights), spots, faces, paint)

    def _sided(self, part: Part, spots: dict, faces: list, paint: Painter, both: bool = False) -> Part:
        index = {}
        def vertex(key, side):
            x, y, s = spots[key]
            key = (key, side if x else 1)
            if key not in index:
                index[key] = len(part.verts)
                part.verts.append(self.at(x * side if x else 0.0, y, s))
            return index[key]
        for face in faces:   # listed clockwise or not: the outside is the side away from the axis of its limb
            idx, middle = [vertex(k, 1) for k in face], [sum(spots[k][i] for k in face) / len(face) for i in range(3)]
            pts = [part.verts[i] for i in idx]
            inside = self.at(*self._axis(*middle, face))
            out = [sum(p[i] for p in pts) / len(pts) - inside[i] for i in range(3)]
            turned = sum(a * b for a, b in zip(normal(pts), out)) < 0
            part.face(idx[::-1] if turned else idx, paint)
            if both:
                idx = [vertex(k, -1) for k in face]
                part.face(idx if turned else idx[::-1], paint)
        return part

    @staticmethod
    def _axis(x, y, s, face) -> tuple[float, float, float]:
        """A point well inside the body, near a face."""
        if any(k[0] == "A" for k in face):
            return x, ARM[0], 455
        if any(k[0] == "L" for k in face):
            return 29, y, _ramp(y, [(CROTCH, 490), (527, 474), (589, 455), (ANKLE, 450)])
        if y > ANKLE:
            return 25, min(max(y, 735), 743), min(max(s, 445), 510)
        if y < 200:
            return 0, y + 8, 461
        return (x * .5, 350, 492) if y > 350 else (0, y, _ramp(y, [(200, 460), (240, 480), (286, 500), (340, 495)]))

    # ----- paint ---------------------------------------------------------------------------------
    def paint(self, atlas: Atlas, colours: dict, texel: float = DOT, at=(0, 0)) -> Painter:
        """Skin in two tones, with a plain sports top and shorts drawn on it, so that a body is never bare under its
        clothes. colours: skin, skin_mid (shadow), cloth, cloth_dark, trim. Pixel art, in
        dots of `texel` pixels of the drawing: it takes 608 x 286 dots of the atlas with the usual size."""
        c = colours
        wide, top, low = 95, 172, 530
        rooms = {}
        for i, (back, dark) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            room = atlas.room((at[0] + i * round(2 * wide / texel), at[1]), (-wide, top, wide, low), texel, c["skin_mid" if dark else "skin"])
            _underwear(room, c, back, dark)
            rooms[back, dark] = room
        light, shade = atlas.swatch(c["skin"]), atlas.swatch(c["skin_mid"])
        tones = {False: light, True: shade}
        def paint(pts, n):
            rows = [self.row(p[2]) for p in pts]
            dark = self.two_tone(lambda *_: False, lambda *_: True)(pts, n)
            arm = self._on_arm(pts, rows)
            if arm or min(rows) < top or max(rows) > low:
                return tones[dark or max(rows) < 192 and n[1] < 0 and not arm](pts, n)   # the head shades the neck
            room = rooms[n[1] > 0, dark]
            return [room.uv(p[0] / self.unit, y) for p, y in zip(pts, rows)]
        return paint

    def two_tone(self, light: Painter, dark: Painter) -> Painter:
        """Plain cloth or skin with the body's shadow: under the arms and between the legs."""
        def paint(pts, n):
            rows, middle = [self.row(p[2]) for p in pts], sum(p[0] for p in pts) / len(pts)
            inner = min(rows) >= CROTCH - 4 and middle * n[0] < 0 and abs(n[0]) > .6   # parts one leg from the other
            return (dark if inner or shaded(n) and (self._on_arm(pts, rows) or not 196 < max(rows) < 400) else light)(pts, n)
        return paint

    def _on_arm(self, pts, rows) -> bool:
        return max(abs(p[0]) for p in pts) > (SHOULDER * self.shoulders + 12) * self.unit and max(rows) < 250

    def draw(self, region, other: Painter) -> Painter:
        """Project a drawing on the trunk, front and back alike: x is pixels from the middle (about -95 to 95) and y the
        row of the body (neck 186, bust 236, waist 286, hips 346, crotch 384). Arms, and rows outside it, take `other`."""
        _, top, _, low = region.world
        def paint(pts, n):
            rows = [self.row(p[2]) for p in pts]
            if self._on_arm(pts, rows) or min(rows) < top or max(rows) > low:
                return other(pts, n)
            return [region.uv(p[0] / self.unit, y) for p, y in zip(pts, rows)]
        return paint

    # ----- head ----------------------------------------------------------------------------------
    def to_space(self, x: float, y: float, depth: float) -> Point:
        """Face drawing (x from the middle, y down) to metres."""
        k, base = self.unit, self.at(0, *HEAD_AXIS)
        return x * self.head * k, base[1] - depth * self.head * k, base[2] - (y - HEAD_AXIS[0]) * self.head * k

    def from_space(self, p: Point) -> tuple[float, float]:
        k = self.unit * self.head
        return p[0] / k, HEAD_AXIS[0] - (p[2] - self.at(0, *HEAD_AXIS)[2]) / k

    def face(self, drawing, outline=OUTLINE, nose: float = 130, out: float = 4, chin: float = 9, back: float = 60, nape: float = .72, neck: float = .24, **options) -> kit.Head:
        """The head, shaped round its `DRAWING`, so that no fold crosses eyes or mouth."""
        return kit.Head(outline, self.to_space, self.from_space, drawing, nose, 52, back, out, chin, nape=nape, neck=neck, **options)

    def ears(self, light: Painter, shade: Painter, point: float = 0.0) -> list[Part]:
        return kit.pair(kit.ear(Part("EAR_R", skin="head"), self.to_space(43, 119, 0), 27 * self.unit * self.head, light, shade, point, small=True, lean=.45))

    def head_parts(self, face: kit.Head, atlas: Atlas, home: dict, colours: dict, at=(0, 288), point: float = 0.0,
                   ears: bool = True) -> list[Part]:
        """Head and ears, and the planes of eyes and mouth. home: what `DRAWING.atlases()` returns second."""
        light, shade = atlas.swatch(colours["skin"]), atlas.swatch(colours["skin_mid"])
        front = atlas.room(at, (-55, 45, 55, 170), face.texel, colours["skin"])
        d, nose = face.texel, face.shield[0][1]      # marks that say where the nose and the cheeks are when the head turns
        front.rect(-d, nose, d, nose + d, colours["skin_mid"])
        if "blush" in colours:
            for s in (-1, 1):
                for x0, y0, x1, y1 in ((23, 0, 33, 1), (21, 1, 35, 3), (23, 3, 33, 4)):
                    front.rect(s * x0, nose + 3 + y0 * d, s * x1, nose + 3 + y1 * d, colours["blush"])
        side = atlas.room((at[0] + front.box[2] - front.box[0], at[1]), (-60, 45, 60, 170), face.texel, colours["skin"])   # from back to front
        def paint(pts, n):
            if n[2] > .8:
                return light(pts, n)
            spots = [self.from_space(p) for p in pts]
            if n[1] > .6:
                return [side.uv(-55, y) for _, y in spots]
            if abs(n[0]) < -n[1] * 2.2:
                return [front.uv(*q) for q in spots]
            middle = self.to_space(0, 0, 0)[1]
            return [side.uv((middle - p[1]) / (self.unit * self.head), y) for p, (_, y) in zip(pts, spots)]
        head = face.mesh(paint, shade, light)
        return [head, *face.planes(home, .8 * self.unit), *(self.ears(light, shade, point) if ears else [])]

    # ----- clothes -------------------------------------------------------------------------------
    def garment(self, name: str, limits: list[Callable], gap: float, paint: Painter, hem: Painter | None = None) -> Part:
        """Cloth cut from the body itself and moved `gap` metres outwards (a number, or a function of the place). Same
        points and same weights: it bends exactly as the skin does, which cannot come through.

        limits: functions of (x, y, s), in the drawing's pixels and x >= 0, that are positive where there is cloth,
        such as `lambda x, y, s: 330 - y` for a shirt that ends at the belly."""
        source = self.mesh(lambda pts, n: [(0, 0)] * len(pts), hands=False)[0]
        places = _drawing(self)
        return _shell(Part(name, skin=self.skin), source, [places[tuple(round(c, 6) for c in v)] for v in source.verts], limits, gap, paint, hem)

    def hair(self, name: str, face: kit.Head, limits: list[Callable], gap, paint: Painter, hem: Painter | None = None) -> Part:
        """Hair close to the head, cut from the head itself as `garment` is from the body: no bald patch can show. Hang
        locks from it. limits and gap take (x, y, depth) of the face drawing, x >= 0, depth > 0 towards the front."""
        source = face.mesh(lambda pts, n: [(0, 0)] * len(pts), None, lambda pts, n: [(0, 0)] * len(pts))
        middle, k = self.to_space(0, 0, 0)[1], self.unit * self.head
        places = [(abs(v[0]) / k, self.from_space(v)[1], (middle - v[1]) / k) for v in source.verts]
        return _shell(Part(name, skin="head"), source, places, limits, gap, paint, hem)


def _shell(part: Part, source: Part, places: list, limits: list[Callable], gap, paint: Painter, hem: Painter | None) -> Part:
    """The faces of `source` inside the limits, moved outwards."""
    facing = [[0.0] * 3 for _ in source.verts]
    for f in source.faces:
        n = normal([source.verts[i] for i in f])
        for i in f:
            facing[i] = [a + b for a, b in zip(facing[i], n)]
    corners = [(*q, *v, *_unit(n), {v: 1.0}) for q, v, n in zip(places, source.verts, facing)]
    spots = {}
    index, inner, edges = {}, {}, {}
    def vertex(q):
        key = tuple(round(c, 6) for c in q[3:6])
        if key not in index:
            far = gap(*q[:3]) if callable(gap) else gap
            index[key] = len(part.verts)
            part.verts.append(tuple(v + c * far for v, c in zip(q[3:6], _unit(q[6:9]))))
            inner[index[key]] = q[3:6]
            spots[Worn.key(part.verts[-1])] = spots[Worn.key(q[3:6])] = list(q[9].items())
        return index[key]
    for f in source.faces:
        piece = [corners[i] for i in f]
        for limit in limits:
            piece = _keep(piece, limit)
        idx = list(dict.fromkeys(vertex(q) for q in piece))
        if len(idx) < 3:
            continue
        part.face(idx, paint)
        edges.update({e: True for e in zip(idx, idx[1:] + idx[:1])})
    if hem:   # the border turns in to the surface below, so that the cloth has thickness and no gap shows
        for a, b in [e for e in edges if e[::-1] not in edges]:
            base = len(part.verts)
            part.verts += [inner[b], inner[a]]
            part.face([b, a, base + 1, base], hem)
    if not isinstance(part.skin, str):
        part.skin = Worn(part.skin, spots)
    return part


def shaded(n: Point) -> bool:
    """Whether a facet falls in the painted shadow: light comes from above, front and back alike."""
    return n[2] < -.8 or n[2] < -.55 and abs(n[1]) < .45


def _underwear(room, c: dict, back: bool, dark: bool) -> None:
    cloth, deep, trim = c["cloth"], c["cloth_dark"], c["trim"]
    neck = ([(-31, 170), (-26, 190), (-14, 200), (0, 203), (14, 200), (26, 190), (31, 170)] if back else
            [(-31, 170), (-27, 196), (-17, 212), (0, 217), (17, 212), (27, 196), (31, 170)])
    room.rect(-95, 172, 95, 268, cloth)
    if not back:
        room.poly([(-44, 250), (-24, 255), (0, 252), (24, 255), (44, 250), (44, 268), (-44, 268)], deep)   # under the bust
    room.poly(neck, c["skin_mid" if dark else "skin"])
    room.line(neck, trim, 3)
    room.rect(-95, 324, 95, 424, cloth)
    if dark:
        room.rect(-95, 384, 95, 424, deep)
    elif not back:
        room.rect(-95, 268, 95, 275, c["skin_mid"])   # shadow of the top
    for y, width in ((268, 3.4), (326, 5), (424, 3.4)):
        room.line([(-95, y), (95, y)], trim, width)


def _drawing(body: Body) -> dict:
    """Place in the drawing of every vertex of the body."""
    spots = [*TRUNK.values(), *LEG_TOP, *(p for row in LEG for p in _leg_ring(*row))]
    for x, tall, deep, s in ARM_RINGS:
        spots += [(x, ARM[0] - tall * math.sin(math.radians(90 - 60 * i)), s + deep * math.cos(math.radians(90 - 60 * i)) * 1.12) for i in range(6)]
    return {tuple(round(c, 6) for c in body.at(side * x if x else 0.0, y, s)): (x, y, s) for x, y, s in spots for side in (1, -1)}


def _keep(piece: list, limit: Callable) -> list:
    out = []
    for p, q in zip(piece, piece[1:] + piece[:1]):
        a, b = limit(*p[:3]), limit(*q[:3])
        if a >= 0:
            out.append(p)
        if (a >= 0) != (b >= 0):
            t = a / (a - b)
            share = {k: p[9].get(k, 0) * (1 - t) + q[9].get(k, 0) * t for k in {**p[9], **q[9]}}
            out.append((*(u + (v - u) * t for u, v in zip(p[:9], q[:9])), share))
    return out


def _unit(v):
    size = math.sqrt(sum(c * c for c in v)) or 1
    return tuple(c / size for c in v)


def _band(a: list, b: list) -> list:
    return [[a[i], a[(i + 1) % len(a)], b[(i + 1) % len(a)], b[i]] for i in range(len(a))]


def _leg_ring(y, inner, outer, back, front) -> list:
    c, w, m = (inner + outer) / 2, (outer - inner) / 2, (back + front) / 2
    return [(outer, y, m), (c + w * .45, y, front), (c - w * .5, y, front), (inner, y, m), (c - w * .5, y, back), (c + w * .45, y, back)]
