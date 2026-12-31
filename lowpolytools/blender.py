"""Blender side: turn parts into objects, render the review views, export GLB and .blend. Needs the bpy module."""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bpy
from mathutils import Matrix, Quaternion, Vector

from . import expressions
from .motion import CLIPS, TEST_POSES, clips_for, sway_angles

FPS = 24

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
CLOSE_UPS = {v for v in VIEWS if v.startswith(("face", "head"))}


def views(character) -> dict:
    """The shared views plus the character's own (a VIEWS dictionary in its module), to match the camera of a reference."""
    return {**VIEWS, **getattr(character, "VIEWS", {})}


def material(name: str, image_path: Path, alpha: bool, hard: bool = False):
    """Unlit: the painted texture is the final colour."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    out = tree.nodes.new("ShaderNodeOutputMaterial")
    emission = tree.nodes.new("ShaderNodeEmission")
    tex = tree.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(image_path))
    tex.image.pack()
    tex.interpolation = "Closest" if hard else "Linear"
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
    # Hide faces that look away, as game engines and three.js do with single-sided materials.
    mat.use_backface_culling = True
    side, cull, gone = (tree.nodes.new(f"ShaderNode{n}") for n in ("NewGeometry", "MixShader", "BsdfTransparent"))
    link(side.outputs["Backfacing"], cull.inputs[0])
    link(last, cull.inputs[1])
    link(gone.outputs[0], cull.inputs[2])
    link(cull.outputs[0], out.inputs["Surface"])
    return mat


def load(character, parts, atlases, work: Path):
    """Build the scene from scratch. Returns the armature."""
    name, pixel = character.NAME, getattr(character, "PIXEL", 1)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    work.mkdir(parents=True, exist_ok=True)
    mats = {}
    for key, atlas in atlases.items():
        path = work / f"{name}_{key}.png"
        atlas.save(path, pixel)
        mats[key] = material(f"{name}_{key}", path, key != "body", pixel > 1 or atlas.pixelated)
    character.SKELETON.find_soles(parts)
    rig = armature(name, character.SKELETON)
    for part in parts:
        mesh = bpy.data.meshes.new(part.name)
        mesh.from_pydata(part.verts, [], part.faces)
        layer = mesh.uv_layers.new(name="UVMap")
        for poly, uvs in zip(mesh.polygons, part.uvs):
            for loop, uv in zip(poly.loop_indices, uvs):
                layer.data[loop].uv = uv
        mesh.materials.append(mats[part.texture])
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


def _turn(angles) -> Quaternion:
    x, y, z = (math.radians(a) for a in angles)
    return Quaternion((0, 0, 1), z) @ Quaternion((1, 0, 0), x) @ Quaternion((0, 1, 0), y)


def apply_pose(rig, skeleton, clip, t: float) -> None:
    """Set the armature to a clip at phase t. Feet are kept on the floor unless the clip is airborne."""
    pose = clip.pose(t % 1)
    leg = skeleton.bones["upper_leg_r"].head[2]
    spin = {}
    for bone, spec in skeleton.bones.items():
        angles = pose.turn.get(bone, (0, 0, 0))
        if spec.sway:
            holders, up = [], spec.parent
            while up:
                holders.append(up)
                up = skeleton.bones[up].parent
            root = not skeleton.bones[spec.parent].sway
            angles = sway_angles(clip.pose, t, clip.seconds, spec.sway, holders, root, spec.firm)
        spin[bone] = _turn(angles)
    if skeleton.head_radius:
        for side in "rl":
            _open_arm(skeleton, spin, side)
    # Forward kinematics in world axes, to find how far the soles are from the floor.
    placed = {}
    for bone, spec in skeleton.bones.items():
        if spec.clear:
            # Only what the pose adds counts: at rest the cloth hangs where it was modelled.
            need = {way: [min(max(0, _clear_of_leg(skeleton, placed, spec, spin[bone], side, way)
                              - _clear_of_leg(skeleton, None, spec, Quaternion(), side, way)), math.radians(78)) for side in
                          (bone[-1], "l" if bone[-1] == "r" else "r")] for way in (1, -1)}
            # The cloth is one piece: a leg also lifts the panel beside it, and drags the front ones along.
            floor = lambda way: _clear_of_floor(skeleton, placed, spec, spin[bone], way) if clip.grounded else 0
            if spec.clear == "back":
                swing = max(need[1][0], .85 * need[1][1], floor(1))
            elif _covers_legs(skeleton, spec):
                swing = -max(need[-1][0], .85 * need[-1][1], floor(-1))
            else:   # an open coat: its fronts hang outside the legs and fall back with the rest
                swing = max(.6 * max(need[1]), floor(1), 0)
            spin[bone] = Quaternion((1, 0, 0), swing) @ spin[bone]
        elif spec.sway and not spec.firm and spec.tail[2] < sum(e[2] for e in (skeleton.bones["head"].head, skeleton.bones["head"].tail)) / 2:
            spin[bone] = _off_the_body(skeleton, placed, spec, spin[bone])
        around = Matrix.Translation(spec.head) @ spin[bone].to_matrix().to_4x4() @ Matrix.Translation(-Vector(spec.head))
        placed[bone] = (placed[spec.parent] if spec.parent else Matrix()) @ around
    soles = []
    for side in "rl":
        for p in skeleton.soles[side]:
            soles.append((placed[f"foot_{side}"] @ Vector(p)).z)
    drop = -min(soles)
    move = Vector((pose.shift * leg, 0, drop + pose.lift * leg))
    for bone in rig.pose.bones:
        rest = bone.bone.matrix_local.to_quaternion()
        bone.rotation_quaternion = rest.inverted() @ spin[bone.name] @ rest
        bone.location = rest.inverted() @ move if bone.name == "hips" else (0, 0, 0)


def apply_blend(rig, skeleton, clips, plan: list[tuple[float, str]], t: float, fade: float = .3) -> None:
    """Pose at time t of a sequence of clips [(start, name)], easing from each clip into the next."""
    i = max(k for k, (start, _) in enumerate(plan) if start <= t + 1e-6)
    start, name = plan[i]
    apply_pose(rig, skeleton, clips[name], (t - start) / clips[name].seconds)
    if i == 0 or t - start >= fade:
        return
    k = (t - start) / fade
    k = k * k * (3 - 2 * k)
    new = {b.name: (b.rotation_quaternion.copy(), b.location.copy()) for b in rig.pose.bones}
    before, old = plan[i - 1]
    apply_pose(rig, skeleton, clips[old], (t - before) / clips[old].seconds)
    for bone in rig.pose.bones:
        q, at = new[bone.name]
        bone.rotation_quaternion = bone.rotation_quaternion.slerp(q, k)
        bone.location = bone.location.lerp(at, k)


def _covers_legs(skeleton, spec) -> bool:
    """A front panel in front of the legs, as in a skirt, rather than at their sides."""
    leg = skeleton.bones["upper_leg_r"]
    return abs(spec.tail[0]) < abs(leg.head[0]) + .22 * (leg.head[2] - leg.tail[2])


def _off_the_body(skeleton, placed, spec, spin) -> Quaternion:
    """Swing long hair outwards until its tip is a little farther from the torso than it was modelled."""
    chest = placed["chest"].inverted()
    facing = (chest @ placed["head"]).to_3x3() @ Vector((0, math.copysign(1, spec.tail[1]), 0))
    out = Vector((facing.x, facing.y, 0)).normalized()
    axis = (placed[spec.parent].inverted() @ placed["chest"]).to_3x3() @ Vector((0, 0, -1)).cross(out)
    hang = Vector(spec.tail) - Vector(spec.head)
    for degrees in range(0, 91, 2):
        turned = Quaternion(axis, math.radians(degrees)) @ spin
        tip = chest @ placed[spec.parent] @ (Vector(spec.head) + turned @ hang)
        if tip.dot(out) >= 1.08 * abs(spec.tail[1]):
            return turned
    return spin


def _clear_of_floor(skeleton, placed, spec, spin, way: int) -> float:
    """Swing that lays a long coat on the floor instead of through it when the character sits or squats."""
    floor = min((placed[f"foot_{s}"] @ Vector(p)).z for s in "rl" for p in skeleton.soles[s])
    above = (placed[spec.parent] @ Vector(spec.head)).z - floor
    hang = placed[spec.parent].to_3x3() @ (spin @ (Vector(spec.tail) - Vector(spec.head)))
    length = math.hypot(hang.y, hang.z) * 1.12
    if above >= length:
        return -math.pi
    return math.acos(max(above, 0) / length) - math.atan2(way * hang.y, -hang.z)


def _clear_of_leg(skeleton, placed, spec, spin, side: str, sign: int) -> float:
    """Extra swing about X, in radians, that keeps a cloth panel in front of, or behind, one leg."""
    thigh, shin = skeleton.bones[f"upper_leg_{side}"], skeleton.bones[f"lower_leg_{side}"]
    to_parent = placed[spec.parent].inverted() if placed else Matrix()
    hip, knee, ankle = (to_parent @ ((placed[b] if placed else Matrix()) @ Vector(p)) for b, p in (
        (f"upper_leg_{side}", thigh.head), (f"lower_leg_{side}", shin.head), (f"lower_leg_{side}", shin.tail)))
    root = Vector(spec.head)
    tip = root + spin @ (Vector(spec.tail) - root)
    length, need = (tip - root).length, 0.0
    lean = lambda p: math.atan2(sign * (p.y - root.y), root.z - p.z)
    margin = .10 * length
    # A panel made of two bones must also clear what its lower half will meet.
    reach = length + sum(math.dist(b.head, b.tail) for b in skeleton.bones.values()
                         if b.clear and math.dist(b.head, spec.tail) < 1e-6)
    points = [a.lerp(b, i / 6) for a, b in ((hip, knee), (knee, ankle)) for i in range(1, 7)]
    sole = (to_parent @ placed[f"foot_{side}"]) if placed else Matrix()
    points += [sole @ Vector(p) for p in skeleton.soles[side]]
    for p in points:
        p.y += sign * margin
        down = math.hypot(p.y - root.y, p.z - root.z)
        if p.z < root.z and .2 * length < down < reach * 1.12:
            need = max(need, lean(p) - lean(tip))
    return need


def _open_arm(skeleton, spin, side: str) -> None:
    """Open a raised arm sideways until forearm and hand clear the head, however big the head is."""
    def place(bone):
        spec = skeleton.bones[bone]
        around = Matrix.Translation(spec.head) @ spin[bone].to_matrix().to_4x4() @ Matrix.Translation(-Vector(spec.head))
        return (place(spec.parent) if spec.parent else Matrix()) @ around
    head, original = skeleton.bones["head"], spin[f"upper_arm_{side}"]
    bent = spin[f"lower_arm_{side}"]
    middle = place("head") @ ((Vector(head.head) + Vector(head.tail)) / 2)
    hand = skeleton.bones[f"hand_{side}"]
    sign, reach = 1 if side == "r" else -1, skeleton.head_radius + .25 * (Vector(hand.tail) - Vector(hand.head)).length

    def clear(degrees):
        turn = math.radians(sign * degrees)
        if low_hand:   # unbend the elbow until the hand is off the face
            spin[f"lower_arm_{side}"] = Quaternion((0, 0, 1), turn) @ bent
        else:
            spin[f"upper_arm_{side}"] = Quaternion((0, 1, 0), turn) @ original
        arm = place(f"lower_arm_{side}")
        elbow, wrist = (arm @ Vector(p) for p in (skeleton.bones[f"lower_arm_{side}"].head, hand.head))
        tip = place(f"hand_{side}") @ Vector(hand.tail)
        if tip.z < middle.z:   # a hand at the chin is there on purpose: keep it off the skin
            return all((wrist.lerp(tip, i / 2) - middle).length > 1.0 * skeleton.head_radius for i in range(3))
        points = [elbow.lerp(wrist, i / 4) for i in range(5)] + [wrist.lerp(tip, i / 3) for i in range(1, 4)]
        return all((p - middle).length > reach for p in points)

    low_hand = (place(f"hand_{side}") @ Vector(hand.tail)).z < middle.z
    if clear(0):
        return
    low, high = 0.0, 60.0
    if not clear(high):
        clear(0)
        return
    for _ in range(7):
        half = (low + high) / 2
        low, high = (low, half) if clear(half) else (half, high)
    clear(high)


def rest_pose(rig) -> None:
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.rotation_quaternion, bone.location = (1, 0, 0, 0), (0, 0, 0)


def bake_clips(rig, skeleton, clips=CLIPS) -> None:
    """One action per clip, each on its own muted track, so the GLB and the .blend carry them by name."""
    rest_pose(rig)
    data = rig.animation_data_create()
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
            rig.pose.bones["hips"].keyframe_insert("location", frame=f)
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
    for key, plane, wanted, home in (("eyes", "EYES", eyes, default[0]), ("mouth", "MOUTH", mouth, default[1])):
        u, v = expressions.offset(plane, wanted or home, home)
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
