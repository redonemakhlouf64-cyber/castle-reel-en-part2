"""Camera coverage, lighting timeline and timeline markers for the 99 s film."""
from __future__ import annotations

import math
import random

import bpy

import voxel as V
from mathutils import Vector
from voxel import camera, key_camera, aim
from world import F

D = math.radians


def _mark(scene, shot, cam):
    m = scene.timeline_markers.new(f"{shot['id']}_{shot['slug']}", frame=shot["start_frame"] + 1)
    m.camera = cam


def _bezier(cam):
    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"


def _sha(cam, t0, t1, amp=.05, step=2):
    """Add a tiny handheld/impact shake to the camera around t0..t1."""
    rnd = random.Random(int(t0 * 1000))
    fcs = {}
    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            if fc.data_path == "location":
                fcs[fc.array_index] = fc
    for f in range(F(t0), F(t1) + 1, step):
        base = Vector((fcs[i].evaluate(f) if i in fcs else cam.location[i] for i in range(3)))
        cam.location = base + Vector((rnd.uniform(-amp, amp), rnd.uniform(-amp, amp),
                                      rnd.uniform(-amp, amp) * .6))
        cam.keyframe_insert("location", frame=f)


def build_cameras(scene):
    import config
    cams = {}

    def make(sid, keys, shake=None):
        t0, loc0, tgt0, lens0 = keys[0]
        c = camera(f"cam_{sid}", loc0, tgt0, lens0)
        for t, loc, tgt, lens in keys:
            key_camera(c, F(t), loc, tgt, lens)
        _bezier(c)
        if shake:
            _sha(c, *shake)
        cams[sid] = c
        return c

    # 01 aerial dawn: whole mesa, lone wooden fort, enemy still far away
    make("s01", [(0, (46, -68, 27), (0, -1, 5.5), 33),
                 (2, (28, -43, 17), (0, -5, 5.0), 35),
                 (4, (14, -29, 8.2), (0, -8, 4.2), 37)])
    # 02 low track along the palisade, raised enough to see the workers inside
    make("s02", [(4, (15, -21, 4.8), (0, -7, 3.0), 30),
                 (5.8, (6, -20.5, 4.6), (0, -7, 2.9), 32),
                 (7.5, (-5, -19.5, 4.4), (0, -7, 3.0), 34)])
    # 03 fire arrows: side-on tracking with the raider line and palisade both in play
    make("s03", [(7.5, (11, -32, 4.2), (0, -18, 3.2), 34),
                 (9.0, (8, -31, 3.8), (-1, -17, 3.2), 36),
                 (10.5, (4, -29, 3.5), (-1, -16, 3.3), 40)])
    # 04 palisade burns: slightly higher so silhouettes read above the flames
    make("s04", [(10.5, (12, -26, 3.6), (1.5, -9, 3.7), 34),
                 (12.2, (9.5, -24.5, 4.2), (0.5, -9, 4.0), 37),
                 (14.0, (7, -22.5, 4.8), (0, -9, 4.2), 40)])
    # 05 stone wall rises, crane up (clear of the western palms)
    make("s05", [(14.0, (-30, -35, 2.6), (-7, -12, 5.5), 28),
                 (15.8, (-24, -33, 6.8), (-5, -12, 7.0), 28),
                 (17.5, (-19, -30, 12.5), (-4, -12, 8.0), 30)])
    # 06 long ladders
    make("s06", [(17.5, (-18, -27, 1.4), (0, -12, 6.0), 28),
                 (19.2, (-12, -25, 2.8), (-2, -12, 7.0), 30),
                 (21.0, (-7, -23, 4.6), (0, -12, 7.4), 32)])
    # 07 stone teeth / close combat on the parapet
    make("s07", [(21.0, (8.6, -16.8, 10.6), (0.0, -12.0, 9.3), 52),
                 (22.6, (4.5, -16.2, 10.7), (-0.4, -12.2, 9.3), 58),
                 (24.5, (-2.5, -16.8, 10.8), (-2.2, -12.4, 9.4), 62)])
    # 08 sapping at the base
    make("s08", [(24.5, (-12, -21, 1.0), (-4, -12, 1.2), 32),
                 (26.4, (-8, -18, 1.0), (-3, -12, 1.0), 40),
                 (28.0, (-6, -16, 0.9), (-2.5, -12, 0.9), 50)])
    # 09 collapse (straight from the south, clear of the palm cluster)
    c = make("s09", [(28.0, (-17, -37, 3.8), (-4, -12, 4.2), 28),
                     (29.6, (-12, -33, 4.5), (-4, -12, 4.5), 30),
                     (31.5, (-7, -29, 5.2), (-4, -12, 4.8), 35)],
             shake=(29.3, 30.5, .14, 2))
    # 10 moat overhead
    make("s10", [(31.5, (44, -44, 48), (0, 0, 0), 35),
                 (33.2, (34, -34, 40), (0, 0, 0), 35),
                 (35.0, (26, -26, 34), (0, 0, 0), 38)])
    # 11 water fills the moat: skimming low along the east channel, castle on
    # the left bank, outer ward on the right (clear of houses/stalls)
    make("s11", [(35.0, (15.6, -12.6, 1.7), (15.4, 4, -0.5), 30),
                 (36.6, (15.6, -10.4, 1.45), (15.3, 8, -0.45), 34),
                 (38.5, (15.6, -8.0, 1.2), (15.2, 12, -0.4), 38)])
    # 12 siege tower on the horizon: long-lens compression from far south
    make("s12", [(38.5, (16, -96, 8.2), (-4, -40, 8.2), 40),
                 (40.2, (10, -89, 8.4), (-4, -36, 8.6), 43),
                 (42.0, (5, -82, 8.8), (-4, -32, 9.0), 48)])
    # 13 raise the wall
    make("s13", [(42.0, (-40, -44, 5.0), (0, -12, 9.0), 28),
                 (44.0, (-36, -40, 14.0), (0, -12, 9.5), 28),
                 (46.0, (-30, -34, 26.0), (0, -12, 10.0), 30)])
    # 14 round the corners
    make("s14", [(46.0, (-30, -34, 14.5), (-12, -12, 12.2), 42),
                 (47.6, (-25, -29, 15.2), (-12.5, -12, 12.6), 46),
                 (49.5, (-18, -25, 16.0), (-11.5, -11.5, 12.5), 52)])
    # 15 ram arrives: behind the rolling ram so it leads into the gate
    make("s15", [(49.5, (11, -35, 2.4), (0, -22, 3.0), 30),
                 (51.4, (7.5, -30, 2.7), (0, -19, 2.9), 33),
                 (53.0, (5.0, -26.5, 3.0), (0, -16.5, 3.1), 36)])
    # 16 gate breaks, from inside
    make("s16", [(53.0, (3.9, -4.6, 5.3), (-0.3, -16.0, 3.0), 30),
                 (54.4, (4.2, -6.0, 5.6), (-0.2, -16.5, 3.2), 34),
                 (56.5, (4.5, -7.6, 5.9), (0, -17.2, 3.4), 38)],
         shake=(53.3, 55.2, .11, 2))
    # 17 portcullis drops / drawbridge rises, seen from inside the gatehouse
    make("s17", [(56.5, (2.2, -4.6, 3.0), (0, -11.7, 3.0), 24),
                 (58.2, (1.0, -4.9, 2.8), (0, -11.7, 2.7), 27),
                 (60.0, (0.0, -5.2, 2.6), (0, -11.7, 2.5), 30)])
    # 18 blockade: from behind the enemy camp, fires in the foreground and
    # the torch-lit castle waiting on the horizon.
    make("s18", [(60.0, (5, -69, 12.5), (0, -30, 5.0), 24),
                 (61.8, (2, -66, 11.8), (0, -28, 5.3), 26),
                 (63.5, (-2, -63, 11.2), (0, -26, 5.6), 28)])
    # 19 months pass: lateral dolly along the northern parapet, guards on watch
    make("s19", [(63.5, (-12, 22, 23.0), (-6, 12, 10.6), 26),
                 (65.5, (0, 21, 23.5), (0, 12, 10.5), 28),
                 (67.5, (12, 22, 23.0), (6, 12, 10.6), 30)])
    # 20 well
    make("s20", [(67.5, (1.0, -9.4, 2.9), (7.8, -4.0, 1.2), 38),
                 (69.4, (3.4, -8.4, 2.6), (7.8, -4.0, 1.4), 42),
                 (71.5, (5.2, -7.2, 2.2), (7.8, -4.0, 1.6), 46)])
    # 21 granary: three-quarter view of the golden sacks under the store canopy
    make("s21", [(71.5, (1.2, -9.8, 2.7), (-4.9, -4.9, 1.55), 30),
                 (73.2, (0.0, -9.3, 2.6), (-5.0, -5.0, 1.55), 33),
                 (75.0, (-1.0, -8.8, 2.5), (-5.1, -5.1, 1.6), 36)])
    # 22 catapult
    make("s22", [(75.0, (-33, -49, 2.8), (-19, -38, 5.0), 28),
                 (76.2, (-31, -47.5, 3.0), (-19, -37.5, 5.8), 30),
                 (78.5, (-27, -45, 3.6), (-18, -36.5, 7.5), 32)])
    # 23 impact (south approach, clear of palms)
    make("s23", [(78.5, (-20, -33, 4.3), (-5, -12, 5.6), 28),
                 (79.7, (-16, -28, 4.9), (-5, -12, 5.4), 30),
                 (82.0, (-11, -23, 5.5), (-5, -12, 5.2), 35)],
         shake=(79.1, 80.3, .13, 2))
    # 24 second wall
    make("s24", [(82.0, (-66, -66, 38), (0, 0, 5.0), 28),
                 (84.0, (-58, -58, 46), (0, 0, 5.0), 30),
                 (86.0, (-50, -52, 52), (0, 0, 6.0), 35)])
    # 25 final golden-hour orbit
    make("s25", [(86.0, (76, -86, 42), (0, 0, 5.0), 30),
                 (88.0, (64, -72, 36), (0, 0, 5.0), 30),
                 (90.0, (52, -60, 30), (0, 0, 5.0), 30)])
    # 26 builder hero
    make("s26", [(90.0, (-3.4, -3.6, 17.0), (0, 9.3, 16.9), 88),
                 (92.0, (-3.1, -2.8, 17.1), (0, 9.3, 16.9), 92),
                 (93.5, (-2.8, -2.0, 17.2), (0, 9.3, 16.95), 97)])
    # 27 the question
    make("s27", [(93.5, (0, -100, 38), (0, 0, 7.0), 34),
                 (95.0, (0, -91, 35), (0, 0, 7.0), 33),
                 (96.5, (0, -84, 32), (0, 0, 7.0), 32)])
    # 28 loop: close on the charred beam (aim at the timber, not above it),
    # with the surviving ember pulsing in frame as we creep in.
    make("s28", [(96.5, (9.4, -6.5, 2.55), (6.2, -10.35, 1.22), 50),
                 (98.0, (8.2, -7.5, 2.12), (6.22, -10.3, 1.26), 62),
                 (99.0, (7.3, -8.2, 1.88), (6.28, -10.2, 1.32), 70)])

    for shot in config.SHOTS:
        _mark(scene, shot, cams[shot["id"]])
    scene.camera = cams["s01"]
    return cams


