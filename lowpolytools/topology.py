"""Find triangles that add nothing: faces nobody can ever see, and points a straight surface does not need."""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

from .geometry import normal

WASTE_LIMIT = 0.04      # share of the triangles
FLAT = math.cos(math.radians(2.5))
STRAIGHT = 0.0012       # distance to the straight line, as a share of the height
SAME_WEIGHT = 0.08


def spare_points(part, weights, height: float) -> list[int]:
    """Vertices that can go without changing the shape, the painting or the way the part bends."""
    around, edge_faces = {}, {}
    for f, face in enumerate(part.faces):
        for k, i in enumerate(face):
            around.setdefault(i, []).append((f, k))
            edge_faces.setdefault(frozenset((i, face[k - 1])), []).append(f)
    normals = [normal([part.verts[i] for i in f]) for f in part.faces]
    out = []
    for v, corners in around.items():
        groups = []   # faces that lie on the same plane
        for f, k in corners:
            for g in groups:
                if sum(a * b for a, b in zip(normals[f], normals[g[0][0]])) > FLAT:
                    g.append((f, k))
                    break
            else:
                groups.append([(f, k)])
        if len(groups) > 2:
            continue
        # A change of colour or of drawing inside a plane needs its edge.
        uv = lambda c: part.uvs[c[0]][c[1]]
        if any(math.dist(uv(a), uv(b)) > .03 for g in groups for a in g for b in g):
            continue
        ring = {part.faces[f][j] for f, k in corners for j in (k - 1, (k + 1) % len(part.faces[f]))}
        border = [n for n in ring if len(edge_faces[frozenset((v, n))]) == 1]
        crease = [n for n in ring if len({i for i, g in enumerate(groups) for f, _ in g
                                          if f in edge_faces[frozenset((v, n))]}) == 2]
        ends = border or crease or list(ring)
        if (border or crease) and len(ends) != 2:
            continue
        for a in ends:
            b = next((b for b in ends if b > a and _between(part.verts[a], part.verts[v], part.verts[b], height)), None)
            if b is None:
                continue
            t = math.dist(part.verts[a], part.verts[v]) / (math.dist(part.verts[a], part.verts[b]) or 1)
            bones = {*weights[a], *weights[b], *weights[v]}
            if all(abs(weights[a].get(k, 0) * (1 - t) + weights[b].get(k, 0) * t - weights[v].get(k, 0)) < SAME_WEIGHT
                   for k in bones):
                out.append(v)
                break
    return out


def folds(part, height: float) -> int:
    """Edges where the surface turns back on itself: usually rings given in the wrong order."""
    normals, at, count = [normal([part.verts[i] for i in f]) for f in part.faces], {}, 0
    for f, face in enumerate(part.faces):
        for k, i in enumerate(face):
            at.setdefault(frozenset((i, face[k - 1])), []).append(f)
    for edge, faces in at.items():
        a, b = (part.verts[i] for i in edge) if len(edge) == 2 else ((0, 0, 0), (0, 0, 0))
        if len(faces) == 2 and math.dist(a, b) > .02 * height:
            count += sum(p * q for p, q in zip(normals[faces[0]], normals[faces[1]])) < -.96
    return count


def _between(a, v, b, height: float) -> bool:
    ab, av = [q - p for p, q in zip(a, b)], [q - p for p, q in zip(a, v)]
    size = sum(c * c for c in ab)
    if not size:
        return False
    t = sum(p * q for p, q in zip(ab, av)) / size
    return .02 < t < .98 and math.dist(av, [c * t for c in ab]) < STRAIGHT * height


