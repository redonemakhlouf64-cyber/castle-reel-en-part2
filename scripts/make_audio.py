#!/usr/bin/env python3
"""Build the full sound mix: original orchestral score + procedural SFX + VO.

Usage: python scripts/make_audio.py [--no-vo]
Outputs audio/mix.wav (48 kHz stereo) and audio/mix.m4a.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import config

SR = 48000
N = int(round(config.DURATION_S * SR))
RNG = np.random.default_rng(4117)


# ---------------------------------------------------------------------------
# WAV helpers
# ---------------------------------------------------------------------------
def read_wav(path: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ar", str(SR), "-ac", "2",
                        "-f", "f32le", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode()[-300:])
    x = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).astype(np.float32)
    if len(x) < N:
        x = np.vstack([x, np.zeros((N - len(x), 2), np.float32)])
    return x[:N].copy()


def write_wav(path: Path, x: np.ndarray):
    y = np.clip(x, -0.999, 0.999)
    pcm = (y * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def read_mono(path: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ar", str(SR), "-ac", "1",
                        "-f", "f32le", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    x = np.frombuffer(r.stdout, dtype=np.float32).astype(np.float32)
    if len(x) < N:
        x = np.pad(x, (0, N - len(x)))
    return x[:N]


# ---------------------------------------------------------------------------
# DSP primitives
# ---------------------------------------------------------------------------
def filt(x, lo=None, hi=None, order=4):
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR); f[0] = 1e-3
    g = np.ones_like(f)
    if lo:
        g *= 1.0 / (1.0 + (lo / f) ** order)
    if hi:
        g *= 1.0 / (1.0 + (f / hi) ** order)
    return np.fft.irfft(X * g, n).astype(np.float32)


def noise(n):
    return RNG.standard_normal(int(n)).astype(np.float32)


def tarr(d):
    return np.arange(int(d * SR), dtype=np.float32) / SR


def expenv(d, decay, attack=0.004):
    t = tarr(d)
    e = np.exp(-t / decay)
    a = np.clip(t / attack, 0, 1)
    return (e * a).astype(np.float32)


def sweep(d, f0, f1, decay, gain=1.0):
    t = tarr(d)
    f = f0 + (f1 - f0) * np.clip(t / max(d, 1e-3), 0, 1) ** 0.7
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / decay) * np.clip(t / 0.004, 0, 1)
    return (x * gain).astype(np.float32)


def boom(d=0.8, f0=95, f1=34, decay=.28, body=1.0, click=0.5):
    x = sweep(d, f0, f1, decay, 1.0)
    n = int(d * SR)
    c = noise(n) * expenv(d, decay * .35)
    c = filt(c, hi=1800 * body)
    x = x + c * click
    return x.astype(np.float32)


def thud(d=.18, f=120, decay=.05):
    x = sweep(d, f * 1.6, f * .55, decay, 1.0)
    c = filt(noise(int(d * SR)) * expenv(d, decay * .5), hi=2400) * .5
    return x + c


def clack(d=.09, f=700, decay=.022, bright=.5, body=.7):
    t = tarr(d)
    n = noise(len(t)) * np.exp(-t / decay)
    n = filt(n, lo=f * bright, hi=f * 4.5)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / decay) * body
    return (x + n).astype(np.float32)


def clink(d=.35, base=1200, decay=.09, gain=1.0):
    t = tarr(d)
    parts = [1.0, 1.47, 2.09, 2.56, 3.31, 4.13]
    x = np.zeros_like(t)
    for k, p in enumerate(parts):
        x += np.sin(2 * np.pi * base * p * t + k) * np.exp(-t / (decay * (1 - k * .1))) / (k + 1)
    n = filt(noise(len(t)) * np.exp(-t / .012), lo=base * 2, hi=9000)
    return ((x + n * .5) * gain).astype(np.float32)


def band_noise(d, lo, hi, shape=None, mod=None, gain=1.0):
    n = int(d * SR)
    x = filt(noise(n), lo=lo, hi=hi)
    x = x / (np.max(np.abs(x)) + 1e-6)
    if mod is not None:
        t = tarr(d)
        mf, md = mod
        x *= (0.65 + 0.35 * np.sin(2 * np.pi * mf * t + RNG.uniform(0, 6))) * np.exp(-t / md)
    if shape == "swell":
        t = tarr(d); x *= np.sin(np.clip(t / max(d, 1e-3), 0, 1) * np.pi) ** 1.2
    elif shape == "rise":
        t = tarr(d); x *= (t / max(d, 1e-3)) ** 1.8
    elif shape == "fall":
        t = tarr(d); x *= (1 - t / max(d, 1e-3)) ** 1.5
    return (x * gain).astype(np.float32)


# ---------------------------------------------------------------------------
# SFX bus
# ---------------------------------------------------------------------------
SFX = np.zeros((N, 2), dtype=np.float32)


def add(x: np.ndarray, t0: float, gain=1.0, pan=0.0, dur=None):
    if dur is not None:
        x = x[: int(dur * SR)]
    i = int(round(t0 * SR))
    if i >= N or i + len(x) <= 0:
        return
    if i < 0:
        x = x[-i:]; i = 0
    j = min(N, i + len(x)); x = x[: j - i]
    gl = math.cos((pan + 1) * math.pi / 4); gr = math.sin((pan + 1) * math.pi / 4)
    SFX[i:j, 0] += x * (gain * gl)
    SFX[i:j, 1] += x * (gain * gr)


def build_sfx():
    r = np.random.default_rng(909)
    # ---------------- continuous wind bed ----------------
    wind_raw = filt(noise(N), lo=70, hi=520)
    wind_raw /= np.max(np.abs(wind_raw))
    t = np.arange(N, dtype=np.float32) / SR
    lfo = 0.55 + 0.25 * np.sin(2 * np.pi * 0.07 * t) + 0.15 * np.sin(2 * np.pi * 0.19 * t + 1.1)
    # amplitude automation (seconds, level multiplier)
    auto_pts = [(0, .45), (7.5, .42), (10.5, .8), (14, .4), (38, .38), (52, .45), (56.5, .35),
                (60, .85), (67, .55), (75, .45), (82, .4), (90, .78), (93.5, .95), (99, .7)]
    amp = np.interp(t, [p[0] for p in auto_pts], [p[1] for p in auto_pts]).astype(np.float32)
    wind = wind_raw * lfo * amp * 0.085
    # decorrelated stereo
    wind_r = np.roll(wind, 211)
    SFX[:, 0] += wind; SFX[:, 1] += wind_r

    # ---------------- 7.5-10.5 arrows ----------------
    for k, tt in enumerate([7.55, 7.82, 8.12, 8.35, 8.62, 8.9, 9.15, 9.45, 9.75, 10.0, 10.22]):
        w = band_noise(.55, 1400, 7000, shape="swell")
        add(w, tt, .11, pan=r.uniform(-.7, .7))
        add(clack(.06, 2600, .012, 1.0, .2), tt + .42, .05, pan=r.uniform(-.5, .5))

    # ---------------- 10.5-14 fire ----------------
    fire_bed = band_noise(3.5, 120, 2600, shape="swell")
    fire_bed *= (0.6 + 0.4 * np.abs(filt(noise(len(fire_bed)), hi=8)))
    add(fire_bed, 10.5, .14, pan=-.1)
    for k in range(80):
        tt = r.uniform(10.55, 13.95)
        pop = band_noise(r.uniform(.015, .05), r.uniform(600, 2500), r.uniform(3500, 8000), shape="fall")
        add(pop, tt, r.uniform(.03, .12), pan=r.uniform(-.8, .8))
        if k % 9 == 0:
            add(boom(.45, 70, 35, .1, click=.6), tt, .10, pan=r.uniform(-.5, .5))

    # ---------------- construction blocks (14-17.4, 42-45.5, 82-85.6) -------
    def block_work(t0, t1, rate=.22, gain=.14, pan_center=0.0, pan_width=.5, base=0.0):
        tt = t0
        while tt < t1:
            p = r.uniform(-pan_width, pan_width) + pan_center
            add(thud(.13, r.uniform(95, 160), .045), tt, gain * r.uniform(.7, 1.1), pan=p)
            add(clack(.08, r.uniform(320, 680), .02, .8, .5), tt + .01, gain * .7, pan=p)
            tt += r.uniform(rate * .5, rate * 1.6)
    block_work(14.25, 17.35, .22, .16, 0, .55)
    # hammers/chisels on round towers and keep
    tt = 42.15
    while tt < 49.3:
        if tt > 46:
            add(clink(.28, r.uniform(1500, 2300), .055), tt, .04, pan=r.uniform(-.7, .7))
        else:
            block_work(tt, tt + .13, .1, .14, r.uniform(-.5, .5), .2)
        tt += r.uniform(.14, .3)
    block_work(42.15, 45.6, .2, .14, 0, .5)
    block_work(82.15, 85.6, .2, .17, 0, .6)

    # ---------------- ladders 17.5-21 ----------------
    for k, tt in enumerate([17.65, 17.95, 18.2, 18.55, 18.9]):
        add(clack(.14, r.uniform(190, 280), .045, .6, .8), tt, .16, pan=r.uniform(-.5, .5))
        add(thud(.15, 90, .05), tt, .12, pan=r.uniform(-.4, .4))
    tt = 18.3
    while tt < 20.8:
        add(clack(.05, r.uniform(500, 900), .014, .9, .4), tt, .06, pan=r.uniform(-.6, .6))
        tt += r.uniform(.12, .25)

    # ---------------- 21-24.5 combat ----------------
    for k in range(10):
        tt = r.uniform(21.1, 24.3)
        add(clink(.32, r.uniform(1300, 2200), .06), tt, r.uniform(.06, .11), pan=r.uniform(-.7, .7))
        add(thud(.12, 120, .04), tt + .02, .10, pan=r.uniform(-.5, .5))
    for k in range(4):
        add(boom(.5, 85, 40, .16, click=.7), 21.0 + k * .9, .13, pan=r.uniform(-.4, .4))

    # ---------------- 24.5-28 sapping ----------------
    tt = 24.65
    while tt < 27.85:
        sc = band_noise(.16, 300, 1600, shape="fall")
        add(sc, tt, .08, pan=r.uniform(-.3, .3))
        add(thud(.13, 80, .05), tt + .02, .12, pan=r.uniform(-.3, .3))
        tt += r.uniform(.28, .42)
    add(band_noise(3.2, 40, 180, shape="rise"), 24.7, .12)

    # ---------------- 28-31.5 collapse ----------------
    add(band_noise(2.9, 28, 180, shape="fall") * 1.0, 28.0, .5)
    add(boom(1.4, 80, 26, .55, click=1.0), 28.0, .58)
    for tt in [28.25, 28.7, 29.05, 29.45, 29.8, 30.15, 30.45]:
        add(boom(.8, 75, 32, .3, click=.8), tt, .26 * r.uniform(.6, 1.0), pan=r.uniform(-.5, .5))
    for k in range(40):
        tt = r.uniform(28.1, 31.1)
        add(clack(r.uniform(.06, .2), r.uniform(150, 600), .03, .5, .7), tt, r.uniform(.04, .13), pan=r.uniform(-.8, .8))

    # ---------------- 31.5-38.5 moat ----------------
    for k, tt in enumerate([32.05, 32.6, 33.2, 33.8, 34.35]):
        add(band_noise(.9, 250, 2800, shape="swell"), tt, .10, pan=r.uniform(-.5, .5))
    water = band_noise(5.0, 420, 2400)
    water *= (0.7 + 0.3 * np.sin(2 * np.pi * 0.7 * tarr(5.0)))
    water *= np.clip(tarr(5.0) / 1.4, 0, 1) * np.clip((5.0 - tarr(5.0)) / 1.2, 0, 1)
    add(water, 33.4, .10, pan=.25)
    tt = 31.8
    while tt < 34.6:
        add(thud(.12, 85, .045), tt, .07, pan=r.uniform(-.5, .5))
        tt += r.uniform(.25, .45)

    # ---------------- 38.5-42 siege tower rolls ----------------
    for k in range(14):
        tt = 38.55 + k * .25
        add(thud(.16, 65, .07), tt, .11 * (0.7 + .3 * (k % 2)), pan=-.2)
        add(clack(.10, 210, .035, .5, .9), tt + .05, .07, pan=-.1)

    # ---------------- 49.5-56.5 ram ----------------
    for k in range(28):
        tt = 49.55 + k * .25
        add(thud(.15, 68, .06), tt, .13 * (1.2 if k % 4 == 0 else .8), pan=0)
        add(clack(.09, 240, .03, .5, .8), tt + .03, .06, pan=r.uniform(-.2, .2))
    for i, tt in enumerate([53.12, 53.92, 54.72, 55.52]):
        add(boom(1.1, 90, 30, .42, click=1.0), tt, .52, pan=0)
        add(clack(.35, 170, .1, .7, 1.0), tt, .3)
        for k in range(7):
            add(clack(r.uniform(.05, .16), r.uniform(500, 1800), .022, .9, .4), tt + r.uniform(.02, .4), r.uniform(.04, .09), pan=r.uniform(-.5, .5))

    # ---------------- 56.5 portcullis / chains ----------------
    add(clink(1.0, 420, .35, 1.0), 56.5, .22)
    add(boom(1.0, 75, 28, .4, click=.9), 56.5, .48)
    add(band_noise(.7, 80, 1200, shape="fall"), 56.5, .22)
    for k in range(22):
        tt = 56.75 + k * .13
        add(clink(.2, r.uniform(1000, 1900), .045), tt, .035 * (1 - k / 30), pan=r.uniform(-.5, .5))
        if k % 3 == 0:
            add(clack(.07, 320, .02, .6, .7), tt + .02, .06)

    # ---------------- 60-63.5 camp ----------------
    for k in range(45):
        tt = r.uniform(60.1, 63.45)
        pop = band_noise(r.uniform(.012, .04), r.uniform(700, 2400), r.uniform(3500, 7500), shape="fall")
        add(pop, tt, r.uniform(.018, .07), pan=r.uniform(-.8, .8))
    murmur = band_noise(3.2, 260, 900, shape="swell")
    murmur *= (0.55 + 0.45 * np.sin(2 * np.pi * 2.3 * tarr(3.2)) ** 2)
    add(murmur, 60.1, .035, pan=-.2)

    # ---------------- 64-67.5 passing time ticks ----------------
    for k in range(7):
        add(clack(.045, 900, .012, .9, .2), 64.0 + k * .5, .035, pan=r.uniform(-.4, .4))

    # ---------------- 67.5-71.5 well ----------------
    tt = 67.7
    while tt < 70.4:
        add(thud(.14, 100, .05), tt, .10, pan=-.25)
        add(clack(.08, 420, .02, .8, .5), tt + .02, .06, pan=-.25)
        if r.random() < .3:
            add(band_noise(.5, 500, 3000, shape="swell"), tt + .2, .06, pan=-.2)
        tt += r.uniform(.45, .7)
    splash = band_noise(.9, 600, 4500, shape="fall")
    add(splash, 70.25, .10, pan=-.15)

    # ---------------- 71.5-75 grain ----------------
    grain = band_noise(2.2, 1800, 6500)
    grain *= (0.6 + 0.4 * np.sin(2 * np.pi * 5.5 * tarr(2.2)) ** 2) * np.sin(np.clip(tarr(2.2) / 2.2, 0, 1) * np.pi)
    add(grain, 72.1, .045, pan=.25)
    for k in range(4):
        add(thud(.15, 110, .05), 72.3 + k * .55, .06, pan=.3)

    # ---------------- 75-82 catapult ----------------
    for k in range(12):
        tt = 75.05 + k * .16
        add(clack(.12, r.uniform(180, 320), .035, .5, .85), tt, .08, pan=-.4)
    add(band_noise(1.6, 180, 1400, shape="rise"), 76.6, .10, pan=-.35)
    add(band_noise(1.1, 1200, 5000, shape="swell"), 76.85, .09, pan=-.1)
    add(band_noise(1.7, 180, 1200, shape="swell"), 77.45, .13, pan=.0)
    add(boom(1.6, 95, 25, .6, click=1.0), 79.2, .62)
    add(band_noise(2.6, 28, 200, shape="fall"), 79.2, .42)
    for k in range(60):
        tt = 79.22 + r.uniform(0, 2.3)
        add(clack(r.uniform(.05, .22), r.uniform(180, 1600), .035, .8, .5), tt, r.uniform(.04, .12), pan=r.uniform(-.8, .8))
    for k in range(5):
        add(boom(.7, 80, 32, .28, click=.6), 79.5 + k * .38, .16, pan=r.uniform(-.5, .5))

    # ---------------- 86-99 wind gusts, embers, cloth ----------------
    for tt, g in [(87.2, .16), (90.6, .12), (92.3, .10), (94.6, .15), (97.2, .10)]:
        add(band_noise(1.8, 80, 700, shape="swell"), tt, g, pan=r.uniform(-.5, .5))
    for k in range(55):
        tt = r.uniform(96.55, 98.9)
        pop = band_noise(r.uniform(.01, .035), r.uniform(700, 2400), r.uniform(3500, 7000), shape="fall")
        add(pop, tt, r.uniform(.02, .07), pan=r.uniform(-.7, .7))
    add(band_noise(1.2, 200, 1500, shape="swell"), 98.25, .05, pan=-.2)
    add(clack(.16, 180, .05, .5, .8), 96.55, .10, pan=.2)


# ---------------------------------------------------------------------------
# Mix
# ---------------------------------------------------------------------------
def smooth_env(x, win_s=.09):
    w = int(win_s * SR)
    c = np.cumsum(np.pad(x.astype(np.float64), (w, w), mode="edge"))
    out = (c[2 * w:] - c[:-2 * w]) / (2 * w)
    return out[:len(x)].astype(np.float32)


def main():
    args = sys.argv[1:]
    no_vo = "--no-vo" in args
    build_sfx()
    # safety high-pass on SFX and mild room glue
    for c in range(2):
        SFX[:, c] = filt(SFX[:, c], lo=28)
    music = read_wav(ROOT / "audio" / "score.wav")
    # score enters at a controlled level; LF rumble clean
    music *= 0.56
    for c in range(2):
        music[:, c] = filt(music[:, c], lo=32)
    # duck music under SFX transients a little (2 dB max)
    sfx_env = np.max(np.abs(SFX), axis=1)
    duck = 1.0 - 0.20 * np.clip(smooth_env(sfx_env, .06) * 5.0, 0, 1)
    mix = music * duck[:, None] + SFX * 0.95

    vo_path = ROOT / "narration" / "vo.wav"
    have_vo = vo_path.exists() and not no_vo
    if have_vo:
        vo = read_mono(vo_path)
        # gentle vo polish
        vo = filt(vo, lo=70, hi=11000)
        vo_env = np.clip(smooth_env(np.abs(vo), .08) * 14.0, 0, 1)
        # duck bed 5 dB during speech, release smoothly
        bed = 1.0 - 0.44 * vo_env
        mix = mix * bed[:, None] + np.stack([vo * 0.82, vo * 0.82], axis=1)
        print(f"[mix] voice-over included ({float(np.mean(vo_env>0.2))*100:.1f}% speech active)")
    else:
        print("[mix] no voice-over found" if not no_vo else "[mix] --no-vo")
    # final peak safety
    peak = float(np.max(np.abs(mix)))
    print(f"[mix] pre-master peak {peak:.3f}")
    mix = np.tanh(mix * 1.15) / np.tanh(1.15) * 0.94
    write_wav(ROOT / "audio" / "mix.wav", mix)
    # loudness-normalised AAC for muxing (single pass is fine for delivery)
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(ROOT / "audio" / "mix.wav"),
           "-af", "loudnorm=I=-14.0:TP=-1.0:LRA=9:linear=true", "-c:a", "aac", "-b:a", "192k",
           "-ar", "48000", "-movflags", "+faststart", str(ROOT / "audio" / "mix.m4a")]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr[-500:])
    config.save_json(ROOT / "audio" / "mix_report.json", {
        "duration": config.DURATION_S, "sample_rate": SR, "channels": 2,
        "score": "audio/score.wav", "sfx": "procedural (scripts/make_audio.py)",
        "voice_over": have_vo, "premaster_peak": round(peak, 3),
        "loudness_target_lufs": -14.0, "true_peak_db": -1.0,
        "output": "audio/mix.m4a"})
    print("[mix] wrote audio/mix.wav and audio/mix.m4a")


if __name__ == "__main__":
    main()
