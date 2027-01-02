"""Dragon girl with red hair, horns and wings. Study of a low-poly model by PolinaDev (made for Bibcher): design credit is theirs.

Traced from two pictures of that model: the orthographic one gives every measure, in its own pixels, and the painted
close-up gives textures and eyes. d is the distance to the middle line (column 490.5) and y the row, floor at 576.
build() scales everything to HEIGHT metres. The whole body shares one 512 x 512 pixel-art texture.
"""
from __future__ import annotations

import math

from .. import kit
from ..expressions import PixelFace
from ..geometry import Part, ring_z
from ..motion import Clip, Pose, mirror
from ..painting import Atlas
from ..profile import leg_depths
from ..rig import SPRINGS, Skeleton, panels

NAME = "ember"
TRIANGLE_LIMIT = 3000   # the original model has 2977
HEIGHT = 1.70
FLOOR = 576
K = HEIGHT / 527        # crown at row 49

# Pictures, in this order: 0 the orthographic view (two models side by side), 1 the painted close-up.
REFERENCE_VIEWS = [("front", (.054, .067, .434, .958), 0, "a_pose"), ("ortho_head", (.58, .035, .752, .33), 0, "a_pose"),
                   ("selfie", (0, 0, 1, 1), 1, "selfie"), ("selfie_face", (.38, .02, .98, .45), 1, "selfie")]
VIEWS = {"front": (0, 0, None, .52, 1.16), "ortho_head": (0, 0, None, .875, .335), "selfie": (3, 36, .75, .785, .54, 16, .045),
         "selfie_face": (3, 36, .75, .955, .21, 16, .05)}
_A = {"shoulder_r": (0, 6, 0), "upper_arm_r": (0, 67, 0), "lower_arm_r": (0, -28, 0)}
_S = {"shoulder_r": (0, 4, 0), "upper_arm_r": (0, 24, -10), "lower_arm_r": (0, 8, -6), "upper_leg_r": (0, -6, 0)}
POSES = {"a_pose": Clip(1, lambda t: Pose({**_A, **mirror(_A)}), "pose of the orthographic picture"),
         "selfie": Clip(1, lambda t: Pose({**_S, **mirror(_S), "lower_leg_l": (60, 0, 0), "head": (-16, 9, 0), "hips": (-9, 0, 0)}), "pose of the close-up")}

C = dict(
    skin=(255, 217, 212), skin_mid=(243, 192, 192), skin_dark=(219, 164, 166), brow=(90, 36, 58),
    hair_deep=(148, 24, 60), hair_dark=(181, 28, 68), hair=(214, 50, 92), hair_tip=(255, 44, 88), hair_light=(252, 74, 118),
    rim=(236, 16, 40), plum=(68, 40, 52), night=(44, 28, 38), cream=(252, 206, 156), orange=(242, 166, 108), pink=(240, 164, 200),
    wing=(104, 40, 62), wing_dark=(80, 28, 46), wing_light=(126, 48, 72), scale=(172, 80, 104), scale_mid=(140, 58, 82),
    cloth=(40, 41, 54), cloth_dark=(32, 31, 44), cloth_light=(57, 56, 69), crimson=(138, 50, 72),
    top=(56, 36, 48), top_dark=(44, 28, 40), top_light=(68, 48, 58), black=(24, 24, 28), black_light=(42, 40, 46),
    denim=(134, 116, 132), denim_light=(146, 131, 144), denim_dark=(118, 95, 118), white=(238, 232, 230), grey=(208, 200, 202),
    gold=(250, 226, 130), gold_mid=(240, 186, 100), gold_dark=(214, 146, 78), badge=(250, 146, 54), blue=(60, 128, 160),
)
VIVID = ("hair_deep", "hair_dark", "hair", "hair_tip", "hair_light", "rim", "badge", "gold_dark")
C = {k: v + (255,) for k, v in C.items()}


def h(x, y, depth=0.0):
    return (x, -depth, FLOOR - y)


def unh(p):
    return p[0], FLOOR - p[2]


row = lambda z: FLOOR - z

