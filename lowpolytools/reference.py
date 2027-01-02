"""Read shapes and proportions off a reference image, instead of guessing them by eye."""
from __future__ import annotations

import colorsys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

BACKGROUND_DISTANCE = 30   # at most; an even background lets darker, closer tones through


def palette(image: Path, n: int) -> list[tuple[tuple[int, int, int], float, float]]:
    """(colour, share of the image, saturation), most common first."""
    im = Image.open(image).convert("RGB")
    im.thumbnail((400, 400))
    q = im.quantize(n)
    table, out = q.getpalette(), []
    for count, i in sorted(q.getcolors(), reverse=True):
        rgb = tuple(table[i * 3:i * 3 + 3])
        out.append((rgb, count / (q.width * q.height), colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[1]))
    return out


def mask(im: Image.Image, height: int = 160, fill: bool = False) -> list[list[bool]]:
    """The figure: the largest connected area that differs from the background (transparency, or the border colour).
    With `fill`, also what it encloses: a white shirt with an outline, on white paper, belongs to the figure."""
    im = im.convert("RGBA").resize((max(1, round(im.width * height / im.height)), height), Image.BOX)
    w, h, px = im.width, im.height, im.load()
    if min(px[x, y][3] for x in range(w) for y in range(h)) < 128:
        solid = [[px[x, y][3] >= 128 for x in range(w)] for y in range(h)]
    else:
        edge = sorted([px[x, y][:3] for x in range(w) for y in (0, h - 1)] + [px[x, y][:3] for x in (0, w - 1) for y in range(h)])
        ground = edge[len(edge) // 2]
        # Tint counts as much as brightness: a navy sleeve on a brown-black background differs mostly in tint.
        tint = lambda p: (p[0] - p[1], p[1] - p[2], p[0] - p[2])
        far = lambda p: max(abs(a - b) for a, b in zip((*p[:3], *tint(p)), (*ground, *tint(ground))))
        noise = sorted(map(far, edge))[int(len(edge) * .6)]   # the rest may be figure or interface
        limit = min(max(2.5 * noise, 9), BACKGROUND_DISTANCE)
        solid = [[far(px[x, y]) > limit for x in range(w)] for y in range(h)]
    seen, best = [[False] * w for _ in range(h)], []
    for y in range(h):
        for x in range(w):
            if not solid[y][x] or seen[y][x]:
                continue
            stack, area = [(x, y)], []
            seen[y][x] = True
            while stack:
                a, b = stack.pop()
                area.append((a, b))
                for i, j in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                    if 0 <= i < w and 0 <= j < h and solid[j][i] and not seen[j][i]:
                        seen[j][i] = True
                        stack.append((i, j))
            if len(area) > len(best):
                best = area
    out = [[False] * w for _ in range(h)]
    for x, y in best:
        out[y][x] = True
    if fill:
        last = h - 1   # the lower border closes a figure cut by the frame
        stack = [(x, 0) for x in range(w)] + [(x, y) for y in range(h) for x in (0, w - 1)]
        outside = set()
        while stack:
            x, y = stack.pop()
            if 0 <= x < w and 0 <= y <= last and not out[y][x] and (x, y) not in outside:
                outside.add((x, y))
                stack += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        out = [[(x, y) not in outside for x in range(w)] for y in range(h)]
    return out


JAW_AT = (.08, .15, .25, .35)


def outline_jaw(points) -> list[float]:
    """The same shares as jaw(), from the head's own points as (x, height)."""
    low, wide = min(z for _, z in points), max(x for x, _ in points) - min(x for x, _ in points)
    rings = {}
    for x, z in points:
        rings.setdefault(round(z, 5), []).append(x)
    rows = sorted((z, max(xs) - min(xs)) for z, xs in rings.items())
    out = []
    for share in JAW_AT:
        z = low + share * wide
        out.append(next(((a + (b - a) * (z - y) / (q - y)) / wide for (y, a), (q, b) in zip(rows, rows[1:]) if y <= z <= q), 1.0))
    return out


def jaw(im: Image.Image, skin, width: int = 720) -> list[float] | None:
    """How a face narrows to the chin: its width at JAW_AT above the tip, as shares of its greatest width.
    `skin` is its lit colour; the neck must be painted darker. None if there is no face to measure."""
    im = im.convert("RGB").resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    px, spans = im.load(), {}
    like = Image.new("RGBA", im.size)
    like.putdata([(*skin, 255) if max(abs(a - b) for a, b in zip(px[x, y], skin)) < 26 else (0, 0, 0, 0)
                  for y in range(im.height) for x in range(im.width)])
    for y, line in enumerate(mask(like, im.height)):
        xs = [x for x, v in enumerate(line) if v]
        if xs:
            spans[y] = xs[-1] - xs[0] + 1
    if not spans or max(spans.values()) < 20:
        return None
    wide, tip = max(spans.values()), max(spans)
    shares = [spans.get(round(tip - share * wide), 0) / wide for share in JAW_AT]
    return shares if shares == sorted(shares) else None   # it has run into something else of the same colour


def _framed(m, size: int = 120) -> list[set[int]]:
    """Columns filled in each row, scaled so the figure is `size` tall and centred on its median column."""
    ys = [y for y, row in enumerate(m) if any(row)]
    if not ys:
        return [set() for _ in range(size)]
    xs = sorted(x for row in m for x, v in enumerate(row) if v)
    top, tall, mid = ys[0], ys[-1] - ys[0] + 1, xs[len(xs) // 2]   # the middle of the box moves with a raised hand
    k = tall / size
    rows = []
    for i in range(size):
        row = m[min(int(top + (i + .5) * k), ys[-1])]
        rows.append({c for c in range(-2 * size, 2 * size) if 0 <= (x := round(mid + c * k)) < len(row) and row[x]})
    return rows


def silhouette_match(a: Image.Image, b: Image.Image) -> float:
    """Shared area over total area of both figures, at the same height. 1 is identical."""
    one, two, best = _framed(mask(a, fill=True)), _framed(mask(b, fill=True)), 0.0
    for shift in range(-6, 7):   # the middle column may differ by a stray lock of hair
        both = sum(len(p & {c + shift for c in q}) for p, q in zip(one, two))
        either = sum(len(p | {c + shift for c in q}) for p, q in zip(one, two))
        best = max(best, both / (either or 1))
    return best


def overlay(picture: Image.Image, model: Image.Image, height: int = 900) -> Image.Image:
    """The outline of the model drawn over the picture, both figures at the same height and centred on the same column:
    it shows where a shape differs, which two images side by side do not."""
    boxes, cuts = [], []
    for im in (picture, model):
        m = mask(im, 400)
        ys = [y for y, row in enumerate(m) if any(row)]
        xs = [x for row in m for x, v in enumerate(row) if v]
        middle = sorted(xs)[len(xs) // 2]   # not that of the box: a raised hand would move it
        boxes.append((middle, ys[0], middle, ys[-1] + 1))
        cuts.append(m)
    k = height / (boxes[0][3] - boxes[0][1])
    base = picture.convert("L").resize((round(picture.width * 400 / picture.height * k), round(400 * k)), Image.LANCZOS).convert("RGB")
    (l, t, r, b), (u, v, w, z) = boxes
    s = (b - t) / (z - v)
    shape = Image.new("L", (len(cuts[1][0]), 400))
    shape.putdata([255 if p else 0 for row in cuts[1] for p in row])
    big = shape.resize((round(shape.width * s * k), round(400 * s * k)), Image.BICUBIC).point(lambda p: 255 if p > 127 else 0)
    edge = ImageChops.difference(big.filter(ImageFilter.MaxFilter(3)), big.filter(ImageFilter.MinFilter(3)))
    base.paste((255, 40, 90), (round(((l + r) / 2 - (u + w) / 2 * s) * k), round((t - v * s) * k)), edge)
    return base


def grid(im: Image.Image, box: tuple[int, int, int, int]) -> tuple[Image.Image, int]:
    """An enlarged crop with a grid in the image's own pixels, and how many times larger it is."""
    l, t, r, b = box
    crop = im.crop((l, t, r, b))
    k = max(1, round(1100 / max(crop.size)))
    big = crop.convert("RGB").resize((crop.width * k, crop.height * k), Image.LANCZOS)
    draw = ImageDraw.Draw(big)
    step = next(s for s in (5, 10, 20, 25, 50, 100, 200, 500, 1000) if max(crop.size) / s <= 16)
    for x in range((l // step + 1) * step, r, step):
        draw.line([((x - l) * k, 0), ((x - l) * k, big.height)], fill=(255, 0, 120))
        draw.text(((x - l) * k + 2, 2), str(x), fill=(255, 0, 120))
    for y in range((t // step + 1) * step, b, step):
        draw.line([(0, (y - t) * k), (big.width, (y - t) * k)], fill=(0, 140, 255))
        draw.text((2, (y - t) * k + 2), str(y), fill=(0, 140, 255))
    return big, k


def trace(image: Path, box: tuple[int, int, int, int] | None, out: Path, rows: int = 24) -> list[dict]:
    """Save an enlarged crop with a grid in the image's own pixels, and return where the figure is on each row."""
    im = Image.open(image).convert("RGBA")
    l, t, r, b = box or (0, 0, *im.size)
    grid(im, (l, t, r, b))[0].save(out)
    crop = im.crop((l, t, r, b))
    m = mask(crop, min(crop.height, 400))
    s = crop.height / len(m)
    result = []
    for i in range(rows):
        j = min(int((i + .5) * len(m) / rows), len(m) - 1)
        spans, start = [], None
        for x, v in enumerate(m[j] + [False]):
            if v and start is None:
                start = x
            elif not v and start is not None:
                spans.append([round(l + start * s, 1), round(l + x * s, 1)])
                start = None
        result.append({"y": round(t + j * s, 1), "spans": spans})
    return result


def has_colour(images: list[Image.Image], colour, distance: int = 26, share: float = .0004) -> bool:
    """Whether a tone covers a visible area of any of the pictures."""
    for im in images:
        small = im.convert("RGB")
        small.thumbnail((500, 500), Image.NEAREST)
        near = sum(n for n, p in small.getcolors(1 << 24) if max(abs(a - b) for a, b in zip(p, colour)) <= distance)
        if near >= share * small.width * small.height:
            return True
    return False
