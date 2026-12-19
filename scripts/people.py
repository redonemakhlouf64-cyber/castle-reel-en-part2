"""Blocky character rigs and their story animation.

No armatures: each joint is an Empty and the limbs are child cubes.  That keeps
the voxel look crisp, makes crowd animation cheap on CPU and is easy to bake
into a single .blend.
"""
from __future__ import annotations

import math
import random

import bpy

import voxel as V
from voxel import box, cylinder, ico, empty, mat, PAL, key_loc, key_rot, key_scale
from world import F

D = math.radians


def _root_scale(p, f, s):
    p["root"].scale = (s, s, s)
    p["root"].keyframe_insert("scale", frame=f)


def _hide(p, f0, f1, start_visible=False):
    """Scale the root to hide/show a whole character (children inherit)."""
    if start_visible:
        _root_scale(p, 0, 1)
    else:
        _root_scale(p, 0, .001)
    _root_scale(p, max(0, f0 - 1), 1 if start_visible else .001)
    _root_scale(p, f0, 1)
    _root_scale(p, f1, 1)
    _root_scale(p, f1 + 1, .001)


def make_person(name, x, y, z, rot=0.0, role="villager", seed=0, scale=1.0):
    rnd = random.Random(seed)
    root = empty(f"{name}_root", (x, y, z), "People")
    root.rotation_euler = (0, 0, rot)
    root.scale = (scale, scale, scale)
    p = {"root": root, "role": role, "name": name, "parts": []}

    def part(nm, loc, size, material, parent=root, local=True, rot_=None):
        ob = box(f"{name}_{nm}", loc, size, material, "People", parent=parent, local=local)
        if rot_:
            ob.rotation_euler = rot_
        p["parts"].append(ob)
        return ob

    # legs / hips
    leg_l = empty(f"{name}_leg_l", (-.17, 0, .74), "People", parent=root)
    leg_r = empty(f"{name}_leg_r", (.17, 0, .74), "People", parent=root)
    leg_l.matrix_parent_inverse.identity(); leg_r.matrix_parent_inverse.identity()
    p["leg_l"], p["leg_r"] = leg_l, leg_r
    skin = "skin" if role not in ("raider",) else "skin_dk"
    shoe = "wood_dk" if role != "guard" else "iron"
    trouser = {"builder": "blue", "guard": "iron", "raider": "wood_dk",
               "worker": "sand_dark", "villager": "cloth", "commander": "black"}.get(role, "sand_dark")
    for side, j in (("l", leg_l), ("r", leg_r)):
        part(f"leg_{side}", (0, 0, -.36), (.22, .25, .72), trouser, parent=j)
        part(f"boot_{side}", (0, -.02, -.69), (.25, .34, .16), shoe, parent=j)

    # torso
    tunic = {"builder": "teal", "guard": "red", "raider": "wood_dk",
             "worker": "cloth", "villager": "cloth", "commander": "black"}.get(role, "cloth")
    torso = part("torso", (0, 0, 1.10), (.64, .36, .76), tunic)
    p["torso"] = torso
    part("belt", (0, 0, .80), (.68, .38, .12), "wood_dk")
    # shoulders / trim
    if role in ("guard", "commander", "builder"):
        part("shoulder_l", (-.40, 0, 1.38), (.22, .38, .16), "gold" if role == "commander" else "iron_lt")
        part("shoulder_r", (.40, 0, 1.38), (.22, .38, .16), "gold" if role == "commander" else "iron_lt")
    if role == "guard":
        part("tabard", (0, -.20, 1.08), (.30, .05, .90), "red_lt")
    if role == "builder":
        part("vest", (0, -.19, 1.12), (.58, .04, .62), "blue")
        part("belt_pouch", (.34, -.18, .85), (.22, .18, .22), "wood")
    if role == "commander":
        part("cloak", (0, .22, 1.05), (.70, .06, 1.0), "black")
        part("cloak_trim", (0, .25, 1.50), (.72, .05, .12), "gold")

    # arms
    arm_l = empty(f"{name}_arm_l", (-.40, 0, 1.40), "People", parent=root)
    arm_r = empty(f"{name}_arm_r", (.40, 0, 1.40), "People", parent=root)
    arm_l.matrix_parent_inverse.identity(); arm_r.matrix_parent_inverse.identity()
    p["arm_l"], p["arm_r"] = arm_l, arm_r
    for side, j in (("l", arm_l), ("r", arm_r)):
        part(f"arm_{side}", (0, 0, -.31), (.18, .20, .62), tunic, parent=j)
        part(f"hand_{side}", (0, 0, -.64), (.16, .18, .16), skin, parent=j)

    # head, hair, face
    head = empty(f"{name}_head", (0, 0, 1.46), "People", parent=root)
    head.matrix_parent_inverse.identity()
    p["head"] = head
    part("neck", (0, 0, .03), (.20, .20, .14), skin, parent=head)
    part("head", (0, 0, .25), (.46, .42, .44), skin, parent=head)
    # eyes (front is -Y)
    for sx in (-.11, .11):
        part(f"eye_{sx}", (sx, -.215, .29), (.055, .02, .06), "black", parent=head)
    part("brow", (0, -.218, .365), (.33, .02, .045), "wood_dk", parent=head)
    if role in ("builder", "commander"):
        part("beard", (0, -.23, .13), (.30, .10, .18), "wood_dk", parent=head)
    if role in ("guard", "raider"):
        part("helmet", (0, 0, .44), (.52, .48, .18), "iron" if role == "guard" else "wood_dk", parent=head)
        part("helmet_top", (0, 0, .56), (.36, .34, .14), "iron_lt" if role == "guard" else "wood_dk", parent=head)
        part("helmet_nose", (0, -.235, .32), (.06, .03, .22), "iron_lt", parent=head)
    elif role == "villager":
        part("headscarf", (0, 0, .43), (.5, .46, .16), "cloth", parent=head)
        part("headscarf_back", (0, .20, .27), (.5, .08, .32), "cloth", parent=head)
    elif role == "builder":
        part("hair", (0, .0, .46), (.49, .45, .13), "wood_dk", parent=head)
    elif role == "worker":
        part("headwrap", (0, 0, .44), (.50, .46, .12), "sand_light", parent=head)
    else:
        part("hood", (0, .03, .42), (.52, .48, .18), "wood_dk", parent=head)

    # role props
    if role == "guard":
        # spear held in right hand
        shaft = cylinder(f"{name}_spear", (0, 0, -.25), radius=.035, depth=2.6, verts=6,
                         material="wood", coll="People", parent=arm_r, local=True)
        p["parts"].append(shaft)
        tip = ico(f"{name}_spear_tip", (0, 0, 1.10), radius=.10, subdiv=1,
                  material="iron_lt", coll="People", scale=(.5, .5, 1.8), parent=arm_r, local=True)
        p["parts"].append(tip)
        # shield on left arm
        sh = box(f"{name}_shield", (-.16, -.10, -.34), (.08, .46, .62), "wood_dk", "People",
                 parent=arm_l, local=True)
        sh.rotation_euler = (0, 0, D(8))
        p["parts"].append(sh)
        p["parts"].append(box(f"{name}_shield_boss", (-.21, -.10, -.34), (.03, .18, .18),
                              "gold", "People", parent=arm_l, local=True))
    elif role == "raider":
        axe = box(f"{name}_axe_handle", (0, 0, -.68), (.05, .05, .90), "wood", "People",
                  parent=arm_r, local=True)
        p["parts"].append(axe)
        p["parts"].append(box(f"{name}_axe_head", (0, -.02, -.28), (.05, .38, .20),
                              "iron_lt", "People", parent=arm_r, local=True))
        # bow slung on back
        for k in range(3):
            p["parts"].append(box(f"{name}_bow_{k}", (.05, .22, 1.25 + k * .13),
                                  (.05, .05, .22), "wood", "People", parent=root, local=True,
                                  rot=(0, D(-18 if k == 0 else (18 if k == 2 else 0)), 0)))
    elif role == "builder":
        p["parts"].append(box(f"{name}_tool", (.0, -.04, -.80), (.06, .06, .85), "wood",
                              "People", parent=arm_r, local=True))
        p["parts"].append(box(f"{name}_tool_head", (0, .0, -.36), (.22, .12, .10), "iron_lt",
                              "People", parent=arm_r, local=True))
    elif role == "commander":
        p["parts"].append(cylinder(f"{name}_staff", (0, 0, -.2), radius=.05, depth=2.8,
                                   verts=6, material="wood_dk", coll="People", parent=arm_r, local=True))
        p["parts"].append(ico(f"{name}_staff_top", (0, 0, 1.25), radius=.14, subdiv=1,
                              material="gold", coll="People", parent=arm_r, local=True))
    elif role == "worker":
        p["parts"].append(box(f"{name}_pick", (.0, 0, -.80), (.05, .05, .80), "wood",
                              "People", parent=arm_r, local=True))
        p["parts"].append(box(f"{name}_pick_head", (0, -.0, -.40), (.42, .06, .08), "iron",
                              "People", parent=arm_r, local=True))

    # contact-shadow-ish dark disc (cheap, stable, no ground-projection renders)
    disc = cylinder(f"{name}_shadow", (0, 0, .012), radius=.42, depth=.006, verts=12,
                    material=mat("shadow", (0, 0, 0, 1), rough=1, alpha=.45),
                    coll="People", parent=root, local=True)
    p["parts"].append(disc)

    return p