# ----- face --------------------------------------------------------------------------------------------------------
# Drawn dot by dot on the grid of the face texture: one dot is 2/3 of a reference pixel.
c = lambda *rgb: rgb + (255,)
FACE_BOX, DOT = (-25, 50, 25, 134), 2 / 3
DRAWING = PixelFace(
    corner=FACE_BOX[:2], texel=DOT, eye_box=(-27, 80.67, 27, 114), mouth_box=(-9, 111.33, 9, 129.33),
    colours={"k": c(72, 40, 54), "R": c(128, 28, 52), "r": c(186, 42, 60), "o": c(226, 104, 42), "y": c(250, 190, 40), "W": c(250, 248, 252),
             "d": c(168, 134, 138), "s": c(122, 88, 100), "p": c(226, 176, 176),
             "l": c(190, 118, 128), "m": c(112, 40, 58), "t": c(214, 92, 108), "w": c(250, 246, 248)},
    white=c(232, 228, 238), eye_at=(7, 20),
    under=(15, """
        ......pppppppp...............
        .....pp........dddddd........
        ....pp........dddddddsssss...
        ...pp.................sssss..
        ...pp........................
        ...p.........................
        ............................."""),
    iris="""
        .RRRRWWRRRR.
        RRRRRWWRRRRR
        RrrrrWWrrrrR
        rrrrrWWrrrrr
        orrrrWWrrrro
        orrrrWWrrrro
        oorrrWWrrroo
        oorrrWWrrroo
        ooorrWWrrooo
        .oooyyyyooo.
        ..ooyyyyoo..
        ...oooooo...""",
    irises={"neutral": """
        .RRRWWRRR.
        RRRRWWRRRR
        RrrrWWrrrR
        rrrrWWrrrr
        rrrrWWrrrr
        orrrWWrrro
        orrrWWrrro
        oorrWWrroo
        ooorWWrooo
        .ooyyyyoo.
        ..oyyyyo..
        ...oooo...""", "surprised": """
        ..RRRWWRRR..
        .RRRRWWRRRR.
        .rrrrWWrrrr.
        .rrrrWWrrrr.
        .orrrWWrrro.
        .oorrWWrroo.
        .ooorWWrooo.
        ..ooyyyyoo..
        ...oyyyyo..."""},
    iris_at={"": (6, 5), "neutral": (7, 5), "surprised": (7, 5), "sad": (6, 4)},
    eyes={
        "neutral": """
        .............................
        .............................
        .............................
        ...............kkkkkkkkkkk...
        ...........kkkkkkkkkkkkkkkk..
        ........kkkkkkkkkkkkkkkkkkk..
        .....kkkkkkkkkkkkkkkkkkkkkk..
        ...kkkkkkkkkk#######kkkkkk...
        ..kkkkkkk############kkkkk...
        .kkkk################kkkk....
        .kk.################kkkss....
        .k..################kkss.....
        ....################ks.......
        .....##############ks........
        .....#############ss.........
        ......############s..........
        .......##########............
        ........ddddddddd............
        .........dddddddd............""",
        "surprised": """
        .......kkkkkkkkkkkkkkkkk.....
        .....kkkkkkkkkkkkkkkkkkkkk...
        ....kkkk############kkkkkkk..
        ...kkk################kkkkkk.
        ..kkk##################kkkk..
        ..kk###################kkk...
        .kkk###################kkk...
        .kk####################kkk...
        .kk####################kkk...
        .kk####################kkk...
        .kk####################kkk...
        kkk###################kkk....
        kk####################kkk....
        k..##################kkk.....
        ....################kkk......
        ......ssssssssssssssss.......
        .......dddddddddddd..........""",
        "smug": """
        .............................
        .............................
        .............................
        .............................
        .......kkkkkkkkkkkkkkkkkkkkk.
        .....kkkkkkkkkkkkkkkkkkkkkkkk
        ....kkkkkkkkkkkkkkkkkkkkkkkkk
        ...kkkkkkkkkkkkkkkkkkkkkkkkk.
        ...kkkk#########kkkkkkkkkkkk.
        ..kkk################kkkkkk..
        ..kkk###############kkkkkss..
        .kkk################kkkksss..
        .kk################kkkkss....
        kkk###############kkkks......
        kk################kkks.......
        k.###############kkks........
        ....############kkk..........
        .....sssssssssssss...........
        ......dddddddddd.............""",
        "sad": """
        .............................
        ......kkkkkkkk...............
        .....kkkkkkkkkkkkk...........
        ....kkkkkkkkkkkkkkkkk........
        ....kkkk#####kkkkkkkkkk......
        ...kkkk#########kkkkkkkkk....
        ...kkk############kkkkkkkk...
        ...kkk##############kkkkkkk..
        ...kkk###############kkkkkkk.
        ..kkk################kkkkkkkk
        ..kkk###############kkkkk.kkk
        .kkk################kkkksss..
        .kk################kkkkss....
        kkk###############kkkks......
        kk################kkks.......
        k.###############kkks........
        ....############kkk..........
        .....sssssssssssss...........
        ......dddddddddd.............""",
        "angry": """
        .............................
        ..................kkkkkkkkkk.
        .............kkkkkkkkkkkkkkkk
        .........kkkkkkkkkkkkkkkkkkkk
        ......kkkkkkkkkkkkkkkkkkkkkkk
        ....kkkkkkkkkkkkk####kkkkkkk.
        ...kkkkkkkkkk#########kkkkkk.
        ..kkkkkkkkk###########kkkkk..
        ..kkkkkkk#############kkkkk..
        .kkkkkk##############kkkkk...
        .kkkkk##############kkkkkss..
        .kkk################kkkksss..
        .kk################kkkkss....
        kkk###############kkkks......
        kk################kkks.......
        k.###############kkks........
        ....############kkk..........
        .....sssssssssssss...........
        ......dddddddddd.............""",
        "blink": """
        .............................
        .............................
        .............................
        .............................
        .............................
        .............................
        .............................
        .............................
        .............................
        .k........................kk.
        .kk.....................kkkkk
        ..kkk.................kkkkk..
        ...kkkkk...........kkkkkkkk..
        .....kkkkkkkkkkkkkkkkkkk..kk.
        .......kkkkkkkkkkkkkkk.......
        ..........kk...kk...kk.......
        .............................""",
        "happy": """
        .............................
        .............................
        .............................
        .............................
        .............................
        ........kkkkkkkkkkkk.........
        ......kkkkkkkkkkkkkkkk.......
        ....kkkkkk........kkkkkk.....
        ...kkkk..............kkkkkkkk
        ..kkk..................kkkkk.
        ..kk....................kkk..
        .kk.....................kk...
        .............................
        .............................
        .............................
        .............................
        ............................."""},
    brows={
        "neutral": (7, """
        ..............kkkkkkkkkkkkkk.
        .........kkkkkkkkkkkkkkkkkkk.
        .....kkkkkkkkkkkkkkkkkkkkkkk.
        ..kkkkkkkkkkkkkkkkkk.........
        kkkkkkkkkkkkkk...............
        kkkkkkkk....................."""),
        "smug": (9, """
        .................kkkkkkkk....
        ...........kkkkkkkkkkkkkkkk..
        .....kkkkkkkkkkkkk......kkkk.
        ..kkkkkkkkkkkk.............k.
        kkkkkkkkkk...................
        kkkkkk......................."""),
        "surprised": (2, """
        .........kkkkkkkkkkk.........
        .....kkkkkkkkkkkkkkkkkkk.....
        ..kkkkkkkkk.......kkkkkkkk...
        kkkkkkk...............kkkkk..
        kkkk.....................kk.."""),
        "sad": (6, """
        ..kkkkkk.....................
        kkkkkkkkkkk..................
        kkkk...kkkkkkkk..............
        ...........kkkkkkkk..........
        ...............kkkkkkkk......
        ...................kkkkkkk...
        .......................kkkk.."""),
        "angry": (8, """
        .....................kkkkkk..
        ................kkkkkkkkkkk..
        ............kkkkkkkkkkk......
        ........kkkkkkkkkkk..........
        ....kkkkkkkkkkk..............
        .kkkkkkkkkkk.................
        kkkkkkkkk....................
        kkkkk........................"""),
        "blink": (11, """
        ........kkkkkkkkkkkkkk.......
        ..kkkkkkkkkkkkkkkkkkkkkkk....
        kkkkkkkkkkkk.........kkkkkk..
        kkkkkkkk.................kk.."""),
        "happy": (5, """
        .........kkkkkkkkkkkk........
        ....kkkkkkkkkkkkkkkkkkkk.....
        ..kkkkkkkkk........kkkkkkk...
        kkkkkkk................kkkk..""")},
    mouths={
        "closed": """
        l...........l
        ll.........ll
        .lllllllllll.
        ...lllllll...""",
        "smirk": """
        ..............ll.
        .............ll..
        ...........lll...
        .llllllllllll....
        ..llllllll.......""",
        "smile": """
        ll.............ll
        .ll...........ll.
        ..lll.......lll..
        ....lllllllll....""",
        "frown": """
        ....lllllll....
        ..lllllllllll..
        .lll.......lll.
        ll...........ll""",
        "pout": """
        ..lllll..
        .lllllll.
        ll.....ll
        l.......l""",
        "aa": """
        ...mmmmmmm...
        ..mmmmmmmmm..
        .mmmmmmmmmmm.
        mmmmmmmmmmmmm
        mmmmmmmmmmmmm
        mmmmmmmmmmmmm
        mmmmtttttmmmm
        .mmtttttttmm.
        ..mtttttttm..
        ...mmmmmmm...""",
        "oh": """
        ...mmm...
        .mmmmmmm.
        .mmmmmmm.
        mmmmmmmmm
        mmmmmmmmm
        mmmmmmmmm
        mmmtttmmm
        .mtttttm.
        ..mmmmm..""",
        "ou": """
        .mmm.
        mmmmm
        mmmmm
        mmmmm
        .mmm.""",
        "ih": """
        .mmmmmmmmmmm.
        mwwwwwwwwwwwm
        mwwwwwwwwwwwm
        .mmmmmmmmmmm.
        ..mmmmmmmmm..""",
        "ee": """
        mm...............mm
        mmmmmmmmmmmmmmmmmmm
        .mwwwwwwwwwwwwwwwm.
        ..mwwwwwwwwwwwwwm..
        ...mmmmmmmmmmmmm...""",
        "grin": """
        mm.................mm
        mmmmmmmmmmmmmmmmmmmmm
        .mwwwwwwwwwwwwwwwwwm.
        .mwwwwwwwwwwwwwwwwwm.
        ..mmmmmmmmmmmmmmmmm..
        ..mmmmmmmmmmmmmmmmm..
        ...mmmmmtttttmmmmm...
        ....mmtttttttttmm....
        .....mmtttttttmm.....
        .......mmmmmmm.......""",
        "shout": """
        ..mmmmmmmmmmmmm..
        .mwwwwwwwwwwwwwm.
        .mwwwwwwwwwwwwwm.
        .mmmmmmmmmmmmmmm.
        mmmmmmmmmmmmmmmmm
        mmmmmmmmmmmmmmmmm
        mmmmmmmmmmmmmmmmm
        mmmmmtttttttmmmmm
        mmmtttttttttttmmm
        mmmtttttttttttmmm
        .mmmmmmmmmmmmmmm."""})


