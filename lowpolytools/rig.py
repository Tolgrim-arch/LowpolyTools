"""Skeleton and skin weights. Pure Python; blender.py turns them into an armature.

Bones are named after their job, in pairs with _l and _r (_r is +X, the viewer's right). Any character built with
Skeleton.humanoid() can play every clip in motion.py.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

from .geometry import Part, Point

CORE = ["hips", "spine", "chest", "neck", "head"]
LIMBS = ["shoulder", "upper_arm", "lower_arm", "hand", "upper_leg", "lower_leg", "foot"]
MAX_INFLUENCES = 4


@dataclass
class Bone:
    parent: str | None
    head: Point
    tail: Point
    sway: float = 0.0   # how much it trails behind the body: hair, coat, tail
    clear: str = ""     # "front" or "back": swings out so the leg of its side never pokes through it
    firm: bool = False  # with sway: a wing or an animal tail, which trails but holds itself up instead of hanging


@dataclass
class Skeleton:
    scale: float = 1.0
    bones: dict[str, Bone] = field(default_factory=dict)
    head_radius: float = 0.0   # head with hair: raised arms open up to go round it
    soles: dict[str, list[Point]] = field(default_factory=dict)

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

    def add(self, name: str, parent: str | None, head: Point, tail: Point, sway: float = 0.0, mirror: bool = False,
            clear: str = "", firm: bool = False) -> None:
        k = self.scale
        self.bones[name] = Bone(parent, tuple(c * k for c in head), tuple(c * k for c in tail), sway, clear, firm)
        if mirror:
            flip = lambda p: (-p[0], p[1], p[2])
            other = parent[:-1] + "l" if parent and parent.endswith("_r") else parent
            self.add(name[:-1] + "l", other, flip(head), flip(tail), sway, clear=clear, firm=firm)

    def chain(self, name: str, parent: str, points: list[Point], sway: float = 0.0, firm: bool = False,
              mirror: bool = False) -> None:
        """name_1, name_2... through the points. With mirror: name_1_r, name_1_l..."""
        end = "_r" if mirror else ""
        for i in range(len(points) - 1):
            self.add(f"{name}_{i + 1}{end}", parent if i == 0 else f"{name}_{i}{end}", points[i], points[i + 1], sway, mirror,
                     firm=firm)

    def find_soles(self, parts) -> None:
        """Points of each foot that touch the floor, from the shoes as modelled. They keep every clip grounded."""
        for side in "rl":
            foot = [p for part in parts if part.skin == f"foot_{side}" for p in part.verts]
            if not foot:
                raise ValueError(f"no part is skinned to foot_{side}: the clips need shoes or feet of their own")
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

    def soft(self, chain: str, softness: float = .6) -> Callable[[Point], dict[str, float]]:
        """Skin like a chain of bones, with a wider bend: for a loose garment over a joint, such as the leg of short trousers."""
        return lambda p: self.chain_weights(chain, p, softness)

    def weights(self, part: Part) -> list[dict[str, float]]:
        result = []
        for p in part.verts:
            raw = part.skin(p) if callable(part.skin) else self.chain_weights(part.skin, p)
            best = sorted(((w, b) for b, w in raw.items() if w > .005), reverse=True)[:MAX_INFLUENCES]
            total = sum(w for w, _ in best)
            if not best:
                raise ValueError(f"{part.name}: a vertex has no bone")
            result.append({b: w / total for w, b in best})
        return result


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
