#!/usr/bin/env python3
"""Original orchestral score for the castle film, rendered with FluidSynth.

Pure-Python MIDI sequencing (no external MIDI library) + GeneralUser GS
soundfont.  Constant 120 BPM with 480 PPQ gives exactly 960 ticks per second,
so every cue can be placed directly in film seconds.
"""
from __future__ import annotations

import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "audio"
OUT.mkdir(exist_ok=True)
SF2 = OUT / "soundfont" / "GeneralUserGS.sf2"
DUR = 99.0
PPT = 480
TPS = 960.0

# channel -> (GM program, volume, pan, reverb)
CH = {
    "str":    (0, 48, 108, 58, 78),
    "slow":   (1, 49, 98, 64, 86),
    "cello":  (2, 42, 112, 78, 70),
    "brass":  (3, 61, 102, 50, 74),
    "horn":   (4, 60, 108, 60, 82),
    "choir":  (5, 52, 92, 64, 96),
    "harp":   (6, 46, 104, 40, 70),
    "flute":  (7, 73, 100, 56, 84),
    "timp":   (8, 47, 114, 70, 60),
    "trem":   (10, 44, 92, 36, 84),
    "pizz":   (11, 45, 108, 42, 66),
    "koto":   (12, 107, 96, 70, 74),
    "tuba":   (13, 58, 108, 62, 58),
    "oboe":   (14, 68, 98, 52, 82),
    "trumpet":(15, 56, 104, 44, 80),
}
DRUM = 9

CHORDS = {
    "Dm": dict(bass=38, low=[50, 53, 57], mid=[62, 65, 69], high=[74, 77, 81]),
    "Bb": dict(bass=34, low=[46, 50, 53], mid=[58, 62, 65], high=[70, 74, 77]),
    "F":  dict(bass=41, low=[53, 57, 60], mid=[65, 69, 72], high=[77, 81, 84]),
    "C":  dict(bass=36, low=[48, 52, 55], mid=[60, 64, 67], high=[72, 76, 79]),
    "Gm": dict(bass=43, low=[55, 58, 62], mid=[67, 70, 74], high=[79, 82, 86]),
    "A":  dict(bass=45, low=[57, 61, 64], mid=[69, 73, 76], high=[81, 85, 88]),
    "D":  dict(bass=38, low=[50, 54, 57], mid=[62, 66, 69], high=[74, 78, 81]),
    "G":  dict(bass=43, low=[55, 59, 62], mid=[67, 71, 74], high=[79, 83, 86]),
    "Am": dict(bass=45, low=[57, 60, 64], mid=[69, 72, 76], high=[81, 84, 88]),
    "Eb": dict(bass=39, low=[51, 55, 58], mid=[63, 67, 70], high=[75, 79, 82]),
    "Bm": dict(bass=47, low=[47, 50, 54], mid=[59, 62, 66], high=[71, 74, 78]),
    "Em": dict(bass=40, low=[52, 55, 59], mid=[64, 67, 71], high=[76, 79, 83]),
}


class Midi:
    def __init__(self):
        self.tr = {}

    @staticmethod
    def _c(ch):
        if isinstance(ch, str):
            return DRUM if ch == "drums" else CH[ch][0]
        return ch

    def _t(self, ch):
        ch = self._c(ch)
        return self.tr.setdefault(ch, [])

    def setup(self, ch, program, vol=100, pan=64, rev=70, chorus=0):
        t = self._t(ch)
        t.append((0, 0, bytes([0xC0 | ch, program])))
        t.append((0, 0, bytes([0xB0 | ch, 7, vol])))
        t.append((0, 0, bytes([0xB0 | ch, 10, pan])))
        t.append((0, 0, bytes([0xB0 | ch, 91, rev])))
        t.append((0, 0, bytes([0xB0 | ch, 93, chorus])))

    def cc(self, ch, cc, val, t):
        ch = self._c(ch)
        self._t(ch).append((int(round(t * TPS)), 1, bytes([0xB0 | ch, cc, max(0, min(127, int(val)))])))

    def note(self, ch, p, t, d, v=80):
        ch = self._c(ch)
        if t >= DUR - 0.02 or d <= 0:
            return
        d = min(d, DUR - 0.03 - t)
        p = int(max(0, min(127, p))); v = int(max(1, min(127, v)))
        a = int(round(t * TPS)); b = int(round((t + d) * TPS))
        self._t(ch).append((a, 2, bytes([0x90 | ch, p, v])))
        self._t(ch).append((b, 0, bytes([0x80 | ch, p, 0])))

    def program_on(self, ch, p, t):
        ch = self._c(ch)
        self._t(ch).append((int(round(t * TPS)), 0, bytes([0xC0 | ch, p])))

    def save(self, path):
        # tempo track
        tempo = [(0, 0, b"\xff\x51\x03\x07\xa1\x20"),
                 (0, 0, b"\xff\x58\x04\x04\x02\x18\x08")]
        tracks = [tempo] + [self.tr[k] for k in sorted(self.tr)]
        data = bytearray()
        data += b"MThd" + struct.pack(">IHHH", 6, 1, len(tracks), PPT)
        for evs in tracks:
            evs = sorted(evs, key=lambda e: (e[0], e[1]))
            body = bytearray(); last = 0
            for tick, _, msg in evs:
                tick = max(tick, last); dt = tick - last; last = tick
                body += _vlq(dt) + msg
            body += _vlq(max(0, int(DUR * TPS) - last)) + b"\xff\x2f\x00"
            data += b"MTrk" + struct.pack(">I", len(body)) + body
        Path(path).write_bytes(data)


