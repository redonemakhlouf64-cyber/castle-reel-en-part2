"""Part 2 world: the storm-lashed winter fortress, rebuilt and reinforced.

Separate from Part 1.  Reuses only the generic voxel construction helpers and
visual language; creates its own geography state, damage/rebuild animation,
weather, defenses, courtyard and attack effects on a 90 s timeline.
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

import voxel as V
from voxel import PAL, box, cylinder, ico, empty, mat, key_loc, key_rot, key_scale
from world import F, PAL as _P1PAL

D = math.radians

# Winter palette — cold wet stone/earth, blue steel, warm practicals.
PAL.update({
    "wet": (0.075, 0.080, 0.085, 1),
    "wet_lt": (0.125, 0.135, 0.145, 1),
    "wet_dk": (0.045, 0.050, 0.055, 1),
    "mud": (0.095, 0.075, 0.055, 1),
    "mud_lt": (0.14, 0.105, 0.075, 1),
    "slate": (0.10, 0.14, 0.17, 1),
    "slate_lt": (0.18, 0.24, 0.28, 1),
    "pine": (0.025, 0.075, 0.055, 1),
    "pine_lt": (0.04, 0.11, 0.075, 1),
    "armor": (0.07, 0.085, 0.10, 1),
    "armor_lt": (0.19, 0.22, 0.25, 1),
    "steel": (0.30, 0.34, 0.38, 1),
    "bronze": (0.34, 0.22, 0.07, 1),
    "cloak_red": (0.29, 0.035, 0.025, 1),
    "cloak_blue": (0.035, 0.08, 0.14, 1),
    "cloth_cold": (0.22, 0.20, 0.17, 1),
    "sack": (0.33, 0.25, 0.13, 1),
    "bread": (0.42, 0.27, 0.10, 1),
    "cow": (0.36, 0.32, 0.27, 1),
    "cow_dk": (0.12, 0.09, 0.07, 1),
    "horse": (0.16, 0.09, 0.045, 1),
    "horse_lt": (0.28, 0.17, 0.08, 1),
    "chicken": (0.55, 0.46, 0.32, 1),
    "comb": (0.50, 0.035, 0.025, 1),
})

RAIN = None


def _materials():
    global RAIN
    RAIN = V.mat("rain", color=(.55, .72, .95, 1), rough=.3, emit=(.45, .65, .95, 1),
                 emit_strength=.8, alpha=.26)
    V.mat("snow_mud", color=(.32, .36, .38, 1), rough=.75)
    V.mat("cloud_storm", color=(.11, .15, .20, 1), rough=1.0, emit=(.045, .065, .09, 1),
          emit_strength=.28)
    V.mat("puddle", color=(.035, .075, .10, 1), rough=.05, metal=.62)
    V.mat("wet_stone", color=(.13, .16, .18, 1), rough=.42, noise=.35, noise_scale=5)
    V.mat("wet_stone_lt", color=(.20, .24, .26, 1), rough=.38, noise=.3, noise_scale=6)
    V.mat("wet_stone_dk", color=(.075, .09, .10, 1), rough=.45, noise=.35)
    V.mat("wet_wood", color=(.12, .075, .04, 1), rough=.48, noise=.35)
    V.mat("wet_wood_lt", color=(.20, .125, .065, 1), rough=.45, noise=.3)
    V.mat("mudmat", color=(.10, .078, .055, 1), rough=.3, noise=.6, noise_scale=3)
    V.mat("splash", color=(.5, .68, .88, 1), rough=.2, emit=(.4, .6, .9, 1),
          emit_strength=.6, alpha=.42)
    V.mat("spark", color=(1, .5, .1, 1), emit=(1, .35, .05, 1), emit_strength=5.0)
    V.mat("water_fall", color=(.45, .68, .8, 1), rough=.1, emit=(.25, .5, .65, 1),
          emit_strength=.5, alpha=.65)
    V.mat("scorch", color=(.018, .016, .014, 1), rough=1.0)


def _key(ob, path, f, value):
    setattr(ob, path, value)
    ob.keyframe_insert(path, frame=f)


def _drv(ob, path, idx, expr):
    fc = ob.driver_add(path, idx)
    fc.driver.expression = expr


def _mat(name):
    return bpy.data.materials.get(name) or mat(name)


def _setup_world():
    w = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = .36
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 1.0, 1.8)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 3.2
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = .68
    noise.inputs["Distortion"].default_value = .45
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    r = ramp.color_ramp
    r.elements[0].position = .30
    r.elements[0].color = (.035, .055, .080, 1)
    r.elements[1].position = .72
    r.elements[1].color = (.29, .35, .42, 1)
    e = r.elements.new(.52); e.color = (.105, .145, .19, 1)
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    # animate the cloud layer drifting across the sky
    mp.inputs["Location"].default_value = (0, 0, 0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=F(0))
    mp.inputs["Location"].default_value = (0.42, 0.12, 0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=F(90))
    return {"world": w, "bg": bg, "mapping": mp, "noise": noise}


# ---------------------------------------------------------------------------
# Terrain / moat / road
# ---------------------------------------------------------------------------
def build_terrain():
    rnd = random.Random(202)
    box("storm_ground", (0, -10, -2.15), (360, 360, 4), "mud", "Terrain")
    # inner island
    box("island", (0, 0, -1.0), (30.5, 30.5, 2.0), "wet", "Terrain")
    # outer platforms around moat ring
    for nm, loc, size in [
        ("plat_n", (0, 52, -1.0), (140, 66, 2.0)),
        ("plat_s", (0, -52, -1.0), (140, 66, 2.0)),
        ("plat_e", (43, 0, -1.0), (54, 40, 2.0)),
        ("plat_w", (-43, 0, -1.0), (54, 40, 2.0)),
    ]:
        box(nm, loc, size, "wet", "Terrain")
    # moat water ring (top just below ground)
    for nm, loc, size in [
        ("moat_n", (0, 15.5, -1.05), (31, 3.9, .2)),
        ("moat_s", (0, -15.5, -1.05), (31, 3.9, .2)),
        ("moat_e", (15.5, 0, -1.05), (3.9, 27, .2)),
        ("moat_w", (-15.5, 0, -1.05), (3.9, 27, .2)),
    ]:
        box(nm, loc, size, "puddle", "Moat")
    # stone moat lips
    for off in (13.4, 17.6):
        for s in (-1, 1):
            box(f"lip_s_{off}_{s}", (0, s * off, -.02), (34, .55, .22), "wet_stone_dk", "Terrain")
            box(f"lip_e_{off}_{s}", (s * off, 0, -.02), (.55, 34, .22), "wet_stone_dk", "Terrain")
    # bridges across both moat rings (drawbridge in the raised/closed position)
    for bi, (yc, n) in enumerate([(-15.5, 6), (-29.0, 6)]):
        for i in range(n):
            box(f"bridge_{bi}_plank_{i}", (0, yc - 2.9 + i * 1.02, .08 + .015 * (i % 2)),
                (5.2, .92, .22), "wet_wood" if i % 2 else "wet_wood_lt", "Terrain")
        for sx in (-2.75, 2.75):
            box(f"bridge_{bi}_rail_{sx}", (sx, yc, .65), (.17, 6.4, .35), "wet_wood", "Terrain")
            for yy in (yc - 2.7, yc + 2.7):
                box(f"bridge_{bi}_post_{sx}_{yy}", (sx, yy, .62), (.25, .25, 1.2), "wet_wood", "Terrain")
        # chains to gatehouse
        for sx in (-2.4, 2.4):
            box(f"bridge_{bi}_chain_{sx}", (sx, yc + (3.8 if bi == 0 else 5.4), 2.2),
                (.10, .10, 3.2), "armor_lt", "Terrain", rot=(D(52 if bi == 0 else 35), 0, 0))
    # muddy approach road from the southern horizon to the gate
    for i in range(36):
        y = -32 - i * 1.9
        w = 5.6 + rnd.uniform(-.45, .55)
        box(f"road_{i}", (rnd.uniform(-.35, .35), y, .015), (w, 1.95, .08),
            "mud_lt" if i % 3 else "mud", "Terrain")
    # puddles: courtyard, outer ward, approach road
    puddles = [(6.5, -7.2, 2.2), (-3.2, -5.5, 1.8), (9.4, 1.8, 2.4), (-8.3, -1.6, 1.5),
               (17.2, -9.4, 2.6), (-18.6, -8.2, 2.3), (8.4, -21.4, 2.8), (-6.2, -30.6, 2.2),
               (3.2, -38.5, 3.0), (-4.5, -44.0, 2.5), (5.0, -50.0, 3.2), (-2.4, -56.0, 2.5),
               (18.0, -20.0, 2.0), (-20.0, 18.0, 2.4), (20.0, 13.0, 2.1)]
    for i, (x, y, rr) in enumerate(puddles):
        cylinder(f"puddle_{i}", (x, y, .025), radius=rr, depth=.012, verts=18,
                 material="puddle", coll="Moat", rot=(0, 0, rnd.uniform(0, 1)))
    # slush patches on edges and wall feet
    for i in range(18):
        x = rnd.uniform(-24, 24); y = rnd.uniform(-24, 20)
        if 13 < abs(x) < 18 and abs(y) < 18:
            continue
        cylinder(f"slush_{i}", (x, y, .04), radius=rnd.uniform(.7, 1.7), depth=.025, verts=10,
                 material="snow_mud", coll="Terrain", rot=(0, 0, rnd.uniform(0, 2)))
    # low stone ridges / cliffs framing the playa
    for i in range(28):
        a = rnd.uniform(0, math.tau); rr = rnd.uniform(58, 90)
        ico(f"ridge_{i}", (math.cos(a) * rr, math.sin(a) * rr - 10, rnd.uniform(-2.0, 1.0)),
            radius=rnd.uniform(2.5, 6.5), subdiv=1, material="wet_stone_dk", coll="Terrain",
            scale=(rnd.uniform(1.2, 2.3), rnd.uniform(.8, 1.6), rnd.uniform(.5, 1.5)))
    return {}


# ---------------------------------------------------------------------------
# Walls, towers, gates, keep
# ---------------------------------------------------------------------------
def _block(name, x, y, z, sx, sy, sz, material="wet_stone", coll="Castle"):
    return box(name, (x, y, z), (sx * .995, sy * .995, sz * .985), material, coll)


def build_wall(name, half, height, thick, gate=True, gaps=(), material="wet_stone",
               coll="Castle", target_map=None):
    """Four-sided stone wall with merlons. gaps = (side,xlo,xhi,zlo,zhi)."""
    nz = int(round(height / .5))
    for side in ("s", "n", "e", "w"):
        for li in range(nz):
            z = li * .5 + .25
            matn = material if (li + (0 if side in "ns" else 1)) % 3 else "wet_stone_lt"
            if side in ("s", "n"):
                yy = -half + .5 if side == "s" else half - .5
                for bx in range(-half, half):
                    x = bx + .5
                    if side == "s" and gate and abs(x) < 3.0 and z < 6.0:
                        continue
                    skip = False
                    for gs, gx0, gx1, gz0, gz1 in gaps:
                        if gs == side and gx0 <= x <= gx1 and gz0 <= z <= gz1:
                            skip = True
                    if skip:
                        continue
                    ob = _block(f"{name}_{side}_{li}_{bx}", x, yy, z, 1.0, thick, .5, matn, coll)
                    if target_map is not None:
                        target_map[(side, bx, li)] = ob
            else:
                xx = half - .5 if side == "e" else -half + .5
                for by in range(-half, half):
                    y = by + .5
                    skip = False
                    for gs, gx0, gx1, gz0, gz1 in gaps:
                        if gs == side and gx0 <= y <= gx1 and gz0 <= z <= gz1:
                            skip = True
                    if skip:
                        continue
                    ob = _block(f"{name}_{side}_{li}_{by}", xx, y, z, thick, 1.0, .5, matn, coll)
                    if target_map is not None:
                        target_map[(side, by, li)] = ob
        # crenellations along the top outer edge
        zt = height + .6
        for k in range(-half, half, 2):
            c = k + .5
            if side == "s":
                if gate and abs(c) < 3.2:
                    continue
                if any(gs == "s" and gx0 <= c <= gx1 for gs, gx0, gx1, _, _ in gaps):
                    continue
                box(f"{name}_mer_s_{k}", (c, -half + (thick / 2 - .25), zt), (1.05, .95, 1.2),
                    "wet_stone_lt", coll)
            elif side == "n":
                box(f"{name}_mer_n_{k}", (c, half - (thick / 2 - .25), zt), (1.05, .95, 1.2),
                    "wet_stone_lt", coll)
            elif side == "e":
                box(f"{name}_mer_e_{k}", (half - (thick / 2 - .25), c, zt), (.95, 1.05, 1.2),
                    "wet_stone_lt", coll)
            else:
                box(f"{name}_mer_w_{k}", (-half + (thick / 2 - .25), c, zt), (.95, 1.05, 1.2),
                    "wet_stone_lt", coll)


def rebuild_patch(name, x0, x1, y, z0, z1, thick, t_start, t_end, mat_a="wet_stone",
                  direction=1):
    """Individual blocks carried/hoisted into the breach (no whole-wall pop)."""
    rnd = random.Random(sum(ord(c) * (i + 1) for i, c in enumerate(name)) & 0xffff)
    created = []
    rows = int(round((z1 - z0) / .5))
    cols = x1 - x0
    per = max(.055, (t_end - t_start - .45) / max(1, rows + cols * .35))
    for li in range(rows):
        for bx in range(x0, x1):
            t0 = t_start + li * per + ((bx - x0) if direction > 0 else (x1 - 1 - bx)) * per * .35
            z = z0 + li * .5 + .25
            x = bx + .5
            target = (x, y, z)
            m = mat_a if (li + bx) % 3 else "wet_stone_lt"
            ob = _block(f"{name}_{li}_{bx}", x, y, z, 1.0, thick, .5, m)
            created.append(ob)
            # start at a near-ground staging point beside the breach, then rise into place
            src = (x + rnd.uniform(-.5, .5) - (1.2 if direction > 0 else -1.2), y - 2.4,
                   .55 + rnd.uniform(0, .7))
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(0))
            ob.keyframe_insert("scale", frame=F(t0 - .02))
            ob.location = src
            ob.keyframe_insert("location", frame=F(t0))
            ob.rotation_euler = (rnd.uniform(-.15, .15), rnd.uniform(-.15, .15), rnd.uniform(-.12, .12))
            ob.keyframe_insert("rotation_euler", frame=F(t0))
            ob.scale = (.995, thick * .995, .5 * .985)
            ob.keyframe_insert("scale", frame=F(t0))
            ob.location = target
            ob.keyframe_insert("location", frame=F(t0 + .38))
            ob.rotation_euler = (0, 0, 0)
            ob.keyframe_insert("rotation_euler", frame=F(t0 + .38))
    return created


def _round_tower(name, x, y, radius, height, material="wet_stone", cap_group=None):
    e = empty(name, (x, y, 0), "Castle")
    cylinder(name + "_body", (0, 0, height / 2), radius=radius, depth=height, verts=16,
             material=material, coll="Castle", parent=e, local=True)
    for k in range(1, int(height / 2)):
        cylinder(f"{name}_band_{k}", (0, 0, k * 2.0), radius=radius * 1.015, depth=.12,
                 verts=16, material="wet_stone_dk", coll="Castle", parent=e, local=True)
    if cap_group is None:
        cap = e
    else:
        cap = empty(name + "_cap", (0, 0, 0), "Castle")
        cap.parent = e
        cap.matrix_parent_inverse.identity()
    cylinder(name + "_top", (0, 0, height + .05), radius=radius + .18, depth=.5,
             verts=16, material="wet_stone_lt", coll="Castle", parent=cap, local=True)
    for k in range(8):
        a = k / 8 * math.tau
        box(f"{name}_m_{k}", (math.cos(a) * (radius + .05), math.sin(a) * (radius + .05), height + .58),
            (1.0, .7, 1.2), "wet_stone_lt", "Castle", rot=(0, 0, a), parent=cap, local=True)
    for k in range(3):
        a = math.radians(180 + k * 28)
        box(f"{name}_slit_{k}", (math.cos(a) * (radius + .01), math.sin(a) * (radius + .01), height * .58),
            (.2, .45, 1.1), "black", "Castle", rot=(0, 0, a), parent=cap, local=True)
    return e, cap


def build_castle():
    # inner ring — famous Part 1 rectangular castle, raised and wet
    inner_targets = {}
    build_wall("inner", 12, 11.0, 1.5, gate=True,
               gaps=[("s", -6, -2, .0, 10.2)], material="wet_stone", target_map=inner_targets)
    # blocks that the defending catapult still has to finish in the breach
    rebuild_patch("inner_repair", -6, -2, -11.5, 0.0, 10.1, 1.5, 13.7, 17.25, "wet_stone", 1)
    # outer ring — larger and newer, one upper breach repaired during s05
    build_wall("outer", 26, 10.0, 2.0, gate=True,
               gaps=[("s", 5, 9, 0.0, 9.3)], material="wet_stone", target_map=inner_targets)
    outer_repair = rebuild_patch("outer_repair", 5, 9, -25.0, 0.0, 9.2, 2.0, 18.4, 21.6, "wet_stone", -1)
    # the enemy stone later knocks a fresh hole above the repaired breach (persistent in final reveal)
    for ob in outer_repair:
        parts = ob.name.split("_")
        try:
            li, bx = int(parts[-2]), int(parts[-1])
        except Exception:
            continue
        if 6 <= bx <= 8 and 14 <= li <= 18:
            ob.keyframe_insert("scale", frame=F(65.60))
            ob.scale = (.001, .001, .001)
            ob.keyframe_insert("scale", frame=F(65.66))
    # towers: inner corners; north-west is still being capped during the tower shot
    for sx in (-1, 1):
        for sy in (-1, 1):
            if sx == -1 and sy == 1:
                e, cap = _round_tower("tower_nw", -12, 12, 3.25, 10.4, "wet_stone", cap_group=True)
                cap.scale = (.001, .001, .001)
                cap.keyframe_insert("scale", frame=F(0))
                cap.keyframe_insert("scale", frame=F(18.0))
                cap.scale = (1, 1, 1)
                cap.keyframe_insert("scale", frame=F(21.4))
            else:
                _round_tower(f"tower_{sx}_{sy}", sx * 12, sy * 12, 3.1, 12.0, "wet_stone")
            _round_tower(f"otower_{sx}_{sy}", sx * 26, sy * 26, 4.0, 14.0, "wet_stone")
    # gatehouses (inner + outer)
    for gy, h, wid in [(-12.0, 12.0, 3.0), (-26.0, 12.0, 3.2)]:
        for sx in (-1, 1):
            x = sx * 4.2
            box(f"gatehouse_{gy}_{sx}", (x, gy, h / 2), (wid, 2.5, h), "wet_stone", "Castle")
            box(f"gatehouse_cap_{gy}_{sx}", (x, gy, h + .25), (wid + .5, 3.0, .65), "wet_stone_lt", "Castle")
            for k in range(3):
                box(f"gatehouse_m_{gy}_{sx}_{k}", (x - 1.1 + k * 1.1, gy - 1.25, h + .95),
                    (.65, .7, 1.15), "wet_stone", "Castle")
        box(f"gate_lintel_{gy}", (0, gy, 7.05), (6.4, 2.4, 2.1), "wet_stone_lt", "Castle")
        for i in range(6):
            box(f"gate_arch_{gy}_{i}", (-2.6 + i * 1.04, gy - .6, 5.6), (.82, .62, 1.0),
                "wet_stone" if i % 2 else "wet_stone_dk", "Castle")
        # raised iron portcullis teeth inside the arch
        for i in range(7):
            box(f"port_{gy}_{i}", (-2.4 + i * .8, gy + .25, 5.3), (.14, .16, 1.5), "armor", "Castle")
        for zz in (5.0, 5.7):
            box(f"port_bar_{gy}_{zz}", (0, gy + .25, zz), (5.2, .18, .15), "armor", "Castle")
    # keep, roof banners and door
    e = empty("keep", (0, 8.0, 0), "Castle")
    box("keep_body", (0, 0, 7), (12, 9, 14), "wet_stone", "Castle", parent=e, local=True)
    box("keep_upper", (0, 0, 14.6), (10, 7, 1.2), "wet_stone_lt", "Castle", parent=e, local=True)
    for x in range(-5, 5, 2):
        box(f"keep_ms_{x}", (x + .5, -4.5, 15.6), (1.1, 1.0, 1.4), "wet_stone_lt", "Castle", parent=e, local=True)
        box(f"keep_mn_{x}", (x + .5, 4.5, 15.6), (1.1, 1.0, 1.4), "wet_stone_lt", "Castle", parent=e, local=True)
    box("keep_door", (0, -4.58, 2.7), (2.4, .25, 5.2), "wet_wood", "Castle", parent=e, local=True)
    for z in (5.5, 9.5, 12.0):
        for x in (-3.5, 3.5):
            box(f"keep_win_{z}_{x}", (x, -4.58, z), (.8, .2, 1.4), "wood_dk", "Castle", parent=e, local=True)
    return {"inner_targets": inner_targets, "outer_repair": outer_repair}


def build_scaffolds():
    # timber scaffold spanning the inner repair breach
    for x in (-6.8, -1.2):
        for y in (-13.55, -9.7):
            cylinder(f"scaf_post_{x}_{y}", (x, y, 5.2), radius=.14, depth=10.4, verts=8,
                     material="wet_wood", coll="Props")
        for z in (2.2, 4.4, 6.6, 8.8, 10.2):
            box(f"scaf_rail_{x}_{z}", (x, -11.65, z), (.12, 3.9, .12), "wet_wood", "Props")
    for z in (2.3, 4.5, 6.7, 8.9, 10.2):
        box(f"scaf_deck_{z}", (-4.0, -11.65, z), (5.9, 3.9, .16), "wet_wood_lt", "Props")
        box(f"scaf_front_{z}", (-4.0, -13.55, z + .55), (5.9, .10, .12), "wet_wood", "Props")
    # tall ladder from ground to deck
    for sx in (-.55, .55):
        box(f"scaf_ladder_rail_{sx}", (-7.25 + sx, -13.8, 5.0), (.11, .11, 11.0), "wet_wood_lt",
            "Props", rot=(D(-10), 0, 0))
    for k in range(16):
        box(f"scaf_ladder_rung_{k}", (-7.25, -13.3 - k * .14, .55 + k * .63), (1.15, .10, .10),
            "wet_wood", "Props")
    # tower scaffold on the north-west corner (four slim posts + decks)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cylinder(f"tscaf_{sx}_{sy}", (-12 + sx * 4.2, 12 + sy * 4.2, 6.2), radius=.14, depth=12.4,
                     verts=8, material="wet_wood", coll="Props")
    for z in (4.0, 7.0, 10.0, 12.5):
        box(f"tscaf_deck_{z}", (-12, 7.8, z), (8.4, 1.3, .16), "wet_wood_lt", "Props")
        box(f"tscaf_rail_{z}", (-12, 7.15, z + .55), (8.4, .12, .12), "wet_wood", "Props")
    for sx in (-4.2, 4.2):
        box(f"tscaf_side_{sx}", (-12 + sx, 12, 6.5), (.13, 8.4, .13), "wet_wood", "Props")
        box(f"tscaf_side2_{sx}", (-12 + sx, 12, 9.5), (.13, 8.4, .13), "wet_wood", "Props")
    # hoist mast / boom / rope / travelling block over the breach
    cylinder("hoist_mast", (-9.4, -14.0, 6.2), radius=.17, depth=12.4, verts=8,
             material="wet_wood", coll="Props")
    box("hoist_boom", (-7.0, -14.0, 11.7), (5.4, .24, .24), "wet_wood_lt", "Props")
    box("hoist_brace", (-8.2, -14.0, 10.9), (2.4, .18, .18), "wet_wood", "Props", rot=(0, D(-25), 0))
    cylinder("hoist_pulley", (-4.55, -14.0, 11.25), radius=.28, depth=.18, verts=12,
             material="armor", coll="Props", rot=(D(90), 0, 0))
    rope = cylinder("hoist_rope", (-4.55, -14.0, 6.1), radius=.035, depth=10.2, verts=6,
                    material="cloth", coll="Props")
    load = box("hoist_block", (-4.55, -14.0, .85), (1.25, 1.1, .95), "wet_stone_lt", "Props")
    # animate one visible hoist lift during the rebuilding shot, then another during tower work
    for t0, t1, z1 in [(9.3, 11.2, 9.3), (18.4, 20.6, 10.3)]:
        load.location = (-4.55, -14.0, .85); load.keyframe_insert("location", frame=F(t0 - .1))
        load.location = (-4.55, -14.0, z1); load.keyframe_insert("location", frame=F(t1))
        load.keyframe_insert("location", frame=F(t1 + .7))
        load.location = (-4.55, -14.0, .85); load.keyframe_insert("location", frame=F(t1 + 1.0))
        rope.scale = (1, 1, 10.0); rope.location = (-4.55, -14.0, 6.1)
        rope.keyframe_insert("location", frame=F(t0 - .1)); rope.keyframe_insert("scale", frame=F(t0 - .1))
        top = 11.25
        zm = (top + z1) / 2
        rope.scale = (1, 1, max(.5, top - z1)); rope.location = (-4.55, -14.0, zm)
        rope.keyframe_insert("location", frame=F(t1)); rope.keyframe_insert("scale", frame=F(t1))
        rope.keyframe_insert("location", frame=F(t1 + .7)); rope.keyframe_insert("scale", frame=F(t1 + .7))
        rope.scale = (1, 1, 10.0); rope.location = (-4.55, -14.0, 6.1)
        rope.keyframe_insert("location", frame=F(t1 + 1.0)); rope.keyframe_insert("scale", frame=F(t1 + 1.0))
    # barricades (appear as they are built in s06 / s14)
    barricades = []
    for i, (x, y, r, t0) in enumerate([
        (-7.4, -14.1, 12, 23.4), (7.2, -14.2, -10, 23.9), (-11.0, -23.0, 22, 24.4),
        (10.5, -22.6, -18, 25.0), (0.0, -34.5, 0, 58.2), (-6.9, -32.0, 15, 58.8),
        (6.8, -31.8, -12, 59.3), (-18.0, -13.0, 85, 59.7)]):
        e = empty(f"barricade_{i}", (x, y, 0), "Props")
        e.rotation_euler = (0, 0, D(r))
        e.scale = (.001, .001, .001)
        e.keyframe_insert("scale", frame=F(0))
        e.keyframe_insert("scale", frame=F(t0 - .15))
        e.scale = (1, 1, 1)
        e.keyframe_insert("scale", frame=F(t0 + .35))
        for k in range(4):
            box(f"bar_{i}_{k}", (-1.65 + k * 1.1, 0, .75), (.16, .16, 1.65), "wet_wood", "Props",
                rot=(0, D(28 if k % 2 else -28), 0), parent=e, local=True)
        for yy in (-.12, .12):
            box(f"bar_rail_{i}_{yy}", (0, yy, .8), (4.2, .13, .15), "wet_wood_lt", "Props", parent=e, local=True)
        box(f"bar_spikes_{i}", (0, 0, 1.52), (4.0, .18, .14), "wet_wood", "Props", parent=e, local=True)
        barricades.append(e)
    return {"barricades": barricades, "hoist_load": load, "hoist_rope": rope}


def build_gate_reinforcement():
    """Iron straps, bolts and a raised fighting platform that appear 23-26.5s."""
    items = []
    specs = [
        ("band_s", (0, -13.26, 4.9), (6.7, .30, .36), 0),
        ("band_m", (0, -13.28, 6.55), (6.7, .30, .36), 0),
        ("band_top", (0, -13.28, 8.15), (6.9, .34, .38), 0),
        ("jamb_l", (-3.1, -13.28, 5.4), (.34, .32, 6.0), 0),
        ("jamb_r", (3.1, -13.28, 5.4), (.34, .32, 6.0), 0),
        ("post_l", (-5.7, -13.4, 5.0), (.5, .45, 10.0), 0),
        ("post_r", (5.7, -13.4, 5.0), (.5, .45, 10.0), 0),
    ]
    for nm, loc, size, _ in specs:
        ob = box(f"gate_band_{nm}", loc, size, "armor_lt", "Props")
        items.append((ob, loc, size))
    for i in range(12):
        x = -2.9 + i * .53
        ob = ico(f"gate_rivet_{i}", (x, -13.44, 6.55), radius=.12, subdiv=1,
                 material="steel", coll="Props", scale=(1, .45, 1))
        items.append((ob, (x, -13.44, 6.55), (.12, .12, .12)))
    for k, (ob, loc, size) in enumerate(items):
        t0 = 23.05 + k * .055
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(t0))
        ob.scale = size
        ob.keyframe_insert("scale", frame=F(t0 + .28))
    # elevated fighting platform over inner gate (wooden gallery on posts)
    plat = empty("gate_gallery", (0, -14.0, 0), "Props")
    for sx in (-4.6, 4.6):
        box(f"gallery_post_{sx}", (sx, 0, 3.1), (.32, .32, 6.2), "wet_wood", "Props", parent=plat, local=True)
    box("gallery_deck", (0, 0, 6.15), (10.4, 2.6, .28), "wet_wood_lt", "Props", parent=plat, local=True)
    box("gallery_rail_front", (0, -1.22, 6.85), (10.4, .12, .12), "wet_wood", "Props", parent=plat, local=True)
    box("gallery_rail_back", (0, 1.22, 6.85), (10.4, .12, .12), "wet_wood", "Props", parent=plat, local=True)
    for sx in (-4.6, -1.5, 1.5, 4.6):
        box(f"gallery_rail_post_{sx}", (sx, -1.2, 6.62), (.16, .16, 1.05), "wet_wood", "Props", parent=plat, local=True)
    plat.scale = (.001, .001, .001)
    plat.keyframe_insert("scale", frame=F(0))
    plat.keyframe_insert("scale", frame=F(24.0))
    plat.scale = (1, 1, 1)
    plat.keyframe_insert("scale", frame=F(26.0))
    return {"gate_band_items": items, "gate_gallery": plat}


# ---------------------------------------------------------------------------
# Flags, pines, sky clouds, rain, lightning
# ---------------------------------------------------------------------------
def build_flag(name, x, y, z, color="red_lt", height=7.0, width=2.6, phase=0.0, facing=0.0):
    pole = cylinder(name + "_pole", (x, y, z + height / 2), radius=.085, depth=height, verts=8,
                    material="wet_wood", coll="Flags")
    root = empty(name + "_root", (x + .98, y, z + height - .78), "Flags")
    root.rotation_euler = (0, 0, D(facing))
    n = 5
    for i in range(n):
        ob = box(f"{name}_strip_{i}", (i * (width / n), 0, -.05 * i), (width / n + .015, .045, 1.05 - .05 * i),
                 color, "Flags", parent=root, local=True)
        # ripple as the wind travels along the cloth
        _drv(ob, "rotation_euler", 1,
             f"0.42*sin(frame*0.28 + {phase:.2f} - {i * .65:.2f}) + 0.16*sin(frame*0.63 + {i * .4:.2f})")
        _drv(ob, "rotation_euler", 2,
             f"0.15*sin(frame*0.19 + {phase:.2f} - {i * .45:.2f})")
    _drv(root, "rotation_euler", 2, f"{D(facing):.3f} + 0.10*sin(frame*0.11 + {phase:.2f})")
    return root


def build_pines():
    rnd = random.Random(501)
    spots = [(-35, -26), (-29, -19), (-41, -12), (33, -34), (38, -22), (30, 28),
             (-34, 30), (24, -40), (-25, -43), (41, 10), (-43, 18), (20, 36)]
    for i, (x, y) in enumerate(spots):
        e = empty(f"pine_{i}", (x, y, 0), "Trees")
        h = rnd.uniform(5.0, 8.5)
        cylinder(f"pine_trunk_{i}", (0, 0, h * .28), radius=.28, depth=h * .56, verts=8,
                 material="wet_wood", coll="Trees", parent=e, local=True)
        for k, (z, rr, hh) in enumerate([(h * .38, 1.8, .95), (h * .56, 1.45, .88), (h * .74, 1.05, .8),
                                         (h * .9, .68, .7)]):
            # stacked conical foliage built from 8-sided cones (two cones for a jagged silhouette)
            cylinder(f"pine_fol_{i}_{k}", (0, 0, z), radius=rr, depth=hh, verts=8,
                     material="pine" if k % 2 else "pine_lt", coll="Trees", parent=e, local=True)
        _drv(e, "rotation_euler", 0, f"0.055*sin(frame*0.075 + {i * .8:.2f}) + 0.025*sin(frame*0.19 + {i})")
        _drv(e, "rotation_euler", 1, f"0.045*sin(frame*0.061 + {i * 1.3:.2f})")


def build_clouds():
    """The storm deck is the procedural world shader; solid cloud ico blobs read as boulders on device, so omit them."""
    return []


def _make_rain(name, count, seed, phase=0.0):
    rnd = random.Random(seed)
    verts = []; faces = []
    for i in range(count):
        x = rnd.uniform(-55, 55); y = rnd.uniform(-78, 42); z = rnd.uniform(0, 34)
        w = rnd.uniform(.012, .028); h = rnd.uniform(.5, 1.15); a = rnd.uniform(0, math.tau)
        dx = math.cos(a) * w; dy = math.sin(a) * w
        # wind tilts the streak slightly southward
        dxb = dx + .08; dyb = dy - .10
        k = len(verts)
        verts += [(x - dx, y - dy, z), (x + dx, y + dy, z),
                  (x + dx + dxb, y + dy + dyb, z - h), (x - dx + dxb, y - dy + dyb, z - h)]
        faces.append((k, k + 1, k + 2, k + 3))
    me = bpy.data.meshes.new(name + "_mesh")
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(RAIN)
    ob = bpy.data.objects.new(name, me)
    V._link(ob, "Weather")
    ob.location = (0, 0, phase)
    ob.keyframe_insert("location", frame=F(0))
    ob.location = (0.35, -0.45, phase - 4.0)
    ob.keyframe_insert("location", frame=F(.48))
    fc = ob.animation_data.action.fcurves.find("location", index=2)
    if fc:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"
        fc.modifiers.new("CYCLES")
    return ob


def build_weather():
    _make_rain("rain_sheet_a", 4200, 811)
    _make_rain("rain_sheet_b", 3200, 977, phase=1.7)
    # ground splashes driven by a sharp sine pulse (no keyframe bloat)
    rnd = random.Random(18)
    splashes = []
    for i in range(42):
        x = rnd.uniform(-31, 31); y = rnd.uniform(-52, 26)
        if 13 < abs(x) < 18 and abs(y) < 18:
            y = -22
        ob = cylinder(f"splash_{i}", (x, y, .045), radius=1.0, depth=.03, verts=10,
                      material="splash", coll="Weather")
        _drv(ob, "scale", 0, f"0.02 + 0.30*max(0, sin(frame*0.52 + {i * 1.31:.2f}))**14")
        _drv(ob, "scale", 1, f"0.02 + 0.30*max(0, sin(frame*0.52 + {i * 1.31:.2f}))**14")
        ob.scale = (0.1, 0.1, 0.8)
        splashes.append(ob)
    return {"rain_a": bpy.data.objects.get("rain_sheet_a"),
            "rain_b": bpy.data.objects.get("rain_sheet_b"), "splashes": splashes}


# ---------------------------------------------------------------------------
# Defensive launcher, enemy engine, projectiles, impact FX
# ---------------------------------------------------------------------------
def build_launcher():
    """Defender trebuchet in the west outer ward."""
    e = empty("def_launcher", (-18.5, -18.0, 0), "Siege")
    box("def_base", (0, 0, .65), (5.8, 3.6, 1.3), "wet_wood", "Siege", parent=e, local=True)
    for sx in (-2.5, 2.5):
        for sy in (-1.3, 1.3):
            cylinder(f"def_wheel_{sx}_{sy}", (sx, sy, .05), radius=1.0, depth=.38, verts=12,
                     material="wet_wood", coll="Siege", rot=(0, math.pi / 2, 0), parent=e, local=True)
    for sx in (-1.9, 1.9):
        box(f"def_post_{sx}", (sx, 0, 3.1), (.45, .55, 5.4), "wet_wood", "Siege", parent=e, local=True)
        box(f"def_brace_{sx}", (sx, 1.2, 2.6), (.28, .3, 4.4), "wet_wood_lt", "Siege",
            rot=(D(-22), 0, 0), parent=e, local=True)
    box("def_axle", (0, 0, 5.7), (4.6, .32, .32), "armor_lt", "Siege", parent=e, local=True)
    arm = empty("def_arm", (0, 0, 5.85), "Siege")
    arm.parent = e; arm.matrix_parent_inverse.identity()
    box("def_arm_beam", (0, -1.8, 0), (.44, 8.6, .44), "wet_wood_lt", "Siege", parent=arm, local=True)
    box("def_counterweight", (0, 2.8, -.25), (2.2, 2.1, 1.9), "armor", "Siege", parent=arm, local=True)
    box("def_sling", (0, -5.9, 0), (1.7, 1.5, .7), "sack", "Siege", parent=arm, local=True)
    # rest pointing south/up, loaded; snap forward at 63.0 for enemy strike decoy? Actual firing 70.0
    arm.rotation_euler = (D(-42), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(0))
    arm.keyframe_insert("rotation_euler", frame=F(62.9))
    arm.rotation_euler = (D(-48), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(69.9))
    arm.rotation_euler = (D(56), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(70.35))
    arm.rotation_euler = (D(8), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(72.0))
    # loaded stone sits in the sling until firing
    stone = ico("def_loaded_stone", (0, -5.9, 0), radius=.72, subdiv=2, material="rock", coll="Siege",
                scale=(1.0, 1.05, .9), parent=arm, local=True)
    return {"launcher": e, "arm": arm, "loaded": stone}


def build_enemy_engine():
    e = empty("enemy_engine", (18, -74, 0), "Enemy")
    box("enemy_frame", (0, 0, 1.0), (7.0, 4.5, 2.0), "wet_wood", "Enemy", parent=e, local=True)
    for sx in (-2.8, 2.8):
        for sy in (-1.5, 1.5):
            cylinder(f"enemy_wheel_{sx}_{sy}", (sx, sy, .2), radius=1.25, depth=.45, verts=12,
                     material="wet_wood", coll="Enemy", rot=(0, math.pi / 2, 0), parent=e, local=True)
        box(f"enemy_post_{sx}", (sx, 0, 4.0), (.55, .65, 6.0), "wet_wood", "Enemy", parent=e, local=True)
        box(f"enemy_brace_{sx}", (sx, 2.1, 3.0), (.32, .34, 5.6), "wet_wood_lt", "Enemy",
            rot=(D(26), 0, 0), parent=e, local=True)
    box("enemy_axle", (0, 0, 6.2), (6.2, .4, .4), "armor", "Enemy", parent=e, local=True)
    # arc arm silhouette; points toward north (castle) before launch
    arm = empty("enemy_arm", (0, 0, 6.25), "Enemy")
    arm.parent = e; arm.matrix_parent_inverse.identity()
    box("enemy_arm_beam", (0, -2.0, 0), (.5, 9.5, .5), "wet_wood_lt", "Enemy", parent=arm, local=True)
    box("enemy_counter", (0, 3.2, -.2), (2.5, 2.2, 2.2), "armor", "Enemy", parent=arm, local=True)
    arm.rotation_euler = (D(-48), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(0))
    arm.keyframe_insert("rotation_euler", frame=F(62.7))
    arm.rotation_euler = (D(58), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(63.12))
    arm.rotation_euler = (D(15), 0, 0)
    arm.keyframe_insert("rotation_euler", frame=F(65.2))
    # return fire destroys the enemy engine after 72.0
    e.scale = (1, 1, 1)
    e.keyframe_insert("scale", frame=F(0))
    e.keyframe_insert("scale", frame=F(72.0))
    e.scale = (.72, .72, .18)
    e.keyframe_insert("scale", frame=F(72.35))
    return {"enemy": e, "enemy_arm": arm}


def build_projectiles():
    mat("rock_glow", color=(.32, .25, .20, 1), rough=.82, emit=(.28, .10, .02, 1), emit_strength=.32)
    # incoming enemy stone: visible in s15 high arc, impacts outer south wall at 65.65
    rock = ico("incoming_stone", (22, -92, 34), radius=1.95, subdiv=2, material="rock", coll="FX",
               scale=(1.15, 1.05, 1.0))
    rock.scale = (.001, .001, .001)
    rock.keyframe_insert("scale", frame=F(0))
    rock.keyframe_insert("scale", frame=F(62.95))
    rock.scale = (1.35, 1.5, 1.3)
    rock.keyframe_insert("scale", frame=F(63.02))
    rock.keyframe_insert("scale", frame=F(65.62))
    rock.location = (22, -92, 34); rock.keyframe_insert("location", frame=F(63.02))
    rock.location = (10, -55, 25); rock.keyframe_insert("location", frame=F(64.1))
    rock.location = (7.0, -36, 14.2); rock.keyframe_insert("location", frame=F(65.0))
    rock.location = (7.0, -26.7, 7.9); rock.keyframe_insert("location", frame=F(65.65))
    rock.rotation_euler = (0, 0, 0); rock.keyframe_insert("rotation_euler", frame=F(63.0))
    rock.rotation_euler = (D(520), D(260), D(120)); rock.keyframe_insert("rotation_euler", frame=F(65.65))
    rock.scale = (.001, .001, .001); rock.keyframe_insert("scale", frame=F(65.68))
    # incoming trail: a few motion streak cubes parented? simple keyed translucent stones behind
    trail = []
    for i in range(4):
        t = ico(f"incoming_trail_{i}", (0, 0, 0), radius=.45, subdiv=1, material="smoke", coll="FX")
        t.scale = (.001, .001, .001)
        t.keyframe_insert("scale", frame=F(0))
        t.keyframe_insert("scale", frame=F(63.0 + i * .2))
        t.scale = (.7, 1.6, .7); t.keyframe_insert("scale", frame=F(63.1 + i * .2))
        # trailing positions sampled along the same path slightly earlier
        pts = [(22, -92, 34), (10, -55, 25), (7.0, -36, 14.2), (7.0, -26.7, 7.9)]
        for k, p in enumerate(pts):
            tt = 63.02 + k * ((65.65 - 63.02) / 3)
            t.location = p; t.keyframe_insert("location", frame=F(tt + i * .1))
        t.scale = (.001, .001, .001); t.keyframe_insert("scale", frame=F(65.62))
        trail.append(t)

    # defending stone: launches at 70.0 from west ward to enemy engine
    out = ico("outgoing_stone", (-18.5, -26.0, 10.5), radius=1.40, subdiv=2, material="rock_glow", coll="FX")
    out.scale = (.001, .001, .001)
    out.keyframe_insert("scale", frame=F(0))
    out.keyframe_insert("scale", frame=F(69.97))
    out.scale = (1.12, 1.12, 1.05); out.keyframe_insert("scale", frame=F(70.02))
    out.keyframe_insert("scale", frame=F(71.95))
    out.location = (-18.5, -23.5, 7.8); out.keyframe_insert("location", frame=F(70.0))
    out.location = (-17.0, -33.0, 19.0); out.keyframe_insert("location", frame=F(70.4))
    out.location = (-11.0, -47.0, 28.0); out.keyframe_insert("location", frame=F(70.9))
    out.location = (0.0, -60.0, 28.0); out.keyframe_insert("location", frame=F(71.4))
    out.location = (18.0, -74.0, 7.8); out.keyframe_insert("location", frame=F(72.0))
    out.rotation_euler = (0, 0, 0); out.keyframe_insert("rotation_euler", frame=F(70.0))
    out.rotation_euler = (D(600), D(200), D(90)); out.keyframe_insert("rotation_euler", frame=F(72.0))
    out.scale = (.001, .001, .001); out.keyframe_insert("scale", frame=F(72.04))
    embers = []
    for i, (x, y, z, t0) in enumerate([(-18.6, -24.2, 8.0, 70.02), (-18.0, -27.8, 11.2, 70.18),
                                        (-16.8, -33.5, 18.0, 70.36), (-14.0, -40.0, 24.0, 70.58),
                                        (-10.0, -47.0, 27.6, 70.82), (-4.0, -54.0, 28.4, 71.06),
                                        (2.5, -60.0, 27.5, 71.30), (9.5, -66.0, 22.0, 71.55)]):
        em = ico(f"outgoing_ember_{i}", (x, y, z), radius=.10 + (i % 3) * .035, subdiv=1,
                 material="spark", coll="FX")
        em.scale = (.001, .001, .001); em.keyframe_insert("scale", frame=F(0))
        em.keyframe_insert("scale", frame=F(t0))
        em.scale = (1, 1, 1); em.keyframe_insert("scale", frame=F(t0 + .04))
        em.scale = (.001, .001, .001); em.keyframe_insert("scale", frame=F(t0 + .42))
        embers.append(em)
    return {"incoming": rock, "outgoing": out, "trail": trail, "embers": embers}


def _fx_puff(name, center, radius_range, material, t0, life=2.4, count=10, seed=1, rise=3.0):
    rnd = random.Random(seed)
    out = []
    cx, cy, cz = center
    for i in range(count):
        x = cx + rnd.uniform(-radius_range, radius_range)
        y = cy + rnd.uniform(-radius_range, radius_range)
        z = cz + rnd.uniform(-radius_range * .55, radius_range * .65)
        ob = ico(f"{name}_{i}", (x, y, z), radius=rnd.uniform(.20, .52), subdiv=2,
                 material=material, coll="FX", scale=(1, 1, .72))
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(t0 - .02))
        ob.scale = (.38, .38, .30)
        ob.keyframe_insert("scale", frame=F(t0 + .20 + i * .02))
        ob.scale = (.58, .58, .46)
        ob.keyframe_insert("scale", frame=F(t0 + 1.0 + i * .015))
        ob.keyframe_insert("scale", frame=F(t0 + life - .5))
        ob.location = (x, y, z); ob.keyframe_insert("location", frame=F(t0))
        ob.location = (x + rnd.uniform(-1.0, 1.0), y - .8, z + rise)
        ob.keyframe_insert("location", frame=F(t0 + life))
        ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(t0 + life))
        out.append(ob)
    return out


def build_attack_fx():
    mat("smoke", (0.36, 0.35, 0.33, 1), rough=1.0, alpha=.08, emit=(0.22, 0.21, 0.19, 1),
        emit_strength=.45, noise=.35)
    mat("dust", (0.62, 0.54, 0.42, 1), rough=1.0, alpha=.16, emit=(0.40, 0.33, 0.23, 1),
        emit_strength=.70, noise=.5)
    fx = {}
    center = (7.0, -25.4, 7.6)
    fx["impact_dust"] = _fx_puff("impact_dust", center, 1.15, "dust", 65.65, 2.0, 18, 72, 2.8)
    fx["impact_smoke"] = _fx_puff("impact_smoke", (7, -27.2, 8.0), 0.90, "smoke", 65.68, 2.6, 12, 73, 3.2)
    # flying wall fragments
    rnd = random.Random(707)
    debris = []
    for i in range(28):
        ob = box(f"impact_debris_{i}", (7.0 + rnd.uniform(-1.5, 1.5), -25.2, 7.5 + rnd.uniform(-1.4, 1.4)),
                 (rnd.uniform(.28, .75), rnd.uniform(.3, .8), rnd.uniform(.22, .55)),
                 "wet_stone" if i % 3 else "wet_stone_lt", "FX")
        sz = ob.scale.copy()
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0))
        ob.keyframe_insert("scale", frame=F(65.63))
        ob.scale = (sz.x, sz.y, sz.z); ob.keyframe_insert("scale", frame=F(65.68))
        p0 = (7.0 + rnd.uniform(-1.0, 1.0), -25.2, 7.5 + rnd.uniform(-1.0, 1.0))
        v = (rnd.uniform(-7, 7), rnd.uniform(-9, -2), rnd.uniform(-1.5, 8))
        for dt in (.0, .45, .95, 1.5):
            p = (p0[0] + v[0] * dt, p0[1] + v[1] * dt,
                 max(.25, p0[2] + v[2] * dt - 9.8 * dt * dt))
            ob.location = p; ob.keyframe_insert("location", frame=F(65.68 + dt))
            ob.rotation_euler = (dt * rnd.uniform(-4, 4), dt * rnd.uniform(-5, 5), dt * rnd.uniform(-3, 3))
            ob.keyframe_insert("rotation_euler", frame=F(65.68 + dt))
        ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(67.4 + rnd.uniform(0, .7)))
        debris.append(ob)
    fx["debris"] = debris
    # sparks at impact and at defender launch
    sparks = []
    for i in range(18):
        ob = ico(f"impact_spark_{i}", center, radius=.09, subdiv=1, material="spark", coll="FX")
        ob.scale = (.001, .001, .001)
        ob.keyframe_insert("scale", frame=F(0)); ob.keyframe_insert("scale", frame=F(65.64))
        ob.scale = (1, 1, 1); ob.keyframe_insert("scale", frame=F(65.68))
        ob.location = center; ob.keyframe_insert("location", frame=F(65.65))
        ob.location = (center[0] + rnd.uniform(-4.5, 4.5), center[1] + rnd.uniform(-5, 1),
                       center[2] + rnd.uniform(-2.5, 5.0))
        ob.keyframe_insert("location", frame=F(66.2 + rnd.uniform(0, .4)))
        ob.scale = (.001, .001, .001); ob.keyframe_insert("scale", frame=F(66.45))
        sparks.append(ob)
    fx["sparks"] = sparks
    # enemy engine hit at 72.0
    fx["enemy_hit_dust"] = _fx_puff("enemy_hit_dust", (18, -74, 5.0), 1.4, "dust", 72.0, 2.2, 8, 88, 3.2)
    fx["enemy_hit_smoke"] = _fx_puff("enemy_hit_smoke", (18, -74, 6.0), 1.1, "smoke", 72.02, 2.2, 6, 89, 3.6)
    # smoke/steam from surviving war damage and torch braziers
    for i, c in enumerate([]):
        p = ico(f"drift_smoke_{i}", c, radius=1.4, subdiv=2, material="smoke", coll="FX", scale=(1, 1, 1.2))
        p.scale = (.4, .4, .5); p.keyframe_insert("scale", frame=F(0))
        p.location = c; p.keyframe_insert("location", frame=F(0))
        p.location = (c[0] + 2.5, c[1] - 1.0, c[2] + 13.0); p.keyframe_insert("location", frame=F(30))
        p.scale = (1.6, 1.6, 1.9); p.keyframe_insert("scale", frame=F(30))
        p.keyframe_insert("location", frame=F(30)); p.keyframe_insert("scale", frame=F(30))
        p.location = (c[0] - 1.5, c[1] + .6, c[2] + 28.0); p.keyframe_insert("location", frame=F(60))
        p.keyframe_insert("location", frame=F(90)); p.scale = (1.2, 1.2, 1.3); p.keyframe_insert("scale", frame=F(90))
    return fx


def build_fire_practicals():
    rnd = random.Random(333)
    flames = []
    # wall torches and courtyard braziers. (x,y,z,light_radius)
    spots = [(-4.5, -13.9, 6.8), (4.5, -13.9, 6.8), (-18.8, -25.4, 11.15), (18.8, -25.4, 11.15),
             (-25.25, -12.5, 11.15), (25.25, 12.5, 11.15), (-9.3, 4.2, 2.2), (4.8, 2.0, 2.2),
             (-14.5, -24.0, 2.2), (14.0, 10.0, 2.2), (-4.8, -23.6, 2.2), (8.0, -22.8, 2.2),
             (-5.0, 2.0, 2.2), (6.1, -2.2, 2.2), (-2.3, -9.7, 2.2), (23.4, 11.2, 2.2)]
    for i, (x, y, z) in enumerate(spots):
        # wall/gate torch pole (first six); otherwise a grounded brazier bowl on three legs
        if i < 6:
            cylinder(f"torch_handle_{i}", (x, y, z - .5), radius=.08, depth=1.3, verts=6,
                     material="wet_wood", coll="Props")
            cylinder(f"torch_bowl_{i}", (x, y, z + .15), radius=.24, depth=.28, verts=8,
                     material="armor", coll="Props")
            if i < 2:
                # iron bracket anchoring the torch pole to the inner gatehouse face
                box(f"torch_bracket_{i}", (x, -13.58, z - .42), (.16, .72, .14), "armor", "Props")
        else:
            cylinder(f"brazier_{i}", (x, y, z - .35), radius=.55, depth=.22, verts=10,
                     material="armor", coll="Props")
            for k in range(3):
                a = k / 3 * math.tau
                box(f"brazier_leg_{i}_{k}", (x + math.cos(a) * .42, y + math.sin(a) * .42, z - .95),
                    (.12, .12, 1.15), "wet_wood", "Props", rot=(0, 0, a))
        for k in range(3):
            f = ico(f"practical_flame_{i}_{k}", (x + rnd.uniform(-.18, .18), y + rnd.uniform(-.18, .18), z + .45 + k * .24),
                    radius=.28 + k * .07, subdiv=1, material="fire" if k < 2 else "fire_hot",
                    coll="FX", scale=(.8, .8, 1.8 - k * .15))
            # flicker + scale up from first storm / dusk lighting
            base = .78 + k * .07
            _drv(f, "scale", 0, f"{base:.2f}*(1+0.16*sin(frame*0.83+{i * 1.1 + k:.2f}))")
            _drv(f, "scale", 1, f"{base * .85:.2f}*(1+0.14*sin(frame*0.71+{i + k * 1.7:.2f}))")
            _drv(f, "scale", 2, f"{1.5 + k * .25:.2f}*(1+0.28*sin(frame*1.07+{i * .8 + k:.2f}))")
            flames.append(f)
    # embers rising from braziers
    for i in range(40):
        sx, sy, sz = spots[8 + i % 8]
        ob = ico(f"practical_ember_{i}", (sx, sy, sz), radius=rnd.uniform(.03, .07), subdiv=1,
                 material="fire_hot", coll="FX")
        p = rnd.uniform(0, 1)
        _drv(ob, "location", 0, f"{sx:.2f}+0.55*sin(frame*0.043+{i:.2f})*(0.3+((frame*0.021+{p:.2f})%1))")
        _drv(ob, "location", 1, f"{sy:.2f}-0.35*cos(frame*0.037+{i * 1.3:.2f})*(0.3+((frame*0.019+{p:.2f})%1))")
        _drv(ob, "location", 2, f"{sz + .5:.2f}+2.6*((frame*0.027+{p:.2f})%1)")
        _drv(ob, "scale", 0, f"0.4+0.8*abs(sin(frame*0.31+{i}))")
        _drv(ob, "scale", 1, f"0.4+0.8*abs(sin(frame*0.31+{i}))")
        _drv(ob, "scale", 2, f"0.4+0.8*abs(sin(frame*0.31+{i}))")
    return {"flames": flames, "spots": spots}


# ---------------------------------------------------------------------------
# Defenses and living courtyard
# ---------------------------------------------------------------------------
def build_courtyard():
    out = {}
    # warm tents: 2x2 rows in the east ward, a pair in the north ward and one in the inner yard
    tents = [((18.0, -8.0), 0), ((21.4, -8.0), 0), ((18.0, -3.8), 0), ((21.4, -3.8), 0),
             ((-3.0, 19.0), 0), ((3.5, 19.0), 0), ((-8.0, 0.2), 0)]
    for i, ((x, y), rot) in enumerate(tents):
        e = empty(f"tent_{i}", (x, y, 0), "Courtyard")
        e.rotation_euler = (0, 0, D(rot))
        # canvas ridge tent built from stacked boxes
        box(f"tent_body_{i}", (0, 0, 1.05), (3.0, 3.4, 2.1), "cloth_cold", "Courtyard", parent=e, local=True)
        box(f"tent_roof1_{i}", (0, 0, 2.35), (3.5, 3.9, .55), "cloak_red" if i % 3 == 0 else "sack",
            "Courtyard", parent=e, local=True)
        box(f"tent_roof2_{i}", (0, 0, 2.78), (1.8, 3.9, .55), "cloth_cold", "Courtyard", parent=e, local=True)
        box(f"tent_ridge_{i}", (0, 0, 3.12), (.28, 4.2, .24), "wet_wood", "Courtyard", parent=e, local=True)
        box(f"tent_door_{i}", (0, -1.72, .95), (1.1, .08, 1.8), "wet_wood", "Courtyard", parent=e, local=True)
        for sx in (-1.67, 1.67):
            cylinder(f"tent_pole_{i}_{sx}", (sx, 0, 1.45), radius=.06, depth=2.9, verts=6,
                     material="wet_wood", coll="Courtyard", parent=e, local=True)
        out.setdefault("tents", []).append(e)
    # stable: simple open shed east outer ward at y=16
    box("stable_floor", (17.5, 16.0, .08), (12.0, 5.0, .16), "wet_wood_lt", "Courtyard")
    for sx in (-5.0, -1.8, 1.8, 5.0):
        for sy in (-2.0, 2.0):
            cylinder(f"stable_post_{sx}_{sy}", (17.5 + sx, 16.0 + sy, 2.2), radius=.17, depth=4.4,
                     verts=8, material="wet_wood", coll="Courtyard")
    box("stable_roof", (17.5, 16.0, 4.5), (11.4, 5.2, .28), "wet_wood", "Courtyard")
    box("stable_roof2", (17.5, 16.0, 4.78), (11.8, 5.5, .18), "wet_wood_lt", "Courtyard")
    for k in range(7):
        box(f"stable_slat_{k}", (15.3 + k * .75, 18.0, 2.1), (.12, .12, 4.0), "wet_wood_lt", "Courtyard")
    box("stable_trough", (17.3, 13.8, .55), (5.4, .65, .55), "wet_wood", "Courtyard")
    box("stable_hay", (13.0, 16.8, .48), (2.1, 1.5, .9), "wheat", "Courtyard")
    # cow pen and chicken coop further south-east
    for i in range(8):
        x = 12.6 + i * 1.15
        box(f"pen_post_s_{i}", (x, 4.2, .8), (.15, .15, 1.6), "wet_wood", "Courtyard")
        box(f"pen_post_n_{i}", (x, 8.4, .8), (.15, .15, 1.6), "wet_wood", "Courtyard")
        box(f"pen_rail_s_{i}", (x, 4.2, .72 + .28 * (i % 2)), (1.15, .10, .13), "wet_wood_lt", "Courtyard")
        box(f"pen_rail_n_{i}", (x, 8.4, .65 + .28 * (i % 2)), (1.15, .10, .13), "wet_wood_lt", "Courtyard")
    for yy in (4.2, 6.3, 8.4):
        box(f"pen_rail_e_{yy}", (21.8, yy, .75), (.12, 2.2, .13), "wet_wood_lt", "Courtyard")
    box("coop", (13.1, 7.0, .85), (2.1, 1.8, 1.7), "wet_wood", "Courtyard")
    box("coop_roof", (13.1, 7.0, 1.9), (2.6, 2.3, .32), "wet_wood_lt", "Courtyard")
    box("coop_door", (13.1, 6.08, .65), (.62, .10, .78), "wood_dk", "Courtyard")
    box("trough_cow", (15.4, 4.9, .38), (2.2, .55, .38), "wet_wood", "Courtyard")
    # food/provisions canopy and tables in the inner courtyard (near west side)
    for sx in (-7.2, -2.8):
        for sy in (-7.0, -3.4):
            cylinder(f"canopy_post_{sx}_{sy}", (sx, sy, 1.65), radius=.12, depth=3.3, verts=8,
                     material="wet_wood", coll="Courtyard")
    box("canopy_roof", (-5.0, -5.2, 3.32), (5.4, 4.4, .22), "wet_wood", "Courtyard")
    box("canopy_cloth", (-5.0, -7.35, 3.1), (5.2, .06, .9), "cloak_red", "Courtyard")
    for j, yy in enumerate((-6.3, -4.4)):
        box(f"food_table_{j}", (-5.0, yy, .8), (3.8, 1.05, .22), "wet_wood_lt", "Courtyard")
        for sx in (-6.6, -3.4):
            box(f"food_table_leg_{j}_{sx}", (sx, yy, .4), (.18, .8, .8), "wet_wood", "Courtyard")
    # baskets, loaves, sacks, bowls on tables and beside them
    rnd = random.Random(404)
    for i in range(9):
        x = -6.5 + (i % 5) * .72; y = -6.3 if i < 5 else -4.4
        cylinder(f"basket_{i}", (x, y, 1.03), radius=.28, depth=.26, verts=10, material="sack", coll="Courtyard")
        ico(f"bread_{i}", (x, y, 1.19), radius=.18, subdiv=1, material="bread", coll="Courtyard", scale=(1.3, .8, .55))
    for i in range(8):
        x = -9.9 + (i % 4) * .62; y = -9.5 + (i // 4) * .55
        ico(f"grain_sack_{i}", (x, y, .48), radius=.48, subdiv=2, material="sack",
            coll="Courtyard", scale=(.78, .68, 1.15))
        box(f"grain_tie_{i}", (x, y, .88), (.18, .18, .16), "wet_wood", "Courtyard")
    for i, (x, y) in enumerate([(-8.8, -5.8), (-9.6, -5.0), (-8.8, -4.2), (8.7, -2.8), (4.8, -2.6), (4.4, 0.6), (-6.9, -9.8)]):
        cylinder(f"barrel_{i}", (x, y, .62), radius=.42, depth=1.22, verts=12, material="wet_wood", coll="Courtyard")
        for z in (.28, .62, .96):
            cylinder(f"barrel_hoop_{i}_{z}", (x, y, z), radius=.445, depth=.075, verts=12, material="armor", coll="Courtyard")
    # well (inner courtyard east), with roof posts, bucket and water
    wx, wy = 8.2, -5.2
    cylinder("well_ring", (wx, wy, .55), radius=1.15, depth=1.1, verts=16, material="wet_stone_lt", coll="Courtyard")
    cylinder("well_dark", (wx, wy, 1.11), radius=.86, depth=.05, verts=16, material="puddle", coll="Courtyard")
    for sx in (-1, 1):
        box(f"well_post_{sx}", (wx + sx * 1.0, wy, 1.75), (.18, .18, 2.5), "wet_wood", "Courtyard")
    cylinder("well_roller", (wx, wy, 2.55), radius=.16, depth=2.5, verts=10, material="wet_wood",
             coll="Courtyard", rot=(0, D(90), 0))
    box("well_roof", (wx, wy, 3.13), (2.9, 2.4, .24), "wet_wood", "Courtyard")
    box("well_roof_top", (wx, wy, 3.42), (1.8, 2.0, .34), "wet_wood_lt", "Courtyard")
    # rope and bucket (bucket bobs / lifts during s19)
    cylinder("well_rope", (wx, wy, 1.95), radius=.035, depth=1.45, verts=6, material="cloth", coll="Courtyard")
    bucket = cylinder("well_bucket", (wx, wy, 1.3), radius=.32, depth=.42, verts=12, material="wet_wood_lt", coll="Courtyard")
    for zz in (1.16, 1.44):
        cylinder(f"well_bucket_hoop_{zz}", (wx, wy, zz), radius=.34, depth=.07, verts=12, material="armor", coll="Courtyard")
    # clean water pouring from a ladle at the well during s19
    fall = cylinder("water_pour", (wx + .45, wy - .2, 1.35), radius=.055, depth=1.3, verts=8,
                    material="water_fall", coll="FX")
    fall.scale = (.001, .001, .001); fall.keyframe_insert("scale", frame=F(0))
    fall.keyframe_insert("scale", frame=F(79.1))
    fall.scale = (1, 1, 1); fall.keyframe_insert("scale", frame=F(79.25))
    fall.keyframe_insert("scale", frame=F(81.1))
    fall.scale = (.001, .001, .001); fall.keyframe_insert("scale", frame=F(81.3))
    # bowl stack / supplies crates near outer gate
    for i in range(7):
        x = 4.4 + (i % 4) * .9; y = -19.0 - (i // 4) * 1.1
        box(f"crate_{i}", (x, y, .45), (.82, .82, .9), "wet_wood" if i % 2 else "wet_wood_lt", "Courtyard")
        box(f"crate_band_{i}", (x, y, .48), (.86, .12, .13), "armor", "Courtyard")
    return {"bucket": bucket, "water_pour": fall, "well": (wx, wy)}


def build_lights():
    sun = V.sun("KeyLight", energy=2.3, angle=.05, color=(.74, .84, 1.0))
    sun.rotation_euler = (D(52), 0, D(-28))
    moon = V.sun("LightningFill", energy=.0, angle=.02, color=(.76, .86, 1.0))
    moon.rotation_euler = (D(46), 0, D(20))
    fill = V.area("StormFill", (22, -28, 24), energy=260, size=36, color=(.50, .64, .86), target=(0, 0, 5))
    rim = V.area("RimCold", (-26, -36, 18), energy=180, size=22, color=(.60, .75, 1.0), target=(0, 0, 5))
    fires = []
    # warm point lights at practicals (energies animated later)
    for i, (x, y, z) in enumerate([(-4.5, -14.1, 7.2), (4.5, -14.1, 7.2), (-18.8, -25.3, 11.6),
                                   (18.8, -25.3, 11.6), (-25.25, -12.5, 11.6), (25.25, 12.5, 11.6),
                                   (-9.3, 4.2, 2.7), (4.8, 2.0, 2.7), (-14.5, -24.0, 2.7),
                                   (14.0, 10.0, 2.7), (-4.8, -23.6, 2.7), (8.0, -22.8, 2.7),
                                   (-5.0, 2.0, 2.7), (6.1, -2.2, 2.7), (-2.3, -9.7, 2.7), (23.4, 11.2, 2.7)]):
        p = V.point(f"fire_light_{i}", (x, y, z), energy=0, radius=.55 if i < 8 else .75,
                    color=(1.0, .42, .15))
        fires.append(p)
    warm = V.point("courtyard_warm", (17.5, 8.0, 4.5), energy=0, radius=2.4, color=(1.0, .56, .28))
    tents_warm = V.point("tents_warm", (18.5, -6.0, 3.4), energy=0, radius=2.6, color=(1.0, .52, .24))
    table_warm = V.point("table_warm", (-4.5, -5.2, 3.0), energy=0, radius=1.5, color=(1.0, .60, .30))
    gate_warm = V.point("gate_warm", (0.0, -8.6, 3.8), energy=0, radius=2.4, color=(1.0, .55, .26))
    return {"sun": sun, "moon": moon, "fill": fill, "rim": rim, "fires": fires,
            "courtyard_warm": warm, "tents_warm": tents_warm, "table_warm": table_warm,
            "gate_warm": gate_warm}


def build_world():
    sc = bpy.context.scene
    sc.frame_set(1)
    _materials()
    sky = _setup_world()
    terrain = build_terrain()
    castle = build_castle()
    scaf = build_scaffolds()
    gate = build_gate_reinforcement()
    flags = []
    for i, (x, y, z, col, h, r) in enumerate([
        (-4.2, -13.2, 12.1, "red_lt", 5.0, 0), (4.2, -13.2, 12.1, "red", 5.0, 0),
        (-12, 12, 10.5, "red_lt", 5.5, 0), (12, 12, 12.2, "teal_lt", 5.5, 0),
        (-26, -26, 14.0, "red", 6.0, 0), (26, -26, 14.0, "red_lt", 6.0, 0),
        (0, 8, 15.2, "red_lt", 6.5, 0), (18, -30.2, 0.0, "gold", 4.2, 0),
        (-18, -30.2, 0.0, "red_lt", 4.2, 0), (26, 26, 14.0, "teal_lt", 6.0, 0),
    ]):
        flags.append(build_flag(f"flag_{i}", x, y, z, col, h, 2.6 + (i % 3) * .2, phase=i * 1.3, facing=r))
    build_pines()
    build_clouds()
    weather = build_weather()
    launcher = build_launcher()
    enemy = build_enemy_engine()
    projectiles = build_projectiles()
    attack_fx = build_attack_fx()
    practicals = build_fire_practicals()
    courtyard = build_courtyard()
    lights = build_lights()
    # The repair scaffold and hoist belong to the rebuilding act: reveal them at 9.0 s,
    # after the rain-damaged aftermath shot (s02) has shown the bare breach.
    for ob in bpy.data.objects:
        if ob.name.startswith(("scaf_", "tscaf_", "hoist_")):
            ob.hide_render = True
            ob.keyframe_insert("hide_render", frame=1)
            ob.keyframe_insert("hide_render", frame=F(8.93))
            ob.hide_render = False
            ob.keyframe_insert("hide_render", frame=F(9.0))
    return {"sky": sky, "terrain": terrain, "castle": castle, "scaffolds": scaf,
            "gate": gate, "flags": flags, "weather": weather, "launcher": launcher,
            "enemy": enemy, "projectiles": projectiles, "attack_fx": attack_fx,
            "practicals": practicals, "courtyard": courtyard, "lights": lights}
