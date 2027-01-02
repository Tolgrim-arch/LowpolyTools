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
HEAD_PIXELS = 130 # rows that the head should have at least; whole figures are measured larger for it, up to MOST_ROWS
MOST_ROWS = 720
COLUMNS = 20      # across .4 heads to each side of the middle of the face, to follow the edge of the hair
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
    "eye_gap": (.05, "plain", "between the centres of the eyes / crown to chin"),
    "eye_width": (.05, "plain", "width of an eye with its lashes / crown to chin"),
    "eye_height": (.03, "plain", "height of an eye with its lashes / crown to chin"),
    "mouth_line": (.07, "plain", "height of the mouth, 0 at the crown and 1 at the chin"),
    "mouth_width": (.06, "plain", "width of the mouth / crown to chin"),
    "mouth_height": (.04, "plain", "height of the mouth / crown to chin"),
    "face_width": (.1, "plain", "width of the bare face under the eyes, between the locks / crown to chin"),
    "jaw_width": (.1, "plain", "width of the bare face just over the chin / crown to chin"),
    "neck_width": (.12, "plain", "width of the neck, or of the collar that hides it / crown to chin"),
    "brow_line": (.07, "plain", "height of the brows, 0 at the crown and 1 at the chin"),
    "brow_gap": (.06, "plain", "between the centres of the brows / crown to chin"),
    "brow_width": (.06, "plain", "width of a brow / crown to chin"),
    "brow_height": (.04, "plain", "height of a brow from its lowest to its highest dot / crown to chin"),
    "lid_slope": (.16, "plain", "rise of the upper lid from the nose outwards / width of the eye: above 0 fierce, below 0 gentle"),
    "eye_open": (.16, "plain", "height between the lids at the middle / width of the eye"),
    "eye_white": (.16, "plain", "share of white in the eye: wide white reads as surprise or innocence"),
    "lid_weight": (.16, "plain", "share of dark line in the box of the eye"),
    "iris_shown": (.2, "plain", "height of the iris that shows / its width: about 1 is wide open, .7 a lid over the top of it"),
    "lower_line": (.35, "plain", "share of the eye closed by a dark line below: a full ring reads as round and surprised"),
    "brow_slope": (.22, "plain", "rise of the brow from the nose outwards / its width: above 0 fierce, below 0 sad"),
}
GAZE = ("lid_slope", "eye_open", "eye_white", "lid_weight", "iris_shown", "lower_line", "brow_slope", "brow_line", "brow_gap", "brow_width", "brow_height")
EYE_PIXELS = 12   # narrower eyes do not show a gaze
ABOVE = 1.3       # heights of the eye over it where its brow is looked for
OUTLINE = .25     # mean difference in width over the body, in heads
STEP = .25        # heads from one height of the body to the next
HAIR_EDGE = .12   # mean distance between both edges of the hair, as a share of crown to chin
HEAD_OUTLINE = .1 # mean difference of each side of the head, with hair, horns and hat, in heads
LOCKS = .15       # mean distance between the tips of the locks, in heads
LOCK_NEAR = .14   # a lock further to the side than this is another lock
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


def _small(im: Image.Image, rows: int = ROWS) -> tuple[Image.Image, list[list[bool]]]:
    """The picture at so many rows, and the figure in it, with its holes filled: a white shirt on white paper is not a hole."""
    known = im.__dict__.setdefault("_measured", {})   # the same picture is asked for many times
    if rows not in known:
        known[rows] = im.convert("RGB").resize((max(1, round(im.width * rows / im.height)), rows), Image.BOX), reference.mask(im, rows, fill=True)
    return known[rows]


def _rows(marks: dict) -> int:
    """Rows at which the head is large enough to measure."""
    box = marks.get("head")
    share = marks["chin"] - box[1] if box else 2.6 * (marks["chin"] - sum(e[1] + e[3] for e in marks["eyes"]) / 4) if marks.get("eyes") else 1
    return round(min(MOST_ROWS, max(ROWS, HEAD_PIXELS / max(share, .01))))


def _tones(pixels: list, n: int = 5) -> list[tuple[tuple, float]]:
    if not pixels:
        return []
    strip = Image.new("RGB", (len(pixels), 1))
    strip.putdata(pixels)
    q = strip.quantize(n)
    table = q.getpalette()
    return [(tuple(table[i * 3:i * 3 + 3]), c / len(pixels)) for c, i in sorted(q.getcolors(), reverse=True)]


def _pixels(im: Image.Image) -> list[tuple]:
    raw = im.convert("RGB").tobytes()
    return [tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)]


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