def pose(p, arm_l=0.0, arm_r=0.0, leg_l=0.0, leg_r=0.0, head=0.0, head_turn=0.0,
         lean=0.0):
    p["arm_l"].rotation_euler = (D(arm_l), 0, 0)
    p["arm_r"].rotation_euler = (D(arm_r), 0, 0)
    p["leg_l"].rotation_euler = (D(leg_l), 0, 0)
    p["leg_r"].rotation_euler = (D(leg_r), 0, 0)
    p["head"].rotation_euler = (D(head), 0, D(head_turn))
    if "torso" in p:
        p["torso"].rotation_euler = (D(lean), 0, 0)


def key_pose(p, f):
    for j in ("arm_l", "arm_r", "leg_l", "leg_r", "head"):
        p[j].keyframe_insert("rotation_euler", frame=f)


def place_key(p, f, loc=None, rot=None):
    if loc is not None:
        p["root"].location = loc
        p["root"].keyframe_insert("location", frame=f)
    if rot is not None:
        p["root"].rotation_euler = (0, 0, rot)
        p["root"].keyframe_insert("rotation_euler", frame=f)


def key_all(p, f, loc=None, rot=None, **pose_kw):
    place_key(p, f, loc, rot)
    pose(p, **pose_kw)
    key_pose(p, f)


