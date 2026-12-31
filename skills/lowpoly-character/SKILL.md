---
name: lowpoly-character
description: Use when the user wants a low-poly anime-style 3D character (for YouTube, TikTok or Instagram videos) built from a reference or description, exported as glTF, previewed, and kept within a triangle budget.
---

# Low-poly character (LowpolyTools)

Build a reusable, flat-shaded low-poly character from primitives, export it as `.glb`, and check it by eye from several angles.
Run the tools from the repository root with `python3 -m lowpolytools` (no `-I` here: the package is in the current directory).

## Commands

| Command | Does |
|---|---|
| `python3 -m lowpolytools stats NAME` | triangle count, bounds, face colours |
| `python3 -m lowpolytools build NAME --out FILE.glb` | binary glTF with flat normals and COLOR_0 |
| `python3 -m lowpolytools preview NAME --out-dir DIR` | front, three-quarter, side, back PNGs and one sheet |
| `python3 -m lowpolytools palette IMAGE -n 8` | quantised colours from a reference, to pick flat colours |
| `python3 -m unittest discover -s tests -v` | budget, degenerate triangles, height, GLB structure |

Characters are registered in `lowpolytools/__main__.py` (`CHARACTERS`). Each one is a module with `build() -> Mesh`.

## Style rules (from the project brief)

- **Geometry**: few polygons, angular shapes, flat surfaces, clear silhouette. No subdivision, no heavy rounding.
- **Budget**: a whole character is about 800 to 1200 triangles. If it needs more to read, the silhouette idea is wrong: simplify the shapes instead of adding faces. (`sushi_ben` is at 1318; trimming is open work.)
- **Proportions**: stylised body, big head, simplified limbs, small hands (mitten with a thumb).
- **Hair**: blocks and triangular tufts with pointed tips. No individual strands.
- **Face**: anime style. Eyes, brows, mouth and blush are flat polygons lifted off the head surface (`decal`). Keep eyes and mouth as separate shapes so they can be swapped for expressions and talking.
- **Clothes**: simple geometric forms, minimal folds. Details are colour areas, not extra geometry.
- **Colour**: flat, desaturated, soft; optional pixelated feel. Pick colours with `palette` from the reference, then desaturate them by hand. Do not use photo textures.
- **Material**: flat shading, no PBR detail. The glTF material is metallic 0, roughness 1, vertex colours.

## Building a new character

1. Read the reference (or description). List the parts: head, hair parts, face features, torso, skirt, coat, arms, hands, legs, shoes, accessories.
2. Write `lowpolytools/characters/NAME.py` with `build()`. Use the primitives in `lowpolytools/mesh.py`:
   - `box`, `tube` (tapered prism, `sides=3` or `4` for spikes and blades), `lathe` (surface of revolution, `cut=(lo, hi)` degrees leaves an open front), `ellipsoid` (heads, hands), `flat_polygon` (convex flat shape), `decal` (face shapes on a head ellipsoid), `polygon_points` (ellipse outline for eyes).
   - Work in metres, Y up, front = +Z, feet on y = 0.
   - Give every part its own colour and a short name.
3. Register it in `CHARACTERS`, then run `stats`, `preview` and `build`. Look at the sheet. Fix proportions and silhouette first, then colours.
4. Add a test if the character has a specific budget or height.
5. Commit the code and the example output under `examples/NAME/` (GLB plus previews). Do not commit the user's reference photo if the repository is public.

## Rules that keep meshes clean

- **One outward normal per face.** Primitives orient themselves; pass `flip=True` only for inner surfaces such as a coat lining.
- **Weld, do not float.** Limbs must start inside the body. Hair starts inside the head shell.
- **Facial decals sit above the facets.** A decal lift of about 0.012 m clears a 10-segment ellipsoid. Lower it only if the head uses more segments.
- **Count by construction.** Triangle counts come from the mesh itself (`len(mesh)`), not from a guess. Never pad to reach a number.
- **Do not hide shape in materials or textures.** If something reads only in colour, it may still be wrong in silhouette: check the side and back views.

## Delivery

For each character give: the GLB path and size, the triangle count against the budget, the four preview views, the colours used, and what is weak (for example: hands are mittens, no rig, coat has no collar).
Rigging and animation are the next stage and are not part of this skill yet.
