"""Minimal zero-dependency stdio MCP server for PKBN (JSON-RPC 2.0)."""

from __future__ import annotations

import json
import subprocess
import sys
from typing import Any

from . import __version__

TOOLS: list[dict[str, Any]] = [
    {
        "name": "pkbn_spec",
        "description": "Print the one-screen PKBN command specification and safety rules.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pkbn_status",
        "description": "Check Unity Editor lockfile, git branch, detected Unity path, and active mode (live/batchmode).",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}},
    },
    {
        "name": "pkbn_doctor",
        "description": "Verify Python, git, Unity Editor, Bob (optional), pkbn.toml, pre-commit hook, and com.pkbn.bridge.",
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string"}, "fix": {"type": "boolean"}},
        },
    },
    {
        "name": "pkbn_index",
        "description": "Build a compact JSON index of scenes, prefabs, scripts, ScriptableObjects, and AI specs.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}},
    },
    {
        "name": "pkbn_guard_check",
        "description": "Verify modified or provided paths do not violate paths.protected in pkbn.toml.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "staged": {"type": "boolean"},
                "paths": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    {
        "name": "pkbn_validate",
        "description": "Validate zeroed m_Script GUIDs and staged SpellDefinition JSONs against SpellRules.",
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string"}, "scene": {"type": "string"}},
        },
    },
    {
        "name": "pkbn_check",
        "description": "Run combined guard, validate, and cached compile log check in one call.",
        "inputSchema": {"type": "object", "properties": {"project": {"type": "string"}}},
    },
    {
        "name": "pkbn_compile",
        "description": "Run Unity batchmode compile check or parse an existing compiler log.",
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string"}, "log": {"type": "string"}},
        },
    },
    {
        "name": "pkbn_test",
        "description": "Run Unity Test Framework (EditMode/PlayMode, never passing -quit) or parse existing NUnit XML.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "mode": {"type": "string", "enum": ["EditMode", "PlayMode"]},
                "filter": {"type": "string"},
                "results": {"type": "string"},
            },
        },
    },
    {
        "name": "pkbn_spell_new",
        "description": "Validate a SpellDefinition JSON against SpellRules and stage it into Assets/_AI/Spells/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "spec": {"type": "string"},
                "dry_run": {"type": "boolean"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "pkbn_house_new",
        "description": "Validate a house JSON spec and stage it into Assets/_AI/Buildings/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "spec": {"type": "string"},
                "dry_run": {"type": "boolean"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "pkbn_greybox_apply",
        "description": "Validate a greybox JSON spec and stage/apply it in Assets/_Greybox/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "spec": {"type": "string"},
                "dry_run": {"type": "boolean"},
            },
            "required": ["spec"],
        },
    },
    {
        "name": "pkbn_taste_presets",
        "description": "List curated PKBN aesthetic presets (palettes, lighting contrast, edge softness, foliage rules).",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pkbn_taste_show",
        "description": "Show the full palette, lighting, composition, and rules of a named PKBN 'gu' taste profile.",
        "inputSchema": {
            "type": "object",
            "properties": {"project": {"type": "string"}, "target": {"type": "string"}},
        },
    },
    {
        "name": "pkbn_taste_init",
        "description": "Create a new customizable personal 'gu' profile JSON in ~/.pkbn/gu/ (or project gu/).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "target": {"type": "string"},
                "base": {"type": "string"},
                "local": {"type": "boolean"},
            },
            "required": ["target"],
        },
    },
    {
        "name": "pkbn_taste_check",
        "description": "Audit a .pipe script or JSON spec for aesthetic quality ('gu'), returning a 0-100 score and fixes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "target": {"type": "string"},
                "preset": {"type": "string"},
            },
            "required": ["target"],
        },
    },
    {
        "name": "pkbn_inspect",
        "description": "Inspect a .glb, .json spec, or binary asset against triangle/MB budgets without opening Blender or Unity.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string"},
                "max_tris": {"type": "integer"},
                "max_mb": {"type": "number"},
            },
            "required": ["target"],
        },
    },
    {
        "name": "pkbn_replay",
        "description": "Validate or run a deterministic seeded replay JSON spec and assert exact outcomes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["validate", "run"]},
                "file": {"type": "string"},
            },
            "required": ["file"],
        },
    },
    {
        "name": "pkbn_batch",
        "description": "Run multiple inspect, replay, or taste-check jobs in parallel from a manifest JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "manifest": {"type": "string"},
                "workers": {"type": "integer"},
            },
            "required": ["manifest"],
        },
    },
    {
        "name": "pkbn_export",
        "description": "Auto-export a .blend scene to .blend, .glb, .fbx, both, or all with Unity-safe baked colors.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "blend": {"type": "string"},
                "format": {"type": "string", "enum": ["blend", "glb", "fbx", "both", "all"]},
                "out": {"type": "string"},
                "name": {"type": "string"},
            },
            "required": ["blend"],
        },
    },
    {
        "name": "pkbn_diff",
        "description": "Compare two rendered images and report changed pixel ratio and mean error without flooding context.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "old": {"type": "string"},
                "new": {"type": "string"},
                "threshold": {"type": "number"},
                "out": {"type": "string"},
            },
            "required": ["old", "new"],
        },
    },
    {
        "name": "pkbn_log",
        "description": "Read filtered lines from a Unity/PKBN log file without blowing context budget.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project": {"type": "string"},
                "file": {"type": "string"},
                "grep": {"type": "string"},
                "limit": {"type": "integer"},
            },
        },
    },
]


