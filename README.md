# LowpolyTools

CLI and agent plugin (Claude Code, Gemini CLI, Codex) for building low-poly anime characters that can be reused in YouTube, Instagram and TikTok videos. The style is an anime illustration turned into a low-poly figure: flat painted textures, unlit materials, and drawn eyes and mouth on separate planes.

## Install

```bash
pip install -e ".[blender]"      # the CLI; bpy needs the Python version of the current Blender release
```

| Agent | Command |
|---|---|
| Claude Code | `/plugin install lowpolytools --marketplace Tolgrim-arch/LowpolyTools` |
| Gemini CLI | `gemini extensions install https://github.com/Tolgrim-arch/LowpolyTools` |
| Codex | open the repository: it reads `AGENTS.md` and `.agents/plugins/marketplace.json` |

These read the default branch, so they work once this version is merged. Installing from a local folder has been tested in the three of them; installing from the GitHub address has not, because it needs the merge.

## Use

```bash
lowpolytools palette reference.jpg                         # flat colours and their saturation
lowpolytools trace reference.jpg --box 0,0,400,600        # enlarged crop with a pixel grid, and the outline by rows
lowpolytools review sushi_ben --reference reference.jpg   # renders next to the reference, opens a review
lowpolytools look ember --pose wave@0.4 --zoom 3         # one quick render: any view, clip, moment or test pose
lowpolytools status sushi_ben                             # what still stops delivery
lowpolytools finish sushi_ben                             # GLB, .blend and expressions.json, only if the review passed
lowpolytools trim kai                                     # leave out faces that are never seen
lowpolytools springs sushi_ben                            # how hair, cloth and soft parts swing
lowpolytools clips                                        # idle, walk, run, wave, talk, point, cheer, think, no, nod, bow, sit
lowpolytools animate kai --clip wave,talk --say "¡Hola!" --out kai.mov   # transparent video, speaking
```

## Contents

- `skills/lowpoly-character`: how to build a character. `skills/lowpoly-animation`: rig, clips, speech and video. `skills/lowpoly-review`: how to judge it.
- `lowpolytools/`: body, hair and clothing pieces (`kit`), painting, expressions, skeleton and weights (`rig`), clips (`motion`), speech, video (`animate`), Blender export and the review gate.
- `lowpolytools/characters/`: `sushi_ben`, traced from a picture; `kai`, designed from words; and `ember`, pixel-art textures, wings and tail, traced from two pictures of a model by PolinaDev (character of Bibcher; the design belongs to its authors). Results in `examples/`.
- `web/lowpoly-character.js`: plays a delivered character in three.js, frame by frame, with optional toon light.
- `docs/friction.md`: problems met while making characters, and what changed in the tool.
- `docs/research/external-repos.md`: what was learned from other projects.
