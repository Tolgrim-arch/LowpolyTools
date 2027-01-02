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
| Geometry | Few polygons, angular, clear silhouette. No subdivision or rounding. Points only where the outline turns or a joint bends, but never remove one that shows. |
| Pose | Always a T-pose: arms level, legs vertical, both sides mirrored. |
| Head | Its own profile: forehead, small nose, chin, nape. Narrow chin, jaw that rises to the ears. Ears with lobe, folded rim, inner ridge and hollow. Never a ball or a box. |
| Hair | Geometric blocks and triangular locks with sharp tips. No strands, no round helmet. |
| Face | **Always pixel art**, drawn dot by dot on 2D planes laid over the face. Never vector lines, never modelled. `EYES` and `MOUTH` are two separate planes, each with its own atlas of expressions. |
| Clothes | Simple shapes. Buttons, folds, straps, highlights and slits are painted. |
| Hands | Mitten with a thumb, or rounded. |
| Colour | Flat, soft, at most 0.65 saturation. Shadows are painted shapes with hard edges. |
| Material | Unlit. Never PBR, never per-face lighting: it muddies the flat colours. |

## Steps

1. **Measure before modelling.**
   - With a reference, start with its sheet: `lowpolytools measure IMAGE --name NAME --view front --box L,T,R,B`, once for each view that shows the face. `--view` may be a name of your own, such as `bust`, if you define its camera in `VIEWS`. It prints the size of the head next to the body, where eyes, mouth and chin are, where fringe and locks end, and the colours, saves them next to the character, and gives the row for `REFERENCE_VIEWS`. **Look at `measure.png`**: the figure, and its face close up with a grid. If the marks are off, pass `--at L,T,R,B`, a rough box of the face, and then correct what is left with `--eyes`, `--mouth` and `--chin`, in pixels of the picture; `none` if it hides them. Build to those numbers: the review measures the model in the same way and does not let it finish if it is far. If the picture shows an expression, name it with `--face`.
   - Then `lowpolytools trace IMAGE --box L,T,R,B` for the shapes. It saves an enlarged crop with a pixel grid and prints where the figure starts and ends on each row. Write down coordinates for every garment, every hair lock corner by corner, eyes, brows and mouth. `lowpolytools palette IMAGE` gives the colours. Note which views have perspective.
   - Without one: write the design in a paragraph (proportions, hair, clothes, colours, attitude) and fix the height of chin, shoulders, hips and knees first.
   - Never guess proportions from a thumbnail.
2. **Copy the closest example** into a new module in `lowpolytools/characters/`: `lia.py` (a woman or girl: start here, see below), `kai.py` (original, short, only kit pieces), `sushi_ben.py` (traced from a picture, long hair and coat) or `ember.py` (two pictures, pixel art, wings, tail, claws, trinkets). It must define `NAME`, `HEIGHT`, `TRIANGLE_LIMIT`, `REFERENCE_VIEWS`, `C` (palette), `DRAWING`, `SKELETON` and `build()`. Keep traced numbers in the picture's own pixels and convert them with one function.
   As soon as head and body stand, before hair and clothes, run `lowpolytools look NAME --view front --reference IMAGE`: it prints how alike each view is, and each proportion that is too far from the sheet with the change it needs, in dots of the face or metres. Below comes a table, piece by piece (head with hair and horns, each lock, face, jaw, brows, eyes, mouth, neck, body), with the picture beside the model: follow it while you build each piece. `skull` lines compare the head without hair: `measured` for a bald reference (pass `--bald` to `measure`, and give it a `side` view too if the picture has one), otherwise `estimated` with its sure limits: build the skull near the estimate, and outside the limits it cannot be right. Fix what is `OFF` first, then `near`; details do not save a figure with the wrong proportions.
3. **Build in a T-pose with `lowpolytools/kit.py`** before writing geometry of your own: `Head`, `ear`, `skull_cap`, `combed` (back of the head), `lock` (one big lock from the crown to its point: build hair from a few), `spike`, `tail`, `sheet` (coats, capes, skirts), `wrapped_sleeve`, `limb`, `mitten`, `pump`, `sneaker`, `tube` (horns, tails, loose strands), `ribbon` (bent locks with an outline), `wing`, `claw_foot`, `elf_ear`, `frame`, `bar` and `stud` (buckles, clips, spikes), `pair` (mirrors a part whose name ends in `_R`). For the rest: `loft` and `slab` in `geometry.py`. See `references/techniques.md`.
4. **Paint** (`painting.py`): draw on an atlas region and project it from the front. The face is **always pixel art**, for every character, even if the reference has smooth lines: a standing rule of the user, not a choice, so never ask. `PixelFace.anime(...)` gives every eye, brow and mouth dot by dot from a few numbers (`sprites.py`). To recreate a character, redraw as text the sprites that make its look (`eyes=`, `brows=`, `mouths=`, `iris_sprite=`), as `sushi_ben.py` does: with the stock eyes a fierce woman turns into a sweet girl. The review measures the gaze: slope of lid and brow, opening, white and weight of the line. There are no smooth textures either: atlases are small, one dot is one texel, and the dots on the skin and on the face are the same size. See `references/techniques.md`. Look at the face enlarged before going on: `lowpolytools look NAME --view head --face smug`.
5. **Skin and animate** with the `lowpoly-animation` skill.
   Then run `lowpolytools trim NAME`: it leaves out the faces that no clip or test pose ever shows, and refuses if the picture would change. Repeat it after changing the shape.
