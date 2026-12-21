"""PKBN Taste ("Gu") Engine — open-source per-user taste profiles & executable aesthetic linter.

Profile resolution priority (highest wins):
  1. <project>/gu/<name>.json          (project-local override)
  2. ~/.pkbn/gu/<name>.json            (user's personal global taste)
  3. <pkbn_repo>/gu/profiles/<n>.json  (built-in community presets)
"""

from __future__ import annotations

import colorsys
import json
import re
from pathlib import Path
from typing import Any

HEX_RE = re.compile(r"#([0-9a-fA-F]{6})\b")
COLOR_TUPLE_RE = re.compile(r"color\s*=\s*\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)")

BUILTIN_PROFILES_DIR = Path(__file__).resolve().parent.parent / "gu" / "profiles"
USER_PKBN_DIR = Path.home() / ".pkbn"
USER_PROFILES_DIR = USER_PKBN_DIR / "gu"
USER_CONFIG_PATH = USER_PKBN_DIR / "config.json"


def _profile_search_dirs(project_root: Path | None = None) -> list[tuple[str, Path]]:
    dirs: list[tuple[str, Path]] = []
    if project_root is not None:
        dirs.append(("project", project_root / "gu"))
    dirs.append(("user", USER_PROFILES_DIR))
    dirs.append(("builtin", BUILTIN_PROFILES_DIR))
    return dirs


