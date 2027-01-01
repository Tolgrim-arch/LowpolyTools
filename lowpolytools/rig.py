"""Skeleton and skin weights. Pure Python; blender.py turns them into an armature.

Bones are named after their job, in pairs with _l and _r (_r is +X, the viewer's right). Any character built with
Skeleton.humanoid() can play every clip in motion.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Callable

from .geometry import Part, Point, mirrored_skin

CORE = ["hips", "spine", "chest", "neck", "head"]
LIMBS = ["shoulder", "upper_arm", "lower_arm", "hand", "upper_leg", "lower_leg", "foot"]
MAX_INFLUENCES = 4


@dataclass(frozen=True)
class Spring:
    """How a part follows the body. All values are per part, whatever its size.

    stiffness   how fast it returns to its place, in swings per second: 1.5 heavy cloth, 5 firm
    damping     how soon it stops: .2 keeps bouncing, 1 returns once without passing its place
    elasticity  how much it can stretch or squash along the bone, as a share of its length: 0 is a rod
    gravity     0 follows the body rigidly when it leans, 1 always hangs as in the T-pose
    limit       farthest swing from its place, in degrees
    wind        degrees it stirs in a still pose
    """
    stiffness: float = 2.2
    damping: float = .4
    elasticity: float = 0.0
    gravity: float = .6
    limit: float = 40
    wind: float = 1.0

    def but(self, **changes) -> "Spring":
        return replace(self, **changes)


SPRINGS = {
    "hair": Spring(2.2, .40, 0, .70, 45, 1.2),
    "stiff_hair": Spring(4.0, .35, 0, .10, 18, .8),          # tufts and spikes that stand up
    "cloth": Spring(1.9, .65, 0, .60, 35, .8),               # coats, skirts, capes, scarves
    "tail": Spring(1.6, .35, 0, .10, 55, 3.0),               # animal tails, held up by themselves
    "ear": Spring(4.5, .35, 0, .10, 25, .6),                 # long or animal ears
    "bust": Spring(4.6, .35, .08, .05, 12, 0),
    "glutes": Spring(5.5, .42, .05, .05, 8, 0),
    "accessory": Spring(2.6, .25, 0, .95, 50, .6),           # earrings, pendants, straps, bags
}


@dataclass
class Bone:
    parent: str | None
    head: Point
    tail: Point
    spring: Spring | None = None   # secondary motion: see secondary.py
    clear: str = ""     # "front" or "back": swings out so the leg of its side never pokes through it


@dataclass(eq=False)
class Skeleton:
    scale: float = 1.0
    bones: dict[str, Bone] = field(default_factory=dict)
    head_radius: float = 0.0   # head with hair: raised arms open up to go round it
    soles: dict[str, list[Point]] = field(default_factory=dict)
    stance: object = None      # posture from the side: see stand()

    @classmethod
    def humanoid(cls, *, hips, spine, chest, neck, head, top, shoulder, elbow, wrist, hand, hip, knee, ankle, toe,
                 scale: float = 1.0, head_radius: float = 0.0) -> "Skeleton":
        """Joint positions in the character's own units. Sides are given for +X and mirrored."""
        s = cls(scale, head_radius=head_radius * scale)
        points = [hips, spine, chest, neck, head, top]
        for i, name in enumerate(CORE):
            s.add(name, CORE[i - 1] if i else None, points[i], points[i + 1])
        inner = (shoulder[0] * .25, shoulder[1], shoulder[2])
        for name, parent, a, b in (("shoulder", "chest", inner, shoulder), ("upper_arm", "shoulder", shoulder, elbow),
                                   ("lower_arm", "upper_arm", elbow, wrist), ("hand", "lower_arm", wrist, hand),
                                   ("upper_leg", "hips", hip, knee), ("lower_leg", "upper_leg", knee, ankle),
                                   ("foot", "lower_leg", ankle, toe)):
            s.add(name + "_r", parent if parent in CORE else parent + "_r", a, b, mirror=True)
        return s

    def add(self, name: str, parent: str | None, head: Point, tail: Point, spring: "str | Spring | None" = None,
            mirror: bool = False, clear: str = "") -> None:
        """`spring` is a name from SPRINGS, or one adjusted: SPRINGS["hair"].but(stiffness=3)."""
        k = self.scale
        spring = SPRINGS[spring] if isinstance(spring, str) else spring
        self.bones[name] = Bone(parent, tuple(c * k for c in head), tuple(c * k for c in tail), spring, clear)
        if mirror:
            flip = lambda p: (-p[0], p[1], p[2])
            other = parent[:-1] + "l" if parent and parent.endswith("_r") else parent
            self.add(name[:-1] + "l", other, flip(head), flip(tail), spring, clear=clear)

    def chain(self, name: str, parent: str, points: list[Point], spring: "str | Spring | None" = None,
              mirror: bool = False) -> None:
        """name_1, name_2... through the points, for hair, tails or straps that bend. With mirror: name_1_r, name_1_l..."""
        end = "_r" if mirror else ""
        for i in range(len(points) - 1):
            self.add(f"{name}_{i + 1}{end}", parent if i == 0 else f"{name}_{i}{end}", points[i], points[i + 1], spring, mirror)

    def stand(self, amount: float = 1.0, curve: dict | None = None) -> None:
        """Give the figure a natural posture from the side (see profile.Stance). Call it once, after the last bone, and return
        SKELETON.bend(parts) from build()."""
        from .profile import Stance
        self.stance = Stance(self, amount, curve)
        self.stance.bend_bones()

    def bend(self, parts):
        """The finished parts, in metres, in the posture of stand()."""
        return self.stance.bend(parts)

    def hangs_from(self, bone: str, holder: str) -> bool:
        up = self.bones[bone].parent
        while up and up != holder:
            up = self.bones[up].parent
        return up == holder

    def find_soles(self, parts) -> None:
        """Points of each foot that touch the floor, from the shoes as modelled. They keep every clip grounded."""
        for side in "rl":
            foot = [p for part in parts for p, w in zip(part.verts, self.weights(part)) if w.get(f"foot_{side}", 0) > .5]
            if not foot:
                raise ValueError(f"nothing is skinned to foot_{side}: the clips need shoes or feet of their own")
            low = min(p[2] for p in foot)
            tall = self.bones["head"].tail[2]
            self.soles[side] = [p for p in foot if p[2] < low + .012 * tall]

    # ----- weights -----------------------------------------------------------------------------
    def chain_weights(self, chain: str, p: Point, softness: float = .22) -> dict[str, float]:
        """Weights along bones that follow each other. Each joint blends over a share of its shorter bone."""
        names = chain.split(">")
        out, rest = {}, 1.0
        for a, b in zip(names, names[1:]):
            one, two = self.bones[a], self.bones[b]
            d1, l1 = _direction(one.head, one.tail)
            d2, l2 = _direction(two.head, two.tail)
            axis, _ = _direction((0, 0, 0), tuple(x + y for x, y in zip(d1, d2)))
            if sum(x * y for x, y in zip(d1, d2)) < 0:   # hips point up and legs down: follow the leg
                axis = d2
            along = sum((q - j) * c for q, j, c in zip(p, two.head, axis))
            reach = softness * min(l1, l2)
            t = min(max((along + reach) / (2 * reach), 0), 1)
            t = t * t * (3 - 2 * t)
            out[a] = rest * (1 - t)
            rest *= t
        out[names[-1]] = rest
        return out

    def _raw(self, skin, p: Point) -> dict[str, float]:
        if isinstance(skin, Worn):
            out = {}
            for spot, share in skin.spots[Worn.key(p)]:
                for b, w in self._raw(skin.base, spot).items():
                    out[b] = out.get(b, 0) + w * share
            return out
        if isinstance(skin, Soft):
            raw = self._raw(skin.base, p)
            for name in skin.bones:
                b = self.bones[name]
                middle = tuple((x + y) / 2 for x, y in zip(b.head, b.tail))
                far = math.dist(p, middle) / (skin.reach * math.dist(b.head, b.tail))
                w = skin.amount * (1 - far * far) ** 2 if far < 1 else 0
                raw = blend(raw, {name: 1.0}, w)
            return raw
        return skin(p) if callable(skin) else self.chain_weights(skin, p)

    def weights(self, part: Part) -> list[dict[str, float]]:
        result = []
        for p in part.verts:
            raw = self._raw(part.skin, p)
            best = sorted(((w, b) for b, w in raw.items() if w > .005), reverse=True)[:MAX_INFLUENCES]
            total = sum(w for w, _ in best)
            if not best:
                raise ValueError(f"{part.name}: a vertex has no bone")
            result.append({b: w / total for w, b in best})
        return result