def find(im: Image.Image, skin=None, face=None) -> dict:
    """A first guess of skin, eyes (viewer's left, right), mouth and chin, in shares of the picture. None where unsure.
    The face is found in the whole figure first, and then read again close up, where a small one has pixels enough. With `face`, a rough box of it in shares of the picture, only there."""
    close = im.convert("RGB")
    size = im.size * 2
    def read(zone, tone):
        box = [round(v * n) for v, n in zip(zone, size)]
        if box[2] - box[0] < 12 or box[3] - box[1] < 12:
            return None, 0
        marks, sure = _features(close.crop(box), tone)
        back = lambda m: [(box[i % 2] + v * (box[i % 2 + 2] - box[i % 2])) / size[i % 2] for i, v in enumerate(m)]
        return {"skin": list(tone), "eyes": marks["eyes"] and [back(e) for e in marks["eyes"]], "mouth": marks["mouth"] and back(marks["mouth"]),
                "chin": marks["chin"] and back([0, marks["chin"]])[1]}, sure
    if face:
        l, t, r, b = face
        spot = close.crop([round(v * n) for v, n in zip((l + .2 * (r - l), t + .3 * (b - t), r - .2 * (r - l), b - .1 * (b - t)), size)])
        zone = [max(0, l - .15 * (r - l)), max(0, t - .1 * (b - t)), min(1, r + .15 * (r - l)), min(1, b + .15 * (b - t))]
        tones = [tuple(skin)] if skin else [c for c, share in _tones(_pixels(spot), 8) if share > .08 and sum(c) > 300]
        return max((read(zone, c) for c in tones), key=lambda q: q[1], default=({"skin": None, "eyes": None, "mouth": None, "chin": None}, 0))[0] \
            or {"skin": None, "eyes": None, "mouth": None, "chin": None}
    small, solid = _small(im)
    px, (w, h) = small.load(), small.size
    figure = [(x, y) for y in range(h) for x in range(w) if solid[y][x]]
    out = {"skin": skin and list(skin), "eyes": None, "mouth": None, "chin": None}
    tones = [tuple(skin)] if skin else []
    if not skin and figure:
        found = []
        for c, share in _tones([px[q] for q in figure], 24):
            hue, pale, light = colorsys.rgb_to_hsv(*(p / 255 for p in c))
            if (hue < .14 or hue > .95) and .03 < pale < .5 and light > .7 and share > .004:
                found.append((share * (light > .88 or .1), c))   # red or brown hair has the hue of skin, but is darker
        for _, c in sorted(found, reverse=True):
            if all(not _near(c, other, 14) for other in tones):
                tones.append(c)
    best = None
    for tone in tones[:4]:
        flesh = [b for b in _blobs({q for q in figure if _near(px[q], tone, SKIN_NEAR)}) if len(b) >= 12]
        most = max(map(len, flesh), default=0)
        for blob in sorted((b for b in flesh if len(b) > .08 * most), key=lambda b: _box(b)[1])[:3]:   # arms and legs are lower
            a, b, c, d = _box(blob)
            d = min(d, b + 2 * (c - a))   # a neckline may go on below the face
            side = .5 * (c - a)
            zone = [max(0, a - side) / w, max(0, b - 1.2 * side) / h, min(w, c + side) / w, min(h, d + .6 * side) / h]
            marks, sure = read(zone, tone)
            if marks and (best is None or sure * (1 - .3 * b / h) > best[0]):
                best = sure * (1 - .3 * b / h), marks
    return best[1] if best else out


