"""PKBN CLI — single-JSON-block commands for token-efficient AI-assisted Unity dev."""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import __version__
from .bridge_client import send_live_command
from .config import DEFAULT_CONFIG_NAME, init_config, load_config
from .guard import check_paths, git_status, install_pre_commit_hook, staged_files
from .indexer import build_index
from .report import Report
from .unity import (
    find_unity_editor,
    is_editor_open,
    parse_compiler_log,
    parse_nunit_xml,
    read_project_unity_version,
    resolve_scene,
    run_batchmode,
)
from .validators import (
    find_missing_scripts,
    validate_greybox,
    validate_house,
    validate_spell,
)
from .assets import fetch_polyhaven, list_cached, scan_unity_assets
from .taste import (
    audit_file,
    get_active_profile_name,
    get_profile,
    init_profile,
    list_presets,
    set_active_profile,
)

SPEC_TEXT = """PKBN — AI-to-Unity CLI & MCP (one-screen spec)
Version: {version}
Every command returns ONE compact JSON block (errors capped at 20).

Core:
  pkbn spec                                  Print this reference
  pkbn init [--unity-version 6000.7]         Create pkbn.toml
  pkbn status                                Editor lock, git branch, Unity path
  pkbn doctor [--fix]                        Check (and auto-fix) Python, git, Unity, config, hooks
  pkbn index                                 Compact JSON map of Assets/
  pkbn guard check [--staged | paths...]     Verify protected/writable boundaries
  pkbn guard install-hook                    Install git pre-commit hook
  pkbn compile [--log path]                  Parse compiler log or run batchmode
  pkbn test --mode EditMode|PlayMode         Run Unity Test Framework (no -quit)
  pkbn validate [scene]                      Check zeroed script GUIDs & specs
  pkbn check                                 Combined guard + validate + compile
  pkbn inspect <target> [--max-tris N]       Fast GLB/JSON budget inspector (no editor needed)
  pkbn replay validate|run <file>            Run seeded deterministic state replay & asserts
  pkbn batch <manifest.json> [--workers N]   Parallel headless inspect/replay/taste runner
  pkbn export <file.blend> [--watch]         Auto-export .blend/.glb/.fbx with Unity colors
  pkbn diff <old.png> <new.png> [--out p]    Visual regression diff without flooding context
  pkbn log [--grep text] [--limit 50]        Read Logs/ai/ cleanly
  pkbn build [--target win64]                Build Windows player to Builds/
  pkbn mcp                                   Run stdio MCP server

Kits (respect paths.writable / paths.protected in pkbn.toml):
  pkbn greybox apply <spec.json> [--dry-run] Validate/stage greybox scene spec
  pkbn spell new <spell.json> [--dry-run]    Validate vs SpellRules, stage to _AI/Spells
  pkbn house new <house.json> [--dry-run]    Validate & stage to _AI/Buildings
  pkbn prop new <file> --name <n> [--dry-run] Run bob eval, stage GLB to _AI/Props
  pkbn model check|smooth <prefab>           Check/stage model budget rules
  pkbn taste presets                         List built-in, user & project "gu" profiles
  pkbn taste show <name>                     Inspect palette, lighting & rules of a profile
  pkbn taste use <name>                      Save active personal "gu" to ~/.pkbn/config.json
  pkbn taste init <name> [--from base]       Fork a new personal "gu" JSON profile
  pkbn taste check <file> [--preset p]       Score aesthetic "gu" (0-100) + concrete fixes
  pkbn taste apply <preset>                  Print Bob/TOML material snippet for preset
  pkbn assets fetch <id> [--kind texture|hdri|model] [--res 2k]  Download CC0 PolyHaven assets
  pkbn assets list                           List cached CC0 assets & manifest
  pkbn shot <scene> [--view top|player]      Capture 512px PNG via bridge

Safety: work on git branch ai/...; never edit paths.protected directly.
Propose protected changes in Docs/AI_DeXuat.md.
""".format(version=__version__)


def _read_json(path_str: str) -> dict[str, Any]:
    p = Path(path_str)
    if not p.is_file():
        raise FileNotFoundError(f"JSON file not found: {path_str}")
    return json.loads(p.read_text(encoding="utf-8"))