def hide(p, t0, t1, visible_at_zero=False):
    _hide(p, F(t0), F(t1), start_visible=visible_at_zero)


def walk(p, t0, t1, a, b, phase=0.0, step=.28, bob=.03, hidden=False):
    """Key a straight walk between two points; limbs swing in opposition."""
    f0, f1 = F(t0), F(t1)
    n = max(2, int((f1 - f0) / 3) + 1)
    for i in range(n):
        u = i / (n - 1)
        f = int(round(f0 + (f1 - f0) * u))
        t = t0 + (t1 - t0) * u
        loc = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u,
               a[2] + (b[2] - a[2]) * u + bob * abs(math.sin(math.pi * (u * (t1 - t0) / step + phase))))
        angle = phase * 360 + u * (t1 - t0) * 360 / max(step, .01) * 2
        sw = math.sin(D(angle))
        key_all(p, f, loc=loc, rot=None,
                arm_l=18 * sw, arm_r=-18 * sw,
                leg_l=-26 * sw, leg_r=26 * sw,
                head=2 * math.sin(D(angle * .5)), head_turn=0, lean=4)


def idle(p, t0, t1, loc, rot=0, arm_l=4, arm_r=-4, head=0, head_turn=0, breathe=.01):
    f0, f1 = F(t0), F(t1)
    n = max(2, int((f1 - f0) / 12) + 1)
    for i in range(n):
        u = i / (n - 1)
        f = int(round(f0 + (f1 - f0) * u))
        key_all(p, f, loc=(loc[0], loc[1], loc[2] + breathe * math.sin(u * math.pi * 2)),
                rot=rot, arm_l=arm_l, arm_r=arm_r, head=head, head_turn=head_turn, lean=0)


def dig(p, t0, t1, loc, rot=0):
    f0, f1 = F(t0), F(t1)
    n = max(2, int((f1 - f0) / 4) + 1)
    for i in range(n):
        u = i / (n - 1)
        f = int(round(f0 + (f1 - f0) * u))
        sw = math.sin(u * math.pi * 8)
        key_all(p, f, loc=loc, rot=rot, arm_l=35 + 38 * sw, arm_r=45 - 38 * sw,
                leg_l=-8, leg_r=8, head=12, lean=8)