def _vlq(n):
    out = [n & 0x7F]; n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80); n >>= 7
    return bytes(reversed(out))


M = Midi()


def pad(ch, name, t, dur, octave="mid", v=62, attack=0.0):
    for p in CHORDS[name][octave]:
        M.note(ch, p, t + attack, dur - attack - 0.04, v)


def melody(ch, notes, v_scale=1.0):
    for t, d, p, v in notes:
        M.note(ch, p, t, d, int(v * v_scale))


def bassline(ch, name, t, dur, v=92, octave_drop=0):
    M.note(ch, CHORDS[name]["bass"] - octave_drop, t, dur - 0.03, v)


def arp(ch, name, t, dur, step, v=62, octave="mid", pattern=(0, 1, 2, 1, 0, 2, 1, 2), shift=0, accent=1.0, swell=None):
    notes = [p + shift for p in CHORDS[name][octave]]
    t0 = t
    i = 0
    while t0 < t + dur - 1e-6:
        vv = v * (accent if i % 4 == 0 else 1.0)
        if swell:
            vv *= swell(t0)
        M.note(ch, notes[pattern[i % len(pattern)] % len(notes)], t0, min(step * 1.9, t + dur - t0) * 0.92, int(vv))
        t0 += step; i += 1


def ost(ch, name, t, dur, step=.25, v=72, octave="low", pattern=(0, 2, 1, 2), shift=0, swell=None):
    notes = [p + shift for p in CHORDS[name][octave]]
    t0 = t; i = 0
    while t0 < t + dur - 1e-6:
        vv = v * (1.15 if i % 4 == 0 else 1.0)
        if swell:
            vv *= swell(t0)
        M.note(ch, notes[pattern[i % len(pattern)]] if pattern[i % len(pattern)] < len(notes) else notes[0], t0, step * 0.82, int(vv))
        t0 += step; i += 1


def drum(t, kind, v=95, ch=DRUM):
    kick = {"K": 36, "S": 38, "k": 36, "s": 38, "T": 41, "t": 43, "h": 42, "H": 46, "r": 47,
            "C": 49, "X": 57, "c": 52, "R": 51, "m": 45, "n": 39, "p": 54, "b": 35}
    M.note(ch, kick[kind], t, 0.18, v)


def drum_pat(t0, pattern, step=.5, v=90, gate=0.9):
    for i, c in enumerate(pattern):
        if c in ". ":
            continue
        vv = v
        if c.isupper():
            vv = int(v * 1.18)
        drum(t0 + i * step, c, vv)


def timp_hit(t, pitch, v=110, d=0.9):
    M.note(CH["timp"][0], pitch, t, d, v)


def roll(t0, t1, pitch, step=.0625, v0=38, v1=112, ch="timp"):
    chn = CH[ch][0] if ch != "drum" else DRUM
    n = max(1, int((t1 - t0) / step))
    for i in range(n):
        t = t0 + i * step
        f = i / max(1, n - 1)
        M.note(chn, pitch, t, step * 0.92, v0 + (v1 - v0) * f)


def scale_vel(t0, t1, v0, v1):
    return lambda t: v0 + (v1 - v0) * max(0.0, min(1.0, (t - t0) / max(0.001, t1 - t0)))


# setup channels
for k, (chn, prog, vol, pan, rev) in CH.items():
    M.setup(chn, prog, vol, pan, rev, 30 if k in ("str", "slow", "choir", "trem") else 0)
M.setup(DRUM, 0, 112, 64, 68)

# ===========================================================================
# 00.0-04.0  Dawn aerial: lone house, D minor, rising light
# ===========================================================================
pad("slow", "Dm", 0.0, 2.0, "low", 58); pad("slow", "Dm", 0.0, 2.0, "mid", 46)
pad("slow", "Bb", 2.0, 2.0, "low", 62); pad("slow", "Bb", 2.0, 2.0, "mid", 50)
bassline("cello", "Dm", 0.0, 2.0, 74); bassline("cello", "Bb", 2.0, 2.0, 78)
arp("harp", "Dm", 0.0, 2.0, .25, 70, "mid", (0, 1, 2, 1, 0, 2, 1, 2))
arp("harp", "Bb", 2.0, 2.0, .25, 74, "mid", (0, 1, 2, 1, 0, 2, 1, 2))
melody("flute", [(0.35, 1.15, 74, 74), (1.55, .4, 77, 68), (2.2, 1.0, 74, 74), (3.25, .55, 72, 64)])

# ===========================================================================
# 04.0-07.5  Wooden palisade: light, slightly comic, proud builder
# ===========================================================================
for i, (nm, t, d) in enumerate([("Dm", 4.0, 1.75), ("F", 5.75, 1.75)]):
    pad("slow", nm, t, d, "mid", 48)
    bassline("pizz", nm, t, .45, 84); bassline("pizz", nm, t + .9, .4, 74); bassline("pizz", nm, t + 1.35, .35, 70)
    arp("harp", nm, t, d, .25, 66, "mid", (0, 2, 1, 2, 0, 1, 2, 1))
    ost("pizz", nm, t, d, .5, 72, "low", (0, 1, 2, 1))