# ----- painting ----------------------------------------------------------------------------------------------------
def build_textures():
    body = Atlas((512, 512), C["skin"])
    p = {name: body.swatch(colour) for name, colour in C.items()}

    # Hair, wrapped round the head: dark crown, light band, vivid ends.
    r = body.region((0, 0, 270, 144), (-200, 46, 200, 166), C["hair_deep"])
    wave = lambda base, size, turns, off=0: [(a, base + size * math.sin(math.radians(a * turns + off))) for a in range(-200, 201, 10)]
    r.below(wave(56, 2, 3), C["hair_dark"], 2.5, 5, 1)
    r.below(wave(69, 3, 4), C["hair"], 3, 6, 2)
    r.below(wave(74, 3, 4, 40)[12:29], C["hair_light"], 3, 7, 3)
    r.below(wave(81, 3, 4, 40), C["hair"], 3.5, 6, 4)
    r.below(wave(93, 4, 5, 90), C["hair_dark"], 4, 5, 5)
    r.below(wave(101, 5, 6), (221, 38, 80, 255), 5, 4, 6)
    r.below(wave(112, 5, 6), C["hair_tip"], 6, 4, 7)
    for i in range(16):
        a = -190 + i * 25
        r.patch(a, 62 + i % 3 * 3, 5, 5, C["hair_deep" if i % 2 else "hair_dark"], i)
    p["hair_wrap"] = r.around(row)

    # Centre lock and long strands, painted from the front.
    r = body.region((352, 0, 402, 80), (-16, 48, 16, 108), C["hair_dark"])
    line = lambda y, slope=0: [(-16, y - slope), (0, y + 2), (16, y + slope)]
    r.below(line(68), C["hair"], 2, 5, 11)
    r.below(line(74, 2), C["hair_light"], 2, 5, 12)
    r.below(line(80, 2), C["hair"], 2, 5, 13)
    r.below(line(85), (221, 38, 80, 255), 3, 5, 14)
    r.below(line(93), C["hair_tip"], 4, 4, 15)
    p["bang"] = r.project(unh)
    r = body.region((406, 0, 446, 80), (8, 108, 32, 166), C["hair_dark"])
    r.below([(8, 124), (32, 121)], (221, 38, 80, 255), 3, 4, 16)
    r.below([(8, 141), (32, 144)], C["hair_tip"], 4, 4, 17)
    p["strand"] = r.project(lambda q: (abs(q[0]), row(q[2])))

    # Face, from the front: shade of the hair, nose, chin and the scales on the cheeks.
    r = body.region((272, 0, 347, 126), FACE_BOX, C["skin"])
    r.below([(-25, 50), (25, 50)], C["skin_mid"], 0, until=84)
    r.below([(-25, 83), (-13, 80), (0, 108), (13, 80), (25, 83)], C["skin"], .8, 3, 21)
    r.rect(-.8, 107.5, .8, 111, C["skin_mid"])
    r.rect(-2, 110, 0, 114, (249, 204, 201, 255))
    r.rect(0, 110, 1.6, 114.6, C["skin_dark"])
    r.rect(-1.2, 124, 1, 125.4, C["skin_mid"])
    for s in (-1, 1):
        for i, wide in enumerate((1.5, 3.5, 2, 4, 5, 3)):
            r.rect(s * (18.6 - i * .55), 111.5 + i * 1.5, s * (18.6 - i * .55 - wide), 113 + i * 1.5, C["brow"])
            if i in (0, 3):      # the side of the jaw stretches these to the ear: two claw marks, not a dark patch
                r.rect(s * 25, 111.5 + i * 1.5, s * (18.6 - i * .55), 113 + i * 1.5, C["brow"])
    p["face"] = r.project(unh, p["skin"])

    # Trunk, wrapped: top, lace, belly and spine.
    r = body.region((0, 146, 200, 256), (-200, 138, 200, 248), C["top"])
    for a, y, rx, ry, tone, seed in ((-42, 174, 20, 7, "top_light", 1), (44, 180, 20, 7, "top_light", 2), (150, 172, 26, 6, "top_light", 4),
                                     (-110, 184, 22, 5, "top_dark", 5), (110, 180, 18, 6, "top_dark", 6)):
        r.patch(a, y, rx, ry, C[tone], seed)
    r.below([(-200, 190), (200, 190)], C["top_dark"], 1.5, 8, 7)
    r.rect(-200, 197, 200, 205, C["skin"])
    for i in range(100):       # lace: a zigzag of squares between dark hems
        a, k = -200 + i * 4, (0, 1, 2, 3, 2, 1)[i % 6]
        r.rect(a, 196 + k * 2, a + 4, 198 + k * 2, C["black"])
        if i % 6 in (3, 0):
            r.rect(a, 200, a + 4, 202, C["black"])
        if i % 4 == 0:
            r.rect(a, 197, a + 8, 198, C["black"])
    r.rect(-200, 204, 200, 206, C["black"])
    r.rect(-200, 206, 200, 248, C["skin"])
    r.rect(-200, 206, 200, 207, C["skin_mid"])
    for s in (-1, 1):
        r.patch(s * 52, 219, 8, 9, C["skin_mid"], 8)
        r.patch(s * 130, 222, 14, 12, C["skin_mid"], 9)
    r.rect(-2, 211, 2, 223, C["skin_mid"])
    r.patch(0, 226, 6, 4, C["skin_mid"], 10)
    r.rect(-1, 225, 2, 229, C["skin_dark"])
    r.rect(178, 206, 182, 236, C["skin_mid"])
    r.rect(-182, 206, -178, 236, C["skin_mid"])
    for i, w in enumerate((21, 21, 19, 16, 16, 12, 9, 7, 4)):       # keyhole
        r.rect(-w, 160 + i * 2, w, 162 + i * 2, C["skin"])
    r.rect(-21, 160, 21, 163.4, C["skin_mid"])
    r.rect(-2, 163, 2, 174, C["skin_mid"])
    p["trunk"] = r.around(row)

    # Shrug: short black jacket with crimson hem and front seam.
    r = body.region((300, 408, 500, 440), (-200, 134, 200, 166), C["cloth"])
    for a, y, rx, ry, seed in ((-30, 154, 14, 4, 1), (24, 152, 9, 5, 2), (-75, 148, 14, 4, 3), (80, 150, 16, 5, 4), (150, 150, 22, 5, 5), (-140, 152, 22, 5, 6)):
        r.patch(a, y, rx, ry, C["cloth_light"], seed)
    r.rect(-2.2, 138, 2.2, 166, C["crimson"])
    r.below([(-200, 162), (200, 162)], C["crimson"], .6, 9, 8)
    p["shrug"] = r.around(row)

    # Shorts and cuffs, wrapped.
    r = body.region((204, 146, 404, 218), (-200, 228, 200, 300), C["denim"])
    r.patch(0, 256, 30, 13, C["denim_light"], 1)
    r.patch(-70, 262, 16, 12, C["denim_light"], 2)
    r.patch(80, 262, 16, 12, C["denim_light"], 3)
    r.patch(180, 262, 20, 14, C["denim_light"], 4)
    r.patch(-180, 262, 20, 14, C["denim_light"], 4)
    for s in (-1, 1):
        r.line([(s * 26, 280), (s * 14, 290)], C["denim_dark"], 5)
        r.line([(s * 58, 247), (s * 78, 258)], C["denim_dark"], 2)
        r.line([(s * 125, 262), (s * 160, 262), (s * 160, 278), (s * 142, 283), (s * 125, 278), (s * 125, 262)], C["denim_dark"], 2)
    r.rect(-1, 247, 1, 272, C["denim_dark"])
    r.rect(-200, 228, 200, 233, C["denim"])
    r.rect(-200, 233.5, 200, 244.5, C["black"])
    for a in (-110, -48, 30, 66, 120):
        r.rect(a, 235, a + 14, 240, C["black_light"])
    r.rect(-200, 244.5, 200, 246.5, C["denim_dark"])
    p["shorts"] = r.around(row)

    def cuff(box, side):
        r = body.region(box, (-200, 276, 200, 314), C["denim"])
        r.patch(-side * 20, 298, 40, 6, C["denim_dark"], 3 + side)
        r.patch(side * 60, 290, 40, 6, C["denim_light"], 5 + side)
        r.patch(150, 294, 40, 7, C["denim_dark"], 7)
        if side > 0:      # slit under the bow
            r.poly([(17, 282), (42, 314), (6, 314)], C["skin_mid"])
            r.poly([(18, 288), (32, 314), (12, 314)], C["skin_dark"])
        return r.around(row, cx=side * 30)
    p["cuff_r"], p["cuff_l"] = cuff((204, 222, 344, 258), 1), cuff((348, 222, 488, 258), -1)

    # Legs: scales climb round the outside of the thigh and leave the front bare.
    def leg(box, side):
        r = body.region(box, (-200, 296, 200, 560), C["skin"])
        r.below([(-200, 300), (200, 300)], C["skin_mid"], 1.5, 5, 2, until=314)
        o = lambda pts: sorted((side * a, y) for a, y in pts)
        r.below(o([(-200, 330), (-110, 356), (-60, 363), (-20, 361), (20, 350), (50, 338), (80, 322), (120, 312), (200, 322)]), C["scale"], 2.2, 3, 3)
        r.below(o([(-200, 352), (-60, 384), (0, 390), (60, 372), (110, 350), (200, 350)]), C["scale_mid"], 3, 4, 4)
        r.below([(-200, 412), (0, 424), (200, 412)], C["wing"], 4, 4, 5)
        for i in range(9):        # plates on the shin, wider at the knee
            y, w = 392 + i * 15, 46 - i * 2.4
            r.rect(-w, y, w, y + 9, C["scale" if i < 3 else "scale_mid" if i < 6 else "wing_light"])
            r.rect(-w + 9, y + 9, w - 9, y + 11, C["scale_mid" if i < 3 else "wing_light" if i < 6 else "wing"])
            r.rect(-w, y + 11, w, y + 13, C["wing_dark" if i > 2 else "wing"])
        r.below([(-200, 520), (200, 520)], C["wing_dark"], 4, 4, 6)
        r.patch(-side * 6, 341, 16, 4, C["scale"], 9)
        r.patch(side * 96, 318, 5, 11, C["scale"], 10)
        if side < 0:
            r.rect(-200, 324.5, 200, 331, C["black"])
            r.rect(-62, 298, -50, 327, C["black"])
        else:
            r.rect(-200, 353, 200, 355.5, C["black"])
        return r.around(row, cx=side * 28)
    p["leg_r"], p["leg_l"] = leg((0, 258, 148, 506), 1), leg((150, 258, 298, 506), -1)

    # Sleeve: x along the arm, facets round it (0 front, 2 top, 4 back, 6 below).
    r = body.region((300, 262, 480, 342), (22, -.5, 202, 7.5), C["cloth"])
    r.rect(22, 5.2, 202, 6.9, C["cloth_dark"])
    r.rect(22, 1.6, 202, 3.2, C["crimson"])
    for x, f, rx, rf, seed in ((58, .4, 15, .7, 1), (88, 4, 14, .6, 2), (136, .2, 17, .9, 3), (150, 4.4, 14, .7, 4)):
        r.patch(x, f, rx, rf, C["cloth_light"], seed)
    r.patch(104, .2, 7, .8, C["cloth_dark"], 6)
    r.rect(170, -.5, 176, 7.5, C["black"])
    r.rect(176, -.5, 190, 7.5, C["cloth_dark"])
    r.rect(189.5, -.5, 202, 7.5, C["crimson"])
    p["sleeve"] = r

    # Horn: x from root to tip, six facets round it.
    r = body.region((304, 346, 368, 406), (0, 0, 1, 6), C["night"])
    r.rect(.1, 1, .6, 5, C["plum"])
    for y0, y1, a, b in ((1.4, 1.8, .3, .4), (1.8, 2.3, .2, .46), (2.3, 2.8, .26, .5), (2.8, 3.3, .16, .47), (3.3, 3.8, .28, .43), (3.8, 4.2, .2, .36)):
        r.rect(a - .06, y0, b, y1, C["orange"])      # one light patch with flames, on the side that faces the front
        r.rect(a, y0, b, y1, C["cream"])
    for x, wide, seed in ((.55, .10, 1), (.70, .03, 2)):                     # stripes with teeth
        for i in range(12):
            q = (.05 if seed == 1 else .012) * math.sin(i * 1.05 + seed)
            r.rect(x + q, i / 2, x + q + wide + .05 * (i % 4 == 1), i / 2 + .5, C["cream" if i % 5 or seed == 2 else "orange"])
    r.rect(.80, 0, 1, 6, C["pink"])
    r.rect(.80, 0, .85, 6, C["plum"])
    r.rect(.93, 0, 1, 6, (250, 196, 220, 255))
    p["horn"] = r

    # Tail rings.
    r = body.region((372, 346, 500, 382), (0, 0, 1, 6), C["wing"])
    for i in range(18):
        r.rect(i / 18, 0, i / 18 + .012, 6, C["wing_dark"])
    r.rect(0, 2, 1, 4, C["scale_mid"])
    for i in range(18):
        r.rect(i / 18, 2, i / 18 + .012, 4, C["wing"])
    p["tail"] = r

    # Things with teeth: transparent where nothing is drawn.
    cut = Atlas((256, 256))
    r = cut.region((0, 0, 160, 128), (10, 112, 142, 224))
    r.rect(10, 112, 142, 224, C["wing"])
    r.below([(10, 132), (142, 140)], (111, 44, 66, 255), 2, 6, 1)
    r.below([(10, 160), (142, 168)], C["wing"], 3, 6, 2)
    r.below([(10, 190), (142, 200)], (92, 34, 54, 255), 3, 5, 3)
    for a, b, depth, seed in (((137, 153), (115, 218), 17, 5), ((115, 218), (73, 212), 9, 6), ((73, 212), (16, 200), 7, 7)):
        r.bite(a, b, depth, jag=1.5, step=4, seed=seed)      # hollow between the claws of the wing
    p["membrane"] = r.project(lambda q: (abs(q[0]), row(q[2])))
    r = cut.region((0, 130, 160, 142), (-200, 0, 200, 9), None)
    r.below([(-200, 0), (200, 0)], C["white"], 0, until=5)
    for i in range(27):
        a = -200 + i * 15
        r.rect(a, 0, a + 5 + i % 3 * 3, (6, 8, 5, 9, 7)[i % 5], C["white" if i % 4 else "grey"])
    r.rect(-200, 0, 200, 1.6, C["grey"])
    p["fringe"] = r
    r = cut.region((164, 0, 188, 32), (0, 0, 12, 16), None)
    red = C["hair_tip"]
    for x0, y0, x1, y1 in ((0, 0, 12, 3), (0, 3, 4, 6), (6, 3, 12, 6), (1, 6, 4, 9), (8, 6, 12, 10), (0, 9, 3, 11), (10, 10, 13, 13), (7, 11, 9, 13), (2, 12, 4, 14)):
        r.rect(x0, y0, x1, y1, red)
    p["tip"] = r
    faces, home = DRAWING.atlases()
    return {"body": body, "cut": cut} | faces, p, home


