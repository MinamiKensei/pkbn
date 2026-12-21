"""PKBN CC0 Asset Fetcher — downloads PolyHaven HDRIs & PBR textures with automatic CC0 manifest."""

from __future__ import annotations

import json
import urllib.request
from pathlib import Path
from typing import Any

USER_ASSETS_DIR = Path.home() / ".pkbn" / "assets"
API_BASE = "https://api.polyhaven.com"
UA = {"User-Agent": "pkbn-asset-fetcher/0.1"}


def _get_json(url: str) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _download(url: str, dest: Path) -> bool:
    if dest.is_file() and dest.stat().st_size > 1024:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as resp:
        dest.write_bytes(resp.read())
    return True


def fetch_polyhaven(
    asset_id: str,
    kind: str = "texture",  # "texture" | "hdri" | "model"
    resolution: str = "2k",
    cache_dir: Path | None = None,
) -> dict[str, Any]:
    root = cache_dir or USER_ASSETS_DIR
    files = _get_json(f"{API_BASE}/files/{asset_id}")
    downloaded: dict[str, str] = {}

    if kind == "hdri":
        url = files["hdri"][resolution]["hdr"]["url"]
        out = root / "hdri" / f"{asset_id}_{resolution}.hdr"
        _download(url, out)
        downloaded["hdr"] = str(out)
    elif kind == "model":
        res = resolution if resolution in files.get("gltf", {}) else "1k"
        gltf = files["gltf"][res]["gltf"]
        mdir = root / "models" / asset_id
        main_out = mdir / f"{asset_id}_{res}.gltf"
        _download(gltf["url"], main_out)
        downloaded["gltf"] = str(main_out)
        for rel, info in gltf.get("include", {}).items():
            sub_out = mdir / rel
            _download(info["url"], sub_out)
            downloaded[rel] = str(sub_out)
    else:
        for api_key, short in (("Diffuse", "diff"), ("Rough", "rough"), ("nor_gl", "nor_gl")):
            if api_key in files and resolution in files[api_key]:
                fmt = "jpg" if "jpg" in files[api_key][resolution] else "png"
                url = files[api_key][resolution][fmt]["url"]
                out = root / "textures" / asset_id / f"{asset_id}_{short}_{resolution}.{fmt}"
                _download(url, out)
                downloaded[short] = str(out)

    manifest_path = root / "manifest.json"
    manifest: dict[str, Any] = {"license": "CC0 (PolyHaven)", "hdris": {}, "textures": {}, "models": {}}
    if manifest_path.is_file():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    bucket = "hdris" if kind == "hdri" else "models" if kind == "model" else "textures"
    manifest.setdefault(bucket, {})[asset_id] = downloaded
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return {"asset_id": asset_id, "kind": kind, "resolution": resolution, "license": "CC0", "files": downloaded}


def list_cached(cache_dir: Path | None = None) -> dict[str, Any]:
    root = cache_dir or USER_ASSETS_DIR
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return {"license": "CC0 (PolyHaven)", "hdris": {}, "textures": {}, "models": {}}
    return json.loads(manifest_path.read_text(encoding="utf-8"))


_UNITY_ASSET_BUCKETS = {
    "prefabs": {".prefab"},
    "materials": {".mat"},
    "textures": {".png", ".tga", ".jpg", ".exr"},
    "shaders": {".shader", ".shadergraph", ".shadersubgraph", ".hlsl"},
    "vfx": {".vfx"},
    "models": {".fbx", ".glb", ".gltf", ".blend"},
}


def scan_unity_assets(project_root: str | Path, max_per_kind: int = 40) -> dict[str, Any]:
    """Scan a Unity project's Assets/ folder for real engine assets so AI agents
    combine real Prefabs/Textures/Shaders with C# code instead of faking everything in raw code.
    """
    root = Path(project_root).resolve()
    assets_dir = root / "Assets"
    if not assets_dir.is_dir():
        return {"ok": False, "error": f"Assets directory not found: {assets_dir}", "counts": {}, "samples": {}}

    buckets: dict[str, list[str]] = {k: [] for k in _UNITY_ASSET_BUCKETS}
    counts: dict[str, int] = {k: 0 for k in _UNITY_ASSET_BUCKETS}
    ext_to_bucket = {ext: name for name, exts in _UNITY_ASSET_BUCKETS.items() for ext in exts}

    for fp in sorted(assets_dir.rglob("*")):
        if not fp.is_file():
            continue
        b = ext_to_bucket.get(fp.suffix.lower())
        if not b:
            continue
        counts[b] += 1
        if len(buckets[b]) < max_per_kind:
            buckets[b].append(fp.relative_to(root).as_posix())

    return {
        "ok": True,
        "project_root": str(root),
        "counts": counts,
        "total": sum(counts.values()),
        "samples": buckets,
    }
