"""
PKBN HIGHLAND VILLAGE RUNTIME (mode='no_gu' or mode='gu')
Driven by tiny declarative village_spec.json (~105 tokens!)
Follows map-rules.md anti-AI rules in Gu mode:
- Two sculpted karst limestone peaks framing a green valley saddle
- Winding organic concrete/dirt village road
- 38+ clustered Hmong rammed-earth houses (ochre-yellow walls, weathered gray yin-yang tile gable roofs)
  with Big-Medium-Small grouping, jittered rotation, courtyards & doors facing the lane
- Hundreds of instanced realistic foliage clusters blanketing the karst hills & yards
- Crisp cyan-blue sky + warm morning directional sunlight carving valley shadows!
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

DIR = r"C:\Users\TUF GAMING\.gemini\antigravity\scratch\pkbn_village"
SPEC_PATH = os.path.join(DIR, "village_spec.json")
MODE = "gu"
if "--" in sys.argv:
    args = sys.argv[sys.argv.index("--") + 1:]
    if args:
        MODE = args[0]

IS_GU = (MODE == "gu")
OUT_DIR = os.path.join(DIR, "out_gu" if IS_GU else "out_nogu")
os.makedirs(OUT_DIR, exist_ok=True)
with open(SPEC_PATH, "r", encoding="utf-8") as f:
    SPEC = json.load(f)
random.seed(SPEC["houses"]["cluster_seed"])

t_build = time.perf_counter()
scene = bpy.context.scene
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
scene.render.use_persistent_data = True
scene.render.resolution_x = 1280
scene.render.resolution_y = 720

# Clear template lights
for o in list(scene.objects):
    if o.type == 'LIGHT':
        bpy.data.objects.remove(o, do_unlink=True)

# Sky & Sun
wn, wl = scene.world.node_tree.nodes, scene.world.node_tree.links
wn.clear()
tc = wn.new("ShaderNodeTexCoord"); sep = wn.new("ShaderNodeSeparateXYZ")
ramp = wn.new("ShaderNodeValToRGB")
if IS_GU:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -0.25
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.45, 0.85, 0.96, 1.0)
    ramp.color_ramp.elements[1].position = 0.45; ramp.color_ramp.elements[1].color = (0.08, 0.48, 0.88, 1.0)
    bg = wn.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 1.05
    sd = bpy.data.lights.new("Sun", type='SUN')
    sd.energy = 5.2; sd.angle = math.radians(1.0); sd.color = (1.0, 0.95, 0.84)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(54), math.radians(8), math.radians(62))
    scene.collection.objects.link(so)
else:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0.30
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (0.78, 0.84, 0.90, 1.0)
    ramp.color_ramp.elements[1].position = 0.5; ramp.color_ramp.elements[1].color = (0.52, 0.68, 0.86, 1.0)
    bg = wn.new("ShaderNodeBackground"); bg.inputs["Strength"].default_value = 1.75
    sd = bpy.data.lights.new("Sun", type='SUN')
    sd.energy = 2.8; sd.angle = math.radians(8.0); sd.color = (1.0, 1.0, 1.0)
    so = bpy.data.objects.new("Sun", sd)
    so.rotation_euler = (math.radians(14), 0, 0)
    scene.collection.objects.link(so)
out_w = wn.new("ShaderNodeOutputWorld")
wl.new(tc.outputs["Generated"], sep.inputs["Vector"])
wl.new(sep.outputs["Z"], ramp.inputs["Fac"])
wl.new(ramp.outputs["Color"], bg.inputs["Color"])
wl.new(bg.outputs["Background"], out_w.inputs["Surface"])

# Materials (No deprecation warnings!)
def mk(name, col, rough=0.65, sss=0.0):
    m = bpy.data.materials.new(name)
    if not getattr(m, "use_nodes", True):
        m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = rough
    if sss > 0 and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = sss
    return m

def make_terrain_mat():
    m = bpy.data.materials.new("KarstTerrain")
    if not getattr(m, "use_nodes", True): m.use_nodes = True
    nt = m.node_tree; nodes, links = nt.nodes, nt.links; nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled"); bsdf.inputs["Roughness"].default_value = 0.92
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tcn = nodes.new("ShaderNodeTexCoord")
    n1 = nodes.new("ShaderNodeTexNoise"); n1.inputs["Scale"].default_value = 0.08; n1.inputs["Detail"].default_value = 6.0
    n2 = nodes.new("ShaderNodeTexNoise"); n2.inputs["Scale"].default_value = 0.8; n2.inputs["Detail"].default_value = 8.0
    links.new(tcn.outputs["Object"], n1.inputs["Vector"])
    links.new(tcn.outputs["Object"], n2.inputs["Vector"])
    rmp = nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].position = 0.28; rmp.color_ramp.elements[0].color = (0.045, 0.115, 0.025, 1.0)
    e = rmp.color_ramp.elements.new(0.58); e.color = (0.11, 0.22, 0.042, 1.0)
    rmp.color_ramp.elements[-1].position = 0.82; rmp.color_ramp.elements[-1].color = (0.28, 0.26, 0.14, 1.0)
    links.new(n1.outputs["Fac"], rmp.inputs["Fac"])
    links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])
    bmp = nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.75; bmp.inputs["Distance"].default_value = 0.25
    links.new(n2.outputs["Fac"], bmp.inputs["Height"])
    links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m

def make_yinyang_roof_mat():
    m = bpy.data.materials.new("YinYangTile")
    if not getattr(m, "use_nodes", True): m.use_nodes = True
    nt = m.node_tree; nodes, links = nt.nodes, nt.links; nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled"); bsdf.inputs["Roughness"].default_value = 0.82
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    tcn = nodes.new("ShaderNodeTexCoord")
    wv = nodes.new("ShaderNodeTexWave"); wv.wave_type = 'BANDS'; wv.bands_direction = 'X'; wv.inputs["Scale"].default_value = 3.2
    ns = nodes.new("ShaderNodeTexNoise"); ns.inputs["Scale"].default_value = 2.5; ns.inputs["Detail"].default_value = 5.0
    links.new(tcn.outputs["Object"], wv.inputs["Vector"])
    links.new(tcn.outputs["Object"], ns.inputs["Vector"])
    rmp = nodes.new("ShaderNodeValToRGB")
    rmp.color_ramp.elements[0].color = (0.14, 0.14, 0.15, 1.0)
    rmp.color_ramp.elements[1].color = (0.34, 0.32, 0.31, 1.0)
    links.new(ns.outputs["Fac"], rmp.inputs["Fac"])
    links.new(rmp.outputs["Color"], bsdf.inputs["Base Color"])
    bmp = nodes.new("ShaderNodeBump"); bmp.inputs["Strength"].default_value = 0.65; bmp.inputs["Distance"].default_value = 0.06
    links.new(wv.outputs["Fac"], bmp.inputs["Height"])
    links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m

if IS_GU:
    m_terrain = make_terrain_mat()
    m_wall_a = mk("EarthOchre", (0.64, 0.48, 0.18), 0.88)
    m_wall_b = mk("EarthWarm", (0.56, 0.42, 0.22), 0.90)
    m_wall_c = mk("StoneWall", (0.48, 0.45, 0.40), 0.88)
    m_roof = make_yinyang_roof_mat()
    m_wood = mk("DarkBeam", (0.16, 0.11, 0.07), 0.78)
    m_road = mk("VillageLane", (0.64, 0.59, 0.51), 0.88)
    m_yard = mk("Courtyard", (0.54, 0.52, 0.48), 0.88)
    m_fol_a = mk("JungleDeep", (0.048, 0.135, 0.028), 0.82, sss=0.14)
    m_fol_b = mk("JungleMid", (0.088, 0.195, 0.036), 0.80, sss=0.16)
    m_fol_c = mk("CornGreen", (0.145, 0.265, 0.048), 0.82, sss=0.18)
else:
    # Uncurated raw look
    m_terrain = mk("TerrRaw", (0.14, 0.58, 0.04), 0.30)
    m_wall_a = mk("WallRaw", (0.85, 0.68, 0.08), 0.28)
    m_wall_b = m_wall_a; m_wall_c = m_wall_a
    m_roof = mk("RoofRaw", (0.36, 0.38, 0.42), 0.32)
    m_wood = mk("WoodRaw", (0.28, 0.18, 0.10), 0.35)
    m_road = mk("RoadRaw", (0.78, 0.76, 0.74), 0.30)
    m_yard = m_road
    m_fol_a = mk("FolRaw", (0.05, 0.52, 0.04), 0.28)
    m_fol_b = m_fol_a; m_fol_c = m_fol_a

col = scene.collection

# ------------------------------------------------------------------
# Heightfield function: Karst valley saddle + two dramatic mountain peaks
# ------------------------------------------------------------------
PEAKS = SPEC["terrain"]["peaks"]
def terrain_h(x, y):
    # Gentle valley slope rising back toward the saddle
    h = max(0.0, (y + 24.0) * 0.085) + 0.0022 * x * x
    # Subtle natural undulations
    h += math.sin(x * 0.11) * math.cos(y * 0.09) * 0.9
    if IS_GU:
        h += math.sin(x * 0.27 + y * 0.19) * 0.45
    # Two iconic karst peaks flanking the back saddle
    for px, py, ph in PEAKS:
        dist2 = ((x - px) / 24.0) ** 2 + ((y - py) / 22.0) ** 2
        ridge = math.exp(-dist2 * 1.35) * ph
        if IS_GU:
            ridge *= (1.0 + 0.14 * math.sin(x * 0.35 + y * 0.28))
        h += ridge
    # Flatten slightly right inside the village bowl
    bowl = math.exp(-((x) / 22.0) ** 2 - ((y - 0.0) / 18.0) ** 2)
    h = h * (1.0 - 0.52 * bowl) + 1.6 * bowl
    return h

# Build Terrain mesh
def build_terrain():
    bm = bmesh.new()
    segs = 72 if IS_GU else 32
    sz = SPEC["terrain"]["size"]
    verts = []
    for j in range(segs + 1):
        row = []
        y = -45.0 + (j / segs) * (sz - 20.0)
        for i in range(segs + 1):
            x = -sz * 0.5 + (i / segs) * sz
            row.append(bm.verts.new((x, y, terrain_h(x, y))))
        verts.append(row)
    for j in range(segs):
        for i in range(segs):
            bm.faces.new((verts[j][i], verts[j][i+1], verts[j+1][i+1], verts[j+1][i]))
    ms = bpy.data.meshes.new("Terrain"); bm.to_mesh(ms); bm.free()
    for p in ms.polygons: p.use_smooth = True
    ms.materials.append(m_terrain)
    col.objects.link(bpy.data.objects.new("Terrain", ms))

build_terrain()

# Organic winding village lane hugging the terrain contour
def build_road():
    pts = SPEC["road_pts"]
    # Subdivide smoothly
    smooth = []
    for k in range(len(pts) - 1):
        for s in range(6):
            t = s / 6.0
            x = pts[k][0] * (1 - t) + pts[k + 1][0] * t
            y = pts[k][1] * (1 - t) + pts[k + 1][1] * t
            smooth.append((x, y))
    smooth.append(tuple(pts[-1]))
    bm = bmesh.new()
    lv, rv = [], []
    hw = 1.45
    for i, (px, py) in enumerate(smooth):
        dx, dy = (smooth[1][0]-px, smooth[1][1]-py) if i == 0 else ((px-smooth[i-1][0], py-smooth[i-1][1]) if i == len(smooth)-1 else (smooth[i+1][0]-smooth[i-1][0], smooth[i+1][1]-smooth[i-1][1]))
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy/ln, dx/ln
        lx, ly = px + nx*hw, py + ny*hw
        rx, ry = px - nx*hw, py - ny*hw
        lv.append(bm.verts.new((lx, ly, terrain_h(lx, ly) + 0.14)))
        rv.append(bm.verts.new((rx, ry, terrain_h(rx, ry) + 0.14)))
    for i in range(len(smooth) - 1):
        bm.faces.new((lv[i], rv[i], rv[i+1], lv[i+1]))
    ms = bpy.data.meshes.new("VillageLane"); bm.to_mesh(ms); bm.free(); ms.materials.append(m_road)
    col.objects.link(bpy.data.objects.new("VillageLane", ms))

build_road()

# Instanced traditional Hmong rammed-earth house builders (2 variants: Big & Medium)
def make_house_mesh(name, wx, dy, wh, rise, m_wall):
    bm_w = bmesh.new()
    bmesh.ops.create_cube(bm_w, size=1.0, matrix=Matrix.Translation((0, 0, wh * 0.5)) @ Matrix.Diagonal((wx, dy, wh, 1)))
    mw = bpy.data.meshes.new(f"{name}_w"); bm_w.to_mesh(mw); bm_w.free(); mw.materials.append(m_wall)

    bm_r = bmesh.new()
    hx, hy = wx * 0.5 + 0.38, dy * 0.5 + 0.42
    vs = [bm_r.verts.new(p) for p in [(-hx,-hy,wh-0.1),(hx,-hy,wh-0.1),(hx,hy,wh-0.1),(-hx,hy,wh-0.1),(-hx,0,wh+rise),(hx,0,wh+rise)]]
    bm_r.faces.new((vs[0],vs[3],vs[4])); bm_r.faces.new((vs[1],vs[5],vs[2]))
    bm_r.faces.new((vs[0],vs[4],vs[5],vs[1])); bm_r.faces.new((vs[3],vs[2],vs[5],vs[4]))
    bm_r.faces.new((vs[0],vs[1],vs[2],vs[3]))
    mr = bpy.data.meshes.new(f"{name}_r"); bm_r.to_mesh(mr); bm_r.free(); mr.materials.append(m_roof)

    # Dark timber door inset on front face
    bm_d = bmesh.new()
    bmesh.ops.create_cube(bm_d, size=1.0, matrix=Matrix.Translation((0, -dy*0.5-0.04, 0.95)) @ Matrix.Diagonal((1.0, 0.10, 1.9, 1)))
    md = bpy.data.meshes.new(f"{name}_d"); bm_d.to_mesh(md); bm_d.free(); md.materials.append(m_wood)
    return mw, mr, md

house_variants = [
    make_house_mesh("H_Ochre", 5.8, 3.6, 2.8, 1.9, m_wall_a),
    make_house_mesh("H_Warm",  4.8, 3.2, 2.5, 1.7, m_wall_b),
    make_house_mesh("H_Stone", 4.2, 3.0, 2.3, 1.5, m_wall_c),
]
bm_y = bmesh.new()
bmesh.ops.create_cube(bm_y, size=1.0, matrix=Matrix.Translation((0, -2.5, 0.05)) @ Matrix.Diagonal((6.5, 3.2, 0.16, 1)))
m_yard_mesh = bpy.data.meshes.new("INST_Yard"); bm_y.to_mesh(m_yard_mesh); bm_y.free(); m_yard_mesh.materials.append(m_yard)

# Place 38+ organic clustered Hmong houses along the lane & valley bowl
placed = []
def far_enough(x, y, min_d=4.4):
    return all(math.hypot(x - px, y - py) >= min_d for px, py in placed)

# Hero foreground compound facing road (matching photo bottom center!)
hero_spots = [
    (4.8, -16.5, 0, math.radians(-18), 1.35),
    (-7.8, -15.5, 0, math.radians(22), 1.05),
    (-11.5, -10.5, 1, math.radians(15), 1.0),
    (11.0, -7.5, 1, math.radians(-28), 1.15),
    (-15.5, -14.0, 0, math.radians(10), 1.05),
]
for idx, (hx, hy, v_i, rz, sc) in enumerate(hero_spots):
    hz = terrain_h(hx, hy) - 0.15
    placed.append((hx, hy))
    for suf, ms in zip(("w", "r", "d"), house_variants[v_i]):
        o = bpy.data.objects.new(f"HeroH_{idx}_{suf}", ms)
        o.location = (hx, hy, hz); o.rotation_euler = (0, 0, rz); o.scale = (sc, sc, sc)
        col.objects.link(o)
    yo = bpy.data.objects.new(f"HeroY_{idx}", m_yard_mesh)
    yo.location = (hx, hy, hz); yo.rotation_euler = (0, 0, rz); yo.scale = (sc, sc, sc)
    col.objects.link(yo)

attempts = 0
target_n = SPEC["houses"]["count"]
while len(placed) < target_n and attempts < 800:
    attempts += 1
    hx = random.uniform(-24.0, 24.0)
    hy = random.uniform(-12.0, 20.0)
    # Leave narrow winding lane clear in the middle
    if abs(hx - (math.sin(hy * 0.1) * 1.6)) < 3.4 and hy < 14.0:
        continue
    if not far_enough(hx, hy, 4.9):
        continue
    placed.append((hx, hy))
    hz = terrain_h(hx, hy) - 0.25
    v_i = random.choices([0, 1, 2], weights=[0.45, 0.35, 0.20])[0]
    sc = random.uniform(0.84, 1.18)
    rz = random.uniform(-0.28, 0.28) + (0.0 if hx < 0 else math.radians(random.choice([0, 8, -10])))
    for suf, ms in zip(("w", "r", "d"), house_variants[v_i]):
        o = bpy.data.objects.new(f"VH_{len(placed)}_{suf}", ms)
        o.location = (hx, hy, hz); o.rotation_euler = (0, 0, rz); o.scale = (sc, sc, sc)
        col.objects.link(o)

# ------------------------------------------------------------------
# Instanced Lush Mountain Forest Canopy (NO flat bald hills in Gu mode!)
# ------------------------------------------------------------------
def make_canopy_cluster(name, mat_f):
    bm = bmesh.new()
    if IS_GU:
        # Irregular organic multi-lobe leaf cluster mesh (soft, natural silhouette!)
        for _ in range(5):
            ox, oy, oz = random.uniform(-0.9, 0.9), random.uniform(-0.9, 0.9), random.uniform(0.2, 1.0)
            rad = random.uniform(0.95, 1.55)
            mat_x = Matrix.Translation((ox, oy, oz)) @ Matrix.Diagonal((rad, rad, rad * 0.72, 1))
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0, matrix=mat_x)
    else:
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.4)
    ms = bpy.data.meshes.new(name); bm.to_mesh(ms); bm.free()
    for p in ms.polygons: p.use_smooth = True
    ms.materials.append(mat_f)
    return ms

fol_meshes = [
    make_canopy_cluster("CanopyA", m_fol_a),
    make_canopy_cluster("CanopyB", m_fol_b),
    make_canopy_cluster("CanopyC", m_fol_c),
]

n_fol = SPEC["forest"]["clusters"] if IS_GU else 26
placed_fol = 0
tries = 0
while placed_fol < n_fol and tries < 2500:
    tries += 1
    fx = random.uniform(-58.0, 58.0)
    fy = random.uniform(-28.0, 62.0)
    # Keep winding road & village center clear
    if abs(fx) < 22.0 and -12.0 < fy < 18.0:
        if random.random() < 0.72:
            continue
        if any(math.hypot(fx - px, fy - py) < 3.4 for px, py in placed):
            continue
    if abs(fx - math.sin(fy * 0.1) * 1.6) < 2.8 and fy < 16.0:
        continue
    fz = terrain_h(fx, fy)
    sc = random.uniform(1.0, 2.35) if fy > 18.0 else random.uniform(0.75, 1.65)
    fo = bpy.data.objects.new(f"F_{placed_fol}", random.choice(fol_meshes))
    fo.location = (fx, fy, fz + sc * 0.35)
    fo.rotation_euler = (0, 0, random.uniform(0, math.tau))
    fo.scale = (sc, sc, sc * random.uniform(0.78, 1.15))
    col.objects.link(fo)
    placed_fol += 1

# Camera matching the elevated drone angle in the photo!
cd = bpy.data.cameras.new("Cam"); cd.lens = 28
if IS_GU:
    cd.dof.use_dof = True; cd.dof.focus_distance = 54.0; cd.dof.aperture_fstop = 9.0
co = bpy.data.objects.new("Cam", cd); co.location = (-2.5, -42.0, 20.5)
co.rotation_euler = (Vector((0.0, 12.0, 3.5)) - co.location).to_track_quat('-Z', 'Y').to_euler()
col.objects.link(co); scene.camera = co

build_ms = (time.perf_counter() - t_build) * 1000.0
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
    "houses": len(placed),
    "foliage_clusters": placed_fol,
    "triangles": sum(len(p.vertices) - 2 for o in scene.objects if o.type == 'MESH' and not o.hide_render for p in o.data.polygons),
    "unique_meshes": len(bpy.data.meshes),
    "samples": scene.cycles.samples,
}
with open(os.path.join(OUT_DIR, "metrics.json"), "w", encoding="utf-8") as f:
    json.dump(metrics, f, indent=2)
print(f"VILLAGE_{MODE.upper()}:", json.dumps(metrics))