def _build_cli_args(tool_name: str, arguments: dict[str, Any], default_project: str | None) -> list[str]:
    argv: list[str] = [sys.executable, "-m", "pkbn"]
    proj = arguments.get("project") or default_project
    if proj:
        argv.extend(["--project", str(proj)])

    if tool_name == "pkbn_spec":
        argv.append("spec")
    elif tool_name == "pkbn_status":
        argv.append("status")
    elif tool_name == "pkbn_doctor":
        argv.append("doctor")
        if arguments.get("fix"):
            argv.append("--fix")
    elif tool_name == "pkbn_index":
        argv.append("index")
    elif tool_name == "pkbn_check":
        argv.append("check")
    elif tool_name == "pkbn_guard_check":
        argv.extend(["guard", "check"])
        if arguments.get("staged"):
            argv.append("--staged")
        argv.extend(str(p) for p in arguments.get("paths", []))
    elif tool_name == "pkbn_validate":
        argv.append("validate")
        if arguments.get("scene"):
            argv.append(str(arguments["scene"]))
    elif tool_name == "pkbn_compile":
        argv.append("compile")
        if arguments.get("log"):
            argv.extend(["--log", str(arguments["log"])])
    elif tool_name == "pkbn_test":
        argv.extend(["test", "--mode", str(arguments.get("mode", "EditMode"))])
        if arguments.get("filter"):
            argv.extend(["--filter", str(arguments["filter"])])
        if arguments.get("results"):
            argv.extend(["--results", str(arguments["results"])])
    elif tool_name == "pkbn_spell_new":
        argv.extend(["spell", "new", str(arguments["spec"])])
        if arguments.get("dry_run"):
            argv.append("--dry-run")
    elif tool_name == "pkbn_house_new":
        argv.extend(["house", "new", str(arguments["spec"])])
        if arguments.get("dry_run"):
            argv.append("--dry-run")
    elif tool_name == "pkbn_greybox_apply":
        argv.extend(["greybox", "apply", str(arguments["spec"])])
        if arguments.get("dry_run"):
            argv.append("--dry-run")
    elif tool_name == "pkbn_taste_presets":
        argv.extend(["taste", "presets"])
    elif tool_name == "pkbn_taste_show":
        argv.extend(["taste", "show"])
        if arguments.get("target"):
            argv.append(str(arguments["target"]))
    elif tool_name == "pkbn_taste_init":
        argv.extend(["taste", "init", str(arguments["target"])])
        if arguments.get("base"):
            argv.extend(["--from", str(arguments["base"])])
        if arguments.get("local"):
            argv.append("--local")
    elif tool_name == "pkbn_taste_check":
        argv.extend(["taste", "check", str(arguments["target"])])
        if arguments.get("preset"):
            argv.extend(["--preset", str(arguments["preset"])])
    elif tool_name == "pkbn_inspect":
        argv.extend(["inspect", str(arguments["target"])])
        if arguments.get("max_tris") is not None:
            argv.extend(["--max-tris", str(arguments["max_tris"])])
        if arguments.get("max_mb") is not None:
            argv.extend(["--max-mb", str(arguments["max_mb"])])
    elif tool_name == "pkbn_replay":
        argv.extend(["replay", str(arguments.get("action", "run")), str(arguments["file"])])
    elif tool_name == "pkbn_batch":
        argv.extend(["batch", str(arguments["manifest"])])
        if arguments.get("workers") is not None:
            argv.extend(["--workers", str(arguments["workers"])])
    elif tool_name == "pkbn_export":
        argv.extend(["export", str(arguments["blend"])])
        if arguments.get("format"):
            argv.extend(["--format", str(arguments["format"])])
        if arguments.get("out"):
            argv.extend(["--out", str(arguments["out"])])
        if arguments.get("name"):
            argv.extend(["--name", str(arguments["name"])])
    elif tool_name == "pkbn_diff":
        argv.extend(["diff", str(arguments["old"]), str(arguments["new"])])
        if arguments.get("threshold") is not None:
            argv.extend(["--threshold", str(arguments["threshold"])])
        if arguments.get("out"):
            argv.extend(["--out", str(arguments["out"])])
    elif tool_name == "pkbn_log":
        argv.append("log")
        if arguments.get("file"):
            argv.extend(["--file", str(arguments["file"])])
        if arguments.get("grep"):
            argv.extend(["--grep", str(arguments["grep"])])
        if arguments.get("limit") is not None:
            argv.extend(["--limit", str(arguments["limit"])])
    else:
        raise ValueError(f"Unknown tool: {tool_name}")
    return argv


def handle_request(req: dict[str, Any], default_project: str | None = None) -> dict[str, Any] | None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": params.get("protocolVersion", "2024-11-05"),
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "pkbn", "version": __version__},
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}}

    if method == "tools/call":
        name = params.get("name", "")
        arguments = params.get("arguments") or {}
        try:
            cmd = _build_cli_args(name, arguments, default_project)
        except ValueError as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": str(exc)}], "isError": True},
            }
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
        out = proc.stdout.strip() or proc.stderr.strip() or "{}"
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "content": [{"type": "text", "text": out}],
                "isError": proc.returncode != 0,
            },
        }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def run_stdio_server(default_project: str | None = None) -> int:
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": str(exc)}}
        else:
            resp = handle_request(req, default_project=default_project)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0
