"""
One-time PKBN base cache builder: creates pkbn_gu_base.blend with:
- Pre-configured Gu profile (minamikensei: AgX Medium High Contrast, exposure, HDRI, sun)
- Pre-built 2K CC0 PolyHaven PBR material library
- Pre-imported CC0 glTF botanical templates (fern_02, crystalline_iceplant, grass_medium_01)
- Tuned Fast-AgX OPTIX render settings (use_persistent_data=True)
"""
import math
import os
import time
import bpy

DIR = r"C:\Users\TUF GAMING\.gemini\antigravity\scratch\pkbn_craftsman"
BASE_BLEND = os.path.join(DIR, "pkbn_gu_base.blend")
ASSET_ROOT = r"C:\Users\TUF GAMING\.pkbn\assets"

t0 = time.perf_counter()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Fast-AgX OPTIX settings
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.cycles.samples = 48
scene.cycles.use_denoising = True
scene.cycles.denoiser = 'OPTIX'
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.045
scene.cycles.max_bounces = 4
scene.cycles.diffuse_bounces = 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 4
scene.cycles.transparent_max_bounces = 4
scene.cycles.volume_bounces = 0
scene.cycles.sample_clamp_indirect = 8.0
scene.cycles.use_auto_tile = False
scene.render.use_persistent_data = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = -0.35

# World HDRI
hdri_path = os.path.join(ASSET_ROOT, "hdri", "kloofendal_38d_partly_cloudy_puresky_2k.hdr")
world = bpy.data.worlds.new("PKBNWorld")
scene.world = world
world.use_nodes = True
wn, wl = world.node_tree.nodes, world.node_tree.links
wn.clear()
tc = wn.new("ShaderNodeTexCoord")
mp = wn.new("ShaderNodeMapping")
mp.inputs["Rotation"].default_value = (0, 0, math.radians(118))
env = wn.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(hdri_path, check_existing=True)
bg = wn.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 0.95
out_w = wn.new("ShaderNodeOutputWorld")
wl.new(tc.outputs["Generated"], mp.inputs["Vector"])
wl.new(mp.outputs["Vector"], env.inputs["Vector"])
wl.new(env.outputs["Color"], bg.inputs["Color"])
wl.new(bg.outputs["Background"], out_w.inputs["Surface"])

# Afternoon sun
sun_data = bpy.data.lights.new("Sun", type='SUN')
sun_data.energy = 4.6
sun_data.angle = math.radians(1.1)
sun_data.color = (1.0, 0.95, 0.87)
sun_obj = bpy.data.objects.new("Sun", sun_data)
sun_obj.rotation_euler = (math.radians(51), math.radians(10), math.radians(-52))
scene.collection.objects.link(sun_obj)

# PBR Materials
def load_img(path, cs='sRGB'):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = cs
    return img