def _features(im: Image.Image, skin) -> tuple[dict, float]:
    """Eyes, mouth and chin in a close-up of a face, in shares of it, and how sure: 0 without a pair of eyes."""
    out, rows_ = {"eyes": None, "mouth": None, "chin": None}, 240
    small = im.resize((max(1, round(im.width * rows_ / im.height)), rows_), Image.BICUBIC)
    px, (w, h) = small.load(), small.size
    flesh = _blobs({(x, y) for y in range(h) for x in range(w) if _near(px[x, y], skin, SKIN_NEAR)})
    if not flesh:
        return out, 0
    face, rows = max(flesh, key=len), {}
    l, t, r, b = _box(face)
    face = set().union(*(f for f in flesh if len(f) > 20 and _box(f)[0] >= l - 4 and _box(f)[2] <= r + 4 and _box(f)[3] <= b and _box(f)[1] >= t - .3 * (r - l)))
    for x, y in face:   # a lock or the lashes may split the skin in several patches
        a, c = rows.get(y, (x, x))
        rows[y] = min(a, x), max(c, x)
    size = lambda y: rows[y][1] - rows[y][0] if y in rows else 0
    wide = max(map(size, rows))
    chin, widest = max(rows), max(rows, key=lambda y: (size(y), y))
    for y in range(widest, max(rows) - 8):   # a neck in the tone of the face goes on below the chin with the same width
        if size(y) < .6 * wide and size(y + 8) >= .97 * size(y):
            chin = y
            break
    out["chin"] = (chin + 1) / h
    tall = chin - min(rows)
    hair = [c for c, share in _tones([px[x, y] for y in range(0, max(1, min(rows))) for x in range(rows[min(rows)][0], rows[min(rows)][1] + 1)], 4) if share > .2]
    inside = {(x, y) for y, (a, c) in rows.items() if y < chin for x in range(a, c) if not _near(px[x, y], skin, 45)}
    around = lambda y: [rows[j] for j in range(y - 24, y + 25) if j in rows]   # lashes may reach past the skin of their own rows
    broader = {(x, y) for y in rows if y < chin for x in range(min(a for a, _ in around(y)), max(c for _, c in around(y)) + 1) if not _near(px[x, y], skin, 45)}
    bald = lambda spots: {q for q in spots if not any(_near(px[q], c, 40) for c in hair)}
    sure = 0
    for spots, last in ((inside, False), (bald(inside), False), (bald(broader), True)):   # without the hair, for a fringe that touches the lashes
        if last and sure:
            break
        marks = [(m, _box(m)) for m in _blobs(spots) if len(m) >= 12]
        for i, (a, p) in enumerate(marks):
            for c, q in marks[:i]:
                one, two = sorted((p, q))
                apart, broad = (two[0] + two[2] - one[0] - one[2]) / 2, max(one[2] - one[0], two[2] - two[0])
                if one[2] > two[0] or abs(one[1] + one[3] - two[1] - two[3]) / 2 > .2 * apart or not .4 < len(a) / len(c) < 2.5:
                    continue
                if broad > .5 * wide or not .3 * wide < apart < .85 * wide or (one[1] + one[3]) / 2 > min(rows) + .8 * tall:
                    continue
                level = 1 - abs(one[1] + one[3] - two[1] - two[3]) / 2 / apart
                score = (len(a) + len(c)) / (wide * wide) * level * min(len(a) / len(c), len(c) / len(a))
                solid = (one[3] - one[1] > .08 * wide) + (broad > .15 * wide)
                if score * solid > sure and score > .01:
                    sure, out["eyes"] = score * solid, [[m[0] / w, m[1] / h, m[2] / w, m[3] / h] for m in (one, two)]
                    x, y = (one[0] + two[2]) / 2, max(one[3], two[3])
                    low = [(n, o) for n, o in marks if o[1] > y + .03 * tall and o[3] < chin and abs((o[0] + o[2]) / 2 - x) < .2 * wide and o[2] - o[0] > .04 * wide]
                    m = max(low, key=lambda m: (m[1][2] - m[1][0]) * (m[1][1] - y))[1] if low else None   # wide and low: not the nose
                    out["mouth"] = m and [m[0] / w, m[1] / h, m[2] / w, m[3] / h]
    return out, sure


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
    half = (marks["eyes"][1][0] - marks["eyes"][0][2]) / 2 * w if marks.get("eyes") else .35 * (marks["chin"] * h - next((y for y, r in enumerate(solid) if any(r)), 0))   # from the side the top is behind the chin
    return min((y for y in range(h) for i in range(max(0, round(x - half)), min(w, round(x + half) + 1)) if solid[y][i]), default=0)


def cut(solid) -> bool:
    """The figure goes on below the frame."""
    return sum(solid[-1]) > .02 * len(solid[-1])