# ----- geometry ----------------------------------------------------------------------------------------------------
def tilted(cx, half, front, back, outer_y, inner_y, side=1, n=10, cy=0.0):
    """Ring round a leg whose height goes from outer_y at the hip side to inner_y at the crotch side."""
    out = []
    for x, y, _ in ring_z(0, half, front, back, n, cx, cy):
        t = (x - (cx - half)) / (2 * half)
        out.append((x, y, FLOOR - (inner_y + (outer_y - inner_y) * t)))
    return out


def head_parts(p, home):
    head = FACE.mesh(p["face"], p["skin_mid"], p["hair_deep"])
    ear = kit.elf_ear(Part("EAR_R", skin="ear_r"), h(20, 99, 2), h(20, 112, 0), h(60, 111.5, -20), 9, p["wing_light"], p["wing"], p["wing_dark"])
    return [head, *kit.pair(ear), *FACE.planes(home, .2)]


def hair_parts(p):
    cap = Part("HAIR_CAP", skin="head")
    n = 12
    ring = lambda y, half, front, back: ring_z(FLOOR - y, half, front, back, n)
    crown = [ring(67, 27, 18, 36), ring(54.5, 19, 15, 25), [h(0, 47.5, -4)] * n]
    cap.loft(crown, p["hair_wrap"])
    # Back: from ear to ear round the nape, ending in uneven points.
    rows = [(67, 27, 36), (80, 32, 41), (97, 36, 42), (122, 29.5, 34)]
    starts = [48, 60, 76, 82]      # behind the locks that frame the face
    loops = [[h(a * math.sin(t), y, (17 if math.cos(t) > 0 else b) * math.cos(t))
              for t in (math.radians(s + i * (360 - 2 * s) / 9) for i in range(10))] for (y, a, b), s in zip(rows, starts)]
    low = [(x * (1.04 if i % 2 else .84), y * (1.08 if i % 2 else .86), z - (13 if i % 2 else 5)) for i, (x, y, z) in enumerate(loops[-1])]
    kit.sheet(cap, [low] + loops[::-1], p["hair_wrap"], p["hair_deep"])

    side = Part("HAIR_SIDE_R", skin="head")
    o = lambda d, y, depth: h(d, y, depth)
    f = FACE.over      # the inner edge lies on the face: it runs down past the eye and ends in a point on the jaw
    curtain = [[o(12, 47.5, 0), o(7, 51, 11), o(.5, 56.5, 14)], [o(22, 57.5, 1), o(16, 60, 13), f(8, 65, 6.5)],
               [o(31, 69, -2), o(24.5, 71, 10), f(14.5, 78, 5.5)], [o(34.5, 88, -3), o(31, 89, 7), f(22.4, 88, 1.4)],
               [o(34, 100, -3), o(30.5, 101, 6), f(23.4, 100, 1.8)], [o(32, 110, -2), o(27, 111, 11), f(18.5, 112, 3.2)],
               [f(13, 126, 4)] * 3]
    kit.ribbon(side, curtain, p["hair_wrap"], p["rim"], rim=1.4, rim_rows=5)
    tuft = lambda a, b, w, d: kit.spike(side, a, b, w, d, p["hair_wrap"], p["hair_dark"])
    tuft(o(24, 67, -20), o(53, 85, -48), 12, 9)
    tuft(o(25, 86, -27), o(49, 104, -53), 12, 8)
    for a, b, w in ((o(30.5, 98, 6), o(25, 131, 8), 4.5), (o(33, 97, -1), o(30, 128, 0), 6.5)):      # thin locks over the root of the ear
        kit.spike(side, a, b, w, 2, p["hair_wrap"], p["hair_dark"])
    for a, b in ((o(29, 110, -13), o(43, 121, -34)), (o(27, 119, -8), o(36, 133, -24))):
        kit.stud(side, a, tuple(q - r for q, r in zip(b, a)), 6.5, p["hair_wrap"], p["hair_deep"])

    bang = Part("HAIR_BANG", skin="head")
    kit.ribbon(bang, [[o(-6, 55, 13), o(0, 53, 15), o(7, 55, 13)], [f(-9.5, 65, 4), f(0, 64, 6), f(11, 65, 4)],
                      [f(-12.5, 80, 2.5), f(-1, 80, 5), f(11.5, 80, 2.5)], [f(-8.5, 92.5, 1), f(-1.5, 93, 4), f(6, 91.5, 1)],
                      [f(-3.2, 104.5, 1.5)] * 3], p["bang"], p["rim"])
    for a, b in ((o(-5, 57, 9), o(-9, 48.5, 2)), (o(2, 55, 6), o(1, 47.5, -4)), (o(7, 57, 4), o(9, 49.5, -6))):
        kit.stud(bang, a, tuple(q - r for q, r in zip(b, a)), 3.4, p["hair_dark"], p["hair_deep"])   # loose tufts in the parting
    kit.spike(bang, o(2, 93, 24), o(2.6, 103, 23.5), 2, 1.2, p["hair_tip"], p["hair_tip"])
    kit.tube(bang, [(*o(6, 52, 2), 1.3), (*o(9.5, 42, 4), 1.5), (*o(5, 37, 6), 1.5), (*o(-3.5, 43, 8), 0)], p["hair_dark"], 4)

    strand = Part("HAIR_STRAND_R", skin="hair_r")
    kit.ribbon(strand, [[o(25, 112, 4), o(21, 112, 9), o(18, 112, 9)], [o(24.5, 127, 8), o(19, 128, 14), o(14.5, 127, 14)],
                        [o(24, 140, 18), o(18.8, 141, 23), o(14.5, 140, 21)], [o(26.5, 152, 31), o(21, 152, 33.5), o(16, 152, 32)]],
               p["strand"], p["hair_dark"])
    tip = Part("HAIR_TIP_R", "cut", "hair_r")
    r = p["tip"]
    grid = lambda pts, n: [r.uv(max(0, min(12, (q[0] - 16) * 12 / 10.5)), (row(q[2]) - 152) * 16 / 9) for q in pts]
    for flip in (1, -1):
        pts = [o(16, 152, 32), o(26.5, 152, 31), o(27.5, 161, 33), o(17, 161, 33.5)][::flip]
        b = len(tip.verts)
        tip.verts += pts
        tip.face(range(b, b + 4), grid)
    horn = Part("HORN_R", skin="head")
    kit.tube(horn, [(*o(24, 68, -8), 5, 6), (*o(32, 57, -8), 12, 13), (*o(32.5, 47.5, -10), 9.6, 11), (*o(30, 39.5, -13), 6.2, 8), (*o(28.3, 32.5, -15), 3.4, 4.5),
                    (*o(31, 23, -16), 0)], n=6, region=p["horn"])
    return [cap, *kit.pair(side), bang, *kit.pair(strand), *kit.pair(tip), *kit.pair(horn)]


