"""Validation for SpellDefinition, House, Greybox JSON specs, and Unity YAML script refs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .config import PkbnConfig

SCRIPT_GUID_RE = re.compile(r"m_Script:\s*\{[^}]*guid:\s*([0-9a-fA-F]{32})")
META_GUID_RE = re.compile(r"^guid:\s*([0-9a-fA-F]{32})\s*$", re.MULTILINE)


def validate_spell(cfg: PkbnConfig, data: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    required = ["id", "name", "element", "rarity", "kind", "mana", "cooldown", "damage"]
    for key in required:
        if key not in data:
            errors.append({"field": key, "message": f"Missing required field '{key}'"})

    rules = cfg.rules.get("SpellDefinition", {})
    for field, bounds in rules.items():
        if field in data and isinstance(bounds, list) and len(bounds) == 2:
            val = data[field]
            if not isinstance(val, (int, float)):
                errors.append({"field": field, "message": f"'{field}' must be a number"})
                continue
            lo, hi = float(bounds[0]), float(bounds[1])
            if val < lo or val > hi:
                errors.append(
                    {"field": field, "message": f"'{field}'={val} outside SpellRules range [{lo}, {hi}]"}
                )
    return errors


def validate_house(data: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    for key in ("id", "kit", "footprint", "floors", "roof"):
        if key not in data:
            errors.append({"field": key, "message": f"Missing required field '{key}'"})
    fp = data.get("footprint")
    if fp is not None and (not isinstance(fp, list) or len(fp) != 2 or any(not isinstance(x, (int, float)) or x <= 0 for x in fp)):
        errors.append({"field": "footprint", "message": "footprint must be [width, depth] > 0"})
    floors = data.get("floors")
    if floors is not None and (not isinstance(floors, int) or floors < 1 or floors > 10):
        errors.append({"field": "floors", "message": "floors must be an integer between 1 and 10"})
    return errors


def validate_greybox(data: dict[str, Any]) -> list[dict[str, str]]:
    errors: list[dict[str, str]] = []
    if "scene" not in data:
        errors.append({"field": "scene", "message": "Missing required field 'scene'"})
    ground = data.get("ground")
    if not isinstance(ground, dict) or "size" not in ground:
        errors.append({"field": "ground.size", "message": "ground must include 'size': [x, z]"})
    blocks = data.get("blocks", [])
    if not isinstance(blocks, list):
        errors.append({"field": "blocks", "message": "blocks must be a list"})
    else:
        for i, blk in enumerate(blocks):
            for k in ("id", "pos", "size"):
                if k not in blk:
                    errors.append({"field": f"blocks[{i}].{k}", "message": f"Missing '{k}' in block {i}"})
    return errors


def _collect_meta_guids(assets_dir: Path) -> set[str]:
    guids: set[str] = set()
    for meta in assets_dir.rglob("*.meta"):
        try:
            text = meta.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        m = META_GUID_RE.search(text)
        if m:
            guids.add(m.group(1).lower())
    return guids


def find_missing_scripts(root: Path, scene: str | None = None) -> list[dict[str, Any]]:
    """Lightweight static check for missing local m_Script GUIDs in .unity/.prefab YAML."""
    assets_dir = root / "Assets"
    if not assets_dir.is_dir():
        return []

    known = _collect_meta_guids(assets_dir)
    if not known:
        return []

    targets: list[Path]
    if scene:
        p = root / scene
        targets = [p] if p.is_file() else list(assets_dir.rglob(f"{scene}.unity"))
    else:
        targets = list(assets_dir.rglob("*.unity")) + list(assets_dir.rglob("*.prefab"))

    missing: list[dict[str, Any]] = []
    for path in targets:
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for idx, line in enumerate(text.splitlines(), 1):
            m = SCRIPT_GUID_RE.search(line)
            if m:
                guid = m.group(1).lower()
                # Note: built-in Unity / package scripts live outside Assets/
                # Flag only zeroed GUIDs as definitively broken when Packages/ isn't indexed.
                if guid == "0" * 32:
                    missing.append(
                        {"file": path.relative_to(root).as_posix(), "line": idx, "guid": guid}
                    )
    return missing
