"""
PKBN COASTAL RUNTIME (Supports BOTH mode='no_gu' and mode='gu')
Driven by tiny declarative coastal_spec.json (~200 tokens instead of 3,000+!).

UPGRADED GU FEATURE:
  Realistic Branching Trees with individual thin leaf cards & layered conifer fronds!
  - ZERO balloon icospheres in Gu mode!
  - Recursive trunk -> primary limbs -> secondary twigs (tapered bmesh tubes)
  - Hundreds of randomly tilted, double-sided organic leaf cards with subsurface translucency
  - Natural autumn amber-gold / olive-green / spruce-pine palettes matching the photo!
"""
import json
import math
import os
import random
import sys
import time
import bmesh
import bpy
from mathutils import Vector, Matrix

DIR = r"C:\Users\TUF GAMING\.gemini\antigravity\scratch\pkbn_coastal"
SPEC_PATH = os.path.join(DIR, "coastal_spec.json")
MODE = "gu"
if "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    if args:
        MODE = args[0]  # "no_gu" or "gu"

IS_GU = (MODE == "gu")
OUT_DIR = os.path.join(DIR, "out_gu" if IS_GU else "out_nogu")
os.makedirs(OUT_DIR, exist_ok=True)
random.seed(108)

t_build_start = time.perf_counter()
scene = bpy.context.scene
with open(SPEC_PATH, "r", encoding="utf-8") as f:
    SPEC = json.load(f)

# Fast-AgX OPTIX (from pkbn_gu_base.blend)
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
prefs.get_devices()
for d in prefs.devices:
    d.use = True
scene.cycles.samples = 64 if IS_GU else 48
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.04
scene.cycles.max_bounces = 6 if IS_GU else 4
scene.cycles.diffuse_bounces = 3 if IS_GU else 2
scene.cycles.glossy_bounces = 2
scene.cycles.transmission_bounces = 4
scene.render.use_persistent_data = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720

# Clear template lights
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o, do_unlink=True)

# World & Lighting (NO GU = flat harsh midday | GU = warm crisp autumn morning sun + AgX)
wn, wl = scene.world.node_tree.nodes, scene.world.node_tree.links
if IS_GU:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -0.18
    for n in wn:
        if n.type == 'MAPPING':
            n.inputs["Rotation"].default_value = (0, 0, math.radians(142))
        elif n.type == 'BACKGROUND':
            n.inputs["Strength"].default_value = 1.05
    sd = bpy.data.lights.new("Sun", type='SUN')
    sd.energy = 4.9; sd.angle = math.radians(1.0); sd.color = (1.0, 0.94, 0.84)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(56), math.radians(10), math.radians(-58))
    scene.collection.objects.link(so)
else:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.25
    for n in wn:
        if n.type == 'BACKGROUND':
            n.inputs["Strength"].default_value = 1.75
    sd = bpy.data.lights.new("Sun", type='SUN')
    sd.energy = 3.0; sd.angle = math.radians(7.0); sd.color = (1.0, 1.0, 1.0)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(16), 0, 0)
    scene.collection.objects.link(so)

