"""The review gate: a character cannot be finished until measured checks and a visual verdict both pass.

review() renders the character next to its reference and writes review.json with every visual point "pending".
Whoever reviews looks at the sheets and sets each point to "pass" or "fail" with a note.
finish() refuses to deliver while anything is pending or failed, or if the character changed since the review.
"""
from __future__ import annotations

import colorsys
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from . import likeness, profile, reference, skull, topology
from .expressions import EYE_COLUMNS, EYES, MOODS, MOUTH_COLUMNS, MOUTHS, _cell, cells, PixelFace
from .geometry import normal
from .motion import TEST_POSES, clips_for

SATURATION_LIMIT = 0.65
MIN_NOTE = 25
MIN_BRIEF = 60
CHIN_LIMIT = 0.64   # the first two heads, judged blunt, had .68 and .77
FLOATING = .004      # gap, as a share of the height, from which a loose piece hangs in the air
FLOAT_LIMIT = .05   # eyes and mouth may float this share of the face's width in front of the skin
JAW_GAP = 0.15
SPRING_STOPPED = 0.4
SPRING_SEAM = 1.5
SILHOUETTE_MATCH = 0.70   # catches wrong proportions; perspective in the picture keeps good models below 1
FLOOR = 0.012          # metres a sole may sink
STRETCH = 2.2          # longest an edge may get, relative to the rest pose
CLOTH_STRETCH = 3.0    # the same for loose cloth and hair, whose panels open like a fan
FRAME_STEP = 0.20      # share of the height a point may travel in one frame
SKULL_TOP = .48        # of the full width or depth, 2% of the head under the crown: a flat lid is wider
SKULL_DEPTH = .72      # front to back, as a share of crown to chin
STEP = .02             # of the far cheek of a turned head, next to the width of the head
SIZES = {"front": (900, 900), "face": (360, 900), "back": (900, 900)}   # of the review renders; (640, 900) for the rest
SPEECH_SAMPLE = "Hola, bienvenido a un nuevo video."

VISUAL = {
    "silhouette": "Outline, proportions and pose match the reference in every view shown.",
    "head_shape": "In head.png, the chin is narrow unless the design says otherwise, the jaw rises to the ears, and forehead and nose hold from the front, three-quarter, side and back. The skull is a dome on top and round behind, with and without hair: never a flat lid, a box or a ball. In turns.png, at every angle and on both sides, the far cheek runs in one clean line to a small chin, without steps, and both eyes and the mouth stay on the face.",
    "ears": "Ears have a lobe, a folded rim, an inner ridge and a hollow, not a plain block; they sit between eyes and mouth, and join the head without gaps.",
    "hair": "Hair is built from blocks and triangular locks with sharp tips, and falls where it falls in the character's own reference: in front of or behind the ear, over or beside the cheek, from the front, both three-quarter sides and the side.",
    "face": "Eyes, brows and mouth have the reference's drawing and attitude, and do not stick out in profile.",
    "body": "Bust, waist, hips and legs have the reference's shape. No plain tubes.",
    "profile": "In profile.png the figure stands in a soft S: chest forward, small of the back hollow, seat behind, calves behind the knees, ankles thin. The line of the face is clean; hair may cover it where the reference does. Wings and tail grow out of the body. Not a column.",
    "clothes": "Every garment and its details are there. Details are painted, not modelled.",
    "hands_feet": "Hands have at least a thumb, and shoes have the right type and shape.",
    "colours": "Colours match the reference: flat, soft, painted shadows with hard edges.",
    "expressions": "Every eye and mouth cell reads as its name and fits the face.",
    "side_back": "Side and back hold up: no holes, no parts showing through, nothing floating.",
    "topology": "In wires.png, points sit where the outline turns or a joint bends, and nowhere else.",
    "test_poses": "In poses.png, shoulders, elbows, hips and knees hold at the extremes, and clothes follow.",
    "deformation": "In every clip, joints bend without collapsing and no part comes through another.",
    "motion": "Each clip reads as its name at a glance, with weight; hair, cloth and soft parts lag and settle, neither stiff nor like jelly.",
    "speech": "In the speech strip the mouth opens on vowels, closes on m, b, p and pauses, and fits the face.",
}


