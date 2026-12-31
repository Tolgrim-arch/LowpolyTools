"""Secondary motion: spring bones and jiggle for hair, ears, tails, cloth, soft parts and accessories.

Each bone with a Spring (rig.py) is a weight at the end of a rod held by its parent. The body moves, the weight lags,
overshoots and settles. The result is baked into the clips, so every player and video tool shows it.

A clip repeats, so it is simulated for a few rounds until the last frame leads into the first, and kept. A video is
simulated from its start to its end, so hair also reacts to the change from one clip to the next.
"""
from __future__ import annotations

import math
import weakref

import bpy  # noqa: F401  (mathutils is only found after it)
from mathutils import Matrix, Quaternion, Vector

from .motion import breeze

FPS = 24
STEPS = 5      # springs are solved this many times per frame
ROUNDS = 2.5   # seconds of warm-up before a loop is kept, at least
_loops: "weakref.WeakKeyDictionary" = weakref.WeakKeyDictionary()


def _turn(angles) -> Quaternion:
    x, y, z = (math.radians(a) for a in angles)
    return Quaternion((0, 0, 1), z) @ Quaternion((1, 0, 0), x) @ Quaternion((0, 1, 0), y)


def _covers_legs(skeleton, spec) -> bool:
    """A front panel in front of the legs, as in a skirt, rather than at their sides."""
    leg = skeleton.bones["upper_leg_r"]
    return abs(spec.tail[0]) < abs(leg.head[0]) + .22 * (leg.head[2] - leg.tail[2])


def _off_the_body(skeleton, placed, spec, spin) -> Quaternion:
    """Swing long hair outwards until its tip is a little farther from the torso than it was modelled."""
    chest = placed["chest"].inverted()
    facing = (chest @ placed["head"]).to_3x3() @ Vector((0, math.copysign(1, spec.tail[1]), 0))
    out = Vector((facing.x, facing.y, 0)).normalized()
    axis = (placed[spec.parent].inverted() @ placed["chest"]).to_3x3() @ Vector((0, 0, -1)).cross(out)
    hang = Vector(spec.tail) - Vector(spec.head)
    for degrees in range(0, 91, 2):
        turned = Quaternion(axis, math.radians(degrees)) @ spin
        tip = chest @ placed[spec.parent] @ (Vector(spec.head) + turned @ hang)
        if tip.dot(out) >= 1.08 * abs(spec.tail[1]):
            return turned
    return spin


def _clear_of_floor(skeleton, placed, spec, spin, way: int) -> float:
    """Swing that lays a long coat on the floor instead of through it when the character sits or squats."""
    floor = min((placed[f"foot_{s}"] @ Vector(p)).z for s in "rl" for p in skeleton.soles[s])
    above = (placed[spec.parent] @ Vector(spec.head)).z - floor
    hang = placed[spec.parent].to_3x3() @ (spin @ (Vector(spec.tail) - Vector(spec.head)))
    length = math.hypot(hang.y, hang.z) * 1.12
    if above >= length:
        return -math.pi
    return math.acos(max(above, 0) / length) - math.atan2(way * hang.y, -hang.z)


def _clear_of_leg(skeleton, placed, spec, spin, side: str, sign: int) -> float:
    """Extra swing about X, in radians, that keeps a cloth panel in front of, or behind, one leg."""
    thigh, shin = skeleton.bones[f"upper_leg_{side}"], skeleton.bones[f"lower_leg_{side}"]
    to_parent = placed[spec.parent].inverted() if placed else Matrix()
    hip, knee, ankle = (to_parent @ ((placed[b] if placed else Matrix()) @ Vector(p)) for b, p in (
        (f"upper_leg_{side}", thigh.head), (f"lower_leg_{side}", shin.head), (f"lower_leg_{side}", shin.tail)))
    root = Vector(spec.head)
    tip = root + spin @ (Vector(spec.tail) - root)
    length, need = (tip - root).length, 0.0
    lean = lambda p: math.atan2(sign * (p.y - root.y), root.z - p.z)
    margin = .10 * length
    # A panel made of two bones must also clear what its lower half will meet.
    reach = length + sum(math.dist(b.head, b.tail) for b in skeleton.bones.values()
                         if b.clear and math.dist(b.head, spec.tail) < 1e-6)
    points = [a.lerp(b, i / 6) for a, b in ((hip, knee), (knee, ankle)) for i in range(1, 7)]
    sole = (to_parent @ placed[f"foot_{side}"]) if placed else Matrix()
    points += [sole @ Vector(p) for p in skeleton.soles[side]]
    for p in points:
        p.y += sign * margin
        down = math.hypot(p.y - root.y, p.z - root.z)
        if p.z < root.z and .2 * length < down < reach * 1.12:
            need = max(need, lean(p) - lean(tip))
    return need


