"""Render the castle film from one master scene.

Modes:
  --plan N ...       pure-Python shard plan
  --stills "s07:2.0"  stills at shot-local seconds
  --storyboard        middle frame of each shot
  --num-shards/--shard-index  render a contiguous global frame range
  --bake-all          render every frame in one process
  --save-blend FILE   write the master .blend during the run
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import config


def shard_range(index: int, num: int, total: int) -> tuple[int, int]:
    index = max(0, min(num - 1, index))
    return int(round(index * total / num)), int(round((index + 1) * total / num))


def build_plan(num_shards: int, preset: str, plan_out=None, matrix_out=None):
    rp = config.render_plan(preset)
    total = rp["frame_count"]
    include = []
    for i in range(num_shards):
        a, b = shard_range(i, num_shards, total)
        include.append({"name": f"shard-{i:02d}", "index": i, "start": a, "end": b,
                        "frames": b - a, "start_frame": a + 1, "end_frame": b})
    plan = {"preset": preset, "width": rp["width"], "height": rp["height"],
            "samples": rp["samples"], "fps": rp["fps"], "frame_count": total,
            "duration_seconds": rp["duration_seconds"], "num_shards": num_shards,
            "shots": rp["shots"], "shards": include}
    if plan_out:
        config.save_json(plan_out, plan)
    if matrix_out:
        config.save_json(matrix_out, {"include": include})
    return plan


def _build(preset: str, save_blend=None):
    import bpy
    import voxel as V
    import world2 as world
    import people2 as people
    import shots2 as shots
    import config as cfg

    rp = cfg.render_plan(preset)
    sc = V.reset_scene()
    V.setup_render(sc, rp["width"], rp["height"], rp["samples"])
    sc.frame_start = 1
    sc.frame_end = cfg.TOTAL_FRAMES
    sc.frame_set(1)
    w = world.build_world()
    cast = people.build_cast()
    cams = shots.build_cameras(sc)
    shots.animate_environment(w)
    manifest = people.write_manifest(cast)
    sc["soldier_count"] = manifest["soldier_count"]
    print(f"[cast] soldiers={manifest['soldier_count']} humans={len(cast['humans'])} animals={len(cast['animals'])}", flush=True)
    V.procedural_grade(sc)
    sc["castle_cast_count"] = len(cast)
    sc["castle_cameras"] = len(cams)
    if save_blend:
        Path(save_blend).parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(save_blend).resolve()))
        print(f"[build] saved {save_blend} ({Path(save_blend).stat().st_size} bytes)")
    return sc, cams, w, cast


def _render_at(sc, cams, gf: int, path: Path):
    import bpy
    sc.frame_set(gf + 1)
    import shots2 as shots
    sc.camera = shots.camera_for_frame(cams)
    print(f"[state] requested_gf={gf} scene_frame={sc.frame_current} camera={sc.camera.name}", flush=True)
    sc.render.filepath = str(path.resolve())
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t0


def _stills_time(spec: str):
    out = {}
    for item in spec.split(","):
        item = item.strip()
        if not item:
            continue
        sid, sec = item.split(":")
        out.setdefault(sid, []).append(float(sec))
    return out


def run_stills(sc, cams, spec, out):
    import config as cfg
    out_dir = Path(out); out_dir.mkdir(parents=True, exist_ok=True)
    by = _stills_time(spec)
    n = 0
    for sid, secs in by.items():
        sh = cfg.SHOT_BY_ID[sid]
        for sec in secs:
            gf = sh["start_frame"] + max(0, min(sh["frames"] - 1, int(round(sec * cfg.FPS))))
            p = out_dir / f"still_{sid}_{sec:05.2f}.png"
            dt = _render_at(sc, cams, gf, p)
            n += 1
            print(f"[still] {sid} +{sec:.2f}s f={gf} -> {p.name} {dt:.1f}s", flush=True)
    print(f"[stills] {n} frames")


def run_storyboard(sc, cams, out, frac=.5):
    import config as cfg
    out_dir = Path(out); out_dir.mkdir(parents=True, exist_ok=True)
    for s in cfg.SHOTS:
        lf = max(0, min(s["frames"] - 1, int(round(s["frames"] * frac))))
        gf = s["start_frame"] + lf
        p = out_dir / f"sb_{s['index']:02d}_{s['id']}_{s['slug']}.png"
        dt = _render_at(sc, cams, gf, p)
        print(f"[storyboard] {s['id']} +{lf / cfg.FPS:.2f}s {dt:.1f}s", flush=True)


def run_range(sc, cams, a, b, out, resume=False, time_budget=None, save_blend=None):
    out_dir = Path(out); out_dir.mkdir(parents=True, exist_ok=True)
    t_all = time.time(); done = 0; skip = 0
    for gf in range(a, b):
        p = out_dir / f"f_{gf:05d}.png"
        if resume and p.exists() and p.stat().st_size > 2000:
            skip += 1
            continue
        dt = _render_at(sc, cams, gf, p)
        done += 1
        if done % 5 == 0 or gf == b - 1:
            el = time.time() - t_all
            print(f"[render] f={gf} ({done}/{b - a}) {dt:.2f}s avg {el / max(done,1):.2f}s "
                  f"elapsed {el:.0f}s", flush=True)
        if time_budget and time.time() - t_all > time_budget:
            print("[render] time budget reached", flush=True)
            break
    print(f"[render] DONE rendered={done} skipped={skip} range={a}-{b - 1} "
          f"in {time.time() - t_all:.1f}s")
    return done, skip


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="preview", choices=["preview", "standard", "final", "4k"])
    ap.add_argument("--out", default="output/frames")
    ap.add_argument("--plan", type=int, default=0)
    ap.add_argument("--plan-out", default=None)
    ap.add_argument("--matrix-out", default=None)
    ap.add_argument("--stills", default=None)
    ap.add_argument("--storyboard", action="store_true")
    ap.add_argument("--storyboard-frac", type=float, default=.5)
    ap.add_argument("--num-shards", type=int, default=1)
    ap.add_argument("--shard-index", type=int, default=0)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--bake-all", action="store_true")
    ap.add_argument("--time-budget", type=float, default=None)
    ap.add_argument("--save-blend", default=None)
    args = ap.parse_args(argv)

    if args.plan:
        p = build_plan(args.plan, args.preset, args.plan_out, args.matrix_out)
        print(f"[plan] {p['num_shards']} shards, {p['frame_count']} frames, "
              f"{p['width']}x{p['height']} @ {p['fps']} fps")
        return 0

    sc, cams, w, cast = _build(args.preset, args.save_blend)
    if args.stills:
        run_stills(sc, cams, args.stills, args.out)
    elif args.storyboard:
        run_storyboard(sc, cams, args.out, args.storyboard_frac)
    elif args.bake_all:
        run_range(sc, cams, 0, config.TOTAL_FRAMES, args.out, args.resume,
                  args.time_budget)
    else:
        a, b = shard_range(args.shard_index, args.num_shards, config.TOTAL_FRAMES)
        run_range(sc, cams, a, b, args.out, args.resume, args.time_budget)
        config.save_json(Path(args.out) / f"manifest_shard_{args.shard_index:02d}.json",
                         {"shard": args.shard_index, "start": a, "end": b})
    return 0


if __name__ == "__main__":
    argv = sys.argv
    argv = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    sys.exit(main(argv))
