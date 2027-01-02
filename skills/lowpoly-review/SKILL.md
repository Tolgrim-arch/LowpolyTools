---
name: lowpoly-review
description: Use before calling a low-poly character finished, ready or good, before showing it to the user, and whenever its model, textures or expressions have changed.
---

# Character review

A character that builds and passes the tests can still be bad. The first `sushi_ben` passed every test and looked nothing like its reference. This review exists because of that.

1. Run `lowpolytools review NAME --reference IMAGE`, or `--brief "the design in words"` when there is no picture. It takes under a minute, prints the measured checks and writes `review.json` and the sheets to `output/NAME/review/`. If there are several pictures of the character, repeat `--reference`, in the order that `REFERENCE_VIEWS` numbers them. Fix any `FAIL` first: each one says which part, clip and frame.
   `likeness` lists what differs from the picture, worst first, with both numbers; each says how much to change, and the percentage of each view tells whether a change helped. `measures.png` shows both heads at the same size, with the marks of eyes, mouth and chin, and in cyan where face, jaw, neck and tips of the locks were taken: the best place to see what the numbers miss. Check first that the marks of the reference are right. `views_measured` fails if a view or a picture was not measured, and says which command is missing. Change the model, never the marks: they say where things are in the picture. Use `--head` only if the yellow outline of `measure.png` is not that of the figure; at least one view must keep its outline, if need be from a cut-out picture with a transparent background. Passing is the minimum: limits leave room for pictures in perspective. Compare both heads in `measures.png` and go on while you see a difference. Small eyes have no gaze measured; the sheet says so.
2. **Open every sheet and look at it**: `compare_N.png`, `other_views.png`, `head.png` (four sides), `turns.png` (the head turned eight ways, with and without hair: most bad heads only show here), `profile.png` (the side view, also without arms, coat and hair), `expressions.png`, `speech.png`, `poses.png` (arms up, sitting, squatting and other extremes), `wires.png` (topology) and each `clips_N.png` (all clips, front and side). Zoom in on the face and on armpits, hips and knees.
   If something looks odd but is too small to judge, render it larger before deciding: `lowpolytools look NAME --view head_side --pose no@0.4 --zoom 2`; add `--face furious` for an expression, or `--reference IMAGE --overlay` to see its outline over the picture. Always look at the head turned about 30 degrees away from the side view: it shows eyes or a mouth that do not lie on the skin.
   Judge the side view as strictly as the front, even if no picture shows it: `body_profile` only catches columns, not an ugly line. Hair that covers ear or cheek is right when the character's reference has it so. `drawing_on_the_skin` fails any expression that crosses a fold: fix the head or the drawing, never the limit.
   Compare the face with the rest of the body: one finish everywhere. The face must be pixel art: `pixel_art_face` refuses any other, and dots of two sizes. Look at every expression enlarged: does each read on its own, and does it have the attitude of the reference?
3. For each visual point in `review.json`, name the largest difference from the reference first. Then set `verdict` to `pass` or `fail`, with a `note` that says what you compared.
4. Any `fail`: fix it and go back to step 1. A changed character invalidates the review.
5. Run `lowpolytools finish NAME`. It refuses while anything is pending or failed.

Judge as the person who asked for it, holding their image next to yours:

- Would they recognise the character from the silhouette alone?
- "Good for low-poly" or "good for a first version" is a fail.
- If you are listing excuses for a point, it is a fail.
- Never edit `review.py` or a limit to get through.

A pass means that you found no obvious difference left. It is not the user's approval. The compare and measures sheets contain the reference: do not commit them. When you deliver, show the comparison sheet, say which project rules are met and which are not, and list the differences that remain.
