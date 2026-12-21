"""Protected vs writable path boundaries and git pre-commit guard."""

from __future__ import annotations

import stat
import subprocess
from pathlib import Path
from typing import Any

from .config import PkbnConfig

PRE_COMMIT_HOOK = """#!/bin/sh
# PKBN protected-path guard (installed by `pkbn guard install-hook`)
python -m pkbn guard check --staged
status=$?
if [ $status -ne 0 ]; then
  echo "[pkbn guard] Commit blocked: protected path(s) modified."
  echo "[pkbn guard] Propose changes in Docs/AI_DeXuat.md instead."
  exit 1
fi
exit 0
"""


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def git_status(root: Path) -> dict[str, Any]:
    res = _git(root, "rev-parse", "--abbrev-ref", "HEAD")
    if res.returncode != 0:
        return {"is_repo": False, "branch": None, "dirty": False, "changed_files": []}
    branch = res.stdout.strip()
    st = _git(root, "status", "--porcelain")
    changed = [line[3:].strip().strip('"') for line in st.stdout.splitlines() if len(line) > 3]
    return {
        "is_repo": True,
        "branch": branch,
        "is_ai_branch": branch.startswith("ai/"),
        "dirty": bool(changed),
        "changed_files": changed,
    }


def staged_files(root: Path) -> list[str]:
    res = _git(root, "diff", "--cached", "--name-only")
    if res.returncode != 0:
        return []
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def check_paths(cfg: PkbnConfig, files: list[str]) -> dict[str, Any]:
    violations = [f for f in files if cfg.is_protected(f)]
    outside_writable = [f for f in files if not cfg.is_protected(f) and not cfg.is_writable(f)]
    return {
        "ok": len(violations) == 0,
        "checked": len(files),
        "protected_violations": violations,
        "outside_writable": outside_writable,
    }


def install_pre_commit_hook(root: Path) -> Path:
    hook_dir = root / ".git" / "hooks"
    if not hook_dir.exists():
        raise FileNotFoundError(f"Not a git repository (missing {hook_dir}). Run `git init` first.")
    hook_path = hook_dir / "pre-commit"
    hook_path.write_text(PRE_COMMIT_HOOK, encoding="utf-8", newline="\n")
    try:
        mode = hook_path.stat().st_mode
        hook_path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    return hook_path
