"""Voxel/3D construction helpers for the castle film.

Everything is built from simple primitives so the master scene can be assembled
quickly on a CPU CI runner.  Colours are deliberately flat and stylised, with
subtle procedural roughness/bump to keep the look cinematic rather than toy-like.
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bpy
from mathutils import Vector, Euler

ROOT = Path(__file__).resolve().parent.parent
FONT_SANS = ROOT / "assets" / "DejaVuSans-Bold.ttf"
FONT_SERIF = ROOT / "assets" / "DejaVuSerif-Bold.ttf"

# ---------------------------------------------------------------------------
# Palette (linear-ish sRGB values are fine for stylised work)
# ---------------------------------------------------------------------------
PAL = {
    "sand":      (0.40, 0.29, 0.17, 1),
    "sand_light":(0.50, 0.37, 0.22, 1),
    "sand_dark": (0.30, 0.21, 0.12, 1),
    "rock":      (0.26, 0.22, 0.17, 1),
    "rock_dark": (0.16, 0.14, 0.12, 1),
    "stone":     (0.35, 0.30, 0.23, 1),
    "stone_lt":  (0.46, 0.40, 0.31, 1),
    "stone_dk":  (0.24, 0.21, 0.16, 1),
    "mortar":    (0.20, 0.18, 0.14, 1),
    "wood":      (0.26, 0.14, 0.06, 1),
    "wood_lt":   (0.38, 0.22, 0.10, 1),
    "wood_dk":   (0.14, 0.08, 0.04, 1),
    "iron":      (0.10, 0.11, 0.12, 1),
    "iron_lt":   (0.22, 0.24, 0.26, 1),
    "gold":      (0.62, 0.40, 0.09, 1),
    "red":       (0.36, 0.05, 0.04, 1),
    "red_lt":    (0.52, 0.09, 0.06, 1),
    "teal":      (0.03, 0.24, 0.24, 1),
    "teal_lt":   (0.06, 0.35, 0.34, 1),
    "blue":      (0.06, 0.14, 0.28, 1),
    "green":     (0.12, 0.22, 0.07, 1),
    "green_lt":  (0.22, 0.34, 0.10, 1),
    "wheat":     (0.52, 0.38, 0.10, 1),
    "wheat_lt":  (0.78, 0.57, 0.16, 1),
    "water":     (0.03, 0.18, 0.24, 1),
    "black":     (0.005, 0.005, 0.005, 1),
    "white":     (0.72, 0.68, 0.60, 1),
    "skin":      (0.45, 0.28, 0.17, 1),
    "skin_dk":   (0.28, 0.16, 0.10, 1),
    "cloth":     (0.58, 0.52, 0.40, 1),
    "purple":    (0.18, 0.05, 0.20, 1),
    "orange":    (0.58, 0.20, 0.04, 1),
    "fire":      (1.0, 0.16, 0.008, 1),
    "fire_hot":  (1.0, 0.38, 0.035, 1),
    "smoke":     (0.30, 0.28, 0.26, 1),
    "dust":      (0.42, 0.38, 0.33, 1),
}

_MATS = {}
_COLLS = {}
_UNIT_CUBES = {}


def col(name):
    c = _COLLS.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
        _COLLS[name] = c
    return c


def mat(name, color=None, rough=0.82, metal=0.0, emit=None, emit_strength=0.0,
        noise=0.0, noise_scale=7.0, alpha=1.0):
    key = (name,)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    c = color or PAL.get(name, (0.5, 0.5, 0.5, 1))
    bsdf.inputs["Base Color"].default_value = c
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if name == "water":
        bsdf.inputs["Roughness"].default_value = 0.08
        bsdf.inputs["Metallic"].default_value = 0.25
        bsdf.inputs["Emission Color"].default_value = (0.02, 0.10, 0.12, 1)
        bsdf.inputs["Emission Strength"].default_value = 0.25
    if name in ("fire", "fire_hot", "lava"):
        bsdf.inputs["Emission Color"].default_value = c
        bsdf.inputs["Emission Strength"].default_value = 1.65 if name == "fire" else 2.55
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = emit
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        m.blend_method = "BLEND"
    if noise > 0:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Detail"].default_value = 4.0
        tex.inputs["Roughness"].default_value = 0.6
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = noise
        bump.inputs["Distance"].default_value = 0.06
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    _MATS[key] = m
    return m


def _unit_cube_mesh(material="stone"):
    key = material if isinstance(material, str) else material.name
    mesh = _UNIT_CUBES.get(key)
    if mesh is None:
        mesh = bpy.data.meshes.new("vox_unit_" + key)
        verts = [(-.5, -.5, -.5), (.5, -.5, -.5), (.5, .5, -.5), (-.5, .5, -.5),
                 (-.5, -.5, .5), (.5, -.5, .5), (.5, .5, .5), (-.5, .5, .5)]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
                 (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        mesh.materials.append(mat(material) if isinstance(material, str) else material)
        _UNIT_CUBES[key] = mesh
    return mesh


def _link(obj, coll=None):
    c = col(coll) if coll else bpy.context.scene.collection
    if c not in [x for x in obj.users_collection]:
        c.objects.link(obj)
    return obj


def box(name, loc, size=(1, 1, 1), material="stone", coll="Static", rot=(0, 0, 0),
        bevel=0.0, parent=None, local=False):
    me = _unit_cube_mesh(material)
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.scale = size
    ob.rotation_euler = rot
    _link(ob, coll)
    if bevel > 0:
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = 1
        b.limit_method = "ANGLE"
    if parent:
        ob.parent = parent
        if local:
            ob.matrix_parent_inverse.identity()
        else:
            ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def cylinder(name, loc, radius=1.0, depth=1.0, verts=12, material="stone",
             coll="Static", rot=(0, 0, 0), parent=None, local=False):
    me = bpy.data.meshes.new(name + "_mesh")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=verts,
                          radius1=radius, radius2=radius, depth=depth)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    ob.active_material = mat(material) if isinstance(material, str) else material
    _link(ob, coll)
    if parent:
        ob.parent = parent
        if local:
            ob.matrix_parent_inverse.identity()
        else:
            ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def ico(name, loc, radius=1.0, subdiv=1, material="rock", coll="Static", scale=(1, 1, 1),
        parent=None, local=False):
    me = bpy.data.meshes.new(name + "_mesh")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.scale = scale
    ob.active_material = mat(material) if isinstance(material, str) else material
    _link(ob, coll)
    if parent:
        ob.parent = parent
        if local:
            ob.matrix_parent_inverse.identity()
        else:
            ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def plane(name, loc, size=(1, 1), material="water", coll="Static", rot=(0, 0, 0), parent=None):
    me = bpy.data.meshes.new(name + "_mesh")
    x, y = size[0] / 2, size[1] / 2
    me.from_pydata([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], [], [(0, 1, 2, 3)])
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = rot
    ob.active_material = mat(material) if isinstance(material, str) else material
    _link(ob, coll)
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def text(name, body, loc, size=1.0, material="gold", coll="Text", rot=(math.radians(90), 0, 0),
         extrude=0.04, font=None, parent=None, align="CENTER"):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.align_x = align
    cu.align_y = "CENTER"
    cu.extrude = extrude
    f = font or FONT_SANS
    if Path(f).exists():
        cu.font = bpy.data.fonts.load(str(f), check_existing=True)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    ob.rotation_euler = rot
    ob.active_material = mat(material) if isinstance(material, str) else material
    _link(ob, coll)
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def empty(name, loc=(0, 0, 0), coll="Rigs", parent=None):
    ob = bpy.data.objects.new(name, None)
    ob.location = loc
    _link(ob, coll)
    if parent:
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
    return ob


def key_loc(ob, frame, loc=None):
    if loc is not None:
        ob.location = loc
    ob.keyframe_insert("location", frame=frame)


def key_rot(ob, frame, rot=None):
    if rot is not None:
        ob.rotation_euler = rot
    ob.keyframe_insert("rotation_euler", frame=frame)


def key_scale(ob, frame, scale=None):
    if scale is not None:
        ob.scale = scale
    ob.keyframe_insert("scale", frame=frame)


def hide(ob, frame, hidden=True):
    ob.hide_render = hidden
    ob.keyframe_insert("hide_render", frame=frame)


def set_interp(ob, kind="BEZIER"):
    if ob.animation_data and ob.animation_data.action:
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = kind


# ---------------------------------------------------------------------------
# Animation utilities
# ---------------------------------------------------------------------------
def ease(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def seg(t, a, b):
    if b <= a:
        return 1.0 if t >= b else 0.0
    return max(0.0, min(1.0, (t - a) / (b - a)))


def lerp(a, b, t):
    return a + (b - a) * t


def pulse(t, a, b, smooth=0.1):
    return ease(seg(t, a, a + smooth)) * (1 - ease(seg(t, b - smooth, b)))


def smoothstep(a, b, t):
    return ease(seg(t, a, b))


# ---------------------------------------------------------------------------
# Scene, render, world, lights, camera
# ---------------------------------------------------------------------------
def reset_scene():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for c in list(bpy.data.collections):
        if c.name != "Collection":
            bpy.data.collections.remove(c)
    _MATS.clear(); _COLLS.clear()
    sc = bpy.context.scene
    sc.frame_start = 1
    sc.frame_end = 1
    sc.render.fps = 30
    sc.render.fps_base = 1.0
    sc.unit_settings.system = "METRIC"
    return sc


def setup_render(scene, width, height, samples=24):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    scene.cycles.transmission_bounces = 1
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.volume_bounces = 1
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False
    scene.render.use_file_extension = True
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.35
    scene.view_settings.look = "AgX - Punchy"
    scene.view_settings.exposure = -0.55
    scene.render.resolution_percentage = 100
    scene.render.threads_mode = "AUTO"
    scene.cycles.use_auto_tile = False


def setup_world():
    w = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_disc = False
    sky.sun_size = 1.0
    sky.altitude = 120.0
    sky.air_density = 1.3
    sky.dust_density = 1.8
    sky.ozone_density = 1.2
    bg.inputs["Strength"].default_value = 0.22
    nt.links.new(sky.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    return sky, bg


def sun(name="Sun", energy=4.0, angle=0.035, color=(1.0, 0.88, 0.72)):
    data = bpy.data.lights.new(name, "SUN")
    data.energy = energy
    data.angle = angle
    data.color = color
    ob = bpy.data.objects.new(name, data)
    _link(ob, "Lights")
    return ob


def area(name, loc, energy=400, size=6.0, color=(1.0, 0.9, 0.8), target=(0, 0, 0)):
    data = bpy.data.lights.new(name, "AREA")
    data.energy = energy
    data.shape = "DISK"
    data.size = size
    data.color = color
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    _link(ob, "Lights")
    return ob


def point(name, loc, energy=100, radius=0.3, color=(1.0, 0.5, 0.2)):
    data = bpy.data.lights.new(name, "POINT")
    data.energy = energy
    data.shadow_soft_size = radius
    data.color = color
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    _link(ob, "Lights")
    return ob


def camera(name, loc, target, lens=50.0, dof=None, sensor_fit="AUTO", fstop=2.8):
    data = bpy.data.cameras.new(name)
    data.lens = lens
    data.sensor_fit = sensor_fit
    data.sensor_width = 36.0
    ob = bpy.data.objects.new(name, data)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.to_track_quat("-Z", "Y")
    _link(ob, "Cameras")
    if dof:
        data.dof.use_dof = True
        data.dof.focus_distance = (Vector(dof) - Vector(loc)).length
        data.dof.aperture_fstop = fstop
    return ob


def aim(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.to_track_quat("-Z", "Y")


def key_camera(cam, frame, loc=None, target=None, lens=None, fstop=None):
    if loc is not None:
        cam.location = loc
        cam.keyframe_insert("location", frame=frame)
    if target is not None:
        aim(cam, target)
        cam.keyframe_insert("rotation_quaternion", frame=frame)
    if lens is not None:
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=frame)
    if fstop is not None and cam.data.dof.use_dof:
        cam.data.dof.aperture_fstop = fstop
        cam.data.dof.keyframe_insert("aperture_fstop", frame=frame)


def add_sky_clouds(coll="Sky"):
    rnd = random.Random(7)
    for i in range(9):
        x = rnd.uniform(-110, 110); y = rnd.uniform(80, 170); z = rnd.uniform(72, 105)
        s = rnd.uniform(5, 13)
        for j in range(rnd.randint(2, 4)):
            ico(f"cloud_{i}_{j}", (x + rnd.uniform(-s, s), y + rnd.uniform(-s, s), z + rnd.uniform(-1, 1)),
                radius=s * rnd.uniform(0.5, 0.9), subdiv=1, material="white", coll=coll,
                scale=(1.0, 0.45, 0.22))


def procedural_grade(scene):
    """Clean in-render grade: subtle highlight bloom + split-tone + S-curve.

    Kept deliberately minimal: the earlier ellipse/blur vignette mixed a grey
    lens-shaped artifact into the centre of every frame, so it is removed.
    """
    scene.use_nodes = True
    nt = scene.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    glare = nt.nodes.new("CompositorNodeGlare")
    glare.glare_type = "FOG_GLOW"
    glare.quality = "HIGH"
    glare.threshold = 1.1
    glare.size = 6
    glare.mix = -0.92
    cb = nt.nodes.new("CompositorNodeColorBalance")
    cb.correction_method = "LIFT_GAMMA_GAIN"
    cb.lift = (0.985, 0.995, 1.02)
    cb.gamma = (1.0, 1.0, 1.0)
    cb.gain = (1.04, 1.01, 0.96)
    curve = nt.nodes.new("CompositorNodeCurveRGB")
    curve.mapping.curves[3].points[0].location = (0.0, 0.012)
    curve.mapping.curves[3].points[1].location = (1.0, 0.985)
    curve.mapping.update()
    nt.links.new(rl.outputs["Image"], glare.inputs["Image"])
    nt.links.new(glare.outputs["Image"], cb.inputs["Image"])
    nt.links.new(cb.outputs["Image"], curve.inputs["Image"])
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(curve.outputs["Image"], comp.inputs["Image"])
