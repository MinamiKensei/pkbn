"""Structured single-block JSON reporting (token-efficient, capped at 20 errors)."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass, field
from typing import Any

MAX_ERRORS = 20


@dataclass
class CheckResult:
    name: str
    status: str  # "pass" | "fail" | "warn" | "skip"
    value: Any = None
    count: int | None = None
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        d: dict[str, Any] = {"name": self.name, "status": self.status}
        if self.value is not None:
            d["value"] = self.value
        if self.count is not None:
            d["count"] = self.count
        if self.message is not None:
            d["message"] = self.message
        return d


@dataclass
class Report:
    command: str
    ok: bool = True
    checks: list[CheckResult] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    warnings: int = 0
    log: str | None = None
    hint: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
    _start: float = field(default_factory=time.monotonic, repr=False)

    def add_check(
        self,
        name: str,
        status: str,
        *,
        value: Any = None,
        count: int | None = None,
        message: str | None = None,
    ) -> None:
        self.checks.append(CheckResult(name, status, value=value, count=count, message=message))
        if status == "fail":
            self.ok = False

    def add_error(self, message: str, **fields: Any) -> None:
        self.ok = False
        entry: dict[str, Any] = {"message": message}
        entry.update(fields)
        self.errors.append(entry)

    def to_dict(self) -> dict[str, Any]:
        elapsed = round(time.monotonic() - self._start, 2)
        truncated = max(0, len(self.errors) - MAX_ERRORS)
        out: dict[str, Any] = {
            "ok": self.ok,
            "command": self.command,
            "seconds": elapsed,
        }
        if self.checks:
            out["checks"] = [c.to_dict() for c in self.checks]
        if self.errors:
            out["errors"] = self.errors[:MAX_ERRORS]
            if truncated:
                out["errors_truncated"] = truncated
        if self.warnings:
            out["warnings"] = self.warnings
        if self.log:
            out["log"] = self.log
        if self.hint:
            out["hint"] = self.hint
        out.update(self.extra)
        return out

    def emit(self) -> int:
        json.dump(self.to_dict(), sys.stdout, ensure_ascii=False, indent=2)
        sys.stdout.write("\n")
        return 0 if self.ok else 1
