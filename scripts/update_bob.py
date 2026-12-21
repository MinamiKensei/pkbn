#!/usr/bin/env python3
"""Auto-update Bob (WSL ~/.local/bin/bob) from github.com/Bndrwe/bob with SHA256 verification."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import tempfile
import urllib.request
from datetime import datetime
from pathlib import Path

API_URL = "https://api.github.com/repos/Bndrwe/bob/releases/latest"
ASSET_NAME = "bob-linux-x86_64"
SUMS_NAME = "SHA256SUMS"
LOG_PATH = Path.home() / ".local" / "state" / "bob-updater.log"


def log(msg: str) -> None:
    line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
    print(line)
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def current_version() -> str:
    res = subprocess.run(["bob", "--version"], capture_output=True, text=True, check=False, shell=True)
    m = re.search(r"(\d+\.\d+\.\d+)", (res.stdout or "") + (res.stderr or ""))
    return m.group(1) if m else "0.0.0"


def fetch_latest() -> tuple[str, dict[str, str]]:
    req = urllib.request.Request(API_URL, headers={"User-Agent": "pkbn-bob-updater"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    tag = str(data["tag_name"]).lstrip("v")
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets", [])}
    return tag, assets


def win_to_wsl(p: Path) -> str:
    s = str(p.resolve())
    return "/mnt/" + s[0].lower() + s[2:].replace("\\", "/")


def main() -> int:
    try:
        cur = current_version()
        latest, assets = fetch_latest()
        if cur == latest:
            log(f"Up to date: bob {cur}")
            return 0
        if ASSET_NAME not in assets or SUMS_NAME not in assets:
            log(f"SKIP: release v{latest} missing {ASSET_NAME} or {SUMS_NAME}")
            return 1

        log(f"Updating bob {cur} -> {latest}...")
        with tempfile.TemporaryDirectory(prefix="bob_upd_") as td:
            bin_path = Path(td) / ASSET_NAME
            sums_path = Path(td) / SUMS_NAME
            urllib.request.urlretrieve(assets[ASSET_NAME], bin_path)
            urllib.request.urlretrieve(assets[SUMS_NAME], sums_path)

            expected = ""
            for line in sums_path.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) >= 2 and parts[1].lstrip("*") == ASSET_NAME:
                    expected = parts[0].strip().lower()
                    break
            if not expected:
                expected = sums_path.read_text(encoding="utf-8").split()[0].strip().lower()

            actual = hashlib.sha256(bin_path.read_bytes()).hexdigest().lower()
            if actual != expected:
                log(f"ERROR: SHA256 mismatch (expected {expected}, got {actual})")
                return 2

            wsl_bin = win_to_wsl(bin_path)
            shell_cmds = [
                f'cp "$HOME/.local/bin/bob" "$HOME/.local/bin/bob.{cur}.bak"',
                f'cp "{wsl_bin}" "$HOME/.local/bin/bob.new"',
                'chmod +x "$HOME/.local/bin/bob.new"',
                'mv "$HOME/.local/bin/bob.new" "$HOME/.local/bin/bob"',
            ]
            res = subprocess.run(
                ["wsl", "sh", "-c", " && ".join(shell_cmds)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                log(f"ERROR installing: {res.stderr.strip()}")
                return 3

        new_ver = current_version()
        log(f"SUCCESS: updated bob {cur} -> {new_ver} (backup: ~/.local/bin/bob.{cur}.bak, sha256 ok)")
        return 0
    except Exception as exc:
        log(f"ERROR: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
