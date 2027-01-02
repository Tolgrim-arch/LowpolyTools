"""How much a model looks like its reference, in numbers.

measure() reads the picture into a sheet of landmarks (eyes, mouth, chin) kept next to the character, before modelling. gauge()
turns landmarks and outline into proportions that do not depend on the size of the picture. The review gauges the picture and
the model with the same code, so both are compared like with like, and finish refuses a model that is too far.
"""
from __future__ import annotations

import colorsys
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import reference

ROWS = 300        # rows to which a picture is reduced before measuring
COLUMNS = 20      # across the middle 80% of the head, to follow the edge of the hair
REACH = 1.0       # heads under the chin that count for the width of the body
SKIN_NEAR = 34    # still skin, in the largest channel
HEAD_ROWS = .7    # of the way from crown to chin: lower down, shoulders, wings and raised hands join the head
FACING = 50       # degrees: up to here both eyes show, and a view needs its sheet
FRONTAL = 20      # degrees: past them widths depend on the depth of hair and face, and only heights are compared
HEIGHTS = ("heads_tall", "eye_line", "eye_height", "mouth_line", "mouth_height")
# What is compared: (largest difference allowed, what it says). "share" differences are relative: .2 is 20% more or less.
LIMITS = {
    "head_shape": (.16, "share", "width of head and hair / crown to chin"),
    "body_width": (.25, "share", "width of the body / width of head and hair; give the row the pose of the picture, or T-pose arms widen it"),
    "heads_tall": (.16, "share", "whole figure / crown to chin"),
    "eye_line": (.07, "plain", "height of the eyes, 0 at the crown and 1 at the chin"),
    "eye_gap": (.07, "plain", "between the centres of the eyes / width of the head"),
    "eye_width": (.06, "plain", "width of an eye with its lashes / width of the head"),
    "eye_height": (.06, "plain", "height of an eye with its lashes / crown to chin"),
    "mouth_line": (.07, "plain", "height of the mouth, 0 at the crown and 1 at the chin"),
    "mouth_width": (.06, "plain", "width of the mouth / width of the head"),
    "mouth_height": (.04, "plain", "height of the mouth / crown to chin"),
}
HAIR_EDGE = .12   # mean distance between both edges of the hair, as a share of crown to chin
COLOUR = 60       # largest channel


def path_for(name: str) -> Path:
    return Path(__file__).parent / "characters" / f"{name}.reference.json"


def identity(image: Path) -> str:
    return hashlib.sha256(Path(image).read_bytes()).hexdigest()[:12]


def sheets(name: str) -> dict:
    path = path_for(name)
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def _near(a, b, limit: int) -> bool:
    return max(abs(p - q) for p, q in zip(a, b)) <= limit


def _small(im: Image.Image) -> tuple[Image.Image, list[list[bool]]]:
    """The picture at ROWS rows, and the figure in it, with its holes filled: a white shirt on white paper is not a hole."""
    return im.convert("RGB").resize((max(1, round(im.width * ROWS / im.height)), ROWS), Image.BOX), reference.mask(im, ROWS, fill=True)


def _tones(pixels: list, n: int = 5) -> list[tuple[tuple, float]]:
    if not pixels:
        return []
    strip = Image.new("RGB", (len(pixels), 1))
    strip.putdata(pixels)
    q = strip.quantize(n)
    table = q.getpalette()
    return [(tuple(table[i * 3:i * 3 + 3]), c / len(pixels)) for c, i in sorted(q.getcolors(), reverse=True)]


def _blobs(spots: set) -> list[set]:
    out, left = [], set(spots)
    while left:
        stack = [left.pop()]
        blob = set(stack)
        while stack:
            x, y = stack.pop()
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1), (x + 1, y + 1), (x - 1, y - 1), (x + 1, y - 1), (x - 1, y + 1)):
                if q in left:
                    left.remove(q)
                    blob.add(q)
                    stack.append(q)
        out.append(blob)
    return out


def _box(blob) -> tuple[int, int, int, int]:
    xs, ys = zip(*blob)
    return min(xs), min(ys), max(xs) + 1, max(ys) + 1