melody("flute", [(4.1, .35, 81, 74), (4.5, .35, 77, 68), (4.9, .3, 74, 66), (5.25, .55, 77, 72),
                 (5.9, .4, 77, 72), (6.35, .35, 81, 76), (6.75, .5, 84, 80), (7.2, .3, 81, 68)])
M.note(CH["timp"][0], 50, 4.0, .8, 65)

# ===========================================================================
# 07.5-10.5  Raiders: first threat, fire arrows
# ===========================================================================
pad("trem", "Dm", 7.5, 3.0, "mid", 66)
bassline("cello", "Dm", 7.5, 1.5, 92); bassline("cello", "Dm", 9.0, 1.5, 98)
ost("cello", "Dm", 7.5, 3.0, .25, 82, "low", (0, 0, 2, 1), swell=lambda t: .7 + (t - 7.5) / 3.0 * .5)
pad("brass", "Dm", 7.5, 1.45, "low", 78); pad("brass", "Bb", 9.0, 1.45, "low", 86)
melody("horn", [(7.6, .9, 62, 76), (8.55, .45, 65, 72), (9.05, .85, 64, 78), (9.95, .4, 62, 72)])
drum_pat(7.5, "k...k...k...k.k.", .25, 66)
roll(8.9, 10.45, 38, .125, 30, 76)

# ===========================================================================
# 10.5-14.0  Night fire: lament, choir, timpani
# ===========================================================================
pad("slow", "Dm", 10.5, 1.75, "low", 82); pad("slow", "Dm", 10.5, 1.75, "mid", 62)
pad("choir", "Dm", 10.5, 1.75, "mid", 72)
pad("slow", "Gm", 12.25, 1.75, "low", 84); pad("slow", "Gm", 12.25, 1.75, "mid", 64)
pad("choir", "Gm", 12.25, 1.75, "mid", 76)
bassline("cello", "Dm", 10.5, 1.75, 96); bassline("cello", "Gm", 12.25, 1.75, 100)
M.note(CH["tuba"][0], 38, 10.5, 1.7, 72); M.note(CH["tuba"][0], 43, 12.25, 1.7, 78)
timp_hit(10.5, 38, 108); timp_hit(12.25, 43, 100)
melody("oboe", [(10.8, 1.0, 69, 82), (11.9, .35, 67, 74), (12.35, .9, 70, 84), (13.35, .55, 69, 76)])
roll(11.6, 12.25, 38, .09, 40, 80)
roll(13.2, 14.0, 43, .09, 46, 92)
drum_pat(10.5, "K.....K.....", 1.0, 80)

# ===========================================================================
# 14.0-17.5  Stone wall rises: heroic build
# ===========================================================================
prog1 = [("Dm", 14.0, 1.0), ("Bb", 15.0, 1.0), ("F", 16.0, 1.0), ("C", 17.0, .5)]
for nm, t, d in prog1:
    pad("str", nm, t, d, "mid", 88); pad("str", nm, t, d, "high", 66); pad("slow", nm, t, d, "low", 74)
    pad("choir", nm, t, d, "mid", 64)
    bassline("cello", nm, t, d, 104); bassline("tuba", nm, t, d, 86)
    ost("cello", nm, t, d, .25, 84, "low", (0, 1, 2, 1))
    arp("harp", nm, t, d, .25, 72, "mid", (0, 1, 2, 1, 0, 2, 1, 2))
    timp_hit(t, CHORDS[nm]["bass"], 108, .8); M.note(CH["timp"][0], CHORDS[nm]["bass"] + 7, t + .5, .45, 78)
    drum_pat(t, "K...S...K.S.", .25, 90)
melody("horn", [(14.05, .5, 62, 100), (14.55, .45, 65, 94), (15.05, .85, 70, 104),
                (15.95, .45, 69, 96), (16.4, .55, 72, 104), (17.0, .48, 76, 108)])
melody("trumpet", [(14.5, .45, 69, 78), (15.0, .45, 74, 88), (15.95, .45, 72, 82), (16.4, .55, 77, 92), (17.0, .45, 79, 96)])

# ===========================================================================
# 17.5-21.0  Long ladders: urgency
# ===========================================================================
for nm, t, d in [("Dm", 17.5, 1.5), ("Bb", 19.0, 1.25), ("C", 20.25, .75)]:
    pad("trem", nm, t, d, "mid", 76); pad("slow", nm, t, d, "low", 72)
    bassline("cello", nm, t, d, 104); bassline("tuba", nm, t, d, 84)
    ost("cello", nm, t, d, .125, 80, "low", (0, 2, 1, 2, 0, 2, 1, 2), swell=scale_vel(17.5, 21.0, .82, 1.15))
    ost("pizz", nm, t, d, .25, 74, "mid", (0, 2, 1, 2))
    arp("harp", nm, t, d, .125, 66, "mid", (0, 1, 2, 1))
    drum_pat(t, "k.S.k.S.k.S.k.S.", .25, 84)
    timp_hit(t, CHORDS[nm]["bass"], 102, .7)
melody("horn", [(17.6, .45, 62, 96), (18.05, .45, 65, 96), (18.5, .45, 69, 102), (19.05, .45, 70, 100),
                (19.5, .45, 69, 96), (19.95, .45, 65, 92), (20.35, .65, 67, 98)])
