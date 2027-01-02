"""Blender side: turn parts into objects, render the review views, export GLB and .blend. Needs the bpy module."""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

from . import expressions, secondary
from .motion import CLIPS, TEST_POSES, clips_for
from .secondary import FPS

VIEWS = {
    # name: (azimuth in degrees, elevation, distance or None for orthographic, target height share, frame height share)
    # and, if wanted, roll in degrees (+ leans the figure to the viewer's right) and sideways aim, as a share of the unit.
    "front": (0, 2, 2.6, .52, 1.16),
    "three_quarter": (35, 10, None, .52, 1.18),
    "side": (90, 0, None, .52, 1.18),
    "back": (180, 4, None, .52, 1.18),
    # Close-ups are measured in heads: target above the chin and frame height, both as shares of the head bone.
    "face": (0, 0, 2.2, -.09, 2.39),
    "face_three_quarter": (35, 5, None, .30, 2.0),
    "head": (0, 0, 2.2, .46, 1.55),
    "head_three_quarter": (35, 5, None, .5, 1.7),
    "head_side": (90, 0, None, .5, 1.7),
    "head_back": (150, 5, None, .5, 1.7),
}
# A head can hold from the front and the side and fall apart in between: these are the angles nobody thinks of looking at.
TURNS = {f"turn{a:+d}": (a, 5, None, .45, 1.7) for a in (-70, -50, -35, -20, 20, 35, 50, 70)}
VIEWS |= TURNS
CLOSE_UPS = {v for v in VIEWS if v.startswith(("face", "head", "turn"))}


def views(character) -> dict:
    """The shared views plus the character's own (a VIEWS dictionary in its module), to match the camera of a reference."""
    return {**VIEWS, **getattr(character, "VIEWS", {})}


SIDE_ON = math.sin(math.radians(62))    # past this angle between the front of the head and the camera, MOUTH_SIDE takes over


