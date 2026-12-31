# LowpolyTools

Tools and agent skills for building functional low-poly 3D characters (anime style, few triangles, flat shading)
for videos on YouTube, TikTok and Instagram: reusable, to be rigged and animated later.

## Status

- `lowpolytools/`: triangle mesh with flat per-face colours, primitives (box, tube, lathe, ellipsoid, decal), a binary glTF writer, a software preview renderer, and a palette helper.
- `lowpolytools/characters/sushi_ben.py`: first blockout of the reference character (pink hair, light-blue shirt, open tan trench with pink lining, gold cuffs, black skirt, brown tights, heels, T-pose). 1318 triangles, above the 800 to 1200 target.
- `skills/lowpoly-character/SKILL.md`: how an agent builds and checks a character with these tools.
- `docs/research/external-repos.md`: what was learned from `image-to-lowpoly` and `lowpoly-photo-collage`, and what was adopted or rejected.
- Not yet: rig, skin weights, animation, expressions/mouth shapes, decimation to a budget.

## Quick start

```bash
pip install numpy pillow
python3 -m lowpolytools stats sushi_ben
python3 -m lowpolytools build sushi_ben --out sushi_ben.glb
python3 -m lowpolytools preview sushi_ben --out-dir previews
python3 -m unittest discover -s tests -v
```

Example output: `examples/sushi_ben/` (GLB and preview renders).

## Style

Flat shading, few polygons, angular silhouettes, flat unsaturated colours, anime face made of flat shapes lifted off the head. See `skills/lowpoly-character/SKILL.md`.
