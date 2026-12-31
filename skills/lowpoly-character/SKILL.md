---
name: lowpoly-character
description: Use when asked to create, recreate or change a low-poly or anime-style 3D character, mascot or avatar for videos, from a reference image or a description.
---

# Low-poly anime character

The result should look like an anime illustration turned into a low-poly figure. Personality comes from silhouette, colour and painted texture, not from geometry.

Setup, from the repository or plugin root: `pip install -e ".[blender]"`. `bpy` only has wheels for certain Python versions; if pip finds none, use the Python version that the current Blender release ships.

## Style contract

| Part | Rule |
|---|---|
| Geometry | Few polygons, angular, clear silhouette. No subdivision or rounding. |
| Hair | Geometric blocks and triangular locks with sharp tips. No strands, no round helmet. |
| Face | Drawn, not modelled. `EYES` and `MOUTH` are two separate planes, each with its own atlas of expressions. |
| Clothes | Simple shapes. Buttons, folds, straps, highlights and slits are painted. |
| Hands | Mitten with a thumb, or rounded. |
| Colour | Flat, soft, at most 0.65 saturation. Shadows are painted shapes with hard edges. |
| Material | Unlit. Never PBR, never per-face lighting: it muddies the flat colours. |

## Steps

1. **Measure the reference before modelling.** Enlarge each view with a pixel grid over it and write down coordinates: outline of every garment, every hair lock corner by corner, eyes, brows, mouth. Sample the colours (`lowpolytools palette IMAGE`). Decide which views are perspective. Guessing proportions from a thumbnail is what produced the rejected first version of `sushi_ben`.
2. **Copy the structure of `lowpolytools/characters/sushi_ben.py`** into a new module in that folder. It must define `NAME`, `HEIGHT`, `TRIANGLE_LIMIT`, `REFERENCE_VIEWS`, `C` (palette) and `build()`. Keep the traced coordinates in the reference's own pixels and convert them with one function, so each number can be checked against the image.
3. **Build with the right block** (`lowpolytools/geometry.py`): `loft` with `ring_z` for bodies and garments, `ring_x` for arms, `ring_along` for feet and tails, `slab` for hair locks and lapels. Read `references/techniques.md` for how each part was solved.
4. **Paint** (`lowpolytools/painting.py`): draw on an atlas region in reference coordinates and project it from the front. Draw expressions in `lowpolytools/expressions.py`.
5. **Name the bone of every part**, `_l` and `_r` in pairs, and leave edge loops at elbows and knees, so that the character can be rigged.
6. **Review with the `lowpoly-review` skill**, fix, and repeat. Expect several rounds.

Rig and animation are not implemented yet. Say so when delivering.
