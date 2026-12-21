"""Unity Hub / Editor discovery, batchmode runner, compiler log & NUnit XML parsers."""

from __future__ import annotations

import os
import platform
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .config import PkbnConfig

# Matches Unity / CSC error and warning lines, e.g.:
# Assets/Scripts/Fireball.cs(12,9): error CS0103: The name 'damge' does not exist
CS_DIAG_RE = re.compile(
    r"^(?P<file>[^\r\n]+?)\((?P<line>\d+),(?P<col>\d+)\):\s*(?P<kind>error|warning)\s+(?P<code>[A-Z]+\d+):\s*(?P<msg>.+)$"
)


def is_editor_open(project_root: Path) -> bool:
    return (project_root / "Temp" / "UnityLockfile").exists()


def read_project_unity_version(project_root: Path) -> str | None:
    pv = project_root / "ProjectSettings" / "ProjectVersion.txt"
    if not pv.is_file():
        return None
    for line in pv.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("m_EditorVersion:"):
            return line.split(":", 1)[1].strip()
    return None


def _candidate_hub_dirs() -> list[Path]:
    sysname = platform.system()
    dirs: list[Path] = []
    if sysname == "Windows":
        for env in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            base = os.environ.get(env)
            if base:
                dirs.append(Path(base) / "Unity" / "Hub" / "Editor")
        for drive in ("C:", "D:", "E:"):
            dirs.append(Path(drive + "\\") / "Unity" / "Hub" / "Editor")
            dirs.append(Path(drive + "\\") / "Program Files" / "Unity" / "Hub" / "Editor")
    elif sysname == "Darwin":
        dirs.append(Path("/Applications/Unity/Hub/Editor"))
    else:
        dirs.append(Path.home() / "Unity" / "Hub" / "Editor")
        dirs.append(Path("/opt/Unity/Hub/Editor"))
    return dirs


def find_unity_editor(cfg: PkbnConfig) -> Path | None:
    if cfg.editor_path:
        p = Path(cfg.editor_path)
        if p.is_file():
            return p

    env_path = os.environ.get("UNITY_EDITOR_PATH")
    if env_path and Path(env_path).is_file():
        return Path(env_path)

    wanted = read_project_unity_version(cfg.project_root) or cfg.unity_version
    sysname = platform.system()
    rel_exe = (
        Path("Editor") / "Unity.exe"
        if sysname == "Windows"
        else Path("Unity.app/Contents/MacOS/Unity")
        if sysname == "Darwin"
        else Path("Editor") / "Unity"
    )

    found: list[tuple[str, Path]] = []
    for hub in _candidate_hub_dirs():
        if not hub.is_dir():
            continue
        for entry in hub.iterdir():
            exe = entry / rel_exe
            if exe.is_file():
                found.append((entry.name, exe))

    if not found:
        return None
    for ver, exe in found:
        if ver == wanted:
            return exe
    for ver, exe in found:
        if ver.startswith(wanted):
            return exe
    found.sort(key=lambda x: x[0], reverse=True)
    return found[0][1]


def resolve_scene(project_root: Path, scene: str) -> str:
    """Turn a scene name or project-relative path into one `Assets/.../X.unity` path."""
    wanted = scene.replace("\\", "/")
    if not wanted.lower().endswith(".unity"):
        wanted += ".unity"
    scenes = sorted(p.relative_to(project_root).as_posix() for p in (project_root / "Assets").rglob("*.unity"))
    exact = [s for s in scenes if s.lower() == wanted.lower()]
    matches = exact or [s for s in scenes if s.lower().endswith("/" + wanted.lower())]
    if not matches:
        raise FileNotFoundError(f"Scene not found under Assets/: '{scene}'")
    if len(matches) > 1:
        raise FileNotFoundError(f"Scene '{scene}' is ambiguous, pass its path: {', '.join(matches)}")
    return matches[0]


def parse_compiler_log(log_text: str) -> tuple[list[dict[str, Any]], int]:
    errors: list[dict[str, Any]] = []
    warnings = 0
    seen: set[tuple[str, int, str]] = set()
    for line in log_text.splitlines():
        m = CS_DIAG_RE.match(line.strip())
        if not m:
            continue
        kind = m.group("kind")
        if kind == "warning":
            warnings += 1
            continue
        key = (m.group("file"), int(m.group("line")), m.group("code"))
        if key in seen:
            continue
        seen.add(key)
        errors.append(
            {
                "file": m.group("file").replace("\\", "/"),
                "line": int(m.group("line")),
                "col": int(m.group("col")),
                "code": m.group("code"),
                "message": m.group("msg").strip(),
            }
        )
    return errors, warnings


def parse_nunit_xml(xml_path: Path) -> dict[str, Any]:
    if not xml_path.is_file():
        return {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "failures": []}
    tree = ET.parse(xml_path)
    root = tree.getroot()
    total = int(root.attrib.get("total", 0))
    passed = int(root.attrib.get("passed", 0))
    failed = int(root.attrib.get("failed", 0))
    skipped = int(root.attrib.get("skipped", 0))
    failures: list[dict[str, str]] = []
    for tc in root.iter("test-case"):
        if tc.attrib.get("result") in ("Failed", "Error"):
            msg_el = tc.find(".//failure/message")
            failures.append(
                {
                    "test": tc.attrib.get("fullname") or tc.attrib.get("name", "unknown"),
                    "message": (msg_el.text or "").strip() if msg_el is not None else "Test failed",
                }
            )
    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "skipped": skipped,
        "failures": failures,
    }


def run_batchmode(
    cfg: PkbnConfig,
    args: list[str],
    *,
    log_name: str,
    nographics: bool = True,
    add_quit: bool = True,
) -> tuple[int, Path]:
    editor = find_unity_editor(cfg)
    if editor is None:
        raise FileNotFoundError(
            f"Unity Editor not found for version '{cfg.unity_version}'. "
            "Set unity.editor_path in pkbn.toml or UNITY_EDITOR_PATH env var."
        )
    if is_editor_open(cfg.project_root):
        raise RuntimeError(
            "Unity Editor currently holds Temp/UnityLockfile on this project. "
            "Use live bridge / MCP for Unity, or run batchmode on a separate git worktree."
        )

    log_dir = cfg.project_root / "Logs" / "ai"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / log_name

    cmd = [str(editor), "-batchmode"]
    if nographics:
        cmd.append("-nographics")
    if add_quit:
        cmd.append("-quit")
    cmd.extend(["-projectPath", str(cfg.project_root), "-logFile", str(log_path), *args])

    proc = subprocess.run(
        cmd,
        timeout=cfg.timeout_sec,
        capture_output=True,
        text=True,
        check=False,
    )
    return proc.returncode, log_path
