"""Single source of truth for The Winter Fortress — Part 2.

Pure Python (no bpy) so tests, narration, captions, score, audio and finalize
can all import the same timeline on any host.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FPS = 30
WIDTH = 1080
HEIGHT = 1920
DURATION_S = 90.0
TOTAL_FRAMES = 2700
SOLDIER_COUNT = 150
PART = 2
SLUG = "castle-reel-en-part2"
TITLE = "The Winter Fortress — Castle Reel Part 2"

SHOT_DEFS = [
    ("s01", "aftermath_wide",      0.0,  4.5, "Winter dawn aerial orbit over the rain-soaked damaged castle, moat and dark cloud deck."),
    ("s02", "ruins_rain",          4.5,  9.0, "Low track past the breached wall and rubble to survivors inspecting water running through cracks."),
    ("s03", "rebuilding_lift",     9.0, 13.5, "Survivors carry stone blocks and timber while a wooden hoist lifts a block to the wall."),
    ("s04", "wall_repair",        13.5, 18.0, "Low crane rising alongside the repair gap as new stone courses are fitted and hammered into place."),
    ("s05", "tower_work",         18.0, 22.5, "Orbit around scaffolded corner tower as masons hammer, lift blocks and complete the parapet."),
    ("s06", "gate_reinforce",     22.5, 27.0, "Push-in on gatehouse: workers bolt iron bands, stack timber barricades and raise a defensive platform."),
    ("s07", "storm_flags",        27.0, 31.5, "Low storm angle across battlements: streaming flags, swaying pines, rain curtains, splashes and lightning."),
    ("s08", "lightning_wide",     31.5, 36.0, "High wide as lightning reveals the repaired stronghold in the storm; distant banners appear."),
    ("s09", "column_horizon",     36.0, 40.5, "Telephoto arrival: organized armored foot column with unit banners and group commanders crosses the wet plain."),
    ("s10", "column_road",        40.5, 45.0, "Low tracking close-medium on armored faces, shields, spears and ammo crates marching through mud."),
    ("s11", "gate_arrival",       45.0, 49.5, "Gatehouse side-on POV: soldier groups march through the gate as guards and commander wave them in."),
    ("s12", "formation",          49.5, 53.5, "Elevated courtyard crane over orderly soldier blocks, commanders directing, supplies stacked."),
    ("s13", "battlements",        53.5, 57.5, "Low-to-high crane over occupied battlements, guards and launchers wheeled into firing position."),
    ("s14", "defenses_supplies",  57.5, 61.5, "Dolly along torch-lit wall walk as supplies are carried, barricades set and launcher loaded."),
    ("s15", "launcher_fires",     61.5, 65.5, "Whipped tracking across the storm sky as the enemy stone arcs through the rain toward the outer wall."),
    ("s16", "stone_impact",       65.5, 69.5, "Large stone strikes the outer wall: dust, fragments, sparks and smoke; soldiers duck and react."),
    ("s17", "defenders_answer",   69.5, 73.0, "Defenders respond: launcher arm snaps forward, fire braziers flare, soldiers signal along the wall."),
    ("s18", "courtyard_life",     73.0, 77.5, "Warm courtyard dolly past neat tents and resting soldiers to horses, cow and pecking chickens."),
    ("s19", "provisions_well",    77.5, 82.0, "Close track over food baskets and sacks to clean water poured at the well and a cooking fire."),
    ("s20", "storm_wall",         82.0, 86.0, "Hero crane over storm-lashed battlements: soldiers on watch, streaming flags, torches and smoke."),
    ("s21", "final_pullback",     86.0, 90.0, "Slow epic pull-back and rise revealing the whole living fortified stronghold under lightning."),
]

LINES = [
    {"id": 1,  "start": 0.25,  "end": 3.9,  "text": "The siege was over. The castle... was not.",
     "caption": "The siege was over.\nThe castle... was not."},
    {"id": 2,  "start": 4.7,   "end": 8.7,  "text": "Rain fell on the broken walls. And the survivors took a long look at what was left.",
     "caption": "Rain fell on the broken walls.\nAnd the survivors took a long look\nat what was left."},
    {"id": 3,  "start": 9.3,   "end": 12.9, "text": "Then they started again. Stone by stone.",
     "caption": "Then they started again.\nStone by stone."},
    {"id": 4,  "start": 14.0,  "end": 17.5, "text": "Not the same castle. Stronger.",
     "caption": "Not the same castle. Stronger."},
    {"id": 5,  "start": 24.0,  "end": 26.7, "text": "Winter came with a storm no wall could ignore.",
     "caption": "Winter came with a storm\nno wall could ignore."},
    {"id": 6,  "start": 32.2,  "end": 35.5, "text": "And through the rain... banners.",
     "caption": "And through the rain... banners."},
    {"id": 7,  "start": 36.3,  "end": 40.1, "text": "One hundred and fifty soldiers. Armored. Organized. Ready.",
     "caption": "One hundred and fifty soldiers.\nArmored. Organized. Ready."},
    {"id": 8,  "start": 45.4,  "end": 49.0, "text": "They didn't come to raid. They came to hold the fortress.",
     "caption": "They didn't come to raid.\nThey came to hold the fortress."},
    {"id": 9,  "start": 53.8,  "end": 57.2, "text": "Every wall. Every tower. Every gate.",
     "caption": "Every wall. Every tower.\nEvery gate."},
    {"id": 10, "start": 61.8,  "end": 65.1, "text": "The enemy struck first.",
     "caption": "The enemy struck first."},
    {"id": 11, "start": 66.0,  "end": 69.0, "text": "The answer came back in fire.",
     "caption": "The answer came back in fire."},
    {"id": 12, "start": 73.3,  "end": 77.0, "text": "Inside the walls, life went on.",
     "caption": "Inside the walls, life went on."},
    {"id": 13, "start": 82.2,  "end": 85.4, "text": "And when the storm returned...",
     "caption": "And when the storm returned..."},
    {"id": 14, "start": 86.3,  "end": 89.2, "text": "the fortress was ready.",
     "caption": "the fortress was ready."},
]

SHOTS = []
for _i, (_id, _slug, _t0, _t1, _desc) in enumerate(SHOT_DEFS):
    _f0, _f1 = int(round(_t0 * FPS)), int(round(_t1 * FPS))
    SHOTS.append({"index": _i + 1, "id": _id, "slug": _slug, "start_s": _t0, "end_s": _t1,
                  "start_frame": _f0, "end_frame": _f1, "frames": _f1 - _f0,
                  "description": _desc})
assert SHOTS[0]["start_frame"] == 0
assert SHOTS[-1]["end_frame"] == TOTAL_FRAMES
for _a, _b in zip(SHOTS, SHOTS[1:]):
    assert _a["end_frame"] == _b["start_frame"], (_a["id"], _b["id"])
SHOT_BY_ID = {s["id"]: s for s in SHOTS}
SHOT_BY_SLUG = {s["slug"]: s for s in SHOTS}


def shot_at_global_frame(global_frame: int) -> dict:
    f = global_frame % TOTAL_FRAMES
    for s in SHOTS:
        if s["start_frame"] <= f < s["end_frame"]:
            return s
    return SHOTS[-1]


def render_plan(preset: str = "final") -> dict:
    presets = {
        "preview": {"width": 540, "height": 960, "samples": 6},
        "standard": {"width": 1080, "height": 1920, "samples": 16},
        "final": {"width": 1080, "height": 1920, "samples": 20},
        "4k": {"width": 2160, "height": 3840, "samples": 24},
    }
    p = presets[preset]
    return {"width": p["width"], "height": p["height"], "samples": p["samples"],
            "fps": FPS, "frame_count": TOTAL_FRAMES, "duration_seconds": DURATION_S,
            "preset": preset, "shots": SHOTS, "lines": LINES,
            "soldier_count": SOLDIER_COUNT}


def save_json(path, data) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
