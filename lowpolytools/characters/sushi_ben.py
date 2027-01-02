"""Character from the project's reference sheet (long magenta hair, trench coat).

Traced from the reference: 1 unit = 100 px of its front view. Head shapes and the face are traced from the
close-up, in its own pixels, and converted by h(). build() scales everything to HEIGHT metres.
"""
from __future__ import annotations

from .. import kit
from ..expressions import PixelFace
from ..geometry import Part, ring_along, ring_x, ring_z
from ..painting import Atlas
from ..rig import SPRINGS, Skeleton, Soft, blend, panels

NAME = "sushi_ben"
TRIANGLE_LIMIT = 3000  # own choice for a hero character seen in close-up; the brief sets no number
# Crops of the reference sheet (left, top, right, bottom as shares of the image) next to the view that matches.
REFERENCE_VIEWS = [("face", (0, 0, .22, 1)), ("front", (.245, .12, .63, .97)), ("three_quarter", (.66, .07, .99, 1))]
HEIGHT = 1.72          # metres, floor to crown
UNITS = 3.06           # the same distance in drawing units

# Sampled from the reference, saturation lowered where it was above the project's limit.
C = dict(
    skin=(253, 226, 211), skin_mid=(246, 192, 178), skin_dark=(232, 146, 138),
    hair=(196, 88, 131), hair_dark=(116, 56, 104), hair_line=(140, 60, 108),
    white=(252, 252, 253), blue=(179, 224, 240), blue_dark=(120, 188, 214),
    skirt=(63, 62, 64), skirt_dark=(38, 37, 40), shine=(92, 91, 94), slit=(74, 36, 50),
    tights=(97, 70, 64), tights_dark=(98, 48, 60), knee=(150, 118, 106),
    coat=(203, 168, 126), coat_line=(160, 118, 88), coat_dark=(181, 114, 120), lining=(155, 97, 104),
    gold=(226, 182, 92), buckle=(66, 52, 40), shoe=(24, 22, 26),
)
C = {k: v + (255,) for k, v in C.items()}

BODY_Z = [(0.0, 0.0), (1.18, 1.27), (1.83, 1.89), (2.05, 2.08), (2.30, 2.30), (9.0, 9.0)]


def zz(py: float) -> float:
    """Height for a row of the front view. Legs are lengthened to undo the reference's perspective."""
    z = (375 - py) / 100
    for (a, a2), (b, b2) in zip(BODY_Z, BODY_Z[1:]):
        if z <= b:
            return a2 + (b2 - a2) * (z - a) / (b - a)
    return z


def h(cx: float, cy: float, depth: float) -> tuple[float, float, float]:
    """Close-up pixel to space. depth is -Y (toward the viewer)."""
    return (cx - 87) / 300, -depth, 2.69 - (cy - 118) / 300


def unh(p):
    return p[0] * 300 + 87, (2.69 - p[2]) * 300 + 118


# Eyes, brows and smirk of the reference, in dots: a lid that climbs outwards, lashes below, a ringed iris. The rest is the kit's.
EYES = {
    "neutral": """
        ......................
        ......................
        ......................
        .............kkkkkkk..
        ..........kkkkkkkkkkkk
        .......kkkkkkkkkkkkkkk
        .....kkkkkk######kkkkk
        ...kkkkk##########kkk.
        ..kkkk############kkkk
        .kkk###############kk.
        ..kk###############kk.
        ...k###############k..
        ...k###############k..
        ....##############kk..
        ....##############k.k.
        .....############kk..k
        ......kkkkkkkkkkkk.k..
        ...............k..k...
        ......................""",
    "smug": """
        .......................
        .......................
        .......................
        ...................kkk.
        ...............kkkkkkkk
        ............kkkkkkkkkkk
        ..........kkkkkkkkkkkkk
        .......kkkkkkk######kk.
        .....kkkkkk#########kkk
        ...kkkkk############kkk
        .kkkkk##############kk.
        kkkk################k..
        .kk#################k..
        ..k#################...
        ...################....
        ...###############k.kk.
        ....#############kk...k
        .....kkk#######kkk.k...
        ........kkkkkkkk.k..k..
        .............k...k.....""",
    "angry": """
        ......................
        ......................
        ......................
        ......................
        ...................kkk
        ................kkkkkk
        .............kkkkkkkk.
        ..........kkkkkkkkkk..
        .......kkkkkkk####kkkk
        ....kkkkkkk#######kk..
        ..kkkkkk##########kk..
        .kkkkk############kk..
        ..kkk#############k...
        ...kk############kk...
        ....kk###########k.k..
        .....kkk#######kkk..k.
        ........kkkkkkkk.k....
        ...............k..k...
        ......................""",
}
IRIS = """
    ...DDDD...
    .DDMMMMDD.
    .DMMWWMMD.
    DMMWWWWMMD
    DMLLWWLLMD
    DMLLLLLLMD
    DMMLLLLMMD
    .DMMMMMMD.
    .DDMMMMDD.
    ...DDDD..."""