def material(name: str, image_path: Path, alpha: bool, part=None):
    """Unlit: the painted texture is the final colour. part: MOUTH or MOUTH_SIDE, which show from the front or the side."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(image_path))
    tex.image.pack()
    tex.interpolation = "Closest"   # pixel art: hard dots
    mapping = tree.nodes.new("ShaderNodeMapping")
    mapping.name = "expression"
    uv = tree.nodes.new("ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    link = tree.links.new
    link(uv.outputs[0], mapping.inputs["Vector"])
    link(mapping.outputs[0], tex.inputs["Vector"])
    link(tex.outputs["Color"], emission.inputs["Color"])
    if alpha:
        mix, clear = tree.nodes.new("ShaderNodeMixShader"), tree.nodes.new("ShaderNodeBsdfTransparent")
        link(tex.outputs["Alpha"], mix.inputs[0])
        link(clear.outputs[0], mix.inputs[1])
        link(emission.outputs[0], mix.inputs[2])
        last = mix.outputs[0]
    else:
        last = emission.outputs[0]
    if part:
        last = _by_side(tree, part, last, uv)
    # Hide faces that look away, as game engines and three.js do with single-sided materials.
    mat.use_backface_culling = True
    side, cull, gone = (tree.nodes.new(f"ShaderNode{n}") for n in ("NewGeometry", "MixShader", "BsdfTransparent"))
    link(side.outputs["Backfacing"], cull.inputs[0])
    link(last, cull.inputs[1])
    link(gone.outputs[0], cull.inputs[2])
    link(cull.outputs[0], out.inputs["Surface"])
    return mat


def _by_side(tree, part, last, uv):
    """Hide the plane when the camera is on the other's side. What decides is how far the camera lies along the axis from ear
    to ear, and the shader knows that axis from the plane itself, so it works in every pose and in the viewport too."""
    from .geometry import normal
    face, uvs = part.faces[0], part.uvs[0]
    points = [Vector(part.verts[i]) for i in face]
    n = Vector(normal(points))
    side = 1 if part.name == "MOUTH_SIDE" and points[0].x > 0 else -1 if part.name == "MOUTH_SIDE" else 0
    k = max(range(1, len(face)), key=lambda i: abs(uvs[i][0] - uvs[0][0]) - 2 * abs(uvs[i][1] - uvs[0][1]))
    tangent = ((points[k] - points[0]) * (1 if uvs[k][0] > uvs[0][0] else -1)).normalized()
    across = n.cross(tangent)
    node, link = tree.nodes.new, tree.links.new

    def maths(operation, a, b):
        out = node("ShaderNodeMath")
        out.operation = operation
        for socket, value in zip(out.inputs, (a, b)):
            if isinstance(value, (int, float)):
                socket.default_value = value
            else:
                link(value, socket)
        return out.outputs[0]

    def vector(operation, a, b):
        out = node("ShaderNodeVectorMath")
        out.operation = operation
        link(a, out.inputs[0]), link(b, out.inputs[1])
        return out.outputs["Value" if operation == "DOT_PRODUCT" else "Vector"]
    geometry, along = node("ShaderNodeNewGeometry"), node("ShaderNodeTangent")
    along.direction_type, along.uv_map = "UV_MAP", "UVMap"
    view, up = geometry.outputs["Incoming"], geometry.outputs["True Normal"]
    other = vector("CROSS_PRODUCT", up, along.outputs[0])
    a = maths("MULTIPLY", vector("DOT_PRODUCT", view, along.outputs[0]), tangent.x)
    b = maths("ADD", maths("MULTIPLY", vector("DOT_PRODUCT", view, up), n.x), maths("MULTIPLY", vector("DOT_PRODUCT", view, other), across.x))
    if side:   # the two halves are mirrored: which one this is shows in the half of the drawing it takes
        split = node("ShaderNodeSeparateXYZ")
        link(uv.outputs[0], split.inputs[0])
        middle = (min if points[0].x > 0 else max)(u for u, _ in uvs)
        left = maths("LESS_THAN", split.outputs[0], middle)
        b = maths("MULTIPLY", b, maths("SUBTRACT", 1, maths("MULTIPLY", left, 2)) if side > 0 else maths("SUBTRACT", maths("MULTIPLY", left, 2), 1))
    turned = maths("ABSOLUTE", maths("ADD", a, b), 0)
    hide = maths("LESS_THAN" if side else "GREATER_THAN", turned, SIDE_ON)
    mix, clear = node("ShaderNodeMixShader"), node("ShaderNodeBsdfTransparent")
    link(hide, mix.inputs[0]), link(last, mix.inputs[1]), link(clear.outputs[0], mix.inputs[2])
    return mix.outputs[0]


def load(character, parts, atlases, work: Path):
    """Build the scene from scratch. Returns the armature."""
    name = character.NAME
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    work.mkdir(parents=True, exist_ok=True)
    mats = {}
    for key, atlas in atlases.items():
        path = work / f"{name}_{key}.png"
        atlas.save(path)
        drawn = {p.name: p for p in parts if p.texture == "mouth"}
        both = key == "mouth" and "MOUTH_SIDE" in drawn
        mats[key] = material(f"{name}_{key}", path, key != "body", drawn["MOUTH"] if both else None)
        if both:
            mats["MOUTH_SIDE"] = material(f"{name}_mouth_side", path, True, drawn["MOUTH_SIDE"])
    character.SKELETON.find_soles(parts)
    rig = armature(name, character.SKELETON)
    for part in parts:
        mesh = bpy.data.meshes.new(part.name)
        mesh.from_pydata(part.verts, [], part.faces)
        layer = mesh.uv_layers.new(name="UVMap")
        for poly, uvs in zip(mesh.polygons, part.uvs):
            for loop, uv in zip(poly.loop_indices, uvs):
                layer.data[loop].uv = uv
        mesh.materials.append(mats.get(part.name) or mats[part.texture])
        obj = bpy.data.objects.new(part.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        obj.parent = rig
        for i, weights in enumerate(character.SKELETON.weights(part)):
            for bone, w in weights.items():
                group = obj.vertex_groups.get(bone) or obj.vertex_groups.new(name=bone)
                group.add([i], w, "REPLACE")
        obj.modifiers.new("rig", "ARMATURE").object = rig
    return rig


def armature(name: str, skeleton):
    data = bpy.data.armatures.new(f"{name}_rig")
    rig = bpy.data.objects.new(f"{name}_rig", data)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, spec in skeleton.bones.items():
        e = data.edit_bones.new(bone)
        e.head, e.tail = spec.head, spec.tail
        if spec.parent:
            e.parent = data.edit_bones[spec.parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    return rig


def apply_pose(rig, skeleton, clip, t: float) -> None:
    """Set the armature to a clip at phase t, with hair, cloth and soft parts where their springs have them."""
    _set(rig, *secondary.clip_pose(skeleton, clip, t))


def apply_timeline(rig, timeline, t: float) -> None:
    """Set the armature to second t of a secondary.Timeline."""
    _set(rig, *timeline.at(t))


def _set(rig, spin, slide, move) -> None:
    for bone in rig.pose.bones:
        rest = bone.bone.matrix_local.to_quaternion()
        bone.rotation_quaternion = rest.inverted() @ spin[bone.name] @ rest
        bone.location = rest.inverted() @ (move if bone.name == "hips" else slide.get(bone.name, Vector()))


def rest_pose(rig) -> None:
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_quaternion, bone.location = (1, 0, 0, 0), (0, 0, 0)


def bake_clips(rig, skeleton, clips=CLIPS) -> None:
    """One action per clip, each on its own muted track, so the GLB and the .blend carry them by name."""
    rest_pose(rig)
    data = rig.animation_data_create()
    sliding = ["hips"] + [n for n, s in skeleton.bones.items() if s.spring and s.spring.elasticity]
    for name, clip in clips.items():
        action = bpy.data.actions.new(name)
        data.action = action
        frames = round(clip.seconds * FPS)
        last = {}
        for f in range(frames + 1):
            apply_pose(rig, skeleton, clip, f / frames)
            for bone in rig.pose.bones:
                q = bone.rotation_quaternion
                if bone.name in last and last[bone.name].dot(q) < 0:
                    bone.rotation_quaternion = q = -q
                last[bone.name] = q.copy()
                bone.keyframe_insert("rotation_quaternion", frame=f)
            for bone in sliding:
                rig.pose.bones[bone].keyframe_insert("location", frame=f)
        track = data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, action)
        track.mute = True
        data.action = None
    for bone in rig.pose.bones:
        bone.rotation_quaternion, bone.location = (1, 0, 0, 0), (0, 0, 0)


def deformed(rig) -> dict[str, list[Vector]]:
    """World position of every vertex in the current pose."""
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    return {o.name: [v.co.copy() for v in o.evaluated_get(graph).data.vertices] for o in rig.children}


def leave_out(rig, skeleton, what: str = "") -> None:
    """Hide parts from the renders: "arms", or the start of part names, separated by commas. Empty shows all again."""
    names = [w for w in what.split(",") if w]
    for o in rig.children:
        bones = {g.name for g in o.vertex_groups}
        arm = any(b[:-2] in ("lower_arm", "hand", "upper_arm") for b in bones) and not bones & {"hips", "spine"}
        o.hide_render = "arms" in names and arm or any(o.name.startswith(n) for n in names)
        old = o.modifiers.get("no arms")
        if old:
            o.modifiers.remove(old)
        if "arms" in names and not arm and "upper_arm_r" in bones:   # one mesh with the trunk: hide that share of it
            group = o.vertex_groups.get("arms only") or o.vertex_groups.new(name="arms only")
            limbs = {g.index for g in o.vertex_groups if g.name[:-2] in ("upper_arm", "lower_arm", "hand")}
            group.add([v.index for v in o.data.vertices if sum(g.weight for g in v.groups if g.group in limbs) > .97], 1, "REPLACE")
            mask = o.modifiers.new("no arms", "MASK")
            mask.vertex_group, mask.invert_vertex_group, mask.show_viewport = "arms only", True, False


def sample_poses(rig, character, per_clip: int = 5) -> list[dict]:
    """The rest pose, moments of every clip and the test poses, as {part: vertices}."""
    rest_pose(rig)
    out = [deformed(rig)]
    for clip in clips_for(character).values():
        for i in range(per_clip):
            apply_pose(rig, character.SKELETON, clip, i / per_clip)
            out.append(deformed(rig))
    for clip in TEST_POSES.values():
        apply_pose(rig, character.SKELETON, clip, 0)
        out.append(deformed(rig))
    rest_pose(rig)
    return out


def _box(points) -> tuple[float, ...]:
    return tuple(f(p[i] for p in points) for i in range(3) for f in (min, max))


def bounds(rig) -> dict[str, tuple[float, ...]]:
    return {name: _box(points) for name, points in deformed(rig).items()}


def import_glb(path: Path):
    """Add a GLB to the scene and return its armature."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return next(o for o in bpy.data.objects if o not in before and o.type == "ARMATURE")


