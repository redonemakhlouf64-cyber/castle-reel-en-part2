#!/usr/bin/env python3
"""Part 2 original procedural sound design + score + English voice mix (90 s).

Outputs audio/mix.wav (48 kHz stereo) and audio/mix.m4a.  Every effect is
synthesized here from seeded noise and oscillators; no stock recordings.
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
RNG = np.random.default_rng(20271219)


def ft(x, lo=None, hi=None, order=4):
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


def env(d, a=0.01, r=0.1, power=1.0):
    t = tarr(d)
    e = np.clip(t / max(a, 1e-4), 0, 1) * np.clip((d - t) / max(r, 1e-4), 0, 1)
    return (e ** power).astype(np.float32)


def slow_noise(d, rate=1.0, seed_rng=RNG):
    n = int(d * SR)
    ctrl_n = max(2, int(d * rate) + 2)
    ctrl = seed_rng.standard_normal(ctrl_n)
    x = np.interp(np.linspace(0, ctrl_n - 1, n), np.arange(ctrl_n), ctrl)
    return x.astype(np.float32)


def chirp(d, f0, f1, decay=None, kind="sin"):
    t = tarr(d)
    f = f0 + (f1 - f0) * (t / max(d, 1e-4))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) if kind == "sin" else np.sign(np.sin(ph))
    e = env(d, .002, min(.08, d * .5))
    if decay:
        e *= np.exp(-t / decay).astype(np.float32)
    return (x * e).astype(np.float32)


def stereo_buf():
    return np.zeros((N, 2), dtype=np.float32)


def add(bus, x, t, gain=1.0, pan=0.0):
    i = int(round(t * SR))
    if i >= N or i + len(x) <= 0:
        return
    a = max(0, -i); b = min(len(x), N - i)
    if b <= a:
        return
    seg = x[a:b] * gain
    p = max(-1.0, min(1.0, pan))
    th = (p + 1) * math.pi / 4
    bus[i + a:i + b, 0] += seg * math.cos(th)
    bus[i + a:i + b, 1] += seg * math.sin(th)


def band_bed(d, lo, hi, seed=1, tremolo=0.0):
    r = np.random.default_rng(seed)
    n = int(d * SR)
    x = r.standard_normal(n).astype(np.float32)
    x = ft(x, lo, hi)
    x /= max(1e-6, float(np.std(x)))
    if tremolo:
        x *= (1.0 + tremolo * slow_noise(d, 1.3, r))[:n]
    e = env(d, .3, .8)
    return (x * e).astype(np.float32)


def clack(d=.05, f=900, q=220):
    t = tarr(d)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t / (d * .22))
    x += .55 * np.sin(2 * np.pi * (f * 2.67) * t) * np.exp(-t / (d * .12))
    x += .35 * noise(len(t)) * np.exp(-t / (d * .28))
    return (x * env(d, .001, .008)).astype(np.float32)


def thud(d=.25, f0=95, f1=42, noise_g=.5):
    t = tarr(d)
    f = f1 + (f0 - f1) * np.exp(-t / (d * .25))
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * np.exp(-t / (d * .33))
    x += noise_g * noise(len(t)) * np.exp(-t / (d * .11))
    return (x * env(d, .002, .02)).astype(np.float32)


def splat(d=.14):
    n = int(d * SR)
    x = ft(noise(n), 90, 1800) * np.exp(-tarr(d) / (d * .3))
    return (x * env(d, .004, .02)).astype(np.float32)


# ---------------------------------------------------------------------------
# Build score/ambience buses
# ---------------------------------------------------------------------------
def read_score():
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ROOT / "audio" / "score.wav"),
                        "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], stdout=subprocess.PIPE, check=True)
    x = np.frombuffer(r.stdout, dtype=np.float32).reshape(-1, 2).astype(np.float32)
    if len(x) < N:
        x = np.vstack([x, np.zeros((N - len(x), 2), np.float32)])
    return x[:N].copy()


def build_ambience():
    amb = stereo_buf()
    t_all = np.arange(N, dtype=np.float32) / SR
    # heavy rain stereo: bright hiss + softer mid patter
    for ch in range(2):
        hi = ft(np.random.default_rng(101 + ch).standard_normal(N).astype(np.float32), 1300, 7800)
        mid = ft(np.random.default_rng(111 + ch).standard_normal(N).astype(np.float32), 380, 2600)
        lo = ft(np.random.default_rng(121 + ch).standard_normal(N).astype(np.float32), 35, 220)
        hi /= max(1e-6, float(np.std(hi))); mid /= max(1e-6, float(np.std(mid))); lo /= max(1e-6, float(np.std(lo)))
        # rain gets heavier in the storm/attack/final and remains clearly present throughout
        level = np.interp(t_all, [0, 9, 27, 36, 45, 57, 65.5, 73, 77.5, 82, 86, 90],
                          [.20, .25, .30, .22, .26, .31, .32, .15, .16, .34, .35, .29])
        gust = 1.0 + .22 * np.sin(t_all * .71 + ch * 1.1) + .12 * np.sin(t_all * 1.93 + ch * .3)
        amb[:, ch] += (hi * .095 + mid * .105 + lo * .085) * level * gust
        # continuous wind: slow moving band
        w1 = ft(np.random.default_rng(131 + ch).standard_normal(N).astype(np.float32), 90, 520)
        w2 = ft(np.random.default_rng(141 + ch).standard_normal(N).astype(np.float32), 350, 1300)
        w1 /= float(np.std(w1)); w2 /= float(np.std(w2))
        wlev = np.interp(t_all, [0, 27, 30, 36, 53, 62, 73, 82, 86, 90],
                         [.10, .13, .27, .14, .12, .17, .055, .22, .27, .19])
        wmod = (0.55 + .45 * np.sin(t_all * .43 + ch * .9) * .5 + .27 * np.sin(t_all * 1.17 + ch * 2.1))
        amb[:, ch] += (w1 * .16 + w2 * .055) * wlev * np.clip(wmod, .1, 1.6)
    # distance rumble under storm
    rum = ft(np.random.default_rng(151).standard_normal(N).astype(np.float32), 22, 85); rum /= float(np.std(rum))
    lv = np.interp(t_all, [0, 9, 27, 36, 57, 73, 82, 90], [.09, .06, .17, .12, .16, .04, .16, .15])
    amb[:, 0] += rum * .12 * lv; amb[:, 1] += rum * .12 * lv
    # low courtyard/life room tone
    life = np.interp(t_all, [0, 72.8, 73.4, 81.7, 82.1, 90], [0, 0, 1, 1, 0, 0])
    room = ft(np.random.default_rng(161).standard_normal(N).astype(np.float32), 120, 900); room /= float(np.std(room))
    amb[:, 0] += room * .022 * life; amb[:, 1] += np.roll(room, 977) * .022 * life
    return amb


def thunder_at(sfx, t, strength=1.0):
    d = 3.6
    n = int(d * SR)
    tt = tarr(d)
    # crack (short broadband) + rolling low rumble shaped by slow noise
    crack = ft(noise(int(.22 * SR)), 350, 6000) * np.exp(-tarr(.22) / .035)
    add(sfx, crack.astype(np.float32), t, .45 * strength, pan=-.2)
    base = ft(noise(n), 24, 190)
    base /= max(1e-6, float(np.std(base)))
    roll = (0.25 + 0.75 * np.clip(slow_noise(d, 2.4), 0, 2.5)) * np.exp(-tt / 1.15)
    e = env(d, .035, .5)
    x = (base * roll * e).astype(np.float32)
    add(sfx, x, t + .03, .65 * strength, pan=-.35)
    add(sfx, np.roll(x[::-1], 1900), t + .11, .40 * strength, pan=.4)
    sub = chirp(1.1, 62, 32, decay=.45) * .5
    add(sfx, sub.astype(np.float32), t + .04, .55 * strength, pan=0)


def build_sfx():
    sfx = stereo_buf()
    r = np.random.default_rng(5001)

    # ---------------- 0-9 aftermath: drips, trickles, settling masonry ----
    for t in np.arange(.2, 9.0, .31):
        d = r.uniform(.04, .10)
        drop = chirp(d, r.uniform(1100, 2300), r.uniform(500, 900), decay=d * .45) * .5
        add(sfx, drop.astype(np.float32), t + r.uniform(-.08, .08), r.uniform(.02, .07), pan=r.uniform(-.8, .8))
    for t, g in [(1.1, .1), (2.5, .09), (4.8, .13), (6.1, .12), (7.4, .10), (8.6, .09)]:
        tr = band_bed(r.uniform(.7, 1.4), 420, 3000, seed=int(t * 99))
        add(sfx, tr, t, g, pan=r.uniform(-.6, .6))
    for t in (2.1, 5.85, 7.1):
        add(sfx, thud(.5, 70, 34, .3), t, .20, pan=-.2)
    for t in (2.05, 5.7):  # opening thunder distant
        thunder_at(sfx, t, .55)
    # first survivor footsteps / mud squelches
    for t in np.arange(5.0, 9.2, .48):
        add(sfx, splat(.16), t, .10, pan=r.uniform(-.5, .5))

    # ---------------- 9-27 rebuild: hammers, stone, hoist, iron, voices --
    for t in np.arange(9.3, 18.0, .42):
        add(sfx, thud(.14, 190, 85, .35), t, .11, pan=r.uniform(-.15, .35))
        add(sfx, clack(.09, r.uniform(420, 620), 150)[:int(.09 * SR)], t + .25, .045, pan=r.uniform(-.2, .4))
    for t in np.arange(13.7, 18.0, .34):
        f = r.uniform(1050, 1500)
        c = clack(.10, f, 300)
        add(sfx, c, t + r.uniform(-.02, .02), r.uniform(.14, .24), pan=r.uniform(-.35, .1))
        ch = chirp(.07, f * 2.8, f * 2.6, decay=.022) * .25
        add(sfx, ch.astype(np.float32), t + .005, .08, pan=r.uniform(-.35, .1))
    # stone blocks seating on courses with groans
    for t in (13.9, 14.55, 15.1, 15.7, 16.2, 16.85, 17.3, 18.7, 19.4, 20.0, 20.7, 21.2, 22.0):
        add(sfx, thud(.38, 140, 58, .55), t, .22, pan=r.uniform(-.2, .2))
        gr = band_bed(.42, 90, 420, seed=int(t * 41))
        add(sfx, gr, t + .02, .10, pan=r.uniform(-.2, .2))
    # hoist rope/pulley creak and chain ratchet
    for t in np.arange(9.4, 12.1, .17):
        c = chirp(.09, r.uniform(240, 360), r.uniform(180, 280), decay=.05, kind="saw") * .22
        add(sfx, c.astype(np.float32), t, .07, pan=-.3)
    for t in np.arange(18.5, 20.8, .19):
        add(sfx, clack(.045, r.uniform(1700, 2500), 450), t, .055, pan=.15)
        add(sfx, chirp(.08, 300, 230, decay=.05, kind="saw").astype(np.float32), t, .04, pan=.15)
    # tower masons 18-22.5
    for t in np.arange(18.1, 22.4, .37):
        add(sfx, clack(.10, r.uniform(950, 1450), 300), t, r.uniform(.12, .22), pan=r.uniform(-.65, -.2))
    # gate reinforcement 23.0-26.8: iron bands clang + bolts ratchet
    for k, t in enumerate(np.arange(23.1, 26.8, .29)):
        f = r.uniform(520, 880)
        c = clack(.22, f, 280)
        add(sfx, c, t, r.uniform(.17, .28), pan=r.uniform(-.3, .3))
        add(sfx, chirp(.28, f * 2.1, f * 1.85, decay=.09) * .45, t + .008, .09, pan=r.uniform(-.3, .3))
    for t in np.arange(23.4, 26.5, .21):
        add(sfx, clack(.035, r.uniform(1900, 2600), 500), t, .055, pan=r.uniform(-.2, .2))
    for t in (24.1, 25.3, 26.1):
        add(sfx, thud(.42, 120, 55, .5), t, .24, pan=r.uniform(-.2, .2))
    # soft non-verbal work chatter: resonant moving formant noise, no words
    for t0, d, pan in [(9.6, 2.2, -.2), (14.0, 2.6, .2), (18.4, 2.3, -.3), (23.4, 2.2, .1), (58.0, 2.0, .2)]:
        tt = tarr(d)
        bab = np.zeros(int(d * SR), dtype=np.float32)
        for base in (280, 520, 870):
            n = band_bed(d, base - 70, base + 90, seed=int(t0 * 10 + base))
            mod = np.clip(slow_noise(d, 4.5), 0, 2)
            bab += n * mod * .35
        bab *= env(d, .2, .4)
        add(sfx, bab.astype(np.float32), t0, .055, pan=pan)
    # torch lighting whooshes and fire bed from 23 onward
    for t, pan in [(23.25, -.3), (23.9, .3), (57.65, -.3), (58.3, .25), (59.2, -.1), (59.9, .3), (61.0, -.25),
                   (82.2, -.3), (82.7, .3)]:
        w = band_bed(.75, 180, 1800, seed=int(t * 33), tremolo=.2)
        add(sfx, w * env(.75, .12, .45), t, .14, pan=pan)
    fire = band_bed(68.0, 90, 1800, seed=71, tremolo=.7)
    fire *= (0.35 + .65 * np.clip(np.abs(slow_noise(68.0, 7.5, np.random.default_rng(72))) * .7, 0, 1.5))
    fire *= np.interp(tarr(68.0), [0, 9, 27, 36, 57, 60, 65.5, 73, 82, 90], [.35, .35, .3, .28, .45, .8, .9, .35, .75, .8])
    add(sfx, fire.astype(np.float32), 22.0, .050, pan=0)
    for k in range(130):
        t = r.uniform(22.2, 89.8)
        if 73 < t < 77.5 and k % 2:
            continue
        add(sfx, clack(r.uniform(.012, .035), r.uniform(900, 2600), 500), t, r.uniform(.012, .04), pan=r.uniform(-.75, .75))

    # ---------------- 27-36 storm gusts, flags, thunder --------------------
    for t, g, pan in [(27.3, .20, -.3), (28.9, .24, .35), (30.3, .16, 0), (31.8, .22, .3), (33.0, .24, -.35),
                      (34.7, .20, .25), (35.6, .15, -.1)]:
        w = band_bed(r.uniform(1.2, 2.0), 120, 900, seed=int(t * 19), tremolo=.25)
        add(sfx, w * env(len(w) / SR, .25, .55), t, g, pan=pan)
    for t in np.arange(27.2, 36.0, .27):
        add(sfx, clack(.06, r.uniform(170, 320), 100), t + r.uniform(-.05, .05), r.uniform(.045, .095), pan=r.uniform(-.7, .7))
    for t, s in [(28.55, .85), (30.0, .65), (32.15, 1.1), (34.35, .9), (36.75, .6)]:
        thunder_at(sfx, t, s)

    # ---------------- 36-53.5 arrival: organized boots, armor, horses ----
    # staggered files: 10 column offsets creating a marching carpet
    t = 36.0
    while t < 53.0:
        for c in range(10):
            tt = t + c * .047
            if tt > 53.4:
                continue
            pan = (c - 4.5) / 7.5
            add(sfx, splat(.12), tt, .035 + .015 * r.random(), pan=pan)
            add(sfx, thud(.13, 130, 70, .6), tt, .060 + .022 * r.random(), pan=pan)
            if c % 2 == 0:
                add(sfx, clack(.035, r.uniform(1700, 2500), 600), tt + .035, .022, pan=pan)
        t += .36
    for t in np.arange(36.4, 53.0, .13):
        c = clack(.045, r.uniform(1500, 2900), 700)
        add(sfx, c, t + r.uniform(-.03, .03), r.uniform(.012, .038), pan=r.uniform(-.7, .7))
    # banner cloth snaps
    for t in np.arange(36.2, 52.8, .63):
        add(sfx, clack(.08, r.uniform(160, 280), 90), t, .06, pan=r.uniform(-.6, .6))
    # horse snorts/neighs during arrival and the east ward walk
    for t, pan, g in [(40.8, .45, .16), (44.3, -.4, .18), (47.5, .5, .14), (49.8, .35, .10), (53.2, .45, .12)]:
        d = r.uniform(.35, .6)
        tt = tarr(d)
        whinny = np.sin(2 * np.pi * (520 + 190 * np.sin(tt * 24) + 130 * np.exp(-tt / .18)) * tt)
        whinny *= np.exp(-tt / (d * .42)) * (.7 + .3 * np.sin(tt * 55))
        whinny += .25 * ft(noise(len(tt)), 500, 2200)
        add(sfx, (whinny * env(d, .025, .12)).astype(np.float32), t, g, pan=pan)
    # inner gate heavy creak / chain 44.8-45.6
    for k in range(14):
        add(sfx, chirp(.12, 180 + k * 8, 135 + k * 5, decay=.06, kind="saw").astype(np.float32),
            44.8 + k * .055, .055, pan=r.uniform(-.2, .2))
    for t in (45.0, 45.35, 46.0, 46.7, 47.4):
        add(sfx, clack(.20, r.uniform(500, 760), 230), t, .12, pan=r.uniform(-.25, .25))
    # footsteps and armor as troops take wall/ward posts 53.5-57.5
    for t in np.arange(53.6, 57.4, .22):
        add(sfx, thud(.16, 145, 72, .65), t, .085, pan=r.uniform(-.7, .7))
        add(sfx, clack(.04, r.uniform(1600, 2800), 600), t + .04, .035, pan=r.uniform(-.7, .7))

    # ---------------- 53.5-65.5 defenses and incoming stone -----------------
    # winch ratchet loading launcher, pole creaks, crates
    for t in np.arange(57.4, 61.2, .115):
        add(sfx, clack(.04, r.uniform(1500, 2300), 420), t, r.uniform(.035, .075), pan=-.42)
    for t in np.arange(57.8, 61.0, .39):
        add(sfx, chirp(.16, 230, 150, decay=.10, kind="saw").astype(np.float32), t, .09, pan=-.35)
    for t in (58.25, 58.95, 59.55, 60.4, 61.0):
        add(sfx, thud(.28, 125, 58, .5), t, .20, pan=r.uniform(-.5, .1))
    for t in np.arange(58.0, 61.4, .33):
        add(sfx, clack(.09, r.uniform(900, 1300), 280), t, .12, pan=r.uniform(-.6, .3))
    # torch flare 61.0-61.5
    add(sfx, band_bed(.9, 220, 2000, seed=811, tremolo=.3) * .9, 61.0, .12, pan=-.2)
    # enemy engine release far south 63.02: low thunk + creak
    add(sfx, thud(.55, 92, 38, .6), 63.02, .26, pan=.45)
    add(sfx, chirp(.35, 170, 90, decay=.18, kind="saw").astype(np.float32), 62.85, .10, pan=.45)
    # incoming whistling whoosh, 63.15-65.65, growing and descending
    d = 2.5
    tt = tarr(d)
    f = 1500 * np.exp(-tt / 1.5) + 160
    ph = 2 * np.pi * np.cumsum(f) / SR
    wind = np.sin(ph) * .35 + ft(noise(len(tt)), 250, 2600) * .6
    wind *= (tt / d) ** 2.2 * env(d, .2, .045)
    add(sfx, wind.astype(np.float32), 63.15, .24, pan=.2)
    # slight rising low tension drone 64.5-65.65
    drone = (np.sin(2 * np.pi * 48 * tarr(1.2)) + .5 * np.sin(2 * np.pi * 72 * tarr(1.2))) * (tarr(1.2) / 1.2) ** 2
    add(sfx, (drone * env(1.2, .1, .03)).astype(np.float32), 64.45, .22, pan=0)

    # ---------------- 65.66 impact: boom, crack, debris rain, sparks --------
    ti = 65.66
    add(sfx, thud(1.8, 105, 27, 1.0), ti, .95, pan=0)
    add(sfx, thud(1.0, 70, 26, .7), ti + .05, .55, pan=-.25)
    crack = ft(noise(int(.45 * SR)), 250, 5600) * np.exp(-tarr(.45) / .07)
    add(sfx, (crack * env(.45, .001, .05)).astype(np.float32), ti - .01, .55, pan=.1)
    # falling/rattling masonry fragments
    for k in range(95):
        tf = ti + .10 + r.uniform(0, 3.1) ** 1.25
        c = clack(r.uniform(.035, .17), r.uniform(280, 1400), 250)
        add(sfx, c, tf, r.uniform(.06, .23) * math.exp(-(tf - ti) / 2.2), pan=r.uniform(-.5, .55))
        if k % 5 == 0:
            add(sfx, thud(.25, 140, 55, .6), tf + .01, .11, pan=r.uniform(-.4, .4))
    for t in np.arange(ti + .25, 69.2, .24):
        add(sfx, splat(.2) * .8, t, r.uniform(.035, .09), pan=r.uniform(-.6, .6))
    # rubble/dust hiss
    dust = ft(noise(int(2.8 * SR)), 900, 4500) * np.exp(-tarr(2.8) / 1.1)
    add(sfx, (dust * env(2.8, .08, .3)).astype(np.float32), ti + .08, .055, pan=0)
    # agitated defenders / orders: clipped formant barks
    for t, pan in [(66.9, -.25), (67.4, .2), (68.3, -.1), (69.1, .3)]:
        d = .28
        n = int(d * SR)
        v = ft(noise(n), 420, 1300, order=3) * np.clip(slow_noise(d, 9), 0, 1.8)
        add(sfx, (v * env(d, .02, .1)).astype(np.float32), t, .10, pan=pan)

    # ---------------- 69.5-73 defender launch and return impact ------------
    for t in np.arange(69.65, 70.02, .055):
        add(sfx, chirp(.09, 250, 170, decay=.06, kind="saw").astype(np.float32), t, .085, pan=-.3)
    add(sfx, thud(.55, 115, 36, .85), 70.0, .85, pan=-.25)
    add(sfx, clack(.30, 470, 180), 70.02, .22, pan=-.2)
    d = 2.2
    tt = tarr(d)
    f = 220 + 720 * np.exp(-((tt - .2) / 1.8) ** 2)
    wh = np.sin(2 * np.pi * np.cumsum(f) / SR) * .3 + ft(noise(len(tt)), 250, 2200) * .55
    wh *= np.sin(np.clip(tt / d, 0, 1) * np.pi) ** 1.4
    add(sfx, wh.astype(np.float32), 70.02, .20, pan=-.1)
    # fire flare along the wall at response
    add(sfx, band_bed(1.3, 180, 2100, seed=990, tremolo=.35), 70.15, .22, pan=-.25)
    # distant enemy engine is smashed at 72.0
    add(sfx, thud(1.4, 86, 28, .9), 72.0, .55, pan=.35)
    add(sfx, (ft(noise(int(.38 * SR)), 220, 4200) * np.exp(-tarr(.38) / .075) * env(.38, .001, .05)).astype(np.float32),
        71.99, .24, pan=.35)
    for k in range(16):
        add(sfx, clack(.11, r.uniform(350, 1300), 260), 72.08 + r.uniform(0, 1.0), .07 * (1 - (k / 25)), pan=.35 + r.uniform(-.2, .2))

    # ---------------- 73-82 living courtyard: animals, water, cooking -------
    life_t0, life_t1 = 73.0, 82.0
    # chickens cluck: pitch-dropping harmonic bursts with amplitude AM
    clucks = [(73.25, -.15, .10), (73.53, -.12, .08), (73.84, -.14, .07), (74.23, .2, .09), (74.55, .22, .075),
              (75.05, .12, .085), (75.38, .15, .07), (75.92, .18, .09), (76.6, .1, .08), (77.2, -.1, .07),
              (78.05, .15, .09), (78.52, .12, .08), (79.3, -.2, .075), (80.1, .2, .09), (81.25, .1, .08)]
    for t, pan, g in clucks:
        d = r.uniform(.085, .15)
        tt = tarr(d)
        f = r.uniform(540, 700) + 160 * np.exp(-tt / .035) - 60 * tt / d
        cl = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * .35 + np.sin(2 * np.pi * np.cumsum(f * 2) / SR) * .25
        cl *= (np.sin(2 * np.pi * tt / d * 2.5) ** 2) * env(d, .012, .05)
        add(sfx, cl.astype(np.float32), t, g, pan=pan)
        add(sfx, cl.astype(np.float32), t + r.uniform(.09, .14), g * .55, pan=pan)
    # cow moos: low gliding harmonic with formant filter
    for t, pan, g in [(74.15, .05, .13), (76.45, .1, .10), (76.95, .08, .09), (79.8, .12, .06)]:
        d = r.uniform(1.0, 1.35)
        tt = tarr(d)
        f = 128 - 26 * tt / d + 8 * np.sin(2 * np.pi * 2.4 * tt)
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = (np.sin(ph) + .55 * np.sin(2 * ph) + .22 * np.sin(3 * ph)) * np.sin(np.clip(tt / d, 0, 1) * np.pi) ** .7
        x *= (1 + .45 * np.sin(2 * np.pi * 11 * tt))
        x = ft(x.astype(np.float32), 95, 900)
        add(sfx, x.astype(np.float32), t, g, pan=pan)
    # horse nickers / hoof shifts in stable
    for t, pan, g in [(74.8, .18, .075), (75.2, .2, .065), (77.9, .2, .06), (78.25, .22, .055),
                      (79.6, .15, .055), (80.8, .2, .06)]:
        d = .22
        tt = tarr(d)
        wh = np.sin(2 * np.pi * (180 + 260 * np.exp(-tt / .07) + 40 * np.sin(tt * 95)) * tt)
        wh *= np.exp(-tt / .085) * (.7 + .3 * np.sin(tt * 120))
        add(sfx, wh.astype(np.float32), t, g, pan=pan)
    for t in (74.4, 75.9, 77.6, 79.2, 80.5, 81.3):
        add(sfx, splat(.18), t, .055, pan=r.uniform(-.2, .35))
    # clean water pouring at well 79.1-80.7 + bucket clink
    d = 1.7
    tt = tarr(d)
    w = ft(noise(len(tt)), 520, 4800)
    w /= max(1e-6, float(np.std(w)))
    bubbles = 0.8 + .3 * np.sin(2 * np.pi * 7.3 * tt) * np.sin(2 * np.pi * 2.1 * tt)
    add(sfx, (w * bubbles * env(d, .08, .18)).astype(np.float32), 79.05, .115, pan=.15)
    for t in np.arange(79.2, 80.75, .085):
        add(sfx, chirp(.045, r.uniform(520, 1200), r.uniform(900, 1700), decay=.03).astype(np.float32), t, .03, pan=.15)
    for t, f in [(79.0, 1280), (80.75, 980), (78.9, 760), (80.9, 1540)]:
        add(sfx, clack(.20, f, 300), t, .055, pan=r.uniform(-.3, .2))
    # cook fire sizzle & ladle/bowl clinks
    sizz = ft(noise(int(9 * SR)), 1700, 6500)
    sizz /= float(np.std(sizz))
    sizz *= (0.45 + .55 * np.abs(slow_noise(9.0, 8.0, np.random.default_rng(909)))) * env(9.0, .4, .8)
    add(sfx, sizz.astype(np.float32), 73.0, .032, pan=-.3)
    for t in np.arange(73.4, 81.6, .71):
        add(sfx, clack(r.uniform(.07, .14), r.uniform(760, 1800), 300), t + r.uniform(-.05, .05), r.uniform(.03, .07), pan=r.uniform(-.45, .25))
    for t in (73.8, 74.25, 74.9, 75.5, 76.15, 77.0, 77.7, 78.3, 79.0, 80.0, 80.9, 81.6):
        add(sfx, splat(.14), t, .035, pan=r.uniform(-.4, .3))

    # ---------------- 82-90 final tempest -----------------------------------
    for t, g, pan in [(82.2, .24, -.3), (83.2, .21, .3), (84.7, .20, -.2), (86.0, .23, .2),
                      (87.3, .19, -.3), (88.3, .22, .3), (89.1, .16, 0)]:
        w = band_bed(r.uniform(1.2, 2.0), 110, 1000, seed=int(t * 17), tremolo=.3)
        add(sfx, w * env(len(w) / SR, .22, .55), t, g, pan=pan)
    for t in np.arange(82.1, 89.9, .22):
        add(sfx, clack(.06, r.uniform(160, 300), 90), t + r.uniform(-.04, .04), r.uniform(.04, .085), pan=r.uniform(-.7, .7))
    for t, s in [(82.35, .9), (84.25, .7), (86.55, 1.05), (88.1, .80), (89.15, 1.2)]:
        thunder_at(sfx, t, s)
    # gate banners and distant armor, final heroic breaths
    for t in np.arange(82.2, 89.8, .34):
        add(sfx, clack(.04, r.uniform(1400, 2600), 550), t, .026, pan=r.uniform(-.65, .65))
    return sfx


def smooth_env(x, win_s=.09):
    w = int(win_s * SR)
    c = np.cumsum(np.pad(x.astype(np.float64), (w, w), mode="edge"))
    out = (c[2 * w:] - c[:-2 * w]) / (2 * w)
    return out[:len(x)].astype(np.float32)


def read_vo():
    p = ROOT / "narration" / "vo.wav"
    if not p.exists():
        return None
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                       stdout=subprocess.PIPE, check=True)
    x = np.frombuffer(r.stdout, dtype=np.float32).copy()
    if len(x) < N:
        x = np.pad(x, (0, N - len(x)))
    return x[:N]


def main():
    args = sys.argv[1:]
    no_vo = "--no-vo" in args
    amb = build_ambience()
    sfx = build_sfx()
    music = read_score() * .56
    for c in range(2):
        music[:, c] = ft(music[:, c], lo=30)
        sfx[:, c] = ft(sfx[:, c], lo=28)
    # duck music and ambience very slightly under transient SFX (max 2 dB)
    sfx_env = np.max(np.abs(sfx + amb * .9), axis=1)
    duck = 1.0 - 0.16 * np.clip(smooth_env(sfx_env, .06) * 5.0, 0, 1)
    mix = music * duck[:, None] + sfx * .95 + amb
    vo = None if no_vo else read_vo()
    if vo is not None:
        vo = ft(vo, lo=72, hi=10800)
        vo_env = np.clip(smooth_env(np.abs(vo), .08) * 14.0, 0, 1)
        bed = 1.0 - 0.42 * vo_env
        mix = mix * bed[:, None] + np.stack([vo * .92, vo * .92], axis=1)
        speech_pct = float(np.mean(vo_env > .2) * 100)
        print(f"[mix] voice-over included ({speech_pct:.1f}% speech active)")
    else:
        print("[mix] no voice-over included")
    print(f"[mix] pre-master peak {float(np.max(np.abs(mix))):.3f}, rms {float(np.sqrt(np.mean(mix**2))):.4f}")
    # gentle soft-clip master with safe headroom; finalize performs EBU R128 pass
    peak = float(np.max(np.abs(mix))) or 1.0
    mix = np.tanh(mix / peak * 1.45) / np.tanh(1.45) * 0.94
    np.clip(mix, -0.98, 0.98, out=mix)
    pcm = (mix * 32767.0).astype("<i2")
    out_wav = ROOT / "audio" / "mix.wav"
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(out_wav), "-af",
           "loudnorm=I=-14.0:TP=-1.0:LRA=9:linear=true", "-c:a", "aac", "-b:a", "192k",
           "-ar", "48000", "-movflags", "+faststart", str(ROOT / "audio" / "mix.m4a")]
    subprocess.run(cmd, check=True)
    config.save_json(ROOT / "audio" / "mix_report.json", {
        "part": 2, "duration": config.DURATION_S, "sample_rate": SR, "channels": 2,
        "score": "audio/score.wav (original Part 2 composition, GeneralUser GS, 90.0 s)",
        "sfx": "procedural layers in scripts/make_audio2.py (rain, wind, thunder, flags, work, iron, boots, armor, animals, water, fire, siege launch/impact)",
        "voice_over": vo is not None, "premaster_peak": round(peak, 3),
        "loudness_target_lufs": -14.0, "true_peak_db": -1.0, "output": "audio/mix.m4a"})
    print("[mix] wrote audio/mix.wav and audio/mix.m4a")


if __name__ == "__main__":
    main()
