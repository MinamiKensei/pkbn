from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from pkbn.config import init_config, load_config
from pkbn.guard import check_paths, install_pre_commit_hook
from pkbn.indexer import build_index
from pkbn.mcp_server import handle_request
from pkbn.report import MAX_ERRORS, Report
from pkbn.unity import parse_compiler_log, parse_nunit_xml
from pkbn.validators import find_missing_scripts, validate_greybox, validate_house, validate_spell


def test_config_and_boundaries(tmp_path: Path) -> None:
    cfg_path = init_config(tmp_path, unity_version="6000.7")
    assert cfg_path.is_file()
    cfg = load_config(tmp_path)
    assert cfg.unity_version == "6000.7"
    assert cfg.is_protected("Assets/Game/Gameplay/Player.cs")
    assert cfg.is_protected("Assets/Game/Rules/SpellRules.asset")
    assert not cfg.is_writable("Assets/Game/Gameplay/Player.cs")
    assert cfg.is_writable("Assets/_AI/Spells/SP_Fire_01.json")
    assert cfg.is_writable("Assets/_Greybox/GB_VuongQuoc.json")
    with pytest.raises(PermissionError):
        cfg.assert_writable("Assets/Game/Monsters/Slime.cs")
    with pytest.raises(PermissionError):
        cfg.assert_writable("Assets/RandomFolder/File.cs")


def test_report_caps_errors() -> None:
    rep = Report("compile")
    for i in range(MAX_ERRORS + 5):
        rep.add_error(f"err {i}", code="CS0103")
    d = rep.to_dict()
    assert d["ok"] is False
    assert len(d["errors"]) == MAX_ERRORS
    assert d["errors_truncated"] == 5


def test_parse_compiler_log() -> None:
    sample = """
Assets/Scripts/Spells/Fireball.cs(12,9): error CS0103: The name 'damge' does not exist
Assets/Scripts/Spells/Fireball.cs(12,9): error CS0103: The name 'damge' does not exist
Assets/Scripts/Spells/Ice.cs(4,1): warning CS0219: The variable 'x' is assigned but never used
Assets/Scripts/Spells/Wind.cs(22,5): error CS1002: ; expected
"""
    errors, warnings = parse_compiler_log(sample)
    assert len(errors) == 2
    assert warnings == 1
    assert errors[0]["code"] == "CS0103"
    assert errors[0]["line"] == 12


def test_parse_nunit_xml(tmp_path: Path) -> None:
    xml = """<?xml version="1.0" encoding="utf-8"?>
<test-run total="2" passed="1" failed="1" skipped="0">
  <test-case name="PassTest" fullname="PMC.Tests.PassTest" result="Passed" />
  <test-case name="FailTest" fullname="PMC.Tests.FailTest" result="Failed">
    <failure><message>Expected 5 but was 3</message></failure>
  </test-case>
</test-run>"""
    p = tmp_path / "results.xml"
    p.write_text(xml, encoding="utf-8")
    summary = parse_nunit_xml(p)
    assert summary["total"] == 2
    assert summary["passed"] == 1
    assert summary["failed"] == 1
    assert summary["failures"][0]["test"] == "PMC.Tests.FailTest"


def test_validators_and_indexer(tmp_path: Path) -> None:
    init_config(tmp_path)
    cfg = load_config(tmp_path)
    good_spell = {
        "id": "SP_Fire_03",
        "name": "Hoa Lien Hoan",
        "element": "fire",
        "rarity": "Epic",
        "kind": "projectile",
        "mana": 30,
        "cooldown": 6,
        "damage": 45,
    }
    assert validate_spell(cfg, good_spell) == []
    bad_spell = dict(good_spell, damage=999)
    assert len(validate_spell(cfg, bad_spell)) == 1

    assert validate_house({"id": "H1", "kit": "timber", "footprint": [8, 6], "floors": 2, "roof": "gable"}) == []
    assert len(validate_house({"id": "H1"})) >= 3

    assert validate_greybox({"scene": "GB_Test", "ground": {"size": [100, 100]}, "blocks": [{"id": "B", "pos": [0, 0, 0], "size": [1, 1, 1]}]}) == []

    # Fake Assets layout
    (tmp_path / "Assets" / "_AI" / "Spells").mkdir(parents=True)
    (tmp_path / "Assets" / "_PMC" / "Scenes").mkdir(parents=True)
    (tmp_path / "Assets" / "_PMC" / "Scenes" / "Kingdom.unity").write_text(
        "m_Script: {fileID: 11500000, guid: 00000000000000000000000000000000, type: 3}\n",
        encoding="utf-8",
    )
    (tmp_path / "Assets" / "_PMC" / "Scenes" / "Kingdom.unity.meta").write_text(
        "guid: 11111111111111111111111111111111\n", encoding="utf-8"
    )
    idx = build_index(tmp_path)
    assert idx["counts"]["scenes"] == 1
    missing = find_missing_scripts(tmp_path)
    assert len(missing) == 1


