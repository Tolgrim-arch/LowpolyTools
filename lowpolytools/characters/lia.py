"""Original character made from the shared female body: proportions, hair and clothes, and nothing else.

Copy this file to make another one. Everything is in the pixels of `body.py`: see the rows listed in `Body.draw`.
"""
from __future__ import annotations

from .. import kit
from ..body import DOT, Body
from ..expressions import PixelFace
from ..geometry import Part
from ..painting import Atlas

NAME = "lia"
TRIANGLE_LIMIT = 2000
BODY = Body(height=1.55, head=1.28, neck=.95, legs=.92, shoulders=.95, waist=1.08, hips=.84, bust=1)
HEIGHT = BODY.height
REFERENCE_VIEWS = []

C = dict(skin=(250, 222, 202), skin_mid=(232, 186, 168), blush=(246, 196, 182), cloth=(150, 158, 178), cloth_dark=(116, 122, 146), trim=(226, 228, 234),
         hair=(196, 132, 104), hair_light=(212, 150, 118), hair_mid=(178, 114, 92), hair_dark=(146, 90, 80), knit=(236, 222, 196), knit_dark=(206, 184, 160), stripe=(126, 160, 152),
         denim=(98, 112, 146), denim_dark=(74, 84, 116), shoe=(206, 116, 104), sole=(244, 240, 230))
C = {k: v + (255,) for k, v in C.items()}

DRAWING = PixelFace.anime((0, 117.5), DOT, mouth=147.5, ink=(84, 50, 56, 255),
                          iris=((48, 84, 78, 255), (98, 146, 122, 255), (160, 198, 160, 255), (36, 54, 54, 255)))
FACE = BODY.face(DRAWING, back=53, nape=.93, neck=.6)
SKELETON = BODY.skeleton(head_radius=78)
SKELETON.add("bob_r", "head", BODY.to_space(40, 100, -14), BODY.to_space(46, 170, -18), "hair", mirror=True)


def build():
    atlas = Atlas((608, 452), C["skin"])
    p = {name: atlas.swatch(colour) for name, colour in C.items()}
    faces, home = DRAWING.atlases()
    sweater = [lambda x, y, s: 346 - y, lambda x, y, s: y - 183 + x * .1, lambda x, y, s: 222 - x]
    trousers = [lambda x, y, s: y - 320, lambda x, y, s: 672 - y]
    parts = BODY.mesh(BODY.paint(atlas, C), feet=False, under=[sweater, trousers]) + BODY.head_parts(FACE, atlas, home, C, ears=False)

    # Clothes: cut from the body, a little larger.
    knit = atlas.room((190, 288), (-95, 172, 95, 372), DOT, C["knit"])
    for y in (232, 250):
        knit.rect(-95, y, 95, y + 9, C["stripe"])
    knit.rect(-95, 335, 95, 372, C["knit_dark"])
    sleeve = BODY.two_tone(p["knit"], p["knit_dark"])
    parts.append(BODY.garment("SWEATER", sweater,
                              lambda x, y, s: .012 + .022 * max(0, 1 - abs(y - 292) / 50) * min(1, (532 - s) / 40), BODY.draw(knit, sleeve), p["knit_dark"]))
    parts.append(BODY.garment("TROUSERS", trousers, .007,
                              BODY.two_tone(p["denim"], p["denim_dark"]), p["denim_dark"]))
    parts += kit.pair(kit.sneaker(Part("SHOE_R", skin="foot_r"), BODY.at(25, 730, 450)[0], p["shoe"], p["sole"], .46))

    # Hair: a cap that only closes the gaps, and a few big locks from the crown, each over the one before.
    unit = BODY.unit * BODY.head
    parts.append(BODY.hair("HAIR_CAP", FACE, [lambda x, y, d: 120 - y + max(0, -6 - d) * 2, lambda x, y, d: 82 - y + max(0, 40 - d) * 2],
                           lambda x, y, d: 3 * unit, p["hair"], p["hair"]))
    strands, shine = (atlas.room((x, 288), (-24, 40, 24, 190), DOT, C["hair"]) for x in (410, 450))    # the second has a highlight
    for room in (strands, shine):
        room.poly([(14, 78), (24, 62), (24, 190), (8, 190)], C["hair_mid"])       # the side that turns away
        room.poly([(-12, 120), (-9, 112), (-7, 190), (-13, 190)], C["hair_mid"])
    shine.poly([(-13, 70), (-4, 68), (-5, 80), (-8, 88), (-12, 82)], C["hair_light"])
    shine.poly([(0, 68), (5, 69), (3, 79), (0, 76)], C["hair_light"])

    def swing(q):   # fixed at the root, loose at the tips, and shared at the nape
        y = BODY.from_space(q)[1]
        loose, right = min(max((y - 110) / 60, 0), 1), min(max(.5 + q[0] / (40 * unit), 0), 1)
        return {"head": 1 - loose, "bob_r": loose * right, "bob_l": loose * (1 - right)}
    bob = Part("HAIR_BOB", skin=swing)
    for root, tip, width, lift in ((180, (180, 168), 52, 5), (128, (138, 178), 56, 7), (-128, (-140, 172), 56, 7), (88, (96, 170), 48, 9), (-88, (-98, 178), 48, 9)):
        kit.lock(bob, FACE, root, tip, width, strands, p["hair_dark"], lift, 5, hang=112)
    for root, tip, width in ((74, (69, 172), 34), (-74, (-67, 164), 34)):   # frame the face
        kit.lock(bob, FACE, root, tip, width, strands, p["hair_dark"], 10, 4, hang=112)
    fringe = Part("HAIR_FRINGE", skin="head")
    for root, tip, width, lift in ((6, (4, 109), 32, 5), (56, (54, 136), 32, 9), (26, (31, 102), 42, 8), (-54, (-52, 130), 36, 9), (-16, (-28, 103), 46, 10)):
        kit.lock(fringe, FACE, root, tip, width, shine, p["hair_dark"], lift, 4)
    parts += [bob, fringe]
    return parts, {"body": atlas} | faces