def fingerprint(character, parts, atlases) -> str:
    digest = hashlib.sha256()
    skeleton = character.SKELETON
    digest.update(repr([(n, b.parent, b.head, b.tail, b.spring, b.clear) for n, b in skeleton.bones.items()]).encode())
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
    vivid, traced = [], getattr(character, "VIVID", ())   # tones copied from the reference; review() looks for them there
    for name, (r, g, b, _) in character.C.items():
        _, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        if s > SATURATION_LIMIT and v > .35 and name not in traced:
            vivid.append(f"{name} {s:.2f}")
    add("soft_colours", not vivid, "over the limit: " + ", ".join(vivid) if vivid else f"all at or under {SATURATION_LIMIT}" +
        (f", except {len(traced)} copied from the reference" if traced else ""))
    bad = [p.name for p in parts if any(not 0 <= c <= 1 for f in p.uvs for uv in f for c in uv)]
    add("uvs_in_atlas", not bad, f"outside: {bad}" if bad else "all inside")
    out.update(_measure_rig(character, parts))
    folded = [f"{p.name} ({n})" for p in parts if (n := topology.folds(p, character.HEIGHT))]
    add("no_folds", not folded, "surface doubles back in " + ", ".join(folded) if folded else "every surface unfolds")
    out["narrow_chin"] = {"pass": True, "detail": "wide by design"} if getattr(character, "WIDE_CHIN", False) else _measure_chin(parts)
    out["t_pose"] = _measure_t_pose(character.SKELETON)
    alike = _alike(character.DRAWING)
    add("expressions_differ", not alike, "hard to tell apart: " + ", ".join(alike) if alike else
        f"{len(EYES)} eyes and {len(MOUTHS)} mouths, all distinct")
    if gltf is not None:
        unlit = all("KHR_materials_unlit" in m.get("extensions", {}) for m in gltf["materials"])
        add("unlit_materials", unlit, f"{len(gltf['materials'])} materials")
        total = sum(gltf["accessors"][q["indices"]]["count"] // 3 for m in gltf["meshes"] for q in m["primitives"])
        add("glb_matches_model", total == count, f"{total} triangles in the GLB, {count} in the model")
        clips = {a["name"] for a in gltf.get("animations", [])}
        missing = set(clips_for(character)) - clips
        add("clips_in_glb", not missing and gltf.get("skins"), f"missing: {sorted(missing)}" if missing else f"{len(clips)} clips")
    return out


def _measure_chin(parts) -> dict:
    """A wide, blunt chin makes any face look crude. A design that asks for one says so with WIDE_CHIN = True."""
    head = next((p for p in parts if p.name == "HEAD"), None)
    if head is None:
        return {"pass": True, "detail": "no part named HEAD"}
    used = {i for f in head.faces for i in f}
    share = reference.outline_jaw([(head.verts[i][0], head.verts[i][2]) for i in used])[1]
    return {"pass": share <= CHIN_LIMIT, "detail": f"just above its tip, the chin is {share:.0%} of the face's width (at most {CHIN_LIMIT:.0%})"}


def _measure_t_pose(skeleton) -> dict:
    """Arms level and straight, legs vertical, and both sides alike: what clips and other rigs expect."""
    b, wrong = skeleton.bones, []
    for name in ("upper_arm_r", "lower_arm_r", "hand_r"):
        d = [q - p for p, q in zip(b[name].head, b[name].tail)]
        if abs(d[2]) > .12 * d[0] or abs(d[1]) > .15 * d[0]:
            wrong.append(f"{name} is not level")
    for name in ("upper_leg_r", "lower_leg_r"):
        d = [q - p for p, q in zip(b[name].head, b[name].tail)]
        if abs(d[0]) > .12 * -d[2] or abs(d[1]) > .3 * -d[2]:
            wrong.append(f"{name} is not vertical")
    for name, bone in b.items():
        if name.endswith("_r"):
            other = b.get(name[:-1] + "l")
            if other and max(abs(p + q if i == 0 else p - q) for i, (p, q) in enumerate(zip(bone.head, other.head))) > 1e-6:
                wrong.append(f"{name} is not mirrored")
    return {"pass": not wrong, "detail": "; ".join(wrong) or "arms level, legs vertical, sides mirrored"}


def _alike(drawing, least: float = .004) -> list[str]:
    """Pairs of cells whose drawings differ in too few pixels to be told apart in a video."""
    atlases, _ = drawing.atlases()
    out = []
    for key, names, columns in (("eyes", EYES, EYE_COLUMNS), ("mouth", MOUTHS, MOUTH_COLUMNS)):
        size = atlases[key].size
        cell = size[0] // columns, size[1] // -(-len(names) // columns)
        small = atlases[key].image.resize(atlases[key].size, Image.BOX)
        flat = Image.new("RGBA", small.size, (240, 210, 190, 255))
        flat.alpha_composite(small)
        cells = []
        for name in names:
            x, y = _cell(names, cell, columns, name)
            cells.append(flat.crop((x, y, x + cell[0], y + cell[1])).convert("L"))
        for i, a in enumerate(cells):
            for j in range(i):
                changed = sum(ImageChops.difference(a, cells[j]).histogram()[60:]) / (cell[0] * cell[1])
                if changed < least:
                    out.append(f"{names[j]}/{names[i]}")
    return out


def measure_clashes(character, rig, parts) -> dict:
    """Arms through each other or the head, legs through loose cloth, and long hair through the torso, in every clip."""
    from . import blender
    from mathutils.bvhtree import BVHTree
    side, legs, cloth, hair, torso = {"r": set(), "l": set()}, set(), set(), set(), set()
    loose = {b for b, spec in character.SKELETON.bones.items() if spec.clear}
    for part in parts:
        main = {}
        for w in character.SKELETON.weights(part):
            for b, v in w.items():
                main[b] = main.get(b, 0) + v
        bone = max(main, key=main.get)
        if bone[:-2] in ("lower_arm", "hand"):
            side[bone[-1]].add(part.name)
        if bone[:-2] in ("lower_leg", "foot", "upper_leg") and part.name.startswith(("LEG", "SHOE")):
            legs.add(part.name)
        if loose & set(main):
            cloth.add(part.name)
        spec = character.SKELETON.bones[bone]
        if spec.spring and not spec.clear and character.SKELETON.hangs_from(bone, "head"):
            hair.add(part.name)
        elif bone in ("chest", "spine", "hips") or loose & set(main):
            torso.add(part.name)
    faces, found = {p.name: p.faces for p in parts}, {}
    under = getattr(character, "UNDER", ())   # clothes that nobody behind the character should see
    names = side["r"] | side["l"] | {"HEAD"} | legs | cloth | hair | torso
    blender.rest_pose(rig)
    now = blender.deformed(rig)
    trees = {n: BVHTree.FromPolygons(now[n], faces[n]) for n in names}
    rest = {(a, b): len(trees[a].overlap(trees[b])) for a in hair for b in torso}   # locks may lie on the clothes
    for name, clip in clips_for(character).items():
        for i in range(8):
            blender.apply_pose(rig, character.SKELETON, clip, i / 8)
            now = blender.deformed(rig)
            if under and i % 2 == 0:
                for part, area in topology.seen_from_behind(now, parts, under, character.HEIGHT).items():
                    if area > max(.5, found.get((part, "clothes"), (0, ""))[0]):
                        found[part, "clothes"] = (area, f"{part} shows through the clothes over it in {name} {i}/8")
            trees = {n: BVHTree.FromPolygons(now[n], faces[n]) for n in names}
            pairs = [(a, b) for a in side["r"] for b in side["l"]] + [(a, "HEAD") for a in side["r"] | side["l"]]
            pairs += [(a, b) for a in legs for b in cloth]
            for a, b in pairs + list(rest):
                n = len(trees[a].overlap(trees[b])) - rest.get((a, b), 0)
                if n > found.get((a, b), (0, ""))[0]:
                    found[a, b] = (n, f"{a} through {b} in {name} {i}/8 ({n})")
    blender.rest_pose(rig)
    worst = [t for _, t in sorted(found.values(), reverse=True)]
    return {"pass": not worst, "detail": "; ".join(worst[:3]) or "arms clear each other and the head, and legs and hair clear the clothes, in every clip"}


def bent_drawings(head, planes, atlases, default: dict) -> list[str]:
    """What keeps an expression from lying flat: paint over a fold of its plane, over a fold of the skin under it, or off the
    plane. Eyes and mouth are 2D drawings: the head is shaped round them, never the other way round."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    skin, out, size = BVHTree.FromPolygons([Vector(v) for v in head.verts], head.faces), set(), 96
    flat = lambda n, m: sum(a * b for a, b in zip(n, m)) > .998      # under 4 degrees
    for part in planes:
        names, columns = (EYES, EYE_COLUMNS) if part.texture == "eyes" else (MOUTHS, MOUTH_COLUMNS)
        rows = -(-len(names) // columns)
        column, row = _cell(names, (1, 1), columns, default[part.texture])
        owner, normals, bent = {}, [], set()
        for k, (face, uvs) in enumerate(zip(part.faces, part.uvs)):
            points = [part.verts[i] for i in face]
            normals.append(normal(points))
            spots = [((u * columns - column) * size, ((1 - v) * rows - row) * size) for u, v in uvs]
            mask = Image.new("1", (size, size))
            ImageDraw.Draw(mask).polygon(spots, fill=1, outline=0 if part.name == "MOUTH_SIDE" else 1)   # its halves share a border
            inside = mask.load()
            # Place of a pixel on the plane: it is an affine map, taken from the widest corner of the facet.
            a, b, c = max(((spots[0], spots[i], spots[i + 1]) for i in range(1, len(spots) - 1)), key=lambda q: abs(_cross(*q)))
            pa, pb, pc = (points[spots.index(q)] for q in (a, b, c))
            area = _cross(a, b, c)
            for y in range(size):
                for x in range(size):
                    if inside[x, y]:
                        owner[x, y] = k
                        u, v = _cross(a, (x + .5, y + .5), c) / area, _cross(a, b, (x + .5, y + .5)) / area
                        at = [p + (q - p) * u + (r - p) * v for p, q, r in zip(pa, pb, pc)]
                        under = skin.ray_cast(Vector(at), -Vector(normals[k]))[1]
                        if under is None or not flat(under, normals[k]):
                            bent.add((x, y))
        for key, name, alpha in cells(atlases):
            if key != part.texture:
                continue
            dots = alpha.resize((size, size), Image.BOX).load()
            painted = [(x, y) for x in range(size) for y in range(size) if dots[x, y] > 127]
            off = sum(q not in owner for q in painted) / (len(painted) or 1)
            if part.name == "MOUTH_SIDE" and painted and not any(q in owner for q in painted):
                out.add(f"{key} {name} does not show from the side")
            folds = sum(q in bent for q in painted) / (len(painted) or 1)
            cross = any(q in owner and r in owner and not flat(normals[owner[q]], normals[owner[r]]) and dots[r] > 127
                        for q in painted for r in ((q[0] + 1, q[1]), (q[0], q[1] + 1)) if max(r) < size)
            for bad, why in ((off > .03 and part.name != "MOUTH_SIDE", "runs off its plane"), (folds > .03, "lies over a fold of the head"), (cross and part.name != "MOUTH_SIDE", "is folded")):
                if bad:
                    out.add(f"{key} {name} {why}")
    return sorted(out)


def _cross(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])


def measure_drawing(character, parts, atlases) -> dict:
    """Share of the painted eyes and mouth that the skin covers, because their plane cuts through the head, and how far
    in front of the skin the paint floats: too far, and it hangs beyond the cheek when the head turns. Every
    expression must also lie flat."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    head = next(p for p in parts if p.name == "HEAD")
    tree, lost, floats = BVHTree.FromPolygons([Vector(v) for v in head.verts], head.faces), {}, {}
    wide = max(v[0] for v in head.verts) - min(v[0] for v in head.verts)
    front = min(v[1] for v in head.verts) - .1
    weights = [(1 - (u + v) / 24, u / 24, v / 24) for u in range(1, 24) for v in range(1, 24 - u)]
    for part in parts:
        if part.name not in ("EYES", "MOUTH"):
            continue
        image = atlases[part.texture].image
        alpha, seen, hidden, gaps = image.getchannel("A").load(), 0, 0, []
        for face, uvs in zip(part.faces, part.uvs):
            for k in range(1, len(face) - 1):
                points, drawn = ([[c[i] for i in (0, k, k + 1)] for c in ([part.verts[i] for i in face], uvs)])
                for w in weights:
                    u, v = (sum(a * q[i] for a, q in zip(w, drawn)) for i in (0, 1))
                    if alpha[min(int(u * image.width), image.width - 1), min(int((1 - v) * image.height), image.height - 1)] < 128:
                        continue
                    x, y, z = (sum(a * q[i] for a, q in zip(w, points)) for i in range(3))
                    hit = tree.ray_cast(Vector((x, front, z)), Vector((0, 1, 0)))[0]
                    seen, hidden = seen + 1, hidden + (hit is not None and hit.y < y)
                    gaps.append(tree.find_nearest(Vector((x, y, z)))[3])
        lost[part.name], floats[part.name] = hidden / (seen or 1), sorted(gaps)[int(.98 * len(gaps))] / wide if gaps else 0
    bent = bent_drawings(head, [p for p in parts if p.name in ("EYES", "MOUTH", "MOUTH_SIDE")], atlases, dict(zip(("eyes", "mouth"), character.DRAWING.default)))
    return {"pass": max(lost.values()) < .01 and max(floats.values()) < FLOAT_LIMIT and not bent, "detail": ", ".join(
        f"{n} {v:.1%} under the skin and up to {floats[n]:.1%} of the face's width in front of it" for n, v in lost.items()) +
        "; " + (", ".join(bent[:4]) or "every expression lies flat")}


def measure_turned(parts) -> dict:
    """The far outline of a turned face, from the eyes to the chin, must be one full line. A step in it, which the front
    and the side never show, is a cheek that falls back too soon. The depth of the step is a share of the head's width."""
    head, eyes = (next((p for p in parts if p.name == n), None) for n in ("HEAD", "EYES"))
    if not head or not eyes:
        return {"pass": True, "detail": "no parts named HEAD and EYES"}
    wide = max(v[0] for v in head.verts) - min(v[0] for v in head.verts)
    low = min(v[2] for v in head.verts)
    top = (min(v[2] for v in eyes.verts) + max(v[2] for v in eyes.verts)) / 2
    edges = {tuple(sorted(e)) for f in head.faces for e in zip(f, f[1:] + f[:1])}
    worst = (0, 0)
    for angle in (20, 27, 35, 42, 50):
        for side in (1, -1):
            c, s, line = math.cos(math.radians(angle)) * side, math.sin(math.radians(angle)), []
            for i in range(25):
                z = low + (top - low) * (i + .2) / 25
                line.append((z, max(x * c - y * s for a, b in edges if (head.verts[a][2] - z) * (head.verts[b][2] - z) <= 0
                                    for x, y in [_at_height(head.verts[a], head.verts[b], z)])))
            for i, (z, u) in enumerate(line):
                full = max((a[1] + (b[1] - a[1]) * (z - a[0]) / (b[0] - a[0]) for a in line[:i] for b in line[i + 1:]), default=u)
                worst = max(worst, ((full - u) / wide, angle))
    return {"pass": worst[0] <= STEP, "detail": f"the far cheek falls {worst[0]:.1%} of the head's width short of a full line, at {worst[1]} degrees (at most {STEP:.1%})"}


def _at_height(a, b, z: float) -> tuple[float, float]:
    t = (z - a[2]) / (b[2] - a[2]) if b[2] != a[2] else 0
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def measure_pixels(character, parts, atlases) -> dict:
    """The face is always pixel art: drawn by PixelFace, in hard dots of its palette, each of the size of those on the skin."""
    drawing = character.DRAWING
    if not isinstance(drawing, PixelFace):
        return {"pass": False, "detail": "the face is not pixel art: draw eyes, brows and mouth with PixelFace, never with lines or shapes"}
    tones = {tuple(c) for c in (*drawing.colours.values(), drawing.white)}
    for key in ("eyes", "mouth"):
        found = {c for _, c in atlases[key].image.getcolors(1 << 24) if c[3]}
        if not found <= tones:
            return {"pass": False, "detail": f"{key}: {len(found - tones)} tones that are not in the palette of the face: blended edges or something drawn over it"}
    dots = {}
    for part in parts:
        if part.name not in ("HEAD", "EYES", "MOUTH"):
            continue
        size, seen, used = atlases[part.texture].size, 0.0, 0.0
        for face, uvs in zip(part.faces, part.uvs):   # seen from the front, where all of them are painted
            points = [part.verts[i] for i in face]
            flat = lambda q: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, [*q[1:], q[0]]))) / 2
            texels = flat([(u * size[0], v * size[1]) for u, v in uvs])
            if texels > 1 and normal(points)[1] < -.5:
                seen, used = seen + flat([(p[0], p[2]) for p in points]), used + texels
        dots[part.name] = math.sqrt(seen / used) if used else 0
    face = dots.get("HEAD") or 1
    far = [n for n, d in dots.items() if abs(d / face - 1) > .12]
    return {"pass": not far, "detail": "drawn dot by dot; size of a dot next to the face's: " + ", ".join(f"{n} {d / face:.2f}" for n, d in dots.items() if n != "HEAD")}