6. **Review with the `lowpoly-review` skill**, fix, and repeat. Expect several rounds.

## Start from the shared female body

`body.Body` gives neck to feet as one surface, with hands, skeleton, weights and soft bones already tested in every clip and test pose. Do not model another one: change its numbers.

```python
BODY = Body(height=1.55, head=1.28, legs=.92, waist=1.08, hips=.84, bust=.7)   # 1 is the proportion of base_female
SKELETON = BODY.skeleton()
shirt = [lambda x, y, s: 346 - y, lambda x, y, s: y - 183, lambda x, y, s: 222 - x]   # positive where there is cloth
parts = BODY.mesh(BODY.paint(atlas, C), feet=False, under=[shirt])                     # skin under the shirt is left out
parts.append(BODY.garment("SHIRT", shirt, .012, BODY.two_tone(light, dark), dark))     # cut from the body, 12 mm larger
```

- Everything is written in the pixels of one drawing, whatever the proportions: x from the middle, y down, s from back to front. Rows: base of the neck 186, bust 236, waist 286, hips 346, crotch 384, knee 548, ankle 695, sole 751. Along the arm, x: shoulder 59, elbow 144, wrist 231.
- `garment` bends exactly as the skin does. Its gap may be a function of the place, for a loose belly or a flared hem. `BODY.draw(region, other)` projects a drawing on the trunk. `hair` does the same with the head: a cap without bald patches, from which `kit.locks` hang, as in `lia.py`. Take it down to the nape and check `look NAME --view back --pose bow@0.5`. Keep the fringe above the brows, or moods look alike: check `--face angry` and `--face sad`.
- Put the looseness of a garment at the sides and back. In front of the waist it reads as a belly.
- Put shoes and gloves of the kit at `BODY.at(x, y, s)`, and turn off `feet` or `hands`.
- A sports top and shorts are painted on the skin, so the body is never bare. Keep them.
- Skirts, coats and anything that hangs free still come from `kit.sheet` and its own bones.

## Several pictures of one character

- Use each for what it shows best: the straight one for proportions, the painted close-up for colours, face and trinkets. Where they disagree, choose the finished one and say so.
- `REFERENCE_VIEWS` rows are `(view, crop, picture number, pose)`. Define `POSES` for the reference's pose and `VIEWS` for its camera (with sideways aim and roll), so that the review compares like with like. For a picture without perspective, give `front` a camera without it too: `VIEWS = {"front": (0, 0, None, .52, 1.16)}`.
- If the design has colours over the saturation limit, list them in `VIVID`. The review checks that they really are in the picture.

## Hair

Draw it as an artist blocks it: a few big locks (10 to 14), each from the crown to one sharp point, of clearly different widths.

- `kit.lock(part, FACE, root, tip, width, region, inside, lift, body, hang)` follows the skull, so you only choose angle, row of the point and width. `lia.py` is the example: a thin cap in the tone of the hair closes the gaps, then back, sides, locks that frame the face, and the fringe last, each with a little more `lift`.
- Overlap them at the widest row: any space between two locks shows as a slit of skin when the head turns. Vary lengths; equal teeth look like a comb.
- Fringe: three uneven locks in the middle, the longest between the eyes, and the brows still in sight, or angry and sad look the same.
- All locks share one small pixel-art `region`: a darker side, one strand, and highlights only on the fringe. Highlights on every lock turn into a headband.
- Never a smooth cap with a row of small points at its edge: that is a helmet. Look at `turn+50,turn-50,head_side,head_back`, and at `head_back` in `bow`.

## The head

**Rule: eyes and mouth are 2D drawings on flat parts of the face. No fold, dent or curve may cross them, in any expression or from any angle. The head is shaped round the drawing, never the other way round.** Do not model lips, eye sockets or a chin under the mouth.

`kit.Head` keeps that rule, so never build a head by hand. Define `DRAWING` first, then:

```python
FACE = kit.Head([(4, 40), (20, 68), (50, 91), (95, 97), (138, 93), (168, 70), (186, 42), (202, 7)],   # (row, half width), crown to chin
                h, unh, DRAWING, mid=100, nose=143, front=.215, back=.215, out=7, chin=15, unit=1 / 400)
head, planes = FACE.mesh(skin, under_jaw, crown), FACE.planes(home, .003)   # planes: EYES, MOUTH and MOUTH_SIDE
```

