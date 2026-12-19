#!/usr/bin/env python3
"""Generate the English voice-over for the castle film.

Uses Microsoft Edge neural TTS (via the edge-tts package) on a networked host
(GitHub Actions).  Each narration line is fitted to its exact slot in the
99-second timeline by light rate adjustment + atempo, then all lines are
placed in a 48 kHz mono WAV ready for the final audio mix.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import config

SR = 48000
TOTAL = int(round(config.DURATION_S * SR))
VOICE = os.environ.get("VOICE", "en-US-AndrewNeural")
PITCH = os.environ.get("PITCH", "-3Hz")
OUT = HERE.parent / "narration"
OUT.mkdir(parents=True, exist_ok=True)
LINES_DIR = OUT / "lines"
LINES_DIR.mkdir(exist_ok=True)


def run(cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def duration(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", str(path)])
    return float(r.stdout.strip())


async def synth(text: str, voice: str, rate: str, pitch: str, path: Path):
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
    await comm.save(str(path))


def decode(path: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ar", str(SR),
                        "-ac", "1", "-f", "f32le", "-"], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode()[-400:])
    return np.frombuffer(r.stdout, dtype=np.float32).copy()


def trim_silence(x: np.ndarray, thresh=0.004) -> np.ndarray:
    idx = np.where(np.abs(x) > thresh)[0]
    if not len(idx):
        return x
    a = max(0, idx[0] - int(0.03 * SR)); b = min(len(x), idx[-1] + int(0.09 * SR))
    return x[a:b]


async def main():
    voice = VOICE
    if "--list" in sys.argv:
        import edge_tts
        vs = await edge_tts.list_voices()
        for v in vs:
            if v["ShortName"].startswith(("en-US", "en-GB")):
                print(v["ShortName"], v.get("Gender"), v.get("VoiceTag", {}).get("VoicePersonalities"))
        return
    timing = []
    mix = np.zeros(TOTAL, dtype=np.float32)
    pending_fail = None
    for line in config.LINES:
        i = line["id"]; text = line["text"]
        slot = line["end"] - line["start"] - 0.06
        mp3 = LINES_DIR / f"line_{i:02d}.mp3"
        wav = LINES_DIR / f"line_{i:02d}.wav"
        meta = LINES_DIR / f"line_{i:02d}.json"
        if wav.exists() and meta.exists():
            info = json.loads(meta.read_text())
            x = trim_silence(decode(wav))
            print(f"[vo] {i:02d} cached {info['raw_seconds']:.2f}s -> {text[:50]}", flush=True)
        else:
            rate_pct = -3
            last_err = None
            ok = False
            for attempt in range(4):
                # fit pass: re-synthesize with a faster rate if too long
                for fit_try in range(3):
                    rate = f"{rate_pct:+d}%"
                    try:
                        await synth(text, voice, rate, PITCH, mp3)
                        d = duration(mp3)
                        if d > 0.25 and mp3.stat().st_size > 1200:
                            ok = True
                            break
                    except Exception as e:  # noqa: BLE001
                        last_err = e
                    await asyncio.sleep(3 + attempt * 4)
                if not ok:
                    await asyncio.sleep(5 + attempt * 6)
                    continue
                if d <= slot * 0.97 or rate_pct >= 38:
                    break
                need = d / (slot * 0.95)
                rate_pct = min(38, rate_pct + max(4, int((need - 1.0) * 100) + 2))
            if not ok:
                pending_fail = f"TTS failed for line {i}: {last_err}"
                break
            d = duration(mp3)
            tempo = 1.0
            if d > slot:
                tempo = min(1.25, d / slot)
            r = run(["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-af",
                     f"atempo={tempo:.4f},highpass=f=75,lowpass=f=10500,"
                     "equalizer=f=220:t=q:w=1:g=1.5,acompressor=threshold=-18dB:ratio=2.4:attack=12:release=140:makeup=2",
                     "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(wav)])
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-300:])
            x = trim_silence(decode(wav))
            info = {"id": i, "rate": f"{rate_pct:+d}%", "tempo": round(tempo, 3),
                    "raw_seconds": round(d, 3), "voice": voice}
            meta.write_text(json.dumps(info, indent=1))
            print(f"[vo] {i:02d} raw={d:.2f}s fit={len(x)/SR:.2f}s slot={slot:.2f}s "
                  f"rate={rate_pct:+d}% tempo={tempo:.2f} -> {text[:55]}", flush=True)
            await asyncio.sleep(1.5)
        start = int(round(line["start"] * SR))
        end = min(TOTAL, start + len(x))
        seg = x[: end - start].copy()
        f = min(len(seg) // 8, int(0.012 * SR))
        if f > 1:
            seg[:f] *= np.linspace(0, 1, f, dtype=np.float32)
            seg[-f:] *= np.linspace(1, 0, f, dtype=np.float32)
        mix[start:start + len(seg)] += seg
        timing.append({"id": i, "text": text, "start": line["start"],
                       "end": round(line["start"] + len(seg) / SR, 3),
                       "slot": [line["start"], line["end"]],
                       "fit": round(len(seg) / SR, 3), "rate": info["rate"],
                       "tempo": info["tempo"], "raw_seconds": info["raw_seconds"],
                       "voice": info.get("voice", voice)})
    if pending_fail:
        # persist whatever is finished so the next CI attempt resumes instantly
        (OUT / "progress.json").write_text(json.dumps({"done": len(timing), "error": pending_fail}, indent=1))
        raise RuntimeError(pending_fail)
    peak = float(np.max(np.abs(mix))) or 1.0
    mix = mix / peak * 0.89
    pcm = (mix * 32767.0).astype("<i2")
    with wave.open(str(OUT / "vo.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    config.save_json(OUT / "vo_timing.json", {"voice": voice, "pitch": PITCH,
                                              "sample_rate": SR, "lines": timing})
    (OUT / "progress.json").write_text(json.dumps({"done": len(timing), "error": None}, indent=1))
    print(f"[vo] wrote {OUT / 'vo.wav'} ({len(mix)/SR:.2f}s), {len(timing)} lines")


if __name__ == "__main__":
    asyncio.run(main())