FIERCE_BROW = """
    ....................kk
    ..................kkkk
    ................kkkk..
    ..............kkkk....
    ............kkkk......
    .........kkkkk........
    .......kkkkk..........
    .....kkkkk............
    ..kkkkkk..............
    kkkkkk................
    kkkk.................."""
BROWS = {
    "smug": (6, FIERCE_BROW), "angry": (8, FIERCE_BROW),
    "neutral": (8, """
        .............kkkkkkkk.
        ........kkkkkkkkk.....
        ...kkkkkkkk...........
        ..kkkkk..............."""),
}
SMIRK = """
    ..................kk
    ..................kk
    kk...............kk.
    .kkk...........kkk..
    ..kkkkkkkkkkkktttk..
    ....kkkkkkkktttkk...
    .......kkkkkkk......"""

DRAWING = PixelFace.anime((86, 113.5), 1.5, mouth=158.5, apart=7, default=("smug", "smirk"), ink=(22, 24, 34, 255),
                          iris=((70, 76, 140, 255), (122, 132, 206, 255), (176, 184, 232, 255), (40, 42, 84, 255)),
                          iris_sprite=IRIS, eyes=EYES, brows=BROWS, iris_at={"": (6, 5), "neutral": (6, 6), "smug": (6, 6), "angry": (6, 6)}, mouths={"smirk": SMIRK})