- It measures every expression and leaves one flat facet under each eye and one from nose to chin. If a drawing does not fit it says where: widen the outline there, move the nose, or give it a smaller sprite (`mouths=`) or dot (`texel`).
- The nose is a vertex of the skin, not a piece stuck on. Paint its shadow if the picture has one.
- From the side: brow straight down, out to the nose, straight back to a small chin, a short level jaw that breaks and rises to the ear, deep round skull. Put `nose` just under the eyes, about a third of the way from their centre to the chin. `out` and `chin` together should be about .4 of the distance from nose to chin: with more it is a beak, with less a wall.
- **The skull is a dome, never a lid.** The first row of `outline` must be narrow (about a fifth of the full width to each side) and the next ones open fast, like a circle; `Head` closes the top itself. `back` a bit larger than `front`: front to back a head is about .75 to .9 of its height. Hair goes over that dome: if the cap of hair is flat on top, the head looks squashed whatever lies below.
- **Judge it turned, not only from the front and the side.** Look at `--view turn+20,turn+35,turn+50,turn+70` and the same with `-`, with `--without HAIR`. The far cheek must run in one clean line to the chin. `turn` (26 degrees) is how far eyes and cheeks look outwards; more shows them better from the side and worse from three-quarter. Short faces with full cheeks hold best: keep half widths generous until just over the chin.
- Keep the last half width small: a wide, blunt chin makes any face crude, and hides in the front view. The review fails one wider than 64% of the face just above its tip; if the design wants it, set `WIDE_CHIN = True`.
- Always join neck and head, also when hair or a collar covers the spot: `FACE.neck(part, rings, paint)` takes the rings of the neck up into the skull (`body.Body` already does it). The jaw rises towards the ears, so a neck that ends at the height of the chin leaves a gap behind. Look with `--view head_side,head_back --without HAIR`.
- Seen from the side a flat mouth is edge-on, so `MOUTH_SIDE` carries half of the same drawing on each cheek. Past 62 degrees it replaces `MOUTH`, with the same expression: the `.blend`, every render and `web/lowpoly-character.js` do it alone. A plain GLB viewer shows only `MOUTH`; to copy the swap, set the alpha of the two materials.

## The side view

A reference usually shows only the front, and a figure drawn from the front alone is a straight column from the side. Nothing in the picture warns you, so give every figure a side of its own:

- **Depth.** `profile.leg_depths(rows, ankle, knee, crotch, calf)` turns traced widths into rows for `kit.limb`: straight shin, calf behind, round thigh. `profile.trunk_depths(rows, crotch, waist, neck, bust, glutes)` does it for the trunk. A tilted picture tells how full chest and seat are; use it to choose `bust` and `glutes`.
- **Trunk.** From the side it is never a rectangle: ribs, hollow waist and belly are three depths, and the belly stands farther forward than the waist.
- **Posture.** Call `SKELETON.stand()` after the last bone and return `SKELETON.bend(parts)` from `build()`. Bones and parts bend into a soft S: waist hollow, shoulders back, head and thighs forward. Only depth changes, so the front stays as traced. `curve={"waist": -.02}` changes one level, `amount` all of them. Set to 0 the levels where you already drew the bend.
- **Hair round the face follows the character's own reference.** Before modelling, note for each lock where it starts, what it covers (eye corner, cheek, ear) and where its tip ends; then compare the same points from the front, both three-quarter sides and the side. Pictures of a bare head, or of another character, decide the shape of the head and never the hairstyle. Never move a lock to uncover an ear or a cheek. Lay the inner edge of a lock that frames the face at `FACE.over(x, y, lift)`, so that it follows the cheek, and end it in points at different heights: one straight edge from temple to jaw looks like a helmet. Changing the head means fitting the locks to it again, not restyling them. A wide lock with a notch goes in two pieces, or the forehead comes through it.
- **Hair, ears, wings, tail.** Sweep them back as they go out: tips farther back than roots. A flat wing is a plank from the side.
- Loose clothes that hide the shape: `PROFILE_HIDDEN = {"back": "why"}` or `"legs"`. Never use it to get through.

Check with `lowpolytools look NAME --view side,head_side --without arms`. After giving legs more depth, look at squat and sit: the skin may come through shorts.

## What slips through

Look for these on purpose, on every character. They are easy to miss when the front view already looks right:

- The side and the back of the head: a flat patch of one colour, a missing nose, an ear that is a plain block (`kit.ear` has the whole ear; give it `deep` for a darker bowl).
- Expressions that are the same face with another mouth. Brows and lids must change too.
- Triangles nobody sees, rings on a straight stretch, a surface that doubles back.
- Clothes in layers: a sleeve underneath coming out through the coat when the arm drops. List those parts in `UNDER`; end them short, inside the outer garment.
- Shorts and trousers: put the `hip` joint where the thigh bone turns, clearly above the crotch, and skin the legs of the garment with `panels`. With the joint at the crotch, sitting opens them.
- Armpits with arms up, hips when sitting, cloth against the legs and the floor.

## Friction makes the tool better

The priority is LowpolyTools itself, not the character at hand. Each time something costs you a second attempt, looks wrong, or has to be written by hand for one character:

1. Fix it where every character benefits: a kit piece, a clip, a check in the review. Put it in the character's module only if nobody else could use it.
2. If a program can detect it, add the check, so nobody has to notice it by eye again.
3. Add one line to `docs/friction.md`: what happened, why, and what changed.