# Materials
M = bpy.data.materials
def mk(name, col, rough=0.5, metal=0.0, sss=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sss > 0 and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = sss
    return m

def make_cedar_shake_mat():
    m = bpy.data.materials.new("CedarShake"); m.use_nodes = True
    nt = m.node_tree; nodes, links = nt.nodes, nt.links; nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled"); bsdf.inputs["Roughness"].default_value = 0.78
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nodes.new("ShaderNodeTexCoord")
    brick = nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 2.6
    brick.inputs["Mortar Size"].default_value = 0.03
    brick.inputs["Color1"].default_value = (0.48, 0.44, 0.40, 1.0)
    brick.inputs["Color2"].default_value = (0.38, 0.35, 0.32, 1.0)
    brick.inputs["Mortar"].default_value = (0.20, 0.19, 0.18, 1.0)
    brick.offset = 0.5
    links.new(tc.outputs["Object"], brick.inputs["Vector"])
    links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.65; bump.inputs["Distance"].default_value = 0.03
    links.new(brick.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def make_bark_mat():
    m = bpy.data.materials.new("RealBark"); m.use_nodes = True
    nt = m.node_tree; nodes, links = nt.nodes, nt.links; nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled"); bsdf.inputs["Roughness"].default_value = 0.92
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (4.5, 4.5, 0.65)
    links.new(tc.outputs["Object"], mp.inputs["Vector"])
    ns = nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 6.0; ns.inputs["Detail"].default_value = 8.0
    links.new(mp.outputs["Vector"], ns.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.09, 0.068, 0.052, 1.0)
    ramp.color_ramp.elements[1].color = (0.21, 0.165, 0.125, 1.0)
    links.new(ns.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.85; bump.inputs["Distance"].default_value = 0.04
    links.new(ns.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m

if IS_GU:
    m_shingle = make_cedar_shake_mat()
    m_roof = M["ShingleRoof"]
    m_white = mk("TrimWhite", (0.93, 0.93, 0.91), 0.34)
    m_shutter = mk("ShutterNavy", (0.08, 0.10, 0.14), 0.46)
    m_lawn = M["SunlitLawn"]
    m_bark = make_bark_mat()
    m_glass = M["WindowGlass"]
    m_dark = M["InteriorDark"]
    m_leaf_autumn = mk("LeafAutumn", (0.58, 0.34, 0.06), 0.62, sss=0.25)
    m_leaf_gold = mk("LeafGold", (0.72, 0.52, 0.08), 0.60, sss=0.28)
    m_leaf_pine = mk("LeafPine", (0.085, 0.155, 0.065), 0.72, sss=0.14)
    m_leaf_spruce = mk("LeafSpruce", (0.065, 0.125, 0.055), 0.74, sss=0.12)
    m_hedge = mk("HedgeLeaf", (0.085, 0.16, 0.05), 0.80, sss=0.12)
    m_shrub_warm = mk("ShrubWarm", (0.34, 0.22, 0.10), 0.78, sss=0.15)
else:
    # Default uncurated raw look (plastic/neon)
    m_shingle = mk("ShingleRaw", (0.70, 0.66, 0.60), 0.28)
    m_roof = mk("RoofRaw", (0.32, 0.35, 0.40), 0.30)
    m_white = mk("TrimRaw", (1.0, 1.0, 1.0), 0.12)
    m_shutter = mk("ShutterRaw", (0.08, 0.18, 0.42), 0.25)
    m_lawn = mk("LawnRaw", (0.14, 0.54, 0.04), 0.35)
    m_bark = mk("BarkRaw", (0.34, 0.22, 0.12), 0.45)
    m_glass = mk("GlassRaw", (0.15, 0.28, 0.45), 0.05)
    m_dark = mk("DarkRaw", (0.08, 0.08, 0.10), 0.8)
    m_leaf_autumn = mk("AutRaw", (0.75, 0.48, 0.04), 0.28)
    m_leaf_gold = m_leaf_autumn
    m_leaf_pine = mk("PineRaw", (0.05, 0.48, 0.04), 0.28)
    m_leaf_spruce = m_leaf_pine
    m_hedge = m_leaf_pine
    m_shrub_warm = m_leaf_autumn

col = scene.collection
_cube_pool = {}
def box(name, loc, size, mat, rot=(0, 0, 0)):
    k = mat.name
    if k not in _cube_pool:
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
        ms = bpy.data.meshes.new(f"INST_C_{k}"); bm.to_mesh(ms); bm.free(); ms.materials.append(mat)
        _cube_pool[k] = ms
    o = bpy.data.objects.new(name, _cube_pool[k])
    o.location, o.scale, o.rotation_euler = loc, size, rot
    col.objects.link(o); return o

def gable(n, cx, cy, z0, wx, dy, wh, rise, axis='Y', ov=0.48):
    box(f"{n}_w", (cx, cy, z0 + wh * 0.5), (wx, dy, wh), m_shingle)
    bm = bmesh.new(); hx, hy = wx * 0.5, dy * 0.5
    if axis == 'Y':
        vs = [bm.verts.new(p) for p in [(-hx,-hy,0),(hx,-hy,0),(hx,hy,0),(-hx,hy,0),(0,-hy,rise),(0,hy,rise)]]
        bm.faces.new((vs[0],vs[1],vs[4])); bm.faces.new((vs[2],vs[3],vs[5]))
        bm.faces.new((vs[0],vs[4],vs[5],vs[3])); bm.faces.new((vs[1],vs[2],vs[5],vs[4]))
    else:
        vs = [bm.verts.new(p) for p in [(-hx,-hy,0),(hx,-hy,0),(hx,hy,0),(-hx,hy,0),(-hx,0,rise),(hx,0,rise)]]
        bm.faces.new((vs[0],vs[3],vs[4])); bm.faces.new((vs[1],vs[5],vs[2]))
        bm.faces.new((vs[0],vs[4],vs[5],vs[1])); bm.faces.new((vs[3],vs[2],vs[5],vs[4]))
    ms = bpy.data.meshes.new(f"{n}_g"); bm.to_mesh(ms); bm.free(); ms.materials.append(m_shingle)
    go = bpy.data.objects.new(f"{n}_g", ms); go.location = (cx, cy, z0 + wh); col.objects.link(go)
    if axis == 'Y':
        run = hx + ov; sl = math.hypot(run, rise + ov * (rise / hx)); ang = math.atan2(rise, hx)
        for s in (-1, 1):
            rx = cx + s * run * 0.5; rz = z0 + wh + rise * 0.5 - ov * (rise/hx) * 0.45
            box(f"{n}_r{s}", (rx, cy, rz), (sl, dy + ov*2, 0.16), m_roof, (0, s * ang, 0))
            box(f"{n}_f{s}", (rx, cy - dy*0.5 - ov - 0.02, rz - 0.02), (sl + 0.06, 0.08, 0.24), m_white, (0, s * ang, 0))
    else:
        run = hy + ov; sl = math.hypot(run, rise + ov * (rise / hy)); ang = math.atan2(rise, hy)
        for s in (-1, 1):
            ry = cy + s * run * 0.5; rz = z0 + wh + rise * 0.5 - ov * (rise/hy) * 0.45
            box(f"{n}_r{s}", (cx, ry, rz), (wx + ov*2, sl, 0.16), m_roof, (-s * ang, 0, 0))
            box(f"{n}_f{s}", (cx - wx*0.5 - ov - 0.02, ry, rz - 0.02), (0.08, sl + 0.06, 0.24), m_white, (-s * ang, 0, 0))

def coastal_window(n, x, y, z, w, h, shutters=True, panels=2):
    box(f"{n}_bk", (x, y - 0.02, z), (w, 0.06, h), m_dark)
    box(f"{n}_frt", (x, y - 0.08, z + h*0.5 + 0.06), (w + 0.24, 0.12, 0.12), m_white)
    box(f"{n}_frb", (x, y - 0.09, z - h*0.5 - 0.05), (w + 0.28, 0.16, 0.10), m_white)
    box(f"{n}_frl", (x - w*0.5 - 0.06, y - 0.07, z), (0.12, 0.11, h), m_white)
    box(f"{n}_frr", (x + w*0.5 + 0.06, y - 0.07, z), (0.12, 0.11, h), m_white)
    box(f"{n}_gl", (x, y - 0.06, z), (w - 0.04, 0.02, h - 0.04), m_glass)
    pw = w / panels
    for p in range(1, panels):
        box(f"{n}_m{p}", (x - w*0.5 + p * pw, y - 0.08, z), (0.08, 0.08, h), m_white)
    for p in range(panels):
        pcx = x - w*0.5 + (p + 0.5) * pw
        box(f"{n}_rh{p}", (pcx, y - 0.075, z), (pw - 0.02, 0.05, 0.045), m_white)
    if shutters:
        box(f"{n}_sl", (x - w*0.5 - 0.34, y - 0.07, z), (0.44, 0.06, h + 0.06), m_shutter)
        box(f"{n}_sr", (x + w*0.5 + 0.34, y - 0.07, z), (0.44, 0.06, h + 0.06), m_shutter)

# ------------------------------------------------------------------
# UPGRADED GU: REALISTIC BRANCHING LEAF-CARD TREES & CONIFER FRONDS
# ------------------------------------------------------------------
def add_branch_seg(bm, p0, p1, r0, r1, segs=6):
    vec = p1 - p0
    ln = vec.length
    if ln < 0.01:
        return
    z_axis = vec.normalized()
    up = Vector((0, 0, 1)) if abs(z_axis.z) < 0.92 else Vector((1, 0, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    ring0 = [bm.verts.new(p0 + (x_axis * math.cos(a) + y_axis * math.sin(a)) * r0) for a in [i * math.tau / segs for i in range(segs)]]
    ring1 = [bm.verts.new(p1 + (x_axis * math.cos(a) + y_axis * math.sin(a)) * r1) for a in [i * math.tau / segs for i in range(segs)]]
    for i in range(segs):
        ni = (i + 1) % segs
        bm.faces.new((ring0[i], ring0[ni], ring1[ni], ring1[i]))

def add_leaf_card(bm, center, size):
    """Small randomly oriented diamond/ovate leaf card (not a sphere!)."""
    rot = Matrix.Rotation(random.uniform(0, math.tau), 3, 'Z') @ \
          Matrix.Rotation(random.uniform(-1.1, 1.1), 3, 'X') @ \
          Matrix.Rotation(random.uniform(-0.8, 0.8), 3, 'Y')
    hw, hl = size * random.uniform(0.32, 0.48), size * random.uniform(0.75, 1.15)
    pts = [Vector((0, -hl * 0.4, 0)), Vector((hw, 0, 0.04 * size)),
           Vector((0, hl * 0.65, -0.03 * size)), Vector((-hw, 0, 0.04 * size))]
    vs = [bm.verts.new(center + rot @ p) for p in pts]
    bm.faces.new(vs)

def build_realistic_autumn_tree(name, pos, height):
    bm_wood = bmesh.new()
    bm_leaf = bmesh.new()
    tips = []
    # Recursive curving trunk & limbs
    def grow(p, dir_v, length, radius, depth):
        mid = p + dir_v * (length * 0.52) + Vector((random.uniform(-0.22, 0.22), random.uniform(-0.22, 0.22), 0))
        p_end = p + dir_v * length
        add_branch_seg(bm_wood, p, mid, radius, radius * 0.82, 6 if depth > 1 else 5)
        add_branch_seg(bm_wood, mid, p_end, radius * 0.82, radius * 0.64, 6 if depth > 1 else 5)
        if depth <= 0:
            tips.append(p_end)
            return
        n_sub = 3 if depth >= 2 else 2
        for k in range(n_sub):
            yaw = random.uniform(-1.2, 1.2) + (k - (n_sub - 1) * 0.5) * 1.15
            pitch = random.uniform(0.32, 0.72)
            # Lean overhanging left tree slightly toward house like the photo!
            lean = Vector((0.20, 0.08, 0.0)) if pos[0] < 0 and pos[1] < 0 else Vector((0, 0, 0))
            nd = (dir_v + Vector((math.cos(yaw) * pitch, math.sin(yaw) * pitch, random.uniform(0.15, 0.45))) + lean).normalized()
            grow(p_end, nd, length * random.uniform(0.68, 0.82), radius * 0.62, depth - 1)
    grow(Vector(pos), Vector((0.18 if pos[0] < 0 else -0.05, 0.06, 0.98)).normalized(), height * 0.36, 0.30, 3)

    # Scatter hundreds of tiny individual leaf cards around branch tips!
    for tip in tips:
        for _ in range(28):
            off = Vector((random.gauss(0, 0.58), random.gauss(0, 0.58), random.gauss(0.1, 0.36)))
            add_leaf_card(bm_leaf, tip + off, random.uniform(0.24, 0.44))

    mw = bpy.data.meshes.new(f"{name}_wood"); bm_wood.to_mesh(mw); bm_wood.free()
    for p in mw.polygons: p.use_smooth = True
    mw.materials.append(m_bark)
    col.objects.link(bpy.data.objects.new(f"{name}_wood", mw))

    ml = bpy.data.meshes.new(f"{name}_leaves"); bm_leaf.to_mesh(ml); bm_leaf.free()
    ml.materials.append(m_leaf_autumn if random.random() > 0.35 else m_leaf_gold)
    col.objects.link(bpy.data.objects.new(f"{name}_leaves", ml))

def build_realistic_conifer(name, pos, height, mat_needle):
    bm_wood = bmesh.new()
    bm_need = bmesh.new()
    base = Vector(pos)
    top = base + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), height))
    add_branch_seg(bm_wood, base, top, 0.32, 0.05, 7)

    # Layered horizontal boughs sweeping upward with dense needle cards
    tiers = 14
    for t_i in range(tiers):
        frac = 0.24 + (t_i / (tiers - 1)) * 0.74
        tz = height * frac
        bough_len = (1.0 - (t_i / tiers) * 0.80) * height * 0.26
        n_b = 5 if t_i < 8 else 4
        for b_i in range(n_b):
            ang = b_i * (math.tau / n_b) + t_i * 0.7 + random.uniform(-0.25, 0.25)
            p0 = base + Vector((0, 0, tz))
            p1 = p0 + Vector((math.cos(ang) * bough_len, math.sin(ang) * bough_len, -bough_len * 0.14 + (t_i / tiers) * 0.5))
            add_branch_seg(bm_wood, p0, p1, 0.065, 0.018, 4)
            # Needle clusters along the bough
            for s_i in range(1, 7):
                sf = s_i / 6.0
                cp = p0.lerp(p1, sf)
                for _ in range(9):
                    off = Vector((random.gauss(0, 0.36), random.gauss(0, 0.36), random.gauss(0.05, 0.18)))
                    add_leaf_card(bm_need, cp + off, random.uniform(0.28, 0.52))

    mw = bpy.data.meshes.new(f"{name}_wood"); bm_wood.to_mesh(mw); bm_wood.free()
    for p in mw.polygons: p.use_smooth = True
    mw.materials.append(m_bark)
    col.objects.link(bpy.data.objects.new(f"{name}_wood", mw))

    mn = bpy.data.meshes.new(f"{name}_needles"); bm_need.to_mesh(mn); bm_need.free()
    mn.materials.append(mat_needle)
    col.objects.link(bpy.data.objects.new(f"{name}_needles", mn))

def build_shrub(name, pos, radius, mat_leaf):
    bm = bmesh.new()
    c = Vector(pos)
    for _ in range(110):
        off = Vector((random.gauss(0, radius * 0.52), random.gauss(0, radius * 0.52), abs(random.gauss(0, radius * 0.42))))
        add_leaf_card(bm, c + off, random.uniform(0.20, 0.34))
    ms = bpy.data.meshes.new(name); bm.to_mesh(ms); bm.free(); ms.materials.append(mat_leaf)
    col.objects.link(bpy.data.objects.new(name, ms))

# ------------------------------------------------------------------
# Build House from Declarative JSON Spec
# ------------------------------------------------------------------
box("Lawn", (0, 2, -0.15), (105, 105, 0.3), m_lawn)
for g in SPEC["gables"]:
    gable(g["id"], g["pos"][0], g["pos"][1], g["pos"][2] + 0.9,
          g["size"][0], g["size"][1], g["size"][2] - 0.5, g["rise"], g["axis"], 0.48)

# Arched eyebrow dormer (center roof signature!)
bm_d = bmesh.new()
d_r = SPEC["dormer"]["r"]; dx, dy, dz = SPEC["dormer"]["pos"]
bmesh.ops.create_cone(bm_d, cap_ends=True, segments=18, radius1=d_r, radius2=d_r, depth=1.8,
                      matrix=Matrix.Rotation(math.radians(90), 4, 'X'))
md = bpy.data.meshes.new("EyebrowDormer"); bm_d.to_mesh(md); bm_d.free(); md.materials.append(m_white)
do = bpy.data.objects.new("EyebrowDormer", md); do.location = (dx, dy, dz); do.scale = (1.1, 1.0, 0.62); col.objects.link(do)
box("DormerGlass", (dx, dy - 0.91, dz + 0.04), (1.35, 0.05, 0.52), m_glass)

# Wraparound porch + white columns + vertical picket railing + lattice skirting
box("PorchDeck", (-0.6, -2.5, 0.95), (18.8, 4.8, 0.22), m_white)
box("PorchBase", (-0.6, -2.5, 0.45), (18.4, 4.4, 0.88), m_dark)
box("PorchRoof", (-0.6, -2.9, 3.85), (19.2, 4.2, 0.24), m_white)
for px in (-9.6, -6.4, -3.2, 0.0, 3.2, 6.4, 8.6):
    box(f"Col_{px}", (px, -4.6, 2.4), (0.28, 0.28, 2.9), m_white)
box("RailTop", (-0.6, -4.6, 1.88), (18.6, 0.14, 0.10), m_white)
box("RailBot", (-0.6, -4.6, 1.12), (18.6, 0.12, 0.08), m_white)
# Instanced crisp vertical porch balusters (super fast!)
for i in range(62):
    bx = -9.5 + i * 0.295
    box(f"Bal_{i}", (bx, -4.6, 1.50), (0.04, 0.04, 0.72), m_white)
# Lattice skirt bars under porch
for i in range(44):
    lx = -9.5 + i * 0.42
    box(f"LatA_{i}", (lx, -4.72, 0.45), (0.04, 0.04, 1.15), m_white, (0, math.radians(45), 0))
    box(f"LatB_{i}", (lx, -4.72, 0.45), (0.04, 0.04, 1.15), m_white, (0, math.radians(-45), 0))

# Windows with charcoal shutters
coastal_window("WL", -3.8, -3.22, 5.15, 1.55, 1.55, shutters=True, panels=2)
coastal_window("WR", 4.1, -3.22, 5.15, 1.55, 1.55, shutters=True, panels=2)
coastal_window("WP1", -3.8, -1.82, 2.28, 2.25, 1.65, shutters=False, panels=2)
coastal_window("WP2", 1.8, -1.82, 2.28, 4.45, 1.72, shutters=False, panels=4)

# Trees & shrubs
for i, t_spec in enumerate(SPEC["trees"]):
    if IS_GU:
        if t_spec["kind"] == "autumn":
            build_realistic_autumn_tree(f"Tree_{i}", t_spec["pos"], t_spec["h"])
        else:
            mat_n = m_leaf_pine if t_spec["kind"] == "pine" else m_leaf_spruce
            build_realistic_conifer(f"Tree_{i}", t_spec["pos"], t_spec["h"], mat_n)
    else:
        # Uncurated balloon sphere trees for 0-Gu contrast
        tx, ty, _ = t_spec["pos"]; th = t_spec["h"]
        bm_t = bmesh.new(); bmesh.ops.create_cone(bm_t, cap_ends=True, segments=8, radius1=0.28, radius2=0.14, depth=th*0.65)
        mt = bpy.data.meshes.new(f"RT_{i}"); bm_t.to_mesh(mt); bm_t.free(); mt.materials.append(m_bark)
        ot = bpy.data.objects.new(f"RT_{i}", mt); ot.location = (tx, ty, th*0.32); col.objects.link(ot)
        bm_c = bmesh.new(); bmesh.ops.create_icosphere(bm_c, subdivisions=2, radius=th*0.28)
        mc = bpy.data.meshes.new(f"RC_{i}"); bm_c.to_mesh(mc); bm_c.free()
        mc.materials.append(m_leaf_autumn if t_spec["kind"] == "autumn" else m_leaf_pine)
        oc = bpy.data.objects.new(f"RC_{i}", mc); oc.location = (tx, ty, th*0.72); col.objects.link(oc)

if IS_GU:
    # Realistic leaf-card garden shrubs along the white porch & left hedge!
    for i, (sx, sy, sr, sm) in enumerate([
        (-10.2, -3.5, 1.45, m_hedge), (-9.0, -4.3, 1.15, m_shrub_warm),
        (-7.4, -4.9, 0.78, m_hedge), (-3.8, -5.2, 0.68, m_shrub_warm),
        (-1.6, -5.2, 0.72, m_hedge), (1.8, -5.2, 0.65, m_shrub_warm),
        (5.5, -5.2, 0.75, m_hedge), (8.2, -4.9, 0.85, m_shrub_warm),
    ]):
        build_shrub(f"Shrub_{i}", (sx, sy, 0.05), sr, sm)
    # Scattered fallen autumn leaves on lawn!
    bm_fl = bmesh.new()
    for _ in range(180):
        add_leaf_card(bm_fl, Vector((random.uniform(-16, 12), random.uniform(-16, -5.5), 0.03)), random.uniform(0.14, 0.24))
    mfl = bpy.data.meshes.new("FallenLeaves"); bm_fl.to_mesh(mfl); bm_fl.free(); mfl.materials.append(m_leaf_gold)
    col.objects.link(bpy.data.objects.new("FallenLeaves", mfl))

# Camera
cd = bpy.data.cameras.new("Cam"); cd.lens = 30
if IS_GU:
    cd.dof.use_dof = True; cd.dof.focus_distance = 24.5; cd.dof.aperture_fstop = 8.0
co = bpy.data.objects.new("Cam", cd); co.location = (-13.5, -22.0, 2.15)
co.rotation_euler = (Vector((-0.4, 0.2, 3.6)) - co.location).to_track_quat('-Z', 'Y').to_euler()
col.objects.link(co); scene.camera = co

build_ms = (time.perf_counter() - t_build_start) * 1000.0
tr = time.perf_counter()
out_name = "gu_final.png" if IS_GU else "nogu_final.png"
scene.render.filepath = os.path.join(OUT_DIR, out_name)
bpy.ops.render.render(write_still=True)
render_ms = (time.perf_counter() - tr) * 1000.0

metrics = {
    "mode": f"pkbn_{MODE}",
    "build_ms": round(build_ms, 1),
    "render_ms": round(render_ms, 1),
    "total_ms": round(build_ms + render_ms, 1),
    "triangles": sum(len(p.vertices) - 2 for o in scene.objects if o.type == 'MESH' and not o.hide_render for p in o.data.polygons),
    "unique_meshes": len(bpy.data.meshes),
    "samples": scene.cycles.samples,
}
with open(os.path.join(OUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
    json.dump(metrics, f, indent=2)
print(f"COASTAL_{MODE.upper()}:", json.dumps(metrics))

def export_unity_fbx(filepath):
    """Export FBX with Unity-safe Principled BSDF colors baked from ANY procedural node.
    - Leaves real image textures (TEX_IMAGE) untouched so embed_textures=True keeps them.
    - Automatically flattens procedural links (Brick/Noise/ColorRamp/Mix/AO) by sampling
      a representative RGBA color so Unity never imports flat white materials.
    """
    fallback_colors = {
        "SunlitLawn":  (0.14, 0.24, 0.06, 1.0),
        "CedarShake":  (0.42, 0.39, 0.35, 1.0),
        "ShingleRoof": (0.28, 0.29, 0.31, 1.0),
        "RealBark":    (0.15, 0.11, 0.08, 1.0),
        "TreeBark":    (0.18, 0.13, 0.09, 1.0),
    }

    def _find_image_upstream(node, seen=None):
        seen = seen or set()
        if node in seen:
            return False
        seen.add(node)
        if node.type == 'TEX_IMAGE' and node.image is not None:
            return True
        for inp in node.inputs:
            if inp.is_linked and _find_image_upstream(inp.links[0].from_node, seen):
                return True
        return False

    def _sample_color(node):
        if node.type == 'VALTORGB' and node.color_ramp.elements:
            els = node.color_ramp.elements
            return tuple(els[len(els) // 2].color)
        if node.type == 'TEX_BRICK':
            return tuple(node.inputs["Color1"].default_value)
        if node.type == 'MIX' and node.data_type == 'RGBA':
            return tuple(node.inputs["B"].default_value)
        if node.type == 'AMBIENT_OCCLUSION':
            return tuple(node.inputs["Color"].default_value)
        return None

    for m in bpy.data.materials:
        nt = getattr(m, "node_tree", None)
        if nt is None:
            continue
        bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        bc = bsdf.inputs.get("Base Color")
        if bc is None or not bc.is_linked:
            continue
        base_name = m.name.split(".")[0]
        src_node = bc.links[0].from_node
        if base_name in fallback_colors:
            for lk in list(bc.links):
                nt.links.remove(lk)
            bc.default_value = fallback_colors[base_name]
        elif not _find_image_upstream(src_node):
            col = _sample_color(src_node)
            if col is not None:
                for lk in list(bc.links):
                    nt.links.remove(lk)
                bc.default_value = col

    bpy.ops.object.select_all(action='DESELECT')
    for o in bpy.context.scene.objects:
        if o.type == 'MESH' and not o.hide_render:
            o.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        apply_unit_scale=True,
        bake_space_transform=False,
        mesh_smooth_type='FACE',
        path_mode='COPY',
        embed_textures=True,
    )
    print(f"UNITY_FBX_OK: {filepath}")
