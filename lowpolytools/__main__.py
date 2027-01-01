"""lowpolytools: build, review and deliver low-poly characters.

  list                                   characters in the package
  review NAME --reference IMAGE          render next to the reference and open a review (needs bpy)
  look NAME --view front,face            quick renders while modelling: any view, pose or clip moment, --wires, --reference, --overlay
  trim NAME                              drop faces that are never seen in any clip or test pose
  springs NAME                           hair, cloth and soft parts: settings and how far they swing
  status NAME                            what still stops delivery
  finish NAME                            deliver GLB, .blend and expressions; refuses until the review passes
  animate NAME --clip talk --say "Hola"  video of the character for editing (transparent with --out x.mov or x.webm)
  clips                                  animations every character can play
  palette IMAGE [-n 12]                  main flat colours of a reference, with their saturation
  trace IMAGE [--box L,T,R,B]            enlarged crop with a pixel grid, and where the figure is on each row
"""
from __future__ import annotations

import argparse
import colorsys
import importlib
import json
import pkgutil
import sys
from pathlib import Path

from . import characters, topology
from .review import blockers, fingerprint


def names() -> list[str]:
    return [m.name for m in pkgutil.iter_modules(characters.__path__)]


def load(name: str):
    if name not in names():
        raise SystemExit(f"unknown character {name!r}. Available: {', '.join(names())}")
    return importlib.import_module(f"{characters.__name__}.{name}")