melody("brass", [(17.5, .9, 50, 82), (18.5, .9, 53, 86), (19.0, .55, 58, 88), (19.6, .55, 62, 92), (20.25, .7, 60, 92)])

# ===========================================================================
# 21.0-24.5  Stone teeth: combat, stabs
# ===========================================================================
for nm, t, d in [("Dm", 21.0, 1.25), ("C", 22.25, 1.25), ("Dm", 23.5, 1.0)]:
    pad("trem", nm, t, d, "high", 68); pad("slow", nm, t, d, "low", 78)
    bassline("cello", nm, t, d, 106)
    for k in range(int(d / .5)):
        M.note(CH["brass"][0], CHORDS[nm]["low"][0], t + k * .5, .16, 106)
        M.note(CH["brass"][0], CHORDS[nm]["low"][2], t + k * .5, .16, 96)
        M.note(CH["timp"][0], CHORDS[nm]["bass"], t + k * .5, .3, 100)
    drum_pat(t, "K.S.K.S.K.S.K.S", .25, 88)
    ost("pizz", nm, t, d, .25, 82, "low", (0, 1, 2, 1))
melody("horn", [(21.0, .4, 74, 104), (21.5, .4, 72, 96), (22.0, .3, 69, 92), (22.3, .4, 72, 100),
                (22.75, .4, 67, 96), (23.2, .3, 64, 90), (23.55, .45, 74, 106), (24.05, .4, 77, 106)])
roll(23.8, 24.45, 38, .0625, 46, 100)

# ===========================================================================
# 24.5-28.0  Sapping: claustrophobic, low and sparse
# ===========================================================================
M.cc(CH["slow"][0], 7, 78, 24.5); M.cc(CH["choir"][0], 7, 62, 24.5)
pad("tuba", "Dm", 24.5, 3.4, "low", 58)
pad("slow", "Dm", 24.5, 3.4, "low", 74)
M.note(CH["cello"][0], 38, 24.5, 3.3, 82)
M.note(CH["cello"][0], 50, 24.5, 3.3, 62)
for i in range(8):
    t = 24.5 + i * .5
    M.note(CH["koto"][0], 62 if i % 2 else 65, t, .22, 64 + i * 3)
for i, t in enumerate([24.5, 25.5, 26.25, 26.75, 27.25, 27.6, 27.85]):
    M.note(CH["timp"][0], 38, t, .5, 74 + int(i * 5))
roll(27.0, 28.0, 38, .07, 34, 112)
M.cc(CH["slow"][0], 7, 98, 28.0); M.cc(CH["choir"][0], 7, 92, 28.0)

# ===========================================================================
# 28.0-31.5  Wall collapse: hit and descent
# ===========================================================================
timp_hit(28.0, 38, 126, 1.2); drum(28.0, "C", 120); drum(28.0, "K", 124)
pad("brass", "Dm", 28.0, 1.5, "low", 104); pad("choir", "Dm", 28.0, 1.5, "low", 88)
pad("trem", "Dm", 28.0, 1.5, "high", 86)
melody("lowline", []) if False else None
for i, (t, p, d) in enumerate([(28.0, 62, .45), (28.5, 61, .45), (29.0, 60, .45), (29.5, 58, .5), (30.0, 57, .55)]):
    M.note(CH["brass"][0], p, t, d, 112); M.note(CH["trumpet"][0], p + 12, t, d, 102); M.note(CH["timp"][0], p - 24 + 0, t, .6, 112)
M.note(CH["cello"][0], 38, 28.0, 2.9, 104); M.note(CH["tuba"][0], 38, 28.0, 2.9, 96)
roll(28.2, 30.2, 38, .09, 112, 52)
pad("slow", "Am", 29.6, 1.8, "low", 82)
drum_pat(29.0, "K...K...K...", .5, 94)
melody("choir", [(29.8, .6, 69, 84), (30.4, .65, 72, 88), (31.0, .45, 73, 78)])

# ===========================================================================
# 31.5-38.5  Moat: flowing wonder, water theme
# ===========================================================================
for nm, t, d in [("Dm", 31.5, 1.75), ("Bb", 33.25, 1.75), ("F", 35.0, 1.5), ("C", 36.5, 1.0), ("Dm", 37.5, 1.0)]:
    pad("slow", nm, t, d, "low", 76); pad("slow", nm, t, d, "mid", 62)
    bassline("cello", nm, t, d, 86)
    arp("harp", nm, t, d, .25, 70, "mid", (0, 1, 2, 1, 0, 2, 1, 2))
    arp("harp", nm, t, d, .25, 55, "high", (0, 2, 1, 2))
    ost("pizz", nm, t, d, .5, 68, "low", (0, 1, 2, 1))
melody("oboe", [(31.7, .8, 69, 88), (32.6, .5, 74, 88), (33.35, .8, 70, 86), (34.25, .5, 74, 86),
                (35.15, .9, 72, 88), (36.1, .55, 77, 88), (36.7, .7, 76, 88), (37.55, .8, 74, 92)])
melody("flute", [(32.25, .3, 81, 66), (34.6, .3, 77, 64), (36.3, .3, 81, 68), (37.9, .45, 86, 74)])
roll(37.4, 38.45, 38, .08, 36, 96)

