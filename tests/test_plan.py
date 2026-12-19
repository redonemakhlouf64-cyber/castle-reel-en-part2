import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import config


class TestPlan(unittest.TestCase):
    def test_totals_and_presets(self):
        p = config.render_plan("final")
        self.assertEqual((p["width"], p["height"]), (1080, 1920))
        self.assertEqual(p["fps"], 30)
        self.assertEqual(p["frame_count"], 2700)
        self.assertEqual(p["duration_seconds"], 90.0)
        self.assertEqual(p["soldier_count"], 150)
        self.assertEqual(len(p["shots"]), 21)
        self.assertEqual(len(p["lines"]), 14)
        self.assertEqual(config.render_plan("preview")["samples"], 6)
        self.assertEqual(config.render_plan("final")["samples"], 20)

    def test_contiguous_shots(self):
        s = config.SHOTS
        self.assertEqual(s[0]["start_frame"], 0)
        self.assertEqual(s[-1]["end_frame"], 2700)
        self.assertEqual(sum(x["frames"] for x in s), 2700)
        for a, b in zip(s, s[1:]):
            self.assertEqual(a["end_frame"], b["start_frame"])
            self.assertEqual(a["end_s"], b["start_s"])
        # every shot in the 9:16 film is at least 3 seconds (no accidental flashes)
        self.assertTrue(all(x["frames"] >= 90 for x in s))

    def test_lines_fall_inside_their_shots(self):
        for line in config.LINES:
            self.assertTrue(0 <= line["start"] < line["end"] <= 90)
            containing = [s for s in config.SHOTS if s["start_s"] <= line["start"] < s["end_s"]]
            self.assertEqual(len(containing), 1)
            self.assertLessEqual(line["end"], containing[0]["end_s"] + .01, line["id"])
            self.assertLessEqual(max(len(x) for x in line["caption"].split("\n")), 36, line["id"])

    def test_story_required_beats_present(self):
        text = " ".join(l["text"] for l in config.LINES).lower()
        for phrase in ["hundred and fifty soldiers", "stone by stone", "winter", "storm", "fortress", "fire"]:
            self.assertIn(phrase, text)
        slugs = {s["slug"] for s in config.SHOTS}
        for slug in ["aftermath_wide", "wall_repair", "tower_work", "gate_reinforce", "storm_flags",
                     "column_horizon", "gate_arrival", "formation", "battlements", "launcher_fires",
                     "stone_impact", "defenders_answer", "courtyard_life", "provisions_well", "final_pullback"]:
            self.assertIn(slug, slugs)

    def test_soldier_manifest(self):
        p = ROOT / "delivery" / "soldier_manifest.json"
        if not p.exists():
            self.skipTest("manifest produced by the Blender scene build")
        d = json.loads(p.read_text())
        self.assertEqual(d["soldier_count"], 150)
        self.assertEqual(d["expected"], 150)
        self.assertEqual(len(d["soldiers"]), 150)
        self.assertEqual(len(d["live_soldier_roots"]), 150)
        self.assertEqual(len({x["name"] for x in d["soldiers"]}), 150)
        self.assertEqual(sorted(x["index"] for x in d["soldiers"]), list(range(150)))
        self.assertTrue(all(r.startswith("soldier_") and r.endswith("_root") for r in d["live_soldier_roots"]))


if __name__ == "__main__":
    unittest.main()
