"""The skull of a picture, which the hair hides, set against the skull of the model.

What shows of the head gives two sure limits: the skull is at least as large as the face that is seen, and at most as large
as the outline of the hair. Between them it is estimated: its top a layer of hair under the outline, and its width from its height. A bald head is measured.
Everything is in heads, from the crown to the chin, hair included, as in likeness.gauge().
"""
from __future__ import annotations

from PIL import Image, ImageDraw

from . import likeness

LAYER = .07      # hair over the skull, in heads, where the picture does not say
SLACK = .02      # error of measure allowed over the sure limits
BALD = .06       # largest difference with a skull that is measured
WIDE = .75      # width / height of a skull whose sides are hidden: .67 in real heads, up to .85 in drawn ones
DEEP = 1.15      # depth / width of a skull, where no picture shows it from the side: between 1.05 and 1.3 in real and drawn heads
MEANING = {"skull_height": "from the top of the skull to the chin", "skull_width": "over the ears, from side to side",
           "skull_depth": "over the ears, from the brow to the nape"}


def _band(marks: dict, crown: float, tall: float, h: int) -> range:
    """Rows over the ears, where the skull is widest."""
    line = sum(e[1] + e[3] for e in marks["eyes"]) / 4 * h if marks.get("eyes") else crown + .6 * tall
    return range(max(0, round(line - .2 * tall)), max(1, round(line - .1 * tall)) + 1)


def _middle(values: list) -> float | None:
    return sorted(values)[len(values) // 2] if values else None


def read(im: Image.Image, marks: dict, side: bool = False) -> dict:
    """{name: [least, estimate, most]} in heads. All three are equal if the head is bald. With `side`, the picture shows the profile."""
    small, solid = likeness._small(im, likeness._rows(marks))
    px, (w, h) = small.load(), small.size
    axis, crown, chin = likeness._axis(marks, solid, w, h), likeness._crown(marks, solid, w, h), marks["chin"] * h
    skin, bald = marks.get("skin"), marks.get("bald")
    tall, out = chin - crown, {}
    if tall < 10 or crown < 2 or marks.get("head"):   # without the outline of the whole head there is no limit from above
        return out
    flesh = lambda x, y: skin and likeness._near(px[x, y], skin, likeness.SKIN_NEAR)
    def note(key, least, most, guess):
        least, most = min(least, most) / tall, most / tall
        guess = min(most, max(least, guess / tall))
        out[key] = [round(v, 3) for v in ((most,) * 3 if bald else (least, guess, most))]
    spans = {y: s for y in range(crown, round(chin)) if (s := likeness._span(solid[y], axis)) and s[0] > 0 and s[1] < w}
    dome = next((y for y, (a, b) in spans.items() if b - a >= .3 * tall), crown)   # a loose lock over the crown is not the skull
    seen = [y for y in range(dome, round(chin)) if sum(bool(flesh(x, y)) for x in range(max(0, round(axis - .25 * tall)), min(w, round(axis + .25 * tall)))) > .06 * tall]
    eyes = marks.get("eyes")
    note("skull_height", chin - (seen[0] if seen else min(e[1] for e in eyes) * h if eyes else chin), chin - dome, chin - dome - LAYER * tall)
    rows = [y for y in _band(marks, crown, tall, h) if y in spans]
    if rows:
        open_ = [x for y in rows for x in range(*spans[y]) if flesh(x, y) and abs(x - axis) < .6 * tall]
        least = max(open_) + 1 - min(open_) if open_ else 0
        if eyes and not side:
            least = max(least, (eyes[1][2] - eyes[0][0]) * w)
        note("skull_depth" if side else "skull_width", least, _middle([b - a for a, b in (spans[y] for y in rows)]),
             out["skull_height"][1] * tall * WIDE * (DEEP if side else 1))
    return out


def own(faces: list[list[tuple[float, float]]], size: tuple[int, int], marks: dict, px: dict, side: bool = False) -> dict:
    """The same of the model, from the faces of its bare head as they fall in the render, in shares of it."""
    h = 600
    w = round(h * size[0] / size[1])
    im = Image.new("1", (w, h))
    pen = ImageDraw.Draw(im)
    for face in faces:
        pen.polygon([(x * w, y * h) for x, y in face], fill=1)
    dots, tall = im.load(), px["tall"] * h
    wide = [sum(1 for x in range(w) if dots[x, y]) for y in _band(marks, px["crown"] * h, tall, h) if y < h]
    top = min(y for face in faces for _, y in face) * h
    return {"skull_height": round((marks["chin"] * h - top) / tall, 3), "skull_depth" if side else "skull_width": round((_middle(wide) or 0) / tall, 3)}


def compare(wanted: dict, model: dict, metres: float | None = None) -> tuple[list[str], list[str]]:
    """(differences that no hair can explain, one line for each measure). `metres`: size of one head of the model."""
    off, lines = [], []
    for key, (least, guess, most) in wanted.items():
        b = model.get(key)
        if b is None:
            continue
        sure = least == most
        room = BALD if sure else SLACK
        wrong = b < least - room or b > most + room
        change = f": {abs(b - guess) * metres:.3f} m {'smaller' if b > guess else 'larger'}" if metres and abs(b - guess) > .03 else ""
        source = "measured" if sure else f"estimated, surely between {least:.2f} and {most:.2f}"
        lines.append(f"{'skull':<6}{key:<13}{guess:6.2f}{b:6.2f}  {'OFF' if wrong else 'ok' if abs(b - guess) <= BALD else 'near'}{change} ({source})")
        if wrong:
            off.append(f"{key} {b:.2f}, reference {guess:.2f}, {source} ({MEANING[key]}){change}")
    if "skull_width" in wanted and "skull_width" in model:
        lines.append(f"{'skull':<6}{'skull_depth':<13}{wanted['skull_width'][1] * DEEP:6.2f}     -  not in this picture: guessed from the width. A side view would measure it")
    return off, lines