def build_textures():
    body = Atlas((512, 512), C["coat"])
    p = {name: body.swatch(colour) for name, colour in C.items()}

    # Head, in close-up pixels: hair shadow over the forehead and the nose mark.
    r = body.region((0, 0, 72, 113), (32, 20.5, 140, 190), C["skin"])
    r.poly([(30, 20), (140, 20), (140, 121), (100, 121), (92, 123), (74, 123), (56, 119), (36, 124), (30, 124)],
           C["skin_mid"])
    r.poly([(84, 143.6), (90, 143.6), (90, 145.6), (84, 145.6)], C["skin_dark"])
    p["head"] = r.project(unh, lambda pts, n: p["skin" if max(q[2] for q in pts) < 2.86 else "hair_dark"](pts, n))

    # Torso, in front-view pixels: neck shadow, open V, white over blue, placket and folds.
    r = body.region((90, 0, 258, 140), (270, 126, 354, 196), C["white"])
    r.poly([(270, 171), (290, 170), (300, 172), (314, 171), (326, 172), (336, 170), (354, 171), (354, 196), (270, 196)],
           C["blue"])
    r.poly([(303, 141), (321, 141), (321, 146), (315, 154), (312, 157.5), (309, 154), (303, 146)], C["skin"])
    r.poly([(304.5, 126), (319.5, 126), (321, 141), (318, 145), (314.5, 145.5), (312, 148.5), (309.5, 145.5),
            (306, 145), (303, 141)], C["skin_dark"])
    r.line([(312, 151), (312, 157)], C["skin_mid"], .7)
    r.line([(312, 158), (312.6, 172), (312, 195)], C["blue_dark"], .45)
    for x, y in ((320, 150), (317.5, 157), (315, 163), (315, 173), (315, 182), (315, 190)):
        r.disc(x, y, 1.15, 1.15, C["blue_dark"])
    for a, b, c in (((317, 191), (324, 188), (330, 183)), ((320, 193), (327, 190), (331, 187)),
                    ((296, 188), (299, 190), (303, 191))):
        r.line([a, b, c], C["blue_dark"], .5)
    p["torso"] = r.project(lambda q: (q[0] * 100 + 312, row(q[2])), p["white"])

    # Skirt: waistband, bent highlight, slit.
    r = body.region((260, 0, 392, 148), (280, 188, 346, 262), C["skirt"])
    r.poly([(280, 188), (346, 188), (346, 194.5), (280, 194.5)], C["skirt_dark"])
    r.poly([(320, 197), (325, 197), (328, 222), (325, 234), (327.5, 262), (323.5, 262), (321, 234), (323.5, 222)],
           C["shine"])
    r.poly([(320, 189.5), (328, 189.5), (328.5, 193), (320.5, 193)], C["skirt"])
    r.poly([(337.5, 240), (339.5, 262), (335.5, 262)], C["slit"])
    r.line([(295, 196), (290, 207)], C["skirt_dark"], .7)
    r.line([(332, 196), (337, 209)], C["skirt_dark"], .7)
    p["skirt"] = r.project(lambda q: (q[0] * 100 + 312, row(q[2])), p["skirt"])

    # Leg, one drawing for both: knee mark, shaded instep. x is relative to the leg.
    r = body.region((0, 150, 64, 420), (-16, 250, 16, 385), C["tights"])
    r.poly([(-16, 385), (-16, 352), (-5, 352), (0, 364), (5, 352), (16, 352), (16, 385)], C["tights_dark"])
    r.poly([(-1.2, 295.5), (0, 294.5), (1.0, 296), (.4, 299), (-.8, 298.5)], C["knee"])
    p["leg"] = r.project(lambda q: ((abs(q[0]) - .125) * 100, row(q[2])), p["tights"])

    # Sleeve: u along the arm, v around it. Rows: 0 front, 2 top, 4 back, 6 underside (8 facets).
    r = body.region((66, 150, 236, 400), (.38, -.5, 1.20, 7.5), C["coat"])
    r.poly([(0.38, 5.02), (1.2, 5.02), (1.2, 6.98), (0.38, 6.98)], C["coat_dark"])
    r.poly([(0.9, 5.0), (0.93, 4.0), (0.95, 5.0)], C["coat_dark"])
    r.poly([(0.9, 7.0), (0.93, 7.4), (0.95, 7.0)], C["coat_dark"])
    r.poly([(1.02, -.5), (1.09, -.5), (1.09, 7.5), (1.02, 7.5)], C["gold"])
    r.poly([(1.02, 5.02), (1.09, 5.02), (1.09, 5.5), (1.02, 5.5)], C["coat_dark"])
    r.poly([(1.02, 6.4), (1.09, 6.4), (1.09, 6.98), (1.02, 6.98)], C["coat_dark"])
    r.line([(0.92, -.5), (0.926, .5), (0.92, 1.4)], C["coat_line"], .005)
    p["sleeve_region"] = r

    # Coat front panels, in front-view pixels.
    r = body.region((394, 0, 498, 452), (340, 126, 392, 352), C["coat"])
    p["coat"] = r.project(lambda q: (abs(q[0]) * 100 + 312, row(q[2])), p["coat"])
    r = body.region((240, 150, 332, 252), (-.23, 3.05, .23, 2.54), C["hair"])
    p["nape"] = kit.combed(r, (0, 2.96), [(s * x, z, w) for s in (-1, 1) for x, z, w in
                                          ((.200, 2.72, .06), (.135, 2.56, .05), (.060, 2.54, .04))], p["hair"], C["hair_line"])
    face, home = DRAWING.atlases()
    return {"body": body} | face, p, home


def row(z: float) -> float:
    """Inverse of zz()."""
    for (a, a2), (b, b2) in zip(BODY_Z, BODY_Z[1:]):
        if z <= b2:
            return 375 - 100 * (a + (b - a) * (z - a2) / (b2 - a2))
    return 375 - 100 * z


def head_parts(p, home) -> list[Part]:
    head = FACE.mesh(p["head"], p["skin"], p["hair_dark"])
    ear = kit.ear(Part("EAR_R", skin="head"), (.154, .020, 2.665), .140, p["skin"], p["skin_mid"], point=.10, deep=p["skin_dark"])
    return [head, *kit.pair(ear), *FACE.planes(home, .003)]


