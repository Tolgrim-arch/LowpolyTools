"""How a figure stands and how deep it is, seen from the side. Pure Python.

Most references show only the front, and a figure drawn from the front alone comes out as a straight column from the side.
Stance bends the finished figure into a natural S; leg_depths and trunk_depths give each width a believable depth.
Neither touches x or z, so the front view stays exactly as traced.
"""
from __future__ import annotations

import math

# How far each level lies behind the plumb line, as a share of the height: legs lean forward from the ankle to the hip, the waist
# is hollow, shoulders go back, and the neck brings the head forward. Half of what a stylised anatomy sheet shows.
CURVE = {"ankle": .020, "calf": .021, "knee": .003, "thigh": -.007, "hip": -.004, "waist": -.014, "ribs": -.007,
         "bust": .001, "shoulder": .013, "neck": .009, "head": -.005}
ARM = ("upper_arm", "lower_arm", "hand")
TRUNK = ("hips", "spine", "chest", "neck", "shoulder", "upper_leg", "lower_leg")

# Depth to the front and to the back, in half widths of that level.
LEG = [(0, 1.05, 1.35), (.35, .85, 1.35), (.68, .80, 1.34), (.86, .92, 1.22), (1, 1.22, .92), (1.2, 1.18, 1.0), (1.55, 1.27, 1.13), (2, 1.2, 1.2)]
WAIST_TO_NECK = [(-1, .55, .72), (-.6, .54, .80), (0, .66, .60), (.4, .68, .56), (.62, .76, .60), (.8, .74, .62), (1, .85, .85)]


def _smooth(points, t: float) -> tuple[float, ...]:
    """Values at t between rows (t, value, ...), easing in and out of each one."""
    if t <= points[0][0]:
        return tuple(points[0][1:])
    for a, b in zip(points, points[1:]):
        if t <= b[0]:
            k = (t - a[0]) / (b[0] - a[0])
            k = k * k * (3 - 2 * k)
            return tuple(p + (q - p) * k for p, q in zip(a[1:], b[1:]))
    return tuple(points[-1][1:])


class Stance:
    """Moves bones and vertices back or forward by their height. What hangs from the head, the arms, a foot or a chain of its own
    (wings, tail, coat) moves in one piece with the level it hangs from. `amount` 0 is a column, 1 the usual curve;
    `curve` changes single levels, for a hunched or a haughty character."""

    def __init__(self, skeleton, amount: float = 1.0, curve: dict | None = None):
        b, mix = skeleton.bones, lambda p, q, t: p + (q - p) * t
        z = {n: b[n].head[2] for n in ("neck", "head")} | {"shoulder": b["upper_arm_r"].head[2], "hip": b["upper_leg_r"].head[2],
             "knee": b["lower_leg_r"].head[2], "ankle": b["foot_r"].head[2], "ribs": b["chest"].head[2]}
        z |= {"calf": mix(z["knee"], z["ankle"], .33), "thigh": mix(z["knee"], z["hip"], .6),
              "waist": mix(b["spine"].head[2], z["ribs"], .35), "bust": mix(z["ribs"], z["shoulder"], .5)}
        tall, wanted = b["head"].tail[2], CURVE | (curve or {})
        self.levels = sorted((z[n], v * amount * tall) for n, v in wanted.items())
        self.fixed, self.skeleton = {}, skeleton
        for name in b:
            up = name
            while up not in ("head", "foot_r", "foot_l") and up[:-2] not in ARM and up[:-2] not in TRUNK and up not in TRUNK and b[up].parent:
                up = b[up].parent
            if up == "head":
                self.fixed[name] = self.at(z["head"])
            elif up.startswith("foot"):
                self.fixed[name] = self.at(z["ankle"])
            elif up[:-2] in ARM:
                self.fixed[name] = self.at(z["shoulder"])
            elif up != name:   # a chain of its own: the level of its first bone
                root = name
                while b[root].parent != up:
                    root = b[root].parent
                self.fixed[name] = self.at(b[root].head[2])
                if b[root].clear:   # a coat stays clear of the legs and the seat, instead of following the hollow waist
                    self.fixed[name] = (max if b[root].clear == "back" else min)(self.fixed[name], self.at(z["hip"]))

    def at(self, z: float) -> float:
        return _smooth(self.levels, z)[0]

    def bend_bones(self) -> None:
        for name, bone in self.skeleton.bones.items():
            move = lambda p: (p[0], p[1] + self.fixed.get(name, self.at(p[2])), p[2])
            bone.head, bone.tail = move(bone.head), move(bone.tail)

    def bend(self, parts):
        for part in parts:
            weights = self.skeleton.weights(part)
            part.verts = [(x, y + sum(w * self.fixed.get(b, self.at(z)) for b, w in ws.items()), z)
                          for (x, y, z), ws in zip(part.verts, weights)]
        return parts


