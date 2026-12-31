"""Render a character playing clips and speaking, ready to drop into a video edit."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import speech, topology
from .expressions import EYES
from .motion import clips_for

SIZES = {"vertical": (1080, 1920), "square": (1080, 1080), "wide": (1920, 1080)}


def arguments(q) -> None:
    q.add_argument("name")
    q.add_argument("--clip", default="idle", help="clip, or several in order: wave,talk,idle")
    q.add_argument("--say", default="", help="text to speak (Spanish or English): moves the mouth")
    q.add_argument("--audio", type=Path, help="recording of that text: sets the timing and becomes the sound")
    q.add_argument("--eyes", help="eye expression, or a timeline: 0:neutral,1.5:happy")
    q.add_argument("--view", default="front", choices=["front", "three_quarter", "side", "back", "face", "face_three_quarter", "head"])
    q.add_argument("--size", default="vertical", help="vertical, square, wide, or WIDTHxHEIGHT")
    q.add_argument("--seconds", type=float, help="length; by default, the speech or the clips once")
    q.add_argument("--background", default="transparent", help="transparent, or a colour such as #dfe6ea")
    q.add_argument("--zoom", type=float, help="default: 0.85 on full-body views, so raised arms and jumps fit")
    q.add_argument("--out", type=Path, required=True, help=".mov or .webm keep transparency; .mp4 needs a background")
    q.add_argument("--part", help=argparse.SUPPRESS)


def eyes_track(spec: str | None, default: str, seconds: float) -> list:
    if not spec or ":" not in spec:
        return speech.blink_track(seconds, spec or default)
    steps = sorted((float(t), name.strip()) for t, name in (item.split(":") for item in spec.split(",")))
    out = []
    for i, (start, name) in enumerate(steps):
        end = steps[i + 1][0] if i + 1 < len(steps) else seconds
        out += [(round(start + t, 3), n) for t, n in speech.blink_track(end - start, name)]
    return out


def timeline(names: list[str], clips: dict) -> list[tuple[float, str]]:
    """Start time of each clip. The last one repeats until the end."""
    t, out = 0.0, []
    for name in names:
        out.append((t, name))
        t += clips[name].seconds
    return out


def run(character, a) -> int:
    clips, names = clips_for(character), [n.strip() for n in a.clip.split(",")]
    for name in names:
        if name not in clips:
            raise SystemExit(f"unknown clip {name!r}. Available: {', '.join(clips)}")
    suffix = a.out.suffix.lower()
    if suffix not in (".mov", ".webm", ".mp4"):
        raise SystemExit("--out must end in .mov, .webm or .mp4")
    if a.background == "transparent" and suffix == ".mp4":
        raise SystemExit("mp4 has no transparency: use .mov or .webm, or give a --background colour")
    if not shutil.which("ffmpeg"):
        raise SystemExit("ffmpeg is needed to write the video")
    size = SIZES.get(a.size) or tuple(int(v) for v in a.size.split("x"))
    mouth, length = ([(0.0, character.DRAWING.default[1])], 0.0)
    if a.say or a.audio:
        mouth, length = speech.mouth_track(a.say, a.audio)
    seconds = a.seconds or length or sum(clips[n].seconds for n in names)
    plan = {"seconds": seconds, "clips": timeline(names, clips), "mouth": mouth,
            "eyes": eyes_track(a.eyes, character.DRAWING.default[0], seconds)}
    for _, name in plan["eyes"]:
        if name not in EYES:
            raise SystemExit(f"unknown eyes {name!r}. Available: {', '.join(EYES)}")
    if a.part:
        i, n, folder = a.part.split(":", 2)
        _render(character, clips, plan, a, size, int(i), int(n), Path(folder))
        return 0

    from .blender import FPS
    with tempfile.TemporaryDirectory() as folder:
        # Each process renders every n-th frame.
        n = max(1, min((os.cpu_count() or 2) // 2, 8, math.ceil(seconds * FPS / 12)))
        given = sys.argv[1:] if a.name in sys.argv[1:] else None
        if given is None:   # called from Python, not from the command line
            _render(character, clips, plan, a, size, 0, 1, Path(folder))
        else:
            jobs = [subprocess.Popen([sys.executable, "-m", "lowpolytools", *given, "--part", f"{i}:{n}:{folder}"],
                                     stdout=subprocess.DEVNULL, env={**os.environ, "PYTHONPATH": os.pathsep.join(
                                         [str(Path(__file__).resolve().parents[1]), os.environ.get("PYTHONPATH", "")])})
                    for i in range(n)]
            if any([job.wait() for job in jobs]):
                raise SystemExit("a render process failed")
        a.out.parent.mkdir(parents=True, exist_ok=True)
        codec = {".mov": ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"],
                 ".webm": ["-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "24", "-b:v", "0"],
                 ".mp4": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16"]}[suffix]
        sound = ["-i", str(a.audio)] if a.audio else []
        voice = (["-c:a", {".webm": "libopus", ".mov": "pcm_s16le"}.get(suffix, "aac")] if a.audio else [])
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{folder}/%05d.png", *sound, *codec,
                        *voice, str(a.out)], check=True)
    a.out.with_suffix(".json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    print(f"{a.out}  {seconds:.1f} s, {size[0]}x{size[1]}; timing in {a.out.with_suffix('.json').name}")
    return 0


def _render(character, clips, plan, a, size, part: int, parts: int, folder: Path) -> None:
    from . import blender, secondary
    model, atlases = topology.model(character)
    rig = blender.load(character, model, atlases, folder / f"textures_{part}")
    colour = None
    if a.background != "transparent":
        h = a.background.lstrip("#")
        srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        colour = tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in srgb)
    motion = secondary.Timeline(character.SKELETON, clips, plan["clips"], plan["seconds"])
    for f in range(part, round(plan["seconds"] * blender.FPS), parts):
        t = f / blender.FPS
        blender.apply_timeline(rig, motion, t)
        blender.set_expression(character.NAME, character.DRAWING.default, speech.at(plan["eyes"], t),
                               speech.at(plan["mouth"], t))
        blender.render(a.view, character, folder / f"{f:05d}.png", size, colour,
                       zoom=a.zoom or (1.0 if a.view in blender.CLOSE_UPS else .85))
