"""CI diagnostic for Part 2: build scene, evaluate every shot, report key states."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import config
import render
import shots2

sc, cams, w, cast = render._build("preview")
for c in bpy.data.collections:
    print(f"[coll] {c.name} objects={len(c.objects)} hide_render={c.hide_render}")
print(f"[counts] total={len(sc.objects)} meshes={sum(1 for o in sc.objects if o.type=='MESH')} "
      f"lights={sum(1 for o in sc.objects if o.type=='LIGHT')} cams={len(cams)} "
      f"humans={len(cast['humans'])} soldiers={len(cast['soldiers'])} workers={len(cast['workers'])} "
      f"animals={len(cast['animals'])}")
print(f"[timeline] frames={sc.frame_start}-{sc.frame_end} fps={sc.render.fps} "
      f"markers={len(sc.timeline_markers)} soldier_prop={sc.get('soldier_count')}")
keynames = ["incoming_stone", "incoming_trail_0", "outgoing_stone", "impact_debris_0", "impact_dust_0",
            "hoist_block", "well_bucket", "water_pour", "rain_sheet_a", "enemy_engine", "def_launcher",
            "tower_nw_cap", "gate_gallery", "barricade_4", "flag_0_strip_0"]
for t in [2.0, 6.5, 11.0, 15.5, 20.0, 25.0, 29.0, 33.5, 38.0, 42.5, 47.0, 51.5, 55.0, 59.5,
          63.5, 65.8, 67.0, 71.5, 75.5, 80.0, 84.0, 88.5]:
    gf = int(round(t * config.FPS))
    sc.frame_set(gf + 1)
    sc.camera = shots2.camera_for_frame(cams)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    cam = sc.camera
    print(f"[frame] t={t:5.1f} gf={gf} cam={cam.name} loc={tuple(round(v,2) for v in cam.matrix_world.translation)}")
    # count visible/on-screen soldier roots as a coarse framing check
    onscreen = 0
    for p in cast["soldiers"]:
        eo = p["root"].evaluated_get(dg)
        if eo.scale.x < 0.05:
            continue
        v = world_to_camera_view(sc, cam, eo.matrix_world.translation + Vector((0, 0, 1.0)))
        if v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1:
            onscreen += 1
    print(f"        soldiers_on_screen_center={onscreen}")
    for nm in keynames:
        ob = bpy.data.objects.get(nm)
        if ob is None:
            print(f"        {nm}=MISSING"); continue
        eo = ob.evaluated_get(dg)
        print(f"        {nm} scale=({eo.scale.x:.3f},{eo.scale.y:.3f},{eo.scale.z:.3f}) "
              f"loc=({eo.matrix_world.translation.x:.2f},{eo.matrix_world.translation.y:.2f},{eo.matrix_world.translation.z:.2f})")
# check all camera keyframes and drivers are evaluable
bad = []
for ob in sc.objects:
    if ob.animation_data:
        for d in ob.animation_data.drivers:
            if not d.driver.is_valid:
                bad.append((ob.name, d.data_path, d.array_index))
print(f"[drivers] invalid={len(bad)} sample={bad[:12]}")
