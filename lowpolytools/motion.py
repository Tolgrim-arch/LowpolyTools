"""Reusable clips. A clip is a function of phase (0 to 1) that returns a Pose; every clip loops.

Angles are degrees about the world axes of the T-pose (X right, Y back, Z up), so they fit any humanoid skeleton.
Written for the right side (+X); mirror() gives the left. Y is applied first, then X, then Z,
so an arm is lowered before it swings. Useful signs for the right side:
  upper_arm  y + lowers the arm, x - swings a lowered arm forward     lower_arm  z - bends the elbow forward
  hand       x - turns the palm to the front (-80), thumb up
  upper_leg  x - swings the leg forward                               lower_leg  x + bends the knee
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

Angles = tuple[float, float, float]
TAU = 2 * math.pi


@dataclass
class Pose:
    turn: dict[str, Angles] = field(default_factory=dict)
    lift: float = 0.0     # height above the floor, as a share of leg length (jumps)
    shift: float = 0.0    # sideways weight shift, as a share of leg length


@dataclass
class Clip:
    seconds: float
    pose: Callable[[float], Pose]
    note: str
    grounded: bool = True  # keep the lowest foot on the floor


CLIPS: dict[str, Clip] = {}


def clip(name: str, seconds: float, note: str, grounded: bool = True):
    def register(fn):
        CLIPS[name] = Clip(seconds, fn, note, grounded)
        return fn
    return register


def mirror(turn: dict[str, Angles]) -> dict[str, Angles]:
    other = {"r": "l", "l": "r"}
    return {(b[:-1] + other[b[-1]] if b[-2:] in ("_r", "_l") else b): (x, -y, -z) for b, (x, y, z) in turn.items()}


def wave(t: float, phase: float = 0.0, cycles: int = 1) -> float:
    return math.sin(TAU * (cycles * t + phase))


def bump(t: float, start: float, end: float, soft: float = .12) -> float:
    """0 outside start..end, 1 inside, with smooth edges."""
    up = min(max((t - start) / soft, 0), 1)
    down = min(max((end - t) / soft, 0), 1)
    k = min(up, down)
    return k * k * (3 - 2 * k)


def add(*turns: dict[str, Angles]) -> dict[str, Angles]:
    out: dict[str, Angles] = {}
    for turn in turns:
        for bone, a in turn.items():
            out[bone] = tuple(x + y for x, y in zip(out.get(bone, (0, 0, 0)), a))
    return out


def mix(a: dict[str, Angles], b: dict[str, Angles], t: float) -> dict[str, Angles]:
    return {k: tuple(x + (y - x) * t for x, y in zip(a.get(k, (0, 0, 0)), b.get(k, (0, 0, 0)))) for k in {*a, *b}}


ARM = {"shoulder_r": (0, 6, 0), "upper_arm_r": (0, 60, 0), "lower_arm_r": (0, 6, -14), "hand_r": (0, 4, 0)}
RELAXED = {**ARM, **mirror(ARM)}


def breathe(t: float, amount: float = 1.0) -> dict[str, Angles]:
    b = wave(t) * amount
    return {"spine": (-.8 * b, 0, 0), "chest": (-1.2 * b, 0, 0), "head": (1.4 * b, 0, 0),
            "upper_arm_r": (0, -1.6 * b, 0), "upper_arm_l": (0, 1.6 * b, 0)}


@clip("idle", 4, "Standing, breathing, small weight shift")
def idle(t):
    sway = wave(t, .1)
    return Pose(add(RELAXED, breathe(t), {"hips": (0, 1.2 * sway, 0), "spine": (0, -1.6 * sway, 0),
                                         "upper_leg_r": (0, -1.2 * sway, 0), "upper_leg_l": (0, -1.2 * sway, 0),
                                         "head": (0, 1.5 * sway, 4 * wave(t, .35))}), shift=.012 * sway)


def _stride(t: float, swing: float, knee: float, stand: float) -> dict[str, Angles]:
    """Right leg of a gait. Phase 0: right foot in front, touching down."""
    hip = -swing * math.cos(TAU * t)
    # The knee bends while the leg travels forward (second half of the cycle).
    lift = max(0.0, math.sin(TAU * (t - .42))) ** 1.3 if .42 < t < .92 else 0.0
    bend = stand + knee * lift
    foot = -(hip + bend) * .55 + (14 * max(0, math.sin(TAU * (t - .32))) if .32 < t < .82 else 0)
    return {"upper_leg_r": (hip, 0, 0), "lower_leg_r": (bend, 0, 0), "foot_r": (foot, 0, 0)}


def _gait(t, swing, knee, stand, arm, elbow, lean, twist):
    c = math.cos(TAU * t)
    legs = {**_stride(t, swing, knee, stand), **mirror(_stride((t + .5) % 1, swing, knee, stand))}
    # Arms swing against the legs.
    right = {"shoulder_r": (0, 6, 0), "upper_arm_r": (arm * c, 62, 0), "lower_arm_r": (0, 0, -elbow - 8 * max(0, -c))}
    left = mirror({"shoulder_r": (0, 6, 0), "upper_arm_r": (-arm * c, 62, 0), "lower_arm_r": (0, 0, -elbow - 8 * max(0, c))})
    trunk = {"hips": (lean * .3, 0, twist * c), "upper_leg_r": (0, 0, -twist * c), "upper_leg_l": (0, 0, -twist * c),
             "spine": (lean * .4, 0, -twist * c), "chest": (lean * .3, 0, -twist * c), "head": (-lean * .8, 0, twist * c)}
    return add(legs, right, left, trunk)


@clip("walk", 1.0, "Walk in place, two steps")
def walk(t):
    return Pose(_gait(t, 24, 48, 5, 22, 16, 4, 5), shift=.02 * wave(t))


@clip("run", .75, "Run in place, two steps", grounded=False)
def run(t):
    return Pose(_gait(t, 36, 72, 14, 38, 78, 12, 8), lift=.05 * max(0, wave(t, -.12, 2)))


@clip("wave", 2.4, "Greets with the raised right arm")
def greet(t):
    k = bump(t, .04, .96, .18)
    up = {"shoulder_r": (0, -12, 0), "upper_arm_r": (0, -28, -16), "lower_arm_r": (0, -46 + 17 * wave(t, 0, 4), 0),
          "hand_r": (-80, 12 * wave(t, -.1, 4), 0)}
    right = mix(ARM, up, k)
    return Pose(add({**right, **mirror(ARM)}, breathe(t), {"head": (0, 5 * k, -5 * k), "spine": (0, -3 * k, 0)}))


@clip("talk", 4, "Explains with both hands; combine with speech")
def talk(t):
    beat, slow = wave(t, 0, 3), wave(t, .2)
    open_r = {"shoulder_r": (0, 4, 0), "upper_arm_r": (-26 - 5 * beat, 52, 0), "lower_arm_r": (0, -8 * beat, -72 - 10 * slow),
              "hand_r": (-65, -10 + 10 * beat, 0)}
    b2 = wave(t, .3, 3)
    open_l = mirror({"shoulder_r": (0, 4, 0), "upper_arm_r": (-20 - 5 * b2, 54, 0), "lower_arm_r": (0, -8 * b2, -64 + 12 * slow),
                     "hand_r": (-65, -10 + 10 * b2, 0)})
    return Pose(add(open_r, open_l, breathe(t, .6), {"head": (2.5 * wave(t, 0, 3), 3 * slow, 6 * slow),
                                                    "chest": (0, 0, 4 * slow)}))


@clip("point", 2.4, "Points at something beside the character (its left, viewer's right)")
def point(t):
    k = bump(t, .05, .95, .16)
    aim = {"shoulder_r": (0, -2, 0), "upper_arm_r": (0, -8 + 2 * wave(t, 0, 2), -14), "lower_arm_r": (0, -4, -4),
           "hand_r": (-80, 0, 0)}
    return Pose(add({**mix(ARM, aim, k), **mirror(ARM)}, breathe(t), {"head": (0, 0, 24 * k), "chest": (0, 3 * k, 7 * k)}))


@clip("cheer", 1.2, "Jumps with both arms up", grounded=False)
def cheer(t):
    air = max(0, math.sin(TAU * (t - .25))) if .25 < t < .75 else 0
    crouch = max(0, math.cos(TAU * t))
    arm = {"shoulder_r": (0, -14, 0), "upper_arm_r": (0, -48 + 34 * crouch, 0), "lower_arm_r": (0, -12, -10 - 30 * crouch), "hand_r": (-80, 0, 0)}
    leg = {"upper_leg_r": (-34 * crouch - 8 * air, 0, 0), "lower_leg_r": (62 * crouch + 26 * air, 0, 0),
           "foot_r": (-28 * crouch + 22 * air, 0, 0)}
    return Pose(add(arm, mirror(arm), leg, mirror(leg), {"spine": (10 * crouch - 4 * air, 0, 0), "head": (-10 * crouch - 6 * air, 0, 0)}),
                lift=.30 * air)


@clip("think", 4, "Hand near the chin, head tilted")
def think(t):
    right = {"shoulder_r": (0, 4, 0), "upper_arm_r": (-36, 60, 0), "lower_arm_r": (0, 0, -126 + 2 * wave(t, 0, 2)),
             "hand_r": (-60, 0, -8)}
    # The other arm rests: crossing it below only works with thin sleeves.
    return Pose(add(right, mirror(ARM), breathe(t), {"head": (3, 7 + 2 * wave(t), -9 + 4 * wave(t, .3)), "chest": (0, 2, 0)}))


@clip("no", 1.6, "Shakes the head")
def no(t):
    k = bump(t, 0, 1, .2)
    return Pose(add(RELAXED, breathe(t), {"head": (3 * k, 0, 22 * k * wave(t, 0, 3)), "neck": (0, 0, 7 * k * wave(t, -.05, 3))}))


@clip("nod", 1.6, "Nods")
def nod(t):
    k = bump(t, 0, 1, .2)
    return Pose(add(RELAXED, breathe(t), {"head": (13 * k * (1 - math.cos(TAU * 3 * t)) / 2, 0, 0)}))


@clip("bow", 2.8, "Bows")
def bow(t):
    k = bump(t, .08, .9, .28)
    arms = {"upper_arm_r": (-26 * k, 8 * k, 0)}
    return Pose(add(RELAXED, breathe(t, .4), arms, mirror(arms),
                    {"hips": (16 * k, 0, 0), "upper_leg_r": (-16 * k, 0, 0), "upper_leg_l": (-16 * k, 0, 0),
                     "spine": (14 * k, 0, 0), "chest": (10 * k, 0, 0), "head": (10 * k, 0, 0)}))


SEATED_LEG = {"upper_leg_r": (-84, -7, 0), "lower_leg_r": (84, 0, 0), "foot_r": (0, 5, 0)}
HAND_ON_LAP = {"shoulder_r": (0, 6, 0), "upper_arm_r": (-26, 66, 0), "lower_arm_r": (0, 18, -52), "hand_r": (0, 0, -14)}


@clip("sit", 4, "Seated, hands on the legs; feet stay on the floor, so place the seat under the hips")
def sit(t):
    return Pose(add(SEATED_LEG, mirror(SEATED_LEG), HAND_ON_LAP, mirror(HAND_ON_LAP), breathe(t, .7),
                    {"spine": (2, 0, 0), "head": (0, 2 * wave(t, .1), 5 * wave(t, .3))}))


def _both(turn: dict[str, Angles], **core: Angles) -> Clip:
    return Clip(1, lambda t: Pose({**turn, **mirror(turn), **core}), "test pose")


# Extreme poses for the review. They are not delivered: they show whether joints and garments hold.
TEST_POSES = {
    "arms_up": _both({"shoulder_r": (0, -14, 0), "upper_arm_r": (0, -62, 0)}),
    "arms_forward": _both({"upper_arm_r": (0, 0, -78)}),
    "elbows": _both({"upper_arm_r": (0, 30, 0), "lower_arm_r": (0, 0, -120)}),
    "squat": _both({"upper_leg_r": (-95, -12, 0), "lower_leg_r": (120, 0, 0), "foot_r": (-25, 0, 0), "upper_arm_r": (0, 0, -60)},
                   spine=(16, 0, 0), head=(-14, 0, 0)),
    "kick": Clip(1, lambda t: Pose({"upper_leg_r": (-80, 0, 0), "upper_leg_l": (14, 0, 0), "upper_arm_r": (20, 50, 0),
                                    "upper_arm_l": (-20, -50, 0)}), "test pose"),
    "twist": _both({"upper_arm_r": (0, 45, 0)}, spine=(0, 0, 22), chest=(0, 8, 22), head=(0, 0, 32)),
}


def lean_of(pose: Pose, bones) -> tuple[float, float]:
    return tuple(sum(pose.turn.get(b, (0, 0, 0))[i] for b in bones) for i in (0, 1))


def sway_angles(turn_at: Callable[[float], Pose], t: float, seconds: float, amount: float, holders,
                root: bool = True, firm: bool = False) -> Angles:
    """Follow-through for hair and cloth: it lags behind the bones that hold it, and its root bone hangs with gravity."""
    late = .16 / seconds
    now, before = turn_at(t % 1), turn_at((t - late) % 1)
    (x, y), (x0, y0) = lean_of(now, holders), lean_of(before, holders)
    breeze = 2.0 * math.sin(TAU * t)
    clamp = lambda v: max(-14.0, min(14.0, v))
    lag = clamp((x0 - x + (before.lift - now.lift) * 60) + breeze), clamp((y0 - y + (before.shift - now.shift) * 90) + breeze * .5)
    hang = (-.6 * x, -.6 * y) if root and not firm else (0, 0)
    return lag[0] * amount + hang[0], lag[1] * amount + hang[1], 0.0


def clips_for(character) -> dict[str, Clip]:
    """The shared clips plus the character's own (a CLIPS dictionary in its module). Long legs take slower steps."""
    b = character.SKELETON.bones
    share = b["upper_leg_r"].head[2] / b["head"].tail[2]
    pace = max(1, share / .5) ** 2
    shared = {n: Clip(round(c.seconds * pace, 2), c.pose, c.note, c.grounded) if n in ("walk", "run") else c for n, c in CLIPS.items()}
    return {**shared, **getattr(character, "CLIPS", {})}