def leg_depths(rows, ankle: float, knee: float, crotch: float, calf: float = 1.0) -> list[tuple]:
    """Rows for kit.limb from (height, centre x, half width): shin nearly straight, calf behind, knee in front, thigh round.
    `calf` changes how far the calf stands out."""
    out = []
    for z, cx, half in rows:
        t = (z - ankle) / (knee - ankle) if z < knee else 1 + (z - knee) / (crotch - knee)
        front, back = _smooth(LEG, t)
        if .1 < t < 1:
            back = 1 + (back - 1) * calf
        out.append((z, cx, half, half * front, half * back, 0.0))
    return out


def trunk_depths(rows, crotch: float, waist: float, neck: float, bust: float = 0.0, glutes: float = 0.0,
                 bust_at: float = .58, glutes_at: float = -.72) -> list[tuple]:
    """(height, half width, front, back) from (height, half width). bust and glutes add that share of the half width at
    their level (0 for a flat build, about .5 and .35 for a full one) and fade above and below."""
    out = []
    near = lambda t, at, below, above: max(0.0, 1 - ((t - at) / (above if t > at else below)) ** 2)
    for z, half in rows:
        t = (z - waist) / (neck - waist) if z > waist else (z - waist) / (waist - crotch)
        front, back = _smooth(WAIST_TO_NECK, t)
        front += bust * near(t, bust_at, .22, .42)
        back += glutes * near(t, glutes_at, .45, .65)
        out.append((z, half, half * front, half * back))
    return out


# ----- measuring ---------------------------------------------------------------------------------------------------
def outline(skeleton, parts, z: float, height: float, side: bool = False) -> tuple[float, float, float, float] | None:
    """(left, right, front, back) of the body at a height, without arms, head, loose cloth or trinkets. `side`: only the right leg."""
    spots = []
    for part in parts:
        if not _is_body(skeleton, part, height):
            continue
        for face in part.faces:
            for i, j in zip(face, face[1:] + face[:1]):
                a, b = part.verts[i], part.verts[j]
                if (a[2] - z) * (b[2] - z) < 0:
                    t = (z - a[2]) / (b[2] - a[2])
                    p = tuple(u + (v - u) * t for u, v in zip(a, b))
                    if not side or p[0] > 0:
                        spots.append(p)
    if not spots:
        return None
    xs, ys = [p[0] for p in spots], [p[1] for p in spots]
    return min(xs), max(xs), min(ys), max(ys)


def _is_body(skeleton, part, height) -> bool:
    zs = [v[2] for v in part.verts]
    if max(zs) - min(zs) < .06 * height:
        return False
    total = {}
    for w in skeleton.weights(part):
        for b, v in w.items():
            total[b] = total.get(b, 0) + v
    if any(skeleton.bones[b].spring and not skeleton.bones[b].spring.elasticity for b in total):   # coats, hair, wings
        return False
    main = max((b for b in total if not b.startswith("foot")), key=total.get, default="foot")
    return main in TRUNK or main[:-2] in ("upper_leg", "lower_leg")