def play(rig, name: str, frame: int) -> dict[str, tuple[float, ...]]:
    """Bounds of an imported character at a frame of one clip."""
    data = rig.animation_data
    for track in data.nla_tracks:
        track.mute = True
    data.action = None
    chosen = next(t for t in data.nla_tracks if t.name == name or t.strips[0].action.name.split(".")[0] == name)
    chosen.mute = False
    strip = chosen.strips[0]   # the importer may not start its clips at frame 0
    bpy.context.scene.frame_set(round(strip.frame_start) + frame)
    graph = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in rig.children_recursive:
        if o.type == "MESH":
            shape = o.evaluated_get(graph)
            out[o.name.split(".")[0]] = _box([shape.matrix_world @ v.co for v in shape.data.vertices])
    return out


def set_expression(name: str, default: tuple[str, str], eyes: str | None = None, mouth: str | None = None) -> None:
    for key, plane, wanted, home in (("eyes", "EYES", eyes, default[0]), ("mouth", "MOUTH", mouth, default[1]),
                                     ("mouth_side", "MOUTH", mouth, default[1])):
        u, v = expressions.offset(plane, wanted or home, home)
        if f"{name}_{key}" in bpy.data.materials:
            bpy.data.materials[f"{name}_{key}"].node_tree.nodes["expression"].inputs["Location"].default_value = (u, -v, 0)


