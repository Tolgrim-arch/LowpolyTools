# Friction log

What went wrong while making characters, and what changed in LowpolyTools so that it does not happen again. Newest first. Add a line whenever something costs a second attempt.

| Friction | Cause | Change in the tool |
|---|---|---|
| Hands were cut off at the top of a jump in three-quarter video | The default framing was set from the front view | Wider default framing (`--zoom` .74) |
| Hair and coat lagged by a fixed delay: no bounce, no weight, and nothing for bust, ears or accessories | `sway` was one number that copied the lean of the body a moment before | `secondary.py`: spring bones with stiffness, damping, elasticity, gravity and limit; presets in `rig.SPRINGS`; `Soft` skins; `secondary_motion` check |
| Hair ignored the change from one clip to the next in a video | Each clip was posed on its own and blended | `Timeline` simulates the whole video |
| Soft parts snapped against their limit in the first try | Springs too slow for a run | `springs` command and a check on the time spent at the limit |
| Chins looked wide although the front close-up matched the reference | The jaw was a box seen from above, wide from three quarters, and nothing measured it | `kit.jaw`, `Face(chin=)`, `narrow_chin` and `jaw_matches` checks |
| The jaw was cut flat underneath in profile | Every head ring was centred over the neck | Rings under the cheeks move forward with the chin |
| Ears still looked primitive with only a rim and a hollow | One inner outline for the whole ear | `kit.ear` has lobe, folded rim, ridge, bowl and front flap |
| Narrowing the jaw uncovered a hole inside the hood | Kai had no neck and the hood was open | Neck part, closed hood, and a note in the skill |
| White patches of the shirt on the back of the coat with the arms down | The sleeve underneath turned out through the coat, and no sheet shows the back in motion | `UNDER` names clothes worn underneath; `no_clashes` fails if they are seen from behind |
| The ponytail went into the back in `nod` and `bow`, and its tip came out through the belly | Swaying hair ignored the torso, and no check looked at it | `_off_the_body` swings hair outwards; `no_clashes` tests long hair against torso and clothes |
| Legs came through a coat when running, seen only from the side | Panels cleared the leg but not the shoe, nor what the lower half would meet | Clearance includes soles and the whole panel; `no_clashes` tests legs against cloth |
| Long coat went through the floor when sitting, then stuck out like a board | One rigid bone per panel | Two bones per panel (`panels(knee=...)`) and `_clear_of_floor` |
| Lining patches on the outside of a coat | Two rings given in the wrong order | `no_folds` check |
| Wide cuffs crossed in the thinking pose | The clip crossed both arms, which needs thin sleeves | The other arm rests; the elbow opens until the hand is off the face; `no_clashes` check |
| About 8% of Kai's triangles were never seen, and each spike ended in four points | Nothing counted them | `trim`, `triangles_earn_their_place` check, spikes with one tip |
| The first `trim` opened holes in the face | A bent quad hid its own middle from the test | Fixed, and `trim` now compares pictures before and after |
| Ears were flat blocks and the back of the head one plain patch | No view showed them large | `kit.ear`, `kit.nose`, `kit.combed`; `head.png` sheet; review points for head and ears |
| Few moods, and no way to know if two looked the same | Six eyes and eight mouths | Eight eyes, twelve mouths, `MOODS`; `expressions_differ` check |
| Raised hand cut off by the frame in a video | `animate` framed the T-pose tightly | Full-body views leave room by default; `--zoom` overrides it |
| Speech skipped m, b and p | They were shorter than the minimum time a mouth shape is held | `speech.py` gives them a visible length; test |
| Fine lines on coats seen from behind | Lining on exactly the same points as the cloth | `kit.sheet` leaves a hair's breadth between them |
| Shorts tore when running | The hips bone points up and the leg down, so averaging them split the garment front to back | `Skeleton.chain_weights` follows the leg; test; the `stretch` check points at the part and frame |
| Coat hung crooked at rest, and legs came through it when walking | Cloth did not know where the legs were | Bones with `clear`, which count only what the pose adds |
| Lining showed through the coat when it moved | Two separate shells crossing each other | `kit.sheet` and materials that hide faces looking away |
| Waving hand went into a big head | Clips assumed one set of proportions | `head_radius` opens raised arms as far as needed |
| Sneakers sank into the floor | Soles guessed from the bones | `Skeleton.find_soles` reads them from the shoe; `feet_in_clips` check |
| Stray lines under closed eyes | Brows drawn past their cell, into the one above | Every expression is drawn apart and cropped to its cell |
| Face close-up showed only hair on another character | Camera framed for one height | Close-ups are measured in heads |
| Arms swung without moving | Rotation order rolled the arm on its own axis | `motion.py` applies Y, then X, then Z, and lists the signs |
| GLB clips looked shifted by a frame when compared | Blender's importer starts them at frame 1 | `play()` reads the start; `glb_plays_the_same` check |
| Proportions guessed by eye (rejected first `sushi_ben`) | No way to measure the picture | `trace` prints the outline by rows; `silhouette_match` check (a different character scores 37%, the traced one 73 to 75%) |
| Eyes, hair, hands and shoes had to be written again for each character | They lived in the character's file | `kit.py` and `FaceDrawing.anime()` |