def gauge(im: Image.Image, marks: dict, depth: float = REACH) -> dict:
    """Proportions of the figure in a picture. Measures that it does not allow are left out."""
    small, solid = _small(im, _rows(marks))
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
    clipped = not outlined and (left == 0 or right == w)   # the frame cuts the hair: its width is not in the picture
    out = {} if clipped else {"head_shape": wide / tall}
    body = sorted(s[1] - s[0] for y in range(round(chin + .12 * tall), min(h, round(chin + depth * tall))) if (s := _span(solid[y], axis)))
    if depth >= .3 and body and not outlined and not clipped:
        out["body_width"] = body[len(body) // 4] / wide   # a narrow row: arms and wings widen the others
    if not outlined and not cut(solid):
        out["heads_tall"] = (max(y for y, r in enumerate(solid) if any(r)) + 1 - crown) / tall
    outline = []
    if not outlined:   # width of the whole figure at each height under the chin, in heads, gaps left out
        y = chin + STEP * tall / 2
        while y < h - 1 and len(outline) < 40:
            full = sum(sum(solid[j]) for j in range(round(y) - 1, round(y) + 2) if 0 <= j < h) / 3
            if not full:
                break
            outline.append(None if solid[round(y)][0] or solid[round(y)][-1] else round(full / tall, 2))
            y += STEP * tall
    if marks.get("eyes"):
        a, b = marks["eyes"]
        out["eye_line"] = ((a[1] + a[3] + b[1] + b[3]) / 4 * h - crown) / tall
        out["eye_gap"] = (b[0] + b[2] - a[0] - a[2]) / 2 * w / tall
        out["eye_width"] = (a[2] - a[0] + b[2] - b[0]) / 2 * w / tall
        out["eye_height"] = (a[3] - a[1] + b[3] - b[1]) / 2 * h / tall
    if marks.get("mouth"):
        a = marks["mouth"]
        out["mouth_line"] = ((a[1] + a[3]) / 2 * h - crown) / tall
        out["mouth_width"] = (a[2] - a[0]) * w / tall
        out["mouth_height"] = (a[3] - a[1]) * h / tall
    out = {k: round(v, 3) for k, v in out.items()} | (_gaze(im, marks, crown / h, tall / h) if marks.get("eyes") and marks.get("skin") else {})
    if outline:
        out["outline"] = outline
    lines = []   # what was measured, in shares of the picture, to draw it
    def width(key, y, inside, gap):
        """From the middle of the face outwards while the pixels are `inside`, over gaps as wide as a feature of the face."""
        ends, y = [], round(y)
        if not 0 <= y < h:
            return
        for way in (-1, 1):
            last, x = None, round(axis)
            while 0 <= x < w and abs(x - (round(axis) if last is None else last)) <= gap * tall:
                last = x if inside(px[x, y], x, y) else last
                x += way
            if last is None or last in (0, w - 1):
                return
            ends.append(last)
        out[key] = round((ends[1] - ends[0] + 1) / tall, 3)
        lines.append([ends[0] / w, y / h, (ends[1] + 1) / w, y / h])
    if marks.get("skin"):
        flesh = lambda c, x, y: _near(c, marks["skin"], SKIN_NEAR)
        low = max(e[3] for e in marks["eyes"]) * h if marks.get("eyes") else crown + .75 * tall
        width("face_width", low + .2 * (chin - low), flesh, .12)
        width("jaw_width", chin - .1 * tall, flesh, .06)
    out["px"] = {"head": round(wide / h, 4), "tall": round(tall / h, 4), "crown": round(crown / h, 4)}   # shares of the height of the picture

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
            x = round(axis + _column(i) * tall)
            if not 0 <= x < w:
                edge.append(None)
                continue
            top = next((y for y in range(crown, round(chin)) if solid[y][x]), None)
            end = top is not None and next((y for y in range(top, round(chin) - 1) if not solid[y][x] or
                                            all(_near(px[x, j], skin, SKIN_NEAR) for j in (y, y + 1))), None)
            edge.append(None if top is None or end and not solid[end][x] else round(((end or chin) - crown) / tall, 3))
        out["hair_edge"] = edge
        seen = [-1 if e is None else e for e in edge]
        out["hair_tips"] = [[round(_column(i), 2), e, round(.8 / COLUMNS * _run(seen, i), 2)] for i, e in enumerate(seen) if e > .15 and e >= max(seen[max(0, i - 1):i + 2])
                            and e - min(seen[max(0, i - 2):i + 3]) > .03 and (i == 0 or seen[i - 1] != e)]
        lines += [[(axis + x * tall - 2) / w, (crown + e * tall) / h, (axis + x * tall + 2) / w, (crown + e * tall) / h] for x, e, _ in out["hair_tips"]]
    throat = _tones([px[x, y] for y in range(round(chin + .04 * tall), min(h, round(chin + .12 * tall))) for x in range(max(0, round(axis - .08 * tall)), min(w, round(axis + .08 * tall)))])
    if throat and not any(_near(throat[0][0], c, 30) for c, _ in hair):   # a lock that hides the neck
        width("neck_width", chin + .08 * tall, lambda c, x, y: _near(c, throat[0][0], 24), .07)
    if not outlined and marks.get("eyes"):   # each side of the head at each height, horns and hat included
        out["head_outline"] = [[*(None if not r or r[0] == 0 or r[-1] == w - 1 else round(abs(v) / tall, 2) for v in ((axis - r[0], r[-1] - axis) if r else (0, 0)))]
                               for i in range(-4, 10) for r in [_wide(solid, round(crown + (i + .5) * tall / 10), axis, 1.1 * tall)]]
    out["lines"] = lines
    return out


def _wide(solid, y: int, axis: float, reach_: float) -> list[int]:
    return [x for x, v in enumerate(solid[y]) if v and abs(x - axis) < reach_] if 0 <= y < len(solid) else []


def _run(edge: list[float], i: int) -> int:
    """Columns of the lock that ends in column i, a tenth of a head over its tip."""
    a = b = i
    while a > 0 and edge[a - 1] > edge[i] - .1:
        a -= 1
    while b + 1 < len(edge) and edge[b + 1] > edge[i] - .1:
        b += 1
    return b - a + 1


def _gaze(im: Image.Image, marks: dict, crown: float = 0, tall: float = 1) -> dict:
    """What gives a look its attitude, read in the boxes of both eyes and just above them. The mean of both eyes, so that a
    head that leans does not count."""
    w, h, skin = *im.size, marks["skin"]
    if min((e[2] - e[0]) * w for e in marks["eyes"]) < EYE_PIXELS:
        return {}
    light = lambda c: .3 * c[0] + .59 * c[1] + .11 * c[2]
    dark = .42 * light(skin)
    found, middles = {k: [] for k in GAZE}, []
    for side, (l, t, r, b) in enumerate(marks["eyes"]):
        high, n = (b - t) * h, 64
        zone = im.convert("RGB").crop((round(l * w), round(t * h - ABOVE * high), round(r * w), round(b * h)))
        k = n / zone.width
        eye = zone.resize((n, max(8, round(zone.height * k))), Image.BOX)
        px, top = eye.load(), round(eye.height * ABOVE / (1 + ABOVE))
        ink = lambda x, y: light(px[x, y]) < dark
        out = lambda x: (x + .5) / n if side else 1 - (x + .5) / n   # from the nose outwards
        lid, opening, white, line, below, iris = [], [], 0, 0, [], []
        for x in range(n):
            column = [ink(x, y) for y in range(top, eye.height)]
            line += sum(column)
            white += sum(light(px[x, y]) > 195 and max(px[x, y]) - min(px[x, y]) < 42 and not _near(px[x, y], skin, 22) for y in range(top, eye.height))
            iris += [(x, y) for y in range(top, eye.height) if not column[y - top] and max(px[x, y]) - min(px[x, y]) > .38 * max(px[x, y])]
            if any(column):
                first = column.index(True)
                lid.append((out(x), -first / n))
                end = next((i for i in range(first, len(column)) if not column[i]), None)
                if .3 < (x + .5) / n < .7:
                    below.append(end is not None and any(column[end + 2:]))
                if end is not None and .3 < (x + .5) / n < .7:
                    low = next((i for i in range(len(column) - 1, end, -1) if not _near(px[x, top + i], skin, 30) and not column[i]), end)
                    opening.append((low - end) / n)
        area = n * (eye.height - top)
        found["eye_white"].append(white / area)
        found["lid_weight"].append(line / area)
        if len(lid) > .5 * n:
            found["lid_slope"].append(_slope(lid))
        iris = max(_blobs({(x + i, y) for x, y in iris for i in range(-6, 7)}), key=len, default=())   # a slit pupil does not split it
        if len(iris) > .05 * area:
            l_, t_, r_, b_ = _box(iris)
            found["iris_shown"].append((b_ - t_) / max(1, r_ - l_ - 12))
        if below:
            found["lower_line"].append(sum(below) / len(below))
        if opening:
            found["eye_open"].append(sorted(opening)[len(opening) // 2])
        brow = [q for q in _blobs({(x, y) for x in range(n) for y in range(round(top * .95)) if ink(x, y)}) if _box(q)[1] > 0]
        brow = max(brow, key=len, default=set())
        if brow and _box(brow)[2] - _box(brow)[0] > .5 * n and _box(brow)[3] - _box(brow)[1] < .7 * n:
            found["brow_slope"].append(_slope([(out(x), -y / n) for x, y in brow]))
            a, c, d, e = _box(brow)
            heads = lambda dots: dots / k / h / tall
            middles.append(l * w / h / tall + heads((a + d) / 2))
            found["brow_line"].append((t - crown) / tall + heads((c + e) / 2 - top))
            found["brow_width"].append(heads(d - a))
            found["brow_height"].append(heads(e - c))
    if len(middles) == 2:
        found["brow_gap"] = [middles[1] - middles[0]] * 2
    return {key: round(sum(v) / 2, 3) for key, v in found.items() if len(v) == 2}


def _slope(points) -> float:
    a, b = (sum(c) / len(points) for c in zip(*points))
    return sum((x - a) * (y - b) for x, y in points) / (sum((x - a) ** 2 for x, _ in points) or 1)


def save(name: str, view: str, sheet: dict) -> Path:
    path = path_for(name)
    path.write_text(json.dumps({**sheets(name), view: sheet}, indent=1) + "\n", encoding="utf-8")
    return path


def _column(i: int) -> float:
    """Where column i lies, in heads from the middle of the face."""
    return .8 * (i + .5) / COLUMNS - .4


def compare(wanted: dict, own: dict, turned: bool = False, units: dict | None = None) -> dict:
    """{"off": differences over the limit, worst first, "seen": measures compared, "score": 1 if all are equal, .5 if all are at
    their limit} between two results of gauge(). With `units` (metres in the height of the render, and dots of the face in it)
    each difference also says how much to change the model."""
    bad, seen, near = [], [], []
    def note(key, off, text):
        seen.append(key)
        near.append(max(0, 1 - off / 2))
        if off > 1:
            bad.append((off, text))
    for key, (limit, kind, meaning) in LIMITS.items():
        if key not in wanted or key not in own or turned and key not in HEIGHTS + GAZE:
            continue
        a, b = wanted[key], own[key]
        off = abs(b - a) / max(a, 1e-6) if kind == "share" else abs(b - a)
        note(key, off / limit, f"{key} {b:.2f}, reference {a:.2f} ({meaning}){_advice(key, a, b, own['px'], units)}")
    if "hair_edge" in wanted and "hair_edge" in own and not turned:
        both = [(abs(a - b), i) for i, (a, b) in enumerate(zip(wanted["hair_edge"], own["hair_edge"])) if a is not None and b is not None]
        if both:
            off, worst = sum(d for d, _ in both) / len(both), sorted(both, reverse=True)[:3]
            note("hair_edge", off / HAIR_EDGE, f"hair_edge is {off:.2f} of the head away on average; it ends at " + ", ".join(
                f"{own['hair_edge'][i]:.2f} instead of {wanted['hair_edge'][i]:.2f} at {_column(i):+.2f} heads from the middle" for _, i in sorted(worst, key=lambda q: q[1])))
    if wanted.get("outline") and own.get("outline") and not turned:
        both = [(abs(a - b), i) for i, (a, b) in enumerate(zip(wanted["outline"], own["outline"])) if a is not None and b is not None]
        if both:
            off, worst = sum(d for d, _ in both) / len(both), sorted(both, reverse=True)[:3]
            metres = f" ({own['px']['tall'] * units['metres']:.3f} m in the model)" if units else ""
            note("outline", off / OUTLINE, f"outline is {off:.2f} heads{metres} too wide or narrow on average; under the chin " + ", ".join(
                f"at {(i + .5) * STEP:.2f} heads it is {own['outline'][i]:.2f} wide instead of {wanted['outline'][i]:.2f}" for _, i in sorted(worst, key=lambda q: q[1])))
    if wanted.get("head_outline") and own.get("head_outline") and not turned:
        both = [(b - a, side, i) for side in (0, 1) for i, (p, q) in enumerate(zip(wanted["head_outline"], own["head_outline"]))
                for a, b in [(p[side], q[side])] if a is not None and b is not None]
        if both:
            off, worst = sum(abs(d) for d, _, _ in both) / len(both), sorted(both, key=lambda q: -abs(q[0]))[:3]
            size = lambda d: f"{abs(d) * own['px']['tall'] * units['metres']:.3f} m" if units else f"{abs(d):.2f} heads"
            note("head_outline", off / HEAD_OUTLINE, f"head_outline (hair, horns and hat) is {off:.2f} heads away on average; " + ", ".join(
                f"{'left' if not side else 'right'} side {size(d)} too {'wide' if d > 0 else 'narrow'} at {(i - 3.5) / 10:+.2f} heads from the crown" for d, side, i in worst))
    if wanted.get("hair_tips") and own.get("hair_tips") and not turned:
        pairs = locks(wanted, own)
        off = sum(d for d, _ in pairs) / len(pairs)
        note("locks", off / LOCKS, f"locks end {off:.2f} heads away on average: " + "; ".join(t for d, t in sorted(pairs, reverse=True)[:3]))
    return {"off": [t for _, t in sorted(bad, reverse=True)], "seen": seen, "score": round(sum(near) / len(near), 3) if near else None}


def locks(wanted: dict, own: dict) -> list[tuple[float, str]]:
    """Each lock of the picture over the face, with the closest one of the model: (distance between tips, what to change)."""
    out = []
    for x, y, wide in wanted["hair_tips"]:
        near = [t for t in own["hair_tips"] if abs(t[0] - x) <= LOCK_NEAR]
        if not near:
            out.append((LOCK_NEAR, f"lock at {x:+.2f}: the model has none there, it should end at {y:.2f}"))
            continue
        a, b, c = min(near, key=lambda t: abs(t[0] - x) + abs(t[1] - y))
        out.append((min(.3, ((a - x) ** 2 + (b - y) ** 2) ** .5), f"lock at {x:+.2f}: ends at {y:.2f} and is {wide:.2f} wide; in the model at {a:+.2f}, {b:.2f} and {c:.2f}"))
    return out


PIECES = (("head", ("head_shape", "heads_tall", "head_outline")), ("hair", ("hair_edge", "locks")), ("face", ("face_width", "jaw_width")),
          ("brows", ("brow_line", "brow_gap", "brow_width", "brow_height", "brow_slope")),
          ("eyes", ("eye_line", "eye_gap", "eye_width", "eye_height", "lid_slope", "eye_open", "iris_shown", "eye_white", "lid_weight", "lower_line")),
          ("mouth", ("mouth_line", "mouth_width", "mouth_height")), ("neck", ("neck_width",)), ("body", ("body_width", "outline")))


def table(wanted: dict, own: dict, turned: bool = False, units: dict | None = None) -> list[str]:
    """Piece by piece, the picture and the model: one line for each measure, with what to change even inside the limit."""
    out = []
    for piece, keys in PIECES:
        for key in keys:
            if key in LIMITS and key in wanted and not (turned and key not in HEIGHTS + GAZE):
                a, b = wanted[key], own.get(key)
                limit, kind, _ = LIMITS[key]
                off = None if b is None else (abs(b - a) / max(a, 1e-6) if kind == "share" else abs(b - a)) / limit
                out.append(f"{piece:<6}{key:<13}{a:6.2f}{'     -' if b is None else f'{b:6.2f}'}  " +
                           ("not seen in the model" if b is None else ("ok" if off < .5 else "near" if off <= 1 else "OFF") + (_advice(key, a, b, own["px"], units) if off >= .5 else "")))
            elif key == "locks" and wanted.get("hair_tips") and own.get("hair_tips") and not turned:
                out += [f"{piece:<6}{text}" for _, text in locks(wanted, own)]
            elif key in ("head_outline", "outline") and wanted.get(key) and own.get(key) and not turned:
                flat = lambda q: " ".join("-" if v is None else f"{v:.2f}" for v in q)
                for name, pick in ((" left", 0), (" right", 1)) if key == "head_outline" else (("", None),):
                    for who, data in (("picture", wanted), ("model", own)):
                        out.append(f"{piece:<6}{key}{name}, {who}: " + flat([v if pick is None else v[pick] for v in data[key]]))
    return out


def _advice(key: str, a: float, b: float, px: dict, units: dict | None) -> str:
    """The same difference in the units of the model."""
    if not units:
        return ""
    down = (b - a) * px["tall"]
    dots = lambda share: f"{abs(share) * units['dots']:.1f} dots"
    metres = lambda share: f"{abs(share) * units['metres']:.3f} m"
    return {"eye_gap": lambda: f": each eye {dots(down / 2)} {'inwards' if b > a else 'outwards'}",
            "eye_width": lambda: f": {dots(down)} {'narrower' if b > a else 'wider'}",
            "mouth_width": lambda: f": {dots(down)} {'narrower' if b > a else 'wider'}",
            "eye_height": lambda: f": {dots(down)} {'lower' if b > a else 'taller'} from edge to edge",
            "mouth_height": lambda: f": {dots(down)} {'thinner' if b > a else 'taller'}",
            "eye_line": lambda: f": {dots(down)} {'up' if b > a else 'down'}",
            "mouth_line": lambda: f": {dots(down)} {'up' if b > a else 'down'}",
            "head_shape": lambda: f": {metres(down)} {'narrower' if b > a else 'wider'}",
            "face_width": lambda: f": locks {metres(down / 2)} {'further in' if b > a else 'further out'} on each side, or the cheeks",
            "jaw_width": lambda: f": {metres(down)} {'narrower' if b > a else 'wider'}",
            "neck_width": lambda: f": {metres(down)} {'narrower' if b > a else 'wider'}",
            "brow_line": lambda: f": {dots(down)} {'up' if b > a else 'down'}",
            "brow_gap": lambda: f": each brow {dots(down / 2)} {'inwards' if b > a else 'outwards'}",
            "brow_width": lambda: f": {dots(down)} {'narrower' if b > a else 'wider'}",
            "brow_height": lambda: f": {dots(down)} {'flatter' if b > a else 'taller'}",
            "body_width": lambda: f": body {metres((b - a) * px['head'])} {'narrower' if b > a else 'wider'}, or a larger head"}.get(key, lambda: "")()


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


def _around(marks: dict, shape: float) -> list[float] | None:
    """The zone of the face, in shares of a picture `shape` times wider than high."""
    if not marks.get("eyes") or not marks.get("chin"):
        return None
    one, two = marks["eyes"]
    wide = two[2] - one[0]
    return [one[0] - .5 * wide, min(one[1], two[1]) - .6 * wide * shape, two[2] + .5 * wide, marks["chin"] + .2 * wide * shape]


def closeup(picture: Image.Image, marks: dict, px: dict, lines=(), height: int = 640) -> Image.Image:
    """The head alone with its landmarks, at the same size in every picture, so that two of them can be compared side by side."""
    w, h = picture.size
    tall = px["tall"] * h
    middle = sum(e[0] + e[2] for e in marks["eyes"]) / 4 * w if marks.get("eyes") else w / 2
    box = (middle - .8 * tall, px["crown"] * h - .1 * tall, middle + .8 * tall, px["crown"] * h + 1.3 * tall)
    k = height / (box[3] - box[1])
    im = picture.convert("RGB").transform((round((box[2] - box[0]) * k), height), Image.EXTENT, box, Image.BILINEAR)
    pen = ImageDraw.Draw(im)
    for a, b, c, d in lines:
        pen.line((a * w * k - box[0] * k, b * h * k - box[1] * k, c * w * k - box[0] * k, d * h * k - box[1] * k), fill=(0, 255, 255), width=3)
    return draw(im, marks, (box[0] * k, box[1] * k), (w * k, h * k))


def measure(image: Path, box, given: dict, out: Path, skin=None) -> tuple[dict, dict]:
    """(sheet, proportions) of one view. `box`, and `given` eyes, mouth, chin, head and at (a rough box of the face), are in pixels of the picture, and win over
    the guess. In `given`, None means that the picture hides it."""
    from . import skull
    with Image.open(image) as source:
        im = source.convert("RGBA")
    w, h = im.size
    l, t, r, b = box or (0, 0, w, h)
    if not (0 <= l < r <= w and 0 <= t < b <= h):
        raise ValueError(f"the box {l},{t},{r},{b} is not inside the picture, {w} x {h} pixels")
    crop = im.crop((l, t, r, b))
    face = given.get("at") and [given["at"][0] / w, given["at"][1] / h, given["at"][2] / w, given["at"][3] / h]
    marks = find(crop, skin, face and [(face[0] * w - l) / (r - l), (face[1] * h - t) / (b - t), (face[2] * w - l) / (r - l), (face[3] * h - t) / (b - t)])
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
        sheet["skin"] = list(_tones(_pixels(im.crop(part)))[0][0])
    if given.get("bald"):
        sheet["bald"] = True
    missing = [f"--{k}" for k in ("eyes", "mouth", "chin") if sheet[k] is None and k not in given]
    for k in ("eyes", "mouth", "chin"):
        if sheet[k]:
            sheet[k] = round(sheet[k], 4) if k == "chin" else [[round(v, 4) for v in e] for e in sheet[k]] if k == "eyes" else [round(v, 4) for v in sheet[k]]
    whole_figure, k = reference.grid(im, (l, t, r, b))
    if "head" not in sheet:
        small, solid = _small(crop)
        shape = Image.new("L", small.size)
        shape.putdata([255 * v for row in solid for v in row])
        shape = shape.resize(whole_figure.size, Image.BILINEAR).point(lambda v: 255 * (v > 127))
        whole_figure.paste((255, 220, 0), mask=ImageChops.difference(shape.filter(ImageFilter.MaxFilter(3)), shape.filter(ImageFilter.MinFilter(3))))
    draw(whole_figure, sheet, (l * k, t * k), (w * k, h * k))
    pages = [whole_figure]
    if near := face or _around(sheet, w / h):   # the face close up, to read its pixels off a finer grid
        box = [max(0, round(near[0] * w)), max(0, round(near[1] * h)), min(w, round(near[2] * w)), min(h, round(near[3] * h))]
        close, k = reference.grid(im, tuple(box))
        pages.append(draw(close, sheet, (box[0] * k, box[1] * k), (w * k, h * k)))
    page = Image.new("RGB", (sum(p.width for p in pages) + 10 * (len(pages) - 1), max(p.height for p in pages)), (40, 40, 40))
    for i, p in enumerate(pages):
        page.paste(p, (i * (pages[0].width + 10), 0))
    page.save(out)
    if missing:
        raise ValueError(f"could not find {' or '.join(m[2:] for m in missing)}. Read the pixels off the grid in {out} and pass {', '.join(missing)}"
                         " (or 'none' for eyes or a mouth that the picture hides)")
    marks = to_crop(sheet, sheet["crop"])
    return sheet, {**gauge(crop, marks), "skull": skull.read(crop, marks, bool(given.get("side")))}