def _open_arm(skeleton, spin, side: str) -> None:
    """Open a raised arm sideways until forearm and hand clear the head, however big the head is."""
    def place(bone):
        spec = skeleton.bones[bone]
        around = Matrix.Translation(spec.head) @ spin[bone].to_matrix().to_4x4() @ Matrix.Translation(-Vector(spec.head))
        return (place(spec.parent) if spec.parent else Matrix()) @ around
    head, original = skeleton.bones["head"], spin[f"upper_arm_{side}"]
    bent = spin[f"lower_arm_{side}"]
    middle = place("head") @ ((Vector(head.head) + Vector(head.tail)) / 2)
    hand = skeleton.bones[f"hand_{side}"]
    sign, reach = 1 if side == "r" else -1, skeleton.head_radius + .25 * (Vector(hand.tail) - Vector(hand.head)).length

    def clear(degrees):
        turn = math.radians(sign * degrees)
        if low_hand:   # unbend the elbow until the hand is off the face
            spin[f"lower_arm_{side}"] = Quaternion((0, 0, 1), turn) @ bent
        else:
            spin[f"upper_arm_{side}"] = Quaternion((0, 1, 0), turn) @ original
        arm = place(f"lower_arm_{side}")
        elbow, wrist = (arm @ Vector(p) for p in (skeleton.bones[f"lower_arm_{side}"].head, hand.head))
        tip = place(f"hand_{side}") @ Vector(hand.tail)
        if tip.z < middle.z:   # a hand at the chin is there on purpose: keep it off the skin
            return all((wrist.lerp(tip, i / 2) - middle).length > 1.0 * skeleton.head_radius for i in range(3))
        points = [elbow.lerp(wrist, i / 4) for i in range(5)] + [wrist.lerp(tip, i / 3) for i in range(1, 4)]
        return all((p - middle).length > reach for p in points)

    low_hand = (place(f"hand_{side}") @ Vector(hand.tail)).z < middle.z
    if clear(0):
        return
    low, high = 0.0, 60.0
    if not clear(high):
        clear(0)
        return
    for _ in range(7):
        half = (low + high) / 2
        low, high = (low, half) if clear(half) else (half, high)
    clear(high)


def body(skeleton, clip, t: float) -> tuple[dict, Vector]:
    """What the clip itself says: turns in world axes, and the step of the hips that keeps the feet on the floor."""
    pose = clip.pose(t % 1)
    leg = skeleton.bones["upper_leg_r"].head[2]
    spin = {b: _turn(pose.turn.get(b, (0, 0, 0))) for b in skeleton.bones}
    if skeleton.head_radius:
        for side in "rl":
            _open_arm(skeleton, spin, side)
    placed = {}
    for bone, spec in skeleton.bones.items():
        if not spec.spring:
            placed[bone] = _place(placed, spec, spin[bone])
    drop = -min((placed[f"foot_{side}"] @ Vector(p)).z for side in "rl" for p in skeleton.soles[side])
    return spin, Vector((pose.shift * leg, 0, drop + pose.lift * leg))


def _place(placed, spec, spin, slide=None) -> Matrix:
    around = Matrix.Translation(spec.head) @ spin.to_matrix().to_4x4() @ Matrix.Translation(-Vector(spec.head))
    if slide is not None:
        around = Matrix.Translation(slide) @ around
    return (placed[spec.parent] if spec.parent else Matrix()) @ around


