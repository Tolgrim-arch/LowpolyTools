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
BODY = Body(height=1.55, head=1.28, neck=.95, legs=.92, shoulders=.95, waist=1.08, hips=.84, bust=1)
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
                              lambda x, y, s: .012 + .022 * max(0, 1 - abs(y - 292) / 50) * min(1, (532 - s) / 40), BODY.draw(knit, sleeve), p["knit_dark"]))
    parts.append(BODY.garment("TROUSERS", trousers, .007,
                              BODY.two_tone(p["denim"], p["denim_dark"]), p["denim_dark"]))
    parts += kit.pair(kit.sneaker(Part("SHOE_R", skin="foot_r"), BODY.at(25, 730, 450)[0], p["shoe"], p["sole"], .46))

    # Hair, in the pixels of the face: x from the middle, y down, depth to the front.
    at, unit = BODY.to_space, BODY.unit * BODY.head
    parts.append(BODY.hair("HAIR_CAP", FACE, [lambda x, y, d: 128 - y + max(0, 8 - d), lambda x, y, d: 84 - y + max(0, 30 - d) * 3],
                           lambda x, y, d: 6 * unit, p["hair"], p["hair"]))
    tones = p["hair"], p["hair_mid"], p["hair_dark"]
    # Fringe: (x, row) of notches and tips, on the skin.
    on = lambda x, y, lift: at(x, y, FACE.depth(x, y) + lift)
    notches = [(-49, 112), (-33, 92), (-13, 90), (6, 87), (25, 91), (49, 112)]
    parts.append(kit.locks(Part("HAIR_FRINGE", skin="head"), [on(x * 1.04, 80, 8) for x, _ in notches], [on(x, y, 6) for x, y in notches],
                           [on(x, y, 7) for x, y in ((-43, 120), (-25, 101), (-3, 110), (14, 98), (40, 117))], *tones))
    # Bob: one curtain round the head from temple to temple. Angles from the front; the first and last locks frame the face.
    def ring(angle, y, x, d):
        a = math.radians(angle)
        return at(math.sin(a) * x, y, math.cos(a) * d - 3)
    half = [62, 92, 120, 150]
    angles = half + [360 - a for a in reversed(half)]
    low = [(70, 170), (101, 158), (132, 160), (180, 163), (228, 160), (259, 158), (290, 170)]
    def swing(q):   # fixed at the root, loose at the tips, and shared at the nape
        y = BODY.from_space(q)[1]
        loose, right = min(max((y - 104) / 50, 0), 1), min(max(.5 + q[0] / (40 * unit), 0), 1)
        return {"head": 1 - loose, "bob_r": loose * right, "bob_l": loose * (1 - right)}
    parts.append(kit.locks(Part("HAIR_BOB", skin=swing), [ring(a, 84, 53, 58) for a in angles], [ring(a, 144, 54, 60) for a in angles],
                           [ring(a, y, 52, 59) for a, y in low], *tones))
    return parts, {"body": atlas} | faces
