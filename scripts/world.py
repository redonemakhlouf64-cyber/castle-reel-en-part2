"""Builds the desert-mesa castle world and its construction timeline.

The film is one continuous 3D scene.  Sets do not get rebuilt per shot; camera
coverage cuts through a single living location, which keeps geography, light and
continuity coherent.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

import voxel as V
from voxel import PAL, box, cylinder, ico, empty, mat, text, plane, ease, seg, lerp

FPS = 30

# global timeline keys (seconds)
T_STONE = 14.2
T_MOAT = 31.6
T_RAISE = 42.1
T_KEEP = 46.2
T_RAM = 49.6
T_GATE = 53.0
T_PORTCULLIS = 56.5
T_BLOCKADE = 60.0
T_WELL = 67.0
T_GRANARY = 71.3
T_CATAPULT = 75.0
T_IMPACT = 79.2
T_SECOND = 82.0
T_FINAL = 86.0


def F(t):
    return int(round(t * FPS))


def _rnd(seed):
    return random.Random(seed)


def _shade(c, f):
    return (max(0, min(1, c[0] * f)), max(0, min(1, c[1] * f)),
            max(0, min(1, c[2] * f)), 1)


# ---------------------------------------------------------------------------
# Terrain
# ---------------------------------------------------------------------------
def build_terrain():
    rnd = _rnd(11)
    # desert floor
    box("desert_floor", (0, 0, -14.2), (420, 420, 0.8), "sand", "Terrain")
    # wide, stepped mesa: three strata with irregular corners
    box("mesa_base", (0, 0, -11.0), (164, 164, 6.0), "rock_dark", "Terrain")
    box("mesa_mid", (0, 0, -7.2), (154, 154, 4.5), "rock", "Terrain")
    box("mesa_top", (0, 0, -3.6), (144, 144, 3.5), "sand_dark", "Terrain")
    # top surface ring where the moat will be cut
    # inner platform (inside moat)
    box("plateau_inner", (0, 0, -1.25), (27.5, 27.5, 2.5), "sand", "Terrain")
    # outer platform: four slabs around the moat ring
    for nm, loc, size in [
        ("plat_n", (0, 43.4, -1.25), (140, 52, 2.5)),
        ("plat_s", (0, -43.4, -1.25), (140, 52, 2.5)),
        ("plat_e", (43.5, 0, -1.25), (52, 35, 2.5)),
        ("plat_w", (-43.5, 0, -1.25), (52, 35, 2.5)),
    ]:
        box(nm, loc, size, "sand", "Terrain")
    # moat floor + stone lining
    box("moat_floor_n", (0, 15.5, -2.35), (36.5, 3.5, 0.4), "rock_dark", "Moat")
    box("moat_floor_s", (0, -15.5, -2.35), (36.5, 3.5, 0.4), "rock_dark", "Moat")
    box("moat_floor_e", (15.5, 0, -2.35), (3.5, 28, 0.4), "rock_dark", "Moat")
    box("moat_floor_w", (-15.5, 0, -2.35), (3.5, 28, 0.4), "rock_dark", "Moat")
    # moat retaining walls (inner and outer edges)
    for s in (-1, 1):
        for off in (13.75, 17.25):
            box(f"moat_lip_{s}_{off}", (0, s * off, -0.35), (36, 0.5, 0.7), "stone_dk", "Moat")
            box(f"moat_lipx_{s}_{off}", (s * off, 0, -0.35), (0.5, 36, 0.7), "stone_dk", "Moat")
    # sand cover hiding the moat until it is dug
    covers = []
    for nm, loc, size in [
        ("cover_n", (0, 15.5, 0.15), (36.5, 3.5, 0.3)),
        ("cover_s", (0, -15.5, 0.15), (36.5, 3.5, 0.3)),
        ("cover_e", (15.5, 0, 0.15), (3.5, 28, 0.3)),
        ("cover_w", (-15.5, 0, 0.15), (3.5, 28, 0.3)),
    ]:
        ob = box(nm, loc, size, "sand_light", "Moat")
        ob.keyframe_insert("scale", frame=F(T_MOAT - 0.2))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(T_MOAT + 0.5))
        covers.append(ob)
    # water volume (appears when the moat floods)
    water = []
    for nm, loc, size in [
        ("water_n", (0, 15.5, -1.75), (35.4, 3.45, 1.5)),
        ("water_s", (0, -15.5, -1.75), (35.4, 3.45, 1.5)),
        ("water_e", (15.5, 0, -1.75), (3.45, 27.4, 1.5)),
        ("water_w", (-15.5, 0, -1.75), (3.45, 27.4, 1.5)),
    ]:
        ob = box(nm, loc, (size[0], size[1], 0.001), "water", "Moat")
        ob.scale = (size[0], size[1], 0.001)
        ob.keyframe_insert("scale", frame=F(T_MOAT + 0.5))
        ob.scale = (size[0], size[1], size[2])
        ob.keyframe_insert("scale", frame=F(T_MOAT + 2.9))
        water.append(ob)
    # a little oasis river on the desert floor, west/south
    for i, (x, y) in enumerate([(-37, -27), (-33, -24), (-30, -20), (-27, -16), (-26, -12)]):
        ico(f"oasis_{i}", (x, y, -13.8), radius=4.2 + i * .4, subdiv=2, material="water",
            coll="Terrain", scale=(1.0, 0.7, 0.02))
    for i in range(16):
        x = rnd.uniform(-44, -24); y = rnd.uniform(-34, -8)
        if -30 < x < -24 and -18 < y < -10:
            continue
        box(f"river_bank_{i}", (x, y, -13.9), (rnd.uniform(2, 5), rnd.uniform(2, 5), 0.15),
            "green", "Terrain")
    # cliff boulders
    for i in range(30):
        side = rnd.choice([-1, 1])
        if rnd.random() < 0.5:
            x, y = side * rnd.uniform(38, 55), rnd.uniform(-50, 50)
        else:
            x, y = rnd.uniform(-50, 50), side * rnd.uniform(38, 55)
        ico(f"boulder_{i}", (x, y, rnd.uniform(-13.8, -10.0)), radius=rnd.uniform(0.8, 2.8),
            subdiv=1, material="rock", coll="Terrain", scale=(rnd.uniform(.7, 1.4), rnd.uniform(.7, 1.4), rnd.uniform(.5, 1.0)))
    # stone path from the gate, down the south face
    for i in range(12):
        box(f"path_{i}", (0, -18.5 - i * 2.2, -0.12),
            (5.0, 2.3, 0.25), "stone_lt" if i % 2 else "sand_light", "Terrain")
    return {"covers": covers, "water": water}


def build_palms():
    rnd = _rnd(23)
    spots = [(-31, -22), (-28, -16), (-38, -30), (-24, -27), (-33, -10),
             (34, -30), (30, 26), (-32, 28), (28, -34), (-40, 8)]
    for i, (x, y) in enumerate(spots):
        z = 0.0
        trunk_h = rnd.uniform(4, 7)
        for j in range(int(trunk_h / 0.7)):
            box(f"palm_{i}_trunk_{j}", (x + j * .06, y + j * .03, z + .35 + j * .7),
                (0.56, 0.56, 0.72), "wood" if j % 2 else "wood_dk", "Palms")
        top = z + trunk_h
        for k in range(7):
            a = k / 7 * math.tau
            box(f"palm_{i}_leaf_{k}", (x + math.cos(a) * 1.4, y + math.sin(a) * 1.4, top + .2),
                (2.6, 0.6, 0.12), "green", "Palms",
                rot=(0.0, 0.35 * math.sin(a), a))
        ico(f"palm_{i}_coco", (x, y, top - 0.2), radius=.35, material="wood_dk", coll="Palms")


# ---------------------------------------------------------------------------
# Walls, towers, gate
# ---------------------------------------------------------------------------
def layer_group(name, z, coll="Castle"):
    e = empty(name, (0, 0, z), coll)
    e.scale = (.001, .001, .001)
    return e


def build_wall(name, half, height, thick, build_start, build_end, material="stone",
               gate=True, coll="Castle", layer_time=0.10, collapse_gap=False):
    """Square block wall with a gate gap in the south side."""
    groups = []
    layers = int(round(height / 0.5))
    for li in range(layers):
        z = li * 0.5
        e = layer_group(f"{name}_L{li:02d}", z, coll)
        e.keyframe_insert("scale", frame=F(0))
        e.scale = (.001, .001, .001)
        e.keyframe_insert("scale", frame=F(build_start + li * layer_time))
        e.scale = (1, 1, 1)
        e.keyframe_insert("scale", frame=F(min(build_end, build_start + li * layer_time + 0.45)))
        groups.append(e)
        # blocks, all four sides
        t = thick
        for x in range(-half, half):
            for y in (-half, half - 1):
                if gate and y == -half and abs(x + .5) < 3.0 and z < 6.0:
                    continue
                if collapse_gap and y == -half and -6 <= x < -2:
                    continue
                _stone_block(f"{name}_s_{li}_{x}_{y}", e, x + .5, y + .5, .25,
                             1.0, t, 0.5, material, li, x, y)
        for y in range(-half + 1, half - 1):
            for x in (-half, half - 1):
                _stone_block(f"{name}_e_{li}_{x}_{y}", e, x + .5, y + .5, .25,
                             t, 1.0, 0.5, material, li, x, y)
        # lintel over gate
        if gate and 6.0 <= z < 8.0:
            for x in range(-3, 3):
                if x < -half or x >= half:
                    continue
                _stone_block(f"{name}_lintel_{li}_{x}", e, x + .5, -half + .5, .25,
                             1.0, t, .5, "stone_lt", li, x, 0)
    return groups


def _stone_block(name, parent, x, y, z, sx, sy, sz, material, li, bx, by):
    rnd = _rnd(1000 + li * 131 + bx * 17 + by * 7)
    variants = [material, "stone_lt", "stone_dk", "stone"]
    m = variants[rnd.randrange(len(variants))]
    ob = box(name, (x, y, z), (sx * .99, sy * .99, sz * .96), m, "Castle",
             parent=parent, local=parent is not None)
    return ob


def build_collapse_patch():
    """Stone facing filling the future breach; at 28.5 s it breaks away in a wave."""
    rnd = _rnd(444)
    for li in range(16):
        z = li * .5 + .25
        start = T_STONE + li * .10
        end = min(T_STONE + 2.4, start + .45)
        for bx in range(-6, -2):
            x = bx + .5
            y = -12 + .5
            ob = _stone_block(f"collapse_fill_{li}_{bx}", None, x, y, z, 1.0, 1.5, .5,
                              "stone", li, bx, 0)
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(0))
            ob.keyframe_insert("scale", frame=F(start))
            ob.scale = (.99, 1.485, .48)
            ob.keyframe_insert("scale", frame=F(end))
            # collapse wave climbs from bottom-left to top-right
            tc = 28.48 + li * .035 + (-3 - bx) * .025
            dit = (x + rnd.uniform(-.9, .9), y - rnd.uniform(.5, 2.6),
                   rnd.uniform(.2, .7))
            drot = (rnd.uniform(-1.4, 1.4), rnd.uniform(-.9, .9), rnd.uniform(-.9, .9))
            ob.keyframe_insert("location", frame=F(tc))
            ob.keyframe_insert("scale", frame=F(tc))
            ob.location = dit
            ob.keyframe_insert("location", frame=F(tc + .62))
            ob.rotation_euler = drot
            ob.keyframe_insert("rotation_euler", frame=F(tc + .62))


def build_merlons(name, half, z, height=1.2, thick=1.5, build_start=18.2, build_end=19.8,
                  material="stone_lt", coll="Castle", gate=True):
    e = layer_group(name, z, coll)
    e.keyframe_insert("scale", frame=F(0))
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(build_start))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(build_end))
    for i, x in enumerate(range(-half, half, 2)):
        for y in (-half, half - 1):
            if gate and y == -half and abs(x + .5) < 3:
                continue
            box(f"{name}_s_{i}_{y}", (x + .6, y + .5, .6), (1.1, thick, height),
                material, coll, parent=e, local=True)
        for y in range(-half + 2, half - 2, 2):
            box(f"{name}_e_{i}", (half - .5, y + .5, .6), (thick, 1.1, height),
                material, coll, parent=e, local=True)
            box(f"{name}_w_{i}", (-half + .5, y + .5, .6), (thick, 1.1, height),
                material, coll, parent=e, local=True)
    return e


def round_tower(name, x, y, radius, height, build_start, build_end, coll="Castle",
                bullet=0.0, material="stone"):
    e = empty(name, (x, y, 0), coll)
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(build_start))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(build_end))
    body = cylinder(name + "_body", (0, 0, height / 2), radius=radius, depth=height,
                    verts=16, material=material, coll=coll, parent=e, local=True)
    # stone courses
    for k in range(1, int(height / 2)):
        cylinder(f"{name}_band_{k}", (0, 0, k * 2.0), radius=radius * 1.012, depth=0.12,
                 verts=16, material="stone_dk", coll=coll, parent=e, local=True)
    # top ring + merlons
    top = cylinder(name + "_top", (0, 0, height + .05), radius=radius + .18, depth=.5,
                   verts=16, material="stone_lt", coll=coll, parent=e, local=True)
    for k in range(8):
        a = k / 8 * math.tau
        box(f"{name}_m_{k}", (math.cos(a) * (radius + .05), math.sin(a) * (radius + .05), height + .55),
            (1.0, .7, 1.1), material, coll,
            rot=(0, 0, a), parent=e, local=True)
    # arrow slits
    for k in range(3):
        a = math.radians(180 + k * 25)
        box(f"{name}_slit_{k}", (math.cos(a) * (radius + .01), math.sin(a) * (radius + .01), height * .55),
            (.18, .45, 1.1), "black", coll, rot=(0, 0, a), parent=e, local=True)
    return e


def build_castle():
    # inner wall x/y +-12, 8 m high
    build_wall("inner_wall", 12, 8.0, 1.5, T_STONE, T_STONE + 2.4, material="stone",
               collapse_gap=True)
    build_collapse_patch()
    build_merlons("inner_merlons", 12, 8.0, build_start=18.0, build_end=19.4)
    # upper wall extension (raised after the siege tower)
    build_wall("inner_upper", 12, 3.0, 1.5, T_RAISE, T_RAISE + 2.2, material="stone_lt", layer_time=.16)
    # upper walls need to sit on top: shift the layer empties up
    for ob in bpy.data.collections.get("Castle").objects:
        if ob.name.startswith("inner_upper_L"):
            ob.location.z += 8.0
    build_merlons("inner_top_merlons", 12, 11.0, build_start=T_RAISE + 1.2, build_end=T_RAISE + 2.6,
                  material="stone_lt")
    # projecting parapet walk so the late-night sentries stand clearly on top
    walk = empty("upper_walk", (0, 0, 0), "Castle")
    walk.scale = (.001, .001, .001)
    walk.keyframe_insert("scale", frame=F(0))
    walk.keyframe_insert("scale", frame=F(T_RAISE + 1.0))
    walk.scale = (1, 1, 1)
    walk.keyframe_insert("scale", frame=F(T_RAISE + 2.4))
    for nm, loc, size in [
        ("n", (0, 12.95, 10.8), (25.6, 1.4, .4)),
        ("s", (0, -12.95, 10.8), (25.6, 1.4, .4)),
        ("e", (12.95, 0, 10.8), (1.4, 25.6, .4)),
        ("w", (-12.95, 0, 10.8), (1.4, 25.6, .4)),
    ]:
        box(f"upper_walk_{nm}", loc, size, "stone_lt", "Castle",
            parent=walk, local=True)
    # lower merlons vanish when the wall is raised
    for ob in bpy.data.collections.get("Castle").objects:
        if ob.name.startswith("inner_merlons"):
            ob.keyframe_insert("scale", frame=F(T_RAISE - .4))
            ob.scale = (1, 1, 1)
            ob.keyframe_insert("scale", frame=F(T_RAISE - .4))
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(T_RAISE + .2))
    # corner towers
    for sx in (-1, 1):
        for sy in (-1, 1):
            round_tower(f"inner_tower_{sx}_{sy}", sx * 12, sy * 12, 3.1, 12.0,
                        T_STONE + .4, T_STONE + 2.8)
    # gatehouse towers
    for sx in (-1, 1):
        e = empty(f"gate_tower_{sx}", (sx * 4.2, -12, 0), "Castle")
        e.scale = (.001, .001, .001)
        e.keyframe_insert("scale", frame=F(T_STONE + .5))
        e.scale = (1, 1, 1)
        e.keyframe_insert("scale", frame=F(T_STONE + 2.8))
        box(f"gate_tower_body_{sx}", (0, 0, 6), (3.0, 2.2, 12), "stone", "Castle", parent=e, local=True)
        for k in range(4):
            box(f"gate_tower_m_{sx}_{k}", (0, 0, 12.4), (.8, 2.2, 1.2) if k % 2 else (3.0, .7, 1.2),
                "stone_lt", "Castle", parent=e, local=True,
                rot=(0, 0, 0) if k % 2 else (0, 0, math.pi / 2))
    # gate arch / lintel (appear with the stone gatehouse, not before)
    gh = empty("gate_house_group", (0, 0, 0), "Castle")
    gh.scale = (.001, .001, .001)
    gh.keyframe_insert("scale", frame=F(0))
    gh.keyframe_insert("scale", frame=F(T_STONE - .1))
    gh.scale = (1, 1, 1)
    gh.keyframe_insert("scale", frame=F(T_STONE + .5))
    box("gate_lintel", (0, -12, 7.0), (6.4, 2.0, 2.0), "stone_lt", "Castle", parent=gh, local=True)
    for i in range(5):
        box(f"gate_arch_{i}", (-2.0 + i * 1.0, -13.0, 5.3), (0.8, 0.7, 1.0),
            "stone" if i % 2 else "stone_dk", "Castle", parent=gh, local=True)
    # keep
    build_keep()
    # second outer wall (larger, built late)
    build_wall("outer_wall", 26, 10.0, 2.0, T_SECOND, T_SECOND + 2.8, material="stone")
    for sx in (-1, 1):
        for sy in (-1, 1):
            round_tower(f"outer_tower_{sx}_{sy}", sx * 26, sy * 26, 4.0, 14.0,
                        T_SECOND + .3, T_SECOND + 3.0)
    build_merlons("outer_merlons", 26, 10.0, build_start=T_SECOND + 1.8,
                  build_end=T_SECOND + 3.4, material="stone_lt")
    # outer gatehouse
    for sx in (-1, 1):
        ge = empty(f"outer_gate_group_{sx}", (sx * 4.2, -26, 0), "Castle")
        ge.scale = (.001, .001, .001)
        ge.keyframe_insert("scale", frame=F(T_SECOND + .5))
        ge.scale = (1, 1, 1)
        ge.keyframe_insert("scale", frame=F(T_SECOND + 2.6))
        box(f"outer_gate_tower_{sx}", (0, 0, 6.0), (3.2, 2.4, 12.0),
            "stone", "Castle", parent=ge, local=True)
    gl = empty("outer_lintel_group", (0, -26, 0), "Castle")
    gl.scale = (.001, .001, .001)
    gl.keyframe_insert("scale", frame=F(T_SECOND + .5))
    gl.scale = (1, 1, 1)
    gl.keyframe_insert("scale", frame=F(T_SECOND + 2.6))
    box("outer_lintel", (0, 0, 10.5), (6.4, 2.2, 2.0), "stone_lt", "Castle", parent=gl, local=True)


def build_keep():
    e = empty("keep", (0, 8, 0), "Castle")
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(T_KEEP))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(T_KEEP + 3.0))
    box("keep_body", (0, 0, 7.0), (12, 9, 14), "stone", "Castle", parent=e, local=True)
    box("keep_upper", (0, 0, 14.6), (10, 7, 1.2), "stone_lt", "Castle", parent=e, local=True)
    for x in range(-5, 5, 2):
        box(f"keep_m_s_{x}", (x + .5, -4.5, 15.6), (1.1, 1.0, 1.4), "stone_lt", "Castle", parent=e, local=True)
        box(f"keep_m_n_{x}", (x + .5, 4.5, 15.6), (1.1, 1.0, 1.4), "stone_lt", "Castle", parent=e, local=True)
    for y in range(-4, 4, 2):
        box(f"keep_m_e_{y}", (5.0, y + .5, 15.6), (1.0, 1.1, 1.4), "stone_lt", "Castle", parent=e, local=True)
        box(f"keep_m_w_{y}", (-5.0, y + .5, 15.6), (1.0, 1.1, 1.4), "stone_lt", "Castle", parent=e, local=True)
    # door, windows, banners
    box("keep_door", (0, -4.55, 2.6), (2.4, .25, 5.0), "wood_dk", "Castle", parent=e, local=True)
    box("keep_door_frame", (0, -4.62, 5.2), (3.0, .3, .5), "stone_lt", "Castle", parent=e, local=True)
    for z in (5.5, 9.5, 12.0):
        for x in (-3.5, 3.5):
            box(f"keep_win_{z}_{x}", (x, -4.58, z), (0.8, .2, 1.4), "wood_dk", "Castle", parent=e, local=True)
    for sx in (-1, 1):
        box(f"banner_{sx}", (sx * 5.3, -3.0, 10.0), (2.0, .12, 5.0), "red", "Castle", parent=e, local=True)
        box(f"banner_gold_{sx}", (sx * 5.3, -3.08, 10.9), (.5, .12, .5), "gold", "Castle", parent=e, local=True)
    # roof flag
    box("flag_pole", (-5.2, 8.0, 21.0), (.12, .12, 8), "wood_dk", "Castle", parent=e, local=True)
    box("flag", (-4.0, 8.0, 24.0), (2.4, .06, 1.5), "red_lt", "Castle", parent=e, local=True)
    return e


def build_palisade():
    # first wooden castle: a ring of logs with a gate
    e = empty("palisade", (0, 0, 0), "Wood")
    e.scale = (1, 1, 1)
    rnd = _rnd(5)
    for side in range(4):
        for i in range(-9, 9):
            if side == 2 and abs(i) < 2:
                continue
            if side == 0:
                x, y = i + .5, -9
            elif side == 1:
                x, y = i + .5, 9
            elif side == 2:
                x, y = -9, i + .5
            else:
                x, y = 9, i + .5
            h = 3.2 + rnd.uniform(-.25, .35)
            box(f"palisade_log_{side}_{i}", (x, y, h / 2), (.62, .62, h),
                "wood" if (i + side) % 2 else "wood_lt", "Wood", parent=e, local=True)
            ico(f"palisade_tip_{side}_{i}", (x, y, h + .12), radius=.4, subdiv=1,
                material="wood_dk", coll="Wood", scale=(.8, .8, .5), parent=e, local=True)
    # two gate posts and a simple crossbar
    for sx in (-1.8, 1.8):
        box(f"palisade_gate_post_{sx}", (sx, -9.0, 1.9), (.7, .7, 3.8), "wood_dk", "Wood", parent=e, local=True)
    box("palisade_gate_bar", (0, -9.0, 3.0), (3.6, .4, .5), "wood_dk", "Wood", parent=e, local=True)
    # hide / char after the fire
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(10.4))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(11.0))
    e.scale = (1, 1, .28)
    e.keyframe_insert("scale", frame=F(14.0))
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(16.0))
    return e


def build_house():
    e = empty("starter_house", (0, 1.5, 0), "Village")
    box("house_body", (0, 0, 2.0), (6.0, 5.0, 4.0), "stone", "Village", parent=e, local=True)
    box("house_roof", (0, 0, 4.7), (7.0, 6.0, .8), "wood_dk", "Village", parent=e, local=True)
    for i in range(3):
        box(f"house_roof_tier_{i}", (0, 0, 5.1 + i * .55), (6.2 - i, 5.2 - i, .5),
            "terracotta" if "terracotta" in PAL else "red", "Village", parent=e, local=True)
    box("house_door", (0, -2.52, 1.7), (1.8, .2, 3.2), "wood", "Village", parent=e, local=True)
    for x in (-1.7, 1.7):
        box(f"house_window_{x}", (x, -2.54, 2.8), (1.0, .15, .9), "wood_dk", "Village", parent=e, local=True)
    return e


def build_gate():
    # wooden gate leaf, hinged at the bottom for the break
    g = empty("gate_leaf", (0, -11.9, 0.2), "Gate")
    for i in range(8):
        box(f"gate_plank_{i}", (-2.4 + i * .68, 0, 2.7), (.62, .35, 5.2),
            "wood" if i % 2 else "wood_lt", "Gate", parent=g, local=True)
    box("gate_iron_1", (0, -.2, 1.4), (5.2, .15, .3), "iron", "Gate", parent=g, local=True)
    box("gate_iron_2", (0, -.2, 4.1), (5.2, .15, .3), "iron", "Gate", parent=g, local=True)
    # the gate splinters under the ram, then the portcullis takes over
    g.scale = (.001, .001, .001)
    g.keyframe_insert("scale", frame=F(0))
    g.keyframe_insert("scale", frame=F(T_STONE - .2))
    g.scale = (1, 1, 1)
    g.keyframe_insert("scale", frame=F(T_STONE))
    g.keyframe_insert("scale", frame=F(T_GATE + .3))
    g.rotation_euler = (0, 0, 0)
    g.keyframe_insert("rotation_euler", frame=F(T_GATE + .3))
    g.rotation_euler = (math.radians(-9), 0, math.radians(2))
    g.keyframe_insert("rotation_euler", frame=F(T_GATE + 1.6))
    g.scale = (.001, .001, 1)
    g.keyframe_insert("scale", frame=F(T_GATE + 2.2))
    # splinters
    rnd = _rnd(303)
    for i in range(14):
        x = rnd.uniform(-2.4, 2.4); y = -12.1 + rnd.uniform(-.3, .3); z = rnd.uniform(.6, 5.0)
        sp = box(f"gate_splinter_{i}", (x, y, z), (rnd.uniform(.08, .22), rnd.uniform(.08, .2), rnd.uniform(.3, 1.0)),
                 "wood_lt" if i % 2 else "wood", "FX")
        sp.rotation_euler = (rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 1))
        sp.scale = (.001, .001, .001)
        sp.keyframe_insert("scale", frame=F(0))
        sp.keyframe_insert("scale", frame=F(T_GATE + 1.4))
        sp.scale = (rnd.uniform(.08, .22), rnd.uniform(.08, .2), rnd.uniform(.3, 1.0))
        sp.keyframe_insert("scale", frame=F(T_GATE + 1.5))
        sp.location = (x, y, z); sp.keyframe_insert("location", frame=F(T_GATE + 1.4))
        sp.location = (x + rnd.uniform(-2, 2), y + rnd.uniform(-1, 1), z + rnd.uniform(-1, 1))
        sp.keyframe_insert("location", frame=F(T_GATE + 3.0))
        sp.scale = (.001, .001, .001); sp.keyframe_insert("scale", frame=F(T_GATE + 3.2))
    # portcullis grid, starts hidden above, drops at T_PORTCULLIS
    p = empty("portcullis", (0, -11.65, 6.0), "Gate")
    p.scale = (.001, .001, .001)
    p.keyframe_insert("scale", frame=F(0))
    p.keyframe_insert("scale", frame=F(T_PORTCULLIS - .2))
    p.scale = (1, 1, 1)
    p.keyframe_insert("scale", frame=F(T_PORTCULLIS + .1))
    for x in range(-2, 3):
        box(f"port_bar_v_{x}", (x * 1.1, 0, 0), (.16, .16, 6.0), "iron", "Gate", parent=p, local=True)
    for z in range(0, 6):
        box(f"port_bar_h_{z}", (0, 0, -3.0 + z * 1.0), (5.4, .14, .14), "iron", "Gate", parent=p, local=True)
    for x in (-2.4, 2.4):
        box(f"port_spike_{x}", (x, 0, -3.1), (.2, .2, .7), "iron_lt", "Gate", parent=p, local=True)
    # animate the portcullis sliding down
    p.location.z = 9.0
    p.keyframe_insert("location", frame=F(T_PORTCULLIS - .2))
    p.location.z = 6.0
    p.keyframe_insert("location", frame=F(T_PORTCULLIS + .1))
    p.location.z = 0.2
    p.keyframe_insert("location", frame=F(T_PORTCULLIS + 1.4))
    # drawbridge, hinged at the north edge
    d = empty("drawbridge", (0, -13.7, 0.2), "Gate")
    d.scale = (.001, .001, .001)
    d.keyframe_insert("scale", frame=F(0))
    d.keyframe_insert("scale", frame=F(T_MOAT - .2))
    d.scale = (1, 1, 1)
    d.keyframe_insert("scale", frame=F(T_MOAT))
    for i in range(7):
        box(f"bridge_plank_{i}", (0, -i * .55, 0), (5.0, .5, .25),
            "wood" if i % 2 else "wood_lt", "Gate", parent=d, local=True)
    box("bridge_beam_l", (-2.3, -1.8, -.2), (.3, 3.8, .3), "wood_dk", "Gate", parent=d, local=True)
    box("bridge_beam_r", (2.3, -1.8, -.2), (.3, 3.8, .3), "wood_dk", "Gate", parent=d, local=True)
    d.rotation_euler = (0, 0, 0)
    d.keyframe_insert("rotation_euler", frame=F(0))
    d.keyframe_insert("rotation_euler", frame=F(T_PORTCULLIS + .3))
    d.rotation_euler = (math.radians(-72), 0, 0)
    d.keyframe_insert("rotation_euler", frame=F(T_PORTCULLIS + 1.7))
    # a charred wooden beam kept as a memorial (final loop shot)
    cb = empty("charred_beam", (6.2, -10.4, 0), "Gate")
    for i in range(4):
        b = box(f"charred_plank_{i}", (0, 0, 1.0 + i * .08), (.38, 2.6, .18),
                "wood_dk" if i % 2 else "black", "Gate", parent=cb, local=True,
                rot=(0, math.radians(78), math.radians(8)))
    # a single surviving ember glows on the charred timber for the loop shot
    ember_mat = mat("ember", (0.85, 0.12, 0.008, 1), rough=.55,
                    emit=(1.0, 0.16, 0.008, 1.0), emit_strength=1.35)
    em = ico("loop_ember", (6.52, -9.95, 1.46), radius=.045, subdiv=2,
             material=ember_mat, coll="FX", scale=(1, 1, 1))
    em.scale = (.001, .001, .001)
    em.keyframe_insert("scale", frame=F(0))
    em.keyframe_insert("scale", frame=F(96.48))
    for t, sc in [(96.62, 1.0), (97.3, .78), (98.0, 1.15), (98.6, .82), (99.0, 1.0)]:
        em.scale = (sc, sc, sc)
        em.keyframe_insert("scale", frame=F(t))
    # chains (simple vertical iron lines from the gatehouse).  They belong to
    # the stone gatehouse, so keep them out of the early wooden-fort shots.
    for sx in (-2.3, 2.3):
        for k in range(8):
            ch = box(f"chain_{sx}_{k}", (sx, -12.5, 6.8 - k * .55), (.09, .09, .55),
                     "iron_lt", "Gate")
            ch.scale = (.001, .001, .001)
            ch.keyframe_insert("scale", frame=F(0))
            ch.keyframe_insert("scale", frame=F(T_STONE + .8))
            ch.scale = (.09, .09, .55)
            ch.keyframe_insert("scale", frame=F(T_STONE + 1.0))
    return g, p, d


# ---------------------------------------------------------------------------
# Village, farms, camp, siege engines
# ---------------------------------------------------------------------------
def build_village():
    rnd = _rnd(31)
    # modest flat-roof houses inside the outer ward
    specs = [(20.5, -5, 4, 3.5), (24, 3, 3.5, 3), (19, 11, 3, 4),
             (-20.5, -3, 4, 3.5), (-18, 7, 3, 3), (8, 18, 4, 3),
             (-7, 19, 3.5, 3.2), (-19, -12, 3, 3), (25, -12, 3.5, 3)]
    for i, (x, y, w, d) in enumerate(specs):
        e = empty(f"village_house_{i}", (x, y, 0), "Village")
        box(f"vhouse_body_{i}", (0, 0, 1.6), (w, d, 3.2), "sand_light" if i % 2 else "stone_lt", "Village", parent=e, local=True)
        box(f"vhouse_roof_{i}", (0, 0, 3.35), (w + .5, d + .5, .3), "wood_dk", "Village", parent=e, local=True)
        box(f"vhouse_door_{i}", (0, -d / 2 - .02, 1.0), (1.0, .12, 2.0), "wood", "Village", parent=e, local=True)
        box(f"vhouse_win_{i}", (w / 3, -d / 2 - .03, 2.0), (.7, .1, .7), "wood_dk", "Village", parent=e, local=True)
        # awning
        box(f"vhouse_awning_{i}", (0, -d / 2 - .45, 2.7), (w + .8, .15, 1.3),
            "teal" if i % 3 == 0 else ("red" if i % 3 == 1 else "wheat"), "Village",
            parent=e, local=True, rot=(math.radians(-18), 0, 0))
        # roof clutter
        box(f"vhouse_crate_{i}", (w * .3, d * .25, 3.65), (.7, .7, .7), "wood", "Village", parent=e, local=True)
    # market stalls
    for i, (x, y, c) in enumerate([(24, -6, "teal"), (28, 2, "red"), (-23, -6, "wheat")]):
        e = empty(f"stall_{i}", (x, y, 0), "Village")
        for sx in (-1.3, 1.3):
            for sy in (-1, 1):
                box(f"stall_post_{i}_{sx}_{sy}", (sx, sy, 1.2), (.12, .12, 2.4), "wood_dk", "Village", parent=e, local=True)
        box(f"stall_awning_{i}", (0, 0, 2.5), (3.2, 2.6, .12), c, "Village", parent=e, local=True,
            rot=(math.radians(7), 0, 0))
        box(f"stall_counter_{i}", (0, -.8, .65), (2.7, .8, .5), "wood", "Village", parent=e, local=True)
        for k in range(3):
            ico(f"stall_fruit_{i}_{k}", (-.7 + k * .7, -.8, 1.05), radius=.22,
                material="orange" if k % 2 else "red_lt", coll="Village", parent=e, local=True)
    # wells, barrels, crates, carts
    for i, (x, y) in enumerate([(-6, -2), (10, 6), (15, 10), (-12, 4)]):
        cylinder(f"barrel_{i}", (x, y, .55), radius=.45, depth=1.1, verts=10,
                 material="wood_dk", coll="Props")
        box(f"barrel_band_{i}", (x, y, .55), (.98, .98, .1), "iron", "Props")
    for i, (x, y) in enumerate([(11, -2), (12.5, -1), (-13, -6), (-14, -5)]):
        box(f"crate_{i}", (x, y, .5), (.9, .9, 1.0), "wood", "Props")
    build_well()
    build_granary()


def build_well():
    # stone ring, dark shaft, water at the bottom (water appears at T_WELL)
    e = empty("well", (7.8, -4.0, 0), "Village")
    for i in range(12):
        a = i / 12 * math.tau
        box(f"well_stone_{i}", (math.cos(a) * 1.15, math.sin(a) * 1.15, .4),
            (.62, .62, .8), "stone_lt" if i % 2 else "stone", "Village",
            rot=(0, 0, a), parent=e, local=True)
    box("well_rim", (0, 0, .75), (3.0, 3.0, .25), "stone", "Village", parent=e, local=True)
    box("well_shaft", (0, 0, -1.0), (2.0, 2.0, 2.0), "rock_dark", "Village", parent=e, local=True)
    w = box("well_water", (0, 0, -1.55), (1.7, 1.7, .01), "water", "Village", parent=e, local=True)
    w.scale = (1.7, 1.7, .001)
    w.keyframe_insert("scale", frame=F(T_WELL))
    w.scale = (1.7, 1.7, .2)
    w.keyframe_insert("scale", frame=F(T_WELL + 2.0))
    # timber frame and bucket
    for sx in (-1.2, 1.2):
        box(f"well_post_{sx}", (sx, 0, 1.7), (.16, .16, 2.2), "wood_dk", "Village", parent=e, local=True)
    box("well_beam", (0, 0, 2.8), (2.8, .18, .18), "wood", "Village", parent=e, local=True)
    box("well_bucket", (0, 0, 1.6), (.45, .45, .5), "wood", "Village", parent=e, local=True)
    # rope
    box("well_rope", (0, 0, 2.2), (.04, .04, 1.2), "cloth", "Village", parent=e, local=True)


def build_granary():
    e = empty("granary", (-8.0, -5.2, 0), "Village")
    box("granary_body", (0, 0, 1.8), (5.5, 4.5, 3.6), "sand_light", "Village", parent=e, local=True)
    box("granary_roof", (0, 0, 3.75), (6.2, 5.2, .35), "wood_dk", "Village", parent=e, local=True)
    box("granary_door", (0, -2.28, 1.2), (1.6, .12, 2.4), "wood", "Village", parent=e, local=True)
    # golden sacks stacked outside the open east side (2 deep x 5 long x 2 high)
    sacks = []
    for i in range(4):
        for j in range(5):
            sx = 3.05 + (i // 2) * .72
            sz = .55 + (i % 2) * .92
            s = box(f"grain_sack_{i}_{j}", (sx, -1.7 + j * .85, sz),
                    (.7, .8, .95), "wheat_lt", "Village", parent=e, local=True,
                    rot=(0, 0, .07 * (i - j)))
            s.scale = (.001, .001, .001)
            s.keyframe_insert("scale", frame=F(T_GRANARY + j * .12))
            s.scale = (.7, .85, 1.0)
            s.keyframe_insert("scale", frame=F(T_GRANARY + .5 + j * .12))
            sacks.append(s)
    # low timber canopy over the wheat store
    box("granary_store_roof", (3.45, 0, 3.25), (2.0, 5.0, .22), "wood", "Village", parent=e, local=True)
    for sy in (-2.2, 2.2):
        box(f"granary_store_post_{sy}", (4.25, sy, 1.6), (.16, .16, 3.2), "wood_dk", "Village", parent=e, local=True)
    return sacks


def build_farms():
    rnd = _rnd(41)
    plots = [(19, -9, 4.5, 6.0), (19, 1, 4.5, 6.0), (12, 19, 5.0, 4.0),
             (-14, 18, 5.0, 4.0), (-22, 12, 4.0, 5.0), (24, 16, 5.0, 5.0),
             (-25, -16, 6.0, 4.0), (26, -18, 6.0, 4.0)]
    # desert fields for the final reveal
    for k in range(9):
        x = -34 + k * 8
        plots.append((x, -30, 6.0, 12.0))
    for pi, (cx, cy, w, d) in enumerate(plots):
        e = empty(f"farm_{pi}", (cx, cy, 0 if abs(cy) < 27 else -14), "Farms")
        box(f"farm_soil_{pi}", (0, 0, .05), (w, d, .18), "wood_dk" if pi % 3 else "sand_dark", "Farms", parent=e, local=True)
        rows = int(d / .7)
        cols = int(w / .7)
        for r in range(rows):
            for c in range(cols):
                if rnd.random() < .18:
                    continue
                ob = box(f"wheat_{pi}_{r}_{c}", (0, 0, .55),
                         (.12, .12, .9), "wheat" if (r + c) % 3 else "green_lt",
                         "Farms", parent=e, local=True)
                ob.location = (-w / 2 + .45 + c * .7, -d / 2 + .45 + r * .7, .55)
                # grow in late, staggered by plot
                s = ob.scale.copy()
                ob.scale = (.001, .001, .001)
                ob.keyframe_insert("scale", frame=F(0))
                ob.scale = (0.001, 0.001, 0.001)
                ob.keyframe_insert("scale", frame=F(T_GRANARY + pi * .12))
                ob.scale = s
                ob.keyframe_insert("scale", frame=F(T_GRANARY + 2.0 + pi * .12))
    return plots


def build_camp():
    rnd = _rnd(51)
    # enemy tents on the desert floor south of the mesa
    for i in range(9):
        x = rnd.uniform(-30, 30); y = rnd.uniform(-52, -34)
        if abs(x) < 8 and y > -44:
            continue
        e = empty(f"tent_{i}", (x, y, 0), "Camp")
        h = rnd.uniform(2.4, 3.6)
        box(f"tent_cloth_{i}", (0, 0, h / 2), (rnd.uniform(3, 5), rnd.uniform(3, 5), h),
            "red" if i % 3 == 0 else ("cloth" if i % 3 == 1 else "teal"), "Camp", parent=e, local=True)
        # pyramid-ish top
        ico(f"tent_top_{i}", (0, 0, h + .1), radius=1.2, subdiv=1, material="wood_dk",
            coll="Camp", scale=(1.4, 1.4, .5), parent=e, local=True)
        box(f"tent_pole_{i}", (0, 0, h + 1.0), (.08, .08, 2.0), "wood_dk", "Camp", parent=e, local=True)
        # campfire
        if i % 3 == 0:
            fire_pit(e, i)
    # enemy palisade stakes / banners
    for i in range(18):
        x = -34 + i * 4
        y = -34
        box(f"camp_stake_{i}", (x, y, 1.2), (.3, .3, 2.4), "wood_dk", "Camp",
            rot=(0, 0, rnd.uniform(-.1, .1)))
    # command tent
    e = empty("command_tent", (0, -46, 0), "Camp")
    box("command_tent_body", (0, 0, 2.2), (6.5, 5.0, 4.4), "red", "Camp", parent=e, local=True)
    ico("command_tent_top", (0, 0, 4.5), radius=1.6, subdiv=1, material="red_lt",
        coll="Camp", scale=(2.0, 1.6, .6), parent=e, local=True)
    for sx in (-3.7, 3.7):
        box(f"command_banner_{sx}", (sx, -2.4, 4.0), (.15, .15, 6.0), "wood_dk", "Camp", parent=e, local=True)
        box(f"command_flag_{sx}", (sx + .8, -2.4, 6.4), (1.6, .08, 1.1), "black", "Camp", parent=e, local=True)
    # hero campfires either side of the command tent (clearly read in s18)
    for k, (x, y) in enumerate([(7.6, -42.4), (-7.8, -42.0), (5.4, -49.6)]):
        fe = empty(f"hero_campfire_{k}", (x, y, 0), "Camp")
        fire_pit(fe, 90 + k)


def fire_pit(parent, i):
    for k in range(3):
        a = k / 3 * math.tau
        box(f"fire_log_{i}_{k}", (math.cos(a) * .5, math.sin(a) * .5, .12),
            (1.1, .22, .22), "wood_dk", "Camp", rot=(0, 0, a), parent=parent, local=True)
    ico(f"fire_{i}", (0, 0, .65), radius=.5, subdiv=1, material="fire",
        coll="Camp", scale=(.8, .8, 1.4), parent=parent, local=True)


def build_siege_tower():
    e = empty("siege_tower", (-4, -43, 0), "Siege")
    # move into position during the reveal / before the wall raise
    e.location = (-4, -43, 0)
    e.keyframe_insert("location", frame=F(0))
    e.keyframe_insert("location", frame=F(38.4))
    e.location = (-4, -25.5, 0)
    e.keyframe_insert("location", frame=F(42.0))
    # frame
    for sx in (-3, 3):
        for sy in (-2.2, 2.2):
            box(f"st_frame_{sx}_{sy}", (sx, sy, 9), (.35, .35, 18), "wood_dk", "Siege", parent=e, local=True)
    for z in (3, 8, 13, 17):
        box(f"st_ring_x_{z}", (0, -2.2, z), (6.4, .3, .3), "wood", "Siege", parent=e, local=True)
        box(f"st_ring_y_{z}", (0, 2.2, z), (6.4, .3, .3), "wood", "Siege", parent=e, local=True)
    for z in (3, 8, 13, 17):
        for sx in (-3, 3):
            box(f"st_side_{z}_{sx}", (sx, 0, z), (.3, 4.6, .3), "wood", "Siege", parent=e, local=True)
    # platform, ladder, roof
    box("st_platform", (0, 0, 17.2), (7.0, 5.2, .35), "wood_lt", "Siege", parent=e, local=True)
    for x in (-2.6, 2.6):
        box(f"st_ladder_rail_{x}", (x, 2.4, 8.4), (.2, .2, 16.0), "wood", "Siege", parent=e, local=True)
    for y in range(1, 17):
        box(f"st_ladder_rung_{y}", (0, 2.4, y), (5.0, .15, .15), "wood_lt", "Siege", parent=e, local=True)
    # wheels
    for sx in (-3.2, 3.2):
        cylinder(f"st_wheel_{sx}", (sx, 0, 1.2), radius=1.2, depth=.35, verts=12,
                 material="wood_dk", coll="Siege", rot=(0, math.pi / 2, 0), parent=e, local=True)
    # hide before its reveal (scale root, so all children disappear)
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(38.4))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(38.5))
    return e


def build_ram():
    e = empty("battering_ram", (0, -34, 0), "Siege")
    e.keyframe_insert("location", frame=F(0))
    e.keyframe_insert("location", frame=F(49.5))
    e.location = (0, -27.0, 0)
    e.keyframe_insert("location", frame=F(51.0))
    e.location = (0, -14.5, 0.0)
    e.keyframe_insert("location", frame=F(53.0))
    # roof frame
    for sx in (-2.0, 2.0):
        box(f"ram_post_{sx}", (sx, 0, 1.6), (.25, .25, 3.2), "wood_dk", "Siege", parent=e, local=True)
    box("ram_roof", (0, 0, 3.4), (4.6, 5.0, .3), "wood", "Siege", parent=e, local=True)
    for sx in (-2.0, 2.0):
        box(f"ram_roof_side_{sx}", (sx, 0, 3.4), (.2, 5.0, .4), "wood_dk", "Siege", parent=e, local=True)
    # wheels
    for sx in (-2.3, 2.3):
        for sy in (-1.6, 1.6):
            cylinder(f"ram_wheel_{sx}_{sy}", (sx, sy, .9), radius=.7, depth=.3, verts=10,
                     material="wood_dk", coll="Siege", rot=(0, math.pi / 2, 0), parent=e, local=True)
    # log, swings
    log = empty("ram_log", (0, 0.8, 2.0), "Siege")
    log.parent = e
    log.matrix_parent_inverse.identity()
    cylinder("ram_trunk", (0, 0, 0), radius=.55, depth=6.0, verts=12, material="wood_lt",
             coll="Siege", rot=(math.pi / 2, 0, 0), parent=log, local=True)
    ico("ram_head", (0, -3.0, 0), radius=.8, subdiv=1, material="iron", coll="Siege",
        scale=(.8, 1.1, .8), parent=log, local=True)
    # push/pull keyframes
    for f, y in [(0, .8), (53.1, .8), (53.5, 1.6), (53.9, .2), (54.3, 1.6),
                 (54.7, .2), (55.1, 1.6), (55.5, .2), (56.0, .8)]:
        log.location.y = y
        log.keyframe_insert("location", frame=F(f))
    # hide until the ram arrives
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(49.5))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(49.6))
    return e, log


def build_catapult():
    e = empty("catapult", (-19, -40, 0), "Siege")
    e.scale = (.001, .001, .001)
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(74.8))
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(75.0))
    box("cat_base", (0, 0, .7), (6.0, 4.0, 1.4), "wood_dk", "Siege", parent=e, local=True)
    for sx in (-2.4, 2.4):
        for sy in (-1.4, 1.4):
            cylinder(f"cat_wheel_{sx}_{sy}", (sx, sy, -.0), radius=1.0, depth=.4, verts=10,
                     material="wood_dk", coll="Siege", rot=(0, math.pi / 2, 0), parent=e, local=True)
    box("cat_upright_l", (-2.2, 0, 3.0), (.4, .5, 5.0), "wood", "Siege", parent=e, local=True)
    box("cat_upright_r", (2.2, 0, 3.0), (.4, .5, 5.0), "wood", "Siege", parent=e, local=True)
    arm = empty("cat_arm", (0, 0, 4.5), "Siege")
    arm.parent = e; arm.matrix_parent_inverse.identity()
    box("cat_arm_beam", (0, 4.0, 0), (.5, 9.0, .5), "wood_lt", "Siege", parent=arm, local=True)
    box("cat_bucket", (0, 8.6, 0), (2.2, 1.8, 1.2), "wood", "Siege", parent=arm, local=True)
    arm.rotation_euler = (math.radians(-30), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(0))
    arm.keyframe_insert("rotation_euler", frame=F(75.4))
    arm.rotation_euler = (math.radians(48), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(76.8))
    # boulder leaves the bucket
    rock = ico("cat_boulder", (-19, -31.5, 7.0), radius=1.5, subdiv=2, material="rock",
               coll="Siege", scale=(1.1, 1.0, .95))
    rock.hide_render = True
    for f, hidden in [(0, True), (76.8, True), (76.9, False), (79.2, False), (79.3, True)]:
        rock.hide_render = hidden
        rock.keyframe_insert("hide_render", frame=F(f))
    pts = [(76.9, (-19, -31.5, 7.5)), (78.0, (-14, -23, 13.5)),
           (79.2, (-5, -12, 6.0))]
    for f, loc in pts:
        rock.location = loc
        rock.keyframe_insert("location", frame=F(f))
    rock.rotation_euler = (0, 0, 0)
    rock.keyframe_insert("rotation_euler", frame=F(76.9))
    rock.rotation_euler = (math.radians(220), math.radians(90), 0)
    rock.keyframe_insert("rotation_euler", frame=F(79.2))


def build_damage():
    # hide a few inner wall blocks where the boulder hits; rubble pile appears
    rnd = _rnd(77)
    hit_x = -5
    for ob in list(bpy.data.collections.get("Castle").objects):
        if ob.name.startswith("inner_wall_s_") and ob.parent and ob.parent.name.startswith("inner_wall_L"):
            try:
                lx, ly, lz = ob.location
            except Exception:
                continue
            if abs(lx - hit_x) < 2.0 and .20 < lz < .30 and abs(ly - (-11.5)) < 1.2:
                ob.scale = ob.scale.copy()
                ob.keyframe_insert("scale", frame=F(T_IMPACT - .02))
                ob.scale = (.001, .001, .001)
                ob.keyframe_insert("scale", frame=F(T_IMPACT + .02))
    # rubble
    for i in range(16):
        x = hit_x + rnd.uniform(-3, 3); y = -13 + rnd.uniform(-2, 1.5)
        z = rnd.uniform(.2, 2.4)
        ob = ico(f"rubble_{i}", (x, y, z), radius=rnd.uniform(.3, .7), subdiv=1,
                 material="stone_dk", coll="Siege", scale=(1, 1, .6))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(T_IMPACT - .01))
        ob.scale = (1, 1, .6)
        ob.keyframe_insert("scale", frame=F(T_IMPACT + .25))


def build_bridge_path():
    # a small bridge over the moat at the gate (the drawbridge provides the span)
    for i in range(5):
        box(f"approach_{i}", (0, -19.5 - i * 1.8, .08), (5.0, 1.8, .18),
            "stone_lt" if i % 2 else "sand_light", "Terrain")


def build_ladders():
    """Three long ladders leaning on the south wall, hidden until the attack."""
    ladders = []
    for i, x in enumerate((-5, 0, 5)):
        e = empty(f"ladder_{i}", (x, -14.6, 0), "Siege")
        e.rotation_euler = (math.radians(-19), 0, 0)
        for sx in (-0.9, 0.9):
            box(f"lad_rail_{i}_{sx}", (sx, 0, 4.0), (.16, .16, 9.0), "wood", "Siege",
                parent=e, local=True)
        for y in range(1, 14):
            box(f"lad_rung_{i}_{y}", (0, 0, y * .62), (2.0, .13, .13), "wood_lt", "Siege",
                parent=e, local=True)
        e.scale = (.001, .001, .001)
        e.keyframe_insert("scale", frame=F(0))
        e.scale = (.001, .001, .001)
        e.keyframe_insert("scale", frame=F(17.4))
        e.scale = (1, 1, 1)
        e.keyframe_insert("scale", frame=F(18.2))
        e.keyframe_insert("scale", frame=F(20.8))
        e.scale = (.001, .001, .001)
        e.keyframe_insert("scale", frame=F(21.35))
        ladders.append(e)
    return ladders


def build_fire_effects():
    """Fire arrows, palisade flames and dust/smoke."""
    rnd = _rnd(61)
    # Create the shared smoke material up-front with real alpha: mat() caches by
    # name, and the earlier first-call default made every puff fully opaque.
    mat("smoke", PAL["smoke"], rough=1.0, alpha=.12, noise=0.35)
    mat("dust", PAL["dust"], rough=1.0, alpha=.28, noise=.5)
    arrows = []
    for i in range(24):
        t0 = 7.65 + i * .105
        x0 = rnd.uniform(-18, 18); y0 = -33; z0 = 1.5 + rnd.uniform(-.4, 1.0)
        x1 = rnd.uniform(-8, 8); y1 = -9.2; z1 = 2.2 + rnd.uniform(-.3, 1.2)
        ob = box(f"fire_arrow_{i}", (x0, y0, z0), (.18, 2.1, .18), "fire_hot", "FX")
        ob.rotation_euler = (math.radians(10), 0, 0)
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(t0 - .1))
        ob.scale = (.18, 2.1, .18)
        ob.keyframe_insert("scale", frame=F(t0))
        ob.location = (x0, y0, z0); ob.keyframe_insert("location", frame=F(t0))
        ob.location = (x1, y1, z1); ob.keyframe_insert("location", frame=F(t0 + .45))
        ob.keyframe_insert("scale", frame=F(t0 + .45))
        ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(t0 + .5))
        arrows.append(ob)
    # flame clusters on the palisade
    flames = []
    for i in range(34):
        if i < 20:
            x = rnd.uniform(-8.2, 8.2); y = -9.0 + rnd.uniform(-.35, .35)
            z = rnd.uniform(.7, 3.6)
        else:
            x = rnd.uniform(-8.5, 8.5); y = 9.0
            z = rnd.uniform(.8, 3.2)
        ob = ico(f"flame_{i}", (x, y, z), radius=rnd.uniform(.55, 1.15), subdiv=1,
                 material="fire" if i % 3 else "fire_hot", coll="FX", scale=(.8, .8, 1.9))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(10.4))
        ob.scale = (.8, .8, 1.9)
        ob.keyframe_insert("scale", frame=F(10.7 + i * .03))
        # hold full flame through the burn, then snuff it just before the cut
        ob.keyframe_insert("scale", frame=F(13.9))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(14.0))
        flames.append(ob)
    # smoke puffs
    smoke = []
    for i in range(16):
        x = rnd.uniform(-10, 10); y = rnd.uniform(-10, 10)
        ob = ico(f"smoke_{i}", (x, y, 2.0), radius=rnd.uniform(1.0, 2.2), subdiv=3,
                 material="smoke", coll="FX", scale=(1, 1, .6))
        ob.active_material = mat("smoke", PAL["smoke"], rough=1.0, alpha=.32, noise=0.4)
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(10.5))
        ob.scale = (.8, .8, .5)
        ob.keyframe_insert("scale", frame=F(11.5 + i * .08))
        ob.keyframe_insert("scale", frame=F(13.85))
        ob.location = (x, y, 2.0); ob.keyframe_insert("location", frame=F(10.5))
        ob.location = (x + rnd.uniform(-2, 2), y + rnd.uniform(-2, 2), 7 + rnd.uniform(0, 4))
        ob.keyframe_insert("location", frame=F(14.0))
        ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(14.1))
        smoke.append(ob)
    # collapse dust
    for i in range(18):
        x = rnd.uniform(-8, -2); y = rnd.uniform(-15, -10); z = rnd.uniform(0.5, 5)
        ob = ico(f"collapse_dust_{i}", (x, y, z), radius=rnd.uniform(.8, 2.0), subdiv=2,
                 material="dust", coll="FX", scale=(1, 1, .7))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(28.3))
        ob.scale = (1, 1, .8)
        ob.keyframe_insert("scale", frame=F(28.75 + i * .03))
        ob.keyframe_insert("scale", frame=F(30.7))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(31.4))
    # impact dust at the gate and at the catapult hit
    for tag, t0, center in [("gate", T_GATE + .2, (0, -13, 3)), ("rock", T_IMPACT, (-5, -12, 5))]:
        for i in range(14):
            x = center[0] + rnd.uniform(-3, 3); y = center[1] + rnd.uniform(-2, 2); z = center[2] + rnd.uniform(-2, 2)
            ob = ico(f"impact_{tag}_{i}", (x, y, z), radius=rnd.uniform(.6, 1.6), subdiv=2,
                     material="dust", coll="FX", scale=(1, 1, .7))
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(0))
            ob.keyframe_insert("scale", frame=F(t0 - .02))
            ob.scale = (1, 1, .8); ob.keyframe_insert("scale", frame=F(t0 + .15 + i * .02))
            ob.keyframe_insert("scale", frame=F(t0 + 1.25 + i * .02))
            ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(t0 + 2.4))
    # embers at the burning wall
    for i in range(24):
        x = rnd.uniform(-9, 9); y = rnd.uniform(-10, 10); z = 2
        ob = ico(f"ember_{i}", (x, y, z), radius=rnd.uniform(.06, .16), subdiv=1,
                 material="fire_hot", coll="FX", scale=(1, 1, 1))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(10.6))
        ob.scale = (1, 1, 1); ob.keyframe_insert("scale", frame=F(10.8))
        ob.location = (x, y, z); ob.keyframe_insert("location", frame=F(10.6))
        ob.keyframe_insert("scale", frame=F(13.1))
        ob.location = (x + rnd.uniform(-2, 2), y + rnd.uniform(-2, 2), z + rnd.uniform(4, 9))
        ob.keyframe_insert("location", frame=F(13.2))
        ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(13.4))
    return arrows, flames, smoke


def build_lights():
    sun = V.sun("Sun", energy=4.5, angle=.03, color=(1.0, .86, .68))
    sun.rotation_euler = (math.radians(56), 0, math.radians(25))
    # fill / bounce
    V.area("Fill", (18, -22, 18), energy=165, size=28, color=(.66, .78, 1.0), target=(0, 0, 4))
    V.area("Rim", (-24, -30, 14), energy=120, size=18, color=(1.0, .70, .40), target=(0, 0, 3))
    # fire lights (south side of the palisade gets extra warmth)
    for i, (x, y, z) in enumerate([(-7, -8, 3.2), (0, -10, 3.8), (7, -8, 3.2), (-7, 8, 2.5), (7, 8, 2.5)]):
        V.point(f"fire_light_{i}", (x, y, z), energy=300, radius=1.6 if i < 3 else 1.2,
                color=(1.0, .40, .13))
    for i in range(3):
        V.point(f"camp_light_{i}", (-20 + i * 20, -42, 2.0), energy=450, radius=1.4, color=(1.0, .44, .16))
    # soft warm kicker for the builder hero beat
    V.area("HeroKey", (-4.5, -4.2, 18.8), energy=1100, size=4.0, color=(1.0, .76, .52), target=(0, 9.5, 16.8))
    # torch just inside the gatehouse for the gate-break POV
    gate_torch = V.point("gate_torch", (0.6, -7.2, 4.4), energy=0, radius=.6, color=(1.0, .52, .22))
    # warm lantern beside the well for the moonlit well-digging beat
    well_lamp = V.point("well_lamp", (5.4, -4.8, 2.6), energy=0, radius=.8, color=(1.0, .60, .28))
    # tiny practical glow from the last ember in the final loop shot
    loop_light = V.point("loop_ember_light", (6.72, -9.76, 1.62), energy=0, radius=.30, color=(1.0, .33, .08))
    # warm bounce in the granary storefront so the wheat harvest reads in s21
    granary_key = V.point("granary_key", (-1.9, -4.5, 3.1), energy=0, radius=1.1, color=(1.0, .72, .34))
    return {"sun": sun, "gate_torch": gate_torch, "well_lamp": well_lamp,
            "loop_light": loop_light, "granary_key": granary_key}


def build_sky():
    sky, bg = V.setup_world()
    return sky, bg


def stage_village():
    """Hide village growth until the appropriate era (lone fort -> town)."""
    coll = bpy.data.collections.get("Village")
    if coll:
        for ob in list(coll.objects):
            if ob.type != "EMPTY" or ob.parent is not None:
                continue
            if ob.name == "starter_house":
                continue
            if ob.name == "well":
                t_show = T_WELL - 3.7
            elif ob.name == "granary":
                t_show = T_GRANARY - .35
            elif ob.name.startswith("stall_"):
                t_show = T_STONE + 1.1 + int(ob.name.split("_")[-1]) * .18
            elif ob.name.startswith("village_house_"):
                t_show = T_STONE + .35 + int(ob.name.split("_")[-1]) * .22
            else:
                t_show = T_STONE + .6
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(0))
            ob.keyframe_insert("scale", frame=F(t_show))
            ob.scale = (1, 1, 1)
            ob.keyframe_insert("scale", frame=F(t_show + .45))
    props = bpy.data.collections.get("Props")
    if props:
        for ob in list(props.objects):
            if ob.parent is not None:
                continue
            final = tuple(ob.scale)
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(0))
            t_show = T_STONE + 1.0 if not ob.name.startswith("barrel") else T_STONE + 1.5
            ob.keyframe_insert("scale", frame=F(t_show))
            ob.scale = final
            ob.keyframe_insert("scale", frame=F(t_show + .4))


def stage_camp():
    """Enemy camp and siege park stay hidden until the raider reveal."""
    coll = bpy.data.collections.get("Camp")
    if not coll:
        return
    for ob in list(coll.objects):
        if ob.parent is not None:
            continue
        final = tuple(ob.scale)
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(38.15))
        ob.scale = final
        ob.keyframe_insert("scale", frame=F(38.45))


def build_world():
    sc = bpy.context.scene
    sc.frame_set(1)
    terrain = build_terrain()
    build_palms()
    build_palisade()
    build_house()
    build_castle()
    g, p, d = build_gate()
    build_village()
    stage_village()
    build_farms()
    build_camp()
    stage_camp()
    st = build_siege_tower()
    ram, ram_log = build_ram()
    build_catapult()
    build_ladders()
    build_damage()
    build_bridge_path()
    arrows, flames, smoke = build_fire_effects()
    lights = build_lights()
    sky, bg = build_sky()
    return {
        "terrain": terrain, "gate": g, "portcullis": p, "drawbridge": d,
        "siege_tower": st, "ram": ram, "ram_log": ram_log,
        "arrows": arrows, "flames": flames, "smoke": smoke, "lights": lights,
        "sky": sky, "bg": bg,
    }