def render(view: str, character, path: Path, size=(700, 900), background=(.045, .045, .047), samples: int = 6,
           zoom: float = 1.0) -> Path:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 16
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = size
    if scene.world is None:
        scene.world = bpy.data.worlds.new("review")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background") or scene.world.node_tree.nodes.new("ShaderNodeBackground")
    scene.render.film_transparent = background is None
    scene.render.image_settings.color_mode = "RGBA" if background is None else "RGB"
    bg.inputs[0].default_value = (*(background or (0, 0, 0)), 1)
    azimuth, elevation, distance, target, frame, *more = views(character)[view]
    roll, aside = (*more, 0, 0)[:2]
    cam = bpy.data.objects.get("review_camera")
    if cam is None:
        cam = bpy.data.objects.new("review_camera", bpy.data.cameras.new("review_camera"))
        scene.collection.objects.link(cam)
    if view in CLOSE_UPS:
        head = character.SKELETON.bones["head"]
        base, unit = head.head[2], head.tail[2] - head.head[2]
    else:
        base, unit = 0.0, character.HEIGHT
    aim = Vector((aside * unit, 0, base + target * unit))
    a, e = math.radians(azimuth), math.radians(elevation)
    far = distance or 6.0
    # Positive azimuth shows the character turned to the viewer's left, as in the reference.
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * far
    cam.location = aim + offset
    turned = (-offset).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll))
    cam.rotation_euler = turned.to_euler()
    span = frame * unit / zoom
    aspect = size[0] / size[1]
    if distance:
        cam.data.type, cam.data.sensor_fit = "PERSP", "VERTICAL"
        cam.data.angle = 2 * math.atan(span / 2 / far)
    else:
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = span * max(1, aspect)
    scene.camera = cam
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    return path


