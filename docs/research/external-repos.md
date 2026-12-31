# What we learned from other repos

Studied on 2026-12-31 for LowpolyTools. Both repositories were read as public code (shallow clones and page reads), not copied.

## gokayfem/image-to-lowpoly (MIT)

An agent skill that turns one photo of a subject into low-poly meshes under fixed triangle budgets (100, 200, 500, 1000). Mostly Python with Blender 5.2+ for assembly and rendering.

Ideas adopted into LowpolyTools:
- **One closed surface.** Limbs, tail and ears are welded into the body. Closed parts that interpenetrate waste triangles and show their joins. Our character builds limbs starting inside the torso and hair starting inside the head.
- **Count by construction.** Primitives report exact triangle counts; the tests check them. We do not pad.
- **Measure, then trust a number only when shape agrees.** Their rule: a better score with a worse shape is a regression. We apply it by eye through four preview views before we trust any change.
- **Faces and heads are their weakest part.** They fixed the head once and reused it. Our face is a single head ellipsoid with flat decals, built once and reused for expressions later.
- **Look at the proxy from all sides first.** Our previews render front, three-quarter, side and back before any colour work.

Ideas not adopted now:
- Photo-fitted camera and CMA-ES proxy fitting. It needs Blender and a mask, and the target here is anime-style and hand-designed, not photoreal silhouette matching.
- Decimation controls. We have no decimation step yet. Keep in mind for a later "optimise to budget" tool.
- Their python dependencies (scipy, scikit-image, opencv) are heavier than we need. We use numpy and Pillow only.

## run58669-maker/lowpoly-photo-collage (Unlicense scripts)

An agent skill for small low-poly objects and mascots, textured with tiny crops of real photos, rendered in three.js and captured with headless Chrome.

Ideas adopted:
- **Summarise the silhouette first.** Block the object out of a few primitives that already read correctly. Budgets per part (head about 80 to 290, limbs about 16, a whole character about 800 to 1200) match the project brief.
- **Parametric shaping instead of sculpting.** Deform primitives with a few numbers, tuned by screenshot.
- **Faces as flat shapes projected onto the surface.** They ray-cast points onto the mesh and lift them along the normal. We do the same with `decal`, computed from the ellipsoid normal.
- **Light almost flat, no outlines, no post effects.** Matches the project's flat shading rule.
- **Check every render for clipping and framing** with a margin test. We will add a bounds-margin check to the preview step later.
- **Check the seamless turnaround.** Later, for turntable previews.
- **Licence hygiene.** Record source and licence for any external asset. Not needed for procedural meshes.

Ideas rejected for LowpolyTools:
- **Photo crops as textures.** The project brief asks for flat, unsaturated colours and painted shadows. A photo texture would break that look, so we use `palette` to read colours from a reference and paint them flat.
- **Tiling rule.** Their rule that one photo crop covers a whole part fits photo textures, which we are not using.

## Next steps suggested by this research

1. Add a triangle-budget optimiser that decimates a character to a target, with the same triangle counting checks.
2. Add a bounds-margin check to `preview` (clipping), like their `gifcheck.py`.
3. Add a turntable GIF/PNG series for review, like their turntable mosaic.
4. Add a rig: skeleton with bones for head, hair, arms, legs and a jaw for talking, then the expression swap for eyes and mouth.
