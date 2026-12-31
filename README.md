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

These read the default branch, so they work once this version is merged. The Claude manifest has been validated with its CLI. The Gemini and Codex ones follow their documentation and have not been installed yet.

## Use

```bash
lowpolytools palette reference.jpg
lowpolytools review sushi_ben --reference reference.jpg   # renders next to the reference, opens a review
lowpolytools status sushi_ben                             # what still stops delivery
lowpolytools finish sushi_ben                             # GLB, .blend and expressions.json, only if the review passed
```

## Contents

- `skills/lowpoly-character`: how to build a character. `skills/lowpoly-review`: how to judge it.
- `lowpolytools/`: geometry, painting, expressions, Blender export and the review gate.
- `lowpolytools/characters/sushi_ben.py`: first character. Result in `examples/sushi_ben/`.
- `docs/research/external-repos.md`: what was learned from other projects.

Not done yet: skeleton, skin weights and animations. Every part already names its bone.
