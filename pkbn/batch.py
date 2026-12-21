"""Talos-inspired headless parallel batch runner for PKBN.
Runs multiple inspect, replay, or taste-check jobs concurrently without
hijacking the user's screen and returns one compact aggregated JSON report.
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .inspect import inspect_target
from .replay import run_replay_file
from .taste import audit_file


def _run_job(job: dict, base_dir: Path) -> dict:
    t0 = time.perf_counter()
    kind = job.get("kind")
    target = job.get("target", "")
    p = Path(target)
    if not p.is_absolute():
        p = (base_dir / p).resolve()
    name = job.get("name", f"{kind}:{p.name}")
    try:
        if kind == "inspect":
            res = inspect_target(p, max_tris=job.get("max_tris", 100_000), max_mb=job.get("max_mb", 25.0))
            ok = bool(res.get("ok_budget", True))
        elif kind == "replay":
            res = run_replay_file(p)
            ok = bool(res.get("ok", False))
        elif kind == "taste":
            res = audit_file(p, preset_name=job.get("preset", "minamikensei"))
            ok = res.get("score", 0) >= job.get("min_score", 70)
        else:
            return {"name": name, "kind": kind, "ok": False, "error": f"Unknown job kind '{kind}'"}
        return {
            "name": name,
            "kind": kind,
            "ok": ok,
            "ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "result": res,
        }
    except Exception as exc:
        return {
            "name": name,
            "kind": kind,
            "ok": False,
            "ms": round((time.perf_counter() - t0) * 1000.0, 1),
            "error": str(exc),
        }


def run_batch(manifest_path: str | Path, workers: int = 4) -> dict:
    mp = Path(manifest_path).resolve()
    data = json.loads(mp.read_text(encoding="utf-8"))
    jobs = data.get("jobs", [])
    if not isinstance(jobs, list) or not jobs:
        raise ValueError("Batch manifest must contain a non-empty 'jobs' list.")
    t0 = time.perf_counter()
    max_w = max(1, min(workers, len(jobs)))
    with ThreadPoolExecutor(max_workers=max_w) as ex:
        results = list(ex.map(lambda j: _run_job(j, mp.parent), jobs))
    passed = sum(1 for r in results if r["ok"])
    return {
        "ok": passed == len(results),
        "manifest": str(mp),
        "workers": max_w,
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "wall_ms": round((time.perf_counter() - t0) * 1000.0, 1),
        "results": results,
    }