def load_all_profiles(project_root: Path | None = None) -> dict[str, dict[str, Any]]:
    profiles: dict[str, dict[str, Any]] = {}
    # Load lowest priority first so higher priority overrides cleanly
    for scope, d in reversed(_profile_search_dirs(project_root)):
        if not d.is_dir():
            continue
        for p in sorted(d.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            name = str(data.get("name") or p.stem)
            data["name"] = name
            data["_scope"] = scope
            data["_path"] = str(p)
            profiles[name] = data
    return profiles


def list_presets(project_root: Path | None = None) -> dict[str, dict[str, Any]]:
    return load_all_profiles(project_root)


def get_profile(name: str, project_root: Path | None = None) -> dict[str, Any] | None:
    return load_all_profiles(project_root).get(name)


def get_active_profile_name(project_root: Path | None = None) -> str:
    if USER_CONFIG_PATH.is_file():
        try:
            cfg = json.loads(USER_CONFIG_PATH.read_text(encoding="utf-8"))
            if cfg.get("active_gu"):
                return str(cfg["active_gu"])
        except (OSError, json.JSONDecodeError):
            pass
    if project_root is not None:
        toml_p = project_root / "pkbn.toml"
        if toml_p.is_file():
            m = re.search(r'^\s*preset\s*=\s*"([^"]+)"', toml_p.read_text(encoding="utf-8"), re.M)
            if m:
                return m.group(1)
    return "minamikensei"


def set_active_profile(name: str, *, project_root: Path | None = None) -> Path:
    if get_profile(name, project_root) is None:
        raise KeyError(f"Unknown taste profile '{name}'")
    USER_PKBN_DIR.mkdir(parents=True, exist_ok=True)
    data: dict[str, Any] = {}
    if USER_CONFIG_PATH.is_file():
        try:
            data = json.loads(USER_CONFIG_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = {}
    data["active_gu"] = name
    USER_CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return USER_CONFIG_PATH


def init_profile(
    name: str,
    *,
    base: str = "minamikensei",
    project_root: Path | None = None,
    global_user: bool = True,
) -> Path:
    src = get_profile(base, project_root) or {
        "description": f"Custom taste profile '{name}'",
        "palette": {"dominant_60": "#363B40", "secondary_30": "#C28B56", "accent_10": "#E8C468"},
        "rules": {"max_saturation_non_emissive": 0.58, "forbid_pure_bw": True, "require_edge_softness": True},
    }
    clean = {k: v for k, v in src.items() if not k.startswith("_")}
    clean["name"] = name
    clean["author"] = "custom"
    clean["description"] = f"Custom profile '{name}' (forked from {base}). Edit palette, lighting & rules freely."
    out_dir = USER_PROFILES_DIR if global_user else ((project_root or Path.cwd()) / "gu")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{name}.json"
    out_path.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out_path


# Backwards-compat snapshot
PRESETS = load_all_profiles()


def _hex_to_rgb01(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def _rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    return "#{:02x}{:02x}{:02x}".format(
        max(0, min(255, int(round(rgb[0] * 255)))),
        max(0, min(255, int(round(rgb[1] * 255)))),
        max(0, min(255, int(round(rgb[2] * 255)))),
    )


def _extract_colors(text: str) -> list[tuple[str, tuple[float, float, float], bool]]:
    found: list[tuple[str, tuple[float, float, float], bool]] = []
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("#"):
            continue
        is_em = "emissive" in s or "emission" in s or "light(" in s
        for m in HEX_RE.finditer(s):
            found.append((f"#{m.group(1).lower()}", _hex_to_rgb01(m.group(1)), is_em))
        for m in COLOR_TUPLE_RE.finditer(s):
            rgb = (float(m.group(1)), float(m.group(2)), float(m.group(3)))
            found.append((_rgb_to_hex(rgb), rgb, is_em))
    return found


def audit_pipe_text(
    text: str,
    preset_name: str | None = None,
    project_root: Path | None = None,
) -> dict[str, Any]:
    profiles = load_all_profiles(project_root)
    chosen = preset_name or get_active_profile_name(project_root)
    preset = profiles.get(chosen) or profiles.get("minamikensei") or next(iter(profiles.values()))
    rules = preset.get("rules", {})
    max_sat = float(rules.get("max_saturation_non_emissive", 0.58))

    issues: list[dict[str, Any]] = []
    strengths: list[str] = []
    score = 100

    # 1. Pure black/white & saturation restraint
    colors = _extract_colors(text)
    pure_bw = []
    oversat = []
    for hx, rgb, is_em in colors:
        if is_em:
            continue
        _h, s, v = colorsys.rgb_to_hsv(*rgb)
        if v <= 0.04 or (v >= 0.96 and s <= 0.04):
            pure_bw.append(hx)
        if s > max_sat:
            oversat.append((hx, round(s, 2)))

    if pure_bw and rules.get("forbid_pure_bw", True):
        uniq = sorted(set(pure_bw))
        penalty = min(15, 5 * len(uniq))
        score -= penalty
        issues.append({
            "rule": "no_pure_bw",
            "severity": "warn",
            "penalty": penalty,
            "message": f"Pure black/white detected ({', '.join(uniq)}) — looks sterile/CG.",
            "fix": "Use warm ivory (#EBE6DD) instead of pure white, and rich charcoal (#1E2226) instead of #000000.",
        })
    else:
        strengths.append("Rich darks/lights (no sterile pure #000/#fff)")

    if oversat:
        uniq = sorted(set(f"{h}(S={s})" for h, s in oversat))
        penalty = min(15, 5 * len(uniq))
        score -= penalty
        issues.append({
            "rule": "restrained_saturation",
            "severity": "warn",
            "penalty": penalty,
            "message": f"High saturation non-emissive color(s): {', '.join(uniq)} (budget ≤ {max_sat}).",
            "fix": "Mute albedo slightly so lighting, glass, and focal accents carry the visual pop (60-30-10).",
        })
    elif colors:
        strengths.append(f"Harmonious saturation (all non-emissive ≤ {max_sat})")

    # 2. Edge softness (round= / bevel)
    if "bevel(" in text or "fillet(" in text or "round=" in text:
        strengths.append("Softened architectural edges (bevel/round catches specular highlights)")
    else:
        score -= 14
        issues.append({
            "rule": "edge_softness",
            "severity": "warn",
            "penalty": 14,
            "message": "Razor-sharp CG edges detected (no bevel/fillet/round=).",
            "fix": "Add `round=0.018` in render(...) or `bevel(vertical, 0.03, segs=2)` on hero corners.",
        })

    # 3. Weathering / roughness contrast (tactile realism)
    if "dirt=" in text or "wear=" in text or "rough_var=" in text:
        strengths.append("Realistic surface breakup (dirt/wear/rough_var)")
    else:
        score -= 10
        issues.append({
            "rule": "surface_weathering",
            "severity": "tip",
            "penalty": 10,
            "message": "Surfaces look factory-new (no `dirt=`, `wear=`, or `rough_var=` variation).",
            "fix": "Add subtle `dirt=0.12..0.20` in crevices and `rough_var=0.14` on concrete/stone/wood.",
        })
    if "shader=" in text or "plank=" in text:
        strengths.append("Procedural surface rhythm (plank/brick/noise shader)")
    else:
        score -= 10
        issues.append({
            "rule": "material_rhythm",
            "severity": "tip",
            "penalty": 10,
            "message": "Flat uniform materials with no procedural texture rhythm.",
            "fix": 'Add `shader="wood", plank=0.13` for timber or `shader="brick"`/`"noise"` for masonry.',
        })

    # 4. Warm-key vs Cool-fill lighting contrast (subtraction lighting)
    has_light = "light(" in text
    has_warm = bool(re.search(r"#ff[d-f][0-9a-f]{3}|#f[2-9a-f][9a-f][0-9a-f]{3}", text, re.I))
    has_cool = bool(re.search(r"#[b-d][0-9a-f][d-f][0-9a-f]{3}|#6b86a3|#8db2d6", text, re.I))
    if has_light and has_warm and has_cool:
        strengths.append("Warm-key vs cool-fill lighting contrast (80.lv / FRAMED)")
    elif has_light:
        score -= 8
        issues.append({
            "rule": "warm_cool_lighting",
            "severity": "tip",
            "penalty": 8,
            "message": "Lighting lacks warm-key vs cool-fill color temperature contrast.",
            "fix": 'Pair warm sun (`color="#fff2d9"`) with cool sky fill (`color="#cfe3ff"`).',
        })

    # 5. Anti-cone / anti-blob foliage (Jeremy Kool / realistic trail rule)
    if re.search(r"(plant|grass|tree|bush|shrub|hedge).{0,240}\bcone\(", text, re.I | re.S):
        score -= 12
        issues.append({
            "rule": "anti_cone_foliage",
            "severity": "warn",
            "penalty": 12,
            "message": "Primitive cone/ball foliage detected — classic 'procedural AI' tell.",
            "fix": "Build multi-blade fanning grass tufts (`box`/`extrude2d` blades tilted ±12–35°) with olive + dry straw variation & pebbles.",
        })

    # 6. Carved architectural depth & transparent glass
    if re.search(r"(house|shop|wall|window|facade|tower|penthouse)", text, re.I):
        if "cut(" in text:
            strengths.append("True carved openings (`cut(...)` depth instead of flat stickers)")
        else:
            score -= 10
            issues.append({
                "rule": "recessed_openings",
                "severity": "warn",
                "penalty": 10,
                "message": "Building lacks real recessed window/door cutouts (`cut(...)`).",
                "fix": "Carve real wall openings so frames and glass sit inside shadow-casting depth.",
            })
        if "transmission=" in text:
            strengths.append("Physically transparent glass (`transmission=` + IOR)")
        elif "glass" in text.lower():
            score -= 6
            issues.append({
                "rule": "transparent_glass",
                "severity": "tip",
                "penalty": 6,
                "message": "Glass part looks opaque (no `transmission=`).",
                "fix": "Use `transmission=0.78..0.85, ior=1.50, roughness=0.02` with hollowed interior behind it.",
            })

    # 7. Grounding
    if "z0=0" in text or "at=(" in text:
        strengths.append("Explicit metric grounding (1:1)")

    score = max(0, min(100, score))
    grade = "A+" if score >= 92 else "A" if score >= 85 else "B" if score >= 75 else "C" if score >= 60 else "D"
    return {
        "preset": preset["name"],
        "scope": preset.get("_scope", "builtin"),
        "score": score,
        "grade": grade,
        "strengths": strengths,
        "issues": issues,
        "color_samples": len(colors),
    }


def audit_json_spec(
    data: dict[str, Any],
    preset_name: str | None = None,
    project_root: Path | None = None,
) -> dict[str, Any]:
    chosen = preset_name or get_active_profile_name(project_root)
    issues: list[dict[str, Any]] = []
    strengths: list[str] = []
    score = 100

    blocks = data.get("blocks", [])
    if isinstance(blocks, list) and len(blocks) >= 3:
        rots = [b.get("rot", 0) for b in blocks]
        if all(r == 0 for r in rots):
            score -= 12
            issues.append({
                "rule": "jitter_rotation",
                "severity": "tip",
                "penalty": 12,
                "message": "All blocks have rot=0° (grid-rigid layout feels machine-made).",
                "fix": "Add ±3° to ±8° organic yaw jitter on village houses/props per map-rules.md.",
            })
        else:
            strengths.append("Organic rotation jitter applied")

        sizes = [tuple(b.get("size", [])) for b in blocks if b.get("size")]
        if len(set(sizes)) == 1:
            score -= 10
            issues.append({
                "rule": "scale_variety",
                "severity": "warn",
                "penalty": 10,
                "message": "Identical block dimensions across all buildings.",
                "fix": "Vary building footprints and heights by ±10–15% for visual hierarchy.",
            })
        else:
            strengths.append("Varied silhouette hierarchy (Big-Medium-Small)")

    score = max(0, min(100, score))
    grade = "A+" if score >= 92 else "A" if score >= 85 else "B" if score >= 75 else "C" if score >= 60 else "D"
    return {"preset": chosen, "score": score, "grade": grade, "strengths": strengths, "issues": issues}


def audit_file(
    path: Path,
    preset_name: str | None = None,
    project_root: Path | None = None,
) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    raw = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".json":
        return audit_json_spec(json.loads(raw), preset_name=preset_name, project_root=project_root)
    return audit_pipe_text(raw, preset_name=preset_name, project_root=project_root)
