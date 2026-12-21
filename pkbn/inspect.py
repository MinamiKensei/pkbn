"""Argus-inspired deep inspector for PKBN (pure Python, zero extra deps).
Inspects GLB binary headers/JSON chunks, JSON specs, or generic 3D asset files
and checks triangle/mesh/size budgets into one compact report.
"""
from __future__ import annotations

import json
import struct
from collections import Counter
from pathlib import Path


def inspect_glb(path: Path) -> dict:
    """Parse glTF 2.0 binary (.glb) JSON chunk without launching Blender or Unity."""
    raw = path.read_bytes()
    if len(raw) < 20:
        raise ValueError(f"Invalid GLB (too small): {path}")
    magic, version, total_len = struct.unpack_from("<III", raw, 0)
    if magic != 0x46546C67:  # b"glTF"
        raise ValueError(f"Invalid GLB magic header: {path}")
    chunk_len, chunk_type = struct.unpack_from("<II", raw, 12)
    if chunk_type != 0x4E4F534A:  # b"JSON"
        raise ValueError(f"Missing JSON chunk in GLB: {path}")
    gltf = json.loads(raw[20 : 20 + chunk_len].decode("utf-8"))

    accessors = gltf.get("accessors", [])
    # A mesh is drawn once per node that references it; unreferenced meshes are never drawn.
    uses = Counter(node["mesh"] for node in gltf.get("nodes", []) if "mesh" in node)
    tris = 0
    for mesh_id, mesh in enumerate(gltf.get("meshes", [])):
        for prim in mesh.get("primitives", []):
            idx_id = prim.get("indices")
            if idx_id is not None and idx_id < len(accessors):
                tris += uses[mesh_id] * (accessors[idx_id].get("count", 0) // 3)
            else:
                pos_id = prim.get("attributes", {}).get("POSITION")
                if pos_id is not None and pos_id < len(accessors):
                    tris += uses[mesh_id] * (accessors[pos_id].get("count", 0) // 3)

    return {
        "kind": "glb",
        "gltf_version": version,
        "bytes": total_len,
        "mb": round(total_len / (1024 * 1024), 2),
        "nodes": len(gltf.get("nodes", [])),
        "meshes": len(gltf.get("meshes", [])),
        "materials": len(gltf.get("materials", [])),
        "textures": len(gltf.get("textures", [])),
        "animations": len(gltf.get("animations", [])),
        "triangles": tris,
    }


def inspect_target(path: str | Path, max_tris: int = 100_000, max_mb: float = 25.0) -> dict:
    """Inspect a `.glb`, `.json`, or binary asset file and flag budget overruns."""
    p = Path(path).resolve()
    if not p.is_file():
        raise FileNotFoundError(f"Target file not found: {p}")

    ext = p.suffix.lower()
    hints: list[str] = []
    if ext == ".glb":
        info = inspect_glb(p)
        if info["triangles"] > max_tris:
            hints.append(f"Triangles ({info['triangles']:,}) exceed budget ({max_tris:,}); add LOD or decimate.")
        if info["mb"] > max_mb:
            hints.append(f"File size ({info['mb']} MB) exceeds budget ({max_mb} MB); downscale textures.")
        if info["meshes"] > 80:
            hints.append(f"High mesh count ({info['meshes']}); consider instancing or merging static parts.")
    elif ext == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        info = {
            "kind": "json_spec",
            "bytes": p.stat().st_size,
            "est_tokens_chars4": round(p.stat().st_size / 4.0),
            "keys": sorted(data.keys()) if isinstance(data, dict) else [],
        }
    else:
        sz = p.stat().st_size
        info = {"kind": ext.lstrip(".") or "file", "bytes": sz, "mb": round(sz / (1024 * 1024), 2)}
        if info["mb"] > max_mb:
            hints.append(f"Asset size ({info['mb']} MB) exceeds budget ({max_mb} MB).")

    return {
        "path": str(p),
        "ok_budget": len(hints) == 0,
        "info": info,
        "hints": hints,
    }