def body_parts(p):
    trunk = Part("TRUNK", skin="hips>spine>chest>neck")
    rows = [(238, 24, 18.5, 18), (229, 24.6, 18, 15), (216, 25.2, 14.5, 12), (204, 26.4, 18.5, 15.5), (195, 28.5, 23, 17), (183, 30.3, 35.5, 19),
            (161, 30.8, 25, 21)]
    trunk.loft([ring_z(FLOOR - y, a, f, b, 12) for y, a, f, b in rows], p["trunk"])
    shrug = Part("SHRUG", skin="chest>neck")
    shell = [(163, 32.2, 28.5, 23), (146.5, 31, 15.5, 19), (141, 20, 12.5, 14), (137, 12.6, 11.2, 11.2)]
    shrug.loft([ring_z(FLOOR - y, a, f, b, 12) for y, a, f, b in shell], p["shrug"])
    choker = Part("CHOKER", skin="neck").loft([ring_z(FLOOR - y, a, f, b, 10) for y, a, f, b in ((139.5, 13.8, 12.6, 12.4), (127, 12.4, 11.4, 11.4))],
                                              lambda pts, n: (p["black_light"] if n[0] < -.6 else p["black"])(pts, n), cap_end=p["skin_mid"])
    FACE.neck(choker, [ring_z(FLOOR - 129, 10.2, 9.4, 9.4, 8)], p["skin_mid"])
    shorts = Part("SHORTS", skin=LOOSE_LEG)
    rows = [(297, 30, 15, 17), (286, 53, 30.5, 36.5), (272, 48, 30, 41), (257, 38.5, 27, 34), (244, 31, 22.5, 23.5), (231.5, 25.8, 19.4, 17)]
    shorts.loft([ring_z(FLOOR - y, a, f, b, 12) for y, a, f, b in rows], p["shorts"], cap_start=p["denim_dark"])
    out = [trunk, shrug, choker, shorts]

    cuff = Part("CUFF_R", skin=LOOSE_LEG)
    cuff.loft([tilted(30.5, 29, 34, 35, 298.5, 311), tilted(28.5, 27.2, 33, 37, 282, 296), tilted(28, 21, 24, 28, 281, 295)], p["cuff_r"])
    cuff.loft([tilted(28.5, 24, 29, 32, 282, 296), tilted(30.5, 28.4, 33.4, 34.4, 298.5, 311)], p["denim_dark"])
    fringe = Part("FRINGE_R", "cut", LOOSE_LEG)
    f = p["fringe"]
    top, low = tilted(30.5, 28.6, 33.6, 34.6, 298, 310.5), tilted(30.7, 29.2, 34, 35, 308.5, 321)
    turn = lambda q, m: math.degrees(math.atan2(q[0] - 30.5, -q[1])) + 360 * round((m - math.degrees(math.atan2(q[0] - 30.5, -q[1]))) / 360)
    def worn(pts, n):
        m = math.degrees(math.atan2(sum(q[0] for q in pts) / len(pts) - 30.5, -sum(q[1] for q in pts) / len(pts)))
        return [f.uv(turn(q, m), 0 if q in top else 9) for q in pts]
    fringe.loft([low, top], worn)

    leg = Part("LEG_R", skin="upper_leg_r>lower_leg_r>foot_r")
    rows = [(556, 27.6, 10.5), (530, 27.8, 9.6), (452, 28.4, 19), (400, 21.4, 16.1),
            (374, 24.6, 20), (335, 28.6, 25.4), (296, 29.5, 26.6)]
    kit.limb(leg, leg_depths([(FLOOR - y, cx, a) for y, cx, a in rows], *(FLOOR - y for y in (546, 402, 290))), p["leg_r"], n=8)
    foot = kit.claw_foot(Part("FOOT_R", skin="foot_r"), 28, 50, p["wing"], p["wing_dark"], p["night"], 4, spread=1.4)
    for part, name in ((cuff, "cuff_l"), (fringe, None), (leg, "leg_l"), (foot, None)):
        out += [part, part.mirrored().repaint(p[name]) if name and part is not cuff else part.mirrored()]
    left = next(q for q in out if q.name == "CUFF_L")
    half = len(left.faces) * 2 // 3
    paint = Part("x", verts=left.verts, faces=left.faces[:half]).repaint(p["cuff_l"])
    left.uvs[:half] = paint.uvs

    sleeve = Part("SLEEVE_R", skin="chest>upper_arm_r>lower_arm_r")
    rows = [(25, 11.5, 13), (36, 11.8, 12.5), (72, 10.6, 11), (102, 13, 13), (112, 14.2, 14), (134, 17.5, 17.5), (158, 19.5, 19), (169, 16.5, 16.5),
            (173, 10.4, 10.4), (191, 20, 19)]
    kit.wrapped_sleeve(sleeve, rows, FLOOR - 153, 0, p["sleeve"], p["crimson"])
    hand = kit.mitten(Part("HAND_R", skin="hand_r"), 184, FLOOR - 153, 38, p["skin"], p["skin_mid"])
    return out + kit.pair(sleeve) + kit.pair(hand)