def test_guard_and_hook(tmp_path: Path) -> None:
    init_config(tmp_path)
    cfg = load_config(tmp_path)
    res = check_paths(cfg, ["Assets/Game/Gameplay/A.cs", "Assets/_AI/Spells/S.json"])
    assert res["ok"] is False
    assert res["protected_violations"] == ["Assets/Game/Gameplay/A.cs"]

    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    hook = install_pre_commit_hook(tmp_path)
    assert hook.is_file()


def test_cli_spell_new_and_mcp(tmp_path: Path) -> None:
    init_config(tmp_path)
    spell_file = tmp_path / "spell.json"
    spell_file.write_text(
        json.dumps(
            {
                "id": "SP_Fire_01",
                "name": "Fireball",
                "element": "fire",
                "rarity": "Common",
                "kind": "projectile",
                "mana": 10,
                "cooldown": 1,
                "damage": 20,
            }
        ),
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, "-m", "pkbn", "--project", str(tmp_path), "spell", "new", str(spell_file)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    out = json.loads(proc.stdout)
    assert out["ok"] is True
    assert (tmp_path / "Assets" / "_AI" / "Spells" / "SP_Fire_01.json").is_file()

    init_resp = handle_request({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None and init_resp["result"]["serverInfo"]["name"] == "pkbn"
    tools_resp = handle_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert tools_resp is not None and len(tools_resp["result"]["tools"]) >= 12


def test_taste_linter_and_presets(tmp_path: Path) -> None:
    from pkbn.taste import audit_json_spec, audit_pipe_text, init_profile, list_presets

    presets = list_presets(tmp_path)
    assert {"minamikensei", "modern-nordic-timber", "dark-fantasy-fog", "warm-japandi-interior"}.issubset(presets.keys())

    # Test per-user/project custom "gu" profile creation & override
    custom_p = init_profile("my-custom-gu", base="minamikensei", project_root=tmp_path, global_user=False)
    assert custom_p.is_file()
    presets_after = list_presets(tmp_path)
    assert presets_after["my-custom-gu"]["_scope"] == "project"

    bad_pipe = 'box(4,4,4) | mat(color="#ffffff")\nplanter = cone(0.5,0.05,1.0)\n'
    res_bad = audit_pipe_text(bad_pipe, preset_name="modern-nordic-timber")
    assert res_bad["score"] < 70
    rules_hit = {i["rule"] for i in res_bad["issues"]}
    assert "no_pure_bw" in rules_hit
    assert "edge_softness" in rules_hit
    assert "anti_cone_foliage" in rules_hit

    good_pipe = (
        'wall = box(6,4,3) | cut(box(1,1,2)) | mat(color="#DDD7C7", roughness=0.82, shader="noise", dirt=0.14)\n'
        'glass = box(1,0.05,2) | mat(color="#D7EBF5", roughness=0.02, transmission=0.80, ior=1.50)\n'
        'light("sun", dir=(-0.5,-0.6,-0.8), power=5, color="#fff3dc")\n'
        'light("area", at=(-8,-9,8), look=(0,0,2), power=500, size=4, color="#d2e4ff")\n'
        'render(size=(960,540), spp=36, round=0.02)\n'
    )
    res_good = audit_pipe_text(good_pipe, preset_name="modern-nordic-timber")
    assert res_good["score"] >= 95
    assert res_good["grade"] == "A+"

    j_res = audit_json_spec({"blocks": [{"size": [4, 4, 4]}, {"size": [4, 4, 4]}, {"size": [4, 4, 4]}]})
    assert j_res["score"] < 85


def test_export_cli_and_validation(tmp_path: Path) -> None:
    from pkbn.export import export_blend

    with pytest.raises(ValueError):
        export_blend(tmp_path / "missing.blend", fmt="obj")
    with pytest.raises(FileNotFoundError):
        export_blend(tmp_path / "missing.blend", fmt="glb")

    proc = subprocess.run(
        [sys.executable, "-m", "pkbn", "export", "--help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "--format" in proc.stdout
    assert "all" in proc.stdout
    assert "blend" in proc.stdout


def test_inspect_glb_and_json(tmp_path: Path) -> None:
    import struct
    from pkbn.inspect import inspect_target

    gltf_json = json.dumps(
        {
            "asset": {"version": "2.0"},
            "nodes": [{"mesh": 0}],
            "meshes": [{"primitives": [{"indices": 0}]}],
            "accessors": [{"count": 12}],
            "materials": [{}],
        }
    ).encode("utf-8")
    pad = (-len(gltf_json)) % 4
    gltf_json += b" " * pad
    total_len = 12 + 8 + len(gltf_json)
    glb_bytes = struct.pack("<III", 0x46546C67, 2, total_len) + struct.pack("<II", len(gltf_json), 0x4E4F534A) + gltf_json
    glb = tmp_path / "mini.glb"
    glb.write_bytes(glb_bytes)

    res = inspect_target(glb, max_tris=10, max_mb=1.0)
    assert res["ok_budget"] is True
    assert res["info"]["kind"] == "glb"
    assert res["info"]["triangles"] == 4
    assert res["info"]["meshes"] == 1

    over = inspect_target(glb, max_tris=2, max_mb=1.0)
    assert over["ok_budget"] is False
    assert over["hints"]

    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"a": 1, "b": 2}), encoding="utf-8")
    sres = inspect_target(spec)
    assert sres["ok_budget"] is True
    assert sres["info"]["kind"] == "json_spec"
    assert sres["info"]["keys"] == ["a", "b"]


def test_replay_determinism_and_asserts(tmp_path: Path) -> None:
    from pkbn.replay import run_replay, validate_replay

    assert len(validate_replay({})) == 5
    spec = {
        "name": "mana_and_rng",
        "seed": 42,
        "initial": {"mana": 100},
        "actions": [
            {"op": "sub", "key": "mana", "value": 4},
            {"op": "sub", "key": "mana", "value": 28},
            {"op": "rand_add", "key": "mana", "range": [0, 5]},
            {"op": "clamp", "key": "mana", "min": 0, "max": 100},
        ],
        "asserts": [
            {"key": "mana", "cmp": "gte", "expected": 68},
            {"key": "mana", "cmp": "lte", "expected": 73},
        ],
    }
    r1 = run_replay(spec)
    r2 = run_replay(spec)
    assert r1["ok"] is True
    assert r1["final_state"]["mana"] == r2["final_state"]["mana"]

    bad_spec = dict(spec, asserts=[{"key": "mana", "cmp": "eq", "expected": 999}])
    assert run_replay(bad_spec)["ok"] is False


def test_batch_parallel_runner(tmp_path: Path) -> None:
    from pkbn.batch import run_batch

    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"blocks": []}), encoding="utf-8")
    rep = tmp_path / "replay.json"
    rep.write_text(
        json.dumps(
            {
                "name": "quick",
                "seed": 7,
                "initial": {"hp": 10},
                "actions": [{"op": "add", "key": "hp", "value": 5}],
                "asserts": [{"key": "hp", "cmp": "eq", "expected": 15}],
            }
        ),
        encoding="utf-8",
    )
    manifest = tmp_path / "batch.json"
    manifest.write_text(
        json.dumps(
            {
                "jobs": [
                    {"name": "ins_spec", "kind": "inspect", "target": "spec.json"},
                    {"name": "rep_quick", "kind": "replay", "target": "replay.json"},
                ]
            }
        ),
        encoding="utf-8",
    )
    res = run_batch(manifest, workers=2)
    assert res["ok"] is True
    assert res["passed"] == 2
    assert res["failed"] == 0