@dataclass(frozen=True)
class Soft:
    """Skin for a surface with soft parts on it, such as bust, glutes or belly: `base` is the usual skin, and points
    near each bone move with it, less and less up to `reach` bone lengths from its middle."""
    base: str | Callable
    bones: tuple[str, ...]
    reach: float = 1.4
    amount: float = .9

    def mirrored(self) -> "Soft":
        return replace(self, base=mirrored_skin(self.base), bones=tuple(mirrored_skin(b) for b in self.bones))


@dataclass(frozen=True)
class Worn:
    """Skin for a surface made from another one (see body.garment). Each point has exactly the weights of the place it
    was taken from: weights worked out at its own place differ a little, enough for the skin to come through in a crease."""
    base: "str | Callable | Soft"
    spots: dict   # key(point): [(point of the surface below, share)]

    @staticmethod
    def key(p: Point) -> Point:
        return tuple(round(c, 6) for c in p)


def _direction(a: Point, b: Point) -> tuple[Point, float]:
    d = tuple(y - x for x, y in zip(a, b))
    size = math.sqrt(sum(c * c for c in d))
    return tuple(c / (size or 1) for c in d), size


def blend(a: dict[str, float], b: dict[str, float], t: float) -> dict[str, float]:
    return {k: a.get(k, 0) * (1 - t) + b.get(k, 0) * t for k in {*a, *b}}


def panels(top_bone: str, bones: dict[str, tuple[float, float]], top: float, bottom: float, amount: float = 1.0,
           scale: float = 1.0, knee: float | None = None) -> Callable[[Point], dict[str, float]]:
    """Skin for skirts and coats. Above `top` (height) all follows top_bone; by `bottom`, `amount` of the weight has
    moved to the bones, shared by closeness to each one's (x, y).
    Long cloth folds better in two: with `knee` (a height), the part below it follows bones named ..._tip_r and _l."""
    def skin(p):
        t = min(max((top - p[2]) / (top - bottom), 0), 1)
        near = {b: 1 / ((p[0] - x * scale) ** 2 + (p[1] - y * scale) ** 2 + (.05 * scale) ** 2) ** 1.2
                for b, (x, y) in bones.items()}
        total = sum(near.values())
        share = {b: w / total for b, w in near.items()}
        if knee is not None:
            k = min(max((knee - p[2]) / (.12 * scale) * .5 + .5, 0), 1)
            tips = {f"{b[:-2]}_tip{b[-2:]}": w for b, w in share.items()}
            share = blend(share, tips, k)
        return blend({top_bone: 1.0}, share, t * t * (3 - 2 * t) * amount)
    return skin
