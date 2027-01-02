"""Eye and mouth drawings: one atlas cell per expression, every cell with the same framing.

Faces are always pixel art: PixelFace is the only way to draw one. Start from PixelFace.anime() and change the sprites
that the character needs. Mouth names include the VRM visemes (aa, ih, ou, ee, oh).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PIL import Image

from .painting import Atlas

EYES = ["neutral", "smug", "blink", "happy", "surprised", "sad", "angry", "wink"]  # 2 columns
MOUTHS = ["closed", "smirk", "smile", "aa", "ih", "ou", "ee", "oh",
          "grin", "frown", "pout", "shout"]  # 4 columns
EYE_COLUMNS, MOUTH_COLUMNS = 2, 4

# Eyes and mouth that work together. Use these names, or combine planes freely.
MOODS = {"calm": ("neutral", "closed"), "joy": ("happy", "grin"), "smug": ("smug", "smirk"), "wink": ("wink", "smile"),
         "sad": ("sad", "frown"), "angry": ("angry", "frown"), "furious": ("angry", "shout"),
         "surprised": ("surprised", "oh"), "sulky": ("smug", "pout"), "relaxed": ("blink", "smile")}

def _cell(names, cell, columns, name):
    i = names.index(name)
    return (i % columns) * cell[0], (i // columns) * cell[1]


def offset(plane: str, name: str, default: str) -> tuple[float, float]:
    """UV shift from the default expression to `name`, with V growing down (glTF, three.js with flipY off)."""
    names, columns = (EYES, EYE_COLUMNS) if plane == "EYES" else (MOUTHS, MOUTH_COLUMNS)
    x, y = _cell(names, (1, 1), columns, name)
    x0, y0 = _cell(names, (1, 1), columns, default)
    return (x - x0) / columns, (y - y0) / -(-len(names) // columns)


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


@dataclass
class PixelFace:
    """Eyes and mouth as pixel art: every expression is drawn dot by dot, as text. The body's atlas is pixel art too.

    One dot is `texel` drawing units, the same as on the face painted under it, and `corner` is any point of the face where
    four of its dots meet, so all dots fall on one grid.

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

    @classmethod
    def anime(cls, centre: tuple[float, float], texel: float, mouth: float, iris: tuple, ink: tuple, apart: int = 5,
              iris_sprite: str = "", **changes) -> "PixelFace":
        """Large anime eyes with a full set of expressions, 22 dots wide each. centre: between the eyes, on the corner of a
        dot. texel: size of a dot; about 1/75 of the width of the face looks right. mouth: its row. iris: four tones, from
        the lid down (dark, middle, light, pupil). apart: dots from the middle to each eye. Anything else of PixelFace can
        be replaced: `eyes={"smug": ...}` changes only that one, and `iris_sprite` the drawing of the iris."""
        from . import sprites
        (x, y), t = centre, texel
        dark, mid, light, pupil = iris
        fields = dict(
            corner=centre, texel=t, eye_box=(x - (apart + 25) * t, y - 22 * t, x + (apart + 25) * t, y + 11 * t),
            mouth_box=(x - 10 * t, mouth - 7 * t, x + 10 * t, mouth + 7 * t),
            colours={"k": ink, "D": dark, "M": mid, "L": light, "P": pupil, "W": (252, 250, 252, 255), "w": (252, 250, 252, 255),
                     "m": (92, 38, 52, 255), "t": (206, 104, 112, 255)},
            white=(240, 238, 244, 255), eye_at=(apart, 12), eyes=sprites.EYES, iris=iris_sprite or sprites.IRIS, iris_at=sprites.IRIS_AT,
            irises=sprites.IRISES, brows=sprites.BROWS, mouths=sprites.MOUTHS)
        for key, value in changes.items():
            fields[key] = {**fields[key], **value} if isinstance(value, dict) else value
        return cls(**fields)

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
            atlas = Atlas((w * columns, h * -(-len(names) // columns)))
            for name in names:
                x, y = _cell(names, (w, h), columns, name)
                region = atlas.region((x, y, x + w, y + h), world)
                cell = Image.new("RGBA", (w, h))
                if key == "eyes":
                    for mirror in (False, True):
                        # The eye that winks is the viewer's right one.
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

    def dots(self, eyes: str, mouth: str) -> dict[str, list[list[tuple[float, float]]]]:
        """Both ends of every painted row of each eye (lids, lashes and iris, without the brow) and of the mouth, as UVs of
        their planes at rest: where a drawn expression lies on the model."""
        atlases, _ = self.atlases()
        out = {}
        for key, names, columns, home in (("eyes", EYES, EYE_COLUMNS, self.default[0]), ("mouth", MOUTHS, MOUTH_COLUMNS, self.default[1])):
            image = atlases[key].image
            w, h = image.width // columns, image.height // -(-len(names) // columns)
            left, top = _cell(names, (w, h), columns, home)
            drawings = []
            if key == "eyes":
                for mirror in (True, False):
                    look = ("neutral" if mirror else "happy") if eyes == "wink" else eyes
                    cell = Image.new("RGBA", (w, h))
                    self._eye(cell, look, mirror)
                    if self.under:   # make-up is not the eye
                        blank = Image.new("RGBA", (w, h))
                        self._stamp(blank, "under", self.under[1], w // 2 + self.eye_at[0], self.under[0], mirror)
                        for at in ((i, j) for j in range(h) for i in range(w)):
                            if cell.getpixel(at) == blank.getpixel(at):
                                cell.putpixel(at, (0, 0, 0, 0))
                    drawings.append(cell)
            else:
                x, y = _cell(names, (w, h), columns, mouth)
                drawings.append(image.crop((x, y, x + w, y + h)))
            out[key] = []
            for drawing in drawings:
                spots = []
                for j in range(h):
                    row = drawing.crop((0, j, w, j + 1)).getchannel("A").getbbox()
                    if row:
                        spots += [((left + x) / image.width, 1 - (top + y) / image.height) for x in (row[0], row[2]) for y in (j, j + 1)]
                if spots:
                    out[key].append(spots)
        return out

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
