# How each part was solved

- **Head**: rings traced from the close-up, from a narrow chin to wide temples, with a flat front (superellipse 2.6). An ellipsoid always reads as a ball.
- **Eyes and mouth**: curved grids that follow `Face.depth()` and float 8 to 10 thousandths of a unit off the skin. More than that sticks out in profile.
- **Changing expression**: every atlas cell has the same framing, so an expression is one UV offset. `finish` writes the offsets to `expressions.json`. Mouths use the VRM viseme names (`aa`, `ih`, `ou`, `ee`, `oh`), which lip-sync tools already know.
- **Hair**: each lock is a `slab`: a corner-by-corner outline with its own depth per corner, and a darker tone on the sides. Dark tips are separate slabs. The cap is a half loft over the skull; the dark forehead gap sits behind the light V.
- **Shirt over skirt**: two lofts that overlap, with the V neck, buttons and colour split painted by front projection. Faces that look back use a flat swatch, so the front drawing does not repeat behind.
- **Coat**: `kit.sheet`, an open sheet from one front edge round the back to the other. The material hides faces that look away, so the lining sits almost on the cloth and never comes through when it bends. Lapels are thin slabs with a slightly larger dark copy behind, which reads as a drawn line.
- **Sleeve**: eight facets. U runs along the arm and V around it, so straps wrap correctly and the underside gets its own shadow colour.
- **Inverted faces**: the painters use the face normal, so a ring wound the wrong way shows up as the shadow colour on lit areas. Reverse the ring.
- **Flat colours in glTF**: Blender exports emission as emissive. `export_glb` exports a plain base colour and then writes `KHR_materials_unlit`.