def test_diff_images_and_mcp_wrappers(tmp_path: Path) -> None:
    from PIL import Image, ImageDraw
    from pkbn.diff import diff_images
    from pkbn.mcp_server import TOOLS, _build_cli_args

    img_a = tmp_path / "a.png"
    img_b = tmp_path / "b.png"
    diff_out = tmp_path / "diff.png"

    a = Image.new("RGB", (64, 64), (30, 40, 50))
    b = a.copy()
    a.save(img_a)
    b.save(img_b)

    same = diff_images(img_a, img_b, threshold=0.01)
    assert same["passed"] is True
    assert same["changed_ratio"] == 0.0

    draw = ImageDraw.Draw(b)
    draw.rectangle([0, 0, 31, 31], fill=(240, 220, 180))
    b.save(img_b)

    changed = diff_images(img_a, img_b, threshold=0.05, out_path=diff_out)
    assert changed["passed"] is False
    assert changed["changed_ratio"] > 0.2
    assert diff_out.is_file()

    names = {t["name"] for t in TOOLS}
    assert {"pkbn_inspect", "pkbn_replay", "pkbn_batch", "pkbn_export", "pkbn_diff"}.issubset(names)
    assert "inspect" in _build_cli_args("pkbn_inspect", {"target": "x.glb", "max_tris": 5000}, None)
    assert "--fix" in _build_cli_args("pkbn_doctor", {"fix": True}, None)