def pixels(view: str, character, path: Path) -> bytes:
    from PIL import Image
    with Image.open(render(view, character, path, (450, 560), samples=4)) as im:
        return im.convert("L").tobytes()


def wires(image, view: str, character, rig):
    """Draw the edges of the faces that look at the camera over a render of the same view."""
    from bpy_extras.object_utils import world_to_camera_view
    from PIL import ImageDraw
    scene, cam = bpy.context.scene, bpy.data.objects["review_camera"]
    bpy.context.view_layer.update()
    draw, look = ImageDraw.Draw(image), cam.matrix_world.to_quaternion() @ Vector((0, 0, 1))
    points = deformed(rig)
    for obj in rig.children:
        flat = [world_to_camera_view(scene, cam, p) for p in points[obj.name]]
        flat = [(p.x * image.width, (1 - p.y) * image.height) for p in flat]
        for face in obj.data.polygons:
            if face.normal.dot(look) > .02:
                draw.polygon([flat[i] for i in face.vertices], outline=(20, 200, 190))
    return image


def landmarks(character, rig, parts, face: tuple[str, str], size: tuple[int, int]) -> dict:
    """Where eyes, mouth and chin fall in the last render, as shares of it: what likeness.measure() finds in a picture."""
    from bpy_extras.object_utils import world_to_camera_view
    scene, cam, points = bpy.context.scene, bpy.data.objects["review_camera"], deformed(rig)
    scene.render.resolution_x, scene.render.resolution_y = size
    flat = lambda p: (lambda q: (q.x, 1 - q.y))(world_to_camera_view(scene, cam, Vector(p)))
    own = {p.name: p for p in parts}
    out, drawn = {"skin": list(character.C["skin"][:3]) if "skin" in character.C else None}, character.DRAWING.dots(*face)
    for key, name in (("eyes", "EYES"), ("mouth", "MOUTH")):
        boxes = []
        for corners in drawn[key]:
            spots = []
            for u, v in corners:
                best = None
                for f, uvs in zip(own[name].faces, own[name].uvs):
                    for i in range(1, len(f) - 1):
                        (a, b), (c, d), (e, g) = uvs[0], uvs[i], uvs[i + 1]
                        area = (c - a) * (g - b) - (e - a) * (d - b)
                        if abs(area) < 1e-12:
                            continue
                        s, t = ((u - a) * (g - b) - (e - a) * (v - b)) / area, ((c - a) * (v - b) - (u - a) * (d - b)) / area
                        outside = max(-s, -t, s + t - 1, 0)   # the edge of a dot may fall just off the plane
                        if best is None or outside < best[0]:
                            p, q, r = (points[name][f[k]] for k in (0, i, i + 1))
                            best = outside, p + (q - p) * s + (r - p) * t
                spots.append(flat(best[1]))
            xs, ys = zip(*spots)
            boxes.append([min(xs), min(ys), max(xs), max(ys)])
        out[key] = (sorted(boxes) if key == "eyes" else boxes[0]) if boxes else None
    head = own["HEAD"]
    low = min(v[2] for v in head.verts)
    out["chin"] = max(flat(points["HEAD"][i])[1] for i, v in enumerate(head.verts) if v[2] < low + 1e-4)
    place = world_to_camera_view(scene, cam, points["HEAD"][head.verts.index(min(head.verts, key=lambda v: v[2]))])
    wide = cam.data.ortho_scale / max(1, size[0] / size[1]) if cam.data.type == "ORTHO" else 2 * place.z * math.tan(cam.data.angle / 2)
    out["units"] = {"metres": wide}   # in the height of the render, at the distance of the head
    image, eyes = character.DRAWING.atlases()[0]["eyes"].image, own["EYES"]
    face, uvs = max(zip(eyes.faces, eyes.uvs), key=lambda q: max(u for u, _ in q[1]) - min(u for u, _ in q[1]))
    i, j = max(((i, j) for i in range(len(face)) for j in range(i)), key=lambda q: abs(uvs[q[0]][0] - uvs[q[1]][0]))
    apart = math.hypot((uvs[i][0] - uvs[j][0]) * image.width, (uvs[i][1] - uvs[j][1]) * image.height)
    out["units"]["dots"] = wide / ((points["EYES"][face[i]] - points["EYES"][face[j]]).length / apart)
    return out