# ===========================================================================
# 38.5-42.0  Siege tower on the horizon: ominous low brass
# ===========================================================================
pad("slow", "Dm", 38.5, 1.75, "low", 90); pad("choir", "Dm", 38.5, 1.75, "low", 78)
pad("slow", "Bb", 40.25, 1.75, "low", 94); pad("choir", "Bb", 40.25, 1.75, "low", 86)
for nm, t, d in [("Dm", 38.5, 1.75), ("Bb", 40.25, 1.75)]:
    M.note(CH["tuba"][0], CHORDS[nm]["bass"], t, d, 100)
    ost("cello", nm, t, d, .25, 86, "low", (0, 0, 1, 0))
    timp_hit(t, CHORDS[nm]["bass"], 108, 1.0)
melody("brass", [(38.6, .8, 50, 92), (39.5, .8, 53, 96), (40.3, 1.2, 46, 100), (41.55, .35, 50, 94)])
melody("horn", [(39.3, .8, 65, 94), (40.3, 1.1, 62, 102)])
drum_pat(38.5, "K..k..K..k..", .5, 82)
roll(41.2, 42.0, 46, .08, 30, 86)

# ===========================================================================
# 42.0-46.0  Raise wall / round towers: full heroic build
# ===========================================================================
for nm, t, d in [("Dm", 42.0, 1.5), ("Bb", 43.5, 1.5), ("C", 45.0, 1.0)]:
    pad("str", nm, t, d, "mid", 96); pad("str", nm, t, d, "high", 74); pad("choir", nm, t, d, "mid", 82)
    pad("brass", nm, t, d, "low", 86)
    bassline("cello", nm, t, d, 110); bassline("tuba", nm, t, d, 98)
    ost("cello", nm, t, d, .25, 92, "low", (0, 2, 1, 2))
    arp("harp", nm, t, d, .25, 76, "high", (0, 1, 2, 1, 0, 2, 1, 2))
    drum_pat(t, "K.S.K.S.K.S.K.S.", .25, 104)
    timp_hit(t, CHORDS[nm]["bass"], 116, .8); drum(t, "C", 102)
melody("horn", [(42.05, .45, 62, 108), (42.5, .45, 65, 104), (42.95, .5, 69, 110),
                (43.5, .7, 70, 112), (44.2, .4, 69, 104), (44.6, .4, 67, 100),
                (45.0, .5, 67, 108), (45.5, .48, 72, 114)])
melody("trumpet", [(42.5, .45, 74, 88), (43.5, .7, 74, 96), (44.2, .4, 77, 94), (45.0, .5, 72, 92), (45.5, .45, 76, 100)])
roll(45.3, 46.0, 38, .0625, 48, 104)

# ===========================================================================
# 46.0-49.5  Round towers / keep: noble fanfare
# ===========================================================================
for nm, t, d in [("F", 46.0, 1.0), ("C", 47.0, 1.2), ("Dm", 48.2, 1.3)]:
    pad("str", nm, t, d, "mid", 98); pad("str", nm, t, d, "high", 78); pad("choir", nm, t, d, "high", 76)
    pad("brass", nm, t, d, "mid", 80)
    bassline("cello", nm, t, d, 110); bassline("tuba", nm, t, d, 94)
    ost("cello", nm, t, d, .25, 92, "low", (0, 1, 2, 1))
    arp("harp", nm, t, d, .25, 78, "high", (0, 1, 2, 1, 0, 2, 1, 2))
    timp_hit(t, CHORDS[nm]["bass"], 114, .8); drum(t, "K", 104); drum(t, "C", 96)
    drum_pat(t, "K..S..K.S.S.", .25, 96)
melody("trumpet", [(46.0, .45, 72, 108), (46.5, .45, 77, 112), (47.0, .5, 76, 108), (47.5, .4, 72, 104), (47.95, .25, 74, 100),
                   (48.2, .55, 77, 110), (48.8, .45, 81, 114), (49.25, .25, 77, 104)])
melody("horn", [(46.0, .9, 60, 104), (47.0, .9, 67, 104), (48.2, 1.2, 62, 108)])
roll(49.1, 49.55, 38, .0625, 44, 108)

# ===========================================================================
# 49.5-56.5  Battering ram: relentless drums, low brass
# ===========================================================================
M.cc(CH["choir"][0], 7, 74, 49.5)
for nm, t, d in [("Dm", 49.5, 3.5), ("Bb", 53.0, 1.75), ("A", 54.75, 1.75)]:
    pad("slow", nm, t, d, "low", 92); pad("brass", nm, t, d, "low", 96)
    pad("trem", nm, t, d, "high", 78)
    M.note(CH["tuba"][0], CHORDS[nm]["bass"], t, d, 106)
    ost("cello", nm, t, d, .25, 96, "low", (0, 2, 1, 2))
    bassline("cello", nm, t, d, 108)
for k in range(int(7.0 / .25)):
    t = 49.5 + k * .25
    if t > 56.5: break
    drum(t, "K" if k % 4 == 0 else ("m" if k % 4 == 2 else "k"), 100 + (k % 4 == 0) * 22)
    if k % 4 == 2:
        drum(t, "S" if t < 53 else "T", 92)
# ram bangs
for t in (53.05, 53.85, 54.65, 55.45):
    timp_hit(t, 38, 122, .8); drum(t, "K", 124); drum(t, "C", 98)
    M.note(CH["brass"][0], 38, t, .55, 112); M.note(CH["brass"][0], 45, t, .55, 100)