def hammer(p, t0, t1, loc, rot=0):
    f0, f1 = F(t0), F(t1)
    n = max(2, int((f1 - f0) / 3) + 1)
    for i in range(n):
        u = i / (n - 1)
        f = int(round(f0 + (f1 - f0) * u))
        sw = math.sin(u * math.pi * 10)
        key_all(p, f, loc=loc, rot=rot, arm_l=20, arm_r=55 + 45 * sw,
                leg_l=-4, leg_r=4, head=8, lean=4)


def climb(p, t0, t1, x, y, z0, z1, rot=0):
    f0, f1 = F(t0), F(t1)
    n = max(2, int((f1 - f0) / 3) + 1)
    for i in range(n):
        u = i / (n - 1)
        f = int(round(f0 + (f1 - f0) * u))
        sw = math.sin(u * math.pi * 8)
        key_all(p, f, loc=(x, y, z0 + (z1 - z0) * u), rot=rot,
                arm_l=150 + 25 * sw, arm_r=150 - 25 * sw,
                leg_l=-25 + 20 * sw, leg_r=-25 - 20 * sw, head=-8, lean=8)


def point(p, t0, t1, loc, rot=0):
    f0, f1 = F(t0), F(t1)
    for i in range(3):
        u = i / 2
        f = int(round(f0 + (f1 - f0) * u))
        key_all(p, f, loc=loc, rot=rot, arm_l=8, arm_r=95, leg_l=0, leg_r=0,
                head=0, head_turn=0, lean=0)


