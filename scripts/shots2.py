"""Part 2 camera coverage (21 shots) and storm lighting timeline."""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

import voxel as V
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


def _shake(cam, t0, t1, amp=.09, step=1):
    """Brief physically plausible jolt layered on the keyed path."""
    rnd = random.Random(int(t0 * 1000) + 17)
    _bezier(cam)
    fcs = {}
    if cam.animation_data and cam.animation_data.action:
        for fc in cam.animation_data.action.fcurves:
            if fc.data_path == "location":
                fcs[fc.array_index] = fc
    for f in range(F(t0), F(t1) + 1, step):
        base = Vector((fcs[i].evaluate(f) if i in fcs else cam.location[i] for i in range(3)))
        decay = max(.15, 1.0 - (f - F(t0)) / max(1, F(t1) - F(t0)))
        cam.location = base + Vector((rnd.uniform(-amp, amp) * decay, rnd.uniform(-amp, amp) * decay,
                                      rnd.uniform(-amp, amp) * .65 * decay))
        cam.keyframe_insert("location", frame=f)
    _bezier(cam)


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
            _shake(c, *shake)
        cams[sid] = c
        _mark(scene, config.SHOT_BY_ID[sid], c)

    # 01 cold dawn / rain aftermath, damaged breach visible left of the gate
    make("s01", [(0.0, (40, -60, 24), (0, -8, 5.5), 31),
                 (2.2, (29, -50, 18), (0, -8, 5.0), 33),
                 (4.5, (18, -38, 11.5), (-1, -9, 4.8), 35)])
    # 02 low track across the wrecked breach to the survivors
    make("s02", [(4.5, (-0.2, -22.0, 1.80), (-0.8, -14.9, 1.52), 27),
                 (6.8, (0.0, -21.2, 1.85), (-0.7, -14.8, 1.53), 27),
                 (9.0, (0.2, -20.2, 1.90), (-0.6, -14.8, 1.55), 28)])
    # 03 rebuild starts inside the outer ward: carriers cross close as the hoist lifts a block
    make("s03", [(9.0, (0.8, -20.0, 3.60), (-5.5, -14.4, 4.20), 24),
                 (11.2, (0.4, -19.6, 3.80), (-5.4, -14.3, 4.40), 24),
                 (13.5, (-0.2, -19.2, 4.00), (-5.3, -14.2, 4.80), 25)])
    # 04 crane up with the rising wall patch; masons on the scaffold deck
    make("s04", [(13.5, (-1.8, -23.6, 3.2), (-4.6, -12.4, 4.5), 31),
                 (15.8, (0.3, -22.0, 7.2), (-4.3, -12.3, 6.3), 32),
                 (18.0, (2.0, -20.4, 10.6), (-4.0, -12.2, 8.8), 34)])
    # 05 west/north-west orbit as the damaged tower is capped
    make("s05", [(18.0, (-32.0, 0.0, 13.5), (-11.2, 10.2, 10.4), 32),
                 (20.2, (-29.0, 16.0, 16.2), (-11.2, 10.4, 11.2), 34),
                 (22.5, (-21.5, 29.0, 18.4), (-11.0, 10.2, 11.4), 36)])
    # 06 push in through the outer gate toward the iron-banded inner gate
    make("s06", [(22.5, (-2.6, -34.0, 2.7), (0, -13.2, 3.4), 39),
                 (24.6, (-1.8, -26.0, 2.8), (0, -13.4, 3.3), 43),
                 (27.0, (-1.5, -19.8, 2.9), (0, -13.6, 3.2), 46)])
    # 07 storm lashes the flag line and the wet battlements
    make("s07", [(27.0, (-22.0, -23.5, 12.0), (3.0, -13.2, 13.8), 29),
                 (29.2, (-16.0, -22.4, 12.8), (4.0, -13.2, 14.2), 31),
                 (31.5, (-9.0, -22.6, 13.3), (4.5, -13.0, 14.5), 33)])
    # 08 lightning high wide reveals the repaired stronghold
    make("s08", [(31.5, (39, -60, 25), (0, -12, 5.6), 29),
                 (33.8, (32, -56, 21), (0, -13, 5.2), 31),
                 (36.0, (23, -50, 16), (0, -14, 5.0), 33)])
    # 09 telephoto arrival: ordered blocks with banners emerging through rain
    make("s09", [(36.0, (-20.0, -82.0, 5.2), (0, -44.5, 2.2), 48),
                 (38.2, (-16.0, -78.0, 4.2), (0, -40.0, 2.2), 52),
                 (40.5, (-12.5, -74.5, 4.0), (0, -34.5, 2.4), 55)])
    # 10 low tracking at the gate as armored soldiers pass close through rain
    make("s10", [(40.5, (8.6, -36.5, 1.65), (0.0, -32.5, 1.75), 36),
                 (42.6, (8.1, -34.0, 1.65), (0.0, -31.2, 1.75), 37),
                 (45.0, (7.6, -31.5, 1.70), (0.0, -29.8, 1.80), 38)])
    # 11 inside the inner gate: files enter the heart of the fortress
    make("s11", [(45.0, (0.8, -6.5, 2.30), (0.0, -13.4, 1.95), 34),
                 (47.2, (0.3, -8.0, 2.25), (0.0, -13.4, 1.95), 36),
                 (49.5, (-0.2, -9.2, 2.20), (0.0, -13.5, 1.95), 38)])
    # 12 high crane over the ward as the groups split into ordered ranks
    make("s12", [(49.5, (12.5, -26.0, 11.5), (0.0, -18.0, 1.2), 28),
                 (51.5, (10.5, -25.0, 12.8), (0.0, -17.8, 1.0), 30),
                 (53.5, (8.0, -24.0, 14.0), (0.0, -17.4, 0.8), 32)])
    # 13 above the outer wall looking over to the occupied inner battlements
    make("s13", [(53.5, (-11.0, -22.5, 13.8), (-1.0, -13.0, 10.2), 32),
                 (55.5, (-8.5, -22.0, 16.0), (-0.5, -13.0, 10.0), 34),
                 (57.5, (-6.0, -21.5, 18.5), (0.0, -13.2, 9.8), 36)])
    # 14 dolly along the wall as torches are lit, supplies set and launcher loaded
    make("s14", [(57.5, (-8.8, -24.8, 2.30), (-18.4, -18.4, 3.90), 25),
                 (59.5, (-9.8, -24.5, 2.50), (-18.5, -18.3, 4.00), 25),
                 (61.5, (-10.8, -24.2, 2.80), (-18.6, -18.2, 4.10), 26)])
    # 15 outside the south wall looking into the storm: the incoming stone enters high and descends
    make("s15", [(61.5, (-10.5, -39.0, 2.6), (4.0, -55.0, 18.0), 33),
                 (62.65, (-10.5, -39.0, 2.6), (11.0, -68.0, 22.0), 34),
                 (63.35, (-10.5, -39.0, 2.6), (20.0, -82.0, 32.0), 35),
                 (64.3, (-10.5, -39.0, 2.6), (11.0, -56.0, 25.0), 36),
                 (65.05, (-10.5, -39.0, 2.6), (7.3, -37.0, 14.5), 37),
                 (65.5, (-10.5, -39.0, 2.6), (7.0, -26.9, 8.0), 38)])
    # 16 impact on the outer south wall: flying blocks, dust, sparks
    make("s16", [(65.5, (20.0, -46.0, 6.2), (7.0, -25.8, 7.8), 30),
                 (67.0, (18.0, -43.0, 6.0), (7.0, -25.8, 7.7), 30),
                 (69.5, (16.0, -40.0, 5.9), (7.0, -25.8, 7.6), 31)], shake=(65.66, 66.7, .16))
    # 17 defenders answer: elevated over the outer wall so the launch arm and rising stone are unobstructed
    make("s17", [(69.5, (-1.5, -21.0, 11.5), (-18.5, -18.0, 5.8), 29),
                 (70.45, (-2.4, -21.2, 11.7), (-18.5, -18.0, 5.8), 30),
                 (71.3, (-3.8, -21.5, 12.0), (-9.0, -48.0, 24.0), 31),
                 (73.0, (-6.0, -22.0, 12.4), (2.0, -58.0, 16.0), 31)])
    # 18 warm dolly past the tents to stable, cow and pecking chickens
    make("s18", [(73.0, (14.5, -23.0, 15.5), (18.2, -3.0, 1.60), 22),
                 (74.2, (15.8, -18.0, 14.4), (18.4, -2.0, 1.60), 23),
                 (75.0, (16.4, -13.2, 13.0), (18.4, 0.0, 1.60), 24),
                 (75.8, (15.2, -8.0, 10.2), (17.8, 4.0, 1.70), 26),
                 (76.5, (14.2, -1.5, 7.2), (18.0, 7.5, 1.80), 29),
                 (77.1, (14.2, 2.5, 5.2), (18.0, 10.0, 1.90), 31),
                 (77.5, (14.8, 5.0, 4.2), (18.4, 12.8, 2.00), 34)])
    # 19 close track from food tables and cook fire to clean water at the well
    make("s19", [(77.5, (1.6, -10.2, 2.20), (-5.6, -6.8, 1.10), 36),
                 (79.9, (2.0, -9.9, 2.20), (-5.1, -6.5, 1.12), 36),
                 (80.4, (3.6, -9.0, 2.10), (1.2, -5.6, 1.30), 36),
                 (81.1, (4.2, -8.5, 2.05), (6.8, -5.4, 1.35), 36),
                 (82.0, (4.4, -8.8, 2.10), (8.0, -5.2, 1.40), 37)])
    # 20 hero crane: starts low on the outer parapet, rises over it to the full fortress
    make("s20", [(82.0, (-10.5, -35.0, 5.8), (-6.0, -25.0, 10.4), 30),
                 (84.0, (-9.0, -35.5, 14.0), (-2.0, -15.0, 11.0), 31),
                 (86.0, (-7.0, -37.0, 20.0), (0.0, -15.5, 10.2), 33)])
    # 21 final pull-back and rise: whole living fortress under the lightning
    make("s21", [(86.0, (16, -44, 13.5), (0, -8, 7.0), 29),
                 (88.0, (30, -64, 24.0), (0, -14, 6.0), 31),
                 (90.0, (45, -83, 37.0), (0, -18, 5.4), 32)])

    # timeline markers also let the .blend be inspected shot by shot
    for sh in config.SHOTS:
        cams[sh["id"]].name = f"cam_{sh['id']}_{sh['slug']}"
    return cams