def _write_staged_json(cfg, target_rel: str, data: dict[str, Any], dry_run: bool) -> Path:
    cfg.assert_writable(target_rel)
    out = cfg.project_root / target_rel
    if not dry_run:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def cmd_spec(_args: argparse.Namespace) -> int:
    sys.stdout.write(SPEC_TEXT)
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    rep = Report("init")
    root = Path(args.project or ".").resolve()
    try:
        cfg_path = init_config(root, unity_version=args.unity_version, overwrite=args.force)
        rep.add_check("pkbn_toml", "pass", value=str(cfg_path))
        rep.hint = f"Edit {DEFAULT_CONFIG_NAME} to confirm protected/writable paths, then run `pkbn doctor`."
    except FileExistsError as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_status(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("status")
    editor = find_unity_editor(cfg)
    open_now = is_editor_open(cfg.project_root)
    gst = git_status(cfg.project_root)
    rep.extra.update(
        {
            "project_root": str(cfg.project_root),
            "config_found": (cfg.project_root / DEFAULT_CONFIG_NAME).is_file(),
            "unity_version": read_project_unity_version(cfg.project_root) or cfg.unity_version,
            "unity_editor": str(editor) if editor else None,
            "editor_open": open_now,
            "mode": "live" if open_now else "batchmode",
            "kits": cfg.kits,
            "git": gst,
        }
    )
    rep.add_check("unity_editor", "pass" if editor else "warn", value=str(editor) if editor else "not found")
    rep.add_check("git_repo", "pass" if gst["is_repo"] else "warn", value=gst["branch"])
    return rep.emit()


def _find_bridge(project_root: Path) -> tuple[bool, str]:
    """Locate com.pkbn.bridge: embedded in Packages/, or declared in Packages/manifest.json."""
    packages = project_root / "Packages"
    embedded = packages / "com.pkbn.bridge"
    if embedded.is_dir():
        return True, str(embedded)
    try:
        manifest = json.loads((packages / "manifest.json").read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return False, str(embedded)
    source = manifest.get("dependencies", {}).get("com.pkbn.bridge")
    if not source:
        return False, str(embedded)
    if source.startswith("file:"):
        # Unity resolves relative file: sources against Packages/.
        target = packages / source[len("file:") :]
        if not (target / "package.json").is_file() and not target.is_file():
            return False, f"{source} (declared in manifest.json, target missing)"
    return True, source


def cmd_doctor(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("doctor")
    fixed: list[str] = []
    do_fix = bool(getattr(args, "fix", False))

    py_ok = sys.version_info >= (3, 10)
    rep.add_check("python", "pass" if py_ok else "fail", value=sys.version.split()[0])
    git_bin = shutil.which("git")
    rep.add_check("git", "pass" if git_bin else "fail", value=git_bin or "missing")
    editor = find_unity_editor(cfg)
    rep.add_check("unity_editor", "pass" if editor else "warn", value=str(editor) if editor else "not found")
    bob_bin = shutil.which(cfg.bob_command)
    rep.add_check("bob_optional", "pass" if bob_bin else "skip", value=bob_bin or "not installed")

    cfg_path = cfg.project_root / DEFAULT_CONFIG_NAME
    if not cfg_path.is_file() and do_fix:
        init_config(cfg.project_root, unity_version=cfg.unity_version, overwrite=False)
        fixed.append(f"created {DEFAULT_CONFIG_NAME}")
    rep.add_check("pkbn_toml", "pass" if cfg_path.is_file() else "warn", value=str(cfg_path))

    hook_path = cfg.project_root / ".git" / "hooks" / "pre-commit"
    if (cfg.project_root / ".git").is_dir():
        if not hook_path.is_file() and do_fix:
            install_pre_commit_hook(cfg.project_root)
            fixed.append("installed git pre-commit hook")
        rep.add_check("pre_commit_hook", "pass" if hook_path.is_file() else "warn", value=str(hook_path))

    if (cfg.project_root / "Assets").is_dir() and do_fix:
        for sub in ("Spells", "Buildings", "Props", "Tests"):
            d = cfg.project_root / "Assets" / "_AI" / sub
            if not d.is_dir():
                d.mkdir(parents=True, exist_ok=True)
                fixed.append(f"created Assets/_AI/{sub}")

    bridge_ok, bridge_value = _find_bridge(cfg.project_root)
    rep.add_check("com_pkbn_bridge", "pass" if bridge_ok else "warn", value=bridge_value)

    missing = [p for p in cfg.protected if not (cfg.project_root / p).exists()]
    if missing:
        rep.add_check(
            "protected_paths", "warn", value=missing, message="Protected path(s) do not exist, so they guard nothing."
        )
    else:
        rep.add_check("protected_paths", "pass", count=len(cfg.protected))
    if fixed:
        rep.extra["fixed"] = fixed
    return rep.emit()


def cmd_index(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("index")
    idx = build_index(cfg.project_root)
    rep.extra.update(idx)
    rep.add_check("assets_dir", "pass" if idx["has_assets"] else "warn")
    return rep.emit()


def cmd_guard(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    if args.guard_action == "install-hook":
        rep = Report("guard install-hook")
        try:
            hook = install_pre_commit_hook(cfg.project_root)
            rep.add_check("pre_commit_hook", "pass", value=str(hook))
        except FileNotFoundError as exc:
            rep.add_error(str(exc))
        return rep.emit()

    rep = Report("guard check")
    files = staged_files(cfg.project_root) if args.staged else list(args.paths)
    if not files and not args.staged:
        gst = git_status(cfg.project_root)
        files = gst.get("changed_files", [])
    res = check_paths(cfg, files)
    rep.extra["checked"] = res["checked"]
    rep.extra["outside_writable"] = res["outside_writable"]
    if res["protected_violations"]:
        rep.add_check("protected_boundary", "fail", count=len(res["protected_violations"]))
        for v in res["protected_violations"]:
            rep.add_error(f"Protected path modified: {v}", file=v)
        rep.hint = "Revert protected files and write a proposal in Docs/AI_DeXuat.md."
    else:
        rep.add_check("protected_boundary", "pass", count=0)
    return rep.emit()


def cmd_compile(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("compile")

    rc = 0
    log_path: Path | None = Path(args.log) if args.log else None
    if log_path is None:
        default_log = cfg.project_root / "Logs" / "ai" / "compile.log"
        if is_editor_open(cfg.project_root):
            live = send_live_command(cfg, "compile")
            if live is not None:
                sys.stdout.write(json.dumps(live, ensure_ascii=False, indent=2) + "\n")
                return 0 if live.get("ok") else 1
        if default_log.is_file() and args.parse_only:
            log_path = default_log
        else:
            try:
                rc, log_path = run_batchmode(
                    cfg,
                    ["-executeMethod", "PKBN.Bridge.PkbnBridgeCommands.CompileCheck"],
                    log_name="compile.log",
                )
                rep.extra["exit_code"] = rc
            except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
                rep.add_error(str(exc))
                rep.hint = "Pass --log <Editor.log> to parse an existing log offline."
                return rep.emit()

    if not log_path.is_file():
        rep.add_error(f"Log file not found: {log_path}")
        return rep.emit()

    errors, warnings = parse_compiler_log(log_path.read_text(encoding="utf-8", errors="replace"))
    rep.log = str(log_path)
    rep.warnings = warnings
    if errors:
        rep.add_check("compile", "fail", count=len(errors))
        for err in errors:
            rep.add_error(**err)
        rep.hint = f"Fix {len(errors)} compiler error(s) then re-run `pkbn compile`."
    elif rc != 0:
        rep.add_check("compile", "fail", count=0)
        rep.add_error(f"Unity exited with code {rc} without reporting a compiler error; see the log.")
    else:
        rep.add_check("compile", "pass", count=0)
    return rep.emit()


def cmd_test(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("test")
    results_path = Path(args.results) if args.results else cfg.project_root / "Logs" / "ai" / f"test-{args.mode}.xml"

    rc = 0
    if not args.results:
        # Unity may die before writing results; an older file must not pass for this run's.
        results_path.unlink(missing_ok=True)
        batch_args = [
            "-runTests",
            "-testPlatform",
            args.mode,
            "-testResults",
            str(results_path),
        ]
        if args.filter:
            batch_args.extend(["-testFilter", args.filter])
        try:
            # Per Unity 6.7 docs: never pass -quit with -runTests.
            rc, log_path = run_batchmode(
                cfg, batch_args, log_name=f"test-{args.mode}.log", add_quit=False
            )
            rep.log = str(log_path)
            rep.extra["exit_code"] = rc
        except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
            rep.add_error(str(exc))
            rep.hint = "Pass --results <nunit.xml> to parse existing NUnit XML offline."
            return rep.emit()

    summary = parse_nunit_xml(results_path)
    rep.extra.update({"mode": args.mode, "results": str(results_path), "summary": summary})
    if summary["failed"] > 0:
        rep.add_check("tests", "fail", count=summary["failed"])
        for f in summary["failures"]:
            rep.add_error(f["message"], test=f["test"])
    elif rc != 0 or summary["passed"] == 0:
        rep.add_check("tests", "fail", count=summary["passed"])
        if rc != 0:
            rep.add_error(f"Unity exited with code {rc}; see the log.")
        if not results_path.is_file():
            rep.add_error(f"Test results XML not found: {results_path}")
        elif summary["passed"] == 0:
            rep.add_error("No tests ran.")
    else:
        rep.add_check("tests", "pass", count=summary["passed"])
    return rep.emit()


def cmd_validate(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("validate")
    missing = find_missing_scripts(cfg.project_root, scene=args.scene)
    if missing:
        rep.add_check("missing_scripts", "fail", count=len(missing))
        for m in missing:
            rep.add_error("Zeroed m_Script GUID reference", **m)
    else:
        rep.add_check("missing_scripts", "pass", count=0)

    # Validate any staged spell JSONs under Assets/_AI/Spells
    spell_dir = cfg.project_root / "Assets" / "_AI" / "Spells"
    spell_errs = 0
    if spell_dir.is_dir():
        for sf in sorted(spell_dir.glob("*.json")):
            try:
                errs = validate_spell(cfg, json.loads(sf.read_text(encoding="utf-8")))
            except json.JSONDecodeError as exc:
                errs = [{"field": "json", "message": str(exc)}]
            for e in errs:
                spell_errs += 1
                rep.add_error(e["message"], file=sf.relative_to(cfg.project_root).as_posix(), field=e["field"])
    rep.add_check("spell_rules", "fail" if spell_errs else "pass", count=spell_errs)
    return rep.emit()


def cmd_check(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("check")
    gst = git_status(cfg.project_root)
    guard_res = check_paths(cfg, gst.get("changed_files", []))
    rep.add_check("protected_boundary", "fail" if not guard_res["ok"] else "pass", count=len(guard_res["protected_violations"]))
    for v in guard_res["protected_violations"]:
        rep.add_error(f"Protected path modified: {v}", file=v)

    missing = find_missing_scripts(cfg.project_root)
    rep.add_check("missing_scripts", "fail" if missing else "pass", count=len(missing))
    for m in missing:
        rep.add_error("Zeroed m_Script GUID reference", **m)

    compile_log = cfg.project_root / "Logs" / "ai" / "compile.log"
    if compile_log.is_file():
        errs, warns = parse_compiler_log(compile_log.read_text(encoding="utf-8", errors="replace"))
        rep.warnings = warns
        rep.add_check("compile_log", "fail" if errs else "pass", count=len(errs))
        for e in errs:
            rep.add_error(**e)
    else:
        rep.add_check("compile_log", "skip", message="No Logs/ai/compile.log yet")
    return rep.emit()


def cmd_spell_new(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("spell new")
    try:
        data = _read_json(args.spec)
        errs = validate_spell(cfg, data)
        if errs:
            rep.add_check("spell_rules", "fail", count=len(errs))
            for e in errs:
                rep.add_error(e["message"], field=e["field"])
            return rep.emit()
        rep.add_check("spell_rules", "pass")
        rel = f"Assets/_AI/Spells/{data['id']}.json"
        out = _write_staged_json(cfg, rel, data, dry_run=args.dry_run)
        rep.extra.update({"id": data["id"], "target": rel, "dry_run": args.dry_run})
        live = None if args.dry_run else send_live_command(cfg, "spell.new", data)
        if live is not None:
            rep.extra["bridge"] = live
        else:
            rep.add_check("staged_spec", "pass", value=str(out))
    except (FileNotFoundError, PermissionError, json.JSONDecodeError) as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_house_new(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("house new")
    try:
        data = _read_json(args.spec)
        errs = validate_house(data)
        if errs:
            rep.add_check("house_spec", "fail", count=len(errs))
            for e in errs:
                rep.add_error(e["message"], field=e["field"])
            return rep.emit()
        rep.add_check("house_spec", "pass")
        rel = f"Assets/_AI/Buildings/{data['id']}.json"
        out = _write_staged_json(cfg, rel, data, dry_run=args.dry_run)
        rep.extra.update({"id": data["id"], "target": rel, "dry_run": args.dry_run})
        rep.add_check("staged_spec", "pass", value=str(out))
    except (FileNotFoundError, PermissionError, json.JSONDecodeError) as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_greybox_apply(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("greybox apply")
    try:
        data = _read_json(args.spec)
        errs = validate_greybox(data)
        if errs:
            rep.add_check("greybox_spec", "fail", count=len(errs))
            for e in errs:
                rep.add_error(e["message"], field=e["field"])
            return rep.emit()
        rep.add_check("greybox_spec", "pass")
        rel = f"Assets/_Greybox/{data['scene']}.json"
        out = _write_staged_json(cfg, rel, data, dry_run=args.dry_run)
        rep.extra.update({"scene": data["scene"], "target": rel, "dry_run": args.dry_run})
        live = None if args.dry_run else send_live_command(cfg, "greybox.apply", data)
        if live is not None:
            rep.extra["bridge"] = live
        else:
            rep.add_check("staged_spec", "pass", value=str(out))
    except (FileNotFoundError, PermissionError, json.JSONDecodeError) as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_prop_new(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("prop new")
    rel_dir = f"Assets/_AI/Props/{args.name}"
    try:
        cfg.assert_writable(rel_dir)
        bob_bin = shutil.which(cfg.bob_command)
        if not bob_bin:
            rep.add_check("bob_installed", "warn", message=f"'{cfg.bob_command}' not found on PATH")
            rep.hint = "Install Bob 0.1.5+ or pass a pre-exported GLB via `pkbn import-glb`."
            return rep.emit()
        out_dir = cfg.project_root / rel_dir
        if args.dry_run:
            rep.add_check("dry_run", "pass", value=rel_dir)
            return rep.emit()
        out_dir.mkdir(parents=True, exist_ok=True)
        glb = out_dir / f"{args.name}.glb"
        png = out_dir / f"{args.name}.png"
        proc = subprocess.run(
            [bob_bin, "eval", "--json", "--out", str(glb), "--render", str(png), args.file],
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            rep.add_check("bob_eval", "fail")
            rep.add_error(proc.stderr.strip() or proc.stdout.strip() or "bob eval failed")
            return rep.emit()
        rep.add_check("bob_eval", "pass")
        rep.extra.update({"name": args.name, "glb": str(glb), "preview": str(png)})
    except PermissionError as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_model(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report(f"model {args.model_action}")
    prefab = Path(args.prefab)
    rep.extra.update({"prefab": str(prefab), "budgets": cfg.budgets})
    if not prefab.exists() and not (cfg.project_root / prefab).exists():
        rep.add_check("prefab_exists", "warn", value=str(prefab))
        rep.hint = "Connect Unity Editor with com.pkbn.bridge for live mesh/LOD/SpringBone inspection."
    else:
        rep.add_check("prefab_exists", "pass")
        live = send_live_command(cfg, f"model.{args.model_action}", {"prefab": str(prefab)})
        if live is not None:
            rep.extra["bridge"] = live
        else:
            rep.add_check("bridge", "skip", message="Editor bridge offline; budget recorded.")
    return rep.emit()


def cmd_shot(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("shot")
    try:
        scene = resolve_scene(cfg.project_root, args.scene)
    except FileNotFoundError as exc:
        rep.add_check("shot", "fail")
        rep.add_error(str(exc))
        return rep.emit()
    rep.extra.update({"scene": scene, "view": args.view})
    live = send_live_command(cfg, "shot", {"scene": scene, "view": args.view})
    if live is not None:
        sys.stdout.write(json.dumps(live, ensure_ascii=False, indent=2) + "\n")
        return 0 if live.get("ok") else 1
    try:
        rc, log_path = run_batchmode(
            cfg,
            [
                "-executeMethod",
                "PKBN.Bridge.PkbnBridgeCommands.CaptureShot",
                "-pkbnScene",
                scene,
                "-pkbnView",
                args.view,
            ],
            log_name="shot.log",
            nographics=False,  # Screenshots require GPU context.
        )
        rep.log = str(log_path)
        rep.extra["exit_code"] = rc
        rep.add_check("shot", "pass" if rc == 0 else "fail")
    except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_build(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("build")
    try:
        rc, log_path = run_batchmode(
            cfg,
            ["-buildTarget", args.target, "-executeMethod", "PKBN.Bridge.PkbnBridgeCommands.BuildWin64"],
            log_name="build.log",
        )
        rep.log = str(log_path)
        rep.extra.update({"target": args.target, "exit_code": rc})
        rep.add_check("build", "pass" if rc == 0 else "fail")
    except (FileNotFoundError, RuntimeError, subprocess.TimeoutExpired) as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_log(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    rep = Report("log")
    log_path = Path(args.file) if args.file else cfg.project_root / "Logs" / "ai" / "compile.log"
    if not log_path.is_file():
        rep.add_error(f"Log file not found: {log_path}")
        return rep.emit()
    lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    if args.grep:
        pat = re.compile(args.grep, re.IGNORECASE)
        lines = [ln for ln in lines if pat.search(ln)]
    tail = lines[-args.limit :] if args.limit > 0 else lines
    rep.log = str(log_path)
    rep.extra["lines"] = tail
    rep.extra["matched"] = len(lines)
    return rep.emit()


def cmd_taste(args: argparse.Namespace) -> int:
    cfg = load_config(args.project)
    action = args.taste_action
    if action == "presets":
        rep = Report("taste presets")
        profiles = list_presets(cfg.project_root)
        rep.extra["active"] = get_active_profile_name(cfg.project_root)
        rep.extra["presets"] = {
            k: {
                "scope": v.get("_scope", "builtin"),
                "author": v.get("author", "PKBN"),
                "description": v.get("description", ""),
            }
            for k, v in profiles.items()
        }
        rep.add_check("presets", "pass", count=len(profiles))
        return rep.emit()
    if action in ("show", "apply"):
        rep = Report(f"taste {action}")
        target = args.target or get_active_profile_name(cfg.project_root)
        preset = get_profile(target, cfg.project_root)
        if preset is None:
            rep.add_error(f"Unknown preset '{target}'. Available: {', '.join(list_presets(cfg.project_root))}")
            return rep.emit()
        rep.extra["preset"] = preset
        rep.add_check("preset", "pass", value=preset["name"])
        return rep.emit()
    if action == "use":
        rep = Report("taste use")
        try:
            p = set_active_profile(args.target, project_root=cfg.project_root)
            rep.extra["active"] = args.target
            rep.add_check("saved", "pass", value=str(p))
        except KeyError as exc:
            rep.add_error(str(exc))
        return rep.emit()
    if action == "init":
        rep = Report("taste init")
        base = args.base or "minamikensei"
        out = init_profile(args.target, base=base, project_root=cfg.project_root, global_user=not args.local)
        rep.extra["created"] = str(out)
        rep.add_check("profile_created", "pass", value=args.target)
        return rep.emit()
    # check
    rep = Report("taste check")
    preset_name = args.preset or get_active_profile_name(cfg.project_root)
    try:
        res = audit_file(Path(args.target), preset_name=preset_name, project_root=cfg.project_root)
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        rep.add_error(str(exc))
        return rep.emit()
    rep.extra.update(res)
    status = "pass" if res["score"] >= 75 else "warn"
    rep.add_check("aesthetic_score", status, value=f"{res['score']}/100 ({res['grade']})")
    if res["issues"]:
        rep.hint = f"Apply top fix: {res['issues'][0]['fix']}"
    return rep.emit()


def cmd_assets(args: argparse.Namespace) -> int:
    if args.assets_action == "list":
        rep = Report("assets list")
        data = list_cached()
        rep.extra.update(data)
        rep.add_check("cached_assets", "pass", count=len(data.get("hdris", {})) + len(data.get("textures", {})) + len(data.get("models", {})))
        return rep.emit()
    if args.assets_action == "scan":
        cfg = load_config(args.project)
        rep = Report("assets scan")
        data = scan_unity_assets(cfg.project_root, max_per_kind=args.limit)
        if not data.get("ok"):
            rep.add_error(data.get("error", "Assets scan failed"))
            return rep.emit()
        rep.extra.update(data)
        rep.add_check("unity_assets", "pass", count=data["total"])
        rep.hint = "Combine real Prefabs/Textures/Shaders from this manifest with C# code (Hybrid Workflow)."
        return rep.emit()
    rep = Report("assets fetch")
    try:
        res = fetch_polyhaven(args.asset_id, kind=args.kind, resolution=args.res)
        rep.extra.update(res)
        rep.add_check("polyhaven_cc0", "pass", value=f"{args.asset_id} ({args.res})")
    except Exception as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_export(args: argparse.Namespace) -> int:
    from .export import export_blend, watch_and_export

    rep = Report("export")
    try:
        if getattr(args, "watch", False):
            events = watch_and_export(
                args.blend,
                out_dir=args.out,
                fmt=args.format,
                name=args.name,
                unity_colors=not args.no_unity_colors,
                blender_bin=args.blender,
                interval=args.interval,
            )
            rep.extra["events"] = events
            rep.add_check("watch_stopped", "pass", count=len(events))
            return rep.emit()
        res = export_blend(
            args.blend,
            out_dir=args.out,
            fmt=args.format,
            name=args.name,
            unity_colors=not args.no_unity_colors,
            blender_bin=args.blender,
        )
        rep.extra.update(res)
        rep.add_check("exported", "pass", value=", ".join(sorted(res.get("exported", {}).keys())))
    except Exception as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_diff(args: argparse.Namespace) -> int:
    from .diff import diff_images

    rep = Report("diff")
    try:
        res = diff_images(
            args.old,
            args.new,
            threshold=args.threshold,
            pixel_tolerance=args.tolerance,
            out_path=args.out,
        )
        rep.extra.update(res)
        status = "pass" if res["passed"] else "warn"
        rep.add_check("visual_diff", status, value=f"{res['changed_ratio'] * 100:.2f}% changed")
    except Exception as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_inspect(args: argparse.Namespace) -> int:
    from .inspect import inspect_target

    rep = Report("inspect")
    try:
        res = inspect_target(args.target, max_tris=args.max_tris, max_mb=args.max_mb)
        rep.extra.update(res)
        status = "pass" if res["ok_budget"] else "warn"
        rep.add_check("budget", status, value=res["info"].get("kind", "file"))
        if res["hints"]:
            rep.hint = res["hints"][0]
    except Exception as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_replay(args: argparse.Namespace) -> int:
    from .replay import run_replay_file, validate_replay

    rep = Report(f"replay {args.replay_action}")
    try:
        p = Path(args.file)
        if args.replay_action == "validate":
            spec = json.loads(p.read_text(encoding="utf-8"))
            errs = validate_replay(spec)
            rep.extra["file"] = str(p.resolve())
            if errs:
                for e in errs:
                    rep.add_error(f"{e['field']}: {e['message']}")
            else:
                rep.add_check("schema", "pass", value=spec.get("name", ""))
        else:
            res = run_replay_file(p)
            rep.extra.update(res)
            if res.get("validation_errors"):
                for e in res["validation_errors"]:
                    rep.add_error(f"{e['field']}: {e['message']}")
            elif res.get("error"):
                rep.add_error(res["error"])
            else:
                passed = sum(1 for a in res.get("asserts", []) if a["passed"])
                total = len(res.get("asserts", []))
                if res["ok"]:
                    rep.add_check("asserts", "pass", value=f"{passed}/{total}")
                else:
                    rep.add_error(f"Replay assertions failed: {passed}/{total} passed")
    except Exception as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_batch(args: argparse.Namespace) -> int:
    from .batch import run_batch

    rep = Report("batch")
    try:
        res = run_batch(args.manifest, workers=args.workers)
        rep.extra.update(res)
        if res["ok"]:
            rep.add_check("jobs", "pass", value=f"{res['passed']}/{res['total']} ({res['wall_ms']} ms)")
        else:
            rep.add_error(f"Batch failed: {res['passed']}/{res['total']} passed ({res['failed']} failed)")
    except Exception as exc:
        rep.add_error(str(exc))
    return rep.emit()


def cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp_server import run_stdio_server

    return run_stdio_server(args.project)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pkbn", description="PKBN — AI-assisted Unity CLI & MCP")
    p.add_argument("--project", default=None, help="Path to Unity project root (defaults to auto-detect)")
    p.add_argument("--version", action="version", version=f"pkbn {__version__}")

    sub = p.add_subparsers(dest="command", required=True)

    sub.add_parser("spec").set_defaults(func=cmd_spec)

    sp_init = sub.add_parser("init")
    sp_init.add_argument("--unity-version", default="6000.7")
    sp_init.add_argument("--force", action="store_true")
    sp_init.set_defaults(func=cmd_init)

    sub.add_parser("status").set_defaults(func=cmd_status)
    sp_doc = sub.add_parser("doctor")
    sp_doc.add_argument("--fix", action="store_true", help="Auto-fix missing pkbn.toml, hook, and Assets/_AI dirs")
    sp_doc.set_defaults(func=cmd_doctor)
    sub.add_parser("index").set_defaults(func=cmd_index)
    sub.add_parser("check").set_defaults(func=cmd_check)

    sp_guard = sub.add_parser("guard")
    sp_guard.add_argument("guard_action", choices=["check", "install-hook"])
    sp_guard.add_argument("--staged", action="store_true")
    sp_guard.add_argument("paths", nargs="*")
    sp_guard.set_defaults(func=cmd_guard)

    sp_comp = sub.add_parser("compile")
    sp_comp.add_argument("--log", default=None)
    sp_comp.add_argument("--parse-only", action="store_true")
    sp_comp.set_defaults(func=cmd_compile)

    sp_test = sub.add_parser("test")
    sp_test.add_argument("--mode", choices=["EditMode", "PlayMode"], default="EditMode")
    sp_test.add_argument("--filter", default=None)
    sp_test.add_argument("--results", default=None)
    sp_test.set_defaults(func=cmd_test)

    sp_val = sub.add_parser("validate")
    sp_val.add_argument("scene", nargs="?", default=None)
    sp_val.set_defaults(func=cmd_validate)

    sp_spell = sub.add_parser("spell")
    sp_spell_sub = sp_spell.add_subparsers(dest="spell_action", required=True)
    sp_sn = sp_spell_sub.add_parser("new")
    sp_sn.add_argument("spec")
    sp_sn.add_argument("--dry-run", action="store_true")
    sp_sn.set_defaults(func=cmd_spell_new)

    sp_house = sub.add_parser("house")
    sp_house_sub = sp_house.add_subparsers(dest="house_action", required=True)
    sp_hn = sp_house_sub.add_parser("new")
    sp_hn.add_argument("spec")
    sp_hn.add_argument("--dry-run", action="store_true")
    sp_hn.set_defaults(func=cmd_house_new)

    sp_gb = sub.add_parser("greybox")
    sp_gb_sub = sp_gb.add_subparsers(dest="greybox_action", required=True)
    sp_gba = sp_gb_sub.add_parser("apply")
    sp_gba.add_argument("spec")
    sp_gba.add_argument("--dry-run", action="store_true")
    sp_gba.set_defaults(func=cmd_greybox_apply)

    sp_prop = sub.add_parser("prop")
    sp_prop_sub = sp_prop.add_subparsers(dest="prop_action", required=True)
    sp_pn = sp_prop_sub.add_parser("new")
    sp_pn.add_argument("file")
    sp_pn.add_argument("--name", required=True)
    sp_pn.add_argument("--dry-run", action="store_true")
    sp_pn.set_defaults(func=cmd_prop_new)

    sp_model = sub.add_parser("model")
    sp_model.add_argument("model_action", choices=["check", "smooth"])
    sp_model.add_argument("prefab")
    sp_model.set_defaults(func=cmd_model)

    sp_taste = sub.add_parser("taste")
    sp_taste.add_argument("taste_action", choices=["presets", "show", "use", "init", "check", "apply"])
    sp_taste.add_argument("target", nargs="?", default=None)
    sp_taste.add_argument("--preset", default=None)
    sp_taste.add_argument("--from", dest="base", default=None)
    sp_taste.add_argument("--local", action="store_true")
    sp_taste.set_defaults(func=cmd_taste)

    sp_assets = sub.add_parser("assets")
    sp_assets_sub = sp_assets.add_subparsers(dest="assets_action", required=True)
    sp_assets_sub.add_parser("list").set_defaults(func=cmd_assets)
    sp_as = sp_assets_sub.add_parser("scan", help="Scan Unity Assets/ for real prefabs/textures/shaders (Hybrid Workflow)")
    sp_as.add_argument("--limit", type=int, default=40)
    sp_as.set_defaults(func=cmd_assets)
    sp_af = sp_assets_sub.add_parser("fetch")
    sp_af.add_argument("asset_id")
    sp_af.add_argument("--kind", choices=["texture", "hdri", "model"], default="texture")
    sp_af.add_argument("--res", default="2k")
    sp_af.set_defaults(func=cmd_assets)

    sp_exp = sub.add_parser("export", help="Auto-export a .blend scene to .blend, .glb, .fbx, both, or all")
    sp_exp.add_argument("blend", help="Path to source .blend file")
    sp_exp.add_argument("--format", choices=["blend", "glb", "fbx", "both", "all"], default="all")
    sp_exp.add_argument("--out", default=None, help="Output directory (defaults to next to .blend)")
    sp_exp.add_argument("--name", default=None, help="Output filename stem")
    sp_exp.add_argument("--no-unity-colors", action="store_true", help="Skip procedural Base Color baking")
    sp_exp.add_argument("--blender", default=None, help="Override Blender executable path")
    sp_exp.add_argument("--watch", action="store_true", help="Watch .blend and auto-export on Ctrl+S")
    sp_exp.add_argument("--interval", type=float, default=1.0, help="Polling interval in seconds for --watch")
    sp_exp.set_defaults(func=cmd_export)

    sp_diff = sub.add_parser("diff", help="Visual regression diff between two rendered images")
    sp_diff.add_argument("old", help="Baseline image path")
    sp_diff.add_argument("new", help="Candidate image path")
    sp_diff.add_argument("--threshold", type=float, default=0.02, help="Max allowed changed pixel ratio (default 0.02)")
    sp_diff.add_argument("--tolerance", type=int, default=12, help="Per-channel u8 diff tolerance (default 12)")
    sp_diff.add_argument("--out", default=None, help="Optional path to write amplified diff PNG")
    sp_diff.set_defaults(func=cmd_diff)

    sp_ins = sub.add_parser("inspect", help="Inspect a .glb, .json spec, or binary asset against budgets")
    sp_ins.add_argument("target", help="Path to .glb, .json, or asset file")
    sp_ins.add_argument("--max-tris", type=int, default=100_000)
    sp_ins.add_argument("--max-mb", type=float, default=25.0)
    sp_ins.set_defaults(func=cmd_inspect)

    sp_rep = sub.add_parser("replay", help="Validate or run a deterministic seeded replay spec")
    sp_rep.add_argument("replay_action", choices=["validate", "run"])
    sp_rep.add_argument("file", help="Path to replay JSON spec")
    sp_rep.set_defaults(func=cmd_replay)

    sp_bat = sub.add_parser("batch", help="Run parallel inspect/replay/taste jobs from a manifest JSON")
    sp_bat.add_argument("manifest", help="Path to batch manifest JSON")
    sp_bat.add_argument("--workers", type=int, default=4)
    sp_bat.set_defaults(func=cmd_batch)

    sp_shot = sub.add_parser("shot")
    sp_shot.add_argument("scene")
    sp_shot.add_argument("--view", choices=["top", "player"], default="top")
    sp_shot.set_defaults(func=cmd_shot)

    sp_build = sub.add_parser("build")
    sp_build.add_argument("--target", default="win64")
    sp_build.set_defaults(func=cmd_build)

    sp_log = sub.add_parser("log")
    sp_log.add_argument("--file", default=None)
    sp_log.add_argument("--grep", default=None)
    sp_log.add_argument("--limit", type=int, default=50)
    sp_log.set_defaults(func=cmd_log)

    sub.add_parser("mcp").set_defaults(func=cmd_mcp)
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
