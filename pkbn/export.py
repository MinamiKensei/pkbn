"""Automatic .glb / .fbx exporter for Blender scenes (with Unity-safe baked colors)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

_DEFAULT_BLENDER_CANDIDATES = [
    r"E:\Program Files\Blender Foundation\Blender 5.3\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe",
    r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe",
]

_BLENDER_SCRIPT = r'''
import json, os, sys
import bpy

args = sys.argv[sys.argv.index("--") + 1:]
blend_in, out_dir, stem, fmt, unity_colors = args[0], args[1], args[2], args[3], args[4] == "1"

bpy.ops.wm.open_mainfile(filepath=blend_in)
os.makedirs(out_dir, exist_ok=True)

def _has_image_upstream(node, seen=None):
    seen = seen or set()
    if node in seen:
        return False
    seen.add(node)
    if node.type == "TEX_IMAGE" and node.image is not None:
        return True
    for inp in node.inputs:
        if inp.is_linked and _has_image_upstream(inp.links[0].from_node, seen):
            return True
    return False

def _sample_color(node):
    if node.type == "VALTORGB" and node.color_ramp.elements:
        els = node.color_ramp.elements
        return tuple(els[len(els) // 2].color)
    if node.type == "TEX_BRICK":
        return tuple(node.inputs["Color1"].default_value)
    if node.type == "MIX" and node.data_type == "RGBA":
        return tuple(node.inputs["B"].default_value)
    if node.type == "AMBIENT_OCCLUSION":
        return tuple(node.inputs["Color"].default_value)
    return None

fixed_mats = 0
if unity_colors:
    fallback = {
        "SunlitLawn":  (0.14, 0.24, 0.06, 1.0),
        "CedarShake":  (0.42, 0.39, 0.35, 1.0),
        "ShingleRoof": (0.28, 0.29, 0.31, 1.0),
        "RealBark":    (0.15, 0.11, 0.08, 1.0),
        "TreeBark":    (0.18, 0.13, 0.09, 1.0),
    }
    for m in bpy.data.materials:
        nt = getattr(m, "node_tree", None)
        if nt is None:
            continue
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            continue
        bc = bsdf.inputs.get("Base Color")
        if bc is None or not bc.is_linked:
            continue
        k = m.name.split(".")[0]
        if k in fallback:
            for lk in list(bc.links):
                nt.links.remove(lk)
            bc.default_value = fallback[k]
            fixed_mats += 1
        elif not _has_image_upstream(bc.links[0].from_node):
            col = _sample_color(bc.links[0].from_node)
            if col is not None:
                for lk in list(bc.links):
                    nt.links.remove(lk)
                bc.default_value = col
                fixed_mats += 1
        elif bc.links[0].from_node.type != "TEX_IMAGE":
            # Flatten Mix(TexImage, AO/Tint) -> direct TexImage so FBX/GLB exporters embed textures cleanly!
            def _find_tex(n, seen=None):
                seen = seen or set()
                if n in seen: return None
                seen.add(n)
                if n.type == "TEX_IMAGE" and n.image is not None:
                    return n
                for inp in n.inputs:
                    if inp.is_linked:
                        r = _find_tex(inp.links[0].from_node, seen)
                        if r is not None: return r
                return None
            tn = _find_tex(bc.links[0].from_node)
            if tn is not None:
                for lk in list(bc.links):
                    nt.links.remove(lk)
                nt.links.new(tn.outputs["Color"], bc)
                fixed_mats += 1

bpy.ops.object.select_all(action="DESELECT")
for o in bpy.context.scene.objects:
    if o.type == "MESH" and not o.hide_render:
        o.select_set(True)

exported = {}
if fmt in ("blend", "all"):
    blend_out = os.path.join(out_dir, f"{stem}.blend")
    if os.path.abspath(blend_out) != os.path.abspath(blend_in):
        bpy.ops.wm.save_as_mainfile(filepath=blend_out, copy=True)
    exported["blend"] = {"path": blend_out, "bytes": os.path.getsize(blend_out)}

if fmt in ("glb", "both", "all"):
    glb_path = os.path.join(out_dir, f"{stem}.glb")
    bpy.ops.export_scene.gltf(filepath=glb_path, export_format="GLB", use_selection=True)
    exported["glb"] = {"path": glb_path, "bytes": os.path.getsize(glb_path)}

if fmt in ("fbx", "both", "all"):
    fbx_path = os.path.join(out_dir, f"{stem}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        apply_unit_scale=True,
        use_space_transform=True,
        bake_space_transform=True,
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        path_mode="COPY",
        embed_textures=True,
    )
    exported["fbx"] = {"path": fbx_path, "bytes": os.path.getsize(fbx_path)}

print("PKBN_EXPORT_JSON:" + json.dumps({"exported": exported, "baked_materials": fixed_mats}))
'''


def find_blender(override: str | None = None) -> str | None:
    if override and Path(override).is_file():
        return str(Path(override))
    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin and Path(env_bin).is_file():
        return env_bin
    on_path = shutil.which("blender")
    if on_path:
        return on_path
    for cand in _DEFAULT_BLENDER_CANDIDATES:
        if Path(cand).is_file():
            return cand
    return None


def export_blend(
    blend_path: str | Path,
    out_dir: str | Path | None = None,
    fmt: str = "both",
    name: str | None = None,
    unity_colors: bool = True,
    blender_bin: str | None = None,
) -> dict:
    """Export a `.blend` scene to `.blend`, `.glb`, `.fbx`, `both` (glb+fbx), or `all`."""
    if fmt not in ("blend", "glb", "fbx", "both", "all"):
        raise ValueError(f"Unsupported export format '{fmt}'. Choose: blend, glb, fbx, both, all.")
    blend = Path(blend_path).resolve()
    if not blend.is_file():
        raise FileNotFoundError(f"Blend file not found: {blend}")
    exe = find_blender(blender_bin)
    if exe is None:
        raise FileNotFoundError("Blender executable not found on PATH or default install paths.")
    target_dir = Path(out_dir).resolve() if out_dir else blend.parent
    stem = name or blend.stem

    with tempfile.NamedTemporaryFile("w", suffix="_pkbn_export.py", delete=False, encoding="utf-8") as tf:
        tf.write(_BLENDER_SCRIPT)
        script_path = Path(tf.name)
    try:
        proc = subprocess.run(
            [
                exe,
                "--background",
                "--python",
                str(script_path),
                "--",
                str(blend),
                str(target_dir),
                stem,
                fmt,
                "1" if unity_colors else "0",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f"Blender exited {proc.returncode}")
        for line in proc.stdout.splitlines():
            if line.startswith("PKBN_EXPORT_JSON:"):
                return json.loads(line.split("PKBN_EXPORT_JSON:", 1)[1])
        raise RuntimeError("Blender export finished without PKBN_EXPORT_JSON marker.")
    finally:
        script_path.unlink(missing_ok=True)


def watch_and_export(
    blend_path: str | Path,
    out_dir: str | Path | None = None,
    fmt: str = "both",
    name: str | None = None,
    unity_colors: bool = True,
    blender_bin: str | None = None,
    interval: float = 1.0,
    max_events: int | None = None,
) -> list[dict]:
    """Poll a `.blend` file and auto-export whenever its mtime changes (Ctrl+S)."""
    import time

    blend = Path(blend_path).resolve()
    if not blend.is_file():
        raise FileNotFoundError(f"Blend file not found: {blend}")
    last_mtime = blend.stat().st_mtime
    events: list[dict] = []
    poll = max(0.25, interval)
    try:
        while True:
            time.sleep(poll)
            if not blend.is_file():
                continue
            cur = blend.stat().st_mtime
            if cur != last_mtime:
                last_mtime = cur
                # Brief pause so Blender finishes writing the file
                time.sleep(0.2)
                res = export_blend(
                    blend,
                    out_dir=out_dir,
                    fmt=fmt,
                    name=name,
                    unity_colors=unity_colors,
                    blender_bin=blender_bin,
                )
                events.append(res)
                if max_events is not None and len(events) >= max_events:
                    break
    except KeyboardInterrupt:
        pass
    return events