def bare_head(character, rig, size: tuple[int, int]) -> list[list[tuple[float, float]]]:
    """Faces of the skull in the last render, as shares of it: whole, also where trim() opened it under the hair."""
    from bpy_extras.object_utils import world_to_camera_view
    scene, cam = bpy.context.scene, bpy.data.objects["review_camera"]
    scene.render.resolution_x, scene.render.resolution_y = size
    head = next(p for p in character.build()[0] if p.name == "HEAD")
    bone = rig.pose.bones["head"]
    move = rig.matrix_world @ bone.matrix @ bone.bone.matrix_local.inverted()
    spots = [(q.x, 1 - q.y) for q in (world_to_camera_view(scene, cam, move @ Vector(v)) for v in head.verts)]
    return [[spots[i] for i in f] for f in head.faces]


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = Path(path).read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + size]), data[20 + size:]


def export_glb(path: Path) -> Path:
    """Export for the web and video tools. The materials are written as KHR_materials_unlit."""
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    rig = objects[0].parent
    swapped, cut = {}, set()
    for mat in {o.data.materials[0] for o in objects}:
        plain = bpy.data.materials.new(mat.name + "_export")
        plain.use_nodes = True
        tree = plain.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        tex = tree.nodes.new("ShaderNodeTexImage")
        source = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE")
        tex.image, tex.interpolation = source.image, source.interpolation
        tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        if not mat.name.endswith("_body"):
            tree.links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
            if tex.interpolation == "Closest":
                cut.add(mat.name)
        swapped[mat] = plain
    for o in objects:
        o.data.materials[0] = swapped[o.data.materials[0]]
        o.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_animation_mode="NLA_TRACKS", export_optimize_animation_size=True)
    back = {v: k for k, v in swapped.items()}
    for o in objects:
        o.data.materials[0] = back[o.data.materials[0]]
    for plain in back:
        bpy.data.materials.remove(plain)

    gltf, rest = read_glb(path)
    for mat in gltf["materials"]:
        mat["name"] = mat["name"].removesuffix("_export")
        mat["extensions"] = {"KHR_materials_unlit": {}}
        mat["pbrMetallicRoughness"].update(metallicFactor=0, roughnessFactor=1)
        if mat["name"].endswith("_mouth_side"):   # a plain viewer shows MOUTH alone; web/lowpoly-character.js swaps them
            mat["pbrMetallicRoughness"]["baseColorFactor"] = [1, 1, 1, 0]
        if mat["name"] in cut:   # hard edges need no sorting, so cut-out hair and wings never draw in the wrong order
            mat.update(alphaMode="MASK", alphaCutoff=.5)
    gltf["extensionsUsed"] = sorted(set(gltf.get("extensionsUsed", [])) | {"KHR_materials_unlit"})
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    Path(path).write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) +
                           struct.pack("<I4s", len(text), b"JSON") + text + rest)
    return Path(path)


def save_blend(path: Path) -> Path:
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(path).resolve()), copy=True)
    return Path(path)