def hair_parts(p) -> list[Part]:
    hair, dark, side = Part("HAIR_CAP", skin="head"), p["hair_dark"], p["hair_line"]
    light = p["hair"]
    # Skull cap: rings from the hairline to the nape, each a half loop over the head.
    #        y,   top z, half width, side bottom z
    arcs = [(-.150, 2.950, .165, 2.870), (-.070, 3.045, .205, 2.800), (.030, 3.100, .228, 2.765),
            (.120, 3.080, .222, 2.650), (.225, 2.975, .175, 2.560), (.285, 2.800, .110, 2.560)]
    kit.skull_cap(hair, arcs, light, p["nape"])

    fringe = Part("HAIR_FRINGE", skin="head")
    # Dark underside between the two front blocks, and the light V that folds over it.
    fringe.slab([h(40, 24, .150), h(70, 34, .160), h(100, 22, .150), h(100, 63, .172), h(76, 70, .178), h(40, 62, .172)],
                .03, dark, dark)
    fringe.slab([h(39, 20, .165), h(56, 9, .11), h(84, 8, .11), h(101, 14, .165), h(98, 23, .195), h(71, 57, .222),
                 h(42, 23, .195)], .025, light, light)

    on = lambda cx, cy, lift=.02: FACE.over(cx, cy, lift)   # the inner edge of the locks lies on the face, just outside the eyes
    inner = lambda s: lambda pts, n: (light if n[0] * s > .1 or n[2] > .2 else side)(pts, n)      # dark only on the edge next to the face
    left = Part("HAIR_LOCK_L", skin="hair_l")
    left.slab([h(41, 17, .165), h(16, 50, .10), h(2, 72, .02), h(10, 103, .05), h(12, 145, .05), h(11, 195, .08),
               h(9, 215, .16), h(11, 228, .18), h(19, 233, .19), h(29, 218, .19), h(34, 196, .12),
               h(32, 150, .11), on(37.5, 130, .03), on(37.5, 100, .03), on(40, 75, .02), h(43, 40, .20)], .055, light, inner(-1))
    left.slab([h(28, 216, .195), h(36, 230, .20), h(22, 249, .20), h(20, 231, .185)], .035, dark, dark)

    right = Part("HAIR_LOCK_R", skin="hair_r")
    # Two pieces: one wide outline with a notch bends inside it and lets the forehead through.
    right.slab([h(102, 5, .165), h(138, 48, .10), h(160, 74, .02), h(153, 105, .05), h(150, 145, .05), h(144, 180, .06),
                h(138, 192, .08), h(137, 203, .16), h(159, 219, .18), h(141, 223, .20), h(119, 209, .21),
                h(123, 195, .13), h(132, 150, .11), on(132, 130, .03), on(131, 105, .03), on(127, 88, .03), h(121, 57, .19)],
               .055, light, inner(1))
    right.slab([h(97, 24, .20), h(102, 5, .165), h(121, 57, .20), on(113, 92, .035), on(101, 111, .025), on(86, 133), on(92, 107, .03),
                on(97, 85, .04)], .03, light, side)
    right.slab([h(141, 220, .195), h(160, 225, .19), h(140, 238, .205), h(133, 257, .20), h(125, 238, .215)], .035,
               dark, dark)

    # Drawn line where each front block meets the cap.
    for lock, (a, b) in ((left, ((41, 17), (14, 52))), (right, ((102, 5), (139, 49)))):
        s = 1 if lock is right else -1
        lock.slab([h(*a, .172), h(a[0] + s * 1.5, a[1], .172), h(b[0] + s * 1.5, b[1], .11), h(b[0] - s * .8, b[1] + 1, .11)],
                  .02, side, side, shrink=1)

    # High ponytail: out of a dark tie, up to a point, then a long fall behind the coat.
    tail = Part("HAIR_TAIL", skin="tail_1>tail_2>tail_3")
    spine = [(.160, 2.985, .060, .060), (.225, 3.045, .085, .075), (.310, 3.065, .110, .110), (.405, 2.985, .125, .090),
             (.450, 2.820, .125, .065), (.465, 2.550, .115, .055), (.455, 2.200, .095, .050), (.480, 1.900, .070, .035),
             (.530, 1.740, 0, 0)]
    inner = lambda pts, n: (dark if n[1] < -.25 and sum(q[2] for q in pts) / len(pts) < 3.02 else light)(pts, n)
    kit.tail(tail, spine, inner, dark)
    return [hair, fringe, left, right, tail]


