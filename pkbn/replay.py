"""Talos-inspired deterministic replay spec validator & runner for PKBN.
Allows AI agents to reproduce gameplay/state bugs with a fixed seed + action script
and assert exact outcomes before and after a fix.
"""
from __future__ import annotations

import json
import random
from pathlib import Path


def validate_replay(spec: dict) -> list[dict]:
    errs: list[dict] = []
    if not isinstance(spec.get("name"), str) or not spec["name"].strip():
        errs.append({"field": "name", "message": "Replay spec requires a non-empty 'name'."})
    if not isinstance(spec.get("seed"), int):
        errs.append({"field": "seed", "message": "Replay spec requires an integer 'seed'."})
    if not isinstance(spec.get("initial"), dict):
        errs.append({"field": "initial", "message": "Replay spec requires an 'initial' dict state."})
    if not isinstance(spec.get("actions"), list):
        errs.append({"field": "actions", "message": "Replay spec requires an 'actions' list."})
    if not isinstance(spec.get("asserts"), list):
        errs.append({"field": "asserts", "message": "Replay spec requires an 'asserts' list."})
    return errs


def run_replay(spec: dict) -> dict:
    errs = validate_replay(spec)
    if errs:
        return {"ok": False, "validation_errors": errs}

    rng = random.Random(spec["seed"])
    state = dict(spec["initial"])
    trace: list[dict] = []

    for idx, act in enumerate(spec["actions"]):
        op = act.get("op")
        key = act.get("key")
        val = act.get("value", 0)
        if op == "set":
            state[key] = val
        elif op == "add":
            state[key] = state.get(key, 0) + val
        elif op == "sub":
            state[key] = state.get(key, 0) - val
        elif op == "rand_add":
            lo, hi = act.get("range", [0, 0])
            state[key] = state.get(key, 0) + rng.uniform(lo, hi)
        elif op == "clamp":
            lo = act.get("min", state.get(key, 0))
            hi = act.get("max", state.get(key, 0))
            state[key] = max(lo, min(hi, state.get(key, 0)))
        else:
            return {"ok": False, "error": f"Unknown action op '{op}' at index {idx}."}
        trace.append({"step": idx, "op": op, "key": key, "value": state.get(key)})

    results: list[dict] = []
    all_ok = True
    for asrt in spec["asserts"]:
        key = asrt["key"]
        actual = state.get(key)
        expected = asrt["expected"]
        cmp_op = asrt.get("cmp", "eq")
        if cmp_op == "eq":
            passed = actual == expected
        elif cmp_op == "lte":
            passed = actual is not None and actual <= expected
        elif cmp_op == "gte":
            passed = actual is not None and actual >= expected
        elif cmp_op == "approx":
            tol = asrt.get("tol", 1e-3)
            passed = actual is not None and abs(actual - expected) <= tol
        else:
            passed = False
        if not passed:
            all_ok = False
        results.append({"key": key, "cmp": cmp_op, "expected": expected, "actual": actual, "passed": passed})

    return {
        "ok": all_ok,
        "name": spec["name"],
        "seed": spec["seed"],
        "steps": len(spec["actions"]),
        "final_state": state,
        "asserts": results,
    }


def run_replay_file(path: str | Path) -> dict:
    p = Path(path).resolve()
    spec = json.loads(p.read_text(encoding="utf-8"))
    res = run_replay(spec)
    res["file"] = str(p)
    return res