def hidden_faces(poses: list[dict], parts) -> dict[str, list[int]]:
    """Faces that no camera around the character sees in any of the poses {part: vertices}."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    views = []
    for i in range(48):   # evenly spread directions
        z = 1 - 2 * (i + .5) / 48
        r, a = math.sqrt(1 - z * z), i * 2.39996
        views.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    unseen = {(p.name, f) for p in parts if p.texture == "body" for f in range(len(p.faces))}
    for pose in poses:
        verts, faces = [], []
        for p in parts:
            if p.texture != "body":   # the drawn planes are mostly transparent
                continue
            base = len(verts)
            verts += [Vector(v) for v in pose[p.name]]
            faces += [((p.name, f), [base + i for i in face]) for f, face in enumerate(p.faces)]
        tree = BVHTree.FromPolygons(verts, [f for _, f in faces])
        for own, (key, face) in enumerate(faces):
            if key not in unseen:
                continue
            pts = [verts[i] for i in face]
            middle = sum(pts, Vector()) / len(pts)
            n = Vector(normal(pts))
            spots = [middle] + [middle.lerp(p, .8) for p in pts] + [middle.lerp((a + b) / 2, .8) for a, b in zip(pts, pts[1:])]
            if any(_escapes(tree, s + n * 1e-4, d, own) for d in views if d.dot(n) > .05 for s in spots):
                unseen.discard(key)
    out = {}
    for name, f in sorted(unseen):
        out.setdefault(name, []).append(f)
    return out


def seen_from_behind(pose: dict, parts, names, height: float) -> dict[str, float]:
    """Area of the named parts, in thousandths of the height squared, that a camera behind the character sees."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    views = [Vector((math.sin(a), math.cos(a), z)).normalized() for a in (-.7, -.35, 0, .35, .7) for z in (0, .1)]
    verts, faces, owner = [], [], []
    for p in parts:
        if p.texture == "body":
            base = len(verts)
            verts += [Vector(v) for v in pose[p.name]]
            faces += [[base + i for i in face] for face in p.faces]
            owner += [p.name] * len(p.faces)
    tree, area = BVHTree.FromPolygons(verts, faces), {}
    for own, (name, face) in enumerate(zip(owner, faces)):
        if name not in names:
            continue
        pts = [verts[i] for i in face]
        n = Vector(normal(pts))
        for a, b in zip(pts[1:], pts[2:]):
            size = (a - pts[0]).cross(b - pts[0]).length / 2
            grid = [(u / 6, v / 6) for u in range(7) for v in range(7 - u)]
            spots = [pts[0] + (a - pts[0]) * (.02 + .94 * u) + (b - pts[0]) * (.02 + .94 * v) + n * 1e-4 for u, v in grid]
            hits = sum(any(d.dot(n) > .05 and _escapes(tree, s, d, own) for d in views) for s in spots)
            area[name] = area.get(name, 0) + size * hits / len(spots) / height ** 2 * 1000
    return {k: v for k, v in area.items() if v}


def _escapes(tree, origin, direction, own: int) -> bool:
    """A camera in that direction sees the point: only faces turned to the camera can cover it."""
    for _ in range(24):
        hit, n, index, _ = tree.ray_cast(origin, direction)
        if hit is None:
            return True
        if n.dot(direction) > 0 and index != own:   # a bent quad may pass over its own middle
            return False
        origin = hit + direction * 1e-6     # short: cloth and its lining may lie closer than a tenth of a millimetre
    return False


def _shape(parts) -> str:
    return hashlib.sha256(repr([(p.name, [tuple(round(c, 5) for c in v) for v in p.verts], p.faces) for p in parts])
                          .encode()).hexdigest()[:16]


def _trim_file(character) -> Path:
    return Path(character.__file__).with_suffix(".trim.json")


def model(character):
    """What build() returns, without the faces recorded by trim(). The record is ignored if the shape has changed."""
    parts, atlases = character.build()
    path = _trim_file(character)
    if path.is_file():
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["shape"] == _shape(parts):
            for part in parts:
                _drop(part, set(record["unseen"].get(part.name, [])))
            parts = [p for p in parts if p.faces]   # an ear under the hair goes altogether
    return parts, atlases


def untrim(character) -> None:
    _trim_file(character).unlink(missing_ok=True)


def _drop(part, faces: set[int]) -> None:
    keep = [f for f in range(len(part.faces)) if f not in faces]
    part.uvs = [part.uvs[f] for f in keep]
    used = sorted({i for f in keep for i in part.faces[f]})
    new = {old: k for k, old in enumerate(used)}
    part.faces = [tuple(new[i] for i in part.faces[f]) for f in keep]
    part.verts = [part.verts[i] for i in used]


def trim(character, parts, poses) -> int:
    """Record the faces that no pose ever shows. Returns how many triangles that saves."""
    unseen = hidden_faces(poses, parts)
    _trim_file(character).write_text(json.dumps({"shape": _shape(parts), "unseen": unseen}) + "\n", encoding="utf-8")
    return sum(len(p.faces[f]) - 2 for p in parts for f in unseen.get(p.name, []))


def waste(character, parts, poses) -> tuple[int, list[str]]:
    """Triangles that could go, and where they are."""
    hidden, total, notes = hidden_faces(poses, parts), 0, []
    for part in parts:
        buried = sum(len(part.faces[f]) - 2 for f in hidden.get(part.name, []))
        spare = 2 * len(spare_points(part, character.SKELETON.weights(part), character.HEIGHT))
        if buried + spare:
            total += buried + spare
            notes.append((buried + spare, f"{part.name} {buried} never seen, {spare} on straight surfaces"))
    return total, [n for _, n in sorted(notes, reverse=True)]
