"""Original character made from the shared female body: proportions, hair and clothes, and nothing else.

Copy this file to make another one. Everything is in the pixels of `body.py`: see the rows listed in `Body.draw`.
"""
from __future__ import annotations

import math

from .. import kit
from ..body import Body
from ..expressions import FaceDrawing
from ..geometry import Part
from ..painting import Atlas

NAME = "lia"
TRIANGLE_LIMIT = 2000
BODY = Body(height=1.55, head=1.28, neck=.95, legs=.92, shoulders=.95, waist=1.08, hips=.84, bust=.7)
HEIGHT = BODY.height
REFERENCE_VIEWS = []

C = dict(skin=(250, 222, 202), skin_mid=(232, 186, 168), cloth=(150, 158, 178), cloth_dark=(116, 122, 146), trim=(226, 228, 234),
         hair=(196, 132, 104), hair_mid=(178, 114, 92), hair_dark=(146, 90, 80), knit=(236, 222, 196), knit_dark=(206, 184, 160), stripe=(126, 160, 152),
         denim=(98, 112, 146), denim_dark=(74, 84, 116), shoe=(206, 116, 104), sole=(244, 240, 230))
C = {k: v + (255,) for k, v in C.items()}

DRAWING = FaceDrawing.anime(centre=(0, 118), spacing=38, width=24, height=27, mouth=(0, 146), mouth_size=.7, iris=(112, 150, 132, 255),
                            pupil_colour=(50, 74, 70, 255), ink=(84, 50, 56, 255))
FACE = BODY.face(DRAWING)
SKELETON = BODY.skeleton(head_radius=78)
SKELETON.add("bob_r", "head", BODY.to_space(40, 100, -14), BODY.to_space(46, 170, -18), "hair", mirror=True)


def build():
    atlas = Atlas((1024, 1024), C["skin"])
    p = {name: atlas.swatch(colour) for name, colour in C.items()}
    faces, home = DRAWING.atlases()
    sweater = [lambda x, y, s: 346 - y, lambda x, y, s: y - 183 + x * .1, lambda x, y, s: 222 - x]
    trousers = [lambda x, y, s: y - 320, lambda x, y, s: 672 - y]
    parts = BODY.mesh(BODY.paint(atlas, C), feet=False, under=[sweater, trousers]) + BODY.head_parts(FACE, atlas, home, C, ears=False)   # under the hair

    # Clothes: cut from the body, a little larger.
    knit = atlas.region((620, 620, 1000, 960), (-95, 172, 95, 372), C["knit"])
    for y in (232, 250):
        knit.rect(-95, y, 95, y + 9, C["stripe"])
    knit.rect(-95, 335, 95, 372, C["knit_dark"])
    sleeve = BODY.two_tone(p["knit"], p["knit_dark"])
    parts.append(BODY.garment("SWEATER", sweater,
                              lambda x, y, s: .012 + .022 * max(0, 1 - abs(y - 292) / 50), BODY.draw(knit, sleeve), p["knit_dark"]))
    parts.append(BODY.garment("TROUSERS", trousers, .007,
                              BODY.two_tone(p["denim"], p["denim_dark"]), p["denim_dark"]))
    parts += kit.pair(kit.sneaker(Part("SHOE_R", skin="foot_r"), BODY.at(25, 730, 450)[0], p["shoe"], p["sole"], .46))

    # Hair, in the pixels of the face: x from the middle, y down, depth to the front.
    at, unit = BODY.to_space, BODY.unit * BODY.head
    parts.append(BODY.hair("HAIR_CAP", FACE, [lambda x, y, d: 140 - y, lambda x, y, d: 84 - y + max(0, 34 - d) * 3],
                           lambda x, y, d: (6 + max(0, y - 70) * .10) * unit, p["hair"],
                           lambda pts, n: p["hair" if BODY.from_space(pts[0])[1] < 92 else "hair_dark"](pts, n)))
    fringe = Part("HAIR_FRINGE", skin="head")
    lock = lambda part, a, b, w, d, tone: kit.spike(part, at(*a), at(*b), w * unit, d * unit, p[tone], p["hair_dark"])
    for x, tip, low, wide, tone in ((-36, -45, 116, 9, "hair_mid"), (36, 45, 116, 9, "hair_mid"), (-22, -27, 108, 11, "hair"),
                                    (24, 28, 106, 11, "hair"), (-7, -9, 111, 11, "hair_mid"), (9, 7, 104, 10, "hair")):
        lock(fringe, (x * .9, 74, FACE.depth(x * .9, 84) - 2), (tip, low, FACE.depth(tip, low) + 5), wide, 8, tone)
    parts.append(fringe)
    side = Part("HAIR_SIDE_R", skin="bob_r")
    for i, (angle, low) in enumerate(((72, 156), (95, 153), (118, 148), (140, 156), (163, 152))):   # from the temple to the nape
        s, c = math.sin(math.radians(angle)), math.cos(math.radians(angle))
        lock(side, (s * 42, 84, c * 46), (s * 49, low, c * 58), 9 + 7 * abs(c), 9 + 7 * s, "hair_mid" if i % 2 else "hair")
    parts += kit.pair(side)
    return parts, {"body": atlas} | faces