def expression_table(character) -> dict:
    """How to change expression in a video tool: add the offset to the UVs of the plane (glTF: V grows down)."""
    from . import expressions as e
    eyes, mouth = character.DRAWING.default
    return {"default": {"EYES": eyes, "MOUTH": mouth},
            "moods": e.MOODS,
            "EYES": {n: e.offset("EYES", n, eyes) for n in e.EYES},
            "MOUTH": {n: e.offset("MOUTH", n, mouth) for n in e.MOUTHS}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lowpolytools", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for cmd in ("trim", "review", "springs", "status", "finish"):
        q = sub.add_parser(cmd)
        q.add_argument("name")
        q.add_argument("--dir", type=Path, default=Path("output"), help="working folder (default: output)")
        if cmd == "review":
            q.add_argument("--reference", type=Path, action="append", default=[], help="repeat it for several pictures")
            q.add_argument("--brief", default="", help="the design in words, when there is no reference image")
    q = sub.add_parser("look")
    q.add_argument("name")
    q.add_argument("--view", default="front,three_quarter,side,back", help="names separated by commas")
    q.add_argument("--pose", default="", help="a clip, clip@0.3 for a moment of it, a test pose, or one of the character's POSES")
    q.add_argument("--reference", type=Path, action="append", default=[], help="put the matching crop beside each view")
    q.add_argument("--without", default="", help="leave out arms, or parts by the start of their name: arms,HAIR")
    q.add_argument("--face", default="", help="a mood, or eyes and mouth: furious, or angry,shout")
    q.add_argument("--wires", action="store_true")
    q.add_argument("--overlay", action="store_true", help="draw the model's outline over the reference")
    q.add_argument("--zoom", type=float, default=1)
    q.add_argument("--height", type=int, default=900)
    q.add_argument("--out", type=Path, default=Path("look.png"))
    from . import animate
    animate.arguments(sub.add_parser("animate"))
    sub.add_parser("clips")
    q = sub.add_parser("palette")
    q.add_argument("image")
    q.add_argument("-n", type=int, default=12)
    q = sub.add_parser("trace")
    q.add_argument("image", type=Path)
    q.add_argument("--box", help="left,top,right,bottom in pixels")
    q.add_argument("--rows", type=int, default=24)
    q.add_argument("--out", type=Path, default=Path("trace.png"))
    a = ap.parse_args(argv)

    if a.cmd == "list":
        print("\n".join(names()))
        return 0
    if a.cmd == "palette":
        from .reference import palette
        for (r, g, b), share, saturation in palette(a.image, a.n):
            print(f"({r}, {g}, {b})  {share:5.1%}  saturation {saturation:.2f}")
        return 0
    if a.cmd == "trace":
        from .reference import trace
        box = tuple(int(v) for v in a.box.split(",")) if a.box else None
        for row in trace(a.image, box, a.out, a.rows):
            print(row["y"], " ".join(f"{x0}..{x1}" for x0, x1 in row["spans"]))
        print(f"grid: {a.out}")
        return 0
    if a.cmd == "clips":
        from .motion import CLIPS
        for name, clip in CLIPS.items():
            print(f"{name:8} {clip.seconds:4} s  {clip.note}")
        return 0
    if a.cmd == "animate":
        return animate.run(load(a.name), a)

    if a.cmd == "look":
        from .review import look
        print(look(load(a.name), a.view.split(","), a.pose, a.reference, a.wires, a.zoom, a.height, a.out, a.without, a.overlay, a.face))
        return 0

    character, folder = load(a.name), a.dir / a.name
    if a.cmd == "springs":
        from .motion import clips_for
        from .secondary import report
        character.SKELETON.find_soles(topology.model(character)[0])
        for r in report(character.SKELETON, clips_for(character)):
            s, tell = r["spring"], lambda k, form: f"{r[k][0]:{form}} {r[k][1]}"
            print(f"{r['bone']:18} stiffness {s.stiffness} damping {s.damping} elasticity {s.elasticity} gravity {s.gravity} "
                  f"limit {s.limit}\n{'':18} largest swing {tell('swing', '.0f')}, at its limit {tell('stopped', '.0%')}")
        return 0
    if a.cmd == "trim":
        from . import blender
        parts, atlases = character.build()
        rig = blender.load(character, parts, atlases, folder / "textures")
        views = ("front", "side", "back", "three_quarter")
        seen = lambda tag: [blender.pixels(v, character, folder / f"{tag}.png") for v in views]
        before = seen("trim")
        saved = topology.trim(character, parts, blender.sample_poses(rig, character))
        blender.load(character, *topology.model(character), folder / "textures")
        changed = max(sum(abs(p - q) > 40 for p, q in zip(x, y)) / len(x) for x, y in zip(before, seen("trim")))
        (folder / "trim.png").unlink()
        if changed > .0005:
            topology.untrim(character)
            print(f"trimming would leave holes ({changed:.2%} of the picture changes): nothing was removed")
            return 1
        print(f"{saved} of {sum(p.triangles() for p in parts)} triangles are never seen: left out from now on")
        return 0
    if a.cmd == "review":
        from .review import review
        for path in a.reference:
            if not path.is_file():
                raise SystemExit(f"no such file: {path}")
        result = review(character, folder / "review", a.reference, a.brief)
        for name, check in result["measured"].items():
            print(f"{'ok  ' if check['pass'] else 'FAIL'} {name}: {check['detail']}")
        print(f"\nLook at {', '.join(result['sheets'])} in {folder / 'review'}, then fill in review.json there.")
        return 0

    path = folder / "review" / "review.json"
    if not path.is_file():
        print(f"no review yet: run  lowpolytools review {a.name} --reference IMAGE")
        return 1
    parts, atlases = topology.model(character)
    stops = blockers(json.loads(path.read_text(encoding="utf-8")), fingerprint(character, parts, atlases))
    if stops:
        print("not finished:\n  " + "\n  ".join(stops))
        return 1
    if a.cmd == "status":
        print("review passed: ready to finish")
        return 0

    from . import blender
    from .motion import clips_for
    rig = blender.load(character, parts, atlases, folder / "textures")
    blender.bake_clips(rig, character.SKELETON, clips_for(character))
    blender.export_glb(folder / f"{a.name}.glb")
    blender.save_blend(folder / f"{a.name}.blend")
    (folder / "expressions.json").write_text(json.dumps(expression_table(character), indent=2) + "\n", encoding="utf-8")
    print(f"delivered to {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
