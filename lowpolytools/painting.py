"""Painted textures: flat vector shapes on an atlas, drawn large and reduced for clean edges."""
from __future__ import annotations

from typing import Callable, Sequence

from PIL import Image, ImageDraw

from .geometry import Painter

SS = 4  # supersampling


class Atlas:
    def __init__(self, size: tuple[int, int], background=(0, 0, 0, 0)):
        self.size = size
        self.image = Image.new("RGBA", (size[0] * SS, size[1] * SS), background)
        self.draw = ImageDraw.Draw(self.image)
        self._swatches: dict[tuple, Painter] = {}

    def swatch(self, colour) -> Painter:
        """Painter that fills a face with one flat colour (16 px cells along the bottom row)."""
        if colour not in self._swatches:
            k = len(self._swatches)
            x, y = (k * 16) % self.size[0], self.size[1] - 16 * (1 + k * 16 // self.size[0])
            self.draw.rectangle([x * SS, y * SS, (x + 16) * SS - 1, (y + 16) * SS - 1], fill=colour)
            uv = ((x + 8) / self.size[0], 1 - (y + 8) / self.size[1])
            self._swatches[colour] = lambda pts, n: [uv] * len(pts)
        return self._swatches[colour]

    def region(self, box: tuple[int, int, int, int], world: tuple[float, float, float, float], fill=None) -> "Region":
        region = Region(self, box, world)
        if fill is not None:
            self.draw.rectangle([box[0] * SS, box[1] * SS, box[2] * SS - 1, box[3] * SS - 1], fill=fill)
        return region

    def save(self, path, pixel: int = 1) -> None:
        """pixel > 1 gives the optional pixelated finish: texels of that size, with no in-between tones."""
        if pixel == 1:
            self.image.resize(self.size, Image.LANCZOS).save(path)
            return
        small = self.image.resize((self.size[0] // pixel, self.size[1] // pixel), Image.NEAREST)
        small.resize(self.size, Image.NEAREST).save(path)


class Region:
    """Rectangle of the atlas with its own drawing coordinates (left, top, right, bottom)."""

    def __init__(self, atlas: Atlas, box, world):
        self.atlas, self.box, self.world = atlas, box, world

    def px(self, x: float, y: float) -> tuple[float, float]:
        l, t, r, b = self.world
        x0, y0, x1, y1 = self.box
        return x0 + (x - l) / (r - l) * (x1 - x0), y0 + (y - t) / (b - t) * (y1 - y0)

    def _pts(self, pts):
        return [(px * SS, py * SS) for px, py in (self.px(*p) for p in pts)]

    def poly(self, pts, fill) -> None:
        self.atlas.draw.polygon(self._pts(pts), fill=fill)

    def line(self, pts, fill, width: float) -> None:
        """width is in drawing coordinates. Ends are round."""
        scale = (self.box[2] - self.box[0]) / abs(self.world[2] - self.world[0]) * SS
        p, w = self._pts(pts), max(1, round(width * scale))
        self.atlas.draw.line(p, fill=fill, width=w, joint="curve")
        for x, y in (p[0], p[-1]):
            self.atlas.draw.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=fill)

    def disc(self, x, y, rx, ry, fill, clip: Sequence | None = None) -> None:
        (x0, y0), (x1, y1) = self._pts([(x - rx, y - ry), (x + rx, y + ry)])
        box = [min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)]
        if clip is None:
            self.atlas.draw.ellipse(box, fill=fill)
            return
        mask = Image.new("L", self.atlas.image.size, 0)
        ImageDraw.Draw(mask).polygon(self._pts(clip), fill=255)
        disc = Image.new("L", self.atlas.image.size, 0)
        ImageDraw.Draw(disc).ellipse(box, fill=255)
        both = Image.composite(disc, Image.new("L", disc.size, 0), mask)
        self.atlas.image.paste(Image.new("RGBA", disc.size, fill), (0, 0), both)

    def uv(self, x: float, y: float):
        px, py = self.px(x, y)
        x0, y0, x1, y1 = self.box
        px, py = min(max(px, x0 + 1), x1 - 1), min(max(py, y0 + 1), y1 - 1)
        return px / self.atlas.size[0], 1 - py / self.atlas.size[1]

    def project(self, to_drawing: Callable, back: Painter | None = None) -> Painter:
        """Paint faces by projection; faces that look away from the front use `back`."""
        def paint(pts, n):
            if back is not None and n[1] > 0.15:
                return back(pts, n)
            return [self.uv(*to_drawing(p)) for p in pts]
        return paint
