"""Part 2 cast: 150 distinct armored soldiers, workers, residents and animals.

Block-figure identity continues Part 1, with better faces (eye whites/pupils,
brows, nose, mouth, ears), layered armor, readable helmets, weapons/shields and
real limb animation.  Soldier roots are recorded in a manifest so the exact
count is auditable.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy

import voxel as V
from voxel import box, cylinder, ico, empty, mat, PAL, key_loc, key_rot, key_scale
from world import F

D = math.radians
ROOT = Path(__file__).resolve().parent.parent
FPS = 30
N_SOLDIERS = 150

PAL.update({
    "skin_lt": (0.58, 0.40, 0.28, 1),
    "skin_mid": (0.47, 0.30, 0.19, 1),
    "skin_dark": (0.25, 0.14, 0.085, 1),
    "mail": (0.155, 0.175, 0.195, 1),
    "trouser": (0.06, 0.065, 0.075, 1),
    "mouth": (0.24, 0.075, 0.055, 1),
    "linen": (0.52, 0.48, 0.39, 1),
})


def _part(p, name, loc, size, material, parent=None, rot_=None):
    if parent is None:
        parent = p["root"]
    ob = box(f"{p['name']}_{name}", loc, size, material, "People", parent=parent, local=True)
    if rot_:
        ob.rotation_euler = rot_
    p["parts"].append(ob)
    return ob


def _piv(p, key, loc, parent=None):
    parent = parent or p["root"]
    e = empty(f"{p['name']}_{key}", loc, "People", parent=parent)
    e.matrix_parent_inverse.identity()
    p[key] = e
    return e


def make_human(name, x, y, z=0.0, rot=0.0, role="soldier", seed=0, scale=1.0,
               carry=False, armed=True, banner=False):
    rnd = random.Random(seed * 7919 + 13)
    root = empty(f"{name}_root", (x, y, z), "People")
    root.rotation_euler = (0, 0, rot)
    root.scale = (scale, scale, scale)
    p = {"root": root, "role": role, "name": name, "parts": [], "id": seed}
    skin = rnd.choice(["skin", "skin_mid", "skin_lt", "skin_dark"])
    group_col = ["red_lt", "teal_lt", "gold", "red", "cloak_blue"][seed % 5 if role == "soldier" else 0]

    if role == "soldier":
        arm_metal = "armor_lt" if rnd.random() < .35 else "armor"
        tunic = "mail"
        trouser = "trouser"
        boot = "armor"
        commander = (seed % 30 == 0)
        bearer = banner
    else:
        arm_metal = "cloth_cold" if role == "worker" else "linen"
        tunic = rnd.choice(["cloth_cold", "linen", "linen", "sack"])
        trouser = rnd.choice(["sand_dark", "wood_dk", "trouser"])
        boot = "wood_dk"
        commander = False
        bearer = False

    # ---- legs ---------------------------------------------------------------
    leg_l = _piv(p, "leg_l", (-.18, 0, .86))
    leg_r = _piv(p, "leg_r", (.18, 0, .86))
    for side, j in (("l", leg_l), ("r", leg_r)):
        _part(p, f"thigh_{side}", (0, 0, -.25), (.25, .28, .50), trouser, parent=j)
        _part(p, f"shin_{side}", (0, 0, -.64), (.235 if role == "soldier" else .21, .25, .40),
              arm_metal if role == "soldier" else trouser, parent=j)
        _part(p, f"boot_{side}", (0, -.045, -.80), (.27, .36, .22), boot, parent=j)
        if role == "soldier":
            _part(p, f"knee_{side}", (0, -.14, -.43), (.20, .08, .17), "armor_lt", parent=j)

    # ---- torso --------------------------------------------------------------
    p["torso"] = _part(p, "torso", (0, 0, 1.10), (.64, .38, .72), arm_metal if role == "soldier" else tunic)
    _part(p, "belt", (0, 0, .80), (.68, .41, .13), "wet_wood" if role != "soldier" else "armor")
    if role == "soldier":
        # breastplate ridge + tabard in the group colour
        _part(p, "breast_ridge", (0, -.215, 1.16), (.10, .05, .58), "armor_lt")
        _part(p, "tabard", (0, -.226, .95), (.33, .045, .62), group_col)
        _part(p, "tabard_trim", (0, -.252, .69), (.35, .03, .07), "gold" if commander else "armor_lt")
        for sx in (-.31, .31):
            _part(p, f"tasset_{sx}", (sx, 0, .73), (.20, .39, .30), "armor")
        _part(p, "pauldron_l", (-.42, 0, 1.40), (.25, .43, .22), "gold" if commander else arm_metal)
        _part(p, "pauldron_r", (.42, 0, 1.40), (.25, .43, .22), "gold" if commander else arm_metal)
        _part(p, "gorget", (0, 0, 1.49), (.32, .31, .13), "armor_lt")
        if commander:
            _part(p, "cloak", (0, .22, .98), (.76, .08, 1.15), "cloak_red")
            _part(p, "cloak_trim", (0, .25, 1.52), (.78, .055, .10), "gold")
    else:
        _part(p, "vest", (0, -.19, 1.10), (.58, .045, .56), "sand_dark" if role == "worker" else "sack")
        if role == "worker":
            _part(p, "pouch", (.31, -.10, .79), (.19, .15, .22), "wet_wood")

    # ---- arms ---------------------------------------------------------------
    arm_l = _piv(p, "arm_l", (-.42, 0, 1.40))
    arm_r = _piv(p, "arm_r", (.42, 0, 1.40))
    for side, j in (("l", arm_l), ("r", arm_r)):
        _part(p, f"upperarm_{side}", (0, 0, -.27), (.19, .23, .50), tunic if role != "soldier" else "mail", parent=j)
        _part(p, f"forearm_{side}", (0, 0, -.62), (.18, .21, .30), "armor" if role == "soldier" else skin, parent=j)
        _part(p, f"hand_{side}", (0, 0, -.83), (.17, .19, .17), "armor" if role == "soldier" else skin, parent=j)

    # ---- neck, head and readable face (front = -Y) --------------------------
    head = _piv(p, "head", (0, 0, 1.47))
    _part(p, "neck", (0, 0, .025), (.19, .19, .14), skin, parent=head)
    _part(p, "skull", (0, 0, .265), (.45, .42, .43), skin, parent=head)
    _part(p, "jaw", (0, -.095, .145), (.34, .27, .16), skin, parent=head)
    _part(p, "ear_l", (-.235, .01, .26), (.055, .13, .17), skin, parent=head)
    _part(p, "ear_r", (.235, .01, .26), (.055, .13, .17), skin, parent=head)
    # whites + coloured irises + pupils, slightly inset under brows
    iris = rnd.choice(["teal", "wood_dk", "teal_lt", "wood"])
    for sx in (-.105, .105):
        _part(p, f"eye_white_{sx}", (sx, -.211, .300), (.115, .022, .066), "white", parent=head)
        _part(p, f"iris_{sx}", (sx + rnd.uniform(-.012, .012), -.224, .299), (.052, .014, .056), iris, parent=head)
        _part(p, f"pupil_{sx}", (sx + rnd.uniform(-.010, .010), -.232, .298), (.026, .010, .040), "black", parent=head)
        _part(p, f"brow_{sx}", (sx, -.216, .354), (.135, .025, .038),
              rnd.choice(["wood_dk", "wood_dk", "sack", "armor"]), parent=head,
              rot_=(0, D(rnd.uniform(-7, 7)), 0))
    _part(p, "nose_bridge", (0, -.222, .292), (.075, .07, .13), skin, parent=head)
    _part(p, "nose_tip", (0, -.257, .235), (.105, .07, .075), skin, parent=head)
    _part(p, "mouth", (0, -.238, .170), (.15, .025, .040), "mouth", parent=head)
    _part(p, "lower_lip", (0, -.228, .142), (.12, .025, .028), skin, parent=head)
    if role == "soldier":
        if rnd.random() < .45:
            _part(p, "beard", (0, -.15, .105), (.36, .20, .16), rnd.choice(["wood_dk", "wood", "sack"]), parent=head)
        if rnd.random() < .28:
            _part(p, "moustache", (0, -.242, .195), (.24, .028, .045), "wood_dk", parent=head)
    # helmet styles — all leave eyes, nose and mouth readable
    if role == "soldier":
        style = seed % 4
        helm = "armor" if rnd.random() < .55 else "armor_lt"
        trim = "gold" if commander else "steel"
        if style == 0:  # kettle helm: brim and dome
            _part(p, "helm_brim", (0, 0, .452), (.63, .59, .075), helm, parent=head)
            _part(p, "helm_dome", (0, .01, .555), (.47, .43, .20), helm, parent=head)
            _part(p, "helm_band", (0, 0, .505), (.50, .46, .055), trim, parent=head)
        elif style == 1:  # sallet with raised crest and cheek plates
            _part(p, "helm_bowl", (0, .02, .535), (.52, .49, .22), helm, parent=head)
            _part(p, "helm_brim", (0, -.03, .435), (.60, .56, .07), helm, parent=head)
            _part(p, "helm_crest", (0, .02, .67), (.075, .43, .10), "red_lt" if commander else trim, parent=head)
            for sx in (-.236, .236):
                _part(p, f"cheek_{sx}", (sx, -.02, .285), (.065, .25, .28), helm, parent=head)
        elif style == 2:  # open-faced bascinet with brow and nasal
            _part(p, "helm_dome", (0, .015, .535), (.50, .47, .23), helm, parent=head)
            _part(p, "helm_brow", (0, -.222, .405), (.50, .06, .075), trim, parent=head)
            _part(p, "helm_nasal", (0, -.246, .315), (.055, .045, .19), trim, parent=head)
            for sx in (-.23, .23):
                _part(p, f"hinge_{sx}", (sx, -.02, .38), (.09, .16, .11), "steel", parent=head)
        else:  # segmented spangenhelm with group-coloured brow band
            _part(p, "helm_dome", (0, 0, .535), (.51, .48, .24), helm, parent=head)
            _part(p, "helm_band", (0, -.01, .455), (.54, .51, .075), group_col, parent=head)
            _part(p, "helm_spine", (0, .0, .66), (.07, .50, .055), trim, parent=head)
            _part(p, "helm_ridge", (0, -.245, .53), (.065, .055, .21), trim, parent=head)
    else:
        if role == "worker":
            _part(p, "cap", (0, 0, .51), (.53, .49, .13), rnd.choice(["sack", "wood_dk", "cloth_cold"]), parent=head)
            _part(p, "cap_brim", (0, -.26, .47), (.48, .18, .05), "wood_dk", parent=head)
        elif role == "villager":
            _part(p, "scarf", (0, 0, .50), (.52, .49, .15), rnd.choice(["linen", "sack", "teal"]), parent=head)
            _part(p, "scarf_back", (0, .21, .32), (.51, .09, .34), "sack", parent=head)
        else:
            _part(p, "hood", (0, .02, .50), (.53, .50, .18), "cloth_cold", parent=head)

    # ---- equipment / props --------------------------------------------------
    if role == "soldier" and armed:
        # spear in right hand paired with a group-coloured shield on the left
        _part(p, "spear_shaft", (0, .0, .40), (.065, .065, 2.7), "wet_wood_lt", parent=arm_r)
        _part(p, "spear_socket", (0, 0, 1.67), (.11, .11, .20), "armor_lt", parent=arm_r)
        _part(p, "spear_tip", (0, 0, 2.02), (.15, .04, .46), "steel", parent=arm_r)
        _part(p, "spear_wing", (0, 0, 1.80), (.27, .045, .10), "steel", parent=arm_r)
        _part(p, "shield", (-.16, -.15, -.38), (.095, .58, .82), "wet_wood", parent=arm_l)
        _part(p, "shield_face", (-.214, -.15, -.38), (.025, .49, .72), group_col, parent=arm_l)
        _part(p, "shield_boss", (-.24, -.15, -.38), (.07, .19, .19), "gold" if commander else "armor_lt", parent=arm_l)
        for zz in (-.71, -.05):
            _part(p, f"shield_rim_{zz}", (-.235, -.15, zz), (.04, .55, .055), "steel", parent=arm_l)
        if bearer:
            _part(p, "group_pole", (.14, .27, 1.55), (.075, .075, 3.1), "wet_wood", parent=root)
            _part(p, "group_pole_tip", (.14, .27, 3.16), (.16, .16, .24), "gold", parent=root)
            _part(p, "group_banner", (.54, .27, 2.72), (.86, .055, .74), group_col, parent=root)
            _part(p, "group_banner_trim", (.54, .295, 2.38), (.90, .025, .09), "gold", parent=root)
    elif role == "soldier":
        _part(p, "longsword", (-.18, -.34, -.05), (.09, .09, 1.25), "armor_lt", parent=arm_l)
    elif role == "worker":
        _part(p, "hammer_handle", (0, -.03, -.92), (.07, .08, .95), "wood", parent=arm_r)
        _part(p, "hammer_head", (0, -.08, -1.40), (.38, .20, .17), "armor_lt", parent=arm_r)
        if carry:
            _part(p, "carried_block", (0, -.54, 1.14), (.62, .46, .44), "wet_stone_lt", parent=root)

    p["commander"] = commander
    p["bearer"] = bearer
    return p


def _set(p, arm_l=0, arm_r=0, leg_l=0, leg_r=0, head=0, turn=0, lean=0):
    # model front is local -Y: negative X rotation raises arms forward/up
    p["arm_l"].rotation_euler = (D(-arm_l), 0, 0)
    p["arm_r"].rotation_euler = (D(-arm_r), 0, 0)
    p["leg_l"].rotation_euler = (D(leg_l), 0, 0)
    p["leg_r"].rotation_euler = (D(leg_r), 0, 0)
    p["head"].rotation_euler = (D(head), 0, D(turn))
    p["torso"].rotation_euler = (D(lean), 0, 0)


def _key(p, f, loc=None, rot=None, **kw):
    if loc is not None:
        p["root"].location = loc
        p["root"].keyframe_insert("location", frame=f)
    if rot is not None:
        p["root"].rotation_euler = (0, 0, rot)
        p["root"].keyframe_insert("rotation_euler", frame=f)
    _set(p, **kw)
    for j in ("arm_l", "arm_r", "leg_l", "leg_r", "head", "torso"):
        p[j].keyframe_insert("rotation_euler", frame=f)


def _hide(p, f0, f1, visible_at_zero=False):
    r = p["root"]
    r.scale = (1, 1, 1) if visible_at_zero else (.001, .001, .001)
    r.keyframe_insert("scale", frame=0)
    r.keyframe_insert("scale", frame=max(0, f0 - 1))
    r.scale = (1, 1, 1)
    r.keyframe_insert("scale", frame=f0)
    r.keyframe_insert("scale", frame=f1)
    r.scale = (.001, .001, .001)
    r.keyframe_insert("scale", frame=f1 + 1)


def hold(p, t0, t1, loc, rot, arm_l=8, arm_r=-8, head=0, turn=0, lean=0, breathe=.008,
         scan=9, shift=3, period=2.8, phase=0.0, leg_l=0, leg_r=0):
    """Keyed held stance with subtle breathing, head scan and weapon sway."""
    f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    n = max(2, int((f1 - f0) / 15) + 1)
    for i in range(n + 1):
        u = i / n
        f = int(round(f0 + (f1 - f0) * u))
        t = f / FPS
        w = math.sin(t * math.tau / period + phase)
        w2 = math.sin(t * math.tau / (period * 2.1) + phase * .7)
        _key(p, f, loc=(loc[0], loc[1], loc[2] + breathe * w),
             rot=rot,
             arm_l=arm_l + shift * .6 * w, arm_r=arm_r - shift * .6 * w2,
             leg_l=leg_l, leg_r=leg_r, head=head + 1.5 * w2, turn=turn + scan * w, lean=lean + .6 * w2)


def work(p, t0, t1, loc, rot, kind="hammer", phase=0.0):
    """Continuous manual work with real keyed swings."""
    f0, f1 = int(round(t0 * FPS)), int(round(t1 * FPS))
    step = 2 if kind == "hammer" else 3
    for f in range(f0, f1 + 1, step):
        t = f / FPS
        if kind == "hammer":
            sw = math.sin(t * 13.5 + phase)
            hit = max(0.0, math.sin(t * 6.75 + phase))
            _key(p, f, loc=loc, rot=rot, arm_l=22, arm_r=62 + 52 * sw,
                 leg_l=-7, leg_r=7, head=8 + 4 * hit, turn=3 * sw, lean=5 + 3 * hit)
        elif kind == "stir":
            sw = math.sin(t * 4.2 + phase)
            _key(p, f, loc=loc, rot=rot, arm_l=20 + 5 * sw, arm_r=54 + 16 * sw,
                 leg_l=0, leg_r=0, head=14, turn=5 * sw, lean=7)
        elif kind == "pull":
            sw = math.sin(t * 5.6 + phase)
            _key(p, f, loc=loc, rot=rot, arm_l=92 + 24 * sw, arm_r=92 - 24 * sw,
                 leg_l=-12, leg_r=10, head=-5, turn=0, lean=5 - 7 * sw)
        else:  # pour / lift
            sw = math.sin(t * 2.6 + phase)
            _key(p, f, loc=loc, rot=rot, arm_l=58 + 10 * sw, arm_r=72 + 14 * sw,
                 leg_l=-4, leg_r=4, head=16, turn=4 * sw, lean=8)


def march_to(p, t0, points, speed=2.2, phase=0.0, armed=True, double_time=False, end_time=None):
    """Animate a soldier along timed waypoints with leg/arm march cycles.

    points = [(t, x, y, z)] sorted in time.  Root heading follows the velocity.
    Each interval is sampled every ~5 frames; limbs swing by distance travelled.
    """
    step = .20
    for k in range(len(points) - 1):
        ta, xa, ya, za = points[k]
        tb, xb, yb, zb = points[k + 1]
        if tb <= ta:
            continue
        dx, dy = xb - xa, yb - ya
        dist = math.hypot(dx, dy)
        theta = math.atan2(dx, -dy) if dist > .02 else (p["root"].rotation_euler.z or 0)
        n = max(2, int(math.ceil((tb - ta) / step)))
        for j in range(n + 1):
            if k > 0 and j == 0:
                continue
            u = j / n
            t = ta + (tb - ta) * u
            if end_time is not None and t > end_time:
                break
            x = xa + dx * u; y = ya + dy * u; z = za + (zb - za) * u
            travel = (t - 36.0) * speed
            ph = travel / 1.22 * math.tau + phase * 2.2
            sw = math.sin(ph)
            bob = .045 * abs(math.sin(ph))
            arm_sw = 4.0 if armed else 24.0
            _key(p, int(round(t * FPS)), loc=(x, y, z + bob), rot=theta,
                 arm_l=14 + arm_sw * sw, arm_r=13 - arm_sw * sw * .55,
                 leg_l=-31 * sw, leg_r=31 * sw,
                 head=2 - 1.5 * abs(sw), turn=0, lean=4.5 + 1.2 * abs(sw))


def _waypoints(start_t, start_xy, waypoints, speed=2.2):
    out = [(start_t, start_xy[0], start_xy[1], start_xy[2] if len(start_xy) > 2 else 0.0)]
    t = start_t; x, y, z = out[0][1], out[0][2], out[0][3]
    for wp in waypoints:
        wx, wy = wp[0], wp[1]
        dist = math.hypot(wx - x, wy - y)
        t += dist / speed
        out.append((t, wx, wy, z))
        x, y = wx, wy
    return out, t


# ===========================================================================
# Slots for the occupied phases
# ===========================================================================
def _wall_slots():
    s = []
    for x in (-10.1, -8.0, -6.0, -2.4, 2.4, 6.0, 8.0, 10.1):
        s.append(((x, -11.18, 11.05), 0.0))
    for x in (-10.1, -8.2, 8.2, 10.1):
        s.append(((x, 11.18, 11.05), math.pi))
    for y in (-10.0, -7.0, -4.0, -1.0, 2.0, 5.0, 8.0, 10.0):
        s.append(((11.18, y, 11.05), -math.pi / 2))
        s.append(((-11.18, y, 11.05), math.pi / 2))
    for x in (-12.0, -9.0, -6.0, 6.0, 9.0, 12.0):
        s.append(((x, -25.08, 10.05), 0.0))
    for y in (-20, -15, -10, -5, 0, 6, 12, 18):
        s.append(((25.08, y, 10.05), -math.pi / 2))
        s.append(((-25.08, y, 10.05), math.pi / 2))
    for x in (-18, -12, -6, 0, 6, 12, 18):
        s.append(((x, 25.08, 10.05), math.pi))
    return s[:62]


def _formation_slots(n, seed=0):
    rnd = random.Random(seed)
    out = []
    # 6 columns x 6 rows in the outer ward centre, clear of bridge road and launcher
    for r in range(6):
        for c in range(6):
            out.append(((c * 1.0 - 2.5 + .8, -21.4 + r * .95, 0.0), 0.0))
    if len(out) < n:
        raise RuntimeError(f"only {len(out)} formation slots for {n} soldiers")
    return out[:n]


def _life_slots(n):
    rnd = random.Random(88)
    out = []
    # resting/standing groups beside the east tents and south of the stable
    # (clear of the s18 camera lane at x=13.6-14.6 and of the inner wall x=10.75-12.25)
    for x, y, rot in [(15.9, -11.3, 2.8), (17.2, -11.5, 3.1), (18.6, -11.3, 2.6), (20.0, -11.6, 3.0),
                      (21.6, -11.4, 2.9), (23.2, -10.0, 3.5), (15.5, -1.2, 2.8), (16.0, -0.7, 3.2),
                      (15.4, 1.8, 2.9), (23.0, 0.0, 3.3), (10.2, -16.0, 2.5), (11.8, -16.0, 2.8),
                      (9.0, -14.3, 3.0), (9.2, -13.5, 2.6), (9.7, -10.0, 2.6), (9.4, -7.9, 2.6)]:
        out.append(((x, y, 0.0), rot))
    # inner courtyard: around well (clear radius 1.55), food tables, granary edge, away from s19 camera lane
    inner = [(5.5, -4.5, -1.3), (6.0, -7.3, -1.1), (9.9, -5.2, 1.6), (9.9, -3.5, 2.0),
             (9.8, -1.0, 1.2), (-.8, -10.6, 1.5), (-4.3, -2.7, 3.1), (-5.6, -2.5, 2.9),
             (-8.8, -3.9, 2.5), (-1.6, -2.8, 1.2), (-9.8, 2.6, 1.4), (-10.2, 4.0, 1.0),
             (7.6, -10.3, .9), (1.2, -1.8, 1.8), (3.4, 2.6, 1.2), (8.7, -10.4, 1.2)]
    for x, y, rot in inner:
        out.append(((x, y, 0.0), rot))
    # five small camp groups on clear ground in the outer wards
    for g, (cx, cy) in enumerate([(14.8, -19.5), (-9.5, -18.5), (-7.0, -21.8), (-18.0, -4.0), (22.0, 2.0)]):
        for k in range(5):
            a = k / 5 * math.tau + g * .5
            out.append(((cx + 1.15 * math.cos(a), cy + 1.15 * math.sin(a), 0.0),
                          math.atan2(-math.cos(a), math.sin(a))))
    # deterministic fallback lanes in the west, north and south outer wards
    # (clear of walls, towers, launcher, stable, tents, animals, camp groups and camera lanes)
    for x in (-23.6, -22.2, -20.8):
        for y in (-12.0, -9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0, 12.0):
            out.append(((x, y, 0.0), math.pi / 2 if x < -22.5 else -math.pi / 2))
    north_x = [-11.0, -9.4, -7.8, -6.2, 7.0, 8.6, 10.2]
    for y in (13.0, 14.3, 15.5, 16.7, 21.8, 22.8, 23.6):
        for x in north_x:
            out.append(((x, y, 0.0), 0.0 if y < 18 else math.pi))
    for y in (13.0, 14.3, 15.5, 21.8, 22.8, 23.6):
        out.append(((4.9, y, 0.0), 0.0 if y < 18 else math.pi))
    for x in (-10.5, -9.0, -5.0, -3.5):
        out.append(((x, -23.8, 0.0), 0.0))
    for x in (12.0, 13.6, 15.2, 16.8, 18.4, 20.0, 21.6):
        out.append(((x, -23.8, 0.0), 0.0))
    if len(out) < n:
        raise RuntimeError(f"only {len(out)} life slots for {n} soldiers")
    return out[:n]


def build_cast():
    rnd = random.Random(150)
    humans = []
    soldiers = []
    worker = []
    manifest_rows = []
    wall = _wall_slots()
    form = _formation_slots(32)
    life = _life_slots(150)
    defense_outer = []
    for bx0 in (-11.5, 4.3):
        for r in range(4):
            for c in range(4):
                defense_outer.append(((bx0 + c * 1.0, -15.4 - r * .9, 0.0), 0.0))
    # ---- 150 soldiers -------------------------------------------------------
    for i in range(N_SOLDIERS):
        row = i // 10
        col = i % 10
        g = i // 30
        role = "commander" if i % 30 == 0 else "soldier"
        p = make_human(f"soldier_{i:03d}", 0, 0, 0, 0.0, "soldier", seed=i + 1,
                       scale=0.96 + rnd.random() * .09, armed=True, banner=(i % 30 == 0 or i % 30 == 1))
        soldiers.append(p); humans.append(p)
        manifest_rows.append({"index": i, "name": p["root"].name, "group": g, "role": role,
                              "bearer": p["bearer"], "parts": len(p["parts"])})
        x0 = (col - 4.5) * .58
        start_y = -38.0 - row * .90
        phase = (i % 7) / 7.0
        # route: start -> through outer gate -> branch
        pts0, _ = _waypoints(36.0 + (i % 10) * .015, (x0, start_y, 0.0), [(x0, -22.35)], 2.2)
        if g in (0, 1):
            # through inner gate, fan into inner yard
            dest = (-8.0 + (c % 5) * 1.5, -9.0 + (row % 4) * 1.5, 0.0) if g == 0 else \
                   (1.5 + (col % 5) * 1.15, -10.0 + (row % 5) * 1.15, 0.0)
            pts1, t1 = _waypoints(pts0[-1][0], (x0, -22.35, 0.0), [(x0 * .55, -12.15), dest], 2.2)
            route = pts0 + pts1[1:]
        elif g == 2:
            dest = (7.5 + (col % 5) * 1.05, -21.0 + (row % 4) * .95, 0.0)
            pts1, t1 = _waypoints(pts0[-1][0], (x0, -22.35, 0.0), [(3.5 + (col - 4.5) * .5, -20.8), dest], 2.0)
            route = pts0 + pts1[1:]
        elif g == 3:
            dest = (-24.5 + (col % 4) * .9, -21.8 + (row % 4) * .9, 0.0)
            pts1, t1 = _waypoints(pts0[-1][0], (x0, -22.35, 0.0), [(-4.0 - (col - 4.5) * .5, -21.0), dest], 2.0)
            route = pts0 + pts1[1:]
        else:
            dest = (12.6 + (col % 5) * 1.45, -12.4 + (row % 5) * 1.0, 0.0)
            pts1, t1 = _waypoints(pts0[-1][0], (x0, -22.35, 0.0), [(5.5 + (col - 4.5) * .5, -21.0), dest], 2.0)
            route = pts0 + pts1[1:]
        march_to(p, 36.0, route, speed=2.2, phase=phase, armed=True, end_time=53.38)

    # Position/pose blocks for post-arrival phases (teleports only at camera cuts)
    fB, fC, fD = F(53.5), F(73.0), F(82.0)
    for i, p in enumerate(soldiers):
        # ---- B: defenses manned, formation, launcher crews (53.5–73.0) ------
        if i < len(wall):
            loc, rot = wall[i]
            hold(p, 53.5, 73.0, loc, rot, arm_l=14, arm_r=14, head=-2, turn=(-1 if i % 2 else 1) * 22,
                 lean=2, scan=17, shift=2.5, phase=i * .7)
        elif i < len(wall) + 32:
            loc, rot = form[i - len(wall)]
            hold(p, 53.5, 73.0, loc, rot, arm_l=12, arm_r=12, head=0, scan=8, phase=i * .5)
        elif i < len(wall) + 32 + 32:
            loc, rot = defense_outer[i - len(wall) - 32]
            hold(p, 53.5, 73.0, loc, rot, arm_l=16, arm_r=13, head=-4, turn=20 if i % 2 else -20,
                 scan=10, phase=i * .4)
        else:  # 29 outer-ward sentries, all on unique clear positions
            k = i - (len(wall) + 64)
            loc = (12.2 + (k % 10) * 1.05, -18.2 - ((k // 10) % 3) * 1.45, 0.0)
            rot = math.pi
            hold(p, 53.5, 73.0, loc, rot, arm_l=14, arm_r=14, head=0, scan=12, phase=i * .3)
        # reaction during stone impact 65.5–69.5: duck + look toward the breach
        for j, t, pose in [(0, 65.62, (-18, 22, -14, 12, 16, -24, -14)),
                           (1, 66.15, (-20, 28, -18, 18, 18, -28, -16)),
                           (2, 67.2, (-6, 10, -8, 6, 4, 4, -2)),
                           (3, 68.6, (10, 10, 0, 0, 0, -12, 0)),
                           (4, 70.05, (10, 14, 0, 0, -3, 18, -2)),
                           (5, 70.3, (8, 36, 0, 0, -6, 20, -2))]:
            # get the held location/rotation at that instant
            locB = p["root"].location.copy() if 0 else None
            # use known current slot values from loop:
            # derive by evaluating root fcurve values at this frame
            locx = _eval_channel(p["root"], "location", 0, F(t))
            locy = _eval_channel(p["root"], "location", 1, F(t))
            locz = _eval_channel(p["root"], "location", 2, F(t))
            rotz = _eval_channel(p["root"], "rotation_euler", 2, F(t))
            _key(p, F(t), loc=(locx, locy, locz), rot=rotz,
                 arm_l=pose[0], arm_r=pose[1], leg_l=pose[2], leg_r=pose[3], head=pose[4],
                 turn=pose[5], lean=pose[6])
        # ---- C: courtyard life (73.0–82.0) ---------------------------------
        loc, rot = life[i]
        if i < 18:
            # a few upper wall watchmen remain silhouetted
            wl, wr = wall[i]
            hold(p, 73.0, 82.0, wl, wr, arm_l=14, arm_r=14, head=0, scan=22, shift=2.5, phase=i)
        elif i < 50:
            # sitting-down-ish resting groups around tents and stable: bent legs, relaxed spear
            hold(p, 73.0, 82.0, loc, rot, arm_l=22, arm_r=22, leg_l=-18, leg_r=8, head=6,
                 turn=18 if i % 2 else -18, lean=5, scan=13, phase=i * .8)
        elif i < 88:
            hold(p, 73.0, 82.0, loc, rot, arm_l=14, arm_r=14, head=4, turn=10 if i % 2 else -10,
                 scan=18, phase=i * .6)
        else:
            hold(p, 73.0, 82.0, loc, rot, arm_l=22, arm_r=14, leg_l=-12, leg_r=6, head=6,
                 turn=16 if i % 2 else -16, lean=4, scan=12, phase=i * .5)
        # gestures/props during courtyard-life shot
        if i in (52, 66, 80, 97, 111, 135):
            for k, (tt, al, ar, hd, ln) in enumerate([(74.2, 14, 62, -4, 5), (75.0, 10, 44, 2, 3),
                                                       (76.0, 14, 66, -3, 6), (78.4, 14, 62, -4, 5),
                                                       (79.3, 10, 46, 2, 3), (80.6, 14, 60, -3, 5)]):
                lx = _eval_channel(p["root"], "location", 0, F(tt))
                ly = _eval_channel(p["root"], "location", 1, F(tt))
                lz = _eval_channel(p["root"], "location", 2, F(tt))
                rz = _eval_channel(p["root"], "rotation_euler", 2, F(tt))
                _key(p, F(tt), loc=(lx, ly, lz), rot=rz, arm_l=al, arm_r=ar, leg_l=0, leg_r=0,
                     head=hd, turn=8 if i % 2 else -8, lean=ln)
        # ---- D: final storm watch / living fortress (82.0–90.0) -------------
        if i < len(wall):
            loc, rot = wall[i]
            hold(p, 82.0, 90.1, loc, rot, arm_l=15, arm_r=15, head=-2,
                 turn=(-1 if i % 2 else 1) * 14, lean=2, scan=20, shift=3, phase=i * .9)
        elif i < len(wall) + 32:
            loc, rot = form[i - len(wall)]
            hold(p, 82.0, 90.1, loc, rot, arm_l=13, arm_r=13, head=0, scan=9, phase=i * .6)
        elif i < len(wall) + 64:
            loc, rot = defense_outer[i - len(wall) - 32]
            hold(p, 82.0, 90.1, loc, rot, arm_l=16, arm_r=14, head=-2, turn=15 if i % 2 else -15,
                 scan=12, phase=i * .5)
        else:
            loc, rot = life[i]
            hold(p, 82.0, 90.1, loc, rot, arm_l=16, arm_r=16, head=0, scan=16, phase=i * .7)

    # ---- workers and survivors (not counted in the 150) --------------------
    def add_worker(name, x, y, z, rot, seed, t_show, t_hide, action, loc=None, carry=False,
                   role="worker"):
        p = make_human(name, x, y, z, rot, role, seed=seed, carry=carry)
        _hide(p, F(t_show), F(t_hide), False)
        worker.append(p); humans.append(p)
        return p

    # s02 survivors inspecting rubble and breach
    for k, (x, y, rot, tx, ty) in enumerate([(-2.05, -15.0, 2.55, -3.6, -12.1), (-.75, -14.4, -2.9, -3.4, -12.0),
                                             (.55, -15.0, -2.6, -2.6, -12.2), (1.75, -14.4, 2.2, -2.2, -12.0)]):
        p = add_worker(f"survivor_{k}", x, y, .18, rot, 400 + k, 4.3, 9.1, "point", role="villager")
        hold(p, 4.4, 9.0, (x, y, 0), rot, arm_l=10, arm_r=52 if k < 3 else 12, head=5,
             turn=8 if k % 2 else -8, scan=11, phase=k)
    # s03 block carriers walking to the wall
    for k, (sx, sy) in enumerate([(-13.0, -17.4), (-11.2, -17.8), (-9.2, -18.0), (-15.0, -16.6)]):
        p = add_worker(f"block_carrier_{k}", sx, sy, 0, 0, 410 + k, 8.9, 13.6, "carry", carry=True)
        route = [(9.0 + k * .45, sx, sy, 0.0), (11.1 + k * .45, -8.8 - k * .4, -14.3, 0.0),
                 (12.3 + k * .4, -7.2 - k * .35, -14.4, 0.0), (13.3, -7.0 - k * .35, -14.4, 0.0)]
        march_to(p, 9.0, route, speed=1.15, phase=k * .3, armed=False)
    # s03-04 hoist crew and masons (ground + scaffold)
    p = add_worker("hoist_puller_0", -9.5, -15.0, 0, 2.65, 420, 9.2, 17.5, "pull")
    work(p, 9.3, 12.0, (-9.5, -15.0, 0), 2.65, "pull", phase=0)
    hold(p, 12.2, 17.4, (-9.5, -15.0, 0), 2.65, arm_l=20, arm_r=20, scan=6, phase=1)
    p = add_worker("hoist_puller_1", -8.0, -15.5, 0, 2.3, 421, 9.2, 17.5, "pull")
    work(p, 9.3, 12.0, (-8.0, -15.5, 0), 2.3, "pull", phase=1.2)
    hold(p, 12.2, 17.4, (-8.0, -15.5, 0), 2.3, arm_l=18, arm_r=30, scan=8, phase=2)
    for k, (x, y, z) in enumerate([(-5.6, -11.3, 10.3), (-4.1, -11.3, 10.3), (-2.6, -11.3, 10.3),
                                    (-5.8, -13.0, 0), (-1.7, -13.0, 0), (-5.0, -13.2, 4.55)]):
        if z == 10.3:
            x += (k - 1) * .05
        p = add_worker(f"mason_{k}", x, y, z, 0, 425 + k, 13.3, 18.1, "hammer")
        work(p, 13.5, 17.9, (x, y, z), 0, "hammer", phase=k * .7)
    # s05 tower workers on scaffold decks
    for k, (x, y, z, r) in enumerate([(-13.6, 7.78, 12.63, math.pi), (-10.8, 7.78, 12.63, math.pi),
                                       (-13.8, 7.78, 7.13, math.pi), (-10.2, 7.78, 7.13, math.pi),
                                       (-15.0, -14.6, 0, 0.75), (-2.0, -14.4, 0, -0.6)]):
        p = add_worker(f"tower_worker_{k}", x, y, z, r, 435 + k, 17.8, 22.6, "hammer")
        work(p, 18.0, 22.4, (x, y, z), r, "hammer", phase=k * .8)
    # s06 gate reinforcement crew + lookouts
    for k, (x, y, rot) in enumerate([(-2.2, -14.0, math.pi), (-.6, -14.05, math.pi),
                                      (.9, -14.0, math.pi), (2.3, -14.05, math.pi),
                                      (-4.1, -15.0, -2.3), (4.1, -15.0, 2.3)]):
        p = add_worker(f"gate_worker_{k}", x, y, 0, rot, 445 + k, 22.5, 27.1, "hammer")
        work(p, 22.7, 26.9, (x, y, 0), rot, "hammer", phase=k * .65)
    # s14 builders setting barricades / carrying supplies
    for k, (x, y, rot) in enumerate([(0.4, -33.8, math.pi), (-6.4, -31.5, math.pi),
                                      (6.2, -31.3, math.pi), (-17.3, -12.6, 2.4),
                                      (-3.4, -18.2, math.pi), (5.2, -19.0, math.pi)]):
        p = add_worker(f"barricade_worker_{k}", x, y, 0, rot, 455 + k, 57.3, 61.6, "hammer")
        work(p, 57.6, 61.5, (x, y, 0), rot, "hammer", phase=k * .8)
    # s15-17 launcher crew (visible 53.5-73.0 and later; clear of the launcher base footprint)
    for k, (x, y, rot) in enumerate([(-22.2, -18.2, 1.35), (-21.2, -23.1, 1.15), (-15.8, -23.1, -1.6)]):
        p = add_worker(f"launcher_crew_{k}", x, y, 0, rot, 465 + k, 53.4, 73.2, "pull")
        hold(p, 53.6, 62.8, (x, y, 0), rot, arm_l=20, arm_r=20, scan=10, phase=k)
        work(p, 62.9, 63.4, (x, y, 0), rot, "pull", phase=k)
        hold(p, 63.5, 69.8, (x, y, 0), rot, arm_l=18, arm_r=22, scan=12, phase=k)
        work(p, 69.9, 70.4, (x, y, 0), rot, "pull", phase=k)
        hold(p, 70.5, 73.1, (x, y, 0), rot, arm_l=16, arm_r=18, scan=14, phase=k)
    # s18-19 courtyard residents and life (73.0-90)
    life_people = [
        ("cook", -7.6, -7.9, 0.0, math.pi, "stir", 73.0, 90.1),
        ("cook_2", -6.5, -8.1, 0.0, math.pi, "stir", 73.0, 90.1),
        ("well_pourer", 6.62, -5.05, 0.0, -math.pi / 2, "pour", 73.0, 90.1),
        ("well_helper", 8.6, -7.0, 0.0, 1.0, "pour", 73.0, 90.1),
        ("stable_hand", 16.2, 12.1, 0.0, 2.4, "stir", 73.0, 90.1),
        ("stable_hand_2", 19.6, 12.1, 0.0, 3.0, "stir", 73.0, 90.1),
        ("cow_herder", 17.8, 2.9, 0.0, 2.8, "pour", 73.0, 90.1),
        ("chicken_feeder", 14.8, 8.9, 0.0, 2.8, "pour", 73.0, 90.1),
        ("diners_0", -1.8, -4.0, 0.0, 1.9, "stir", 73.0, 90.1),
        ("diners_1", -2.0, -5.2, 0.0, 1.7, "stir", 73.0, 90.1),
        ("diners_2", -1.7, -6.4, 0.0, 1.3, "pour", 73.0, 90.1),
        ("gate_resident", 1.3, -10.0, 0.0, 2.8, "pour", 73.0, 90.1),
        ("tent_cook", 0.2, 18.4, 0.0, 2.2, "stir", 73.0, 90.1),
        ("tent_resident", 6.2, 1.0, 0.0, 2.7, "pour", 73.0, 90.1),
    ]
    for k, (nm, x, y, z, r, kind, t0, t1) in enumerate(life_people):
        p = add_worker(nm, x, y, z, r, 480 + k, t0, t1, kind, role="villager" if k % 2 else "worker")
        # only visible from 73.0 onwards
        if kind in ("stir", "pour"):
            work(p, 73.1, t1 - .1, (x, y, z), r, kind, phase=k * .65)
    # market / early survivor workers visible in opening, hidden before storm
    for k, (x, y, r) in enumerate([(-9.8, -8.4, 1.7), (-6.8, -9.2, 2.0), (3.0, 0.5, 2.5), (5.0, 1.8, 2.2)]):
        p = add_worker(f"early_resident_{k}", x, y, 0, r, 500 + k, 4.4, 27.0, "stir",
                       role="villager")
        hold(p, 4.5, 26.9, (x, y, 0), r, arm_l=18, arm_r=24, head=4, scan=16, phase=k)
    # survivors taking shelter at gate during the attack/final (small noncombat group)
    for k, (x, y, r) in enumerate([(3.2, -10.1, 2.9), (-1.0, -10.0, 3.2), (6.6, 2.2, 1.2), (-7.4, 4.6, .8)]):
        p = add_worker(f"resident_shelter_{k}", x, y, 0, r, 510 + k, 61.0, 90.1, "pour",
                       role="villager")
        hold(p, 61.2, 90.0, (x, y, 0), r, arm_l=10, arm_r=12, scan=18, phase=k)

    # ---- animals ------------------------------------------------------------
    animals = {}

    def horse(name, x, y, z, rot, seed, t0=0, t1=90, moving=False):
        r = empty(name + "_root", (x, y, z), "Animals")
        r.rotation_euler = (0, 0, rot)
        a = {"root": r, "name": name, "parts": []}
        colr = "horse" if seed % 2 else "horse_lt"
        box(f"{name}_body", (0, 0, 1.55), (0.95, 2.05, 0.95), colr, "Animals", parent=r, local=True)
        box(f"{name}_chest", (0, -0.95, 1.62), (1.0, 0.65, 0.92), colr, "Animals", parent=r, local=True)
        box(f"{name}_rump", (0, .92, 1.55), (1.0, 0.55, 0.9), colr, "Animals", parent=r, local=True)
        box(f"{name}_saddleblanket", (0, 0, 2.06), (1.04, 1.05, 0.10), "cloak_red", "Animals", parent=r, local=True)
        box(f"{name}_saddle", (0, 0, 2.16), (.72, .78, .18), "wet_wood", "Animals", parent=r, local=True)
        # neck/head pivot at front
        neck = empty(f"{name}_neck", (0, -1.05, 1.98), "Animals", parent=r)
        neck.matrix_parent_inverse.identity()
        a["neck"] = neck
        box(f"{name}_neck_box", (0, -0.26, 0.52), (.52, .58, 1.15), colr, "Animals", parent=neck, local=True,
            rot=(D(-18), 0, 0))
        box(f"{name}_head", (0, -0.72, 1.02), (.43, .86, .43), colr, "Animals", parent=neck, local=True,
            rot=(D(16), 0, 0))
        box(f"{name}_muzzle", (0, -1.22, .87), (.34, .34, .30), "cow_dk", "Animals", parent=neck, local=True)
        box(f"{name}_blaze", (0, -1.03, 1.10), (.15, .42, .06), "white", "Animals", parent=neck, local=True,
            rot=(D(16), 0, 0))
        for sx in (-.17, .17):
            box(f"{name}_ear_{sx}", (sx, -0.58, 1.35), (.13, .13, .28), colr, "Animals", parent=neck, local=True,
                rot=(0, D(15 if sx > 0 else -15), 0))
            box(f"{name}_eye_{sx}", (sx * 1.34, -0.91, 1.10), (.035, .10, .09), "black", "Animals", parent=neck, local=True)
        for k in range(4):
            box(f"{name}_mane_{k}", (0, -0.02 - k * .17, 1.17 - k * .03), (.22, .14, .36), "wood_dk",
                "Animals", parent=neck, local=True)
        # tail pivot
        tail = empty(f"{name}_tail", (0, 1.12, 1.78), "Animals", parent=r)
        tail.matrix_parent_inverse.identity()
        a["tail"] = tail
        box(f"{name}_tail_box", (0, .18, -.48), (.17, .20, 1.10), "wood_dk", "Animals", parent=tail, local=True,
            rot=(D(-22), 0, 0))
        # four legs with own pivots
        for k, (sx, sy, front) in enumerate([(-.34, -.72, True), (.34, -.72, True), (-.34, .78, False), (.34, .78, False)]):
            leg = empty(f"{name}_leg_{k}", (sx, sy, 1.22), "Animals", parent=r)
            leg.matrix_parent_inverse.identity()
            a[f"leg_{k}"] = leg
            box(f"{name}_upperleg_{k}", (0, 0, -.34), (.25, .28, .68), colr, "Animals", parent=leg, local=True)
            box(f"{name}_lowerleg_{k}", (0, 0, -.82), (.21, .24, .52), colr, "Animals", parent=leg, local=True)
            box(f"{name}_hoof_{k}", (0, -.015, -1.16), (.28, .32, .22), "wood_dk", "Animals", parent=leg, local=True)
            drv = leg.driver_add("rotation_euler", 0).driver
            if moving:
                drv.expression = f"0.50*sin(frame*0.26 + {k * 1.57:.2f})"
            else:
                drv.expression = f"0.035*sin(frame*0.055 + {k * 1.57 + .7:.2f})"
        pdrv = neck.driver_add("rotation_euler", 0).driver
        pdrv.expression = f"0.13*sin(frame*0.052 + {seed * .9:.2f}) + 0.05*sin(frame*0.14 + {seed:.2f})"
        tdrv = tail.driver_add("rotation_euler", 0).driver
        tdrv.expression = f"0.22*sin(frame*0.17 + {seed * 1.7:.2f})"
        tdrv2 = tail.driver_add("rotation_euler", 2).driver
        tdrv2.expression = f"0.26*sin(frame*0.11 + {seed * .7:.2f})"
        if t0 > 0 or t1 < 90:
            r.scale = (.001, .001, .001); r.keyframe_insert("scale", frame=0)
            r.keyframe_insert("scale", frame=F(t0 - .1))
            r.scale = (1, 1, 1); r.keyframe_insert("scale", frame=F(t0))
            r.keyframe_insert("scale", frame=F(t1))
            r.scale = (.001, .001, .001); r.keyframe_insert("scale", frame=F(t1 + .1))
        animals[name] = a
        return a

    # stable/tethered horses in east outer ward and stable
    horse("horse_saddle", 14.6, 15.1, .21, 2.4, 601)
    horse("horse_bay", 17.5, 15.7, .21, 1.0, 602)
    horse("horse_grey", 21.4, 16.2, .21, .4, 603)
    horse("horse_tether_0", 22.8, -13.4, .05, 2.5, 604)
    horse("horse_tether_1", 24.2, -10.8, .05, 2.9, 605)
    # one courier horse walking up the approach road beside the arriving column, then halting outside the gate
    horse("horse_walk", 0, 0, .05, 0, 606, t0=44.0, t1=55.0, moving=True)
    hr = animals["horse_walk"]["root"]
    for t, x, y, rot in [(44.0, 9.0, -41.0, math.pi), (48.0, 8.4, -35.0, math.pi),
                          (52.0, 8.6, -32.0, math.pi), (55.0, 9.0, -30.5, math.pi)]:
        hr.location = (x, y, .05); hr.keyframe_insert("location", frame=F(t))
        hr.rotation_euler = (0, 0, rot); hr.keyframe_insert("rotation_euler", frame=F(t))

    def cow(name, x, y, rot, seed):
        r = empty(name + "_root", (x, y, 0), "Animals")
        r.rotation_euler = (0, 0, rot)
        box(f"{name}_body", (0, 0, 1.02), (.82, 1.65, .88), "cow", "Animals", parent=r, local=True)
        for k, (sx, sy) in enumerate([(-.24, .35), (.2, .4), (-.15, .6), (.25, .62)]):
            # patchy cow markings
            pass
        box(f"{name}_patch_0", (-.36, .2, 1.15), (.14, .55, .48), "cow_dk", "Animals", parent=r, local=True)
        box(f"{name}_patch_1", (.37, -.3, .93), (.13, .45, .42), "cow_dk", "Animals", parent=r, local=True)
        box(f"{name}_udder", (0, .28, .50), (.36, .42, .25), "skin_lt", "Animals", parent=r, local=True)
        head = empty(f"{name}_head", (0, -.82, 1.22), "Animals", parent=r)
        head.matrix_parent_inverse.identity()
        box(f"{name}_skull", (0, -.28, .10), (.56, .56, .52), "cow", "Animals", parent=head, local=True)
        box(f"{name}_snout", (0, -.66, -.02), (.46, .34, .34), "skin_lt", "Animals", parent=head, local=True)
        for sx in (-.18, .18):
            ico(f"{name}_nostril_{sx}", (sx, -.836, .02), radius=.045, subdiv=1, material="cow_dk",
                coll="Animals", parent=head, local=True, scale=(1.1, .6, .9))
            ico(f"{name}_eye_{sx}", (sx * 1.65, -.39, .22), radius=.055, subdiv=1, material="black",
                coll="Animals", parent=head, local=True)
            box(f"{name}_ear_{sx}", (sx * 1.38, -.08, .24), (.26, .12, .14), "cow_dk", "Animals", parent=head, local=True,
                rot=(0, 0, D(12 if sx > 0 else -12)))
            cylinder(f"{name}_horn_{sx}", (sx * 1.0, -.04, .42), radius=.06, depth=.36, verts=6,
                     material="white", coll="Animals", parent=head, local=True,
                     rot=(0, D(38 if sx > 0 else -38), 0))
        for k, (sx, sy) in enumerate([(-.28, -.56), (.28, -.56), (-.28, .58), (.28, .58)]):
            leg = empty(f"{name}_leg_{k}", (sx, sy, .64), "Animals", parent=r)
            leg.matrix_parent_inverse.identity()
            box(f"{name}_legbox_{k}", (0, 0, -.31), (.22, .24, .64), "cow" if k % 2 else "cow_dk", "Animals",
                parent=leg, local=True)
            box(f"{name}_hoof_{k}", (0, 0, -.60), (.25, .28, .15), "wood_dk", "Animals", parent=leg, local=True)
            d = leg.driver_add("rotation_euler", 0).driver
            d.expression = f"0.025*sin(frame*0.06 + {k * 1.6:.2f})"
        hd = head.driver_add("rotation_euler", 0).driver
        hd.expression = f"0.085*sin(frame*0.048 + {seed:.2f})"
        hd2 = head.driver_add("rotation_euler", 2).driver
        hd2.expression = f"0.10*sin(frame*0.033 + {seed * 2:.2f})"
        t = empty(f"{name}_tail", (0, .84, 1.24), "Animals", parent=r)
        t.matrix_parent_inverse.identity()
        box(f"{name}_tailbox", (0, .12, -.36), (.08, .10, .78), "cow_dk", "Animals", parent=t, local=True)
        ico(f"{name}_tailtuft", (0, .16, -.78), radius=.12, subdiv=1, material="cow_dk", coll="Animals",
            parent=t, local=True, scale=(1, 1, 1.6))
        td = t.driver_add("rotation_euler", 0).driver
        td.expression = f"0.24*sin(frame*0.15 + {seed:.2f}) + 0.1*sin(frame*0.37)"
        td2 = t.driver_add("rotation_euler", 1).driver
        td2.expression = f"0.22*sin(frame*0.13 + {seed + 1:.2f})"
        animals[name] = {"root": r, "head": head, "tail": t}
        return r

    cow("cow_bess", 17.0, 6.6, 1.2, 3)
    # a second cow in the east side of the pen, clear of coop and first cow
    cow("cow_brindle", 20.0, 7.1, 2.6, 7)

    def chicken(name, x, y, rot, seed, color="chicken"):
        r = empty(name + "_root", (x, y, -.04), "Animals")
        r.rotation_euler = (0, 0, rot)
        box(f"{name}_body", (0, 0, .36), (.30, .42, .30), color, "Animals", parent=r, local=True)
        box(f"{name}_wing_l", (-.17, .0, .37), (.06, .30, .20), "sack", "Animals", parent=r, local=True)
        box(f"{name}_wing_r", (.17, .0, .37), (.06, .30, .20), "sack", "Animals", parent=r, local=True)
        box(f"{name}_tail", (0, .26, .49), (.22, .16, .26), "wood_dk", "Animals", parent=r, local=True,
            rot=(D(-25), 0, 0))
        h = empty(f"{name}_head", (0, -.21, .49), "Animals", parent=r)
        h.matrix_parent_inverse.identity()
        box(f"{name}_headbox", (0, -.04, .05), (.17, .19, .21), color, "Animals", parent=h, local=True)
        box(f"{name}_beak", (0, -.17, .03), (.09, .13, .07), "gold", "Animals", parent=h, local=True)
        box(f"{name}_comb", (0, -.03, .19), (.055, .15, .09), "comb", "Animals", parent=h, local=True)
        for sx in (-.07, .07):
            box(f"{name}_eye_{sx}", (sx, -.12, .09), (.025, .02, .03), "black", "Animals", parent=h, local=True)
            box(f"{name}_leg_{sx}", (sx, .0, .14), (.04, .04, .20), "gold", "Animals", parent=r, local=True)
        d = h.driver_add("rotation_euler", 0).driver
        d.expression = f"0.9*max(0, sin(frame*0.207 + {seed * 1.3:.2f}))**9 - 0.08"
        r.scale = (.001, .001, .001); r.keyframe_insert("scale", frame=0)
        r.keyframe_insert("scale", frame=F(72.9))
        r.scale = (1.1, 1.1, 1.1); r.keyframe_insert("scale", frame=F(73.0))
        animals[name] = {"root": r, "head": h}
        # occasional short hops/wanders
        rd = r.driver_add("location", 0).driver
        rd.expression = f"{x:.3f} + 0.45*sin(frame*0.085 + {seed:.2f})*max(0, sin(frame*0.045 + {seed * .7:.2f}))"
        rd2 = r.driver_add("location", 1).driver
        rd2.expression = f"{y:.3f} + 0.55*cos(frame*0.071 + {seed * 1.1:.2f})*max(0, sin(frame*0.052 + {seed:.2f}))"
        rd3 = r.driver_add("rotation_euler", 2).driver
        rd3.expression = f"{rot:.3f} + 1.2*sin(frame*0.044 + {seed:.2f})"
        return r

    chicks = [("hen_a", 14.7, 6.2, 0.5, 1, "chicken"), ("hen_b", 18.4, 4.9, 2.1, 2, "chicken"),
              ("hen_c", 19.4, 5.5, 1.2, 3, "white"), ("hen_d", 21.0, 5.2, 2.8, 4, "chicken"),
              ("hen_e", 15.0, 7.4, .2, 5, "chicken"), ("hen_f", 13.9, 3.3, 1.9, 6, "white"),
              ("hen_g", 14.8, 3.4, 2.4, 7, "chicken")]
    for nm, x, y, ro, sd, colr in chicks:
        chicken(nm, x, y, ro, sd, colr)

    # mark materials needed by Part 2 additions
    cast = {"humans": humans, "soldiers": soldiers, "workers": worker, "animals": animals,
            "soldier_manifest": manifest_rows}
    return cast


def _eval_channel(ob, path, index, frame):
    """Evaluate a keyed channel at a frame before inserting an override."""
    ad = ob.animation_data
    if ad and ad.action:
        fc = ad.action.fcurves.find(path, index=index)
        if fc:
            return fc.evaluate(frame)
    if path == "location":
        return ob.location[index]
    if path == "rotation_euler":
        return ob.rotation_euler[index]
    return 0.0


def write_manifest(cast):
    rows = cast["soldier_manifest"]
    # read final object names from Blender so the manifest is tied to the scene
    live = [o.name for o in bpy.data.objects if o.name.startswith("soldier_") and o.name.endswith("_root")]
    data = {"soldier_count": len(live), "expected": N_SOLDIERS, "soldiers": rows,
            "live_soldier_roots": sorted(live)}
    assert len(live) == N_SOLDIERS, f"soldier count {len(live)} != {N_SOLDIERS}"
    assert len(rows) == N_SOLDIERS and len(set(r["name"] for r in rows)) == N_SOLDIERS
    out = ROOT / "delivery" / "soldier_manifest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return data
