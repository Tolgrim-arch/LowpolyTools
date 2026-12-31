"""The review gate: a character cannot be finished until measured checks and a visual verdict both pass.

review() renders the character next to its reference and writes review.json with every visual point "pending".
Whoever reviews looks at the sheets and sets each point to "pass" or "fail" with a note.
finish() refuses to deliver while anything is pending or failed, or if the character changed since the review.
"""
from __future__ import annotations

import colorsys
import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw

SATURATION_LIMIT = 0.65
MIN_NOTE = 25

VISUAL = {
    "silhouette": "Outline, proportions and pose match the reference in every view shown.",
    "head_shape": "Jaw, chin and forehead have the reference's shape. It is not a ball.",
    "hair": "Hair is built from blocks and triangular locks with sharp tips, placed as in the reference.",
    "face": "Eyes, brows and mouth have the reference's drawing and attitude, and do not stick out in profile.",
    "body": "Bust, waist, hips and legs have the reference's shape. No plain tubes.",
    "clothes": "Every garment and its details are there. Details are painted, not modelled.",
    "hands_feet": "Hands have at least a thumb, and shoes have the right type and shape.",
    "colours": "Colours match the reference: flat, soft, painted shadows with hard edges.",
    "expressions": "Every eye and mouth cell reads as its name and fits the face.",
    "side_back": "Side and back hold up: no holes, no parts showing through, nothing floating.",
}


def fingerprint(parts, atlases) -> str:
    digest = hashlib.sha256()
    for part in parts:
        digest.update(repr((part.name, part.texture, [tuple(round(c, 5) for c in v) for v in part.verts], part.faces,
                            [[tuple(round(c, 5) for c in uv) for uv in face] for face in part.uvs])).encode())
    for key in sorted(atlases):
        digest.update(atlases[key].image.tobytes())
    return digest.hexdigest()


