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

from .motion import clips_for

SATURATION_LIMIT = 0.65
MIN_NOTE = 25
MIN_BRIEF = 60
SILHOUETTE_MATCH = 0.70   # catches wrong proportions; perspective in the picture keeps good models below 1
FLOOR = 0.012          # metres a sole may sink
STRETCH = 2.2          # longest an edge may get, relative to the rest pose
CLOTH_STRETCH = 3.0    # the same for loose cloth and hair, whose panels open like a fan
FRAME_STEP = 0.20      # share of the height a point may travel in one frame
SPEECH_SAMPLE = "Hola, bienvenido a un nuevo video."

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
    "deformation": "In every clip, joints bend without collapsing and no part comes through another.",
    "motion": "Each clip reads as its name at a glance, with weight, and hair and cloth follow.",
    "speech": "In the speech strip the mouth opens on vowels, closes on m, b, p and pauses, and fits the face.",
}


def fingerprint(character, parts, atlases) -> str:
    digest = hashlib.sha256()
    skeleton = character.SKELETON
    digest.update(repr([(n, b.parent, b.head, b.tail, b.sway, b.clear) for n, b in skeleton.bones.items()]).encode())
    for part in parts:
        digest.update(repr([sorted((b, round(w, 4)) for b, w in v.items()) for v in skeleton.weights(part)]).encode())
    for name, clip in sorted(clips_for(character).items()):
        poses = [clip.pose(i / 8) for i in range(8)]
        digest.update(repr((name, clip.seconds, clip.grounded, [(sorted((b, [round(c, 3) for c in a]) for b, a in
                            p.turn.items()), round(p.lift, 4), round(p.shift, 4)) for p in poses])).encode())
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
    out.update(_measure_rig(character, parts))
    if gltf is not None:
        unlit = all("KHR_materials_unlit" in m.get("extensions", {}) for m in gltf["materials"])
        add("unlit_materials", unlit, f"{len(gltf['materials'])} materials")
        total = sum(gltf["accessors"][q["indices"]]["count"] // 3 for m in gltf["meshes"] for q in m["primitives"])
        add("glb_matches_model", total == count, f"{total} triangles in the GLB, {count} in the model")
        clips = {a["name"] for a in gltf.get("animations", [])}
        missing = set(clips_for(character)) - clips
        add("clips_in_glb", not missing and gltf.get("skins"), f"missing: {sorted(missing)}" if missing else f"{len(clips)} clips")
    return out


def _measure_rig(character, parts) -> dict[str, dict]:
    bones, problems = character.SKELETON.bones, []
    for name in bones:
        if name[-2:] in ("_l", "_r") and name[:-1] + ("r" if name[-1] == "l" else "l") not in bones:
            problems.append(f"{name} has no pair")
    for part in parts:
        try:
            unknown = {b for w in character.SKELETON.weights(part) for b in w} - set(bones)
        except (KeyError, ValueError) as error:
            problems.append(f"{part.name}: {error}")
            continue
        if unknown:
            problems.append(f"{part.name} uses unknown bones {sorted(unknown)}")
    return {"skin": {"pass": not problems, "detail": "; ".join(problems) or f"{len(bones)} bones, every vertex weighted"}}


def measure_motion(character, rig, parts) -> dict[str, dict]:
    """Play every clip and look for what makes a rig look broken: sinking, stretching and sudden jumps."""
    from . import blender
    blender.rest_pose(rig)
    rest = blender.deformed(rig)
    edges = {}
    for part in parts:
        pairs = {tuple(sorted((f[i], f[i - 1]))) for f in part.faces for i in range(len(f))}
        size = {e: (rest[part.name][e[0]] - rest[part.name][e[1]]).length for e in pairs}
        edges[part.name] = [(a, b, d) for (a, b), d in size.items() if d > .02 * character.HEIGHT]
    loose = {b for b, spec in character.SKELETON.bones.items() if spec.sway}
    cloth = {p.name for p in parts if any(loose & set(w) for w in character.SKELETON.weights(p))}
    sink, stretch, step = (0.0, ""), (0.0, "", ""), (0.0, "")
    for name, clip in clips_for(character).items():
        frames, before = round(clip.seconds * blender.FPS), None
        every = max(1, frames // 16)
        for f in range(0, frames + 1, every):
            blender.apply_pose(rig, character.SKELETON, clip, f / frames)
            now = blender.deformed(rig)
            low = min(v.z for vs in now.values() for v in vs)
            sink = min(sink, (low, f"{name} frame {f}"))
            for part, items in edges.items():
                vs = now[part]
                for a, b, d in items:
                    r = (vs[a] - vs[b]).length / d
                    share = r / (CLOTH_STRETCH if part in cloth else STRETCH)
                    if share > stretch[0]:
                        stretch = (share, f"x{r:.2f}", f"{part} in {name} frame {f}")
            if before:
                for part, vs in now.items():
                    far = max((a - b).length for a, b in zip(vs, before[part])) / every / character.HEIGHT
                    if far > step[0]:
                        step = (far, f"{part} in {name} frame {f}")
            before = now
    blender.rest_pose(rig)
    result = lambda ok, detail: {"pass": bool(ok), "detail": detail}
    return {"feet_in_clips": result(sink[0] > -FLOOR, f"lowest {sink[0]:.3f} m {sink[1]}"),
            "stretch": result(stretch[0] <= 1, f"worst edge {stretch[1]}, {stretch[0]:.0%} of its limit: {stretch[2]}"),
            "no_jumps": result(step[0] <= FRAME_STEP, f"fastest point {step[0]:.0%} of the height per frame: {step[1]}")}


def measure_glb_motion(character, glb: Path, rig) -> dict:
    """Open the delivered file and compare it with the model in the middle of every clip, not only at rest."""
    from . import blender
    want = {}
    for name, clip in clips_for(character).items():
        frame = round(clip.seconds * blender.FPS * .4)
        blender.apply_pose(rig, character.SKELETON, clip, frame / round(clip.seconds * blender.FPS))
        want[name] = (frame, blender.bounds(rig))
    worst = (0.0, "")
    other = blender.import_glb(glb)
    for name, (frame, boxes) in want.items():
        found = blender.play(other, name, frame)
        for part, box in boxes.items():
            gap = max(abs(a - b) for a, b in zip(box, found[part])) if part in found else 9.0
            worst = max(worst, (gap, f"{part} in {name}"))
    return {"pass": worst[0] < .004, "detail": f"largest difference {worst[0] * 1000:.1f} mm {worst[1]}"}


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


def review(character, folder: Path, reference: Path | None, brief: str = "") -> dict:
    from . import blender, expressions, reference as ref_tools, speech

    parts, atlases = character.build()
    folder.mkdir(parents=True, exist_ok=True)
    rig = blender.load(character, parts, atlases, folder / "textures")
    scratch = folder / "scratch.png"

    def shot(view, size, **options):
        with Image.open(blender.render(view, character, scratch, size, **options)) as im:
            return im.convert("RGB")

    sizes = {"front": (900, 900), "face": (360, 900), "back": (900, 900)}
    shots = {view: shot(view, sizes.get(view, (640, 900))) for view in blender.VIEWS if view != "head"}
    sheets, match = [], {}
    if reference:
        ref = Image.open(reference).convert("RGB")
        w, h = ref.size
        images = []
        for view, (l, t, r, b) in character.REFERENCE_VIEWS:
            crop = ref.crop((int(l * w), int(t * h), int(r * w), int(b * h)))
            images += [(f"reference: {view}", crop), (f"model: {view}", shots[view])]
            if "face" not in view:   # close-ups are cut by the frame: only whole figures can be matched
                match[view] = ref_tools.silhouette_match(crop, shots[view])
        sheets.append(sheet(images, folder / "compare.png"))
    rest = [v for v in shots if not reference or v not in dict(character.REFERENCE_VIEWS)]
    sheets.append(sheet([(v, shots[v]) for v in rest], folder / "other_views.png"))

    tests = []
    for i in range(max(len(expressions.EYES), len(expressions.MOUTHS))):
        e, m = expressions.EYES[i % len(expressions.EYES)], expressions.MOUTHS[i % len(expressions.MOUTHS)]
        blender.set_expression(character.NAME, character.DRAWING.default, e, m)
        tests.append((f"{e} + {m}", shot("head", (300, 330))))
    sheets.append(sheet(tests, folder / "expressions.png", 330))

    track, seconds = speech.mouth_track(SPEECH_SAMPLE)
    picks = [i for i in range(1, len(track))][:14]
    strip = []
    for i in picks:
        blender.set_expression(character.NAME, character.DRAWING.default, None, track[i][1])
        strip.append((f"{track[i][0]:.2f}s {track[i][1]}", shot("head", (200, 220))))
    sheets.append(sheet(strip, folder / "speech.png", 220))
    blender.set_expression(character.NAME, character.DRAWING.default)

    rows = []
    for name, clip in clips_for(character).items():
        frames = []
        for view in ("front", "side"):
            for i in range(5):
                blender.apply_pose(rig, character.SKELETON, clip, i / 5)
                frames.append((f"{name} {view} {i}/5", shot(view, (240, 300), samples=3, zoom=.7)))
        rows.append(sheet(frames, folder / f"clip_{name}.png", 300))
    sheets += stack(rows, folder)
    scratch.unlink()

    checks = measure(character, parts, atlases)
    if match:
        low = min(match.values())
        checks["silhouette_match"] = {"pass": low >= SILHOUETTE_MATCH, "detail": ", ".join(
            f"{v} {m:.0%}" for v, m in match.items()) + f" (at least {SILHOUETTE_MATCH:.0%})"}
    checks.update(measure_motion(character, rig, parts))
    blender.bake_clips(rig, character.SKELETON, clips_for(character))
    glb = blender.export_glb(folder / "draft.glb")
    checks.update(measure(character, parts, atlases, blender.read_glb(glb)[0]))
    blender.rest_pose(rig)
    checks["glb_plays_the_same"] = measure_glb_motion(character, glb, rig)
    glb.unlink()
    result = {"character": character.NAME, "fingerprint": fingerprint(character, parts, atlases),
              "reference": reference.name if reference else None, "brief": brief, "sheets": [s.name for s in sheets],
              "measured": checks,
              "visual": {k: {"question": q, "verdict": "pending", "note": ""} for k, q in VISUAL.items()}}
    (folder / "review.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def stack(rows: list[Path], folder: Path, each: int = 4) -> list[Path]:
    """Join rows into a few sheets, so whoever reviews opens clips_1.png, clips_2.png... at a readable size."""
    out = []
    for start in range(0, len(rows), each):
        images = [Image.open(r).copy() for r in rows[start:start + each]]
        page = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), (240, 240, 240))
        y = 0
        for im in images:
            page.paste(im, (0, y))
            y += im.height
        out.append(folder / f"clips_{start // each + 1}.png")
        page.save(out[-1])
    for r in rows:
        r.unlink()
    return out


def blockers(result: dict, current: str) -> list[str]:
    """Everything that stops delivery. An empty list means the character may be finished."""
    out = []
    if result.get("fingerprint") != current:
        out.append("the character changed after this review: run review again")
    if not result.get("reference") and len(result.get("brief", "").strip()) < MIN_BRIEF:
        out.append(f"reviewed with neither a reference image nor a written design (--brief, {MIN_BRIEF} characters or more)")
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
