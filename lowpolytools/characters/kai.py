"""Original character designed from words, not from a picture: a big-headed kid with spiky hair, hoodie and sneakers.

The shortest full example to copy for a new character: it is written in metres and uses only kit pieces.
"""
from __future__ import annotations

from .. import kit
from ..expressions import FaceDrawing
from ..geometry import Part, ring_x, ring_z
from ..painting import Atlas
from ..profile import leg_depths
from ..rig import Skeleton

NAME = "kai"
TRIANGLE_LIMIT = 3000
HEIGHT = 1.50
REFERENCE_VIEWS = []

C = dict(
    skin=(248, 218, 196), skin_mid=(234, 184, 162), hair=(88, 104, 140), hair_dark=(58, 66, 98),
    hoodie=(142, 178, 156), hoodie_dark=(106, 142, 126), hoodie_line=(84, 116, 104), cord=(240, 236, 224),
    shorts=(88, 86, 106), shorts_dark=(66, 64, 84), sock=(240, 236, 224), sock_dark=(206, 198, 190),
    shoe=(208, 128, 112), shoe_dark=(170, 96, 88), sole=(240, 236, 224),
)
C = {k: v + (255,) for k, v in C.items()}


def h(cx, cy, depth):
    """Face sketch, 200 px from crown to chin, centred on x = 100."""
    return (cx - 100) / 400, -depth, 1.42 - cy / 400


def unh(p):
    return p[0] * 400 + 100, (1.42 - p[2]) * 400


FACE = kit.Face([*kit.jaw((138, 93, 100, .215, .19), (202, 9, 100, .190, -.09), sharp=.8),
                 (95, 97, 100, .215, .21), (50, 91, 100, .200, .21), (18, 66, 100, .140, .17), (2, 34, 100, .060, .09)],
                h, unh, sides=12, features=(92, 122, 171, 193))
DRAWING = FaceDrawing.anime(centre=(100, 126), spacing=80, width=42, height=50, mouth=(100, 172), iris=(112, 156, 134, 255),
                            pupil_colour=(44, 62, 62, 255), ink=(46, 42, 58, 255))

SKELETON = Skeleton.humanoid(
    hips=(0, 0, .46), spine=(0, 0, .56), chest=(0, 0, .68), neck=(0, 0, .86), head=(0, 0, .93), top=(0, 0, 1.42),
    shoulder=(.125, 0, .80), elbow=(.28, .005, .80), wrist=(.43, 0, .80), hand=(.58, 0, .80),
    hip=(.085, 0, .44), knee=(.085, -.005, .27), ankle=(.085, .03, .12), toe=(.085, -.16, .02), head_radius=.29)
SKELETON.add("tuft", "head", (0, .02, 1.42), (.03, .10, 1.56), "stiff_hair")
SKELETON.stand(curve={"ankle": 0, "calf": .006})   # its ankles already stand back
PROFILE_HIDDEN = {"back": "the hoodie is loose and falls straight"}


