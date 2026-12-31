"""Eye and mouth drawings. Each atlas cell is one expression, so changing it means moving the UVs by one cell.

Coordinates are pixels of the reference close-up. Mouth names follow the VRM visemes (aa, ih, ou, ee, oh).
"""
from __future__ import annotations

INK = (22, 24, 34, 255)
WHITE = (255, 255, 255, 255)
IRIS = (122, 132, 206, 255)
GLINT = (226, 234, 252, 255)
FOLD = (226, 142, 138, 255)
MOUTH = (30, 22, 34, 255)
TONGUE = (142, 58, 92, 255)
TEETH = (250, 248, 250, 255)

EYES = ["smug", "neutral", "blink", "happy", "surprised", "sad"]     # atlas of 2 columns
MOUTHS = ["smirk", "closed", "smile", "aa", "ih", "ou", "ee", "oh"]  # atlas of 4 columns
EYE_CELL = (1 / 2, 320 / 1024)
MOUTH_CELL = (1 / 4, 1 / 2)

LID_L = [(38, 102.5), (50, 106.5), (62, 110.5), (71, 115.5), (76, 123), (73.5, 123.5), (69, 118.5), (60, 115), (50, 112),
         (43.5, 112), (37, 115.5), (40, 109)]
WHITE_L = [(41, 111), (50, 110), (60, 113), (69, 117), (74, 122), (69, 127), (58, 128.5), (49, 126), (43, 120)]
LID_R = [(129, 104.5), (115, 109.5), (104, 114), (100, 118), (97.5, 123), (100.5, 123.5), (105, 118.5), (115, 114.5),
         (129, 110.5)]
WHITE_R = [(130, 109), (115, 113), (105, 117), (100, 122), (104, 126.5), (112, 128.5), (122, 127.5), (130, 122)]


def _shift(points, dy):
    return [(x, y + dy) for x, y in points]


def draw_eyes(r, name: str) -> None:
    if name in ("blink", "happy"):
        up = -7 if name == "happy" else 5
        for x0, x1 in ((40, 74), (99, 131)):
            mid = (x0 + x1) / 2
            r.line([(x0, 121), (x0 + 6, 121 + up * .7), (mid, 121 + up), (x1 - 6, 121 + up * .7), (x1, 121)], INK, 3)
    else:
        # lid: how far the upper lid moves up; the white grows with it.
        lid = {"smug": 0, "neutral": 4, "surprised": 9, "sad": 2}[name]
        for lid_pts, white, cx, inner in ((LID_L, WHITE_L, 58, 73), (LID_R, WHITE_R, 114.5, 100)):
            n = len(white)
            upper = {0, 1, 2, 3}
            shape = [(x, y - lid if i in upper else y) for i, (x, y) in enumerate(white)]
            r.poly(shape, WHITE)
            cy = 114.5 + (2 if lid else 0)
            size = 7.2 if name == "surprised" else 8.6
            r.disc(cx, cy, size, size, IRIS, clip=shape)
            r.disc(cx, cy + .5, 3.6, 3.6, GLINT, clip=shape)
            r.poly(_shift(lid_pts, -lid), INK)
            if lid:   # keep the inner corner attached to the raised lid
                r.line([(inner, 122 - lid), (inner + (1 if cx < 87 else -1), 124)], INK, 1.8)
        r.line([(42, 120), (48.5, 126), (58, 128.6), (69, 127)], INK, 1.3)
        r.line([(48, 124.5), (44, 127)], INK, 1.5)
        r.line([(51, 127), (48.5, 130)], INK, 1.5)
        r.line([(104, 127), (112, 128.6), (122, 127), (130, 121.5)], INK, 1.3)
        r.line([(121.5, 127), (125, 130)], INK, 1.5)
        r.line([(126, 125), (129.5, 127)], INK, 1.5)
        r.line([(58, 106.8 - lid), (66, 108.6 - lid), (71, 111 - lid)], FOLD, .8)
        r.line([(116, 106.4 - lid), (106, 110 - lid)], FOLD, .8)
    if name == "smug":
        r.poly([(40, 86.5), (42, 86.5), (58, 98), (70, 105.6), (76, 107.6), (74, 110), (69, 109.4), (56, 100)], INK)
        r.poly([(127, 90.5), (127, 92.5), (118, 99), (109, 105.8), (104, 108), (105, 105), (112, 99.8), (120, 94)], INK)
        return
    # Outer end, middle and inner end heights of the brow.
    outer, middle, inner = {"neutral": (99, 95.5, 98), "blink": (103, 100, 103), "happy": (97, 91, 95),
                            "surprised": (92, 85.5, 90), "sad": (103, 97, 89.5)}[name]
    for x0, x1, x2 in ((41, 56, 73), (130, 117, 101)):
        r.poly([(x0, outer), (x1, middle - 1), (x2, inner - 1.6), (x2, inner + 1.8), (x1, middle + 1.4)], INK)


def draw_mouth(r, name: str) -> None:
    if name == "smirk":
        r.poly([(69.5, 155), (72, 155.6), (78, 157.6), (88, 157.8), (97, 154.6), (103, 150.6), (104, 148.8),
                (106.6, 148.8), (106.6, 152.6), (99, 157.6), (92, 161.4), (86, 162.6), (79, 161.4), (73, 158.4)], MOUTH)
        r.poly([(88, 159.4), (95.5, 157.4), (91.5, 160.4), (88, 161)], TONGUE)
    elif name == "closed":
        r.line([(76, 156), (83, 157.4), (91, 157.4), (98, 156)], MOUTH, 1.8)
    elif name == "smile":
        r.line([(71, 153), (78, 157.6), (87, 159.4), (96, 157.6), (103, 153)], MOUTH, 1.9)
    elif name in ("aa", "oh", "ou"):
        rx, ry = {"aa": (11, 9), "oh": (7.5, 8), "ou": (4.5, 4.5)}[name]
        r.disc(87, 158, rx, ry, MOUTH)
        box = [(87 + rx * x, 158 + ry * y) for x, y in ((-.8, .5), (-.4, .82), (0, .92), (.4, .82), (.8, .5))]
        if name != "ou":
            r.disc(87, 158 + ry * .8, rx * .75, ry * .5, TONGUE, clip=box + [(87, 158 + ry * .25)])
    elif name == "ih":
        r.poly([(75, 154), (99, 154), (95, 160.5), (79, 160.5)], MOUTH)
        r.poly([(77, 154.8), (97, 154.8), (95.8, 157), (78.2, 157)], TEETH)
    elif name == "ee":
        r.poly([(71, 153), (87, 154.4), (103, 153), (97, 160), (87, 161.6), (77, 160)], MOUTH)
        r.poly([(74, 154.4), (87, 155.6), (100, 154.4), (95.6, 158.6), (87, 159.8), (78.4, 158.6)], TEETH)