melody("horn", [(49.6, .9, 65, 104), (50.6, .45, 69, 102), (51.1, .45, 74, 110), (51.6, .85, 72, 106),
                (52.55, .4, 69, 100), (53.0, .75, 74, 112), (53.8, .6, 72, 106), (54.6, .6, 70, 108),
                (55.3, .5, 69, 104), (55.85, .55, 73, 112)])
melody("trumpet", [(50.3, .4, 77, 90), (51.1, .45, 81, 100), (51.6, .8, 79, 98), (53.05, .6, 82, 102), (53.85, .6, 81, 98)])
for k in range(int(1.4 / .0625)):
    t = 55.1 + k * .0625
    drum(t, "S", 50 + int(k * 5))
roll(54.6, 56.5, 45, .07, 42, 116)

# ===========================================================================
# 56.5-60.0  Gate gives way, portcullis + drawbridge
# ===========================================================================
timp_hit(56.5, 45, 126, 1.3); drum(56.5, "C", 122); drum(56.5, "K", 126)
pad("trem", "Am", 56.5, 1.0, "high", 88); pad("brass", "Am", 56.5, 1.0, "low", 102)
pad("choir", "Am", 56.5, 1.0, "mid", 86)
M.note(CH["cello"][0], 45, 56.5, 1.0, 108); M.note(CH["cello"][0], 33, 56.5, 1.0, 96)
for i in range(4):
    M.note(CH["timp"][0], 45, 56.5 + i * .25, .2, 98)
    drum(56.5 + i * .25, "S", 88)
for nm, t, d in [("Dm", 57.5, 1.25), ("Bb", 58.75, 1.25)]:
    pad("slow", nm, t, d, "low", 90); pad("slow", nm, t, d, "mid", 78); pad("choir", nm, t, d, "mid", 84)
    bassline("cello", nm, t, d, 104); bassline("tuba", nm, t, d, 92)
    ost("cello", nm, t, d, .25, 88, "low", (0, 2, 1, 2))
    timp_hit(t, CHORDS[nm]["bass"], 108, .8)
    ost("koto", nm, t, d, .25, 70, "mid", (0, 2, 1, 2))
melody("horn", [(57.55, .65, 69, 104), (58.2, .45, 74, 104), (58.75, .75, 70, 106), (59.5, .45, 74, 104)])
melody("trumpet", [(58.0, .45, 81, 86), (59.0, .55, 82, 96)])
drum_pat(57.5, "K...K...K...", .5, 92)
roll(59.3, 60.0, 46, .08, 30, 72)

# ===========================================================================
# 60.0-63.5  Blockade: stillness, lament, desert wind
# ===========================================================================
pad("slow", "Dm", 60.0, 1.9, "low", 70); pad("slow", "Dm", 60.0, 1.9, "mid", 50)
pad("slow", "Bb", 61.9, 1.6, "low", 68)
M.note(CH["tuba"][0], 38, 60.0, 3.3, 48)
melody("oboe", [(60.5, .9, 65, 74), (61.5, .5, 64, 68), (62.1, .95, 62, 74)])
for i in range(7):
    t = 60.0 + i * .5
    M.note(CH["koto"][0], [62, 65, 69, 65, 62, 60, 62][i], t, .4, 58 + (i % 2) * 6)
timp_hit(60.1, 38, 72, 1.2); timp_hit(62.3, 34, 70, 1.2)

# ===========================================================================
# 63.5-67.5  Months pass: clockwork, passing harmony
# ===========================================================================
for nm, t, d in [("Gm", 63.5, 1.5), ("Dm", 65.0, 1.25), ("A", 66.25, 1.25)]:
    pad("slow", nm, t, d, "mid", 58); pad("slow", nm, t, d, "low", 66)
    bassline("cello", nm, t, d, 78)
    arp("pizz", nm, t, d, .25, 72, "low", (0, 1, 2, 1))
    for k in range(int(d / .5)):
        M.note(CH["koto"][0], CHORDS[nm]["mid"][0], t + k * .5, .15, 66)
melody("flute", [(63.8, .8, 70, 72), (64.65, .7, 69, 70), (65.3, .8, 65, 70), (66.3, .7, 69, 72), (67.05, .4, 64, 68)])
drum_pat(63.5, "p.....p.....", 1.0, 56)
roll(67.0, 67.5, 38, .08, 28, 60)

# ===========================================================================
# 67.5-71.5  Well: hope, harp and flute
# ===========================================================================
for nm, t, d in [("Dm", 67.5, 1.5), ("F", 69.0, 1.25), ("C", 70.25, 1.25)]:
    pad("slow", nm, t, d, "mid", 66); pad("str", nm, t, d, "high", 52)
    bassline("cello", nm, t, d, 82)
    arp("harp", nm, t, d, .25, 76, "mid", (0, 1, 2, 1, 0, 2, 1, 2))
    arp("harp", nm, t, d, .25, 58, "high", (0, 2, 1, 2))
melody("flute", [(67.7, .7, 74, 84), (68.45, .45, 77, 82), (68.95, .75, 81, 88),
                 (69.75, .5, 79, 82), (70.3, .55, 76, 82), (70.9, .5, 72, 80)])
M.note(CH["timp"][0], 50, 67.5, .7, 64)

