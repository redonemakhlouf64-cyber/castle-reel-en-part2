# Part 2 pre-production report — continuity audit and production plan

## 1. Part 1 audit

**Deliverable inspected:** `v1-0-final` release master (53,612,857 bytes, 1080×1920, 30 fps, 99.0 s, 2970 frames, SHA-256 `2bf0d332…27efda`), full-timeline contact sheets, caption spot-check sheet, source scripts, timeline/config, and final QC report.

### Story and world established by Part 1
- A lone wooden fort on a desert mesa escalates through fire arrows, stone walls, ladders, undermining, a flooded moat, a siege tower, a battering ram, portcullis/drawbridge, blockade, well/granary, catapult, outer wall, and a final golden-hour reveal.
- One continuous procedural 3D location: square castle footprint, four corner towers, gatehouse on the south wall, keep on the north side, moat/water ring, outer ward with village/market/farmland, enemy camp to the south, palms and mesa mesa cliffs around it.
- Visual identity: voxel-inspired block construction, flat warm sandstone/wood palette, red/teal/gold accents, simplified block figures with readable silhouettes, stylised low-poly flames/smoke/water, AgX Punchy grade with subtle fog glow, English captions and deadpan narration, original orchestral score and layered sound design.

### What worked and should be preserved
- Single master scene and camera coverage give strong spatial continuity.
- Warm sandstone versus cool water/night contrast; red banners and teal builder accent read immediately.
- Clear cause-and-effect escalation, regular narration rhythm, and recurring overhead/telephoto/hero angles.
- Pure-Python procedural structure, deterministic seeding, sharded Cycles rendering, automated finalize/QC, and GitHub release workflow.
- Stylised block people are coherent with the world; Part 2 should keep that identity while adding facial readability, correct limb/eye/nose/mouth geometry, helmets/armor layers, and clearer poses rather than switching to incompatible realism.

### Lessons / defects not to repeat
- Part 1's compositor vignette produced an oval artifact and was removed; keep the clean grade chain.
- Contact sheet generation originally truncated at 60 s; Part 2 generator must cover the entire 90 s.
- Several shots had floating/embedded figures or prop obstructions during preview; validate camera and actor placement before render.
- Part 1 had limited weather, small crowds, and no sustained rain/wet-surface treatment. Part 2 makes winter rain, wet stone, mud, wind, lightning, and a living courtyard first-class systems.
- Narration timing must be checked against the actual shot boundaries; every line starts and ends inside its intended shot.

### Continuity rules for Part 2
- Same castle location and architecture, now damaged by the Part 1 attack and rebuilt/reinforced through Part 2.
- Time advances: aftermath in cold winter dawn → work through grey day → worsening winter storm → night attack → warm lantern-lit interior → final wide storm reveal.
- Palette: wet basalt/dark sandstone and cold slate blue/teal rain/sky, with firelight amber, torch orange, and red/gold banners as warm accents. No purple gradient/glow, no drifting style.
- Reuse Part 1 primitives/material vocabulary and block-figure language; new assets are separate under `castle_reel_en_part2`, leaving Part 1 untouched.
- End on the completed winter stronghold and an explicit Part 3 hook.

## 2. Part 2 production architecture

- **Runtime/format:** 90.0 s, 2700 frames, 30 fps, 1080×1920 (9:16), Cycles, AgX Punchy; final 20 samples.
- **Project:** `castle_reel_en_part2` (separate repository/working tree); no Part 1 files modified.
- **World:** new `world2.py` on the Part 1 geography: static castle base + damaged gap/rubble, animated rebuild patches, repaired/raised towers, gate reinforcement, scaffolding/cranes, elevated platforms, barricades, tents, stable, livestock, provisions, well, torches/braziers, banners/flags, storm sky/clouds/lightning, rain curtains, puddles/splashes.
- **Cast:** new `people2.py` block-figure rigs with readable faces (eye whites/pupils, brows, nose, mouth, ears), improved anatomy and armor layers. Exactly **150 soldier instances** in controlled groups plus workers/survivors, commanders, guards, courtyard residents, horses, cow, and chickens. Soldier count is exported to a manifest and asserted by tests.
- **Cameras:** 21 motivated setups — establishing aerial, slow tracking, low-angle hero, close-up faces/armor/work, crane, telephoto arrival, gate POV, overhead courtyard, impact/reaction coverage, final pull-back; no camera through geometry and no excessive shake.
- **Animation:** real keyed motion — carrying/hammering/hoisting/placing stones, installing metal reinforcement, erecting barricades, raising launchers, marching formations and entering the gate, guards taking posts, serving food, cooking, pouring water, animal head/tail/peck cycles, wind-driven flags, projectile launch/arc/impact, falling debris/dust, rain, lightning, smoke.
- **Audio:** original orchestral score written for Part 2's acts (`make_score2.py`), newly synthesized and synchronized SFX (`make_audio2.py`: heavy rain, wind, thunder, footsteps, armor, hammering, chain/hoist, supplies, horses/cow/chickens, launcher release, stone impacts, fire, defensive volley), 14-line English narration, captions, −14 LUFS master.
- **QC:** pure-Python plan/scene tests; dense stills/storyboard previews; full-frame finalize checks (decode clean, fps/count/duration, audio, black/freeze); full-timeline contact sheets every 2 s plus 20 s sections and caption spot-check; automated visual inspection of every shot at multiple timestamps by the production agent; issue log with repairs; release only after all critical checks pass.

## 3. Quality gates before release

1. Tests pass: soldier count == 150, 2700 frames, 90.0 s, no overlapping timeline gaps, preset checks.
2. Scene audit prints soldier instance count from built scene and exports manifest.
3. Every shot inspected on storyboard and targeted stills; defects repaired and re-inspected.
4. Final CI: all jobs success, MP4 downloaded and SHA-256 matched, full decode clean, all checks true.
5. Contact sheets and report exist in the release; README and production report reflect actual measured numbers only.

## 4. Issue / repair log

| ID | Shot | Detection | Severity | Cause | Repair | Re-check |
|---|---|---|---|---|---|---|
| P2-000 | all | Pre-production | — | Part 1 contact sheet truncated at 60 s | Part 2 finalizer uses 8×7 whole-timeline overview and five 20 s sections | pending |
