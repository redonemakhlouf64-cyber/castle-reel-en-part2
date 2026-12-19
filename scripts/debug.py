import bpy, sys, time
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import voxel as V, world, people, shots, config

sc=V.reset_scene(); V.setup_render(sc,540,960,4); sc.frame_start=1; sc.frame_end=config.TOTAL_FRAMES
w=world.build_world(); cast=people.build_cast(); cams=shots.build_cameras(sc); shots.animate_environment(w); V.procedural_grade(sc)
print("BUILD OK objects",len(bpy.data.objects),"cast",len(cast))
for f in [1,61,200,426,500,600,900,1300,1600,2000,2500,2700,2970]:
    sc.frame_set(f)
    names=["inner_wall_L00","inner_wall_L15","inner_merlons","inner_upper_L00","outer_wall_L00","keep","palisade","gate_leaf","portcullis"]
    vals=[]
    for n in names:
        ob=bpy.data.objects.get(n)
        if ob: vals.append(f"{n}:{ob.scale.z:.4f}")
    print("FRAME",f,"|"," ".join(vals))
    ch=bpy.data.objects.get("inner_wall_s_0_-12_-12")
    if ch:
        m=ch.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world
        print("  child inner wall scale",tuple(round(x,3) for x in m.to_scale()))
    print("  cam",shots.camera_for_frame(cams).name)