def dragon_parts(p):
    bones, skin = Part("WING_R", skin="wing_1_r>wing_2_r"), Part("WING_SKIN_R", "cut", "wing_1_r>wing_2_r")
    kit.wing(bones, skin, [h(10, 172, -17), h(60, 160, -48), h(73, 118, -66), h(107, 127, -84), h(137, 153, -92)],
             [[h(101, 175, -74), h(115, 218, -66)], [h(70, 186, -55), h(73, 212, -46)]], h(16, 200, -14), lambda pts, n: p["wing_light" if n[2] > .3 else "wing_dark"](pts, n), p["membrane"], 2.6)
    tail = Part("TAIL", skin="tail_1>tail_2>tail_3>tail_4")
    kit.tube(tail, [(*h(*q[:3]), q[3]) for q in ((0, 262, -20, 9), (15, 268, -50, 8.5), (35, 254, -68, 7.6), (47, 238, -78, 6.6), (58, 250, -90, 5.2),
                                                  (62, 278, -96, 3.8), (60, 300, -92, 2.2))], n=6, region=p["tail"])
    kit.spike(tail, h(60, 297, -92), h(55, 322, -84), 7, 2.4, p["scale_mid"], p["wing_dark"])
    return [*kit.pair(bones), *kit.pair(skin), tail]


