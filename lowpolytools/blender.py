"""Blender side: turn parts into objects, render the review views, export GLB and .blend. Needs the bpy module."""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bpy
from mathutils import Vector

VIEWS = {
    # name: (azimuth in degrees, elevation, distance or None for orthographic, target height share, frame height share)
    "front": (0, 2, 2.6, .52, 1.16),
    "three_quarter": (35, 10, None, .52, 1.18),
    "side": (90, 0, None, .52, 1.18),
    "back": (180, 4, None, .52, 1.18),
    "face": (0, 0, 2.2, .80, .43),
    "face_three_quarter": (35, 5, None, .87, .36),
}


def material(name: str, image_path: Path, alpha: bool):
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
        link(mix.outputs[0], out.inputs["Surface"])
    else:
        link(emission.outputs[0], out.inputs["Surface"])
    return mat


def load(name: str, parts, atlases, work: Path) -> list:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    work.mkdir(parents=True, exist_ok=True)
    mats = {}
    for key, atlas in atlases.items():
        path = work / f"{name}_{key}.png"
        atlas.save(path)
        mats[key] = material(f"{name}_{key}", path, alpha=key != "body")
    objects = []
    for part in parts:
        mesh = bpy.data.meshes.new(part.name)
        mesh.from_pydata(part.verts, [], part.faces)
        layer = mesh.uv_layers.new(name="UVMap")
        for poly, uvs in zip(mesh.polygons, part.uvs):
            for loop, uv in zip(poly.loop_indices, uvs):
                layer.data[loop].uv = uv
        mesh.materials.append(mats[part.texture])
        obj = bpy.data.objects.new(part.name, mesh)
        obj["bone"] = part.bone
        bpy.context.scene.collection.objects.link(obj)
        objects.append(obj)
    return objects


def set_expression(name: str, eyes: tuple[float, float] = (0, 0), mouth: tuple[float, float] = (0, 0)) -> None:
    for key, (u, v) in (("eyes", eyes), ("mouth", mouth)):
        node = bpy.data.materials[f"{name}_{key}"].node_tree.nodes["expression"]
        node.inputs["Location"].default_value = (u, v, 0)


def render(view: str, height: float, path: Path, size=(700, 900), background=(.045, .045, .047)) -> Path:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 0
    scene.cycles.transparent_max_bounces = 16
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = size
    if scene.world is None:
        scene.world = bpy.data.worlds.new("review")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background") or scene.world.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs[0].default_value = (*background, 1)
    azimuth, elevation, distance, target, frame = VIEWS[view]
    cam = bpy.data.objects.get("review_camera")
    if cam is None:
        cam = bpy.data.objects.new("review_camera", bpy.data.cameras.new("review_camera"))
        scene.collection.objects.link(cam)
    aim = Vector((0, 0, target * height))
    a, e = math.radians(azimuth), math.radians(elevation)
    far = distance or 6.0
    # Positive azimuth shows the character turned to the viewer's left, as in the reference.
    offset = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * far
    cam.location = aim + offset
    cam.rotation_euler = (-offset).to_track_quat("-Z", "Y").to_euler()
    span = frame * height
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


def read_glb(path: Path) -> tuple[dict, bytes]:
    data = Path(path).read_bytes()
    size = struct.unpack_from("<I", data, 12)[0]
    return json.loads(data[20:20 + size]), data[20 + size:]


def export_glb(path: Path) -> Path:
    """Export for the web and video tools. The materials are written as KHR_materials_unlit."""
    objects = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    swapped = {}
    for mat in {o.data.materials[0] for o in objects}:
        plain = bpy.data.materials.new(mat.name + "_export")
        plain.use_nodes = True
        tree = plain.node_tree
        shader = next(n for n in tree.nodes if n.type == "BSDF_PRINCIPLED")
        tex = tree.nodes.new("ShaderNodeTexImage")
        tex.image = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE").image
        tree.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
        if not mat.name.endswith("_body"):
            tree.links.new(tex.outputs["Alpha"], shader.inputs["Alpha"])
        swapped[mat] = plain
    for o in objects:
        o.data.materials[0] = swapped[o.data.materials[0]]
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", use_selection=True, export_yup=True,
                              export_extras=True)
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
    gltf["extensionsUsed"] = sorted(set(gltf.get("extensionsUsed", [])) | {"KHR_materials_unlit"})
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    Path(path).write_bytes(struct.pack("<4sII", b"glTF", 2, 20 + len(text) + len(rest)) +
                           struct.pack("<I4s", len(text), b"JSON") + text + rest)
    return Path(path)


def save_blend(path: Path) -> Path:
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(path).resolve()), copy=True)
    return Path(path)
