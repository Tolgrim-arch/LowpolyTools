# Friction log

What went wrong while making characters, and what changed in LowpolyTools so that it does not happen again. Newest first. Add a line whenever something costs a second attempt.

| Friction | Cause | Change in the tool |
|---|---|---|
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
