"""Eye and mouth drawings: one atlas cell per expression, every cell with the same framing.

A FaceDrawing holds one character's shapes in its own drawing coordinates. Trace them from a reference, or start
from FaceDrawing.anime(). Mouth names include the VRM visemes (aa, ih, ou, ee, oh).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from PIL import Image

from .painting import Atlas

EYES = ["neutral", "smug", "blink", "happy", "surprised", "sad", "angry", "wink"]  # 2 columns
MOUTHS = ["closed", "smirk", "smile", "aa", "ih", "ou", "ee", "oh",
          "grin", "frown", "pout", "shout"]  # 4 columns
EYE_SIZE, EYE_CELL, EYE_COLUMNS = (1024, 1280), (512, 320), 2
MOUTH_SIZE, MOUTH_CELL, MOUTH_COLUMNS = (1024, 768), (256, 256), 4

# Eyes and mouth that work together. Use these names, or combine planes freely.
MOODS = {"calm": ("neutral", "closed"), "joy": ("happy", "grin"), "smug": ("smug", "smirk"), "wink": ("wink", "smile"),
         "sad": ("sad", "frown"), "angry": ("angry", "frown"), "furious": ("angry", "shout"),
         "surprised": ("surprised", "oh"), "sulky": ("smug", "pout"), "relaxed": ("blink", "smile")}

# Height of the outer end, middle and inner end of the brow above the eye centre.
BROWS = {"neutral": (15.5, 19, 16.5), "smug": (20, 15.5, 9), "blink": (11.5, 14.5, 11.5), "happy": (17.5, 23.5, 19.5), "surprised": (22.5, 29, 24.5), "sad": (11.5, 17.5, 25), "angry": (21, 12.5, 4.5), "wink": (17, 21.5, 18)}


def _cell(names, cell, columns, name):
    i = names.index(name)
    return (i % columns) * cell[0], (i // columns) * cell[1]


def offset(plane: str, name: str, default: str) -> tuple[float, float]:
    """UV shift from the default expression to `name`, with V growing down (glTF, three.js with flipY off)."""
    names, size, cell, columns = ((EYES, EYE_SIZE, EYE_CELL, EYE_COLUMNS) if plane == "EYES" else
                                  (MOUTHS, MOUTH_SIZE, MOUTH_CELL, MOUTH_COLUMNS))
    x, y = _cell(names, cell, columns, name)
    x0, y0 = _cell(names, cell, columns, default)
    return (x - x0) / size[0], (y - y0) / size[1]


def cells(atlases: dict):
    """(plane, expression, its painted alpha) for every cell of both atlases. Alpha is one byte per pixel of the image."""
    for key, names, columns in (("eyes", EYES, EYE_COLUMNS), ("mouth", MOUTHS, MOUTH_COLUMNS)):
        alpha = atlases[key].image.getchannel("A")
        w, h = alpha.width // columns, alpha.height // -(-len(names) // columns)
        for name in names:
            x, y = _cell(names, (w, h), columns, name)
            yield key, name, alpha.crop((x, y, x + w, y + h))


def _once(draw):
    """Draw the atlases of a face the first time only: the head needs them for its shape, and the model again for its paint."""
    def atlases(self):
        if "_drawn" not in self.__dict__:
            self._drawn = draw(self)
        return self._drawn
    atlases.__doc__ = draw.__doc__
    return atlases


class Painted:
    """What eyes and mouth ask of the head that carries them."""

    def painted(self) -> dict[str, list[tuple[float, float]]]:
        """Points of the drawing on the outer edge of the paint, over all the expressions of each plane."""
        atlases, home = self.atlases()
        out = {"eyes": [], "mouth": []}
        for key, _, alpha in cells(atlases):
            small = alpha.point(lambda v: 255 * (v > 20))
            left, top, right, bottom = home[key].world
            for j in range(64):
                box = small.crop((0, j * small.height // 64, small.width, max((j + 1) * small.height // 64, j * small.height // 64 + 1)))
                for start, stop in ((0, small.width // 2), (small.width // 2, small.width)):
                    found = box.crop((start, 0, stop, box.height)).getbbox()
                    if found:
                        for x in (start + found[0], start + found[2]):
                            for y in (j, j + 1):
                                out[key].append((left + (right - left) * x / small.width, top + (bottom - top) * min(y / 64, 1)))
        return out


def clip_polygon(shape, window) -> list[tuple[float, float]]:
    """The part of a convex shape inside a convex window (Sutherland-Hodgman)."""
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(window, [*window[1:], window[0]]))
    out = list(shape)
    for a, b in zip(window, [*window[1:], window[0]]):
        side = lambda p: ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) * (1 if area > 0 else -1)
        points, out = out, []
        for p, q in zip(points, [*points[1:], *points[:1]]):
            u, v = side(p), side(q)
            if u >= 0:
                out.append(p)
            if u * v < 0:
                out.append(tuple(m + (n - m) * u / (u - v) for m, n in zip(p, q)))
    return out


@dataclass
class Eye:
    """One eye. `white` lists its upper edge first (`upper` points), then the lower edge."""
    white: list
    upper: int
    lid: list
    centre: tuple[float, float]
    iris: tuple[float, float]
    inner: float                      # x of the corner next to the nose
    lower: list
    lashes: list = field(default_factory=list)
    fold: list = field(default_factory=list)
    brow: list | None = None          # brow of the "smug" cell; without it, one is drawn from brow_x
    brow_x: tuple[float, float, float] = (0, 0, 0)  # outer, middle, inner
    under: list = field(default_factory=list)   # [(polygon, colour)] make-up and shadows, behind the eye
    over: list = field(default_factory=list)    # [(polygon, colour)] on the iris: reflections, slit pupil. Cut by the lids
    wedge: list = field(default_factory=list)   # polygons in the ink colour that stay put: corner of the lashes


@dataclass
class FaceDrawing(Painted):
    eye_box: tuple[float, float, float, float]
    mouth_box: tuple[float, float, float, float]
    eyes: tuple[Eye, Eye]
    mouth: tuple[float, float]        # centre of the mouth
    mouth_size: float = 1.0
    mouth_line: float = 1.0           # thickness of the closed mouths
    default: tuple[str, str] = ("neutral", "closed")
    smirk: tuple[list, list] | None = None   # traced mouth and tongue
    unit: float = 1.0                 # size of the drawing: line widths and brow heights follow it
    lids_drawn_as: str = "neutral"    # expression in which the lids were traced
    traced_brows: bool = False        # every mood bends the traced brow, instead of drawing its own
    pupil: bool = False
    ink: tuple = (22, 24, 34, 255)
    white: tuple = (255, 255, 255, 255)
    iris: tuple = (122, 132, 206, 255)
    pupil_colour: tuple = (48, 44, 70, 255)
    glint: tuple = (226, 234, 252, 255)
    fold: tuple = (226, 142, 138, 255)
    mouth_colour: tuple = (30, 22, 34, 255)
    lip_colour: tuple | None = None   # line of the closed mouths, if it is not the colour of the open ones
    tongue: tuple = (142, 58, 92, 255)
    teeth: tuple = (250, 248, 250, 255)

    @classmethod
    def anime(cls, centre: tuple[float, float], spacing: float, width: float, height: float,
              mouth: tuple[float, float], mouth_size: float = 1.0, **options) -> "FaceDrawing":
        """Large rounded anime eyes. centre is between the eyes; spacing is the distance between their centres.
        mouth_size: lower it on a narrow jaw, until the shout fits."""
        unit = width / 34
        eyes = []
        for s in (-1, 1):
            x, y = centre[0] + s * spacing / 2, centre[1]
            at = lambda u, v: (x + s * u * width / 2, y + v * height / 2)   # u: -1 nose side, 1 outer side
            top = [at(.95, -.25), at(.6, -.82), at(0, -1), at(-.6, -.8), at(-.9, -.2)]
            low = [at(-.75, .6), at(-.3, .95), at(.35, .98), at(.8, .5)]
            lid = [at(1.22, -.42), at(.72, -1.08), at(0, -1.24), at(-.7, -1.0), at(-1.04, -.12), at(-.86, -.2),
                   at(-.56, -.72), at(0, -.92), at(.55, -.74), at(.86, -.05)]
            eyes.append(Eye(top + low, 5, lid, at(-.04, .02), (width * .27, height * .42), at(-.95, 0)[0],
                            [at(-.5, .9), at(0, 1.02), at(.55, .84)], brow_x=(at(1, 0)[0], at(.1, 0)[0], at(-.9, 0)[0])))
        cx, cy = centre
        reach = spacing / 2 + width * .72
        half = reach * 320 / 512
        return cls((cx - reach, cy - half * 1.2, cx + reach, cy + half * .8),
                   (mouth[0] - 25 * unit, mouth[1] - 25 * unit, mouth[0] + 25 * unit, mouth[1] + 25 * unit),
                   tuple(eyes), mouth, mouth_size=unit * mouth_size, unit=unit, pupil=True, **options)

    # ----- eyes --------------------------------------------------------------------------------
    def draw_eyes(self, r, name: str) -> None:
        k = self.unit
        for eye in self.eyes:
            tall = max(p[1] for p in eye.white) - min(p[1] for p in eye.white)
            for shape, colour in eye.under:
                r.poly(shape, colour)
            shut = name in ("blink", "happy") or name == "wink" and eye is self.eyes[1]
            if shut:
                x0, x1 = min(p[0] for p in eye.white), max(p[0] for p in eye.white)
                y = eye.centre[1] + tall * .3
                up = -tall * .4 if name != "blink" else tall * .28
                r.line([(x0 + (x1 - x0) * t, y + up * (1 - (2 * t - 1) ** 2)) for t in (0, .15, .32, .5, .68, .85, 1)],
                       self.ink, 3 * k)
            else:
                self._open_eye(r, eye, "neutral" if name == "wink" else name, tall)
            self._brow(r, eye, name, tall)

    def _open_eye(self, r, eye: Eye, name: str, tall: float) -> None:
        k = self.unit
        # How far the upper lid moves, as a share of the eye height. Traced lids are already lowered.
        lift = {"neutral": 0, "smug": -.24, "surprised": .12, "sad": -.06, "angry": -.12}[name]
        if self.lids_drawn_as == "smug":
            lift += .24
        lift *= tall
        shape = [(x, y - lift) if i < eye.upper else (x, y) for i, (x, y) in enumerate(eye.white)]
        r.poly(shape, self.white)
        (cx, cy), (rx, ry) = eye.centre, eye.iris
        small = {"surprised": .84, "angry": .88}.get(name, 1)
        cy += tall * .1 if self.lids_drawn_as == "smug" and lift else 0
        r.disc(cx, cy, rx * small, ry * small, self.iris, clip=shape)
        if eye.over:
            for part, colour in eye.over:
                cut = clip_polygon([(cx + (x - cx) * small, cy + (y - cy) * small) for x, y in part], shape)
                if len(cut) > 2:
                    r.poly(cut, colour)
        elif self.pupil:
            r.disc(cx, cy + ry * .12, rx * .5 * small, ry * .55 * small, self.pupil_colour, clip=shape)
            r.disc(cx - rx * .38, cy - ry * .42, rx * .3, ry * .24, self.glint, clip=shape)
            r.disc(cx + rx * .4, cy + ry * .5, rx * .16, ry * .12, self.glint, clip=shape)
        else:
            r.disc(cx, cy + .5 * k, rx * .42, ry * .42, self.glint, clip=shape)
        r.poly([(x, y - lift) for x, y in eye.lid], self.ink)
        for part in eye.wedge:
            r.poly(part, self.ink)
        if lift > 0:   # keep the inner corner attached to the raised lid
            low = max(p[1] for p in eye.lid)
            r.line([(eye.inner, low - 1.5 * k - lift), (eye.inner, low)], self.ink, 1.8 * k)
        r.line(eye.lower, self.ink, 1.3 * k)
        for lash in eye.lashes:
            r.line(lash, self.ink, 1.5 * k)
        if eye.fold:
            r.line([(x, y - lift) for x, y in eye.fold], self.fold, .8 * k)

    def _brow(self, r, eye: Eye, name: str, tall: float) -> None:
        k = self.unit
        if name == self.lids_drawn_as and eye.brow or name == "smug" and eye.brow and not self.traced_brows:
            r.poly(eye.brow, self.ink)
            return
        heights = BROWS[name]
        if self.traced_brows and eye.brow:
            home = BROWS[self.lids_drawn_as]
            x0, x2 = eye.brow_x[0], eye.brow_x[2]
            def moved(x, y):
                t = min(max((x - x0) / (x2 - x0), 0), 1)
                shift = [p - q for p, q in zip(heights, home)]
                rise = shift[0] + (shift[1] - shift[0]) * t * 2 if t < .5 else shift[1] + (shift[2] - shift[1]) * (2 * t - 1)
                return x, y - rise * k
            r.poly([moved(x, y) for x, y in eye.brow], self.ink)
            return
        extra = max(0, tall / 2 - 8.5 * k)
        a, b, c = (eye.centre[1] - h * k - extra * .95 for h in heights)
        (x0, x1, x2) = eye.brow_x
        r.poly([(x0, a), (x1, b - 1 * k), (x2, c - 1.6 * k), (x2, c + 1.8 * k), (x1, b + 1.4 * k)], self.ink)

    # ----- mouth -------------------------------------------------------------------------------
    def draw_mouth(self, r, name: str) -> None:
        (mx, my), k = self.mouth, self.mouth_size
        at = lambda pts: [(mx + x * k, my + y * k) for x, y in pts]
        if name == "smirk":
            if self.smirk:
                r.poly(self.smirk[0], self.mouth_colour)
                r.poly(self.smirk[1], self.tongue)
            else:
                r.line(at([(-13, 0), (-6, 2.4), (3, 2), (10, -1.4), (15, -6)]), self.lip_colour or self.mouth_colour, 2.2 * k * self.mouth_line)
        elif name == "closed":
            r.line(at([(-11, -1), (-4, .4), (4, .4), (11, -1)]), self.lip_colour or self.mouth_colour, 1.8 * k * self.mouth_line)
        elif name == "smile":
            r.line(at([(-16, -4), (-9, .6), (0, 2.4), (9, .6), (16, -4)]), self.lip_colour or self.mouth_colour, 1.9 * k * self.mouth_line)
        elif name == "frown":
            r.line(at([(-13, 4), (-7, .2), (0, -1.2), (7, .2), (13, 4)]), self.lip_colour or self.mouth_colour, 2 * k * self.mouth_line)
        elif name == "pout":
            r.line(at([(-7, 2.2), (-2.5, -1.8), (2.5, -1.8), (7, 2.2)]), self.lip_colour or self.mouth_colour, 2.2 * k * self.mouth_line)
        elif name == "grin":
            shape = at([(-17, -6), (-8, -3.8), (0, -3.2), (8, -3.8), (17, -6), (13, 4), (6, 10), (0, 11.4), (-6, 10), (-13, 4)])
            r.poly(shape, self.mouth_colour)
            r.disc(mx, my + 10 * k, 8 * k, 5 * k, self.tongue, clip=shape)
            r.poly(at([(-14.6, -4.6), (-7, -2.8), (0, -2.2), (7, -2.8), (14.6, -4.6), (12.6, -.4), (0, 1.6), (-12.6, -.4)]), self.teeth)
        elif name == "shout":
            shape = at([(-12, -7), (12, -7), (15, 8), (9, 12), (-9, 12), (-15, 8)])
            r.poly(shape, self.mouth_colour)
            r.disc(mx, my + 11 * k, 9 * k, 5 * k, self.tongue, clip=shape)
            r.poly(at([(-10.6, -5.8), (10.6, -5.8), (11.4, -2.4), (-11.4, -2.4)]), self.teeth)
        elif name in ("aa", "oh", "ou"):
            rx, ry = {"aa": (11, 9), "oh": (7.5, 8), "ou": (4.5, 4.5)}[name]
            r.disc(mx, my + k, rx * k, ry * k, self.mouth_colour)
            if name != "ou":
                inside = at([(rx * .92 * math.cos(a), 1 + ry * .92 * math.sin(a)) for a in
                             (i * math.pi / 12 for i in range(13))])
                r.disc(mx, my + (1 + ry * .8) * k, rx * .75 * k, ry * .5 * k, self.tongue, clip=inside)
        elif name == "ih":
            r.poly(at([(-12, -3), (12, -3), (8, 3.5), (-8, 3.5)]), self.mouth_colour)
            r.poly(at([(-10, -2.2), (10, -2.2), (8.8, 0), (-8.8, 0)]), self.teeth)
        elif name == "ee":
            r.poly(at([(-16, -4), (0, -2.6), (16, -4), (10, 3), (0, 4.6), (-10, 3)]), self.mouth_colour)
            r.poly(at([(-13, -2.6), (0, -1.4), (13, -2.6), (8.6, 1.6), (0, 2.8), (-8.6, 1.6)]), self.teeth)

    @_once
    def atlases(self) -> tuple[dict[str, Atlas], dict[str, object]]:
        """Both atlases, and the region of the default expression of each plane."""
        out, home = {}, {}
        for key, names, size, cell, columns, box, draw in (
                ("eyes", EYES, EYE_SIZE, EYE_CELL, EYE_COLUMNS, self.eye_box, self.draw_eyes),
                ("mouth", MOUTHS, MOUTH_SIZE, MOUTH_CELL, MOUTH_COLUMNS, self.mouth_box, self.draw_mouth)):
            atlas = Atlas(size)
            for name in names:
                x, y = _cell(names, cell, columns, name)
                region = atlas.region((x, y, x + cell[0], y + cell[1]), box)
                # Draw apart and copy only the cell: a brow must not spill into the expression above.
                own = Atlas(size)
                draw(own.region((x, y, x + cell[0], y + cell[1]), box), name)
                k = own.image.width // size[0]
                area = tuple(v * k for v in (x, y, x + cell[0], y + cell[1]))
                atlas.image.paste(own.image.crop(area), area[:2])
                if name in self.default:
                    home[key] = region
            out[key] = atlas
        return out, home


@dataclass
class PixelFace(Painted):
    """Eyes and mouth as pixel art, for characters with pixelated textures: every expression is drawn dot by dot, as text.

    One dot is `texel` drawing units, the same as on the face painted under it, and `corner` is any point of the face where
    four of its dots meet, so all dots fall on one grid. Never lay a FaceDrawing over a pixelated face: its smooth lines
    look pasted on.

    Sprites are rows of letters of `colours`; `.` is empty. An eye is drawn for the viewer's right, from the nose outwards,
    and mirrored. `#` is the opening: there the iris shows, and `white` around it.
    """
    corner: tuple[float, float]
    texel: float
    eye_box: tuple[float, float, float, float]      # rounded to whole dots
    mouth_box: tuple[float, float, float, float]
    colours: dict[str, tuple]
    white: tuple
    eye_at: tuple[int, int]           # dots from the middle of the face to the sprite's first column, and from the top of the box
    eyes: dict[str, str]              # opening, lids and lashes, per expression; "wink" may be left out
    iris: str
    iris_at: dict[str, tuple[int, int]]   # column and row in the eye sprite; "" is for the rest
    brows: dict[str, tuple[int, str]]     # row in the box, and sprite
    mouths: dict[str, str]            # centred in the box
    irises: dict[str, str] = field(default_factory=dict)   # expressions with an iris of their own
    under: tuple[int, str] | None = None  # row in the box, and make-up behind every eye
    default: tuple[str, str] = ("neutral", "closed")

    def _box(self, box) -> tuple[tuple[int, int], tuple[float, float, float, float]]:
        """Size in dots, and the box moved to the grid."""
        dots = [round((v - self.corner[i % 2]) / self.texel) for i, v in enumerate(box)]
        return (dots[2] - dots[0], dots[3] - dots[1]), tuple(self.corner[i % 2] + d * self.texel for i, d in enumerate(dots))

    @staticmethod
    def _rows(name: str, sprite: str) -> list[str]:
        rows = [row.strip() for row in sprite.strip().splitlines()]
        if len({len(row) for row in rows}) > 1:
            raise ValueError(f"{name}: rows of different length: {[len(row) for row in rows]}")
        return rows

    def _stamp(self, image, name: str, sprite: str, x: int, y: int, mirror: bool = False, inside=None) -> None:
        """Copy a sprite. With `inside`, only on those dots. Mirrored, x counts from the right edge of the image."""
        for j, row in enumerate(self._rows(name, sprite)):
            for i, letter in enumerate(row):
                if letter in ".#":
                    continue
                if letter not in self.colours:
                    raise ValueError(f"{name}: no colour for {letter!r}")
                at = (image.width - 1 - x - i if mirror else x + i, y + j)
                if inside is not None and at not in inside:
                    continue
                if not (0 <= at[0] < image.width and 0 <= at[1] < image.height):
                    raise ValueError(f"{name} does not fit in its cell")
                image.putpixel(at, self.colours[letter])

    def _eye(self, image, name: str, mirror: bool) -> None:
        middle = image.width // 2
        x, y = middle + self.eye_at[0], self.eye_at[1]
        if self.under:
            self._stamp(image, "under", self.under[1], x, self.under[0], mirror)
        rows = self._rows(name, self.eyes[name])
        opening = {(image.width - 1 - x - i if mirror else x + i, y + j)
                   for j, row in enumerate(rows) for i, letter in enumerate(row) if letter == "#"}
        for at in opening:
            image.putpixel(at, self.white)
        if opening:
            i, j = self.iris_at.get(name, self.iris_at[""])
            self._stamp(image, "iris", self.irises.get(name, self.iris), x + i, y + j, mirror, opening)
        self._stamp(image, name, self.eyes[name], x, y, mirror)

    @_once
    def atlases(self) -> tuple[dict[str, Atlas], dict[str, object]]:
        out, home = {}, {}
        for key, names, columns, box in (("eyes", EYES, EYE_COLUMNS, self.eye_box), ("mouth", MOUTHS, MOUTH_COLUMNS, self.mouth_box)):
            (w, h), world = self._box(box)
            atlas = Atlas((w * columns, h * -(-len(names) // columns)), pixelated=True)
            for name in names:
                x, y = _cell(names, (w, h), columns, name)
                region = atlas.region((x, y, x + w, y + h), world)
                cell = Image.new("RGBA", (w, h))
                if key == "eyes":
                    for mirror in (False, True):
                        # As in FaceDrawing, the eye that winks is the viewer's right one.
                        look = ("neutral" if mirror else "happy") if name == "wink" else name
                        self._eye(cell, look, mirror)
                        row, brow = self.brows[look]
                        self._stamp(cell, f"brow {look}", brow, w // 2 + self.eye_at[0], row, mirror)
                else:
                    rows = self._rows(name, self.mouths[name])
                    self._stamp(cell, name, self.mouths[name], (w - len(rows[0])) // 2, (h - len(rows)) // 2)
                atlas.image.paste(cell, (x, y))
                if name in self.default:
                    home[key] = region
            out[key] = atlas
        return out, home