# ===========================================================================
# 71.5-75.0  Granary: warm, abundant
# ===========================================================================
for nm, t, d in [("Bb", 71.5, 1.75), ("F", 73.25, 1.75)]:
    pad("str", nm, t, d, "mid", 86); pad("str", nm, t, d, "high", 64); pad("slow", nm, t, d, "low", 72)
    pad("choir", nm, t, d, "mid", 70)
    bassline("cello", nm, t, d, 96)
    arp("harp", nm, t, d, .25, 76, "mid", (0, 1, 2, 1, 0, 2, 1, 2))
    drum_pat(t, "p...p...p.p.", .5, 66)
melody("horn", [(71.6, .75, 70, 96), (72.4, .45, 74, 96), (72.85, .4, 77, 102), (73.25, .8, 77, 100), (74.1, .45, 72, 94), (74.55, .4, 76, 100)])
melody("flute", [(71.9, .5, 82, 68), (73.5, .6, 84, 72), (74.2, .55, 81, 68)])

# ===========================================================================
# 75.0-78.5  Catapult: rising danger
# ===========================================================================
for nm, t, d in [("Dm", 75.0, 1.5), ("Bb", 76.5, 1.0), ("A", 77.5, 1.0)]:
    pad("trem", nm, t, d, "mid", 80); pad("brass", nm, t, d, "low", 92)
    M.note(CH["tuba"][0], CHORDS[nm]["bass"], t, d, 102)
    ost("cello", nm, t, d, .25, 96, "low", (0, 1, 0, 2), swell=scale_vel(75.0, 78.5, .86, 1.2))
    drum_pat(t, "k...k...k.k.", .25, 88)
    timp_hit(t, CHORDS[nm]["bass"], 108, .7)
    arp("pizz", nm, t, d, .25, 80, "low", (0, 1, 2, 1))
roll(76.8, 78.5, 45, .0625, 28, 120)
for k in range(int(1.5 / .0625)):
    drum(77.0 + k * .0625, "S", 40 + k * 5)
melody("horn", [(75.0, 1.0, 62, 102), (76.1, .45, 65, 100), (76.55, .9, 70, 108), (77.5, .9, 73, 110)])
melody("trumpet", [(77.0, .25, 69, 86), (77.25, .25, 73, 90), (77.5, .25, 76, 94), (77.75, .25, 79, 98), (78.0, .25, 81, 102), (78.25, .25, 85, 106)])

# ===========================================================================
# 78.5-82.0  Impact: massive hit, dust, aftermath
# ===========================================================================
timp_hit(78.5, 38, 127, 1.5); drum(78.5, "C", 125); drum(78.5, "X", 120); drum(78.5, "K", 127)
pad("brass", "Dm", 78.5, 1.5, "low", 108); pad("choir", "Dm", 78.5, 1.5, "low", 94)
pad("trem", "Dm", 78.5, 1.5, "high", 92)
M.note(CH["cello"][0], 38, 78.5, 1.5, 112); M.note(CH["tuba"][0], 38, 78.5, 1.5, 106)
for t, p in [(78.5, 62), (79.0, 61), (79.5, 58), (80.0, 57)]:
    M.note(CH["brass"][0], p, t, .45, 114); M.note(CH["trumpet"][0], p + 12, t, .42, 104)
    M.note(CH["timp"][0], p - 24, t, .5, 110)
roll(78.55, 80.1, 38, .08, 118, 44)
pad("slow", "Gm", 80.0, 1.1, "low", 88); pad("choir", "Gm", 80.0, 1.1, "mid", 86)
pad("slow", "A", 81.1, 0.9, "low", 84); pad("trem", "A", 81.1, 0.9, "mid", 80)
M.note(CH["cello"][0], 43, 80.0, 1.1, 98); M.note(CH["cello"][0], 45, 81.1, .9, 96)
timp_hit(80.0, 43, 108, 1.0); timp_hit(81.1, 45, 100, .8)
roll(81.0, 82.0, 45, .07, 34, 106)

# ===========================================================================
# 82.0-86.0  Second wall: triumph
# ===========================================================================
for nm, t, d in [("Dm", 82.0, 1.5), ("Bb", 83.5, 1.0), ("F", 84.5, .8), ("C", 85.3, .7)]:
    pad("str", nm, t, d, "mid", 102); pad("str", nm, t, d, "high", 84); pad("choir", nm, t, d, "mid", 92)
    pad("choir", nm, t, d, "high", 78); pad("brass", nm, t, d, "low", 94)
    bassline("cello", nm, t, d, 114); bassline("tuba", nm, t, d, 104)
    ost("cello", nm, t, d, .25, 98, "low", (0, 2, 1, 2))
    arp("harp", nm, t, d, .25, 82, "high", (0, 1, 2, 1, 0, 2, 1, 2))
    drum_pat(t, "K.S.K.S.K.S.K.S.", .25, 112)
    timp_hit(t, CHORDS[nm]["bass"], 120, .9); drum(t, "C", 108)
melody("horn", [(82.05, .45, 62, 112), (82.5, .45, 65, 108), (82.95, .5, 69, 114), (83.5, .7, 70, 114),
                (84.2, .3, 69, 106), (84.5, .55, 72, 114), (85.05, .25, 76, 112), (85.3, .6, 79, 118)])