def make_pbr_tex_mat(name, folder, scale=1.0, tint=(1, 1, 1), tint_fac=0.0,
                     rough_mult=1.0, bump_str=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc_n = nodes.new("ShaderNodeTexCoord")
    mp_n = nodes.new("ShaderNodeMapping")
    mp_n.inputs["Scale"].default_value = (scale, scale, scale)
    links.new(tc_n.outputs["Object"], mp_n.inputs["Vector"])

    diff_f = os.path.join(ASSET_ROOT, "textures", folder, f"{folder}_diff_2k.jpg")
    rough_f = os.path.join(ASSET_ROOT, "textures", folder, f"{folder}_rough_2k.jpg")
    nor_f = os.path.join(ASSET_ROOT, "textures", folder, f"{folder}_nor_gl_2k.jpg")

    td = nodes.new("ShaderNodeTexImage")
    td.image = load_img(diff_f, 'sRGB')
    td.projection = 'BOX'
    td.projection_blend = 0.25
    links.new(mp_n.outputs["Vector"], td.inputs["Vector"])

    if tint_fac > 0.0:
        mix = nodes.new("ShaderNodeMix")
        mix.data_type = 'RGBA'
        mix.blend_type = 'MULTIPLY' if tint_fac >= 0.8 else 'MIX'
        mix.inputs["Factor"].default_value = tint_fac
        mix.inputs["B"].default_value = (*tint, 1.0)
        links.new(td.outputs["Color"], mix.inputs["A"])
        links.new(mix.outputs["Result"], bsdf.inputs["Base Color"])
    else:
        links.new(td.outputs["Color"], bsdf.inputs["Base Color"])

    if os.path.exists(rough_f):
        tr = nodes.new("ShaderNodeTexImage")
        tr.image = load_img(rough_f, 'Non-Color')
        tr.projection = 'BOX'
        tr.projection_blend = 0.25
        links.new(mp_n.outputs["Vector"], tr.inputs["Vector"])
        mm = nodes.new("ShaderNodeMath")
        mm.operation = 'MULTIPLY'
        mm.inputs[1].default_value = rough_mult
        mm.use_clamp = True
        links.new(tr.outputs["Color"], mm.inputs[0])
        links.new(mm.outputs["Value"], bsdf.inputs["Roughness"])

    if os.path.exists(nor_f):
        tn = nodes.new("ShaderNodeTexImage")
        tn.image = load_img(nor_f, 'Non-Color')
        tn.projection = 'BOX'
        tn.projection_blend = 0.25
        links.new(mp_n.outputs["Vector"], tn.inputs["Vector"])
        nm = nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = bump_str
        links.new(tn.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def make_siding_mat(name, base_col, orient='VERT', spacing=0.22):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.56
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc_n = nodes.new("ShaderNodeTexCoord")
    wave = nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'BANDS'
    wave.bands_direction = 'X' if orient == 'VERT' else 'Z'
    wave.wave_profile = 'SAW' if orient == 'HORIZ' else 'SIN'
    wave.inputs["Scale"].default_value = 1.0 / spacing
    links.new(tc_n.outputs["Object"], wave.inputs["Vector"])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 18.0
    noise.inputs["Detail"].default_value = 4.0
    links.new(tc_n.outputs["Object"], noise.inputs["Vector"])
    ao = nodes.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = 0.45
    ao.inputs["Color"].default_value = (*base_col, 1.0)
    mix_col = nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MULTIPLY'
    mix_col.inputs["Factor"].default_value = 0.22
    links.new(ao.outputs["Color"], mix_col.inputs["A"])
    links.new(noise.outputs["Fac"], mix_col.inputs["B"])
    links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35 if orient == 'VERT' else 0.45
    bump.inputs["Distance"].default_value = 0.03
    links.new(wave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def make_simple_pbr(name, col, rough=0.35, metal=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*col, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Coat Weight"].default_value = coat
    return m

def make_glass_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.72, 0.84, 0.94, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.04
    bsdf.inputs["IOR"].default_value = 1.52
    bsdf.inputs["Transmission Weight"].default_value = 0.82
    bsdf.inputs["Coat Weight"].default_value = 0.35
    return m

def make_lawn_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.90
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc_n = nodes.new("ShaderNodeTexCoord")
    n1 = nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 1.6
    n1.inputs["Detail"].default_value = 6.0
    links.new(tc_n.outputs["Object"], n1.inputs["Vector"])
    n2 = nodes.new("ShaderNodeTexNoise")
    n2.inputs["Scale"].default_value = 28.0
    n2.inputs["Detail"].default_value = 8.0
    links.new(tc_n.outputs["Object"], n2.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.30
    ramp.color_ramp.elements[0].color = (0.095, 0.165, 0.042, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (0.215, 0.315, 0.082, 1.0)
    links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.05
    links.new(n2.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

make_siding_mat("SidingHoriz", (0.14, 0.215, 0.295), 'HORIZ', 0.22)
make_siding_mat("SidingVert", (0.125, 0.195, 0.270), 'VERT', 0.30)
make_pbr_tex_mat("Fieldstone", "cobblestone_floor_001", scale=0.68, tint=(0.86, 0.80, 0.74), tint_fac=0.85, rough_mult=1.05, bump_str=1.0)
make_pbr_tex_mat("ShingleRoof", "asphalt_02", scale=0.9, tint=(0.55, 0.56, 0.58), tint_fac=0.82, rough_mult=1.0, bump_str=0.85)
make_simple_pbr("StandingSeamMetal", (0.11, 0.125, 0.145), rough=0.28, metal=0.85, coat=0.2)
make_simple_pbr("WhiteTrim", (0.91, 0.92, 0.93), rough=0.32, coat=0.12)
make_pbr_tex_mat("TimberTruss", "brown_planks_04", scale=1.2, tint=(0.82, 0.62, 0.44), tint_fac=0.88, rough_mult=0.95, bump_str=0.6)
make_pbr_tex_mat("FrontDoorWood", "oak_wood_planks", scale=1.0, tint=(0.55, 0.36, 0.22), tint_fac=0.9, rough_mult=0.85, bump_str=0.5)
make_glass_mat("WindowGlass")
make_simple_pbr("InteriorDark", (0.04, 0.05, 0.07), rough=0.9)
make_pbr_tex_mat("ConcreteWalk", "concrete_floor_worn_001", scale=0.35, tint=(1.0, 0.99, 0.96), tint_fac=0.55, rough_mult=0.85, bump_str=0.25)
make_pbr_tex_mat("GardenMulch", "forest_ground_04", scale=0.55, tint=(0.58, 0.44, 0.34), tint_fac=0.9, rough_mult=1.1, bump_str=0.85)
make_lawn_mat("SunlitLawn")
make_pbr_tex_mat("TreeBark", "brown_planks_04", scale=1.4, tint=(0.48, 0.42, 0.36), tint_fac=0.92, rough_mult=1.1, bump_str=1.0)
make_simple_pbr("TreeFoliage", (0.09, 0.19, 0.05), rough=0.84)
make_simple_pbr("TreeFoliageWarm", (0.16, 0.25, 0.07), rough=0.84)

# Pre-import glTF templates into hidden Templates collection
tpl_col = bpy.data.collections.new("PKBN_Templates")
scene.collection.children.link(tpl_col)
for folder, tag in [("fern_02", "TPL_fern"), ("crystalline_iceplant", "TPL_ice"), ("grass_medium_01", "TPL_grass")]:
    path = os.path.join(ASSET_ROOT, "models", folder, f"{folder}_1k.gltf")
    before = set(scene.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    idx = 0
    for o in [x for x in scene.objects if x not in before and x.type == 'MESH']:
        o.name = f"{tag}_{idx}"
        idx += 1
        for c in list(o.users_collection):
            c.objects.unlink(o)
        tpl_col.objects.link(o)
        o.hide_render = True
        o.hide_viewport = True

# Fake user on all materials so they survive empty scenes
for m in bpy.data.materials:
    m.use_fake_user = True

# Pack nothing (keep fast external refs to local cache!)
bpy.ops.wm.save_as_mainfile(filepath=BASE_BLEND)
print(f"BAKED_BASE: {BASE_BLEND} in {(time.perf_counter()-t0)*1000:.1f} ms")