def test_doctor_fix_creates_missing_items(tmp_path: Path) -> None:
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / "Assets").mkdir()
    proc = subprocess.run(
        [sys.executable, "-m", "pkbn", "--project", str(tmp_path), "doctor", "--fix"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    out = json.loads(proc.stdout)
    assert (tmp_path / "pkbn.toml").is_file()
    assert (tmp_path / ".git" / "hooks" / "pre-commit").is_file()
    assert (tmp_path / "Assets" / "_AI" / "Spells").is_dir()
    assert "fixed" in out


def test_scan_unity_assets(tmp_path: Path) -> None:
    from pkbn.assets import scan_unity_assets

    (tmp_path / "Assets" / "VFX").mkdir(parents=True)
    (tmp_path / "Assets" / "VFX" / "Fire.prefab").write_text("prefab", encoding="utf-8")
    (tmp_path / "Assets" / "VFX" / "Flame_8x8.png").write_bytes(b"png")
    (tmp_path / "Assets" / "VFX" / "Beam.shader").write_text("shader", encoding="utf-8")
    res = scan_unity_assets(tmp_path, max_per_kind=10)
    assert res["ok"] is True
    assert res["counts"]["prefabs"] == 1
    assert res["counts"]["textures"] == 1
    assert res["counts"]["shaders"] == 1
    assert res["total"] == 3






def _write_glb(path: Path, gltf: dict) -> Path:
    import struct

    body = json.dumps(gltf).encode("utf-8")
    body += b" " * ((-len(body)) % 4)
    path.write_bytes(
        struct.pack("<III", 0x46546C67, 2, 20 + len(body)) + struct.pack("<II", len(body), 0x4E4F534A) + body
    )
    return path


def _run_cli(capsys: pytest.CaptureFixture[str], project: Path, *argv: str) -> tuple[int, dict]:
    from pkbn import cli

    capsys.readouterr()
    rc = cli.main(["--project", str(project), *argv])
    return rc, json.loads(capsys.readouterr().out)


def _fake_unity(monkeypatch: pytest.MonkeyPatch, project: Path, rc: int, results_xml: str | None = None) -> list[list[str]]:
    """Stand in for the Unity process: records its args, optionally writes NUnit XML, returns `rc`."""
    from pkbn import cli

    calls: list[list[str]] = []

    def run(_cfg, args, *, log_name, **_kw):
        calls.append(args)
        log = project / "Logs" / "ai" / log_name
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("", encoding="utf-8")
        if results_xml is not None:
            Path(args[args.index("-testResults") + 1]).write_text(results_xml, encoding="utf-8")
        return rc, log

    monkeypatch.setattr(cli, "run_batchmode", run)
    monkeypatch.setattr(cli, "send_live_command", lambda *_a, **_k: None)
    return calls


def test_inspect_glb_counts_triangles_per_node_instance(tmp_path: Path) -> None:
    from pkbn.inspect import inspect_glb

    glb = _write_glb(
        tmp_path / "instanced.glb",
        {
            "asset": {"version": "2.0"},
            # mesh 0 (4 tris) placed three times, mesh 1 (10 tris) once, mesh 2 never.
            "nodes": [{"mesh": 0}, {"mesh": 0}, {"mesh": 0}, {"mesh": 1}, {}],
            "meshes": [{"primitives": [{"indices": i}]} for i in range(3)],
            "accessors": [{"count": 12}, {"count": 30}, {"count": 300}],
        },
    )
    assert inspect_glb(glb)["triangles"] == 3 * 4 + 10


PASSING_XML = '<test-run total="2" passed="2" failed="0" skipped="0" />'


@pytest.mark.parametrize(
    ("unity_rc", "xml", "expected_rc"),
    [
        (0, PASSING_XML, 0),
        (0, None, 1),
        (0, '<test-run total="0" passed="0" failed="0" skipped="0" />', 1),
        (0, '<test-run total="3" passed="0" failed="0" skipped="3" />', 1),
        (3, PASSING_XML, 1),
    ],
    ids=["passing", "missing-xml", "zero-tests", "all-skipped", "bad-exit-code"],
)
def test_cmd_test_fails_unless_tests_really_ran(tmp_path, monkeypatch, capsys, unity_rc, xml, expected_rc) -> None:
    # A result file left by an earlier run must not be mistaken for this run's.
    stale = tmp_path / "Logs" / "ai" / "test-EditMode.xml"
    stale.parent.mkdir(parents=True)
    stale.write_text(PASSING_XML, encoding="utf-8")
    _fake_unity(monkeypatch, tmp_path, unity_rc, xml)

    rc, out = _run_cli(capsys, tmp_path, "test", "--mode", "EditMode")
    assert rc == expected_rc
    assert out["ok"] is (expected_rc == 0)
    assert bool(out.get("errors")) is (expected_rc != 0)


def test_cmd_compile_fails_on_nonzero_exit_without_cs_errors(tmp_path, monkeypatch, capsys) -> None:
    _fake_unity(monkeypatch, tmp_path, rc=1)
    rc, out = _run_cli(capsys, tmp_path, "compile")
    assert rc == 1
    assert out["ok"] is False
    assert out["checks"][0]["status"] == "fail"
    assert out["errors"]


def test_cmd_shot_passes_scene_and_view_to_unity(tmp_path, monkeypatch, capsys) -> None:
    scenes = tmp_path / "Assets" / "Scenes"
    (scenes / "Old").mkdir(parents=True)
    (scenes / "Kingdom.unity").touch()
    (scenes / "Old" / "Kingdom_v1.unity").touch()
    calls = _fake_unity(monkeypatch, tmp_path, rc=0)

    for name in ("Kingdom", "Assets/Scenes/Kingdom.unity"):
        rc, out = _run_cli(capsys, tmp_path, "shot", name, "--view", "player")
        assert rc == 0, out
        args = calls.pop()
        assert args[args.index("-pkbnScene") + 1] == "Assets/Scenes/Kingdom.unity"
        assert args[args.index("-pkbnView") + 1] == "player"


def test_cmd_shot_fails_when_scene_is_missing_or_ambiguous(tmp_path, monkeypatch, capsys) -> None:
    for folder in ("A", "B"):
        (tmp_path / "Assets" / folder).mkdir(parents=True)
        (tmp_path / "Assets" / folder / "Twin.unity").touch()
    calls = _fake_unity(monkeypatch, tmp_path, rc=0)

    for name in ("NoSuchScene", "Twin"):
        rc, out = _run_cli(capsys, tmp_path, "shot", name)
        assert rc == 1
        assert name in out["errors"][0]["message"]
    assert calls == []


def _doctor_check(capsys, project: Path, name: str) -> dict:
    _rc, out = _run_cli(capsys, project, "doctor")
    return next(c for c in out["checks"] if c["name"] == name)


def test_doctor_accepts_bridge_declared_in_manifest(tmp_path, capsys) -> None:
    manifest = tmp_path / "Packages" / "manifest.json"
    manifest.parent.mkdir()
    manifest.write_text('{"dependencies": {"com.pkbn.bridge": "file:../Tools/com.pkbn.bridge"}}', encoding="utf-8")
    # Declared, but the folder it points at does not exist yet.
    assert _doctor_check(capsys, tmp_path, "com_pkbn_bridge")["status"] == "warn"

    pkg = tmp_path / "Tools" / "com.pkbn.bridge"
    pkg.mkdir(parents=True)
    (pkg / "package.json").write_text("{}", encoding="utf-8")
    assert _doctor_check(capsys, tmp_path, "com_pkbn_bridge")["status"] == "pass"


def test_doctor_warns_about_missing_protected_paths(tmp_path, capsys) -> None:
    (tmp_path / "pkbn.toml").write_text('[paths]\nprotected = ["Assets/Real", "Assets/Ghost"]\n', encoding="utf-8")
    (tmp_path / "Assets" / "Real").mkdir(parents=True)
    check = _doctor_check(capsys, tmp_path, "protected_paths")
    assert check["status"] == "warn"
    assert check["value"] == ["Assets/Ghost"]

    (tmp_path / "Assets" / "Ghost").mkdir()
    assert _doctor_check(capsys, tmp_path, "protected_paths")["status"] == "pass"
