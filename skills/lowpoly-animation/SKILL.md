---
name: lowpoly-animation
description: Use when a low-poly character has to be rigged, moved, posed, made to speak or change expression, or rendered as a clip for a YouTube, Instagram or TikTok video.
---

# Rig, animate and speak

Every character built with `Skeleton.humanoid()` plays the same clips. Do not animate by hand what a clip already does: run `lowpolytools clips`.

## Rig a character

1. `SKELETON = Skeleton.humanoid(...)` with the joints of the right side, in the character's own units. Put elbows and knees on an edge loop. Set `head_radius` to the head with its hair: raised arms then open up to go round it.
2. Give each `Part` a `skin`:
   - rigid part: one bone, `"head"`. Shoes must be `foot_r`, because their soles keep every clip on the floor.
   - limb or garment that bends: the bones in order, `"upper_arm_r>lower_arm_r"`, `"hips>upper_leg_r"`.
   - skirt or coat: `rig.panels(...)`. If it reaches the knee, give it two bones per panel (`knee=`), so that it folds when the character sits.
3. Hair, tails and coats: `SKELETON.chain(...)` or `.add(..., sway=.5)`. They trail behind and hang by themselves. For a coat, add `clear="back"` or `clear="front"` so that legs push the cloth instead of coming through it.

## A new clip

Add it to `motion.py` if any character could use it, or to a `CLIPS` dictionary in the character's module. It is a function from phase 0..1 to a `Pose`, in degrees about the world axes of the T-pose; the signs are listed at the top of `motion.py`. Write the right side and use `mirror()`. It must end where it starts. Exaggerate: a gesture has to read on a phone.

## Video

```bash
lowpolytools animate NAME --clip wave,talk --say "¡Hola! Bienvenido." --audio voice.wav \
  --eyes 0:happy,0.9:neutral --size vertical --out shot.mov
```

- `.mov` and `.webm` are transparent, ready to lay over a background. `.mp4` needs `--background '#dfe6ea'`.
- `--say` moves the mouth. With `--audio`, the recording sets the timing: its text must be what it says. This follows loudness and spelling, not real phonemes, so check long sentences.
- `expressions.json` lists `moods` (joy, angry, sad, wink...): pairs of eyes and mouth that work together.
- Blinks are added alone. A `.json` with the timing is written next to the video.
- Try it first with `--size 270x480`.

For editors that render web pages, use `web/lowpoly-character.js` with the delivered GLB and `expressions.json`: `sequence()`, `setTime(t, {eyes, mouth})`, and `toon()` for two-tone light. It accepts the same `.json`.

## Check

Run the `lowpoly-review` skill. It plays all clips and fails on feet or cloth through the floor, stretched parts, jumps, arms through each other or the head, legs through a coat, long hair through the back, or a GLB that moves differently from the model. Then look at the `clips_N.png` sheets: a program does not notice an arm through a body or a wave that looks like a salute.
