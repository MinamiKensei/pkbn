"""Configuration loader for pkbn.toml (uses stdlib tomllib on Python 3.11+)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # pragma: no cover
    import tomli as tomllib  # type: ignore[no-redef]

DEFAULT_CONFIG_NAME = "pkbn.toml"

DEFAULT_WRITABLE = ["Assets/_AI", "Assets/_Greybox", "Builds"]
DEFAULT_PROTECTED = [
    "Assets/Game/Gameplay",
    "Assets/Game/Monsters",
    "Assets/Game/Characters",
    "Assets/Game/Rules/SpellRules.asset",
]

DEFAULT_TOML_TEMPLATE = """[unity]
version = "{unity_version}"
# editor_path = "C:/Program Files/Unity/Hub/Editor/6000.7.0f1/Editor/Unity.exe"
timeout_sec = 600

[paths]
writable = ["Assets/_AI", "Assets/_Greybox", "Builds"]
protected = [
    "Assets/Game/Gameplay",
    "Assets/Game/Monsters",
    "Assets/Game/Characters",
    "Assets/Game/Rules/SpellRules.asset",
]
trash = "Assets/_AI/_Trash"

[budgets]
character_tris = 6000
boss_tris = 10000
monster_tris = 3000
prop_tris = 1500

[kits]
enabled = ["asset", "greybox", "building", "model", "netcode"]

[bridge]
live_port = 17890
live_enabled = true

[bob]
command = "bob"
version = "1.0.2"
max_size_m = [20, 20, 20]

[bob.materials]
stone = "Assets/_PMC/Art/Materials/M_Cel_Stone.mat"
wood = "Assets/_PMC/Art/Materials/M_Cel_Wood.mat"
metal = "Assets/_PMC/Art/Materials/M_Cel_Metal.mat"

[rules.SpellDefinition]
damage = [1, 90]
cooldown = [0.2, 60]
mana = [1, 200]

[taste]
preset = "pmc-anime-kingdom" # "pmc-anime-kingdom" | "modern-nordic-timber" | "dark-fantasy-fog"

[update]
mode = "patch" # "off" | "notify" | "patch" | "all"
check = "daily"
"""


def _norm_rel(path: str) -> str:
    return path.replace("\\", "/").strip().strip("/")


def _matches_prefix(rel_path: str, prefix: str) -> bool:
    rp = _norm_rel(rel_path).lower()
    pf = _norm_rel(prefix).lower()
    return rp == pf or rp.startswith(pf + "/")


@dataclass
class PkbnConfig:
    project_root: Path
    unity_version: str = "6000.7"
    editor_path: str | None = None
    timeout_sec: int = 600
    writable: list[str] = field(default_factory=lambda: list(DEFAULT_WRITABLE))
    protected: list[str] = field(default_factory=lambda: list(DEFAULT_PROTECTED))
    trash: str = "Assets/_AI/_Trash"
    budgets: dict[str, int] = field(
        default_factory=lambda: {"character_tris": 6000, "boss_tris": 10000, "monster_tris": 3000, "prop_tris": 1500}
    )
    kits: list[str] = field(default_factory=lambda: ["asset", "greybox", "building", "model", "netcode"])
    bridge_port: int = 17890
    bridge_enabled: bool = True
    bob_command: str = "bob"
    bob_max_size_m: list[float] = field(default_factory=lambda: [20.0, 20.0, 20.0])
    bob_materials: dict[str, str] = field(default_factory=dict)
    rules: dict[str, dict[str, list[float]]] = field(default_factory=dict)
    taste_preset: str = "pmc-anime-kingdom"
    update_mode: str = "patch"
    update_check: str = "daily"
    raw: dict[str, Any] = field(default_factory=dict)

    def rel_path(self, target: str | Path) -> str:
        p = Path(target)
        if p.is_absolute():
            try:
                p = p.resolve().relative_to(self.project_root.resolve())
            except ValueError:
                return _norm_rel(str(p))
        return _norm_rel(str(p))

    def is_protected(self, target: str | Path) -> bool:
        rel = self.rel_path(target)
        return any(_matches_prefix(rel, p) for p in self.protected)

    def is_writable(self, target: str | Path) -> bool:
        rel = self.rel_path(target)
        if self.is_protected(rel):
            return False
        return any(_matches_prefix(rel, w) for w in self.writable)

    def assert_writable(self, target: str | Path) -> None:
        rel = self.rel_path(target)
        if self.is_protected(rel):
            raise PermissionError(f"Protected path denied: '{rel}'. Propose changes in Docs/AI_DeXuat.md instead.")
        if not self.is_writable(rel):
            raise PermissionError(
                f"Path outside writable boundaries: '{rel}'. Allowed: {', '.join(self.writable)}"
            )


def find_project_root(start: str | Path | None = None) -> Path:
    cur = Path(start or os.getcwd()).resolve()
    for d in [cur, *cur.parents]:
        if (d / DEFAULT_CONFIG_NAME).is_file() or (d / "ProjectSettings" / "ProjectVersion.txt").is_file():
            return d
    return cur


def load_config(project_root: str | Path | None = None) -> PkbnConfig:
    root = find_project_root(project_root)
    cfg_path = root / DEFAULT_CONFIG_NAME
    if not cfg_path.is_file():
        return PkbnConfig(project_root=root)

    with cfg_path.open("rb") as f:
        raw = tomllib.load(f)

    unity = raw.get("unity", {})
    paths = raw.get("paths", {})
    kits = raw.get("kits", {})
    bridge = raw.get("bridge", {})
    bob = raw.get("bob", {})
    taste = raw.get("taste", {})
    update = raw.get("update", {})

    return PkbnConfig(
        project_root=root,
        unity_version=str(unity.get("version", "6000.7")),
        editor_path=unity.get("editor_path"),
        timeout_sec=int(unity.get("timeout_sec", 600)),
        writable=list(paths.get("writable", DEFAULT_WRITABLE)),
        protected=list(paths.get("protected", DEFAULT_PROTECTED)),
        trash=str(paths.get("trash", "Assets/_AI/_Trash")),
        budgets={k: int(v) for k, v in raw.get("budgets", {}).items()},
        kits=list(kits.get("enabled", ["asset", "greybox", "building", "model", "netcode"])),
        bridge_port=int(bridge.get("live_port", 17890)),
        bridge_enabled=bool(bridge.get("live_enabled", True)),
        bob_command=str(bob.get("command", "bob")),
        bob_max_size_m=[float(x) for x in bob.get("max_size_m", [20, 20, 20])],
        bob_materials={str(k): str(v) for k, v in bob.get("materials", {}).items()},
        rules=raw.get("rules", {}),
        taste_preset=str(taste.get("preset", "pmc-anime-kingdom")),
        update_mode=str(update.get("mode", "patch")),
        update_check=str(update.get("check", "daily")),
        raw=raw,
    )


def init_config(project_root: Path, unity_version: str = "6000.7", overwrite: bool = False) -> Path:
    cfg_path = project_root / DEFAULT_CONFIG_NAME
    if cfg_path.exists() and not overwrite:
        raise FileExistsError(f"{cfg_path} already exists (use --force to overwrite).")
    project_root.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(DEFAULT_TOML_TEMPLATE.format(unity_version=unity_version), encoding="utf-8")
    return cfg_path