def _held(skeleton, placed, bone, spec, spin, grounded: bool) -> Quaternion:
    """The nearest turn to `spin` that keeps cloth off legs and floor, and long hair off the torso."""
    if spec.clear:
        # Only what the pose adds counts: at rest the cloth hangs where it was modelled.
        need = {way: [min(max(0, _clear_of_leg(skeleton, placed, spec, spin, side, way)
                          - _clear_of_leg(skeleton, None, spec, Quaternion(), side, way)), math.radians(78)) for side in
                      (bone[-1], "l" if bone[-1] == "r" else "r")] for way in (1, -1)}
        # The cloth is one piece: a leg also lifts the panel beside it, and drags the front ones along.
        floor = lambda way: _clear_of_floor(skeleton, placed, spec, spin, way) if grounded else 0
        if spec.clear == "back":
            swing = max(need[1][0], .85 * need[1][1], floor(1))
        elif _covers_legs(skeleton, spec):
            swing = -max(need[-1][0], .85 * need[-1][1], floor(-1))
        else:   # an open coat: its fronts hang outside the legs and fall back with the rest
            swing = max(.6 * max(need[1]), floor(1), 0)
        return Quaternion((1, 0, 0), swing) @ spin
    head = skeleton.bones["head"]
    if skeleton.hangs_from(bone, "head") and spec.tail[2] < (head.head[2] + head.tail[2]) / 2:
        return _off_the_body(skeleton, placed, spec, spin)
    return spin


class Springs:
    """The state of every spring bone, advanced one frame at a time."""

    def __init__(self, skeleton):
        self.skeleton = skeleton
        self.bones = [(b, s) for b, s in skeleton.bones.items() if s.spring]
        self.stopped = set()   # bones that ended the last frame against their limit
        self.state = {}   # bone: (weight, its speed, root, where the weight wants to be)

    def advance(self, spin: dict, move: Vector, wind: float, grounded: bool = True) -> tuple[dict, dict]:
        """The frame's turns with the springs solved, and how far elastic bones slide."""
        spin, slide, placed = dict(spin), {}, {}
        self.stopped = set()
        for bone, spec in self.skeleton.bones.items():
            if not spec.spring:
                placed[bone] = _place(placed, spec, spin[bone])
                continue
            s, rod = spec.spring, Vector(spec.tail) - Vector(spec.head)
            holder = placed[spec.parent].to_quaternion()
            root = placed[spec.parent] @ Vector(spec.head) + move
            # Gravity turns the rod back towards how it was modelled hanging, whichever way the body leans.
            facing = holder.to_swing_twist("Z")[1]
            upright = Quaternion((0, 0, 1), facing) @ rod
            goal = (holder @ rod).lerp(upright, s.gravity).normalized() * rod.length
            goal = Quaternion((1, 0, 0), math.radians(s.wind * wind)) @ goal
            aim = root + goal
            at, speed, root0, aim0 = self.state.get(bone, (aim, Vector(), root, aim))
            at, speed = at.copy(), speed.copy()
            pull, drag, dt = (math.tau * s.stiffness) ** 2, 2 * s.damping * math.tau * s.stiffness, 1 / FPS / STEPS
            flow = (aim - aim0) * FPS
            for i in range(1, STEPS + 1):
                k = i / STEPS
                want, base = aim0.lerp(aim, k), root0.lerp(root, k)
                speed += ((want - at) * pull - (speed - flow) * drag) * dt
                before, at = at, at + speed * dt
                at = _limited(at - base, want - base, s) + base
                speed = (at - before) / dt
            arm = at - root
            if math.degrees(arm.angle(goal, 0)) > .97 * s.limit:
                self.stopped.add(bone)
            straight = arm.normalized() * rod.length
            turn = rod.rotation_difference(holder.inverted() @ straight)
            held = _held(self.skeleton, placed, bone, spec, turn, grounded)
            if held.rotation_difference(turn).angle > 1e-4:   # pushed: it leaves with what pushes it
                turn, speed = held, flow
                straight = holder @ (held @ rod)
                at = root + straight
                arm = straight
            spin[bone] = turn
            if s.elasticity:
                slide[bone] = holder.inverted() @ (arm - straight)
            placed[bone] = _place(placed, spec, turn, slide.get(bone))
            self.state[bone] = (at, speed, root, aim)
        return spin, slide


def _limited(arm: Vector, goal: Vector, s) -> Vector:
    """Keep the rod's length, give or take its elasticity, and its angle to the goal within the limit."""
    size = goal.length
    length = min(max(arm.length, size * (1 - s.elasticity)), size * (1 + s.elasticity))
    angle, most = goal.angle(arm, 0), math.radians(s.limit)
    if angle > most:
        arm = Quaternion(goal.cross(arm), most) @ goal if goal.cross(arm).length > 1e-9 else goal
    return arm.normalized() * length