def torso_parts(p) -> list[Part]:
    torso = Part("TORSO", skin=TORSO_SKIN)
    #      row, half, front, back
    rows = [(194, .172, .125, .115), (187, .192, .150, .125), (180, .205, .185, .125), (171, .252, .250, .130),
            (163, .262, .262, .135), (154, .252, .225, .140), (146, .230, .150, .135), (141, .165, .105, .115),
            (138, .075, .072, .080)]
    torso.loft([ring_z(zz(r), a, f, b, 14) for r, a, f, b in rows], p["torso"], cap_end=p["skin_dark"])
    FACE.neck(torso, [ring_z(zz(142), .066, .066, .066, 8, cy=.0), ring_z(zz(124), .056, .058, .058, 8, cy=.02)], p["skin_dark"])
    # Collar: blue inside, white flaps that open over the chest.
    collar = Part("COLLAR", skin="chest")
    for s in (-1, 1):
        a, b, c = (s * .020, .095, zz(129)), (s * .078, .060, zz(128)), (s * .100, -.045, zz(133))
        d, e = (s * .092, -.115, zz(143)), (s * .150, -.120, zz(145))
        f, g = (s * .150, .010, zz(140)), (s * .045, .130, zz(138))
        k = (s * .060, -.150, zz(148))
        collar.verts += [a, b, c, d, e, f, g, k]
        o = len(collar.verts) - 8
        for idx, paint in (((0, 1, 5, 6), "white"), ((1, 2, 5), "white"), ((2, 4, 5), "white"), ((2, 3, 4), "white"),
                           ((3, 7, 4), "white")):
            collar.face([o + i for i in idx], p[paint])
        m = len(collar.verts)
        collar.verts += [(s * .052, .070, zz(131)), (s * .064, -.040, zz(136)), (s * .058, -.100, zz(147))]
        for idx in ((1, 2, m - o + 1, m - o), (2, 3, m - o + 2, m - o + 1), (3, 7, m - o + 2)):
            collar.face([o + i for i in idx], p["blue"])

    sleeve = Part("SHIRT_SLEEVE_R", skin="chest>upper_arm_r")
    under = lambda pts, n: (p["blue"] if n[2] < -.3 else p["white"])(pts, n)
    cz = (zz(143) + zz(164)) / 2
    sleeve.loft([ring_x(.17, .070, .085, cz + .02, .01), ring_x(.27, .100, .090, cz, -.01),
                 ring_x(.36, .085, .080, cz + .01, -.035)], under, cap_end=p["blue"])

    skirt = Part("SKIRT", skin=Soft(SKIRT_SKIN, ("glutes_r", "glutes_l")))
    rows = [(257, .268, .185, .190), (245, .288, .195, .215), (232, .297, .198, .235), (219, .294, .192, .240),
            (206, .245, .170, .200), (196, .195, .142, .145), (190, .176, .132, .122)]
    skirt.loft([ring_z(zz(r), a, f, b, 14) for r, a, f, b in rows], p["skirt"], cap_start=p["skirt_dark"],
               cap_end=p["skirt_dark"])
    return [torso, collar, sleeve, sleeve.mirrored(), skirt]


def leg_parts(p) -> list[Part]:
    leg = Part("LEG_R", skin="upper_leg_r>lower_leg_r>foot_r")
    #      row, centre x, half, front, back, centre y
    rows = [(364, .125, .040, .072, .015, .050), (357, .125, .044, .050, .040, .060), (345, .125, .050, .052, .062, .050), (328, .126, .068, .062, .088, .035),
            (313, .127, .086, .070, .100, .020), (302, .125, .084, .074, .078, .008), (296, .124, .082, .082, .066, .0),
            (289, .124, .086, .082, .070, .0), (275, .130, .108, .125, .120, .0), (255, .138, .128, .150, .145, .0)]
    leg.loft([ring_z(zz(r), a, f, b, 8, cx, cy) for r, cx, a, f, b, cy in rows], p["leg"], cap_end=p["tights"])
    # Instep: from the ankle down into the shoe.
    ankle = zz(357)
    leg.loft([ring_along((0, .06, ankle), (0, -.15, .05), (.125, y, z), rx, ry, 8) for y, z, rx, ry in
              [(-.140, .055, .045, .020), (-.060, .110, .050, .045), (.040, ankle - .05, .040, .046)]], p["tights_dark"])

    shoe = Part("SHOE_R", skin="foot_r")
    kit.pump(shoe, .125, p["shoe"])
    return kit.pair(leg) + kit.pair(shoe)