def measure_skull(parts) -> dict:
    """A skull cut flat on top, or shallow from front to back, looks squashed from every side, also under hair."""
    head = next((p for p in parts if p.name == "HEAD"), None)
    if not head:
        return {"pass": True, "detail": "no part named HEAD"}
    low, top = (f(v[2] for v in head.verts) for f in (min, max))
    z, size = top - (top - low) * .02, [max(c) - min(c) for c in list(zip(*head.verts))[:2]]
    cut = [[p + (q - p) * (z - a[2]) / (b[2] - a[2]) for p, q in zip(a, b)] for f in head.faces
           for a, b in zip([head.verts[i] for i in f], [head.verts[i] for i in f[1:] + f[:1]]) if (a[2] - z) * (b[2] - z) < 0]
    flat = max((max(c) - min(c)) / s for c, s in zip(zip(*cut), size))
    deep = size[1] / (top - low)
    return {"pass": flat <= SKULL_TOP and deep >= SKULL_DEPTH, "detail":
            f"just under the crown the head is {flat:.0%} of its full size (at most {SKULL_TOP:.0%}, or the top is flat); {deep:.0%} as deep as high (at least {SKULL_DEPTH:.0%})"}


def measure_floating(character, parts) -> dict:
    """Loose pieces, such as buckles, badges or locks, that touch nothing: from the front they look right, from the side
    they hang in the air. The gap is a share of the height."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    pieces = []
    for part in parts:
        group = list(range(len(part.verts)))
        def root(i):
            while group[i] != i:
                i = group[i]
            return i
        spots = {}
        for i, v in enumerate(part.verts):   # points in the same place are one
            group[i] = spots.setdefault(tuple(round(c / character.HEIGHT, 4) for c in v), i)
        for face in part.faces:
            for i in face[1:]:
                group[root(i)] = root(face[0])
        islands = {}
        for face in part.faces:
            islands.setdefault(root(face[0]), []).append(face)
        pieces += [(part, faces) for faces in islands.values()]
    trees = [BVHTree.FromPolygons([Vector(v) for v in part.verts], faces) for part, faces in pieces]
    loose = []
    for k, (part, faces) in enumerate(pieces):
        points = [Vector(part.verts[i]) for i in {i for f in faces for i in f}]
        others = [t for j, t in enumerate(trees) if j != k]
        if any(trees[k].overlap(t) for t in others):
            continue
        gap = min((t.find_nearest(p)[3] for t in others for p in points), default=0) / character.HEIGHT
        if gap > FLOATING:
            middle = sum(points, Vector()) / len(points) / character.HEIGHT
            loose.append((gap, f"{part.name} by {gap:.1%} at ({middle.x:.2f}, {middle.y:.2f}, {middle.z:.2f}) of the height"))
    # The head counts as joined only through the neck: locks that touch a collar say nothing. From the axis of the neck there
    # must be a wall to the back and to both sides at every height, or the background shows between skull and neck.
    head, bones = next((p for p in parts if p.name == "HEAD"), None), character.SKELETON.bones
    if head and "neck" in bones and "head" in bones:
        walls = [BVHTree.FromPolygons([Vector(v) for v in p.verts], p.faces) for p in parts if not p.name.startswith("HAIR")]
        low, high = Vector(bones["neck"].head), Vector(bones["head"].head)
        wide = max(v[0] for v in head.verts) * 2
        up = high + (Vector(bones["head"].tail) - high) * .3
        points = [low.lerp(high, i / 12) for i in range(12)] + [high.lerp(up, i / 12) for i in range(13)]
        open_ = [q for q in points if not all(any(t.ray_cast(q, Vector(d), wide)[0] for t in walls) for d in ((0, 1, 0), (1, 0, 0), (-1, 0, 0)))]
        if open_:
            loose.append((1, f"HEAD is apart from the neck for {len(open_) * (up - low).length / 24 / character.HEIGHT:.1%} of the height: use Head.neck"))
    return {"pass": not loose, "detail": "; ".join(t for _, t in sorted(loose, reverse=True)[:4]) or "every loose piece touches another"}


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


def measure_springs(character) -> dict:
    """Hair, cloth and soft parts must follow the body: neither stiff, nor stuck at their limit, nor jumping when a clip repeats."""
    from . import secondary
    bad, rows = [], secondary.report(character.SKELETON, clips_for(character))
    for r in rows:
        if r["moved"][0] < .01:
            bad.append(f"{r['bone']} never moves")
        if r["stopped"][0] > SPRING_STOPPED:
            bad.append(f"{r['bone']} is at its limit {r['stopped'][0]:.0%} of {r['stopped'][1]}: raise stiffness or limit")
        if r["seam"][0] > SPRING_SEAM:
            bad.append(f"{r['bone']} jumps when {r['seam'][1]} repeats")
    if not rows:
        return {"pass": True, "detail": "no spring bones in this character"}
    most = max(rows, key=lambda r: r["moved"])
    return {"pass": not bad, "detail": "; ".join(bad[:4]) or
            f"{len(rows)} spring bones move and settle; {most['bone']} the most, in {most['moved'][1]}"}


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
    loose = {b for b, spec in character.SKELETON.bones.items() if spec.spring and not spec.spring.elasticity}
    cloth = {p.name for p in parts if any(loose & set(w) for w in character.SKELETON.weights(p))}
    sink, stretch, step = (0.0, ""), (0.0, "", ""), (0.0, "")
    for name, clip in {**clips_for(character), **TEST_POSES}.items():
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


def look(character, names: list[str], pose: str, references: list[Path], wires: bool, zoom: float, height: int, out: Path,
         without: str = "", overlay: bool = False, face: str = "") -> Path:
    """Quick renders of the character as built, for the many small rounds before a review."""
    import tempfile
    from . import blender
    parts, atlases = character.build()
    with tempfile.TemporaryDirectory() as work:
        rig = blender.load(character, parts, atlases, Path(work))
        blender.leave_out(rig, character.SKELETON, without)
        if face:
            blender.set_expression(character.NAME, character.DRAWING.default, *(MOODS.get(face) or face.split(",")))
        poses = {**clips_for(character), **TEST_POSES, **getattr(character, "POSES", {})}
        rows = {r[0]: (*r, 0, None)[:4] for r in character.REFERENCE_VIEWS}
        images = []
        for name in names:
            _, crop, number, own = rows.get(name, (name, None, 0, None))
            chosen, _, moment = (pose or (own if references else "") or "").partition("@")
            blender.rest_pose(rig)
            if chosen:
                blender.apply_pose(rig, character.SKELETON, poses[chosen], float(moment or 0))
            width = round(height * .8)
            if references and crop:
                with Image.open(references[number]) as im:
                    w, h = im.size
                    picture = im.convert("RGB").crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
                images.append((f"reference: {name}", picture))
                width = round(height * picture.width / picture.height)
            with Image.open(blender.render(name, character, Path(work) / "look.png", (width, height), zoom=zoom)) as im:
                shot = im.convert("RGB")
            if references and crop:   # the same numbers as the review, while there is still time to change the shape
                with Image.open(references[number]) as im:
                    clean = im.convert("RGBA").crop((int(crop[0] * w), int(crop[1] * h), int(crop[2] * w), int(crop[3] * h)))
                size = (width, height) if chosen or name not in blender.VIEWS else SIZES.get(name, (640, 900))
                result = resemblance(character, rig, parts, name, clean, view_sheet(character, name, crop, references[number]), size, Path(work) / "own.png")
                print(f"{name}: silhouette " + ("not compared" if result["silhouette"] is None else f"{result['silhouette']:.0%}") + (f", likeness {result['score']:.0%}" if result.get("score") else ""), *result.get("off", []), *(["--- piece, measure, picture, model"] + result["table"] if result.get("table") else []), sep="\n  ")
            images.append((f"{name} {pose}", blender.wires(shot, name, character, rig) if wires else shot))
            if overlay and references and crop:
                images.append((f"outline over reference: {name}", reference.overlay(picture, shot)))
        return sheet(images, out, height)


def _angle(character, view: str) -> float:
    from . import blender
    return abs((blender.views(character)[view][0] + 180) % 360 - 180)


def _tilted(character, view: str) -> bool:
    """Whether the camera is turned, high, low or leaning, so that widths also depend on the depth of hair and face."""
    from . import blender
    _, elevation, _, _, _, *more = blender.views(character)[view]
    return max(_angle(character, view), abs(elevation), abs(more[0]) if more else 0) > likeness.FRONTAL


def resemblance(character, rig, parts, view: str, picture: Image.Image, sheet: dict | None, size, scratch: Path) -> dict:
    """One view of the model measured against the picture. Call it with the model in the pose of the view.
    {"silhouette": share, "reference" and "model": proportions, "off": differences over the limit, "marked": both images}"""
    from . import blender
    face = tuple((sheet or {}).get("face") or character.DRAWING.default)
    blender.set_expression(character.NAME, character.DRAWING.default, *face)
    with Image.open(blender.render(view, character, scratch, size, background=None)) as im:   # no backdrop to confuse a dark skirt with
        own = im.convert("RGBA")
    blender.set_expression(character.NAME, character.DRAWING.default)
    if not sheet:
        return {"silhouette": reference.silhouette_match(picture, own)}
    wanted, ours = likeness.to_crop(sheet, sheet["view_crop"]), blender.landmarks(character, rig, parts, face, size)
    side = abs(_angle(character, view) - 90) < 15
    if side:   # both eyes are not in a profile
        wanted, ours = ({**m, "eyes": None, "mouth": None} for m in (wanted, ours))
    depth = min(likeness.reach(picture, wanted), likeness.reach(own, ours))
    a, b = likeness.gauge(picture, wanted, depth), likeness.gauge(own, ours, depth)
    silhouette = None if sheet.get("head") else reference.silhouette_match(picture, own) if "heads_tall" in a and "heads_tall" in b else \
        likeness.head_match(picture, wanted, own, ours, depth)
    result = likeness.compare(a, b, _tilted(character, view), ours["units"])
    drawn = a.pop("lines"), b.pop("lines")
    lines = []
    if side or not _tilted(character, view):
        a["skull"] = skull.read(picture, wanted, side)
        rows = ours if wanted.get("eyes") else {**ours, "eyes": None}   # the same rows in both
        b["skull"] = skull.own(blender.bare_head(character, rig, size), size, rows, b["px"], side)
        wrong, lines = skull.compare(a["skull"], b["skull"], b["px"]["tall"] * ours["units"]["metres"])
        result["off"] += wrong
        result["seen"] += [k for k in a["skull"] if k in b["skull"]]
    plain = Image.new("RGB", own.size, (150, 150, 155))
    plain.paste(own, mask=own.getchannel("A"))
    return {"silhouette": silhouette,
            "reference": a, "model": b, "off": result["off"], "compared": result["seen"], "score": result["score"],
            "table": lines + likeness.table(a, b, _tilted(character, view), ours["units"]),
            "marked": [(f"reference: {view}", likeness.closeup(picture, wanted, a["px"], drawn[0])), (f"model: {view}", likeness.closeup(plain, ours, b["px"], drawn[1]))]}


def view_sheet(character, view: str, crop, image: Path) -> dict | None:
    """The sheet that `measure` left for a view, if it was taken from this picture."""
    sheet = likeness.sheets(character.NAME).get(view)
    return {**sheet, "view_crop": crop} if sheet and sheet["image"] == likeness.identity(image) else None


def measure_likeness(character, found: dict[str, dict], unused: list[str]) -> dict[str, dict]:
    """The checks that stop a model that does not look like its picture. Nothing is skipped in silence: a view without its
    sheet, or a picture that no view uses, fails by itself."""
    missing = []
    for view, result in found.items():   # the name may carry the number of a second picture
        if "reference" not in result and _angle(character, view.split(" (")[0]) <= likeness.FACING:
            missing.append(f"{view} shows the face but has no sheet of this picture: run  lowpolytools measure IMAGE --name {character.NAME} --view {view}")
    if not found:
        missing.append("REFERENCE_VIEWS is empty, so nothing was compared: add a row for each view of the picture")
    missing += [f"no row of REFERENCE_VIEWS uses {name}" for name in unused]
    shapes = {v: r["silhouette"] for v, r in found.items() if r["silhouette"] is not None}
    if found and not shapes:
        missing.append("no view has an outline to compare, all were measured with --head: give a picture of the figure cut out, with a transparent background")
    low = min(shapes.values(), default=0)
    tones, zones = likeness.colours([(r["reference"], r["model"]) for r in found.values() if "reference" in r])
    seen = {}   # two pictures of one face seldom agree: a model between them cannot come closer to both
    for r in found.values():
        for key in likeness.GAZE:
            if key in r.get("reference", {}):
                seen.setdefault(key, []).append(r["reference"][key])
    between = lambda r, key: key in seen and key in r["model"] and min(seen[key]) <= r["model"][key] <= max(seen[key])
    off = [f"{view}: {text}" for view, r in found.items() for text in r.get("off", []) if not between(r, text.split()[0])] + tones
    names = {n for r in found.values() for n in r.get("compared", [])} | set(zones)
    return {"views_measured": {"pass": not missing, "detail": "; ".join(missing) or f"{', '.join(found)}: all measured against the picture"},
            "silhouette_match": {"pass": low >= SILHOUETTE_MATCH, "detail": ", ".join(f"{v} {m:.0%}" for v, m in shapes.items()) +
                                 f" (at least {SILHOUETTE_MATCH:.0%})"},
            "likeness": {"pass": not off, "detail": (", ".join(f"{v} {r['score']:.0%}" for v, r in found.items() if r.get("score")) + " alike. " if names else "") + ("; ".join(off) or not names and "no view with a sheet" or f"{len(names)} measures within their limits: {', '.join(sorted(names))}")}}


def review(character, folder: Path, references: list[Path], brief: str = "") -> dict:
    from . import blender, expressions, reference as ref_tools, speech

    folder.mkdir(parents=True, exist_ok=True)
    whole = blender.load(character, *character.build(), folder / "textures")     # before trim(), which opens the skull under the hair
    blender.leave_out(whole, character.SKELETON, "HAIR,HORN,HAT")
    for v in blender.TURNS:
        blender.render(v, character, folder / f"bald{v}.png", (420, 420))
    parts, atlases = topology.model(character)
    rig = blender.load(character, parts, atlases, folder / "textures")
    scratch = folder / "scratch.png"

    def shot(view, size, **options):
        with Image.open(blender.render(view, character, scratch, size, **options)) as im:
            return im.convert("RGB")

    shots = {view: shot(view, SIZES.get(view, (640, 900))) for view in blender.VIEWS if not view.startswith(("head", "turn"))}
    sheets, found, marked, jaws = [], {}, [], []
    pictures = [Image.open(r).convert("RGBA") for r in references]
    if references:
        images = []
        for row in character.REFERENCE_VIEWS:   # (view, crop[, picture number[, name of a pose in POSES]])
            view, (l, t, r, b), number, pose = (*row, 0, None)[:4] if len(row) < 4 else row
            if number >= len(pictures):
                raise SystemExit(f"{character.NAME} compares with {number + 1} pictures: pass --reference once for each, in order")
            w, h = pictures[number].size
            crop_box = int(l * w), int(t * h), int(r * w), int(b * h)
            crop = pictures[number].crop(crop_box).convert("RGB")
            size = (round(900 * crop.width / crop.height), 900) if pose or view not in shots else shots[view].size
            if pose:
                blender.apply_pose(rig, character.SKELETON, character.POSES[pose], 0)
            model = shot(view, size) if pose or view not in shots else shots[view]
            sheet_of = view_sheet(character, view, (l, t, r, b), references[number])
            key = view if view not in found else f"{view} ({number + 1})"
            found[key] = resemblance(character, rig, parts, view, pictures[number].crop(crop_box), sheet_of, size, scratch)
            marked += found[key].pop("marked", [])
            blender.rest_pose(rig)
            images += [(f"reference: {view}", crop), (f"model: {view}", model)]
            skin = character.C.get("skin", ())[:3]
            if skin and view in ("face", "front"):   # from other angles the hair hides part of the jaw
                wanted, own = (ref_tools.jaw(im, skin) for im in (crop, model))
                if wanted and own:
                    jaws.append((view, wanted, own))
        pages = [sheet(images[i:i + 4], folder / f"compare_row{i}.png") for i in range(0, len(images), 4)]
        sheets += stack(pages, folder, "compare", 1)
        if marked:
            sheets += stack([sheet(marked[i:i + 4], folder / f"marks_row{i}.png", 700) for i in range(0, len(marked), 4)], folder, "measures")
    rest = [v for v in shots if not references or v not in {r[0] for r in character.REFERENCE_VIEWS if len(r) < 4}]
    sheets.append(sheet([(v, shots[v]) for v in rest], folder / "other_views.png"))

    sheets.append(sheet([(v, shot(v, (640, 640))) for v in blender.VIEWS if v.startswith("head")], folder / "head.png", 640))
    bare = []
    for v in blender.TURNS:
        with Image.open(folder / f"bald{v}.png") as im:
            bare.append((f"{v} without hair", im.convert("RGB")))
        (folder / f"bald{v}.png").unlink()
    rows = [sheet(bare, folder / "turn_0.png", 420), sheet([(v, shot(v, (420, 420))) for v in blender.TURNS], folder / "turn_1.png", 420)]
    sheets += stack(rows, folder, "turns")
    tiles = [("side", shots["side"])]
    for label, hidden in (("side without arms", "arms"), ("body: without arms, coat or hair", "arms,COAT,LAPEL,CAPE,HAIR,WING")):
        blender.leave_out(rig, character.SKELETON, hidden)
        tiles.append((label, shot("side", (640, 900))))
    blender.leave_out(rig, character.SKELETON)
    sheets.append(sheet([*tiles, ("head_side", shot("head_side", (900, 900)))], folder / "profile.png"))
    rows = []
    looks = [(f"{mood}: {e} + {m}", e, m) for mood, (e, m) in MOODS.items()]
    looks += [(f"mouth {m}", character.DRAWING.default[0], m) for m in MOUTHS if m not in {m for _, m in MOODS.values()}]
    for start in range(0, len(looks), 8):
        tests = []
        for label, e, m in looks[start:start + 8]:
            blender.set_expression(character.NAME, character.DRAWING.default, e, m)
            tests.append((label, shot("head", (300, 330))))
        rows.append(sheet(tests, folder / f"look_{start}.png", 330))
    sheets += stack(rows, folder, "expressions")

    track, seconds = speech.mouth_track(SPEECH_SAMPLE)
    picks = [i for i in range(1, len(track))][:14]
    strip = []
    for i in picks:
        blender.set_expression(character.NAME, character.DRAWING.default, None, track[i][1])
        strip.append((f"{track[i][0]:.2f}s {track[i][1]}", shot("head", (200, 220))))
    sheets.append(sheet(strip, folder / "speech.png", 220))
    blender.set_expression(character.NAME, character.DRAWING.default)

    rows = []
    for view in ("front", "three_quarter"):
        frames = []
        for name, clip in {**TEST_POSES, "sit": clips_for(character)["sit"]}.items():
            blender.apply_pose(rig, character.SKELETON, clip, 0)
            frames.append((f"{name} {view}", shot(view, (420, 500), zoom=.8)))
        rows.append(sheet(frames, folder / f"pose_{view}.png", 500))
    sheets += stack(rows, folder, "poses")
    blender.rest_pose(rig)
    sheets.append(sheet([(v, blender.wires(shot(v, (900, 1100)), v, character, rig)) for v in ("front", "back")] +
                        [(v, blender.wires(shot(v, (900, 1100)), v, character, rig)) for v in ("head_three_quarter", "head_side")],
                        folder / "wires.png", 1100))

    rows = []
    for name, clip in clips_for(character).items():
        frames = []
        for view in ("front", "side"):
            for i in range(5):
                blender.apply_pose(rig, character.SKELETON, clip, i / 5)
                frames.append((f"{name} {view} {i}/5", shot(view, (240, 300), samples=3, zoom=.7)))
        rows.append(sheet(frames, folder / f"clip_{name}.png", 300))
    sheets += stack(rows, folder, "clips")
    scratch.unlink()

    checks = measure(character, parts, atlases)
    if references:
        used = {(*row, 0)[2] if len(row) < 4 else row[2] for row in character.REFERENCE_VIEWS}
        checks.update(measure_likeness(character, found, [r.name for i, r in enumerate(references) if i not in used]))
    if getattr(character, "VIVID", ()):
        absent = [n for n in character.VIVID if not ref_tools.has_colour(pictures, character.C[n][:3])]
        checks["vivid_colours_from_reference"] = {"pass": not absent, "detail": f"not in the pictures: {absent}" if absent else
                                                  f"{', '.join(character.VIVID)}: all found in the pictures"}
    if jaws:
        gap = max(b - a for _, wanted, ours in jaws for a, b in zip(wanted, ours))
        shares = lambda v: "/".join(f"{x:.2f}" for x in v)
        checks["jaw_matches"] = {"pass": gap <= JAW_GAP, "detail": "; ".join(
            f"{view}: {shares(ours)}, reference {shares(wanted)}" for view, wanted, ours in jaws) +
            f" (width from the chin up; at most {JAW_GAP} wider)"}
    checks.update(measure_motion(character, rig, parts))
    checks["head_turned"] = measure_turned(parts)
    checks["drawing_on_the_skin"] = measure_drawing(character, parts, atlases)
    checks["pixel_art_face"] = measure_pixels(character, parts, atlases)
    checks["skull"] = measure_skull(character.build()[0])
    checks["nothing_floats"] = measure_floating(character, character.build()[0])   # before trim(), which opens the skull under the hair
    checks["body_profile"] = profile.measure(character, parts)
    checks["secondary_motion"] = measure_springs(character)
    checks["no_clashes"] = measure_clashes(character, rig, parts)
    count, wasted = sum(p.triangles() for p in parts), topology.waste(character, parts, blender.sample_poses(rig, character))
    checks["triangles_earn_their_place"] = {
        "pass": wasted[0] <= topology.WASTE_LIMIT * count,
        "detail": f"{wasted[0]} of {count} could go" + (": " + "; ".join(wasted[1][:4]) if wasted[1] else "")}
    blender.bake_clips(rig, character.SKELETON, clips_for(character))
    glb = blender.export_glb(folder / "draft.glb")
    checks.update(measure(character, parts, atlases, blender.read_glb(glb)[0]))
    blender.rest_pose(rig)
    checks["glb_plays_the_same"] = measure_glb_motion(character, glb, rig)
    glb.unlink()
    result = {"character": character.NAME, "fingerprint": fingerprint(character, parts, atlases),
              "reference": ", ".join(r.name for r in references) or None, "brief": brief, "sheets": [s.name for s in sheets],
              "measured": checks, "likeness": {v: {k: r[k] for k in ("score", "table", "reference", "model")} for v, r in found.items() if "reference" in r},
              "visual": {k: {"question": q, "verdict": "pending", "note": ""} for k, q in VISUAL.items()}}
    (folder / "review.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


def stack(rows: list[Path], folder: Path, name: str, each: int = 4) -> list[Path]:
    """Join rows into a few sheets, so whoever reviews opens NAME_1.png, NAME_2.png... at a readable size."""
    out = []
    for start in range(0, len(rows), each):
        images = [Image.open(r).copy() for r in rows[start:start + each]]
        page = Image.new("RGB", (max(i.width for i in images), sum(i.height for i in images)), (240, 240, 240))
        y = 0
        for im in images:
            page.paste(im, (0, y))
            y += im.height
        out.append(folder / (f"{name}_{start // each + 1}.png" if len(rows) > each else f"{name}.png"))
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