def clip_pose(skeleton, clip, t: float) -> tuple[dict, dict, Vector]:
    """Turns, slides and hip step of a clip at phase t."""
    spin, move = body(skeleton, clip, t)
    if not any(s.spring for s in skeleton.bones.values()):
        return spin, {}, move
    frames = _loop(skeleton, clip)
    place = (t % 1) * len(frames)
    i, k = int(place + 1e-6), place - int(place + 1e-6)
    (turns, slides, _), (turns2, slides2, _) = frames[i % len(frames)], frames[(i + 1) % len(frames)]
    k = max(k, 0)
    spin.update({b: turns[b].slerp(turns2[b], k) for b in turns})
    return spin, {b: slides[b].lerp(slides2[b], k) for b in slides}, move


def _loop(skeleton, clip) -> list[tuple[dict, dict, set]]:
    """One settled round of a clip: the springs' part of every frame."""
    kept = _loops.setdefault(skeleton, {})
    key = (id(clip), repr([(b, s.spring) for b, s in skeleton.bones.items() if s.spring]))
    if key not in kept:
        n = max(1, round(clip.seconds * FPS))
        poses = [body(skeleton, clip, i / n) for i in range(n)]
        springs, names = Springs(skeleton), [b for b, s in skeleton.bones.items() if s.spring]
        out = []
        for round_ in range(1 + math.ceil(ROUNDS * FPS / n)):
            out = []
            for i, (spin, move) in enumerate(poses):
                turns, slides = springs.advance(spin, move, breeze(i / n), clip.grounded)
                out.append(({b: turns[b] for b in names}, slides, springs.stopped))
        kept[key] = (clip, out)   # the clip is kept too, so its id is not reused
    return kept[key][1]


class Timeline:
    """A sequence of clips [(start, name)] with the springs simulated from the first frame to the last."""

    def __init__(self, skeleton, clips, plan: list[tuple[float, str]], seconds: float, fade: float = .3):
        first = clips[plan[0][1]]
        springs = Springs(skeleton)
        for i in range(round(ROUNDS * FPS)):   # start already in motion, not from the modelled pose
            t = i / FPS - round(ROUNDS * FPS) / FPS
            springs.advance(*body(skeleton, first, t / first.seconds), breeze(t / first.seconds), first.grounded)
        self.frames = []
        for f in range(round(seconds * FPS) + 1):
            t = f / FPS
            i = max(k for k, (start, _) in enumerate(plan) if start <= t + 1e-6)
            start, clip = plan[i][0], clips[plan[i][1]]
            spin, move = body(skeleton, clip, (t - start) / clip.seconds)
            if i and t - start < fade:
                k = (t - start) / fade
                k = k * k * (3 - 2 * k)
                before, old = plan[i - 1][0], clips[plan[i - 1][1]]
                spin0, move0 = body(skeleton, old, (t - before) / old.seconds)
                spin, move = {b: spin0[b].slerp(spin[b], k) for b in spin}, move0.lerp(move, k)
            self.frames.append((*springs.advance(spin, move, breeze(t / clip.seconds), clip.grounded), move))

    def at(self, t: float) -> tuple[dict, dict, Vector]:
        return self.frames[min(round(t * FPS), len(self.frames) - 1)]


def report(skeleton, clips) -> list[dict]:
    """How every spring bone behaves, over all clips. Shares are 0 to 1; `moved` is in lengths of the bone.
    swing: farthest from how it was modelled, in degrees; stopped: most time against its limit in one clip;
    seam: step from the last frame to the first over the largest step inside the clip."""
    out = []
    for bone, spec in skeleton.bones.items():
        if not spec.spring:
            continue
        rod = Vector(spec.tail) - Vector(spec.head)
        row = {"bone": bone, "spring": spec.spring, "swing": (0.0, ""), "moved": (0.0, ""), "stopped": (0.0, ""), "seam": (0.0, "")}
        for name, clip in clips.items():
            frames = _loop(skeleton, clip)
            tips = [(turns[bone] @ rod + slides.get(bone, Vector())) / rod.length for turns, slides, _ in frames]
            steps = [(b - a).length for a, b in zip(tips, tips[1:])]
            values = {"swing": max(math.degrees(rod.angle(tip)) for tip in tips), "moved": max((a - tips[0]).length for a in tips),
                      "stopped": sum(bone in stopped for *_, stopped in frames) / len(frames),
                      "seam": (tips[0] - tips[-1]).length / max(max(steps, default=0), .01)}
            for k, v in values.items():
                row[k] = max(row[k], (v, name))
        out.append(row)
    return out
