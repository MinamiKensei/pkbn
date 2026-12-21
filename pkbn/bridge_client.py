"""Loopback HTTP client for talking to com.pkbn.bridge when Unity Editor is open."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .config import PkbnConfig


def send_live_command(
    cfg: PkbnConfig,
    command: str,
    payload: dict[str, Any] | None = None,
    *,
    timeout_sec: float = 15.0,
) -> dict[str, Any] | None:
    """Send a command to local PKBN.Bridge HTTP listener. Returns None if unavailable."""
    if not cfg.bridge_enabled:
        return None
    url = f"http://127.0.0.1:{cfg.bridge_port}/pkbn"
    body = json.dumps({"command": command, "payload": json.dumps(payload or {})}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None
