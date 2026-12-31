"""Painted textures: flat vector shapes on an atlas, drawn large and reduced for clean edges."""
from __future__ import annotations

import math
import random
from typing import Callable, Sequence

from PIL import Image, ImageDraw

from .geometry import Painter

SS = 4  # supersampling


class Atlas:
    """pixelated=True is for pixel art: one drawn dot is one texel, edges are hard and the material does not smooth them.
    Give it a small size (512 x 512 is plenty for a whole character) and keep the same texels per unit in every region."""

    def __init__(self, size: tuple[int, int], background=(0, 0, 0, 0), pixelated: bool = False):
        self.size, self.pixelated = size, pixelated
        self.ss, self.cell = (1, 4) if pixelated else (SS, 16)
        self.image = Image.new("RGBA", (size[0] * self.ss, size[1] * self.ss), background)
        self.draw = ImageDraw.Draw(self.image)
        self._swatches: dict[tuple, Painter] = {}
        self._taken: list[tuple] = []

    def swatch(self, colour) -> Painter:
        """Painter that fills a face with one flat colour (small cells along the bottom row)."""
        if colour not in self._swatches:
            k, c, ss = len(self._swatches), self.cell, self.ss
            x, y = (k * c) % self.size[0], self.size[1] - c * (1 + k * c // self.size[0])
            self.draw.rectangle([x * ss, y * ss, (x + c) * ss - 1, (y + c) * ss - 1], fill=colour)
            uv = ((x + c / 2) / self.size[0], 1 - (y + c / 2) / self.size[1])
            self._swatches[colour] = lambda pts, n: [uv] * len(pts)
        return self._swatches[colour]

    def region(self, box: tuple[int, int, int, int], world: tuple[float, float, float, float], fill=None) -> "Region":
        l, t, r, b = box
        if l < 0 or t < 0 or r > self.size[0] or b > self.size[1]:
            raise ValueError(f"region {box} does not fit in the atlas")
        cells = (0, self.size[1] - self.cell, len(self._swatches) * self.cell, self.size[1])
        for other in [*self._taken, cells]:
            if l < other[2] and other[0] < r and t < other[3] and other[1] < b:
                raise ValueError(f"region {box} overlaps {tuple(other)}: one drawing would cover the other")
        self._taken.append(tuple(box))
        region = Region(self, box, world)
        if fill is not None:
            ss = self.ss
            self.draw.rectangle([box[0] * ss, box[1] * ss, box[2] * ss - 1, box[3] * ss - 1], fill=fill)
        return region

    def save(self, path, pixel: int = 1) -> None:
        """pixel > 1 gives the optional pixelated finish: texels of that size, with no in-between tones."""
        if self.pixelated:
            self.image.save(path)
            return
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
        ss = self.atlas.ss
        return [(px * ss, py * ss) for px, py in (self.px(*p) for p in pts)]

    def poly(self, pts, fill) -> None:
        self.atlas.draw.polygon(self._pts(pts), fill=fill)

    def line(self, pts, fill, width: float) -> None:
        """width is in drawing coordinates. Ends are round."""
        scale = (self.box[2] - self.box[0]) / abs(self.world[2] - self.world[0]) * self.atlas.ss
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

    # ----- pixel art ---------------------------------------------------------------------------
    def rect(self, x0: float, y0: float, x1: float, y1: float, fill) -> None:
        (a, b), (c, d) = self._pts([(x0, y0), (x1, y1)])
        a, c, b, d = round(min(a, c)), round(max(a, c)), round(min(b, d)), round(max(b, d))
        self.atlas.draw.rectangle([a, b, max(a, c - 1), max(b, d - 1)], fill=fill)

    def below(self, line, fill, jag: float = 0, step: int = 3, seed: int = 0, until: float | None = None) -> None:
        """Fill under a line [(x, y)...] down to `until` (default: the bottom), with a stepped, uneven edge.
        jag is how far the edge wanders, in drawing coordinates; step is the usual width of a tooth, in texels.
        This is how hair tones, worn hems, scale edges and shadows are drawn."""
        rng, ss = random.Random(seed), self.atlas.ss
        x0, y0, x1, y1 = (v * ss for v in self.box)
        end = y1 if until is None else self.px(0, until)[1] * ss
        x, drift = int(x0), 0.0
        while x < x1:
            wide = max(1, rng.randint(max(1, step - 2), step + 2)) * ss
            drift = rng.uniform(-jag, jag)
            u = self.world[0] + ((x + min(x + wide, x1)) / 2 - x0) / (x1 - x0) * (self.world[2] - self.world[0])
            if line[0][0] <= u <= line[-1][0]:
                for (a, ya), (b, yb) in zip(line, line[1:]):
                    if a <= u <= b:
                        y = ya + (yb - ya) * (u - a) / ((b - a) or 1) + drift
                        break
                top = max(round(self.px(0, y)[1] * ss), y0)
                if top < min(end, y1):
                    self.atlas.draw.rectangle([x, top, min(x + wide, x1) - 1, min(end, y1) - 1], fill=fill)
            x += wide

    def patch(self, x: float, y: float, rx: float, ry: float, fill, seed: int = 0) -> None:
        """Uneven blob made of rows of texels: the painted light and shadow of pixel-art cloth."""
        rng, ss = random.Random(seed), self.atlas.ss
        (x0, y0), (x1, y1) = self._pts([(x - rx, y - ry), (x + rx, y + ry)])
        row, bias = round(min(y0, y1)), 0.0
        while row < max(y0, y1):
            tall = rng.randint(1, 3) * ss
            half = math.sqrt(max(0, 1 - ((row + tall / 2 - (y0 + y1) / 2) / ((y1 - y0) / 2)) ** 2)) * abs(x1 - x0) / 2
            bias = rng.uniform(-.18, .18) * abs(x1 - x0) / 2
            a, b = round((x0 + x1) / 2 - half + bias), round((x0 + x1) / 2 + half + bias)
            a, b = max(a, self.box[0] * ss), min(b, self.box[2] * ss)
            low, high = max(row, self.box[1] * ss), min(row + tall, self.box[3] * ss)
            if b > a and high > low:
                self.atlas.draw.rectangle([a, low, b - 1, high - 1], fill=fill)
            row += tall

    # ----- projections -------------------------------------------------------------------------
    def around(self, to_row: Callable, cx: float = 0.0, cy: float = 0.0) -> Painter:
        """Wrap the drawing round a vertical axis: x is the angle in degrees (0 front, + to the viewer's right, 180 back)
        and y is to_row(height). Side and back get their own painting, not a stretched copy of the front.
        Give the region -200..200, so that the faces that cross the back stay whole."""
        def paint(pts, n):
            middle = math.degrees(math.atan2(sum(p[0] for p in pts) / len(pts) - cx, cy - sum(p[1] for p in pts) / len(pts)))
            size = max(math.dist(p[:2], (cx, cy)) for p in pts)
            out = []
            for x, y, z in pts:
                a = middle
                if math.dist((x, y), (cx, cy)) > .05 * size:
                    a = math.degrees(math.atan2(x - cx, cy - y))
                    a += 360 * round((middle - a) / 360)
                out.append(self.uv(a, to_row(z)))
            return out
        return paint

    def uv(self, x: float, y: float):
        px, py = self.px(x, y)
        x0, y0, x1, y1 = self.box
        edge = .02 if self.atlas.pixelated else 1   # half a dot would shift the drawing off the grid
        px, py = min(max(px, x0 + edge), x1 - edge), min(max(py, y0 + edge), y1 - edge)
        return px / self.atlas.size[0], 1 - py / self.atlas.size[1]

    def project(self, to_drawing: Callable, back: Painter | None = None) -> Painter:
        """Paint faces by projection; faces that look away from the front use `back`."""
        def paint(pts, n):
            if back is not None and n[1] > 0.15:
                return back(pts, n)
            return [self.uv(*to_drawing(p)) for p in pts]
        return paint
