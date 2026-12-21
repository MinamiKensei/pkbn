"""Compact project indexer so AI agents read one small map instead of scanning Assets/."""

from __future__ import annotations

from pathlib import Path
from typing import Any

SKIP_DIRS = {"Library", "Temp", "Logs", "obj", "Builds", "UserSettings", ".git", "__pycache__"}


def build_index(root: Path) -> dict[str, Any]:
    assets = root / "Assets"
    if not assets.is_dir():
        return {
            "has_assets": False,
            "scenes": [],
            "prefabs": [],
            "scripts": [],
            "scriptable_objects": [],
            "ai_specs": [],
        }

    scenes: list[str] = []
    prefabs: list[str] = []
    scripts: list[str] = []
    scriptable_objects: list[str] = []
    ai_specs: list[str] = []

    for p in sorted(assets.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        rel = "/".join(rel_parts)
        suf = p.suffix.lower()
        if suf == ".unity":
            scenes.append(rel)
        elif suf == ".prefab":
            prefabs.append(rel)
        elif suf == ".cs":
            scripts.append(rel)
        elif suf == ".asset":
            scriptable_objects.append(rel)
        elif suf == ".json" and "_AI" in p.parts:
            ai_specs.append(rel)

    return {
        "has_assets": True,
        "counts": {
            "scenes": len(scenes),
            "prefabs": len(prefabs),
            "scripts": len(scripts),
            "scriptable_objects": len(scriptable_objects),
            "ai_specs": len(ai_specs),
        },
        "scenes": scenes,
        "prefabs": prefabs,
        "scripts": scripts,
        "scriptable_objects": scriptable_objects,
        "ai_specs": ai_specs,
    }
