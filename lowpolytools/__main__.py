"""Command line: python -I -m lowpolytools <command> ...

  build   NAME --out FILE.glb          write the character as a binary glTF
  preview NAME --out-dir DIR           front, 3/4, side and back renders plus a sheet
  stats   NAME                         triangle count, size, face colours
  palette IMAGE [-n 8]                 suggest flat colours from a reference image (quantised)
"""
from __future__ import annotations

import argparse
import importlib
import sys

from .glb import write_glb
from .preview import sheet

CHARACTERS = {"sushi_ben": "lowpolytools.characters.sushi_ben"}


def load(name: str):
    if name not in CHARACTERS:
        raise SystemExit(f"unknown character {name!r}; available: {', '.join(sorted(CHARACTERS))}")
    return importlib.import_module(CHARACTERS[name]).build()


def cmd_palette(args) -> None:
    from PIL import Image
    img = Image.open(args.image).convert("RGB")
    img.thumbnail((256, 256))
    quant = img.quantize(colors=args.n, method=Image.Quantize.MEDIANCUT)
    palette = quant.getpalette()[: args.n * 3]
    counts = sorted(quant.getcolors(), reverse=True)
    for count, idx in counts:
        r, g, b = palette[idx * 3: idx * 3 + 3]
        print(f"#{r:02x}{g:02x}{b:02x}  {count / sum(c for c, _ in counts):5.1%}")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="lowpolytools")
    sub = p.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("name"); b.add_argument("--out", required=True)
    v = sub.add_parser("preview"); v.add_argument("name"); v.add_argument("--out-dir", default="previews")
    s = sub.add_parser("stats"); s.add_argument("name")
    pal = sub.add_parser("palette"); pal.add_argument("image"); pal.add_argument("-n", type=int, default=8)
    args = p.parse_args(argv)

    if args.cmd == "palette":
        cmd_palette(args)
        return 0
    mesh = load(args.name)
    if args.cmd == "build":
        info = write_glb(mesh, args.out)
        print(f"wrote {info['path']} ({info['bytes']} bytes, {info['triangles']} triangles, {info['vertices']} vertices)")
    elif args.cmd == "preview":
        print(sheet(mesh, args.out_dir))
    elif args.cmd == "stats":
        lo, hi = mesh.bounds()
        print(f"{mesh.name}: {len(mesh)} triangles")
        print(f"bounds min={tuple(round(x, 3) for x in lo)} max={tuple(round(x, 3) for x in hi)}")
        for col, n in sorted(mesh.colours().items(), key=lambda kv: -kv[1]):
            hexv = "#" + "".join(f"{round(c * 255):02x}" for c in col)
            print(f"  {hexv} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