def trinkets(p):
    g, m, d = p["gold"], p["gold_mid"], p["gold_dark"]
    shine = lambda pts, n: (m if n[2] < -.2 else g)(pts, n)
    hips, neck, head, chest = Part("BELT_GOLD", skin="hips"), Part("CHOKER_GOLD", skin="neck"), Part("HEAD_GOLD", skin="head"), Part("BADGE", skin="chest")
    kit.frame(hips, [h(-7.8, 234, 21.2), h(8, 234, 21.2), h(8, 248.5, 25), h(-7.8, 248.5, 25)], 2, 2, g, d)
    for x, lean in ((-20.5, -3), (-15, -2.4), (16.5, 1.6), (22.3, 2.2)):
        k = math.sqrt(max(0, 1 - (x / 31) ** 2))
        kit.bar(hips, h(x, 233, 19.8 * k + 1.4), h(x + lean, 246.5, 23.6 * k + 1.4), 2.6, 2, g, d)
    for i in range(6):
        t = i / 5
        x, y, z = -24 - 20 * math.sin(t * 2), 247 + 11 * math.sin(t * math.pi), 20 - 26 * t
        kit.bar(hips, h(x - 2.5, y, z), h(x + 2.5, y, z), 5, 5, g if i % 2 else m, m)
    kit.stud(neck, h(-11.5, 132.5, 8.5), (-6, -6, .5), 2.6, m, d)
    kit.stud(neck, h(7.5, 133.5, 11.6), (1.5, -3.5, 0), 2.6, m, d)
    kit.stud(neck, h(13, 132.5, 6.5), (5, -3.5, 0), 2.6, m, d)
    kit.bar(neck, h(-3.6, 129.5, 13.4), h(-4.6, 139, 15), 2.8, 1.6, g, d)
    tag = Part("TAG", skin="tag")
    kit.frame(tag, [h(-5, 138, 16), h(.2, 147.5, 18.5), h(-10, 155.5, 21.5), h(-14.6, 146, 18.5)], 2.1, 1.8, g, d)
    kit.frame(head, [h(-22.2, 63.5, 12), h(-18.3, 72.5, 18), h(-27.5, 70.5, 8)], 2.2, 1.4, g, d)
    kit.bar(head, h(-28, 74, 8), h(-20.5, 78.5, 16), 2.8, 1.6, g, m)
    earrings = {-1: Part("EARRINGS_L", skin="ear_l"), 1: Part("EARRINGS_R", skin="ear_r")}
    for x, y, z in ((-37, 107, -8), (-32.5, 106.5, -6), (39, 107, -8)):
        kit.bar(earrings[1 if x > 0 else -1], h(x, y - .5, z), h(x, y + 6, z), 2.2, 2, shine, m)
    for s, part in earrings.items():
        kit.bar(part, h(s * 41.5, 110.5, -7), h(s * 41, 119.5, -7), 2.2, 2, shine, m)
    # Black patch with a white club, pinned where shrug and top meet.
    lie = lambda a, b: 24.5 - .62 * a + .35 * b   # the slope of the chest there
    badge = [h(20 + a, 165 + b, lie(a, b)) for a, b in ((-8, 2), (-5.5, -5), (1, -7.5), (6, -4), (8.5, 2), (4, 6.5), (-4, 6.5))]
    chest.slab(badge, 3, p["black"], p["black_light"])
    for a, b, w, t in ((0, -3.6, 5, 3), (0, -.8, 9, 3.4), (.2, 2.4, 3, 3.6)):
        o = len(chest.verts)
        chest.verts += [h(20 + a + u * w / 2, 165 + b + v * t / 2, lie(a + u * w / 2, b + v * t / 2) + .5) for u, v in ((-1, 1), (1, 1), (1, -1), (-1, -1))]
        chest.face(range(o, o + 4), p["white" if a == 0 else "grey"])
    paw = [h(-24 + a, 257.5 + b, 28.6 - abs(a) * .1) for a, b in ((-5, -1), (-3, -5), (-1, -2.5), (1, -5.5), (2.4, -2.5), (4.6, -4), (5, 1.5), (0, 5), (-4, 3))]
    hips.slab(paw, 2.4, p["badge"], p["gold_dark"])
    kit.bar(hips, h(-23.4, 257.5, 29), h(-21.4, 259.3, 29), 2.2, .4, p["blue"], p["blue"])
    bow = Part("BOW", skin=LOOSE_LEG)
    for a, b in ((-11, -4), (8, -10), (12, 3), (-7, 9)):
        n = math.hypot(a, b)
        u, v = -b / n * 3, a / n * 3
        o = lambda x, y: h(40.5 + x, 285 + y, 32.5 - (x + 9) * .35)
        k = len(bow.verts)
        bow.verts += [o(u * .4, v * .4), o(-u * .4, -v * .4), o(a - u, b - v), o(a * .86, b * .86), o(a + u, b + v)]
        bow.face(range(k + 4, k - 1, -1), p["black"])
        kit.stud(bow, o(a * .66, b * .66), (0, -.5, 0), 1.1, p["orange"], p["orange"])
    kit.stud(bow, h(40.5, 285, 30), (0, -3, 0), 2.6, p["black_light"], p["black"])
    rings = Part("WING_GOLD_L", skin="wing_2_l")
    for x, y, z in ((-88, 121.5, -69), (-97, 124, -74)):
        kit.bar(rings, h(x - 1.4, y - 5, z), h(x + 1.6, y + 4.5, z), 2.8, 8, g, m)
    low = Part("WING_GOLD_R", skin="wing_2_r")
    for x, y, z in ((108.5, 199, -64), (111, 207, -62.5)):
        kit.bar(low, h(x - 4, y + 1, z), h(x + 4, y - 1, z), 2.4, 7, g, m)
    return [hips, neck, tag, head, *earrings.values(), chest, bow, rings, low]