def find(im: Image.Image, skin=None) -> dict:
    """A first guess of skin, eyes (viewer's left, right), mouth and chin, in shares of the picture. None where unsure."""
    small, solid = _small(im)
    px, (w, h) = small.load(), small.size
    figure = [(x, y) for y in range(h) for x in range(w) if solid[y][x]]
    out = {"skin": skin and list(skin), "eyes": None, "mouth": None, "chin": None}
    if not figure:
        return out
    if not skin:
        found = []
        for c, share in _tones([px[q] for q in figure], 16):
            hue, pale, light = colorsys.rgb_to_hsv(*(p / 255 for p in c))
            if (hue < .14 or hue > .95) and .05 < pale < .5 and light > .7 and share > .01:
                found.append((share * (light > .88 or .1), c))   # red or brown hair has the hue of skin, but is darker
        skin = max(found)[1] if found else None
        if not skin:
            return out
        out["skin"] = list(skin)
    flesh = _blobs({q for q in figure if _near(px[q], skin, SKIN_NEAR)})
    if not flesh:
        return out
    most = max(map(len, flesh))
    face = min((b for b in flesh if len(b) > .25 * most), key=lambda b: _box(b)[1])   # arms and legs are lower
    rows = {}
    for x, y in face:
        a, b = rows.get(y, (x, x))
        rows[y] = min(a, x), max(b, x)
    wide = max(b - a for a, b in rows.values())
    chin, widest = max(rows), max(rows, key=lambda y: (rows[y][1] - rows[y][0], y))
    size = lambda y: rows[y][1] - rows[y][0]
    for y in range(widest, max(rows) - 3):   # a neck in the tone of the face goes on below the chin with the same width
        if size(y) < .6 * wide and size(y + 3) >= .97 * size(y):
            chin = y
            break
    out["chin"] = (chin + 1) / h
    tall = chin - min(rows)
    inside = {(x, y) for y, (a, b) in rows.items() if y < chin for x in range(a, b) if not _near(px[x, y], skin, 45)}
    marks = [(b, _box(b)) for b in _blobs(inside) if len(b) >= 4]
    middle, best = None, 0
    for i, (a, p) in enumerate(marks):
        for b, q in marks[:i]:
            (l, r) = sorted((p, q))
            if l[2] > r[0] or abs(l[1] + l[3] - r[1] - r[3]) / 2 > .15 * tall or not .4 < len(a) / len(b) < 2.5:
                continue
            if max(l[2] - l[0], r[2] - r[0]) > .5 * wide or not .25 * wide < (r[0] + r[2] - l[0] - l[2]) / 2 < .8 * wide:
                continue
            if len(a) + len(b) > best:
                best, middle = len(a) + len(b), (l, r)
    if middle and best > .01 * wide * tall:
        l, r = middle
        out["eyes"] = [[b[0] / w, b[1] / h, b[2] / w, b[3] / h] for b in (l, r)]
        x, y = (l[0] + r[2]) / 2, max(l[3], r[3])
        low = [(b, q) for b, q in marks if q[1] > y + .05 * tall and abs((q[0] + q[2]) / 2 - x) < .2 * wide]
        if low:
            b = max(low, key=lambda m: len(m[0]))[1]
            out["mouth"] = [b[0] / w, b[1] / h, b[2] / w, b[3] / h]
    return out


