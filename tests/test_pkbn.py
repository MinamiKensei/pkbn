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
    assert {"minamikensei", "pmc-anime-kingdom", "modern-nordic-timber", "dark-fantasy-fog", "warm-japandi-interior"}.issubset(presets.keys())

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
    res_good = audit_pipe_text(good_pipe, preset_name="pmc-anime-kingdom")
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

