"""lowpolytools: build, review and deliver low-poly characters.

  list                                   characters in the package
  review NAME --reference IMAGE          render next to the reference and open a review (needs bpy)
  status NAME                            what still stops delivery
  finish NAME                            deliver GLB, .blend and expressions; refuses until the review passes
  palette IMAGE [-n 12]                  main flat colours of a reference, with their saturation
"""
from __future__ import annotations

import argparse
import colorsys
import importlib
import json
import pkgutil
import sys
from pathlib import Path

from . import characters
from .review import blockers, fingerprint


def names() -> list[str]:
    return [m.name for m in pkgutil.iter_modules(characters.__path__)]


def load(name: str):
    if name not in names():
        raise SystemExit(f"unknown character {name!r}. Available: {', '.join(names())}")
    return importlib.import_module(f"{characters.__name__}.{name}")


def palette(image: str, n: int) -> None:
    from PIL import Image
    im = Image.open(image).convert("RGB")
    im.thumbnail((400, 400))
    q = im.quantize(n)
    table = q.getpalette()
    for count, i in sorted(q.getcolors(), reverse=True):
        r, g, b = table[i * 3:i * 3 + 3]
        s = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)[1]
        print(f"({r}, {g}, {b})  {count / (q.width * q.height):5.1%}  saturation {s:.2f}")


def expression_table() -> dict:
    """How to change expression in a video tool: add the offset to the UVs of the plane (glTF: V grows down)."""
    from . import expressions as e
    return {"EYES": {n: [e.EYE_CELL[0] * (i % 2), e.EYE_CELL[1] * (i // 2)] for i, n in enumerate(e.EYES)},
            "MOUTH": {n: [e.MOUTH_CELL[0] * (i % 4), e.MOUTH_CELL[1] * (i // 4)] for i, n in enumerate(e.MOUTHS)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="lowpolytools", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for cmd in ("review", "status", "finish"):
        q = sub.add_parser(cmd)
        q.add_argument("name")
        q.add_argument("--dir", type=Path, default=Path("output"), help="working folder (default: output)")
        if cmd == "review":
            q.add_argument("--reference", type=Path)
    q = sub.add_parser("palette")
    q.add_argument("image")
    q.add_argument("-n", type=int, default=12)
    a = ap.parse_args(argv)

    if a.cmd == "list":
        print("\n".join(names()))
        return 0
    if a.cmd == "palette":
        palette(a.image, a.n)
        return 0

    character, folder = load(a.name), a.dir / a.name
    if a.cmd == "review":
        from .review import review
        if a.reference and not a.reference.is_file():
            raise SystemExit(f"no such file: {a.reference}")
        result = review(character, folder / "review", a.reference)
        for name, check in result["measured"].items():
            print(f"{'ok  ' if check['pass'] else 'FAIL'} {name}: {check['detail']}")
        print(f"\nLook at {', '.join(result['sheets'])} in {folder / 'review'}, then fill in review.json there.")
        return 0

    path = folder / "review" / "review.json"
    if not path.is_file():
        print(f"no review yet: run  lowpolytools review {a.name} --reference IMAGE")
        return 1
    parts, atlases = character.build()
    stops = blockers(json.loads(path.read_text(encoding="utf-8")), fingerprint(parts, atlases))
    if stops:
        print("not finished:\n  " + "\n  ".join(stops))
        return 1
    if a.cmd == "status":
        print("review passed: ready to finish")
        return 0

    from . import blender
    blender.load(a.name, parts, atlases, folder / "textures")
    blender.export_glb(folder / f"{a.name}.glb")
    blender.save_blend(folder / f"{a.name}.blend")
    (folder / "expressions.json").write_text(json.dumps(expression_table(), indent=2) + "\n", encoding="utf-8")
    print(f"delivered to {folder}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