def arm_parts(p) -> list[Part]:
    arm_z = (zz(141) + zz(170)) / 2
    sleeve = Part("COAT_SLEEVE_R", skin="upper_arm_r>lower_arm_r")
    #       x, radius z, radius y
    rows = [(.36, .165, .165), (.48, .148, .150), (.66, .143, .145), (.70, .143, .145), (.88, .148, .148),
            (.935, .205, .200), (1.00, .222, .215), (1.12, .222, .215), (1.185, .180, .175)]
    kit.wrapped_sleeve(sleeve, rows, arm_z, .01, p["sleeve_region"], p["lining"])

    # Buckle: a dark square frame on the front facet of the cuff, with the strap showing through.
    buckle = Part("BUCKLE_R", skin="lower_arm_r")
    y, zc = -.2085, arm_z + .035
    for half, dy, paint in ((.062, .0, "buckle"), (.040, -.006, "gold")):
        o = len(buckle.verts)
        buckle.verts += [(1.055 + sx * half, y + dy, zc + sz * half) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        buckle.face((o, o + 1, o + 2, o + 3), p[paint])

    hand = Part("HAND_R", skin="hand_r")
    kit.mitten(hand, 1.10, arm_z + .035, .34, p["skin"], p["skin_mid"])
    return kit.pair(sleeve) + kit.pair(buckle) + kit.pair(hand)


def coat_parts(p) -> list[Part]:
    """Coat worn off the shoulders: one sheet from front edge round the back, plus lining, lapels and collar."""
    #  height, front edge (x, y), side (x, y), back corner (x, y), back depth
    rows = [
        (.40, (.535, -.300), (.605, -.060), (.420, .330), .400, .50),
        (.72, (.500, -.265), (.560, -.050), (.375, .300), .360, .72),
        (1.08, (.462, -.243), (.510, -.040), (.342, .280), .335, 1.08),
        (1.35, (.425, -.220), (.460, -.030), (.310, .260), .310, 1.35),
        (1.80, (.352, -.190), (.372, -.010), (.250, .235), .285, 1.80),
        (1.98, (.335, -.190), (.372, .000), (.260, .190), .225, 1.98),
        (2.10, (.372, -.185), (.425, .010), (.300, .185), .215, 2.10),
        (2.335, (.395, -.110), (.420, .010), (.300, .165), .190, 2.335),
        (2.365, (.330, -.020), (.330, .040), (.220, .150), .175, 2.365),
    ]
    def ring(row):
        z, a, b, c, d, zb = row
        half = [(*a, z), ((a[0] + b[0]) / 2 + .012, (a[1] + b[1]) / 2, z), (*b, z),
                ((b[0] + c[0]) / 2 + .02, (b[1] + c[1]) / 2 + .02, (z + zb) / 2), (*c, zb)]
        return half + [(0.0, d, zb)] + [(-x, y, q) for x, y, q in reversed(half)]
    coat = kit.sheet(Part("COAT", skin=COAT_SKIN), [ring(r) for r in rows], p["coat"], p["lining"], edge=p["coat"])

    lapel = Part("LAPEL_R", skin=LAPEL_SKIN)
    # Big pointed lapel folded back over the front of the sleeve.
    edge = [(.385, -.125, 2.350), (.470, -.170, 2.330), (.655, -.185, 2.165), (.600, -.190, 2.115),
            (.372, -.215, 1.975), (.345, -.205, 1.950), (.368, -.200, 2.09), (.395, -.165, 2.20)]
    lapel.slab(edge, .012, p["coat"], p["coat_line"], shrink=.3)
    # Same shape, a little larger and behind: reads as the drawn line around the lapel.
    lapel.slab([(.45 + (x - .45) * 1.045, y + .006, 2.16 + (z - 2.16) * 1.045) for x, y, z in edge], .008,
               p["coat_line"], p["coat"], shrink=1)
    collar = Part("COAT_COLLAR", skin="chest")
    # Standing collar behind the neck that opens to a point at each side.
    top = [(.560, -.030, 2.462), (.420, .080, 2.480), (.210, .185, 2.490), (.0, .215, 2.495)]
    low = [(.430, -.060, 2.345), (.360, .060, 2.350), (.200, .150, 2.350), (.0, .170, 2.350)]
    both = lambda half: half + [(-x, y, z) for x, y, z in reversed(half[:-1])]
    t, l = both(top), both(low)
    collar.loft([l, t], p["coat"], closed=False)
    collar.loft([[(x, y - .012, z) for x, y, z in reversed(r)] for r in (l, t)], p["coat"], closed=False)
    return [coat, lapel, lapel.mirrored(), collar]


K = HEIGHT / UNITS
UNDER = ("SKIRT", "SHIRT_SLEEVE_R", "SHIRT_SLEEVE_L")   # worn below the coat: never seen from behind

# Joints in drawing units: right side only, the left is mirrored.
FACE = kit.Head([(27, 19), (38, 35), (54, 45.5), (80, 51), (136, 50.5), (158, 34), (170, 20), (182, 3)], h, unh, DRAWING, mid=86, nose=136,
                front=.172, back=.245, out=6, chin=12, unit=1 / 300)

SKELETON = Skeleton.humanoid(
    hips=(0, .02, 1.62), spine=(0, .02, 1.90), chest=(0, .02, 2.10), neck=(0, .02, 2.36), head=(0, .02, 2.50),
    top=(0, .02, 3.05), shoulder=(.20, .01, 2.24), elbow=(.68, .02, 2.21), wrist=(1.14, .0, 2.23), hand=(1.44, .0, 2.24),
    hip=(.13, .0, 1.50), knee=(.124, .0, .86), ankle=(.125, .05, .24), toe=(.125, -.22, .02), scale=K, head_radius=.27)
SKELETON.chain("tail", "head", [(0, .13, 2.96), (0, .40, 2.99), (0, .465, 2.50), (0, .53, 1.74)], "hair")
SKELETON.add("hair_r", "head", (.17, -.10, 2.86), (.17, -.19, 2.30), SPRINGS["hair"].but(stiffness=5, limit=18, damping=.8, wind=.5), mirror=True)
SKELETON.add("coat_front_r", "hips", (.36, -.19, 1.80), (.45, -.25, 1.08), "cloth", mirror=True, clear="front")
SKELETON.add("coat_back_r", "hips", (.20, .20, 1.80), (.30, .28, 1.08), "cloth", mirror=True, clear="back")
SKELETON.add("coat_front_tip_r", "coat_front_r", (.45, -.25, 1.08), (.53, -.30, .40), "cloth", mirror=True, clear="front")
SKELETON.add("coat_back_tip_r", "coat_back_r", (.30, .28, 1.08), (.40, .36, .45), "cloth", mirror=True, clear="back")
SKELETON.add("bust_r", "chest", (.12, -.06, 2.10), (.12, -.24, 2.08), "bust", mirror=True)
SKELETON.add("glutes_r", "hips", (.13, .06, 1.60), (.13, .23, 1.54), "glutes", mirror=True)
SKELETON.stand(curve={"ankle": 0, "calf": 0, "knee": 0, "thigh": 0, "bust": .007})   # the legs were drawn with their own bend

SKIRT_SKIN = panels("hips", {"upper_leg_r": (.15, 0), "upper_leg_l": (-.15, 0)}, top=1.62 * K, bottom=1.27 * K, amount=.75,
                    scale=K)
COAT_LOWER = panels("hips", {"coat_front_r": (.55, -.28), "coat_back_r": (.30, .40), "coat_back_l": (-.30, .40),
                             "coat_front_l": (-.55, -.28)}, top=1.80 * K, bottom=1.30 * K, scale=K, knee=1.08 * K)


TORSO_SKIN = Soft("hips>spine>chest>neck", ("bust_r", "bust_l"))


def COAT_SKIN(p):
    """Below the waist the coat swings on its own bones; at the shoulders it follows the arms a little."""
    if p[2] < 1.80 * K:
        return COAT_LOWER(p)
    weights = SKELETON.chain_weights("hips>spine>chest", p)
    side = "upper_arm_r" if p[0] > 0 else "upper_arm_l"
    return blend(weights, {side: 1.0}, .45 * min(max((abs(p[0]) / K - .30) / .12, 0), 1) * min(max((p[2] / K - 1.95) / .15, 0), 1))


def LAPEL_SKIN(p):
    return blend({"chest": 1.0}, {"upper_arm_r": 1.0}, min(max((p[0] / K - .33) / .22, 0), 1))


def build():
    """Returns (parts, atlases). Parts are in metres, feet on z = 0."""
    atlases, p, home = build_textures()
    parts = head_parts(p, home) + hair_parts(p) + torso_parts(p) + leg_parts(p) + arm_parts(p) + coat_parts(p)
    kit.scale(parts, K)
    return SKELETON.bend(parts), atlases
