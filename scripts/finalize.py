"""Assemble the rendered PNG frames + original audio mix + burned-in ASS captions
into the final MP4, then run QC checks and build contact sheets.

Usage:
    python scripts/finalize.py --preset final --frames output/frames \
        --audio audio/mix_final.wav --ass captions/en.ass \
        --out output/castle_reel_en_final.mp4 \
        [--report output/finalize_report.json] [--sheets output/sheets]

Pipeline
--------
1. Verify every frame f_00000.png .. f_02699.png exists and is non-trivial.
2. Two-pass EBU R128 loudness normalization of the audio mix (-14 LUFS, -1.5 dBTP).
3. H.264 High / yuv420p / 30 fps CFR encode, AAC 192k 48 kHz stereo, faststart,
   English captions burned in with libass.
4. QC: ffprobe stream checks (resolution, fps, frame count, duration, codecs),
   full decode pass, frozen/black frame check report, SHA-256, contact sheets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import config  # noqa: E402


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def run(cmd, cwd=None, capture=False):
    p = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE if capture else None,
                       stderr=subprocess.PIPE if capture else None, text=True)
    if p.returncode != 0:
        if capture:
            print(p.stdout[-3000:] if p.stdout else "")
            print(p.stderr[-3000:] if p.stderr else "", file=sys.stderr)
        raise RuntimeError(f"command failed ({p.returncode}): {' '.join(map(str, cmd))}")
    return p


def escape_filter_path(p: str) -> str:
    """Escape a path for use as a filter option value inside -filter_complex."""
    return p.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def probe(path: Path) -> dict:
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-print_format", "json", "-show_format",
        "-show_streams", "-count_frames", str(path),
    ])
    return json.loads(out)


def measure_loudnorm(audio: Path) -> dict | None:
    """First loudnorm pass: measure integrated loudness etc."""
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio),
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        print("[finalize] loudnorm measure failed, will use single-pass:", p.stderr[-400:])
        return None
    txt = p.stderr
    i = txt.rfind("{")
    j = txt.rfind("}")
    if i < 0 or j < 0:
        return None
    try:
        d = json.loads(txt[i:j + 1])
        for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
            float(d[k])
        return d
    except Exception as e:
        print("[finalize] could not parse loudnorm json:", e)
        return None


def loudnorm_second_pass(meas: dict | None) -> str:
    if not meas:
        return "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"
    return (
        "loudnorm=I=-14:TP=-1.5:LRA=11:"
        f"measured_I={meas['input_i']}:measured_TP={meas['input_tp']}:"
        f"measured_LRA={meas['input_lra']}:measured_thresh={meas['input_thresh']}:"
        f"offset={meas['target_offset']}:linear=true:print_format=summary,aresample=48000"
    )


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="final", choices=["preview", "standard", "final", "4k"])
    ap.add_argument("--frames", default="output/frames")
    ap.add_argument("--audio", default="audio/mix.m4a")
    ap.add_argument("--ass", default="captions/en.ass")
    ap.add_argument("--out", default=None)
    ap.add_argument("--report", default=None)
    ap.add_argument("--sheets", default=None)
    ap.add_argument("--crf", type=int, default=17)
    ap.add_argument("--no-sheets", action="store_true")
    args = ap.parse_args()

    rp = config.render_plan(args.preset)
    W, H, FPS = rp["width"], rp["height"], rp["fps"]
    N = rp["frame_count"]
    DUR = rp["duration_seconds"]
    frames_dir = Path(args.frames).resolve()
    audio = Path(args.audio).resolve()
    ass = Path(args.ass).resolve()
    out = Path(args.out).resolve() if args.out else (config.ROOT / "output" / f"castle_reel_en_{args.preset}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    report_path = Path(args.report).resolve() if args.report else out.with_suffix(".report.json")
    sheets_dir = Path(args.sheets).resolve() if args.sheets else out.parent / "sheets"
    t_all = time.time()

    # ---------------- 1. verify inputs ----------------
    print(f"[finalize] preset={args.preset} {W}x{H} @ {FPS} fps, {N} frames, {DUR}s")
    missing, tiny = [], []
    sizes = []
    for i in range(N):
        f = frames_dir / f"f_{i:05d}.png"
        if not f.exists():
            missing.append(f.name)
            continue
        sz = f.stat().st_size
        sizes.append(sz)
        if sz < 1500:
            tiny.append((f.name, sz))
    if missing:
        raise SystemExit(f"[finalize] MISSING {len(missing)} frames, e.g. {missing[:8]}")
    if tiny:
        raise SystemExit(f"[finalize] {len(tiny)} frames are suspiciously small: {tiny[:6]}")
    for p in (audio, ass):
        if not p.exists():
            raise SystemExit(f"[finalize] missing input {p}")
    print(f"[finalize] frames OK: {N} files, min {min(sizes) / 1024:.1f} KB, "
          f"avg {sum(sizes) / len(sizes) / 1024:.1f} KB, max {max(sizes) / 1024:.1f} KB")

    # ---------------- 2. loudness measure ----------------
    meas = measure_loudnorm(audio)
    if meas:
        print(f"[finalize] loudnorm first pass: I={meas['input_i']} LUFS, TP={meas['input_tp']} dBTP, "
              f"LRA={meas['input_lra']}")
    af = loudnorm_second_pass(meas)

    # ---------------- 3. encode ----------------
    ass_rel = os.path.relpath(ass, config.ROOT)
    fonts_dir = str(config.ROOT / "assets")
    ass_opt = escape_filter_path(ass_rel)
    if Path(fonts_dir).is_dir():
        vf = f"[0:v]ass={ass_opt}:fontsdir={escape_filter_path(fonts_dir)}[v]"
    else:
        vf = f"[0:v]ass={ass_opt}[v]"
    fc = f"{vf};[1:a]{af}[a]"
    tmp_out = out.with_suffix(".encoding.mp4")
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-stats",
        "-framerate", str(FPS), "-start_number", "0", "-i", str(frames_dir / "f_%05d.png"),
        "-i", str(audio),
        "-filter_complex", fc,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf),
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.2",
        "-r", str(FPS), "-g", str(FPS * 2), "-bf", "2",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-t", f"{DUR:.3f}", "-frames:v", str(N),
        "-movflags", "+faststart", "-metadata", "title=The Winter Fortress - Castle Reel Part 2 (English Cinematic Reel)",
        "-metadata", "comment=Castle Reel Part 2: The Great Rebuilding and the Arrival of the 150 Soldiers; original procedural voxel-cinema 3D Blender scene; 150 verified soldier instances; original score, sound design and English narration.",
        str(tmp_out),
    ]
    t0 = time.time()
    run(cmd, cwd=str(config.ROOT))
    print(f"[finalize] encoded in {time.time() - t0:.1f}s -> {tmp_out.name}")
    tmp_out.replace(out)
    out_size = out.stat().st_size
    print(f"[finalize] output {out} ({out_size / 1e6:.2f} MB)")

    # ---------------- 4. QC ----------------
    pr = probe(out)
    v = next(s for s in pr["streams"] if s["codec_type"] == "video")
    a = next(s for s in pr["streams"] if s["codec_type"] == "audio")
    fmt = pr["format"]
    checks = {
        "video_codec_h264": v["codec_name"] == "h264",
        "pix_fmt_yuv420p": v["pix_fmt"] == "yuv420p",
        "width_ok": int(v["width"]) == W,
        "height_ok": int(v["height"]) == H,
        "fps_30": v["avg_frame_rate"] in ("30/1", "30"),
        "frames_expected": int(v.get("nb_read_frames", v.get("nb_frames", 0))) == N,
        "video_duration_ok": abs(float(v["duration"]) - DUR) < 0.05,
        "audio_aac": a["codec_name"] == "aac",
        "audio_stereo": int(a["channels"]) == 2,
        "audio_48k": int(a["sample_rate"]) == 48000,
        "audio_duration_ok": abs(float(a["duration"]) - DUR) < 0.08,
        "av_sync_ok": abs(float(v["duration"]) - float(a["duration"])) < 0.05,
    }
    # full decode pass
    dec = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "null", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    checks["decode_clean"] = (dec.returncode == 0 and dec.stderr.strip() == "")
    if dec.stderr.strip():
        print("[finalize] decode stderr:", dec.stderr[:800])

    # frozen / black frame scan via ffmpeg (short summary only)
    qc_scan = {"black": None, "freeze": None}
    try:
        p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(out),
                            "-vf", "blackdetect=d=0.2:pic_th=0.98:pix_th=0.08", "-an", "-f", "null", "-"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        qc_scan["black"] = re.findall(r"black_start:[0-9.]+ black_end:[0-9.]+ black_duration:[0-9.]+", p.stderr)
        p2 = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(out),
                             "-vf", "freezedetect=n=-55dB:d=0.5", "-an", "-f", "null", "-"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        qc_scan["freeze"] = re.findall(r"freeze_start: [0-9.]+|freeze_duration: [0-9.]+|freeze_end: [0-9.]+", p2.stderr)
        checks["no_black_segments"] = len(qc_scan["black"]) == 0
        checks["no_freeze_segments"] = len(qc_scan["freeze"]) == 0
    except Exception as e:
        print("[finalize] freeze/black scan skipped:", e)

    sha = sha256_file(out)
    sha_path = out.with_suffix(out.suffix + ".sha256")
    sha_path.write_text(f"{sha}  {out.name}\n")

    # ---------------- 5. contact sheets ----------------
    sheets = []
    if not args.no_sheets and (shutil.which("ffmpeg") is not None):
        sheets_dir.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        # overview: one frame every 2 s across the full 90 s runtime -> up to 45 tiles (8x6)
        ov = sheets_dir / "contact_every2s.jpg"
        run(["ffmpeg", "-y", "-v", "error", "-i", str(out), "-vf",
             "fps=1/2,scale=180:320:flags=lanczos,tile=8x6:padding=4:margin=4:color=0x101418",
             "-frames:v", "1", "-q:v", "2", str(ov)])
        sheets.append(ov.name)
        # five 20 s sections at 1 fps -> 20 tiles each (5x4), covering the whole film
        for k, tsec in enumerate((0, 20, 40, 60, 80)):
            if tsec >= DUR:
                break
            end = min(tsec + 20, int(DUR))
            sp = sheets_dir / f"contact_1s_{tsec:02d}-{end:02d}s.jpg"
            run(["ffmpeg", "-y", "-v", "error", "-ss", str(tsec), "-t", str(end - tsec),
                 "-i", str(out), "-vf",
                 "fps=1,scale=270:480:flags=lanczos,tile=5x4:padding=4:margin=4:color=0x101418",
                 "-frames:v", "1", "-q:v", "2", str(sp)])
            sheets.append(sp.name)
        # subtitle spot-check sheet: one caption crop from every one of the 14 narration lines
        cap_times = [2.0, 6.5, 11.0, 16.0, 25.0, 33.5, 38.0, 47.0, 55.0, 63.5, 67.5, 75.0, 83.5, 88.0]
        crops_dir = sheets_dir / "_caption_crops"
        crops_dir.mkdir(parents=True, exist_ok=True)
        for i, ct in enumerate(cap_times):
            run(["ffmpeg", "-y", "-v", "error", "-ss", f"{ct:.2f}", "-i", str(out),
                 "-frames:v", "1", "-vf", "crop=iw:ih*0.32:0:ih*0.68", "-q:v", "2",
                 str(crops_dir / f"cap_{i:02d}.jpg")])
        # combine caption crops into one compact grid (3 cols x 5 rows)
        run(["ffmpeg", "-y", "-v", "error", "-pattern_type", "glob", "-i", str(crops_dir / "cap_*.jpg"),
             "-vf", "scale=540:-1,tile=3x5:padding=4:margin=4:color=0x101418", "-frames:v", "1",
             "-q:v", "2", str(sheets_dir / "caption_spotcheck.jpg")])
        shutil.rmtree(crops_dir, ignore_errors=True)
        sheets.append("caption_spotcheck.jpg")
        print(f"[finalize] sheets built in {time.time() - t0:.1f}s: {sheets}")

    report = {
        "preset": args.preset, "width": W, "height": H, "fps": FPS, "frames": N, "soldier_count": rp["soldier_count"],
        "duration_s": DUR,
        "output": {"name": out.name, "size_bytes": out_size, "sha256": sha},
        "inputs": {"frames_dir": str(frames_dir), "frame_count": N,
                   "audio": audio.name, "audio_sha256": sha256_file(audio),
                   "ass": ass.name, "ass_sha256": sha256_file(ass)},
        "loudness_first_pass": meas, "loudness_target": "I=-14 LUFS, TP=-1.5 dBTP, LRA=11",
        "crc": args.crf, "video": {
            "codec": v["codec_name"], "profile": v.get("profile"), "pix_fmt": v["pix_fmt"],
            "width": v["width"], "height": v["height"], "avg_frame_rate": v["avg_frame_rate"],
            "r_frame_rate": v.get("r_frame_rate"), "nb_read_frames": v.get("nb_read_frames"),
            "duration": v["duration"], "bit_rate": v.get("bit_rate"),
        },
        "audio": {"codec": a["codec_name"], "sample_rate": a["sample_rate"],
                  "channels": a["channels"], "duration": a["duration"],
                  "bit_rate": a.get("bit_rate")},
        "format": {"duration": fmt.get("duration"), "size": fmt.get("size"),
                   "bit_rate": fmt.get("bit_rate")},
        "checks": checks, "all_checks_pass": all(checks.values()),
        "scan": qc_scan,
        "sheets": sheets,
        "elapsed_s": round(time.time() - t_all, 1),
        "encoded_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2) + "\n")
    print("[finalize] checks:", json.dumps(checks, indent=2))
    print(f"[finalize] sha256 {sha}  ({out.name})")
    if not report["all_checks_pass"]:
        failed = [k for k, ok in checks.items() if not ok]
        raise SystemExit(f"[finalize] QC FAILED: {failed}")
    print(f"[finalize] DONE in {time.time() - t_all:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
