# Friction log

What went wrong while making characters, and what changed in LowpolyTools so that it does not happen again. Newest first. Add a line whenever something costs a second attempt.

| Friction | Cause | Change in the tool |
|---|---|---|
| The crown of base_female and lia ended in a point, and dark slits showed between lia's locks there | The first ring of the skull was too wide for its height, and each lock had its own height at the crown | `OUTLINE` starts with two smaller rings; `kit.lock` has one more row, and all locks share one height near the crown |
| Every head looked squashed (reported by the user) | The skull ended in a flat lid, hidden under hair that was flat as well; nape and sides fell straight, and two heads were less deep than wide. Nothing measured the skull | `kit.Head` closes in a dome and has a rounder back; deeper heads, hair fitted over them; `skull` check and a line in the visual point of the head |
| The user rejected the hair: a smooth dome like a helmet, a fringe of small teeth, and side locks like boards | A cap did the work and the locks were a trim on its edge; nothing started at the crown | `kit.lock` and `Head.around`: big locks from the crown over the skull, with one shared texture. Section on hair in the skill |
| A dark slit between nape and neck from the side | The neck ended below the corner of the jaw | `body.py`: the neck goes up into the skull |
| The head held from the front and the side and fell apart at three quarters: a straight far side, a step under the far eye, a beak for a chin | Beside the narrow plane of the mouth the cheek fell straight back, and every sheet showed one three-quarter view at most, under hair | Cheeks are flat ground turned outwards like the eyes; `turns.png` shows eight angles with and without hair; `head_turned` check; `--view turn+35` |
| The mouth vanished in profile | One flat plane is edge-on from the side, and folding it would break the drawing | `MOUTH_SIDE`: half of the same drawing on each cheek, swapped by the material past 62 degrees |
| Profile was a wedge with a low, boxy nose | Jaw laid on a straight line from chin to ear; the nose could not go above the lower lashes | The jaw breaks before the ear; the ground of the eyes has a corner more, so the nose starts between them |
| The skirt of sushi_ben came through the back of the coat halfway through the bow, and the review passed it | `UNDER` listed only the sleeves as worn below the coat | More room at the seat of the coat; `SKIRT` added to `UNDER`; `seen_from_behind` no longer steps over cloth that lies on its lining, which gave false alarms |
| The background showed between skull and neck of sushi_ben, and of ember under the hair; the review passed it | The jaw of the new head rises behind and the necks still ended at the old height; locks that touched a collar counted as a join | `Head.neck` goes up into the skull; `nothing_floats` asks for a wall round the axis of the neck, without counting hair |
| A new head came with new hairstyles: the locks that frame the face went behind the ear and the characters stopped looking like themselves (rejected by the user) | A rule asked for ear and cheek to show from the side, and `face_profile` measured it, against the characters' own references | Rule and check removed; hair follows the character's reference, and pictures of heads decide only the head; locks laid on the new cheek with `FACE.over` |
| Faces drawn with smooth vector lines kept coming back, though the user had asked for pixel art many times | `FaceDrawing` still existed, the skill offered it first, and the review accepted it if the whole character was smooth | `FaceDrawing` and smooth atlases are gone. `PixelFace.anime` with the sprites of `sprites.py` is as easy to use, and `pixel_art_face` refuses a face that is not pixel art |
| With the stock eyes, sushi_ben lost the fierce look of her reference | One set of sprites for everyone | `PixelFace.anime(eyes=, brows=, mouths=, iris_sprite=)` replaces single sprites; advice in the skill and in the review |
| A bob made of separate spikes showed diamonds stuck on the cap, and the forehead came through between the locks of the fringe | Each lock had its own root | First `kit.locks`, replaced by `kit.lock` |
| The nape was bald in a bow, seen only from behind with the head down | The cap ended above the nape because the bob hid it at rest | lia's cap reaches the nape; the skill says to look at the back in `bow` |
| A fringe over the brows left angry, sad and smug almost alike | It was judged on the neutral face only | Shorter fringe; advice in the skill |
| A loose sweater looked like a belly from the side | The gap of the cloth was the same all round | Advice in the skill: put the looseness at the sides and back |
| The user rejected every head seen from the side: flattened, nose stuck on, strange chin, and mouth and eyes broken by the curves of the face | Rings with relief pushed in and out under the drawings, a nose as a loose wedge, and a check that demanded that relief | New `kit.Head` in place of `Face`, `jaw` and `nose`, which are gone: flat facets sized from the drawing, nose as a vertex of the skin. `drawing_on_the_skin` now fails any expression over a fold, and nothing asks for relief |
| Every female character started from zero: body, skeleton, weights and clothes traced again | The kit had loose pieces, not a body | `body.Body`: one surface with its skeleton and weights, re-proportioned with a few numbers. `base_female.py` is it alone and `lia.py` a character made from it |
| Skin and underwear came through trousers in a squat | The cloth's weights were worked out at its own place, a little off the skin's | `Body.garment` cuts cloth from the body and `rig.Worn` gives it the exact weights of the skin below; `mesh(under=...)` leaves out covered skin |
| An open mouth ran over the edge of a narrow jaw and no check said so | `drawing_on_the_skin` only looked at the default expression, and mouths had one size | `anime(mouth_size=)`; the same check now measures every mouth |
| Comparing proportions with a picture by eye, side by side, took many rounds | Two pictures never have exactly the same place and scale | `look --overlay` draws the model's outline over the reference |
| Seeing one expression from three quarters needed a whole review | `look` only showed the default face | `look --face furious`, or `--face angry,shout` |
| The lobe of the ear hung in the air beside a narrow jaw | The ear was vertical and the head narrows towards the chin | `kit.ear(lean=)`, and `small=` for heads with few pixels |
| The nose vanished on a head measured in pixels | `kit.nose` took depth for metres | It asks the face for its scale |
| Arms could not be hidden on a body made of one mesh | `--without arms` hid whole parts | It hides what the arm bones move |
| The review crashed when `trim` left a part empty | Parts without faces were kept | `topology.model` drops them |
| The corrected profile still had a wall for a face, a loose triangle for a nose, a box for a waist and thin thighs, and the new checks passed it | `face_profile` only asked whether hair hid the face, and `body_profile` accepted thighs less deep than wide | `Face(features=...)` and `nose(bridge=...)`; depths and posture taken from an anatomy sheet with a side view; the same two checks now ask for relief and deeper thighs |
| The mouth lost its middle when the lips came forward | `Face.plane` left out steep facets, as if they were under the jaw | Limit at .85 |
| Seen from the side, ember was a straight column with a helmet of hair and planks for wings (reported by the user) | Everything was traced from front pictures, and the review only measured the front | `profile.py`: `Skeleton.stand` bends the figure, `leg_depths` and `trunk_depths` give depth; `body_profile` check, `profile.png` sheet, a visual point of its own, and a skill section |
| Hair hid the face from the side, also on sushi_ben | Locks were placed in front of the face by eye | `Face.over` puts them on the skin |
| The T-pose arm covers the chest in every side view | Nothing could be left out of a render | `look --without arms,HAIR` |
| A coat followed the hollow of the waist and the shoes went through it when running | The posture moved every chain like the body | Chains with `clear` keep their distance from legs and seat |
| Kai's knees showed through the shorts in a squat, seen only in the sheet | A deeper leg inside the same shorts | Fixed in kai; no check yet for skin through clothes from the front, so the skill says to look |
| The README did not say what the tool could do, and nobody noticed (reported by the user) | Nothing tied it to the code | Rewritten in Spanish; a test fails when it misses the version, a command, a clip or a character, or has a broken link |
| `trace` left a crop of the private reference in the repository folder, one `git add` away from being public | It writes `trace.png` where it is run | `.gitignore` leaves out `trace`, `look` and `compare` images at the root |
| Eyes, brows and mouth with smooth vector edges over a pixel-art face: dirty and inconsistent (rejected by the user) | `FaceDrawing` only drew smooth shapes, and the review judged texture and expressions apart | `PixelFace`: every expression dot by dot on the face's own grid; `pixel_art_face` fails a character that mixes finishes or dot sizes |
| Mouth and eyes hung in the air beyond the cheek when the head turned, on all three characters | The planes were grids of their own over a faceted head: they either sank into it or, pushed out, floated up to 10% of the face away | `Face.plane` cuts the head's own facets, so both bend at the same places; `drawing_on_the_skin` measures sinking and floating |
| Eyes, brows and mouth were bitten by the skin, seen only in a large render | A grid follows the round shape, not the facets | The same |
| A check passed or failed by chance from one run to the next | Mirroring a skin that uses both legs turned `_r` into `_l` but left `_l`, so one weight overwrote the other in random order | `mirrored_skin` swaps both sides; test |
| A badge and a belt chain hung in the air, seen only from the side | Pieces placed by eye from the front | `nothing_floats` check |
| Wing rings and chain links looked like loose lines from behind | `kit.bar` had no back and faces that look away are hidden | `bar` is closed; `trim` removes the backs nobody sees |
| A lock of hair showed colours of another part; Kai's soles had the colour of the hoodie since the first version | Two atlas regions, or a region and the colour swatches, overlapped | `Atlas.region` refuses overlaps |
| Only half of a dark figure on a dark background counted as figure | The mask compared brightness with a fixed limit | `reference.mask` also uses tint and measures the noise of the border |
| Shorts opened or vanished when sitting | The hip turned at the height of the crotch, and each cuff was rigid | Note in the skill: put `hip` at the real joint, above the crotch, and blend the garment with `panels` |
| The feet of a long-legged character jumped when running | Clips had one speed for all proportions | `clips_for` slows walk and run when legs are over half the height |
| Two pictures of one character could not be compared in one review | One reference, fixed cameras, T-pose only | Repeat `--reference`; a module can define `VIEWS` (own cameras) and `POSES` |
| Saturated red hair failed `soft_colours` although the reference has it | One limit for every design | `VIVID` names those tones, and the review checks that they are in the picture |
| Each detail needed a full review to be seen | No quick render | `lowpolytools look` |
| Wings, tails, horns, bent locks, claws, buckles and long ears were written by hand | Not in the kit | `kit.wing`, `tube`, `ribbon`, `claw_foot`, `frame`, `bar`, `stud`, `elf_ear` |
| Pixel art came out blurred | Atlases were drawn large and smoothed | `Atlas(pixelated=True)`, nearest sampling, hard cut-outs in the GLB |
| Dotted light lines on ribbons of hair | The inside lay too close to the outside | `ribbon` sets the gap from its length |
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
