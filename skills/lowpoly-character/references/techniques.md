# How each part was solved

- **Head**: rings traced from the close-up, from a narrow chin to wide temples, with a flat front (superellipse 2.6). An ellipsoid always reads as a ball.
- **Eyes and mouth**: `Face.plane()` cuts the head's own front facets to the drawing's box and floats them a hair over the skin. A separate grid sinks into a faceted head in some places and hangs off it in others.
- **Changing expression**: every atlas cell has the same framing, so an expression is one UV offset. `finish` writes the offsets to `expressions.json`. Mouths use the VRM viseme names (`aa`, `ih`, `ou`, `ee`, `oh`), which lip-sync tools already know.
- **Hair**: each lock is a `slab`: a corner-by-corner outline with its own depth per corner, and a darker tone on the sides. Dark tips are separate slabs. The cap is a half loft over the skull; the dark forehead gap sits behind the light V.
- **Shirt over skirt**: two lofts that overlap, with the V neck, buttons and colour split painted by front projection. Faces that look back use a flat swatch, so the front drawing does not repeat behind.
- **Coat**: `kit.sheet`, an open sheet from one front edge round the back to the other. The material hides faces that look away, so the lining sits almost on the cloth and never comes through when it bends. Lapels are thin slabs with a slightly larger dark copy behind, which reads as a drawn line.
- **Sleeve**: eight facets. U runs along the arm and V around it, so straps wrap correctly and the underside gets its own shadow colour.
- **Inverted faces**: the painters use the face normal, so a ring wound the wrong way shows up as the shadow colour on lit areas. Reverse the ring.
- **Flat colours in glTF**: Blender exports emission as emissive. `export_glb` exports a plain base colour and then writes `KHR_materials_unlit`.
- **Pixel art**: `Atlas((512, 512), bg, pixelated=True)` draws texel by texel, without smoothing. Pick one scale, about 2 to 3 texels per pixel of the reference, and keep it on every part. `Region.below` paints a tone under a stepped edge (hair bands, worn hems, stocking tops), `patch` an uneven blob of light or shadow, `around` wraps a drawing round a limb.
- **Cut-outs**: torn hems and wing membranes go on a second atlas with a transparent background. The GLB gets hard edges, so nothing has to be sorted.
- **Locks as ribbons**: outer edge, ridge, inner edge. The ridge catches a second tone, and `rim` leaves the lining visible along the edge as a drawn line. Fewer triangles than a slab, and it bends on a chain of bones.
- **Wings and tails**: `Skeleton.chain(..., mirror=True)` with the `tail` spring, stiffer for wings. Keep their root clear of the back, or they cut through it when the body turns.
- **Trinkets**: flat bars and frames of a few triangles, on the bone of what they hang from. An earring goes on the ear's bone, or it stays behind when the ear moves.