def measure(character, parts, atlases, gltf: dict | None = None) -> dict[str, dict]:
    """Checks a program can decide. Each result is {"pass": bool, "detail": str}."""
    out = {}

    def add(name, ok, detail):
        out[name] = {"pass": bool(ok), "detail": detail}

    count = sum(p.triangles() for p in parts)
    add("triangles", count <= character.TRIANGLE_LIMIT, f"{count} of {character.TRIANGLE_LIMIT}")
    floor = min(v[2] for p in parts for v in p.verts)
    add("feet_on_floor", abs(floor) < .005, f"lowest point {floor:.4f} m")
    planes = {p.texture for p in parts if p.name in ("EYES", "MOUTH")}
    add("separate_eyes_and_mouth", planes == {"eyes", "mouth"}, f"planes with their own texture: {sorted(planes)}")
    vivid = []
    for name, (r, g, b, _) in character.C.items():
        _, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s > SATURATION_LIMIT and v > .35:
            vivid.append(f"{name} {s:.2f}")
    add("soft_colours", not vivid, "over the limit: " + ", ".join(vivid) if vivid else f"all at or under {SATURATION_LIMIT}")
    bad = [p.name for p in parts if any(not 0 <= c <= 1 for f in p.uvs for uv in f for c in uv)]
    add("uvs_in_atlas", not bad, f"outside: {bad}" if bad else "all inside")
    pairs = {p.bone for p in parts if p.bone.endswith(("_l", "_r"))}
    odd = [b for b in pairs if (b[:-1] + ("r" if b[-1] == "l" else "l")) not in pairs]
    add("ready_for_rig", not odd and all(p.bone != "root" for p in parts), f"unpaired bones: {odd}" if odd else "every part names its bone")
    if gltf is not None:
        unlit = all("KHR_materials_unlit" in m.get("extensions", {}) for m in gltf["materials"])
        add("unlit_materials", unlit, f"{len(gltf['materials'])} materials")
        total = sum(gltf["accessors"][q["indices"]]["count"] // 3 for m in gltf["meshes"] for q in m["primitives"])
        add("glb_matches_model", total == count, f"{total} triangles in the GLB, {count} in the model")
    return out


def sheet(images: list[tuple[str, Image.Image]], path: Path, height: int = 900) -> Path:
    tiles = [(label, im.convert("RGB").resize((round(im.width * height / im.height), height), Image.LANCZOS))
             for label, im in images]
    out = Image.new("RGB", (sum(t.width + 6 for _, t in tiles), height + 26), (240, 240, 240))
    draw, x = ImageDraw.Draw(out), 0
    for label, tile in tiles:
        out.paste(tile, (x, 26))
        draw.text((x + 6, 7), label, fill=(20, 20, 20))
        x += tile.width + 6
    out.save(path)
    return path


def review(character, folder: Path, reference: Path | None) -> dict:
    from . import blender, expressions

    parts, atlases = character.build()
    folder.mkdir(parents=True, exist_ok=True)
    blender.load(character.NAME, parts, atlases, folder / "textures")
    shots = {}
    for view in blender.VIEWS:
        size = {"front": (900, 900), "face": (360, 900), "back": (900, 900)}.get(view, (640, 900))
        shots[view] = Image.open(blender.render(view, character.HEIGHT, folder / f"{view}.png", size))
    sheets = []
    if reference:
        ref = Image.open(reference).convert("RGB")
        w, h = ref.size
        images = []
        for view, (l, t, r, b) in character.REFERENCE_VIEWS:
            images += [(f"reference: {view}", ref.crop((int(l * w), int(t * h), int(r * w), int(b * h)))),
                       (f"model: {view}", shots[view])]
        sheets.append(sheet(images, folder / "compare.png"))
    sheets.append(sheet([(v, shots[v]) for v in ("face_three_quarter", "side", "back")], folder / "other_views.png"))
    tests = []
    for i in range(max(len(expressions.EYES), len(expressions.MOUTHS))):
        e, m = i % len(expressions.EYES), i % len(expressions.MOUTHS)
        blender.set_expression(character.NAME, (expressions.EYE_CELL[0] * (e % 2), -expressions.EYE_CELL[1] * (e // 2)),
                               (expressions.MOUTH_CELL[0] * (m % 4), -expressions.MOUTH_CELL[1] * (m // 4)))
        shot = Image.open(blender.render("face", character.HEIGHT, folder / "expression.png", (300, 500)))
        tests.append((f"{expressions.EYES[e]} + {expressions.MOUTHS[m]}", shot.crop((0, 0, 300, 330)).copy()))
    blender.set_expression(character.NAME)
    (folder / "expression.png").unlink()
    sheets.append(sheet(tests, folder / "expressions.png", 330))

    glb = blender.export_glb(folder / "draft.glb")
    checks = measure(character, parts, atlases, blender.read_glb(glb)[0])
    glb.unlink()
    result = {"character": character.NAME, "fingerprint": fingerprint(parts, atlases),
              "reference": reference.name if reference else None, "sheets": [s.name for s in sheets], "measured": checks,
              "visual": {k: {"question": q, "verdict": "pending", "note": ""} for k, q in VISUAL.items()}}
    (folder / "review.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def blockers(result: dict, current: str) -> list[str]:
    """Everything that stops delivery. An empty list means the character may be finished."""
    out = []
    if result.get("fingerprint") != current:
        out.append("the character changed after this review: run review again")
    if not result.get("reference"):
        out.append("reviewed without a reference image")
    for name, check in result.get("measured", {}).items():
        if not check["pass"]:
            out.append(f"{name}: {check['detail']}")
    for name in VISUAL:
        item = result.get("visual", {}).get(name, {})
        if item.get("verdict") != "pass":
            out.append(f"{name}: {item.get('verdict', 'missing')}. {item.get('note', '')}".strip())
        elif len(item.get("note", "").strip()) < MIN_NOTE:
            out.append(f"{name}: say what you compared (at least {MIN_NOTE} characters)")
    return out
