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
3. Everything that should lag behind the body gets a spring bone: see the next section. For a coat, add `clear="back"` or `clear="front"` so that legs push the cloth instead of coming through it.

## Secondary motion

Hair, ears, tails, bust, glutes, clothes and accessories move by themselves when their bone has a spring. Never animate them by hand.

```python
SKELETON.chain("tail", "head", [root, middle, tip], "hair")                    # bends along its length
SKELETON.add("ear_r", "head", base, tip, "ear", mirror=True)
SKELETON.add("bust_r", "chest", inside, front, "bust", mirror=True)            # jiggle: the bone points outwards
SKELETON.add("bag", "hips", strap, bottom, SPRINGS["accessory"].but(damping=.4))
```

Presets in `rig.SPRINGS`: `hair`, `stiff_hair`, `cloth`, `tail`, `ear`, `bust`, `glutes`, `accessory`. Adjust one with `.but(...)`:

| Value | Raise it when | Lower it when |
|---|---|---|
| `stiffness` (swings per second) | the part drags or hits its limit | it looks glued to the body |
| `damping` (0 to 1) | it keeps bouncing | it stops dead |
| `elasticity` (share of the length) | soft flesh should stretch | keep 0 for hair, cloth and anything rigid |
| `gravity` (0 to 1) | it should hang when the body leans | it holds itself up, as ears and animal tails do |
| `limit` (degrees) | the swing is cut short | it goes through the body |

- A part made of one piece moves with `skin="ear_r"`. For a soft area on a larger surface, wrap its skin: `skin=Soft("hips>spine>chest", ("bust_r", "bust_l"))`.
- Light and small parts are stiff, long and heavy ones are slow. Keep soft parts subtle: they should be felt, not noticed.
- Run `lowpolytools springs NAME` to see how far each bone swings, in which clip, and whether it is stuck at its limit.
- The motion is baked into every clip of the GLB, and loops. In `lowpolytools animate` it is simulated across the whole video, so hair also reacts when one clip follows another.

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

For editors that render web pages, use `web/lowpoly-character.js` with the delivered GLB and `expressions.json`: `sequence()`, `setTime(t, {eyes, mouth})`, and `toon()` for two-tone light. It also swaps the front mouth for the one in profile. It accepts the same `.json`.

## Check

Run the `lowpoly-review` skill. It plays all clips and fails on feet or cloth through the floor, stretched parts, jumps, arms through each other or the head, legs through a coat, long hair through the back, spring bones that never move, are stuck at their limit or jump when a clip repeats, or a GLB that moves differently from the model. Then look at the `clips_N.png` sheets: a program does not notice an arm through a body or a wave that looks like a salute.