J = lambda x, y, back=0.0: (x, back, FLOOR - y)
FACE = kit.Head([(54, 10), (62.5, 19.5), (82, 24.9), (105, 24.9), (112, 21), (120, 16), (126.5, 9.5), (131.5, 2)], h, unh, DRAWING, nose=108,
                front=21.8, back=34, out=3, chin=5.5)

SKELETON = Skeleton.humanoid(
    hips=J(0, 268, 2), spine=J(0, 232, 1), chest=J(0, 200, 1), neck=J(0, 143, 1), head=J(0, 127, 2), top=J(0, 49, 2),
    shoulder=J(35, 153), elbow=J(107, 153, .5), wrist=J(186, 153), hand=J(222, 153),
    hip=J(26, 268), knee=J(21.5, 402), ankle=J(27.6, 546, 0), toe=J(28, 574, -28), scale=K, head_radius=44)
LOOSE_LEG = panels("hips", {"upper_leg_r": (30, 0), "upper_leg_l": (-30, 0)}, top=(FLOOR - 246) * K, bottom=(FLOOR - 298) * K, scale=K)
SKELETON.add("hair_r", "head", h(20, 113, 12), h(21, 162, 29),
             SPRINGS["hair"].but(stiffness=5, limit=18, damping=.8, wind=.5), mirror=True)
SKELETON.chain("wing", "chest", [h(12, 171, -17), h(58, 161, -47), h(118, 176, -80)],
               SPRINGS["tail"].but(stiffness=4, limit=18, damping=.5, wind=2), mirror=True)
SKELETON.chain("tail", "hips", [h(0, 262, -20), h(20, 262, -54), h(47, 238, -78), h(62, 278, -96), h(55, 322, -84)],
               SPRINGS["tail"].but(limit=30, stiffness=3.2, damping=.5))
SKELETON.add("ear_r", "head", h(24, 106, 1), h(60, 111.5, -20), "ear", mirror=True)
SKELETON.add("tag", "neck", h(-4.6, 139, 15), h(-6.5, 154, 21), SPRINGS["accessory"].but(limit=14, gravity=.3, stiffness=4))
SKELETON.stand()


def build():
    """Returns (parts, atlases). Parts are in metres, feet on z = 0."""
    atlases, p, home = build_textures()
    parts = head_parts(p, home) + hair_parts(p) + body_parts(p) + dragon_parts(p) + trinkets(p)
    kit.scale(parts, K)
    return SKELETON.bend(parts), atlases