def build_cast():
    rnd = random.Random(91)
    P = {}
    # ---- the builder / protagonist (several staging copies) -----------------
    b = make_person("builder_hill", 0, -4.5, 0, 0, "builder", 1)
    hide(b, 0, 14.0, True)
    key_all(b, 0, loc=(0, -4.5, 0), rot=0, arm_l=8, arm_r=8, head=0, lean=0)
    idle(b, 0.3, 13.5, (0, -4.5, 0), 0, arm_l=10, arm_r=6)
    P["builder_hill"] = b
    # ---- wooden-fort work crew outside the south palisade (s02 hero beat) ---
    for i, (x, y, r) in enumerate([(-6.2, -10.3, 180), (-1.4, -10.4, 170), (4.3, -10.2, 190)]):
        w = make_person(f"fort_worker_{i}", x, y, 0, r, "worker", 300 + i)
        hide(w, 0.0, 7.3, True)
        hammer(w, 0.2, 7.1, (x, y, 0), r)
        P[f"fort_worker_{i}"] = w

    b2 = make_person("builder_wall", -2.0, -13.0, 0, 90, "builder", 2)
    hide(b2, 15.0, 31.5, False)
    hammer(b2, 15.2, 17.0, (-2.0, -13.0, 0), 90)
    P["builder_wall"] = b2

    b3 = make_person("builder_raise", -10.5, -13.0, 0, 90, "builder", 3)
    hide(b3, 42.2, 49.5, False)
    hammer(b3, 42.4, 45.8, (-10.5, -13.0, 0), 90)
    P["builder_raise"] = b3

    b4 = make_person("builder_hero", 0, 9.5, 15.6, 180, "builder", 4)
    hide(b4, 89.8, 99.0, False)
    idle(b4, 90.0, 99.0, (0, 9.5, 15.6), 180, arm_l=6, arm_r=-6, head=-4)
    P["builder_hero"] = b4

    # ---- villagers ----------------------------------------------------------
    for i in range(8):
        x = rnd.uniform(-10, 10); y = rnd.uniform(-6, 6)
        if abs(x) < 4 and abs(y) < 4:
            continue
        p = make_person(f"villager_{i}", x, y, 0, rnd.uniform(0, 360), "villager", 10 + i)
        hide(p, 0, 99, True)
        idle(p, 0.0, 99.0, (x, y, 0), rnd.uniform(0, 360), head_turn=rnd.uniform(-20, 20))
        P[f"villager_{i}"] = p
    # a couple walking through the market
    for i, (a, b_) in enumerate([((5, -6), (-8, 6)), ((-6, 3), (6, 10))]):
        p = make_person(f"walk_villager_{i}", a[0], a[1], 0, 0, "villager", 30 + i)
        hide(p, 60, 99, False)
        walk(p, 60.2, 66.0, (a[0], a[1], 0), (b_[0], b_[1], 0), phase=i * .5)
        P[f"walk_villager_{i}"] = p

    # ---- guards on the wall ------------------------------------------------
    guard_spots = [(-8, 12, 8, 180), (-3, 12, 8, 180), (3, 12, 8, 180), (8, 12, 8, 180),
                   (-12, 8, 8, 90), (-12, 0, 8, 90), (12, 4, 8, -90), (12, -6, 8, -90)]
    for i, (x, y, z, r) in enumerate(guard_spots):
        p = make_person(f"guard_{i}", x, y, z, r, "guard", 40 + i)
        hide(p, 18.0, 31.2, False)
        idle(p, 18.2, 31.0, (x, y, z), r, arm_l=8, arm_r=-8, head_turn=15 if i % 2 else -15)
        P[f"guard_{i}"] = p
        late_y = 12.9 if y == 12 else y
        p2 = make_person(f"guard_late_{i}", x, late_y, 11 if z == 8 else z, r, "guard", 60 + i)
        hide(p2, 49.5, 67.5, False)
        idle(p2, 49.7, 67.3, (x, late_y, 11), r, arm_l=8, arm_r=-8, head_turn=10 if i % 2 else -10)
        P[f"guard_late_{i}"] = p2
        p3 = make_person(f"guard_final_{i}", x, y, 11, r, "guard", 80 + i)
        hide(p3, 85.5, 99.0, False)
        idle(p3, 86.0, 99.0, (x, y, 11), r, arm_l=6, arm_r=-6, head_turn=8)
        P[f"guard_final_{i}"] = p3

    # ---- southern parapet defenders (hero coverage in s07) -----------------
    for i, (x, y) in enumerate([(-4.2, -12.55), (0.0, -12.55), (4.2, -12.55)]):
        p = make_person(f"parapet_guard_{i}", x, y, 8.0, 0, "guard", 330 + i)
        hide(p, 18.0, 31.2, False)
        stance = [(18.2, 20.8, 8, -4), (21.0, 22.6, 4, 22), (22.8, 24.3, 10, -8)]
        for a, b, arm, head in stance:
            idle(p, a, b, (x, y, 8.0), 0, arm_l=8, arm_r=-8, head=head, head_turn=-8 if i % 2 else 8)
        # pop up, throw, drop behind the stone teeth
        key_all(p, F(21.2), loc=(x, y, 8.0), rot=0, arm_l=15, arm_r=145, leg_l=-6, leg_r=6, head=-12, lean=-6)
        key_all(p, F(22.1), loc=(x, y, 8.0), rot=0, arm_l=18, arm_r=18, leg_l=-4, leg_r=4, head=4, lean=2)
        key_all(p, F(23.0), loc=(x, y, 8.0), rot=0, arm_l=12, arm_r=165, leg_l=-6, leg_r=6, head=-14, lean=-8)
        P[f"parapet_guard_{i}"] = p

    # ---- sappers at the wall base -----------------------------------------
    for i, (x, y) in enumerate([(-5.0, -13.4), (-3.8, -13.6), (-2.6, -13.3)]):
        p = make_person(f"sapper_{i}", x, y, 0, 0, "raider", 350 + i)
        hide(p, 24.5, 28.4, False)
        dig(p, 24.7, 28.2, (x, y, 0), 0)
        P[f"sapper_{i}"] = p

    # ---- raiders ------------------------------------------------------------
    raider_spots = [(-14, -24, 0, 90), (-9, -27, 0, 90), (-4, -25, 0, 90),
                    (3, -26, 0, 90), (8, -24, 0, 90), (14, -28, 0, 90),
                    (-17, -31, 0, 90), (17, -32, 0, 90), (-6, -32, 0, 90),
                    (6, -33, 0, 90)]
    for i, (x, y, z, r) in enumerate(raider_spots):
        p = make_person(f"raider_{i}", x, y, z, r, "raider", 100 + i)
        hide(p, 7.2, 23.7 if i < 5 else 31.4, False)
        idle(p, 7.4, 17.4, (x, y, z), r, arm_l=10, arm_r=-10, head_turn=15 if i % 2 else -15)
        # run to the wall for the ladder attack
        if i < 5:
            walk(p, 17.6, 19.2, (x, y, z), (-4 + i * 2, -15, z), phase=i * .4)
            climb(p, 19.4, 23.6, -4 + i * 2, -15.0, z, 8.0, rot=0)
            key_all(p, F(24.0), loc=(-4 + i * 2, -15.0, 8), rot=0,
                    arm_l=150, arm_r=150, leg_l=-25, leg_r=-25, head=-8)
        else:
            idle(p, 17.5, 31.0, (x, y, z), r, arm_l=8, arm_r=-8)
        P[f"raider_{i}"] = p

    # ram crew
    for i, x in enumerate((-3.2, -1.0, 1.0, 3.2)):
        p = make_person(f"ram_crew_{i}", x, -30, 0, 90, "raider", 120 + i)
        hide(p, 49.4, 56.5, False)
        walk(p, 49.6, 53.0, (x, -30, 0), (x, -15.5, 0.15), phase=i * .5)
        idle(p, 53.2, 56.5, (x, -15.5, 0.15), 90, arm_l=25, arm_r=-25)
        P[f"ram_crew_{i}"] = p

    # camp guards / blockade
    for i in range(8):
        x = rnd.uniform(-26, 26); y = rnd.uniform(-45, -32)
        p = make_person(f"camp_raider_{i}", x, y, 0, rnd.uniform(0, 360), "raider", 140 + i)
        hide(p, 59.8, 75.0, False)
        idle(p, 60.0, 74.8, (x, y, 0), rnd.uniform(0, 360), arm_l=8, arm_r=-8)
        P[f"camp_raider_{i}"] = p

    # siege tower crew
    for i, (x, y) in enumerate([(-6, -24), (-2, -24)]):
        p = make_person(f"tower_crew_{i}", x, y, 0, 90, "raider", 160 + i)
        hide(p, 38.5, 49.4, False)
        walk(p, 38.6, 42.0, (x, y - 8, 0), (x, y, 0), phase=i * .4)
        idle(p, 42.1, 49.3, (x, y, 0), 90, arm_l=8, arm_r=-8)
        P[f"tower_crew_{i}"] = p

    # ---- workers / masons ---------------------------------------------------
    worker_spots = [(-10, -12.5, 0, 90), (-6, -12.5, 0, 90), (5, -12.5, 0, 90),
                    (10, -12.5, 0, 90), (-20, -10, 0, 0), (20, -8, 0, 180),
                    (20, 10, 0, 180), (-20, 10, 0, 0)]
    for i, (x, y, z, r) in enumerate(worker_spots):
        p = make_person(f"mason_{i}", x, y, z, r, "worker", 180 + i)
        hide(p, 14.2, 31.2, False)
        hammer(p, 14.4, 17.0, (x, y, z), r)
        P[f"mason_{i}"] = p
        # moat diggers
        p2 = make_person(f"digger_{i}", x, y, z, r, "worker", 200 + i)
        hide(p2, 31.6, 38.4, False)
        dig(p2, 31.8, 35.0, (x, y, z), r)
        P[f"digger_{i}"] = p2
        # well / granary
        p3 = make_person(f"well_worker_{i}", x, y, z, r, "worker", 220 + i)
        hide(p3, 63.6, 75.0, False)
        if i < 3:
            dig(p3, 63.8, 67.0, (7.8 + (i - 1) * 1.8, -7.6, 0), 0)
        else:
            hammer(p3, 71.5, 74.8, (-8.0 + (i - 4) * 1.4, -8.7, 0), 0)
        P[f"well_worker_{i}"] = p3

    # ---- catapult crew ------------------------------------------------------
    for i, (x, y) in enumerate([(-21, -38), (-17, -38), (-19, -35)]):
        p = make_person(f"cat_crew_{i}", x, y, 0, 90, "raider", 240 + i)
        hide(p, 74.8, 82.0, False)
        idle(p, 75.0, 76.0, (x, y, 0), 90, arm_l=10, arm_r=-10)
        key_all(p, F(76.4), loc=(x, y, 0), rot=90, arm_l=80, arm_r=-80, head=-8)
        idle(p, 77.0, 81.8, (x, y, 0), 90, arm_l=35, arm_r=-35)
        P[f"cat_crew_{i}"] = p

    # commander
    c = make_person("commander", 0, -40, 0, 0, "commander", 260)
    hide(c, 60.0, 75.0, False)
    idle(c, 60.2, 74.8, (0, -40, 0), 0, arm_l=6, arm_r=-6, head=2)
    P["commander"] = c

    return P