def _span(row: list[bool], x: float) -> tuple[int, int] | None:
    """The stretch of figure at column x, or the closest one."""
    spans, start = [], None
    for i, v in enumerate([*row, False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            spans.append((start, i))
            start = None
    return min(spans, key=lambda s: max(s[0] - x, x - s[1], 0)) if spans else None


def _axis(marks: dict, solid, w: int, h: int) -> float:
    if marks.get("eyes"):
        return sum(b[0] + b[2] for b in marks["eyes"]) / 4 * w
    if marks.get("mouth"):
        return (marks["mouth"][0] + marks["mouth"][2]) / 2 * w
    row = _span(solid[min(round(marks["chin"] * h) - 2, h - 1)], w / 2) or (0, w)
    return sum(row) / 2


def reach(im: Image.Image, marks: dict) -> float:
    """Heads of figure that the picture shows under the chin, up to REACH."""
    small, solid = _small(im)
    crown, chin = _crown(marks, solid, *small.size), marks["chin"] * ROWS
    low = max((y for y, r in enumerate(solid) if any(r)), default=0) + 1
    return max(0, min(REACH, (low - chin) / max(1, chin - crown)))


def _crown(marks, solid, w, h) -> int:
    """The top of the figure over the face: horns, ears and raised hands at the sides do not count."""
    x = _axis(marks, solid, w, h)
    half = (marks["eyes"][1][0] - marks["eyes"][0][2]) / 2 * w if marks.get("eyes") else .05 * w
    return min((y for y in range(h) for i in range(max(0, round(x - half)), min(w, round(x + half) + 1)) if solid[y][i]), default=0)


def cut(solid) -> bool:
    """The figure goes on below the frame."""
    return sum(solid[-1]) > .02 * len(solid[-1])


def gauge(im: Image.Image, marks: dict, depth: float = REACH) -> dict:
    """Proportions of the figure in a picture. Measures that it does not allow are left out."""
    small, solid = _small(im)
    px, (w, h) = small.load(), small.size
    axis, crown, chin = _axis(marks, solid, w, h), _crown(marks, solid, w, h), marks["chin"] * h
    outlined = marks.get("head")
    if outlined:   # the background cannot be told from the figure: nothing that depends on its outline
        crown, solid = max(0, round(outlined[1] * h)), [[outlined[0] * w <= x < outlined[2] * w for x in range(w)]] * h
    tall = chin - crown
    spans = [s for y in range(crown, min(h, round(crown + HEAD_ROWS * tall))) if (s := _span(solid[y], axis))]
    if tall < 10 or not spans:
        raise ValueError("no head between the top of the figure and the chin: check --chin and the crop")
    left, right = min(spans, key=lambda s: s[0] - s[1])
    wide = right - left
    out = {"head_shape": wide / tall}
    body = sorted(s[1] - s[0] for y in range(round(chin + .12 * tall), min(h, round(chin + depth * tall))) if (s := _span(solid[y], axis)))
    if depth >= .3 and body and not outlined:
        out["body_width"] = body[len(body) // 4] / wide   # a narrow row: arms and wings widen the others
    if not outlined and not cut(solid):
        out["heads_tall"] = (max(y for y, r in enumerate(solid) if any(r)) + 1 - crown) / tall
    if marks.get("eyes"):
        a, b = marks["eyes"]
        out["eye_line"] = ((a[1] + a[3] + b[1] + b[3]) / 4 * h - crown) / tall
        out["eye_gap"] = (b[0] + b[2] - a[0] - a[2]) / 2 * w / wide
        out["eye_width"] = (a[2] - a[0] + b[2] - b[0]) / 2 * w / wide
        out["eye_height"] = (a[3] - a[1] + b[3] - b[1]) / 2 * h / tall
    if marks.get("mouth"):
        a = marks["mouth"]
        out["mouth_line"] = ((a[1] + a[3]) / 2 * h - crown) / tall
        out["mouth_width"] = (a[2] - a[0]) * w / wide
        out["mouth_height"] = (a[3] - a[1]) * h / tall
    out = {k: round(v, 3) for k, v in out.items()}

    zone = lambda top, low, part: [px[x, y] for y in range(max(0, round(top)), min(h, round(low))) if (s := _span(solid[y], axis))
                                   for x in range(s[0], s[1]) if abs(x - axis) < part * wide / 2]
    hair, clothes = _tones(zone(crown + .04 * tall, crown + .25 * tall, .8)), _tones(zone(chin + .2 * tall, chin + .6 * tall, .6))
    colours = {"skin": marks.get("skin"), "hair": [list(c) for c, s in hair if s >= .12], "clothes": [list(c) for c, s in clothes if s >= .12 and not outlined]}
    if marks.get("eyes"):
        inside = [px[x, y] for b in marks["eyes"] for y in range(round(b[1] * h), round(b[3] * h)) for x in range(round(b[0] * w), round(b[2] * w))
                  if 0 <= x < w and 0 <= y < h]
        vivid = [c for c in inside if max(c) > 70 and (max(c) - min(c)) / max(c) > .25 and not (marks.get("skin") and _near(c, marks["skin"], SKIN_NEAR))]
        if len(vivid) > .1 * len(inside):
            colours["iris"] = [list(c) for c, s in _tones(vivid, 3) if s >= .2]
    out["colours"] = {k: v for k, v in colours.items() if v}

    # Down each column of the head to the first skin: where the fringe and the locks beside the face end. 1 reaches the chin.
    skin = marks.get("skin")
    if skin and not outlined and not (hair and _near(hair[0][0], skin, SKIN_NEAR)):
        edge = []
        for i in range(COLUMNS):
            x = min(w - 1, max(0, round(left + _column(i) * wide)))
            top = next((y for y in range(crown, round(chin)) if solid[y][x]), None)
            end = top is not None and next((y for y in range(top, round(chin) - 1) if not solid[y][x] or
                                            all(_near(px[x, j], skin, SKIN_NEAR) for j in (y, y + 1))), None)
            edge.append(None if top is None or end and not solid[end][x] else round(((end or chin) - crown) / tall, 3))
        out["hair_edge"] = edge
        seen = [-1 if e is None else e for e in edge]
        out["hair_tips"] = [[round(_column(i), 2), e] for i, e in enumerate(seen) if e > .15 and e >= max(seen[max(0, i - 1):i + 2])
                            and e - min(seen[max(0, i - 2):i + 3]) > .03 and (i == 0 or seen[i - 1] != e)]
    return out


def save(name: str, view: str, sheet: dict) -> Path:
    path = path_for(name)
    path.write_text(json.dumps({**sheets(name), view: sheet}, indent=1) + "\n", encoding="utf-8")
    return path


def _column(i: int) -> float:
    return .1 + .8 * (i + .5) / COLUMNS


def compare(wanted: dict, own: dict, turned: bool = False) -> tuple[list[str], list[str]]:
    """(differences over the limit, worst first; all the measures compared) between two results of gauge()."""
    bad, seen = [], []
    for key, (limit, kind, meaning) in LIMITS.items():
        if key not in wanted or key not in own or turned and key not in HEIGHTS:
            continue
        a, b = wanted[key], own[key]
        off = abs(b - a) / max(a, 1e-6) if kind == "share" else abs(b - a)
        seen.append(key)
        if off > limit:
            bad.append((off / limit, f"{key} {b:.2f}, reference {a:.2f} ({meaning})"))
    if "hair_edge" in wanted and "hair_edge" in own and not turned:
        both = [(abs(a - b), i) for i, (a, b) in enumerate(zip(wanted["hair_edge"], own["hair_edge"])) if a is not None and b is not None]
        if both:
            seen.append("hair_edge")
            off, (far, i) = sum(d for d, _ in both) / len(both), max(both)
            if off > HAIR_EDGE:
                bad.append((off / HAIR_EDGE, f"hair_edge is {off:.2f} of the head away on average, most at {_column(i):.0%} of its width: "
                                             f"ends at {own['hair_edge'][i]:.2f}, reference {wanted['hair_edge'][i]:.2f}"))
    return [t for _, t in sorted(bad, reverse=True)], seen


def colours(pairs: list[tuple[dict, dict]]) -> tuple[list[str], list[str]]:
    """The same for the main tones of each zone, over all the views: a dim screenshot does not count against the finished
    picture, so one view that agrees is enough."""
    best = {}
    for wanted, own in pairs:
        for zone, tones in wanted["colours"].items():
            ours = own["colours"].get(zone)
            if ours:
                tones, ours = ([tones], [ours]) if zone == "skin" else (tones, ours)
                best.setdefault(zone, []).append(min((min(max(abs(p - q) for p, q in zip(a, b)) for b in ours), f"{zone} is {ours[0]}, reference {a}")
                                                     for a in tones))
    closest = {zone: min(found) for zone, found in best.items()}
    return [text for off, text in closest.values() if off > COLOUR], [f"{zone} colour" for zone in closest]


def head_match(a: Image.Image, one: dict, b: Image.Image, two: dict, depth: float) -> float:
    """Shared area of both figures with crown and chin at the same height, down to what both show: a figure cut by the frame
    has no height of its own to scale it by, and a head too small for its body shows as a body too large."""
    sets = []
    for im, marks in ((a, one), (b, two)):
        small, solid = _small(im)
        w, h = small.size
        axis, crown, chin = _axis(marks, solid, w, h), _crown(marks, solid, w, h), marks["chin"] * h
        k = (chin - crown) / 100
        sets.append({(c, r) for r in range(round(100 * (1 + depth))) if 0 <= (y := int(crown + r * k)) < h
                     for c in range(-250, 251) if 0 <= (x := round(axis + c * k)) < w and solid[y][x]})
    return len(sets[0] & sets[1]) / (len(sets[0] | sets[1]) or 1)


def to_crop(marks: dict, crop) -> dict:
    """Landmarks in shares of the whole picture, as shares of a crop of it."""
    l, t, r, b = crop
    box = lambda m: [(m[0] - l) / (r - l), (m[1] - t) / (b - t), (m[2] - l) / (r - l), (m[3] - t) / (b - t)]
    return {**marks, "head": marks.get("head") and box(marks["head"]), "chin": (marks["chin"] - t) / (b - t), "eyes": marks.get("eyes") and [box(e) for e in marks["eyes"]],
            "mouth": marks.get("mouth") and box(marks["mouth"])}


def draw(im: Image.Image, marks: dict, offset=(0, 0), scale=None) -> Image.Image:
    """The landmarks over the picture, to see at a glance whether they are in the right place."""
    w, h = scale or im.size
    pen, (ox, oy) = ImageDraw.Draw(im), offset
    wide = max(2, im.width // 350)
    for b, tone in [(e, (0, 90, 255)) for e in marks.get("eyes") or []] + ([(marks["mouth"], (255, 0, 160))] if marks.get("mouth") else []):
        pen.rectangle((b[0] * w - ox, b[1] * h - oy, b[2] * w - ox, b[3] * h - oy), outline=tone, width=wide)
    if marks.get("head"):
        b = marks["head"]
        pen.rectangle((b[0] * w - ox, b[1] * h - oy, b[2] * w - ox, b[3] * h - oy), outline=(0, 170, 70), width=wide)
    elif marks.get("chin"):
        pen.line((0, marks["chin"] * h - oy, im.width, marks["chin"] * h - oy), fill=(0, 170, 70), width=wide)
    return im


def measure(image: Path, box, given: dict, out: Path, skin=None) -> tuple[dict, dict]:
    """(sheet, proportions) of one view. `box`, and `given` eyes, mouth, chin and head, are in pixels of the picture, and win over
    the guess. In `given`, None means that the picture hides it."""
    with Image.open(image) as source:
        im = source.convert("RGBA")
    w, h = im.size
    l, t, r, b = box or (0, 0, w, h)
    if not (0 <= l < r <= w and 0 <= t < b <= h):
        raise ValueError(f"the box {l},{t},{r},{b} is not inside the picture, {w} x {h} pixels")
    crop = im.crop((l, t, r, b))
    marks = find(crop, skin)
    whole = lambda m: [(l + m[0] * (r - l)) / w, (t + m[1] * (b - t)) / h, (l + m[2] * (r - l)) / w, (t + m[3] * (b - t)) / h]
    sheet = {"image": identity(image), "crop": [round(v, 4) for v in (l / w, t / h, r / w, b / h)], "skin": marks["skin"],
             "chin": marks["chin"] and (t + marks["chin"] * (b - t)) / h, "eyes": marks["eyes"] and [whole(e) for e in marks["eyes"]],
             "mouth": marks["mouth"] and whole(marks["mouth"])}
    shares = lambda q: [q[0] / w, q[1] / h, q[2] / w, q[3] / h]
    if "chin" in given:
        sheet["chin"] = given["chin"] / h
    if "eyes" in given:
        sheet["eyes"] = given["eyes"] and sorted(shares(e) for e in given["eyes"])
    if "mouth" in given:
        sheet["mouth"] = given["mouth"] and shares(given["mouth"])
    if "head" in given:
        sheet["head"] = [round(v, 4) for v in shares(given["head"])]
        sheet["chin"] = sheet["head"][3]
    if sheet["eyes"] and not skin:   # between the eyes and the chin there is nothing but skin and the mouth
        one, two = sheet["eyes"]
        high, low = max(one[3], two[3]), sheet["chin"] or one[3] + (two[2] - one[0]) * w / h / 2
        part = (round((one[0] + one[2]) / 2 * w), round(high * h), round((two[0] + two[2]) / 2 * w), round((low * .8 + high * .2) * h) + 1)
        spot = im.convert("RGB").crop(part).tobytes()
        pixels = [tuple(spot[i:i + 3]) for i in range(0, len(spot), 3)]
        sheet["skin"] = list(_tones(pixels)[0][0])
    missing = [f"--{k}" for k in ("eyes", "mouth", "chin") if sheet[k] is None and k not in given]
    for k in ("eyes", "mouth", "chin"):
        if sheet[k]:
            sheet[k] = round(sheet[k], 4) if k == "chin" else [[round(v, 4) for v in e] for e in sheet[k]] if k == "eyes" else [round(v, 4) for v in sheet[k]]
    grid, k = reference.grid(im, (l, t, r, b))
    if "head" not in sheet:
        shape = Image.new("L", (_small(crop)[0].width, ROWS))
        shape.putdata([255 * v for row in _small(crop)[1] for v in row])
        shape = shape.resize(grid.size, Image.BILINEAR).point(lambda v: 255 * (v > 127))
        grid.paste((255, 220, 0), mask=ImageChops.difference(shape.filter(ImageFilter.MaxFilter(3)), shape.filter(ImageFilter.MinFilter(3))))
    draw(grid, sheet, (l * k, t * k), (w * k, h * k)).save(out)
    if missing:
        raise ValueError(f"could not find {' or '.join(m[2:] for m in missing)}. Read the pixels off the grid in {out} and pass {', '.join(missing)}"
                         " (or 'none' for eyes or a mouth that the picture hides)")
    return sheet, gauge(crop, to_crop(sheet, sheet["crop"]))
