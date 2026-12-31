"""Character from the project's reference sheet (long magenta hair, trench coat).

Traced from the reference: 1 unit = 100 px of its front view. Head shapes and the face are traced from the
close-up, in its own pixels, and converted by h(). build() scales everything to HEIGHT metres.
"""
from __future__ import annotations

import math

from ..expressions import EYES, MOUTHS, draw_eyes, draw_mouth
from ..geometry import Part, ring_along, ring_x, ring_z
from ..painting import Atlas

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


# Head: (close-up row, half width px, centre x px, front depth, back depth)
HEAD = [(181, 9, 87, .150, .02), (174, 23, 87, .158, .04), (164, 36, 86.5, .160, .08), (150, 46, 85.5, .165, .13),
        (134, 49, 85, .170, .17), (108, 50, 85, .172, .19), (80, 49, 85, .165, .19), (52, 42, 85, .120, .17),
        (34, 26, 85, .050, .11)]


def face_depth(cx: float, cy: float) -> float:
    """Front depth of the head at a close-up pixel (matches the ring shape closely enough to float planes)."""
    rows = sorted(HEAD)
    cy = min(max(cy, rows[0][0]), rows[-1][0])
    for a, b in zip(rows, rows[1:]):
        if a[0] <= cy <= b[0]:
            t = (cy - a[0]) / (b[0] - a[0])
            half, mid, front = (a[i] + (b[i] - a[i]) * t for i in (1, 2, 3))
            u = min(abs(cx - mid) / half, 1.0)
            return front * (1 - u ** 2.6) ** (1 / 2.6)
    return 0.0


