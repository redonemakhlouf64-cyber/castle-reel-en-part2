# The Castle — “What’s Your Plan?”

A 99-second, English-language cinematic reimagining of the viral castle-building reel — rebuilt from scratch as a procedural 3D voxel-inspired film in Blender.

[![Preview contact sheet](preview/latest/sheet.jpg)](https://github.com/redonemakhlouf64-cyber/castle-reel-en/releases/latest)

## Final film

| | |
|---|---|
| **Format** | 1080 × 1920 (9:16 vertical), 30 fps, 99.0 s |
| **Video** | H.264 High, yuv420p, CRF 17, BT.709, fast-start MP4 |
| **Audio** | AAC stereo 48 kHz, −14 LUFS integrated, original score + sound design + English voice-over |
| **Captions** | Burned-in English captions, gold keyword highlights, title card and end tag |
| **Release** | [v1.0 final](https://github.com/redonemakhlouf64-cyber/castle-reel-en/releases/tag/v1-0-final) |
| **Status** | Final CI run [#50096302197](https://github.com/redonemakhlouf64-cyber/castle-reel-en/actions/runs/50096302197) — all 23 jobs succeeded; 2970 frames, full decode clean, all QC checks passed |
| **SHA-256** | `2bf0d3327775afa9196cf3eda97b40b982eb07eecd99dff4d36549e21b27efda` |
| **Preview** | [`preview/latest/sheet.jpg`](preview/latest/sheet.jpg) — full-film contact sheet, one frame every 2 s |
| **QC** | [`delivery/finalize_report.json`](delivery/finalize_report.json) · [`delivery/`](delivery/) contact sheets every 20 s and full timeline |

**Verified deliverable (`v1-0-final`):** 53,612,857-byte MP4; H.264 High / yuv420p / 1080×1920 at 30 fps; 2970 decoded frames; AAC stereo 48 kHz; measured loudness −13.97 LUFS integrated, −1.50 dBTP; full decode and black/freeze scans clean (`all_checks_pass: true`). The final master passed through 23 successful CI jobs (plan, `.blend` archive, 20 parallel Cycles shards, finalize/release).

## The story

One continuous world, 28 shots, 29 narration lines. Every escalation in the original reel is kept, with the same timing rhythm and a dry, deadpan English voice-over:

1. A lone house behind a wooden palisade on a desert mesa — raise the stakes: *congratulations, you have a castle.*
2. Fire arrows turn the timber wall to charcoal, so the builder swears off wood.
3. Stone rises block by block; raiders bring long ladders, so the wall grows “stone teeth” and a parapet closes the corners.
4. Sappers dig under the wall and bring it down; the answer is a flooded moat.
5. A wheeled siege tower appears on the horizon; the wall is raised higher and rounded into corner towers.
6. A battering ram breaks the gate; down drops an iron portcullis and up comes a drawbridge.
7. The enemy settles into a blockade. Months pass — a well is dug inside the walls and a granary is filled with wheat.
8. The last card is a catapult and a boulder bigger than a cart. The reply is a second, outer wall around the first.
9. Golden hour over the finished castle, the builder on the highest tower: **“If you were the enemy… what’s your plan?”** — *tell me in the comments… and don’t forget: wood burns.*

## How it was built

Everything is original and generated in code; no Minecraft assets, trademarks, or source-reel footage are used.

- **One master Blender scene** (`scripts/world.py`, `scripts/people.py`, `scripts/shots.py`): terrain and mesa, palisade, gate, stone walls, round towers, keep, moat with water, drawbridge and portcullis, village houses, market stalls, farms and wheat, well, granary, enemy camp, battering ram, siege tower, catapult, projectiles, rubble, fire arrows, flames, smoke, embers, dust and a stylised block-figure cast with keyframed performances.
- **28 keyframed cameras with timeline markers** (`scripts/shots.py`): aerial approach, low tracks, telephoto reveals, interior POVs, overhead crane, close-up hero shots and a loop back to the charred gate beam.
- **Lighting and grade** (`scripts/voxel.py`, `scripts/shots.py`): physical sky, animated sun colour/energy through dawn, harsh midday, fire-lit dusk, moonlit blockade and golden hour; per-shot exposure opening up night scenes, practical torches, campfires, a well lantern and a granary storefront key; AgX Punchy colour management, subtle highlight fog glow, colour balance and curve grade; denoised Cycles path-tracing with motion blur.
- **Soundtrack** (`scripts/make_score.py`, `scripts/make_audio.py`): an original orchestral score composed as MIDI in pure Python, performed with the freely licensed GeneralUser GS SoundFont, layered with procedural sound design (wind, fire, arrows, hammering, wall collapses, water, rolling engines, ram impacts, portcullis, catapult and boulder) and ducked under the voice-over. Final loudness −14 LUFS / −1 dBTP.
- **Voice-over** (`scripts/make_narration.py`): 29 English lines in a cinematic neural voice, each fitted to its exact shot slot, 48 kHz.
- **Captions** (`scripts/make_captions.py`): styled ASS subtitles with keyword highlights, the full-screen title card and end tag.

## Shot list

See [`docs/STORYBOARD.md`](docs/STORYBOARD.md) for the full 28-shot table with timings, descriptions and all 29 narration/caption lines.

| Shot | Time | Beat |
|---|---:|---|
| s01 | 0.0–4.0 | Aerial dawn reveal of the lone wooden fort on the mesa |
| s02 | 4.0–7.5 | Low track along the palisade, builder at work |
| s03 | 7.5–10.5 | Fire arrows streak toward the wooden wall |
| s04 | 10.5–14.0 | The palisade burns |
| s05 | 14.0–17.5 | Stone wall rises in time-lapse |
| s06 | 17.5–21.0 | Raiders bring long ladders |
| s07 | 21.0–24.5 | Parapet defenders — hide, rise, throw, drop |
| s08 | 24.5–28.0 | Sappers dig at the wall base |
| s09 | 28.0–31.5 | The wall collapses in dust |
| s10 | 31.5–35.0 | Overhead: a moat is cut around the castle |
| s11 | 35.0–38.5 | Water floods the moat |
| s12 | 38.5–42.0 | Siege tower rolls out of the horizon haze |
| s13 | 42.0–46.0 | Wall raised higher; cranes, masons, dust |
| s14 | 46.0–49.5 | Round corner towers completed |
| s15 | 49.5–53.0 | Battering ram reaches the gate |
| s16 | 53.0–56.5 | The gate splinters — camera inside the gatehouse |
| s17 | 56.5–60.0 | Portcullis drops; drawbridge rises |
| s18 | 60.0–63.5 | Moonlit blockade and enemy camp |
| s19 | 63.5–67.5 | Months pass along the parapet |
| s20 | 67.5–71.5 | The well in the courtyard |
| s21 | 71.5–75.0 | The granary fills with wheat |
| s22 | 75.0–78.5 | Catapult releases its boulder |
| s23 | 78.5–82.0 | Impact on the wall |
| s24 | 82.0–86.0 | Second outer wall rises around the first |
| s25 | 86.0–90.0 | Golden-hour orbit of the finished castle |
| s26 | 90.0–93.5 | The builder on the highest tower |
| s27 | 93.5–96.5 | Wide castle and title card |
| s28 | 96.5–99.0 | Embers on the charred gate beam — loop |

## Repository layout

```
scripts/config.py          canonical timeline, 28 shots, 29 lines, presets
scripts/world.py           procedural world, props, FX, vaults, staging
scripts/people.py          block-figure cast and performances
scripts/shots.py           28 cameras, markers, lighting states, exposure
scripts/voxel.py           Blender helpers, materials, world, grade, compositor
scripts/render.py          build once, render stills/storyboard/shards
scripts/finalize.py        concat + captions + audio mux + QC + sheets
scripts/make_score.py      original orchestral MIDI score → WAV
scripts/make_audio.py      SFX + score + voice-over → loudness-normalised mix
scripts/make_narration.py  per-line neural English narration
scripts/make_captions.py   ASS/SRT subtitles and title treatments
captions/                  en.ass, en.srt, title_card.txt
narration/                 vo.wav, vo_timing.json
audio/                     mix.m4a, mix_report.json, score.mid
docs/STORYBOARD.md         shot + narration/caption tables
preview/latest/            latest rendered preview sheet and stills
delivery/                  final QC report and contact sheets
.github/workflows/         stills, voice-over, sharded final render
```

## Reproducing

- **Preview stills:** dispatch `Stills and storyboard` (`mode=stills`, `preset=preview`, `spec=s01:2.0,s04:12.0,...`). It builds the master scene, renders stills, makes a contact sheet and publishes it to `preview/latest`.
- **Storyboard:** dispatch the same workflow with `mode=storyboard`.
- **Final film:** dispatch `Render castle reel (sharded Cycles)` with `preset=final`, `shards=20`, `save_blend=true`, `release=true`. A plan job creates the frame matrix, 20 parallel jobs render contiguous frame ranges with Cycles, then `finalize.py` collects the 2970 PNG frames, burns captions, muxes the audio, runs QC and publishes the MP4 plus QC sheets to the release.

Presets: `preview` 540×960 / 6 spp, `standard` 720×1280 / 12 spp, `final` 1080×1920 / 20 spp (delivery), `4k` 2160×3840 / 16 spp.

## Credits and licences

- Concept and story structure: English-language reimagining of the viral “building a castle from scratch” reel format; all 3D geometry, animation, voice script, music and sound are original.
- Score rendering: [GeneralUser GS](https://github.com/mrbumpy409/GeneralUser-GS) SoundFont (included under its own licence, not committed to this repository; downloaded automatically by the audio job).
- Fonts: DejaVu Sans / DejaVu Serif (Bitstream Vera licence).
- Built with [Blender](https://www.blender.org/) Cycles, FFmpeg, FluidSynth, edge-tts.