def build():
    body = Atlas((512, 512), C["skin"])
    p = {name: body.swatch(colour) for name, colour in C.items()}
    shaded = lambda light, dark: lambda pts, n: (p[dark] if n[2] < -.3 else p[light])(pts, n)

    face = body.region((180, 20, 340, 180), (0, 0, 200, 200), C["skin"])
    face.poly([(0, 0), (200, 0), (200, 78), (168, 92), (150, 76), (120, 94), (96, 78), (70, 94), (44, 78), (24, 92), (0, 78)],
              C["skin_mid"])                                                  # shadow of the fringe
    front = body.region((180, 200, 500, 496), (-.2, .96, .2, .40), C["hoodie"])
    front.poly([(-.2, .47), (.2, .47), (.2, .40), (-.2, .40)], C["hoodie_dark"])                        # hem
    front.poly([(-.2, .66), (-.13, .62), (-.12, .47), (-.2, .47)], C["hoodie_dark"])                    # side shadow
    front.poly([(-.075, .62), (.075, .62), (.115, .50), (-.115, .50)], C["hoodie_dark"])                # pocket
    front.line([(-.075, .62), (-.115, .50), (.115, .50), (.075, .62), (-.075, .62)], C["hoodie_line"], .005)
    front.poly([(-.12, .90), (0, .80), (.12, .90)], C["hoodie_dark"])                                   # under the chin
    for s in (-1, 1):
        front.line([(s * .035, .86), (s * .042, .72)], C["cord"], .010)
    faces, home = DRAWING.atlases()

    head = FACE.mesh(face.project(unh, p["skin"]), p["skin_mid"], p["hair_dark"])
    kit.nose(head, FACE, 100, 152, 17, p["skin"], p["skin_mid"], bridge=1.7)
    ear = kit.ear(Part("EAR_R", skin="head"), (.236, -.020, 1.078), .140, p["skin"], p["skin_mid"])
    parts = [head, FACE.plane("EYES", home["eyes"], .008), FACE.plane("MOUTH", home["mouth"], .007),
             *kit.pair(ear)]

    cap = kit.skull_cap(Part("HAIR_CAP", skin="head"), [
        (-.165, 1.375, .200, 1.270), (-.090, 1.440, .250, 1.215), (.020, 1.470, .272, 1.150), (.120, 1.440, .262, 1.060),
        (.205, 1.350, .200, 1.010), (.245, 1.220, .120, 1.010)], p["hair"], p["hair"])
    locks = Part("HAIR_SPIKES", skin="head")
    lock = lambda a, b, w, d: kit.spike(locks, a, b, w, d, p["hair"], p["hair_dark"])
    for x, tip, low, w in ((-.170, -.215, 1.180, .055), (-.095, -.120, 1.200, .062), (-.015, -.035, 1.185, .062),
                           (.070, .085, 1.205, .062), (.155, .200, 1.160, .058)):                       # fringe
        lock((x, -.150, 1.385), (tip, -.245 + abs(tip) * .30, low), w, .040)
    for s in (-1, 1):
        lock((s * .235, -.06, 1.30), (s * .262, -.09, 1.05), .050, .040)                                # sideburns
        lock((s * .200, .02, 1.40), (s * .375, .07, 1.44), .085, .070)
        lock((s * .215, .10, 1.28), (s * .370, .18, 1.24), .085, .070)
        lock((s * .160, .17, 1.16), (s * .255, .30, 1.04), .080, .065)
        lock((s * .105, .02, 1.44), (s * .190, .10, 1.60), .080, .070)
    lock((0, .19, 1.32), (0, .37, 1.30), .100, .085)
    for s in (-1, 1):
        lock((s * .085, .205, 1.250), (s * .150, .330, 1.130), .080, .065)
    for x, tip, low in ((0, 0, .965), (-.095, -.120, .985), (.095, .120, .985)):                        # nape
        lock((x, .200, 1.13), (tip, .275, low), .070, .050)
    tuft = kit.spike(Part("HAIR_TUFT", skin="tuft"), (0, -.02, 1.43), (.03, .12, 1.63), .085, .075, p["hair"], p["hair_dark"])

    torso = kit.limb(Part("HOODIE", skin="hips>spine>chest"), [
        (.41, 0, .172, .122, .132, 0), (.47, 0, .182, .136, .150, 0), (.62, 0, .164, .134, .124, 0),
        (.76, 0, .150, .112, .118, 0), (.85, 0, .118, .088, .092, 0), (.93, 0, .070, .065, .065, 0)],
        front.project(lambda q: (q[0], q[2]), lambda pts, n: p["hoodie_dark" if max(q[2] for q in pts) < .475 else "hoodie"](pts, n)), start=p["shorts_dark"], end=p["skin_mid"], n=10)
    neck = kit.limb(Part("NECK", skin="neck"), [(.86, 0, .052, .050, .050, .01), (1.02, 0, .052, .050, .050, .02)],
                    p["skin_mid"], n=6)
    hood = Part("HOOD", skin="chest").loft(
        [ring_z(.845, .130, .098, .120, 10, 0, .01), ring_z(.905, .172, .118, .190, 10, 0, .02),
         ring_z(.950, .150, .098, .175, 10, 0, .03), ring_z(.935, .105, .078, .110, 10, 0, .02)], shaded("hoodie", "hoodie_dark"), cap_end=p["hoodie_line"])
    sleeve = Part("SLEEVE_R", skin="chest>upper_arm_r>lower_arm_r").loft(
        [ring_x(x, rz, ry, .80, 0, 8) for x, rz, ry in ((.095, .058, .062), (.160, .068, .070), (.280, .062, .064),
                                                       (.395, .070, .068), (.405, .052, .052), (.440, .050, .050))],
        lambda pts, n: (p["hoodie_dark"] if n[2] < -.4 or min(q[0] for q in pts) > .39 else p["hoodie"])(pts, n),
        cap_end=p["hoodie_line"])
    hand = kit.mitten(Part("HAND_R", skin="hand_r"), .425, .80, .145, p["skin"], p["skin_mid"])

    leg = kit.limb(Part("LEG_R", skin="upper_leg_r>lower_leg_r>foot_r"), leg_depths([
        (.10, .085, .036), (.165, .085, .041), (.205, .085, .045), (.32, .085, .043)], .12, .27, .44, calf=1.4),
        lambda pts, n: (p["sock"] if max(q[2] for q in pts) < .21 else p["skin_mid"] if n[0] < -.5 else p["skin"])(pts, n))
    shorts = kit.limb(Part("SHORTS_R", skin="hips>upper_leg_r"), [
        (.255, .092, .078, .086, .084, 0), (.36, .088, .078, .090, .088, 0), (.50, .080, .072, .086, .084, 0)],
        lambda pts, n: (p["shorts_dark"] if n[0] < -.5 else p["shorts"])(pts, n), start=p["shorts_dark"], end=p["shorts"])
    shoe = kit.sneaker(Part("SHOE_R", skin="foot_r"), .085, shaded("shoe", "shoe_dark"), p["sole"], .60)

    parts += [cap, locks, tuft, torso, neck, hood]
    for part in (sleeve, hand, leg, shorts, shoe):
        parts += kit.pair(part)
    return SKELETON.bend(parts), {"body": body} | faces