def animate_environment(world):
    sky = world["sky"]
    bg = world["bg"]
    sun = world["lights"]["sun"]
    # key lighting states at the cuts.  Values are (time, elevation, azimuth, energy, colour, bg)
    states = [
        (0.0, 16, 30, 3.0, (1.0, .76, .55), .30),
        (4.0, 20, 36, 3.0, (1.0, .80, .60), .30),
        (7.5, 30, 42, 3.1, (1.0, .86, .70), .31),
        (10.4, 30, 42, 3.0, (1.0, .84, .66), .30),
        (10.5, -6, 60, .14, (.55, .62, 1.0), .10),
        (13.95, -6, 60, .14, (.55, .62, 1.0), .10),
        (14.0, 36, -15, 3.1, (1.0, .86, .70), .30),
        (17.5, 40, -10, 3.2, (1.0, .88, .74), .31),
        (31.5, 60, 30, 3.4, (1.0, .96, .88), .31),
        (38.5, 44, 25, 3.0, (1.0, .84, .64), .30),
        (42.0, 36, 20, 2.9, (1.0, .82, .62), .29),
        (46.0, 32, 28, 2.8, (1.0, .80, .58), .28),
        (49.5, 24, 35, 2.6, (1.0, .72, .46), .28),
        (53.0, 12, 35, 1.6, (1.0, .58, .36), .24),
        (56.5, 6, 35, 1.0, (1.0, .46, .26), .20),
        (59.98, 6, 35, 1.0, (1.0, .46, .26), .20),
        (60.0, -10, 145, 1.9, (.48, .64, 1.0), .16),
        (67.5, -13, 160, 1.7, (.42, .56, 1.0), .15),
        (71.4, -13, 160, 1.7, (.42, .56, 1.0), .15),
        (71.5, 8, 15, 2.0, (1.0, .68, .44), .28),
        (75.0, 22, -30, 2.6, (1.0, .82, .62), .28),
        (79.5, 38, -25, 3.1, (1.0, .90, .74), .30),
        (82.0, 46, -20, 3.4, (1.0, .96, .86), .31),
        (86.0, 14, 45, 3.6, (1.0, .72, .42), .30),
        (90.0, 10, 50, 3.2, (1.0, .58, .32), .28),
        (93.5, 8, 52, 2.5, (1.0, .55, .30), .26),
        (96.5, 7, 55, 2.1, (.98, .58, .35), .24),
        (99.0, 7, 55, 2.0, (.98, .58, .35), .24),
    ]
    for t, elev, az, energy, color, strength in states:
        f = F(t)
        sky.sun_elevation = D(elev)
        sky.sun_rotation = D(az)
        sky.keyframe_insert("sun_elevation", frame=f)
        sky.keyframe_insert("sun_rotation", frame=f)
        sun.data.energy = energy
        sun.data.color = color
        sun.data.keyframe_insert("energy", frame=f)
        sun.data.keyframe_insert("color", frame=f)
        # At night the key light is the moon: keep it above the horizon even
        # though the sky dome itself is keyed below the horizon.
        light_elev = elev if elev >= 8 else (36 if elev < 0 else 12)
        sun.rotation_euler = (D(90 - light_elev), 0, D(az))
        sun.keyframe_insert("rotation_euler", frame=f)
        bg.inputs["Strength"].default_value = strength
        bg.inputs["Strength"].keyframe_insert("default_value", frame=f)

    # per-shot exposure: open up the moonlit night and final dusk
    cuts = [(0.0, -.55), (10.5, -.15), (14.0, -.55), (49.5, -.50), (53.0, -.12),
            (56.5, .12), (60.0, 1.90), (67.5, 1.95), (71.5, -.05), (75.0, -.55),
            (82.0, -.55), (86.0, -.55), (90.0, -.45), (93.5, -.25), (96.5, -.35)]
    scene = bpy.context.scene
    prev = cuts[0][1]
    for t, val in cuts:
        if t > 0:
            scene.view_settings.exposure = prev
            scene.keyframe_insert("view_settings.exposure", frame=F(t) - 1)
        scene.view_settings.exposure = val
        scene.keyframe_insert("view_settings.exposure", frame=F(t))
        prev = val
    for fc in scene.animation_data.action.fcurves:
        if fc.data_path == "view_settings.exposure":
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"

    # fire lights pulse down in daylight, up at night
    for i, name in enumerate([f"fire_light_{k}" for k in range(5)]):
        ob = bpy.data.objects.get(name)
        if not ob:
            continue
        base = 250 if i < 3 else 90
        for t, mult in [(0, .25), (7.5, .3), (10.5, 3.0), (14, .12), (31.5, .05),
                        (60, 1.6), (75, .15), (86, .35), (90, .5), (96.5, .45), (99, .35)]:
            ob.data.energy = base * mult
            ob.data.keyframe_insert("energy", frame=F(t))
    for i in range(3):
        ob = bpy.data.objects.get(f"camp_light_{i}")
        if not ob:
            continue
        for t, e in [(0, 0), (7.5, 120), (38.2, 120), (60, 900), (67.5, 800), (72, 120), (82, 0)]:
            ob.data.energy = e
            ob.data.keyframe_insert("energy", frame=F(t))
    torch = world["lights"].get("gate_torch")
    if torch:
        for t, e in [(0, 0), (52.7, 0), (53.0, 900), (56.5, 800), (60.0, 300), (62.0, 0)]:
            torch.data.energy = e
            torch.data.keyframe_insert("energy", frame=F(t))
    lamp = world["lights"].get("well_lamp")
    if lamp:
        for t, e in [(0, 0), (67.3, 0), (67.6, 150), (71.45, 150), (71.6, 0)]:
            lamp.data.energy = e
            lamp.data.keyframe_insert("energy", frame=F(t))
    loop = world["lights"].get("loop_light")
    if loop:
        for t, e in [(0, 0), (96.44, 0), (96.65, 34), (97.3, 24), (98.0, 38),
                     (98.6, 26), (99.0, 32)]:
            loop.data.energy = e
            loop.data.keyframe_insert("energy", frame=F(t))
    granary = world["lights"].get("granary_key")
    if granary:
        for t, e in [(0, 0), (71.3, 0), (71.6, 1200), (74.6, 1200), (75.1, 0)]:
            granary.data.energy = e
            granary.data.keyframe_insert("energy", frame=F(t))


def camera_for_frame(cams):
    import config
    s = config.shot_at_global_frame(bpy.context.scene.frame_current - 1)
    return cams[s["id"]]
