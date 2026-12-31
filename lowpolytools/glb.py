"""Write a Mesh as a binary glTF 2.0 (.glb) with flat normals and per-vertex colours (COLOR_0).

Material: metallic 0, roughness 1, double-sided, base colour white so COLOR_0 gives the palette.
Triangles are not indexed, so every face keeps its own normal, which is what flat shading needs.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np

from .mesh import Mesh


def _pad(data: bytes, fill: bytes) -> bytes:
    return data + fill * ((4 - len(data) % 4) % 4)


def build_arrays(mesh: Mesh) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    n = len(mesh.tris) * 3
    pos = np.empty((n, 3), dtype=np.float32)
    nor = np.empty((n, 3), dtype=np.float32)
    col = np.empty((n, 3), dtype=np.float32)
    for i, (a, b, c, colour) in enumerate(mesh.tris):
        e1 = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
        e2 = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
        nx = e1[1] * e2[2] - e1[2] * e2[1]
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        nz = e1[0] * e2[1] - e1[1] * e2[0]
        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        normal = (nx / length, ny / length, nz / length)
        pos[3 * i:3 * i + 3] = (a, b, c)
        nor[3 * i:3 * i + 3] = normal
        col[3 * i:3 * i + 3] = colour
    return pos, nor, col


def write_glb(mesh: Mesh, path: str | Path) -> dict:
    if not mesh.tris:
        raise ValueError("mesh has no triangles")
    pos, nor, col = build_arrays(mesh)
    blobs = [pos.tobytes(), nor.tobytes(), col.tobytes()]
    offsets, cursor = [], 0
    for blob in blobs:
        offsets.append(cursor)
        cursor += len(blob)
    binary = b"".join(blobs)
    count = len(pos)
    lo, hi = pos.min(axis=0).tolist(), pos.max(axis=0).tolist()

    gltf = {
        "asset": {"version": "2.0", "generator": "LowpolyTools"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": mesh.name}],
        "meshes": [{"name": mesh.name, "primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2},
            "material": 0, "mode": 4,
        }]}],
        "materials": [{"name": "flat_vertex_colour", "doubleSided": True,
                       "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1],
                                                "metallicFactor": 0.0, "roughnessFactor": 1.0}}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": offsets[0], "byteLength": len(blobs[0]), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[1], "byteLength": len(blobs[1]), "target": 34962},
            {"buffer": 0, "byteOffset": offsets[2], "byteLength": len(blobs[2]), "target": 34962},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": count, "type": "VEC3", "min": lo, "max": hi},
            {"bufferView": 1, "componentType": 5126, "count": count, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": count, "type": "VEC3"},
        ],
    }
    json_bytes = _pad(json.dumps(gltf, separators=(",", ":")).encode("utf-8"), b" ")
    bin_bytes = _pad(binary, b"\x00")
    total = 12 + 8 + len(json_bytes) + 8 + len(bin_bytes)
    out = bytearray()
    out += struct.pack("<4sII", b"glTF", 2, total)
    out += struct.pack("<I4s", len(json_bytes), b"JSON") + json_bytes
    out += struct.pack("<I4s", len(bin_bytes), b"BIN\x00") + bin_bytes
    Path(path).write_bytes(bytes(out))
    return {"path": str(path), "bytes": len(out), "triangles": len(mesh.tris), "vertices": count}