melody("trumpet", [(82.5, .45, 74, 100), (83.0, .45, 77, 100), (83.5, .7, 77, 104), (84.2, .3, 81, 102),
                   (84.5, .5, 84, 110), (85.05, .25, 84, 108), (85.3, .6, 88, 114)])

# ===========================================================================
# 86.0-90.0  Final golden-hour reveal: D major glory
# ===========================================================================
for nm, t, d in [("D", 86.0, 1.6), ("G", 87.6, 1.2), ("A", 88.8, .5), ("D", 89.3, .7)]:
    pad("str", nm, t, d, "mid", 104); pad("str", nm, t, d, "high", 88); pad("choir", nm, t, d, "mid", 94)
    pad("choir", nm, t, d, "high", 82); pad("brass", nm, t, d, "mid", 82)
    bassline("cello", nm, t, d, 114); bassline("tuba", nm, t, d, 102)
    ost("cello", nm, t, d, .25, 96, "low", (0, 2, 1, 2))
    arp("harp", nm, t, d, .25, 84, "high", (0, 1, 2, 1, 0, 2, 1, 2))
    timp_hit(t, CHORDS[nm]["bass"], 118, .9)
    drum(t, "C", 104)
    drum_pat(t, "K...S...K.S.S...", .25, 104)
melody("trumpet", [(86.0, .55, 78, 112), (86.55, .3, 81, 106), (86.85, .3, 86, 114), (87.15, .45, 81, 106),
                   (87.6, .5, 83, 110), (88.1, .35, 86, 108), (88.45, .35, 91, 114),
                   (88.8, .45, 88, 110), (89.3, .62, 86, 112)])
melody("horn", [(86.0, 1.55, 62, 108), (87.6, 1.15, 67, 108), (88.8, .45, 69, 106), (89.3, .65, 62, 110)])
melody("choir", [(86.0, 1.5, 74, 92), (87.6, 1.1, 74, 94), (88.8, .45, 73, 92), (89.3, .65, 74, 96)])

# ===========================================================================
# 90.0-93.5  Builder hero: intimate, warm horn + harp
# ===========================================================================
pad("slow", "D", 90.0, 3.4, "mid", 62); pad("str", "D", 90.0, 3.4, "high", 54)
pad("choir", "D", 90.0, 2.0, "mid", 54)
bassline("cello", "D", 90.0, 3.35, 82)
arp("harp", "D", 90.0, 3.4, .5, 72, "mid", (0, 1, 2, 1, 0, 2, 1))
melody("horn", [(90.3, .9, 66, 88), (91.25, .55, 69, 86), (91.85, .8, 74, 92), (92.7, .65, 69, 82)])
M.note(CH["timp"][0], 50, 90.0, 1.2, 56)

# ===========================================================================
# 93.5-96.5  The question: suspense, unresolved
# ===========================================================================
M.cc(CH["str"][0], 7, 70, 93.5); M.cc(CH["choir"][0], 7, 60, 93.5)
pad("trem", "Dm", 93.5, 1.5, "mid", 76); pad("slow", "Dm", 93.5, 1.5, "low", 76)
pad("trem", "A", 95.0, 1.5, "high", 70); pad("slow", "A", 95.0, 1.5, "low", 74)
M.note(CH["tuba"][0], 38, 93.5, 1.5, 64); M.note(CH["tuba"][0], 45, 95.0, 1.5, 68)
for i, t in enumerate([93.5, 94.25, 95.0, 95.75]):
    M.note(CH["timp"][0], 38 if t < 95 else 45, t, .7, 92)
    M.note(CH["koto"][0], [62, 65, 64, 69][i], t + .25, .3, 62)
melody("horn", [(93.7, .5, 62, 84), (94.25, .5, 60, 80), (94.8, .55, 58, 82), (95.4, .55, 57, 82), (96.0, .45, 61, 78)])
roll(96.0, 96.5, 45, .0625, 30, 62)

# ===========================================================================
# 96.5-99.0  Loop: back to wood and embers, a sly unresolved cadence
# ===========================================================================
pad("slow", "Dm", 96.5, 2.45, "low", 68); pad("slow", "Dm", 96.5, 2.45, "mid", 54)
M.note(CH["tuba"][0], 38, 96.5, 2.4, 62)
for i, t in enumerate([96.5, 97.0, 97.5, 98.0, 98.5]):
    M.note(CH["koto"][0], [62, 69, 65, 69, 74][i], t, .35, 62 + (i == 4) * 10)
    M.note(CH["harp"][0], [50, 57, 53, 57, 62][i], t, .8, 60)
melody("oboe", [(96.9, .6, 65, 68), (97.6, .7, 64, 66), (98.3, .55, 62, 62)])
timp_hit(96.5, 38, 74, 1.2); timp_hit(98.2, 38, 60, 1.0)


def main():
    mid = OUT / "score.mid"
    wav = OUT / "score.wav"
    M.save(mid)
    print("wrote", mid, mid.stat().st_size)
    if not SF2.exists():
        raise SystemExit(f"missing soundfont {SF2}")
    cmd = ["fluidsynth", "-ni", "-F", str(wav), "-r", "48000", "-g", "0.75",
           "-R", "1", "-C", "1", str(SF2), str(mid)]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode != 0:
        print(r.stdout[-2000:]); raise SystemExit(r.returncode)
    print("wrote", wav, wav.stat().st_size)


if __name__ == "__main__":
    main()
