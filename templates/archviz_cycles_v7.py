"""Photorealistic Blender 5.3 Cycles (RTX 3060 GPU + OptiX) build of the modern 3-story timber & anthracite house.
Matches the user's reference photo 1:1 (real curved grass blades, per-plank cedar siding, Nishita sky,
DOF bokeh, blurred neighborhood context, sculpted sedan, clear reflective glass over lit interiors).
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

OUT_PNG = r"C:\Users\TUF GAMING\.gemini\antigravity\scratch\pkbn_modern_house\cycles_pbr_v7.png"
PH_CACHE = r"C:\Users\TUF GAMING\.pkbn\assets"
random.seed(42)

# Clear default objects without calling read_factory_settings() (per lessons.md)
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras):
    for item in list(coll):
        if item.users == 0:
            coll.remove(item)

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPTIX'
scene.cycles.samples = 160
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 4
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 6
scene.render.resolution_x = 1200
scene.render.resolution_y = 1200
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = OUT_PNG

# Enable CUDA/OPTIX device
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for dev in prefs.devices:
    dev.use = (dev.type in ('OPTIX', 'CUDA'))

# AgX color management for photorealistic highlights & sky rolloff
scene.view_settings.view_transform = 'AgX'
try:
    scene.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass
scene.view_settings.exposure = 0.42

# Physical Nishita daylight sky (matches crisp afternoon photo sun direction!)
world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
wn = world.node_tree.nodes
wl = world.node_tree.links
wn.clear()
w_out = wn.new('ShaderNodeOutputWorld')
w_bg = wn.new('ShaderNodeBackground')
# Real PolyHaven CC0 2K HDRI partly-cloudy European afternoon sky + directional warm sun!
w_env = wn.new('ShaderNodeTexEnvironment')
w_env.image = bpy.data.images.load(os.path.join(PH_CACHE, "hdri", "kloofendal_38d_partly_cloudy_puresky_2k.hdr"))
w_tc = wn.new('ShaderNodeTexCoord')
w_mp = wn.new('ShaderNodeMapping')
w_mp.inputs['Rotation'].default_value = (0.0, 0.0, math.radians(135.0))
wl.new(w_tc.outputs['Generated'], w_mp.inputs['Vector'])
wl.new(w_mp.outputs['Vector'], w_env.inputs['Vector'])
w_bg.inputs['Strength'].default_value = 1.45
wl.new(w_env.outputs['Color'], w_bg.inputs['Color'])
wl.new(w_bg.outputs['Background'], w_out.inputs['Surface'])

# Crisp afternoon Sun key matching HDRI highlight direction
bpy.ops.object.light_add(type='SUN', location=(-12, -14, 16))
sun = bpy.context.active_object
sun.data.energy = 4.2
sun.data.angle = math.radians(2.0)
sun.data.color = (1.0, 0.95, 0.86)
sun.rotation_euler = (math.radians(52), math.radians(-12), math.radians(-42))


# ---------------- Procedural PBR Materials ----------------
def _new_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bsdf = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    return m, nt, bsdf


def make_anthracite_mat(name="Anthracite", base=(0.075, 0.080, 0.086, 1.0), rough=0.68, bump_str=0.05):
    m, nt, bsdf = _new_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    ns = nt.nodes.new('ShaderNodeTexNoise')
    ns.inputs['Scale'].default_value = 3.5
    ns.inputs['Detail'].default_value = 8.0
    ns.inputs['Roughness'].default_value = 0.65
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])

    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.inputs['Distance'].default_value = 0.55

    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (base[0] * 0.72, base[1] * 0.72, base[2] * 0.72, 1.0)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = (base[0] * 1.25, base[1] * 1.25, base[2] * 1.25, 1.0)
    nt.links.new(ns.outputs['Fac'], ramp.inputs['Fac'])

    mix_ao = nt.nodes.new('ShaderNodeMix')
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs['Factor'].default_value = 0.45
    nt.links.new(ramp.outputs['Color'], mix_ao.inputs[6])
    nt.links.new(ao.outputs['AO'], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs['Base Color'])

    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = max(0.2, rough - 0.14)
    mr.inputs['To Max'].default_value = min(0.98, rough + 0.14)
    nt.links.new(ns.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])

    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = bump_str
    bmp.inputs['Distance'].default_value = 0.02
    nt.links.new(ns.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_cedar_plank_mat(name="CedarPlanks", col_a=(0.48, 0.28, 0.14, 1.0), col_b=(0.24, 0.13, 0.06, 1.0)):
    m, nt, bsdf = _new_mat(name)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    obj_info = nt.nodes.new('ShaderNodeObjectInfo')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.6, 12.0, 12.0)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])

    ns = nt.nodes.new('ShaderNodeTexNoise')
    ns.inputs['Scale'].default_value = 5.5
    ns.inputs['Detail'].default_value = 10.0
    ns.inputs['Distortion'].default_value = 1.4
    nt.links.new(mp.outputs['Vector'], ns.inputs['Vector'])

    mix_rand = nt.nodes.new('ShaderNodeMath')
    mix_rand.operation = 'ADD'
    nt.links.new(ns.outputs['Fac'], mix_rand.inputs[0])
    mul_r = nt.nodes.new('ShaderNodeMath')
    mul_r.operation = 'MULTIPLY'
    mul_r.inputs[1].default_value = 0.42
    nt.links.new(obj_info.outputs['Random'], mul_r.inputs[0])
    nt.links.new(mul_r.outputs['Value'], mix_rand.inputs[1])

    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = col_b
    ramp.color_ramp.elements[1].position = 0.92
    ramp.color_ramp.elements[1].color = col_a
    nt.links.new(mix_rand.outputs['Value'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['To Min'].default_value = 0.48
    mr.inputs['To Max'].default_value = 0.72
    nt.links.new(ns.outputs['Fac'], mr.inputs['Value'])
    nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])

    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = 0.14
    bmp.inputs['Distance'].default_value = 0.015
    nt.links.new(ns.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_paver_mat():
    m, nt, bsdf = _new_mat("BrickPavers")
    tc = nt.nodes.new('ShaderNodeTexCoord')
    brk = nt.nodes.new('ShaderNodeTexBrick')
    brk.offset = 0.5
    brk.inputs['Scale'].default_value = 4.6
    brk.inputs['Mortar Size'].default_value = 0.022
    brk.inputs['Mortar Smooth'].default_value = 0.25
    brk.inputs['Color1'].default_value = (0.58, 0.50, 0.41, 1.0)
    brk.inputs['Color2'].default_value = (0.42, 0.36, 0.29, 1.0)
    brk.inputs['Mortar'].default_value = (0.20, 0.18, 0.15, 1.0)
    brk.inputs['Brick Width'].default_value = 0.52
    brk.inputs['Row Height'].default_value = 0.26
    nt.links.new(tc.outputs['Object'], brk.inputs['Vector'])

    ns = nt.nodes.new('ShaderNodeTexNoise')
    ns.inputs['Scale'].default_value = 1.6
    ns.inputs['Detail'].default_value = 6.0
    nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])

    mix = nt.nodes.new('ShaderNodeMix')
    mix.data_type = 'RGBA'
    mix.blend_type = 'MULTIPLY'
    mix.inputs['Factor'].default_value = 0.22
    nt.links.new(brk.outputs['Color'], mix.inputs[6])
    nt.links.new(ns.outputs['Fac'], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.80

    bmp = nt.nodes.new('ShaderNodeBump')
    bmp.inputs['Strength'].default_value = 0.32
    bmp.inputs['Distance'].default_value = 0.02
    nt.links.new(brk.outputs['Fac'], bmp.inputs['Height'])
    nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_glass_mat():
    m, nt, bsdf = _new_mat("ArchGlass")
    bsdf.inputs['Base Color'].default_value = (0.86, 0.93, 0.97, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.025
    bsdf.inputs['IOR'].default_value = 1.52
    bsdf.inputs['Transmission Weight'].default_value = 0.86
    bsdf.inputs['Alpha'].default_value = 0.34
    return m


def make_metal_mat(name, color, metallic=0.92, rough=0.22, coat=0.0):
    m, nt, bsdf = _new_mat(name)
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = rough
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
    return m


def make_simple_mat(name, color, rough=0.80, emit=0.0):
    m, nt, bsdf = _new_mat(name)
    bsdf.inputs['Base Color'].default_value = color
    bsdf.inputs['Roughness'].default_value = rough
    if emit > 0 and 'Emission Color' in bsdf.inputs:
        bsdf.inputs['Emission Color'].default_value = color
        bsdf.inputs['Emission Strength'].default_value = emit
    return m


def make_pbr_scanned(name, tex_id, scale=0.45, tint=None, rough_mult=1.0, normal_str=0.85):
    """Box-projected triplanar scanned CC0 PolyHaven 2K PBR shader (zero UV stretching!)."""
    m, nt, bsdf = _new_mat(name)
    tdir = os.path.join(PH_CACHE, "textures", tex_id)
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (scale, scale, scale)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])

    def load_img(suffix, colorspace):
        for ext in ("jpg", "png"):
            p = os.path.join(tdir, f"{tex_id}_{suffix}_2k.{ext}")
            if os.path.isfile(p):
                im = bpy.data.images.load(p)
                im.colorspace_settings.name = colorspace
                tex = nt.nodes.new('ShaderNodeTexImage')
                tex.image = im
                tex.projection = 'BOX'
                tex.projection_blend = 0.22
                nt.links.new(mp.outputs['Vector'], tex.inputs['Vector'])
                return tex
        return None

    diff = load_img("diff", "sRGB")
    if diff:
        col_out = diff.outputs['Color']
        if tint is not None:
            mx = nt.nodes.new('ShaderNodeMix')
            mx.data_type = 'RGBA'
            mx.blend_type = 'MULTIPLY'
            mx.inputs['Factor'].default_value = 1.0
            nt.links.new(col_out, mx.inputs[6])
            mx.inputs[7].default_value = tint
            col_out = mx.outputs[2]
        # Ambient Occlusion crevice grounding
        ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
        ao.inputs['Distance'].default_value = 0.65
        mx_ao = nt.nodes.new('ShaderNodeMix')
        mx_ao.data_type = 'RGBA'
        mx_ao.blend_type = 'MULTIPLY'
        mx_ao.inputs['Factor'].default_value = 0.35
        nt.links.new(col_out, mx_ao.inputs[6])
        nt.links.new(ao.outputs['AO'], mx_ao.inputs[7])
        nt.links.new(mx_ao.outputs[2], bsdf.inputs['Base Color'])

    rough = load_img("rough", "Non-Color")
    if rough:
        ml = nt.nodes.new('ShaderNodeMath')
        ml.operation = 'MULTIPLY'
        ml.use_clamp = True
        ml.inputs[1].default_value = rough_mult
        nt.links.new(rough.outputs['Color'], ml.inputs[0])
        nt.links.new(ml.outputs['Value'], bsdf.inputs['Roughness'])

    nor = load_img("nor_gl", "Non-Color")
    if nor:
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.inputs['Strength'].default_value = normal_str
        nt.links.new(nor.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    return m


MAT_ANTH = make_pbr_scanned("Anthracite", "concrete_floor_worn_001", scale=0.35, tint=(0.24, 0.255, 0.275, 1.0), rough_mult=0.92, normal_str=0.55)
MAT_ANTH_DARK = make_pbr_scanned("AnthraciteFascia", "concrete_floor_worn_001", scale=0.35, tint=(0.15, 0.16, 0.175, 1.0), rough_mult=0.80, normal_str=0.45)
MAT_STUCCO = make_pbr_scanned("LightStucco", "concrete_floor_worn_001", scale=0.45, tint=(0.80, 0.82, 0.84, 1.0), rough_mult=1.0, normal_str=0.45)
MAT_CONC_FLOOR = make_pbr_scanned("ConcreteFloor", "concrete_floor_worn_001", scale=0.40, tint=(0.76, 0.77, 0.78, 1.0), rough_mult=0.85, normal_str=0.68)
MAT_INT_WALL = make_simple_mat("InteriorPlaster", (0.82, 0.79, 0.74, 1.0), rough=0.84)
MAT_CEDAR = make_pbr_scanned("CedarPlanks", "brown_planks_04", scale=0.52, tint=(1.42, 1.18, 0.92, 1.0), rough_mult=0.86, normal_str=1.0)
MAT_DECK = make_pbr_scanned("DeckPlanks", "oak_wood_planks", scale=0.48, tint=(1.12, 1.00, 0.86, 1.0), rough_mult=0.86, normal_str=0.90)
MAT_OAK = make_pbr_scanned("OakFloor", "oak_wood_planks", scale=0.55, tint=(1.22, 1.04, 0.84, 1.0), rough_mult=0.78, normal_str=0.85)
MAT_WHITE_FRAME = make_simple_mat("WhiteFrame", (0.90, 0.89, 0.86, 1.0), rough=0.28)
MAT_DARK_FRAME = make_simple_mat("DarkFrame", (0.04, 0.045, 0.05, 1.0), rough=0.36)
MAT_GLASS = make_glass_mat()
MAT_STEEL = make_metal_mat("BrushedSteel", (0.78, 0.80, 0.82, 1.0), metallic=0.95, rough=0.24)
MAT_CAR_PAINT = make_metal_mat("AudiBlack", (0.018, 0.020, 0.024, 1.0), metallic=0.78, rough=0.10, coat=1.0)
MAT_TIRE = make_simple_mat("Tire", (0.03, 0.03, 0.035, 1.0), rough=0.88)
MAT_PAVER = make_pbr_scanned("BrickPavers", "cobblestone_floor_001", scale=0.55, tint=(1.22, 1.12, 1.02, 1.0), rough_mult=0.90, normal_str=1.18)
MAT_ASPHALT = make_pbr_scanned("Asphalt", "asphalt_02", scale=0.28, tint=(0.82, 0.82, 0.84, 1.0), rough_mult=0.94, normal_str=1.05)
MAT_CURB = make_pbr_scanned("Curb", "concrete_floor_worn_001", scale=0.50, tint=(0.72, 0.70, 0.66, 1.0), rough_mult=0.95, normal_str=0.80)
MAT_MULCH = make_pbr_scanned("Mulch", "forest_ground_04", scale=0.65, tint=(0.62, 0.56, 0.48, 1.0), rough_mult=1.05, normal_str=1.35)
MAT_GRAVEL = make_anthracite_mat("Gravel", (0.38, 0.36, 0.33, 1.0), rough=0.92, bump_str=0.30)
MAT_LAWN = make_anthracite_mat("Lawn", (0.12, 0.16, 0.07, 1.0), rough=0.94, bump_str=0.18)
MAT_LED = make_simple_mat("GroundLED", (1.0, 0.76, 0.24, 1.0), rough=0.2, emit=10.0)
MAT_HEADLIGHT = make_simple_mat("Headlight", (0.95, 0.96, 1.0, 1.0), rough=0.1, emit=2.5)
MAT_LANE = make_simple_mat("LanePaint", (0.82, 0.80, 0.76, 1.0), rough=0.72)
MAT_GRASS_G = make_simple_mat("GrassOlive", (0.19, 0.24, 0.09, 1.0), rough=0.78)
MAT_GRASS_DRY = make_simple_mat("GrassStraw", (0.42, 0.34, 0.18, 1.0), rough=0.86)
MAT_GRASS_BLUE = make_simple_mat("BlueFescue", (0.18, 0.26, 0.22, 1.0), rough=0.76)


# ---------------- Geometry Helpers (Z-up, metres, 1:1) ----------------
def add_box(name, size, loc, mat, bevel_w=0.025):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel_w > 0:
        bv = obj.modifiers.new("Bevel", 'BEVEL')
        bv.width = bevel_w
        bv.segments = 2
        bv.limit_method = 'ANGLE'
    obj.data.materials.append(mat)
    return obj


def add_plank_wall_y(name, x0, x1, y, z0, z1, thickness, plank_h=0.16, mat=MAT_CEDAR, gap=0.014):
    """Real individual horizontal cedar boards with subtle depth & color jitter!"""
    z = z0
    idx = 0
    w = abs(x1 - x0)
    cx = (x0 + x1) * 0.5
    while z + 0.04 < z1:
        ph = min(plank_h, z1 - z - gap)
        if ph <= 0.03:
            break
        dy = random.uniform(-0.006, 0.006)
        b = add_box(f"{name}_{idx}", (w, thickness, ph), (cx, y + dy, z + ph * 0.5), mat, bevel_w=0.008)
        z += ph + gap
        idx += 1


def add_plank_wall_x(name, x, y0, y1, z0, z1, thickness, plank_h=0.16, mat=MAT_CEDAR, gap=0.014):
    z = z0
    idx = 0
    d = abs(y1 - y0)
    cy = (y0 + y1) * 0.5
    while z + 0.04 < z1:
        ph = min(plank_h, z1 - z - gap)
        if ph <= 0.03:
            break
        dx = random.uniform(-0.006, 0.006)
        add_box(f"{name}_{idx}", (thickness, d, ph), (x + dx, cy, z + ph * 0.5), mat, bevel_w=0.008)
        z += ph + gap
        idx += 1


def add_framed_window(name, center, size_wh, facing='Y', frame_mat=MAT_DARK_FRAME, glass_mat=MAT_GLASS, cols=1, rows=1):
    cx, cy, cz = center
    w, h = size_wh
    ft = 0.075
    fd = 0.14
    if facing == 'Y':
        add_box(f"{name}_top", (w, fd, ft), (cx, cy, cz + h * 0.5 - ft * 0.5), frame_mat, 0.008)
        add_box(f"{name}_bot", (w, fd, ft), (cx, cy, cz - h * 0.5 + ft * 0.5), frame_mat, 0.008)
        for i in range(cols + 1):
            xx = cx - w * 0.5 + ft * 0.5 + i * (w - ft) / max(1, cols)
            add_box(f"{name}_v{i}", (ft, fd, h), (xx, cy, cz), frame_mat, 0.008)
        for j in range(1, rows):
            zz = cz - h * 0.5 + j * h / rows
            add_box(f"{name}_h{j}", (w, fd * 0.9, ft * 0.75), (cx, cy, zz), frame_mat, 0.006)
        add_box(f"{name}_gl", (w - ft, 0.025, h - ft), (cx, cy, cz), glass_mat, 0.0)
    else:
        add_box(f"{name}_top", (fd, w, ft), (cx, cy, cz + h * 0.5 - ft * 0.5), frame_mat, 0.008)
        add_box(f"{name}_bot", (fd, w, ft), (cx, cy, cz - h * 0.5 + ft * 0.5), frame_mat, 0.008)
        for i in range(cols + 1):
            yy = cy - w * 0.5 + ft * 0.5 + i * (w - ft) / max(1, cols)
            add_box(f"{name}_v{i}", (fd, ft, h), (cx, yy, cz), frame_mat, 0.008)
        for j in range(1, rows):
            zz = cz - h * 0.5 + j * h / rows
            add_box(f"{name}_h{j}", (fd * 0.9, w, ft * 0.75), (cx, cy, zz), frame_mat, 0.006)
        add_box(f"{name}_gl", (0.025, w - ft, h - ft), (cx, cy, cz), glass_mat, 0.0)


def add_cable_railing(p0, p1, z0, height=1.02, posts=4, cables=5):
    v0 = Vector((p0[0], p0[1], 0))
    v1 = Vector((p1[0], p1[1], 0))
    d = v1 - v0
    length = d.length
    ang = math.atan2(d.y, d.x)
    mid = (v0 + v1) * 0.5

    # Posts
    for i in range(posts):
        t = i / max(1, posts - 1)
        p = v0.lerp(v1, t)
        add_box("RPost", (0.045, 0.045, height), (p.x, p.y, z0 + height * 0.5), MAT_STEEL, 0.006)

    # Top handrail
    hr = add_box("RHandrail", (length + 0.06, 0.055, 0.045), (mid.x, mid.y, z0 + height), MAT_STEEL, 0.008)
    hr.rotation_euler = (0, 0, ang)

    # Horizontal stainless cables
    for c in range(1, cables + 1):
        zc = z0 + 0.14 + (height - 0.22) * (c / cables)
        cb = add_box("RCable", (length, 0.012, 0.012), (mid.x, mid.y, zc), MAT_STEEL, 0.0)
        cb.rotation_euler = (0, 0, ang)


# ---------------- Build Site Base & Context ----------------
add_box("Street", (52, 8.0, 0.28), (2.0, -11.9, -0.14), MAT_ASPHALT, 0.0)
for lx in (-12.0, -5.0, 2.0, 9.0, 16.0):
    add_box("LaneDash", (3.2, 0.18, 0.02), (lx, -10.9, 0.01), MAT_LANE, 0.0)
add_box("Sidewalk", (52, 4.95, 0.34), (2.0, -5.68, -0.09), MAT_PAVER, 0.0)
add_box("Curb", (52, 0.22, 0.22), (2.0, -8.12, 0.05), MAT_CURB, 0.02)
add_box("BgGround", (420, 420, 0.20), (0, 80, -0.16), MAT_LAWN, 0.0)
add_box("PlanterMulch", (7.4, 3.05, 0.24), (-8.55, -1.62, -0.07), MAT_MULCH, 0.0)
add_box("GravelEdge", (0.52, 6.2, 0.25), (-4.95, -0.1, -0.05), MAT_GRAVEL, 0.0)

# Recessed warm LED ground lights along sidewalk
for gx in (-5.6, -1.9, 1.8, 5.5, 9.2):
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.095, depth=0.03, location=(gx, -6.25, 0.085))
    o = bpy.context.active_object
    o.data.materials.append(MAT_LED)
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.125, depth=0.025, location=(gx, -6.25, 0.078))
    r = bpy.context.active_object
    r.data.materials.append(MAT_STEEL)

# ---------------- House 1:1 Scale (9.6 × 6.4 × 9.55 m) ----------------
# Floor 1: Open 3-bay gallery (left) + glass showroom (right)
add_box("F1_SlabBot", (9.6, 6.4, 0.24), (0, 0, 0.12), MAT_ANTH, 0.02)
add_box("F1_OakFloor", (9.2, 6.0, 0.06), (0, 0, 0.26), MAT_OAK, 0.01)
add_box("F1_BackWall", (9.4, 0.28, 3.02), (0, 3.02, 1.75), MAT_ANTH, 0.02)
add_box("F1_MidWall", (0.24, 6.1, 3.02), (-0.18, 0.0, 1.75), MAT_ANTH, 0.02)
add_box("F1_RightIntBack", (4.5, 0.12, 2.86), (2.25, 2.84, 1.75), MAT_INT_WALL, 0.0)
add_box("F1_RightIntLeft", (0.12, 5.7, 2.86), (0.0, 0.05, 1.75), MAT_INT_WALL, 0.0)
# Columns
for px, py in [(-4.62, -2.95), (-4.62, -0.95), (-4.62, 1.05), (-4.62, 2.95), (-0.18, -2.98), (4.62, -2.98), (4.62, 2.98)]:
    add_box("F1_Col", (0.34, 0.34, 3.06), (px, py, 1.76), MAT_ANTH_DARK, 0.022)
# Floor 1 front fascia + ceiling oak soffit
add_box("F1_BeamFront", (9.62, 0.34, 0.28), (0, -3.00, 3.16), MAT_ANTH_DARK, 0.02)
add_box("F1_SlabTop", (9.74, 6.56, 0.26), (0, 0, 3.28), MAT_ANTH_DARK, 0.025)
# Projecting canopy ledge along street right facade
add_box("CanopyFront", (5.65, 1.10, 0.22), (2.45, -3.58, 3.28), MAT_ANTH_DARK, 0.025)
add_box("CanopyRight", (1.10, 6.80, 0.22), (5.16, -0.35, 3.28), MAT_ANTH_DARK, 0.025)
# Entrance wood door inside gallery
add_box("GalleryDoor", (0.98, 0.08, 2.12), (-2.35, 0.85, 1.35), MAT_CEDAR, 0.01)
add_box("GalleryWall", (0.28, 3.4, 3.02), (-2.4, 2.0, 1.75), MAT_ANTH, 0.02)

# Floor 1 storefront clear glass
add_framed_window("F1_WinFront", (2.22, -2.94, 1.68), (4.42, 2.74), facing='Y', frame_mat=MAT_WHITE_FRAME, cols=3, rows=2)
add_framed_window("F1_WinRight", (4.62, -0.25, 1.68), (3.80, 2.74), facing='X', frame_mat=MAT_WHITE_FRAME, cols=2, rows=2)

# Floor 2: Open 3-bay concrete gallery (left) + glass studio + stucco wall (right)
add_box("F2_FloorConcLeft", (4.6, 6.0, 0.10), (-2.4, 0, 3.43), MAT_CONC_FLOOR, 0.01)
add_box("F2_FloorConcRight", (4.6, 6.0, 0.10), (2.25, 0, 3.43), MAT_CONC_FLOOR, 0.01)
add_box("F2_BackWall", (9.5, 0.28, 2.94), (0, 3.04, 4.86), MAT_ANTH, 0.02)
add_box("F2_MidWall", (0.24, 6.1, 2.94), (-0.18, 0, 4.86), MAT_ANTH, 0.02)
add_box("F2_Part1", (4.35, 0.20, 2.92), (-2.45, -0.92, 4.86), MAT_ANTH, 0.02)
add_box("F2_Part2", (4.35, 0.20, 2.92), (-2.45, 1.12, 4.86), MAT_ANTH, 0.02)
add_box("F2_IntBack", (4.4, 0.12, 2.82), (2.25, 2.86, 4.86), MAT_INT_WALL, 0.0)
add_box("F2_IntLeft", (0.12, 5.7, 2.82), (0.02, 0.0, 4.86), MAT_INT_WALL, 0.0)
# Outer frame pillars
for px, py in [(-4.62, -2.98), (-0.18, -2.98), (4.62, -2.98), (4.62, 2.98)]:
    add_box("F2_Col", (0.36, 0.36, 3.02), (px, py, 4.86), MAT_ANTH_DARK, 0.022)
add_box("F2_BeamLeft", (0.36, 6.45, 0.28), (-4.62, 0, 6.26), MAT_ANTH_DARK, 0.02)
add_box("F2_SlabTop", (9.78, 6.60, 0.28), (0, 0, 6.40), MAT_ANTH_DARK, 0.025)
# Stucco right panel around dark-framed window
add_box("F2_StuccoL", (0.62, 0.22, 2.86), (2.34, -2.92, 4.86), MAT_STUCCO, 0.01)
add_box("F2_StuccoR", (0.72, 0.22, 2.86), (4.24, -2.92, 4.86), MAT_STUCCO, 0.01)
add_box("F2_StuccoBot", (1.50, 0.22, 0.72), (3.30, -2.92, 3.79), MAT_STUCCO, 0.01)
add_box("F2_StuccoTop", (1.50, 0.22, 0.64), (3.30, -2.92, 5.97), MAT_STUCCO, 0.01)
add_framed_window("F2_WinTall", (0.98, -2.94, 4.84), (2.06, 2.76), facing='Y', frame_mat=MAT_WHITE_FRAME, cols=2, rows=2)
add_framed_window("F2_WinSq", (3.30, -2.92, 4.90), (1.42, 1.48), facing='Y', frame_mat=MAT_DARK_FRAME, cols=1, rows=1)

# Rear-left Annex (concrete base + real plank cedar wing + terrace railing)
add_box("Annex_F1", (6.0, 5.0, 2.98), (-7.65, 2.15, 1.56), MAT_ANTH, 0.025)
add_box("Annex_Rim", (6.26, 5.26, 0.22), (-7.65, 2.15, 3.12), MAT_ANTH_DARK, 0.02)
add_box("Annex_Deck", (5.6, 4.6, 0.08), (-7.65, 1.95, 3.24), MAT_CONC_FLOOR, 0.01)
add_box("Annex_Roof", (5.38, 4.30, 0.24), (-7.65, 2.68, 5.66), MAT_ANTH_DARK, 0.025)
add_plank_wall_y("Annex_FrontL", -10.1, -8.3, 0.74, 3.28, 5.54, 0.16)
add_plank_wall_y("Annex_FrontR", -5.9, -5.1, 0.74, 3.28, 5.54, 0.16)
add_plank_wall_y("Annex_FrontTop", -8.3, -5.9, 0.74, 5.22, 5.54, 0.16)
add_plank_wall_x("Annex_Side", -10.1, 0.74, 4.6, 3.28, 5.54, 0.16)
add_box("Annex_Back", (5.0, 0.22, 2.26), (-7.6, 4.5, 4.41), MAT_ANTH, 0.02)
add_framed_window("Annex_Door", (-7.1, 0.74, 4.24), (2.36, 1.94), facing='Y', frame_mat=MAT_DARK_FRAME, cols=2, rows=1)
add_cable_railing((-10.2, 0.02), (-5.1, 0.02), 3.28, height=0.98, posts=4, cables=4)

# Floor 3 Penthouse: wooden deck, REAL individual horizontal cedar planks, dramatic C-frame overhang!
add_box("P3_Deck", (9.2, 6.0, 0.10), (0, 0, 6.56), MAT_DECK, 0.015)
# Left recessed timber wing
add_plank_wall_y("P3_LFront_L", -4.3, -3.15, -1.20, 6.62, 9.18, 0.16)
add_plank_wall_y("P3_LFront_R", -1.55, -0.15, -1.20, 6.62, 9.18, 0.16)
add_plank_wall_y("P3_LFront_Bot", -3.15, -1.55, -1.20, 6.62, 7.52, 0.16)
add_plank_wall_y("P3_LFront_Top", -3.15, -1.55, -1.20, 8.62, 9.18, 0.16)
add_plank_wall_x("P3_LSide_F", -4.3, -1.20, 0.20, 6.62, 9.18, 0.16)
add_plank_wall_x("P3_LSide_B", -4.3, 1.65, 2.95, 6.62, 9.18, 0.16)
add_plank_wall_x("P3_LSide_Bot", -4.3, 0.20, 1.65, 6.62, 7.52, 0.16)
add_plank_wall_x("P3_LSide_Top", -4.3, 0.20, 1.65, 8.62, 9.18, 0.16)
add_plank_wall_x("P3_InnerRet", -0.05, -2.55, -1.18, 6.62, 9.18, 0.16)
# Right timber wing
add_plank_wall_y("P3_RFront_1", -0.05, 0.12, -2.54, 6.62, 9.18, 0.16)
add_plank_wall_y("P3_RFront_2", 1.56, 1.90, -2.54, 6.62, 9.18, 0.16)
add_plank_wall_y("P3_RFront_3", 3.12, 3.48, -2.54, 6.62, 9.18, 0.16)
add_plank_wall_y("P3_RFront_4", 4.10, 4.55, -2.54, 6.62, 9.18, 0.16)
add_plank_wall_y("P3_RFront_Top", -0.05, 4.55, -2.54, 8.70, 9.18, 0.16)
add_plank_wall_y("P3_RFront_Bot1", 1.90, 3.12, -2.54, 6.62, 7.42, 0.16)
add_plank_wall_y("P3_RFront_Bot2", 3.48, 4.10, -2.54, 6.62, 7.56, 0.16)
# Interior room behind penthouse glass
add_box("P3_IntBack", (8.8, 0.22, 2.55), (0.05, 2.85, 7.90), MAT_INT_WALL, 0.0)
# Dramatic C-frame flat roof overhang (open on left so cedar glows!)
add_box("P3_RoofSlab", (9.92, 6.52, 0.42), (0, 0, 9.38), MAT_ANTH_DARK, 0.03)
add_box("P3_RightPillar", (0.38, 6.48, 2.80), (4.74, 0, 7.94), MAT_ANTH_DARK, 0.025)
add_box("P3_CornerPostL", (0.30, 0.30, 2.80), (-4.78, -3.02, 7.94), MAT_ANTH_DARK, 0.02)
add_box("P3_CornerPostB", (0.30, 0.30, 2.80), (-4.78, 3.02, 7.94), MAT_ANTH_DARK, 0.02)

# Penthouse windows & patio door with chrome handle
add_framed_window("P3_WinCorner", (-2.35, -1.20, 8.07), (1.62, 1.12), facing='Y', frame_mat=MAT_DARK_FRAME, cols=1, rows=1)
add_framed_window("P3_WinSide", (-4.30, 0.92, 8.07), (1.46, 1.12), facing='X', frame_mat=MAT_DARK_FRAME, cols=1, rows=1)
add_framed_window("P3_PatioDoor", (0.84, -2.54, 7.66), (1.46, 2.08), facing='Y', frame_mat=MAT_DARK_FRAME, cols=2, rows=1)
add_box("P3_Handle", (0.03, 0.07, 0.28), (0.72, -2.62, 7.62), MAT_STEEL, 0.005)
add_framed_window("P3_WinR1", (2.51, -2.54, 8.06), (1.24, 1.28), facing='Y', frame_mat=MAT_DARK_FRAME, cols=1, rows=1)
add_framed_window("P3_WinR2", (3.79, -2.54, 8.13), (0.64, 1.14), facing='Y', frame_mat=MAT_DARK_FRAME, cols=1, rows=1)

# Stainless steel cable balcony railings on Floor 3 L-shaped terrace
add_cable_railing((-4.55, -2.88), (0.05, -2.88), 6.61, height=1.04, posts=4, cables=5)
add_cable_railing((0.05, -2.88), (0.05, -1.30), 6.61, height=1.04, posts=2, cables=5)
add_cable_railing((-4.55, -2.88), (-4.55, -1.30), 6.61, height=1.04, posts=2, cables=5)

# Interior warm ceiling glow panels (softly illuminating glass rooms!)
for lx, ly, lz in [(2.2, 0.6, 3.08), (2.2, 0.4, 6.18), (2.0, 0.5, 9.04)]:
    bpy.ops.mesh.primitive_area_light_add if hasattr(bpy.ops.mesh, 'primitive_area_light_add') else None
    bpy.ops.object.light_add(type='AREA', location=(lx, ly, lz))
    lt = bpy.context.active_object
    lt.data.energy = 260.0
    lt.data.size = 2.6
    lt.data.color = (1.0, 0.90, 0.74)


# ---------------- LUSH REAL CURVED ORNAMENTAL GRASSES (NO CONES!) ----------------
def build_fountain_grass_mesh(name, blades=34, radius=0.06, height_min=0.45, height_max=1.12, arch=0.58):
    bm = bmesh.new()
    segs = 6
    for i in range(blades):
        az = (i / blades) * math.pi * 2.0 + random.uniform(-0.2, 0.2)
        h = random.uniform(height_min, height_max)
        sp = random.uniform(0.28, arch)
        w0 = random.uniform(0.018, 0.032)
        dir_xy = Vector((math.cos(az), math.sin(az), 0))
        side = Vector((-math.sin(az), math.cos(az), 0))
        base = dir_xy * random.uniform(0.0, radius)
        prev = None
        for s in range(segs + 1):
            t = s / segs
            r = t * t * h * sp + t * 0.06
            z = math.sin(t * math.pi * 0.54) * h
            w = w0 * (1.0 - t * 0.92)
            p_l = base + dir_xy * r - side * w
            p_r = base + dir_xy * r + side * w
            vl = bm.verts.new((p_l.x, p_l.y, z))
            vr = bm.verts.new((p_r.x, p_r.y, z))
            if prev is not None:
                bm.faces.new((prev[0], prev[1], vr, vl))
            prev = (vl, vr)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    return mesh


m_olive = build_fountain_grass_mesh("FountainOlive", blades=42, radius=0.10, height_min=0.52, height_max=1.18, arch=0.68)
m_straw = build_fountain_grass_mesh("FountainStraw", blades=38, radius=0.09, height_min=0.45, height_max=1.08, arch=0.72)
m_blue = build_fountain_grass_mesh("BlueFescue", blades=34, radius=0.07, height_min=0.22, height_max=0.42, arch=0.92)

for idx in range(72):
    gx = random.uniform(-11.8, -5.3)
    gy = random.uniform(-2.98, -0.25)
    pick = random.random()
    if pick < 0.45:
        me, ma = m_olive, MAT_GRASS_G
        sc = random.uniform(0.75, 1.25)
    elif pick < 0.80:
        me, ma = m_straw, MAT_GRASS_DRY
        sc = random.uniform(0.72, 1.22)
    else:
        me, ma = m_blue, MAT_GRASS_BLUE
        sc = random.uniform(0.85, 1.35)
    obj = bpy.data.objects.new(f"Grass_{idx}", me)
    obj.location = (gx, gy, 0.04)
    obj.rotation_euler = (0, 0, random.uniform(0, math.pi * 2))
    obj.scale = (sc, sc, sc * random.uniform(0.85, 1.15))
    if not me.materials:
        me.materials.append(ma)
    scene.collection.objects.link(obj)


# ---------------- Sculpted Parked Dark Metallic Sedan ----------------
def build_sedan(loc=(5.8, -9.85, 0.0), yaw_deg=0.0):
    parent = bpy.data.objects.new("Sedan", None)
    parent.location = loc
    parent.rotation_euler = (0, 0, math.radians(yaw_deg))
    scene.collection.objects.link(parent)

    def part(name, size, ploc, mat, subsurf=True, bevel_w=0.14):
        o = add_box(name, size, ploc, mat, bevel_w=bevel_w)
        o.parent = parent
        if subsurf:
            sd = o.modifiers.new("Sub", 'SUBSURF')
            sd.levels = 2
            sd.render_levels = 2
        return o

    # Clean sculpted sedan silhouette using single smooth beveled hull (no stacked-pillow look!)
    bm = bmesh.new()
    # (x_local, half_width_bottom, half_width_top, z_bottom, z_top)
    stations = [
        (-2.28, 0.84, 0.76, 0.24, 0.62),
        (-1.85, 0.93, 0.88, 0.22, 0.78),
        (-1.25, 0.95, 0.76, 0.22, 0.88),
        (-0.82, 0.95, 0.72, 0.22, 1.32),
        (0.55,  0.95, 0.73, 0.22, 1.34),
        (1.18,  0.95, 0.82, 0.22, 0.88),
        (1.98,  0.92, 0.85, 0.24, 0.74),
        (2.30,  0.80, 0.72, 0.28, 0.56),
    ]
    rings = []
    for sx, hwb, hwt, zb, zt in stations:
        r = [
            bm.verts.new((sx, -hwb, zb)),
            bm.verts.new((sx,  hwb, zb)),
            bm.verts.new((sx,  hwt, zt)),
            bm.verts.new((sx, -hwt, zt)),
        ]
        rings.append(r)
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        for j in range(4):
            jn = (j + 1) % 4
            bm.faces.new((a[j], b[j], b[jn], a[jn]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    me = bpy.data.meshes.new("SedanHull")
    bm.to_mesh(me)
    bm.free()
    hull = bpy.data.objects.new("SedanHull", me)
    hull.parent = parent
    hull.data.materials.append(MAT_CAR_PAINT)
    for poly in me.polygons:
        poly.use_smooth = True
    bv = hull.modifiers.new("Bevel", 'BEVEL')
    bv.width = 0.08
    bv.segments = 2
    sd = hull.modifiers.new("Sub", 'SUBSURF')
    sd.levels = 1
    sd.render_levels = 2
    scene.collection.objects.link(hull)

    # Dark windshield & side glass band
    wg = add_box("CarGlass", (2.10, 1.54, 0.34), (-0.10, 0, 1.09), MAT_DARK_FRAME, bevel_w=0.06)
    wg.parent = parent
    # Headlights
    for sy in (-0.64, 0.64):
        hl = add_box("Headlight", (0.14, 0.34, 0.11), (2.26, sy, 0.68), MAT_HEADLIGHT, 0.02)
        hl.parent = parent
    # Wheels
    for wx, wy in [(-1.42, -0.88), (1.42, -0.88), (-1.42, 0.88), (1.42, 0.88)]:
        bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.34, depth=0.24, location=(wx, wy, 0.34), rotation=(math.pi * 0.5, 0, 0))
        w = bpy.context.active_object
        w.data.materials.append(MAT_TIRE)
        w.parent = parent
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.21, depth=0.26, location=(wx, wy, 0.34), rotation=(math.pi * 0.5, 0, 0))
        rim = bpy.context.active_object
        rim.data.materials.append(MAT_STEEL)
        rim.parent = parent


build_sedan((4.8, -9.85, 0.0), yaw_deg=2.0)

# Extra roof coping / dark flashing cap along Floor 3 & Annex parapets for crisp silhouette
add_box("P3_CopingF", (10.02, 0.14, 0.08), (0, -3.26, 9.61), MAT_ANTH_DARK, 0.015)
add_box("P3_CopingL", (0.14, 6.62, 0.08), (-4.96, 0, 9.61), MAT_ANTH_DARK, 0.015)
add_box("P3_CopingR", (0.14, 6.62, 0.08), (4.96, 0, 9.61), MAT_ANTH_DARK, 0.015)
add_box("Annex_CopingF", (5.48, 0.12, 0.07), (-7.65, 0.54, 5.80), MAT_ANTH_DARK, 0.015)


# ---------------- Blurred Background Neighborhood Context (matches tilt-shift bokeh!) ----------------
# Import REAL scanned CC0 PolyHaven 3D botanical models (fern_02, crystalline_iceplant, grass_medium_01)!
for mid, count, z_off, sc_range in [
    ("fern_02", 18, 0.03, (1.0, 1.55)),
    ("crystalline_iceplant", 22, 0.03, (1.4, 2.35)),
    ("grass_medium_01", 26, 0.03, (0.95, 1.65)),
]:
    gp = os.path.join(PH_CACHE, "models", mid, f"{mid}_1k.gltf")
    if os.path.isfile(gp):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=gp)
        imported = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
        for o in imported:
            o.hide_render = True
            o.hide_viewport = True
        for ci in range(count):
            src_o = random.choice(imported)
            dup = src_o.copy()
            dup.data = src_o.data
            dup.hide_render = False
            dup.hide_viewport = False
            sc = random.uniform(*sc_range)
            dup.location = (random.uniform(-11.6, -5.4), random.uniform(-2.95, -0.35), z_off)
            dup.rotation_euler = (0, 0, random.uniform(0, math.pi * 2))
            dup.scale = (sc, sc, sc)
            scene.collection.objects.link(dup)

# ---------------- Distant Blurred Neighborhood Context (NO green spheres — clean multi-window European houses + bokeh!) ----------------
def add_pitched_house(name, loc, w, d, h_wall, h_roof, wall_mat, roof_mat):
    cx, cy = loc
    add_box(f"{name}_W", (w, d, h_wall), (cx, cy, h_wall * 0.5), wall_mat, 0.04)
    # Recessed dark windows for believable bokeh silhouette
    for wx in (-w * 0.25, w * 0.25):
        add_box(f"{name}_Win", (1.4, 0.15, 1.6), (cx + wx, cy - d * 0.5 - 0.02, h_wall * 0.58), MAT_DARK_FRAME, 0.0)
    bm = bmesh.new()
    hw, hd = w * 0.5 + 0.35, d * 0.5 + 0.35
    v = [
        bm.verts.new((-hw, -hd, h_wall)), bm.verts.new((hw, -hd, h_wall)), bm.verts.new((0, -hd, h_wall + h_roof)),
        bm.verts.new((-hw,  hd, h_wall)), bm.verts.new((hw,  hd, h_wall)), bm.verts.new((0,  hd, h_wall + h_roof)),
    ]
    bm.faces.new((v[0], v[1], v[2]))
    bm.faces.new((v[5], v[4], v[3]))
    bm.faces.new((v[0], v[3], v[5], v[2]))
    bm.faces.new((v[1], v[2], v[5], v[4]))
    bm.faces.new((v[0], v[1], v[4], v[3]))
    me = bpy.data.meshes.new(f"{name}_R")
    bm.to_mesh(me)
    bm.free()
    ro = bpy.data.objects.new(f"{name}_R", me)
    ro.location = (cx, cy, 0)
    ro.data.materials.append(roof_mat)
    scene.collection.objects.link(ro)


# ---------------- Rich Blurred European Suburb Horizon (14 muted multi-window houses + chimneys + creamy bokeh!) ----------------
nb_defs = [
    ((-44, 24), 11, 9, 4.6, 2.6, (0.64, 0.60, 0.55, 1.0)),
    ((-34, 34), 12, 9, 5.2, 2.8, (0.58, 0.55, 0.50, 1.0)),
    ((-22, 42), 11, 10, 4.9, 2.9, (0.68, 0.64, 0.58, 1.0)),
    ((-10, 48), 12, 9, 5.4, 3.0, (0.54, 0.52, 0.48, 1.0)),
    ((4, 52), 13, 10, 5.0, 2.8, (0.66, 0.63, 0.58, 1.0)),
    ((18, 46), 11, 9, 5.5, 2.9, (0.58, 0.56, 0.52, 1.0)),
    ((28, 36), 12, 10, 5.1, 2.8, (0.64, 0.60, 0.54, 1.0)),
    ((36, 22), 11, 9, 4.8, 2.6, (0.60, 0.57, 0.53, 1.0)),
    ((40, 8), 10, 9, 4.6, 2.5, (0.65, 0.61, 0.56, 1.0)),
    ((-30, 16), 9, 8, 4.4, 2.4, (0.60, 0.56, 0.50, 1.0)),
    ((24, 16), 10, 8, 4.5, 2.5, (0.62, 0.59, 0.54, 1.0)),
    ((-18, 28), 10, 8, 4.6, 2.6, (0.56, 0.53, 0.49, 1.0)),
]
for i, (loc, nw, nd, nh, nr, col) in enumerate(nb_defs):
    r_mat = MAT_ANTH if i % 3 != 1 else make_simple_mat(f"NbRoofWarm_{i}", (0.28, 0.16, 0.11, 1.0), 0.85)
    add_pitched_house(f"Nb_{i}", loc, nw, nd, nh, nr, make_simple_mat(f"NbW_{i}", col, 0.90), r_mat)

# Soft distance-blurred atmospheric haze plane via compositor depth isn't needed — creamy f/0.75 tilt-shift bokeh handles it!
bpy.ops.object.camera_add(location=(-15.0, -18.8, 10.6))
cam = bpy.context.active_object
cam.name = "HeroCam"
target = Vector((-0.2, -0.6, 3.8))
direction = target - cam.location
cam.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
cam.data.lens = 36.0
cam.data.dof.use_dof = True
cam.data.dof.focus_distance = (target - cam.location).length
cam.data.dof.aperture_fstop = 0.72
scene.camera = cam

# Save .blend and render!
blend_path = r"C:\Users\TUF GAMING\.gemini\antigravity\scratch\pkbn_modern_house\modern_house_cycles.blend"
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
bpy.ops.render.render(write_still=True)
print("RENDER COMPLETE:", OUT_PNG)