def measure(character, parts) -> dict:
    """Is there a believable body behind the front view? Clothes that hide the shape on purpose are named in the character's
    PROFILE_HIDDEN = {"back": "why", "legs": "why"}."""
    skeleton, tall = character.SKELETON, character.HEIGHT
    hidden, b = getattr(character, "PROFILE_HIDDEN", {}), skeleton.bones
    knee, ankle, hip = (b[n].head[2] for n in ("lower_leg_r", "foot_r", "upper_leg_r"))
    body = [p for p in parts if _is_body(skeleton, p, tall)]
    cut = lambda z, side=False: outline(skeleton, body, z, tall, side)
    bad, told = [], []

    def judge(ok, text):
        told.append(text)
        if not ok:
            bad.append(text)

    if "legs" in hidden:
        told.append(f"legs hidden: {hidden['legs']}")
    else:
        for name, z, least in (("thigh", knee + (hip - knee) * .5, 1.1), ("calf", knee + (ankle - knee) * .33, .95)):
            q = cut(z, True)
            if q:
                ratio = (q[3] - q[2]) / (q[1] - q[0])
                judge(least <= ratio <= 1.6, f"{name} {ratio:.2f} as deep as wide ({least} to 1.6)")
        rows = [cut(ankle + (knee - ankle) * t, True) for t in (.12, .4, .55, .7, .8, .97)]
        if all(rows):
            out = max(q[3] - (rows[0][3] + (rows[-1][3] - rows[0][3]) * i / 5) for i, q in enumerate(rows)) / (knee - ankle)
            judge(out >= .025, f"calf stands out {out:.1%} of the shin (at least 2.5%)")
    if "back" in hidden:
        told.append(f"back hidden: {hidden['back']}")
    else:
        low, high = hip - .1 * (hip - knee), b["upper_arm_r"].head[2] - .03 * tall
        rows = [(z, cut(z)) for z in (low + (high - low) * i / 14 for i in range(15))]
        rows = [(z, q[3]) for z, q in rows if q]
        seat, blades = max(rows[:6], key=lambda r: r[1]), max(rows[-5:], key=lambda r: r[1])
        deep = max(seat[1] + (blades[1] - seat[1]) * (z - seat[0]) / (blades[0] - seat[0]) - y
                   for z, y in rows if seat[0] < z < blades[0]) / tall
        judge(deep >= .02, f"small of the back {deep:.1%} of the height inside the line from seat to shoulder blades (at least 2%)")
    return {"pass": not bad, "detail": "; ".join(bad or told)}


def measure_face(parts) -> dict:
    """From the side the face must have relief (brow, eye hollow, lips, chin), and hair must not cover it."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    head = next((p for p in parts if p.name == "HEAD"), None)
    eyes = next((p for p in parts if p.name == "EYES"), None)
    if not head or not eyes:
        return {"pass": True, "detail": "no parts named HEAD and EYES"}
    face = [p for p in parts if p.name in ("HEAD", "EYES", "MOUTH")]
    hair = [p for p in parts if p.name.startswith("HAIR")]
    trees = [[BVHTree.FromPolygons([Vector(v) for v in p.verts], p.faces) for p in group] for group in (face, hair)]
    top, low = (min(v[2] for v in eyes.verts) + max(v[2] for v in eyes.verts)) / 2, min(v[2] for v in head.verts)
    back, front = max(v[1] for v in head.verts), min(v[1] for v in head.verts)
    # The line of the face beside the nose, without its slope: a wall has none left.
    x, tall = .06 * (max(v[0] for v in head.verts) - min(v[0] for v in head.verts)), max(v[2] for v in eyes.verts) - low
    line = [(z, h[0].y) for z in (low + tall * (i + .5) / 40 for i in range(2, 40)) if (h := trees[0][0].ray_cast(Vector((x, front - 1, z)), Vector((0, 1, 0))))[0]]
    mz, my = (sum(q[i] for q in line) / len(line) for i in (0, 1))
    slope = sum((z - mz) * (y - my) for z, y in line) / sum((z - mz) ** 2 for z, _ in line)
    off = [y - my - slope * (z - mz) for z, y in line]
    relief = (max(off) - min(off)) / (back - front)
    seen = total = 0
    for i in range(24):
        z = low + (top - low) * (i + .5) / 24
        for k in range(12):
            y = front + (back - front) * .30 * (k + .5) / 12
            hits = [max((h[0].x for t in group if (h := t.ray_cast(Vector((9, y, z)), Vector((-1, 0, 0))))[0]), default=-9) for group in trees]
            if hits[0] > -9:
                total, seen = total + 1, seen + (hits[0] > hits[1])
    share = seen / (total or 1)
    return {"pass": share >= .5 and relief >= .04, "detail": f"{share:.0%} of the front of the face shows from the side (at least 50%); "
            f"brow, lips and chin stand out {relief:.1%} of the head's depth (at least 4%)"}
