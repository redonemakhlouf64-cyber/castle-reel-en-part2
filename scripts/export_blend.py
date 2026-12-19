#!/usr/bin/env python3
"""Build the master 3D scene once and save it as a .blend for inspection/reuse."""
from __future__ import annotations
import argparse, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="output/castle_reel_en.blend")
    args = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    out = Path(args.out).resolve(); out.parent.mkdir(parents=True, exist_ok=True)
    sc, cams, w, cast = render._build("standard", save_blend=str(out))
    print(f"[blend] objects={len(sc.objects)} cameras={len(cams)} cast={len(cast)} "
          f"frames={sc.frame_start}-{sc.frame_end} size={out.stat().st_size}")


if __name__ == "__main__":
    main()