# ---------------------------------------------------------------------------
# Lighting / weather environment animation
# ---------------------------------------------------------------------------
LIGHTNING = [(2.05, .9), (28.55, 1.0), (30.0, .8), (32.15, 1.35), (34.35, 1.0),
             (36.75, .75), (47.8, .55), (54.55, .85), (58.7, .65), (63.25, .8),
             (67.2, .95), (70.45, .8), (82.35, 1.1), (84.25, .9), (86.55, 1.2),
             (88.1, .95), (89.15, 1.35)]


def _set_linear(obj_or_data):
    ad = obj_or_data.animation_data
    if not ad or not ad.action:
        return
    for fc in ad.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def animate_environment(w):
    scene = bpy.context.scene
    rnd = random.Random(2027)
    lights = w["lights"]
    sky = w["sky"]
    sun, moon, bg = lights["sun"], lights["moon"], sky["bg"]

    # ---- overall time-of-day / storm key light ------------------------------
    # cold low winter sun, dimming as storm thickens, then a dark blue storm night
    sun_keys = [(0.0, 1.35, (0.68, 0.79, 1.0)), (13.0, 1.85, (0.74, 0.83, 1.0)),
                (27.0, 1.15, (0.62, 0.74, 0.92)), (36.0, 0.72, (0.55, 0.69, 0.90)),
                (58.0, 0.55, (0.50, 0.64, 0.88)), (73.0, 0.46, (0.48, 0.60, 0.86)),
                (82.0, 0.40, (0.44, 0.58, 0.86)), (90.0, 0.36, (0.42, 0.56, 0.85))]
    for t, e, c in sun_keys:
        sun.data.energy = e; sun.data.color = c
        sun.data.keyframe_insert("energy", frame=F(t)); sun.data.keyframe_insert("color", frame=F(t))
    sun.rotation_euler = (D(59), 0, D(-34))
    fill, rim = lights["fill"], lights["rim"]
    for t, fe, re in [(0.0, 190, 120), (13.0, 240, 150), (27.0, 180, 130), (36.0, 130, 110),
                       (60.0, 95, 85), (73.0, 80, 70), (82.0, 90, 80), (90.0, 85, 75)]:
        fill.data.energy = fe; fill.data.keyframe_insert("energy", frame=F(t))
        rim.data.energy = re; rim.data.keyframe_insert("energy", frame=F(t))
    # cold fill area does not cast visible hard shadows; aimed broadly at castle
    # (rotation was set at creation via to_track_quat on initial target).

    # ---- background / cloud brightness and lightning flashes ----------------
    base_bg = [(0.0, .34), (9.0, .42), (27.0, .36), (36.0, .30), (58.0, .24),
               (73.0, .21), (82.0, .32), (90.0, .23)]
    for t, v in base_bg:
        bg.inputs["Strength"].default_value = v
        bg.inputs["Strength"].keyframe_insert("default_value", frame=F(t))
    moon.data.energy = 0.0
    moon.data.keyframe_insert("energy", frame=0)
    # ensure every lightning spike happens after previous base key
    for i, (lt, strength) in enumerate(LIGHTNING):
        base = next((v for t, v in reversed(base_bg) if t <= lt), .30)
        base_sun = next((e for t, e, _ in reversed(sun_keys) if t <= lt), .6)
        # short double-flicker photographic flash
        for dt, k in [(-.07, 0.0), (0.0, strength), (.065, strength * .28), (.14, strength * .82),
                      (.34, strength * .08), (.55, 0.0)]:
            f = F(lt + dt)
            moon.data.energy = 11.0 * k + (0.30 if k == 0 else 0.0)
            moon.data.keyframe_insert("energy", frame=f)
            bg.inputs["Strength"].default_value = base + k * 1.25
            bg.inputs["Strength"].keyframe_insert("default_value", frame=f)
            # key sun also lifts a touch so silhouettes get cold rim definition
            sun.data.energy = base_sun + k * 1.6
            sun.data.keyframe_insert("energy", frame=f)
    _set_linear(moon.data)
    _set_linear(sun.data)
    _set_linear(bg.id_data)
    _set_linear(scene)

    # ---- exposure arc (kept close to Part 1's clean grade) ------------------
    exp_keys = [(0.0, -.42), (4.5, -.28), (9.0, -.36), (13.5, -.34), (27.0, -.24),
                (36.0, -.10), (53.5, .02), (57.5, .06), (65.5, -.02), (69.5, -.04),
                (73.0, .28), (77.5, .32), (82.0, -.06), (90.0, -.12)]
    for t, val in exp_keys:
        scene.view_settings.exposure = val
        scene.keyframe_insert("view_settings.exposure", frame=F(t))
    _set_linear(scene)

    # ---- practical fire lights ----------------------------------------------
    def mult_at(t):
        if t < 5:
            return .24
        if t < 9:
            return .36
        if t < 18:
            return .55
        if t < 23:
            return .40
        if t < 27:
            return .62
        if t < 36:
            return .32
        if t < 53.5:
            return .48
        if t < 57.5:
            return .70
        if t < 61.5:
            return .94
        if t < 65.5:
            return 1.05
        if t < 73:
            return 1.12
        if t < 77.5:
            return .82
        if t < 82:
            return .96
        return 1.10

    spots = w["practicals"]["spots"]
    for i, p in enumerate(lights["fires"]):
        x, y, z = spots[i]
        if i < 2:
            base = 240
        elif 2 <= i < 8:
            base = 300
        elif i in (8, 9, 10, 11):
            base = 380
        elif i in (12, 13, 14, 15):
            base = 280
        else:
            base = 340
        # gate torches and wall braziers are darker early, then rise with the storm
        for t in sorted(set([0.0, 4.5, 9.0, 13.5, 18.0, 22.5, 27.0, 31.5, 36.0, 40.5,
                             45.0, 49.5, 53.5, 57.5, 61.5, 65.5, 69.5, 73.0, 77.5, 82.0, 86.0, 90.0]
                            + [round(x * .75, 2) for x in range(9)])):
            m = mult_at(t)
            if i >= 8 and i <= 15 and 4.5 <= t < 27.0:
                m *= .55
            if i in (13, 14, 15) and (t < 23 or 36 <= t < 57):
                m *= .25
            p.data.energy = base * m * rnd.uniform(.84, 1.16)
            p.data.keyframe_insert("energy", frame=F(t))
    cw = lights["courtyard_warm"]
    for t, e in [(0, 0), (4.5, 90), (27.0, 70), (36.0, 40), (53.5, 180), (61.5, 240),
                 (73.0, 520), (77.5, 500), (82.0, 200), (86.0, 180), (90.0, 180)]:
        cw.data.energy = e; cw.data.keyframe_insert("energy", frame=F(t))
    tw = lights["table_warm"]
    for t, e in [(0, 0), (4.5, 50), (9.0, 90), (18.0, 60), (27.0, 50), (36.0, 25),
                 (45.0, 20), (61.5, 140), (73.0, 380), (77.5, 420), (82.0, 150), (90.0, 160)]:
        tw.data.energy = e; tw.data.keyframe_insert("energy", frame=F(t))
    gw = lights["gate_warm"]
    for t, e in [(0, 0), (44.0, 0), (45.0, 320), (49.5, 360), (50.5, 0), (90.0, 0)]:
        gw.data.energy = e; gw.data.keyframe_insert("energy", frame=F(t))
    nw = lights["tents_warm"]
    for t, e in [(0, 0), (61.5, 0), (73.0, 210), (76.0, 190), (77.5, 60), (82.0, 0), (90.0, 0)]:
        nw.data.energy = e; nw.data.keyframe_insert("energy", frame=F(t))

    # ---- world noise texture drift already keyed in world2._setup_world ----
    # speed up cloud drift during the storm by retiming the Mapping fcurve
    try:
        mp = sky["mapping"]
        ad = mp.id_data.animation_data if hasattr(mp, "id_data") else None
    except Exception:
        pass
    return w


def camera_for_frame(cams):
    import config
    s = config.shot_at_global_frame(bpy.context.scene.frame_current - 1)
    return cams[s["id"]]