def build_textures():
    body = Atlas((1024, 1024), C["coat"])
    p = {name: body.swatch(colour) for name, colour in C.items()}

    # Head, in close-up pixels: hair shadow over the forehead and the nose mark.
    r = body.region((0, 0, 330, 420), (30, 20, 140, 190), C["skin"])
    r.poly([(30, 20), (140, 20), (140, 121), (100, 121), (92, 123), (74, 123), (56, 119), (36, 124), (30, 124)],
           C["skin_mid"])
    r.poly([(84, 143.6), (90, 143.6), (90, 145.6), (84, 145.6)], C["skin_dark"])
    p["head"] = r.project(unh, lambda pts, n: p["skin" if max(q[2] for q in pts) < 2.86 else "hair_dark"](pts, n))

    # Torso, in front-view pixels: neck shadow, open V, white over blue, placket and folds.
    r = body.region((340, 0, 680, 420), (270, 126, 354, 196), C["white"])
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
    r = body.region((690, 0, 1010, 420), (280, 188, 346, 262), C["skirt"])
    r.poly([(280, 188), (346, 188), (346, 194.5), (280, 194.5)], C["skirt_dark"])
    r.poly([(320, 197), (325, 197), (328, 222), (325, 234), (327.5, 262), (323.5, 262), (321, 234), (323.5, 222)],
           C["shine"])
    r.poly([(320, 189.5), (328, 189.5), (328.5, 193), (320.5, 193)], C["skirt"])
    r.poly([(337.5, 240), (339.5, 262), (335.5, 262)], C["slit"])
    r.line([(295, 196), (290, 207)], C["skirt_dark"], .7)
    r.line([(332, 196), (337, 209)], C["skirt_dark"], .7)
    p["skirt"] = r.project(lambda q: (q[0] * 100 + 312, row(q[2])), p["skirt"])

    # Leg, one drawing for both: knee mark, shaded instep. x is relative to the leg.
    r = body.region((0, 430, 160, 920), (-16, 250, 16, 385), C["tights"])
    r.poly([(-16, 385), (-16, 352), (-5, 352), (0, 364), (5, 352), (16, 352), (16, 385)], C["tights_dark"])
    r.poly([(-1.2, 295.5), (0, 294.5), (1.0, 296), (.4, 299), (-.8, 298.5)], C["knee"])
    p["leg"] = r.project(lambda q: ((abs(q[0]) - .125) * 100, row(q[2])), p["tights"])

    # Sleeve: u along the arm, v around it. Rows: 0 front, 2 top, 4 back, 6 underside (8 facets).
    r = body.region((170, 430, 680, 920), (38, -.5, 120, 7.5), C["coat"])
    r.poly([(38, 5.02), (120, 5.02), (120, 6.98), (38, 6.98)], C["coat_dark"])
    r.poly([(90, 5.0), (93, 4.0), (95, 5.0)], C["coat_dark"])
    r.poly([(90, 7.0), (93, 7.4), (95, 7.0)], C["coat_dark"])
    r.poly([(102, -.5), (109, -.5), (109, 7.5), (102, 7.5)], C["gold"])
    r.poly([(102, 5.02), (109, 5.02), (109, 5.5), (102, 5.5)], C["coat_dark"])
    r.poly([(102, 6.4), (109, 6.4), (109, 6.98), (102, 6.98)], C["coat_dark"])
    r.line([(92, -.5), (92.6, .5), (92, 1.4)], C["coat_line"], .5)
    p["sleeve_region"] = r

    # Coat front panels, in front-view pixels.
    r = body.region((690, 430, 1010, 920), (340, 126, 392, 352), C["coat"])
    p["coat"] = r.project(lambda q: (abs(q[0]) * 100 + 312, row(q[2])), p["coat"])
    p["_coat_region"] = r

    eyes = Atlas((1024, 1024))
    for i, name in enumerate(EYES):
        x, y = (i % 2) * 512, (i // 2) * 320
        draw_eyes(eyes.region((x, y, x + 512, y + 320), EYE_BOX), name)
    mouth = Atlas((1024, 512))
    for i, name in enumerate(MOUTHS):
        x, y = (i % 4) * 256, (i // 4) * 256
        draw_mouth(mouth.region((x, y, x + 256, y + 256), MOUTH_BOX), name)
    return {"body": body, "eyes": eyes, "mouth": mouth}, p


EYE_BOX = (34, 80, 136, 140)      # close-up pixels covered by the eye plane
MOUTH_BOX = (62, 134, 112, 178)   # and by the mouth plane


def row(z: float) -> float:
    """Inverse of zz()."""
    for (a, a2), (b, b2) in zip(BODY_Z, BODY_Z[1:]):
        if z <= b2:
            return 375 - 100 * (a + (b - a) * (z - a2) / (b2 - a2))
    return 375 - 100 * z


def face_plane(name: str, atlas: Atlas, cell, box, lift: float, columns: int, rows: int) -> Part:
    """Curved plane that follows the face. Its UVs cover cell 0; expressions are offsets of one cell."""
    region = atlas.region(cell, box)
    part = Part(name, name.lower(), "head")
    l, t, r, b = box
    rings = []
    for j in range(rows + 1):
        cy = b + (t - b) * j / rows
        rings.append([h(l + (r - l) * i / columns, cy, face_depth(l + (r - l) * i / columns, cy) + lift)
                      for i in range(columns + 1)])
    return part.loft(rings, region.project(unh), closed=False)


def head_parts(p, atlases) -> list[Part]:
    head = Part("HEAD", bone="head")
    rings = []
    for cy, half, mid, front, back in HEAD:
        pts = []
        for i in range(14):
            a = 2 * math.pi * (i + .5) / 14 - math.pi / 2
            c, s = math.cos(a), math.sin(a)
            k = 2 / 2.6
            x = mid + half * math.copysign(abs(c) ** k, c)
            pts.append(h(x, cy, -math.copysign(abs(s) ** k, s) * (front if s < 0 else back)))
        rings.append(pts)
    head.loft(rings, p["head"], cap_start=p["skin"], cap_end=p["hair_dark"])
    for s in (-1, 1):   # ears
        x = 85 + s * 49
        ear = [h(x - s * 4, 113, -.005), h(x + s * 20, 104, -.045), h(x + s * 20, 117, -.05), h(x - s * 2, 136, -.01)]
        head.slab(ear, .03, p["skin"], p["skin_mid"])

    eyes = face_plane("EYES", atlases["eyes"], (0, 0, 512, 320), EYE_BOX, .010, 8, 3)
    mouth = face_plane("MOUTH", atlases["mouth"], (0, 0, 256, 256), MOUTH_BOX, .008, 4, 3)
    return [head, eyes, mouth]


def hair_parts(p) -> list[Part]:
    hair, dark, side = Part("HAIR_CAP", bone="head"), p["hair_dark"], p["hair_line"]
    light = p["hair"]
    # Skull cap: rings from the hairline to the nape, each a half loop over the head.
    #        y,   top z, half width, side bottom z
    arcs = [(-.150, 2.935, .160, 2.870), (-.080, 3.000, .200, 2.800), (.030, 3.040, .222, 2.765),
            (.095, 3.030, .212, 2.650), (.200, 2.950, .150, 2.560), (.245, 2.820, .090, 2.560)]
    rings = []
    for y, top, half, low in arcs:
        ring = []
        for i in range(9):
            a = math.pi * (8 - i) / 8
            ring.append((half * math.copysign(abs(math.cos(a)) ** .8, math.cos(a)), y, low + (top - low) * math.sin(a) ** .8))
        rings.append(ring)
    hair.loft(rings, lambda pts, n: (dark if n[2] < -.1 else light)(pts, n), closed=False, cap_end=light)

    fringe = Part("HAIR_FRINGE", bone="head")
    # Dark underside between the two front blocks, and the light V that folds over it.
    fringe.slab([h(40, 24, .150), h(70, 34, .160), h(100, 22, .150), h(100, 63, .172), h(76, 70, .178), h(40, 62, .172)],
                .03, dark, dark)
    fringe.slab([h(39, 20, .165), h(56, 9, .11), h(84, 8, .11), h(101, 14, .165), h(98, 23, .195), h(71, 57, .222),
                 h(42, 23, .195)], .025, light, light)

    left = Part("HAIR_LOCK_L", bone="hair_l")
    left.slab([h(41, 17, .165), h(16, 50, .10), h(0, 70, .06), h(9, 100, .07), h(17, 145, .085), h(16, 195, .125),
               h(9, 215, .16), h(11, 228, .18), h(19, 233, .19), h(29, 218, .20), h(34, 196, .165), h(34, 178, .14),
               h(33, 150, .13), h(38, 110, .165), h(43, 75, .195), h(43, 40, .20)], .055, light, side)
    left.slab([h(28, 216, .195), h(36, 230, .20), h(22, 249, .20), h(20, 231, .185)], .035, dark, dark)

    right = Part("HAIR_LOCK_R", bone="hair_r")
    right.slab([h(102, 5, .165), h(138, 48, .10), h(161, 74, .05), h(155, 105, .06), h(146, 135, .07), h(142, 168, .09),
                h(138, 192, .13), h(137, 203, .16), h(159, 219, .18), h(141, 223, .20), h(119, 209, .21),
                h(123, 195, .18), h(128, 178, .15), h(131, 150, .13), h(128, 120, .165), h(125, 85, .19), h(121, 57, .20),
                h(113, 92, .205), h(101, 111, .205), h(86, 133, .205), h(92, 107, .208), h(97, 85, .21), h(97, 24, .20)],
               .055, light, side)
    right.slab([h(141, 220, .195), h(160, 225, .19), h(140, 238, .205), h(133, 257, .20), h(125, 238, .215)], .035,
               dark, dark)

    # Drawn line where each front block meets the cap.
    for lock, (a, b) in ((left, ((41, 17), (14, 52))), (right, ((102, 5), (139, 49)))):
        s = 1 if lock is right else -1
        lock.slab([h(*a, .172), h(a[0] + s * 1.5, a[1], .172), h(b[0] + s * 1.5, b[1], .11), h(b[0] - s * .8, b[1] + 1, .11)],
                  .02, side, side, shrink=1)

    # High ponytail: out of a dark tie, up to a point, then a long fall behind the coat.
    tail = Part("HAIR_TAIL", bone="tail")
    spine = [(.130, 2.960, .060, .060), (.200, 3.030, .085, .075), (.310, 3.065, .110, .110), (.405, 2.985, .125, .090),
             (.450, 2.820, .125, .065), (.465, 2.550, .115, .055), (.455, 2.200, .095, .050), (.480, 1.900, .070, .035),
             (.530, 1.740, .004, .004)]
    rings = []
    for i, (y, z, rx, ry) in enumerate(spine):
        a, b = spine[max(i - 1, 0)], spine[min(i + 1, len(spine) - 1)]
        rings.append(ring_along((0, a[0], a[1]), (0, b[0], b[1]), (0, y, z), rx, ry, 6))
    inner = lambda pts, n: (dark if n[1] < -.25 and sum(q[2] for q in pts) / len(pts) < 3.02 else light)(pts, n)
    tail.loft(rings, inner, cap_start=dark)
    return [hair, fringe, left, right, tail]


def torso_parts(p) -> list[Part]:
    torso = Part("TORSO", bone="spine")
    #      row, half, front, back
    rows = [(194, .172, .125, .115), (187, .192, .150, .125), (180, .205, .185, .125), (171, .252, .250, .130),
            (163, .262, .262, .135), (154, .252, .225, .140), (146, .230, .150, .135), (141, .165, .105, .115),
            (138, .075, .072, .080)]
    torso.loft([ring_z(zz(r), a, f, b, 14) for r, a, f, b in rows], p["torso"], cap_end=p["skin_dark"])
    torso.loft([ring_z(zz(142), .066, .066, .066, 8, cy=.0), ring_z(zz(124), .056, .058, .058, 8, cy=.02)],
               p["skin_dark"])
    # Collar: blue inside, white flaps that open over the chest.
    collar = Part("COLLAR", bone="spine")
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

    sleeve = Part("SHIRT_SLEEVE_R", bone="upper_arm_r")
    under = lambda pts, n: (p["blue"] if n[2] < -.3 else p["white"])(pts, n)
    cz = (zz(143) + zz(164)) / 2
    sleeve.loft([ring_x(.17, .070, .085, cz + .02, .01), ring_x(.27, .100, .105, cz, .01),
                 ring_x(.42, .105, .110, cz, .01)], under, cap_end=p["blue"])

    skirt = Part("SKIRT", bone="hips")
    rows = [(257, .268, .185, .190), (245, .288, .195, .215), (232, .297, .198, .235), (219, .294, .192, .240),
            (206, .245, .170, .200), (196, .195, .142, .145), (190, .176, .132, .122)]
    skirt.loft([ring_z(zz(r), a, f, b, 14) for r, a, f, b in rows], p["skirt"], cap_start=p["skirt_dark"],
               cap_end=p["skirt_dark"])
    return [torso, collar, sleeve, sleeve.mirrored("SHIRT_SLEEVE_L", "upper_arm_l"), skirt]


def leg_parts(p) -> list[Part]:
    leg = Part("LEG_R", bone="leg_r")
    #      row, centre x, half, front, back, centre y
    rows = [(364, .125, .040, .072, .015, .050), (357, .125, .044, .050, .040, .060), (345, .125, .050, .052, .062, .050), (328, .126, .068, .062, .088, .035),
            (313, .127, .086, .070, .100, .020), (302, .125, .084, .074, .078, .008), (296, .124, .082, .082, .066, .0),
            (289, .124, .086, .082, .070, .0), (275, .130, .108, .100, .098, .0), (255, .138, .128, .125, .130, .0)]
    leg.loft([ring_z(zz(r), a, f, b, 8, cx, cy) for r, cx, a, f, b, cy in rows], p["leg"], cap_end=p["tights"])
    # Instep: from the ankle down into the shoe.
    ankle = zz(357)
    leg.loft([ring_along((0, .06, ankle), (0, -.15, .05), (.125, y, z), rx, ry, 8) for y, z, rx, ry in
              [(-.140, .055, .045, .020), (-.060, .110, .050, .045), (.040, ankle - .05, .040, .046)]], p["tights_dark"])

    shoe = Part("SHOE_R", bone="foot_r")
    # Side profile of a pump: (y, sole z, top z, half width), toe to heel counter.
    prof = [(-.265, .000, .020, .022), (-.225, .000, .050, .048), (-.150, .000, .078, .062), (-.080, .020, .075, .058),
            (.000, .080, .130, .050), (.070, .125, .215, .048), (.105, .150, .260, .030)]
    rings = []
    for y, lo, hi, w in reversed(prof):
        rings.append([(.125 - w, y, lo), (.125 + w, y, lo), (.125 + w, y, (lo + hi * 2) / 3), (.125 + w * .55, y, hi),
                      (.125 - w * .55, y, hi), (.125 - w, y, (lo + hi * 2) / 3)])
    shoe.loft(rings, p["shoe"], cap_start=p["shoe"], cap_end=p["shoe"])
    shoe.loft([[(.125 + sx * w, y + sy * w, z) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
               for w, y, z in ((.014, .100, .0), (.017, .098, .08), (.036, .075, .165))], p["shoe"],
              cap_start=p["shoe"])
    return [leg, leg.mirrored("LEG_L", "leg_l"), shoe, shoe.mirrored("SHOE_L", "foot_l")]


def arm_parts(p) -> list[Part]:
    region = p["sleeve_region"]
    arm_z = (zz(141) + zz(170)) / 2
    sleeve = Part("COAT_SLEEVE_R", bone="lower_arm_r")
    #       x, radius z, radius y
    rows = [(.36, .165, .165), (.48, .148, .150), (.66, .143, .145), (.70, .143, .145), (.88, .148, .148),
            (.935, .205, .200), (1.00, .222, .215), (1.12, .222, .215), (1.185, .180, .175)]
    n = 8
    rings = [ring_x(x, rz, ry, arm_z, .01, n) for x, rz, ry in rows]
    base = 0
    sleeve.verts = [q for ring in rings for q in ring]
    for r in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % n
            idx = (base + r * n + i, base + r * n + j, base + (r + 1) * n + j, base + (r + 1) * n + i)
            # Facet i spans angles i+.5 .. i+1.5 (45 degrees each) from +Y (back). Facet 3 is the front.
            v = (3 - i) % 8 - .5
            v = v if v < 7 else -.5
            xs = [rows[r][0], rows[r][0], rows[r + 1][0], rows[r + 1][0]]
            top = {3: 0, 2: 1, 1: 2, 0: 3, 7: 4, 6: 5, 5: 6, 4: 7}[i]
            sleeve.faces.append(idx)
            sleeve.uvs.append([region.uv(x * 100, top + dv) for x, dv in zip(xs, (.49, -.49, -.49, .49))])
    # Inside of the cuff.
    sleeve.loft([rings[-1], ring_x(1.12, .15, .145, arm_z, .01, n)], p["lining"], cap_end=p["lining"])

    # Buckle: a dark square frame on the front facet of the cuff, with the strap showing through.
    buckle = Part("BUCKLE_R", bone="lower_arm_r")
    y, zc = -.2085, arm_z + .035
    for half, dy, paint in ((.062, .0, "buckle"), (.040, -.006, "gold")):
        o = len(buckle.verts)
        buckle.verts += [(1.055 + sx * half, y + dy, zc + sz * half) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        buckle.face((o, o + 1, o + 2, o + 3), p[paint])

    hand = Part("HAND_R", bone="hand_r")
    skin = lambda pts, nn: (p["skin_mid"] if nn[2] < -.5 else p["skin"])(pts, nn)
    z = arm_z + .035
    hand.loft([ring_x(x, rz, ry, z + dz, .0, 6) for x, rz, ry, dz in
               [(1.10, .038, .050, -.01), (1.19, .040, .066, -.005), (1.27, .036, .070, .0), (1.38, .026, .052, .004),
                (1.44, .010, .024, .004)]], skin, cap_end=skin)
    hand.loft([[(x + dx * w, y + dy * w, zt + dx * w * .5) for dx, dy in ((-1, 0), (0, -1), (1, 0), (0, 1))]
               for x, y, zt, w in ((1.19, -.050, z - .01, .034), (1.235, -.080, z - .075, .028),
                                   (1.275, -.095, z - .135, .012))], skin, cap_end=skin)
    out = [sleeve, buckle, hand]
    return out + [q.mirrored(q.name[:-1] + "L", q.bone[:-1] + "l") for q in out]


def coat_parts(p) -> list[Part]:
    """Coat worn off the shoulders: one sheet from front edge round the back, plus lining, lapels and collar."""
    #  height, front edge (x, y), side (x, y), back corner (x, y), back depth
    rows = [
        (.40, (.535, -.300), (.605, -.060), (.420, .330), .400, .50),
        (.80, (.500, -.265), (.560, -.050), (.375, .300), .360, .80),
        (1.35, (.425, -.220), (.460, -.030), (.310, .260), .310, 1.35),
        (1.80, (.352, -.190), (.372, -.010), (.250, .200), .240, 1.80),
        (1.98, (.335, -.190), (.372, .000), (.260, .190), .225, 1.98),
        (2.10, (.372, -.185), (.425, .010), (.300, .185), .215, 2.10),
        (2.335, (.395, -.110), (.420, .010), (.300, .165), .190, 2.335),
        (2.365, (.330, -.020), (.330, .040), (.220, .150), .175, 2.365),
    ]
    def ring(i, inset=0.0):
        z, a, b, c, d, zb = rows[i]
        k = 1 - inset
        half = [(a[0] * (1 - inset * .3), a[1] * k, z), ((a[0] + b[0]) / 2 + .012 - inset * .3, (a[1] + b[1]) / 2, z),
                (b[0] - inset * .3, b[1], z), ((b[0] + c[0]) / 2 + .02 - inset * .25, (b[1] + c[1]) / 2 + .02 - inset * .2, (z + zb) / 2),
                (c[0], c[1] - inset * .3, zb)]
        mid = [(0.0, d - inset * .3, zb)]
        return half + mid + [(-x, y, q) for x, y, q in reversed(half)]
    coat = Part("COAT", bone="spine")
    outer, inner = [ring(i) for i in range(len(rows))], [ring(i, .06) for i in range(len(rows))]
    coat.loft(outer, p["coat"], closed=False)
    coat.loft([list(reversed(r)) for r in inner], p["lining"], closed=False)
    for ends in (0, -1):   # visible thickness along the front edges
        strip = [[outer[i][ends], inner[i][ends]] for i in range(len(rows))]
        coat.loft(strip if ends else [list(reversed(s)) for s in strip], p["coat"], closed=False)
    coat.loft([outer[0][::-1], inner[0][::-1]], p["coat"], closed=False)

    lapel = Part("LAPEL_R", bone="spine")
    # Big pointed lapel folded back over the front of the sleeve.
    edge = [(.385, -.125, 2.350), (.470, -.170, 2.330), (.655, -.185, 2.165), (.600, -.190, 2.115),
            (.372, -.215, 1.975), (.345, -.205, 1.950), (.368, -.200, 2.09), (.395, -.165, 2.20)]
    lapel.slab(edge, .012, p["coat"], p["coat_line"], shrink=.3)
    # Same shape, a little larger and behind: reads as the drawn line around the lapel.
    lapel.slab([(.45 + (x - .45) * 1.045, y + .006, 2.16 + (z - 2.16) * 1.045) for x, y, z in edge], .008,
               p["coat_line"], p["coat_line"], shrink=1)
    collar = Part("COAT_COLLAR", bone="spine")
    # Standing collar behind the neck that opens to a point at each side.
    top = [(.560, -.030, 2.462), (.420, .080, 2.480), (.210, .185, 2.490), (.0, .215, 2.495)]
    low = [(.430, -.060, 2.345), (.360, .060, 2.350), (.200, .150, 2.350), (.0, .170, 2.350)]
    both = lambda half: half + [(-x, y, z) for x, y, z in reversed(half[:-1])]
    t, l = both(top), both(low)
    collar.loft([l, t], p["coat"], closed=False)
    collar.loft([[(x, y - .012, z) for x, y, z in reversed(r)] for r in (l, t)], p["coat"], closed=False)
    return [coat, lapel, lapel.mirrored("LAPEL_L", "spine"), collar]


def build():
    """Returns (parts, atlases). Parts are in metres, feet on z = 0."""
    atlases, p = build_textures()
    parts = head_parts(p, atlases) + hair_parts(p) + torso_parts(p) + leg_parts(p) + arm_parts(p) + coat_parts(p)
    k = HEIGHT / UNITS
    for part in parts:
        part.verts = [(x * k, y * k, z * k) for x, y, z in part.verts]
    return parts, atlases
