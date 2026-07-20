from __future__ import annotations

import json
from pathlib import Path

import pytest

from kage import launcher, runtime
from kage.config import Config


@pytest.fixture
def launcher_env(monkeypatch, tmp_path):
    kage_home = tmp_path / ".kage"
    kage_home.mkdir()
    monkeypatch.setattr(runtime, "config", Config(kage_home))
    monkeypatch.setattr(launcher, "ANTIGRAVITY_USER_DIR", tmp_path / "AntigravityUser")
    return kage_home


def test_load_registry_defaults_when_missing(launcher_env):
    result = launcher.load_registry()
    assert result == {"workspaces": {}, "profiles": {}}


def test_load_registry_raises_on_corrupt_json(launcher_env):
    registry_path = launcher_env / "launcher.json"
    registry_path.write_text("{not valid json")
    with pytest.raises(RuntimeError):
        launcher.load_registry()


def test_save_registry_round_trips(launcher_env):
    launcher.save_registry({"workspaces": {"a": 1}, "profiles": {}})
    result = launcher.load_registry()
    assert result == {"workspaces": {"a": 1}, "profiles": {}}


def test_read_kage_marker_missing_returns_empty(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    result = launcher._read_kage_marker(folder)
    assert result == {}


def test_read_kage_marker_parses_both_lines(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    marker_path = folder / ".kage"
    marker_path.write_text("identity=school\nproject=algorithms\n")
    result = launcher._read_kage_marker(folder)
    assert result == {"identity": "school", "project": "algorithms"}


def test_read_kage_marker_ignores_unrelated_lines(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    marker_path = folder / ".kage"
    marker_path.write_text("# a comment\nproject=widgets\n")
    result = launcher._read_kage_marker(folder)
    assert result == {"project": "widgets"}


def test_resolve_workspace_explicit_flags_win(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    launcher.save_registry({"workspaces": {str(folder): {"identity": "school", "project": "old"}}, "profiles": {}})
    result = launcher.resolve_workspace(folder, "personal", "new", confirm_rebind=lambda msg: True)
    assert result == ("personal", "new")
    registry = launcher.load_registry()
    assert registry["workspaces"][str(folder)] == {"identity": "personal", "project": "new"}


def test_resolve_workspace_registry_reused_when_no_flags(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    launcher.save_registry({"workspaces": {str(folder): {"identity": "personal", "project": "kage"}}, "profiles": {}})
    result = launcher.resolve_workspace(folder, None, None)
    assert result == ("personal", "kage")


def test_resolve_workspace_marker_used_when_no_registry(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    marker_path = folder / ".kage"
    marker_path.write_text("identity=school\nproject=algorithms\n")
    result = launcher.resolve_workspace(folder, None, None)
    assert result == ("school", "algorithms")


def test_resolve_workspace_explicit_identity_still_uses_marker_for_project(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    marker_path = folder / ".kage"
    marker_path.write_text("project=algorithms\n")
    result = launcher.resolve_workspace(folder, "school", None)
    assert result == ("school", "algorithms")


def test_resolve_workspace_prompts_when_fully_unresolved(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    result = launcher.resolve_workspace(folder, None, None, prompt_identity_project=lambda: ("personal", "kage"))
    assert result == ("personal", "kage")
    registry = launcher.load_registry()
    assert registry["workspaces"][str(folder)] == {"identity": "personal", "project": "kage"}


def test_resolve_workspace_rebind_declined_raises(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    launcher.save_registry({"workspaces": {str(folder): {"identity": "school", "project": "algorithms"}}, "profiles": {}})
    with pytest.raises(RuntimeError):
        launcher.resolve_workspace(folder, "personal", None, confirm_rebind=lambda msg: False)
    registry = launcher.load_registry()
    assert registry["workspaces"][str(folder)] == {"identity": "school", "project": "algorithms"}


def test_resolve_workspace_rebind_accepted_updates_registry(launcher_env, tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    launcher.save_registry({"workspaces": {str(folder): {"identity": "school", "project": "algorithms"}}, "profiles": {}})
    result = launcher.resolve_workspace(folder, "personal", None, confirm_rebind=lambda msg: True)
    assert result == ("personal", "algorithms")
    registry = launcher.load_registry()
    assert registry["workspaces"][str(folder)] == {"identity": "personal", "project": "algorithms"}


def test_resolve_profile_reuses_existing_when_dir_present(launcher_env, tmp_path, monkeypatch):
    antigravity_dir = tmp_path / "AntigravityUser" / "profiles" / "abc123"
    antigravity_dir.mkdir(parents=True)
    launcher.save_registry({"workspaces": {}, "profiles": {"kage.personal.kage": {"antigravity_hash": "abc123", "created": "2026-01-01"}}})
    def _should_not_be_called(*a, **k):
        raise AssertionError("should not be called")
    monkeypatch.setattr(launcher.subprocess, "run", _should_not_be_called)
    result = launcher.resolve_profile("personal", "kage")
    assert result == ("kage.personal.kage", "abc123", False)

def test_resolve_profile_recreates_when_hash_dir_stale(launcher_env, tmp_path, monkeypatch):
    launcher.save_registry({"workspaces": {}, "profiles": {"kage.personal.kage": {"antigravity_hash": "stale999", "created": "2026-01-01"}}})
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "_read_storage_profiles", lambda: [{"location": "fresh111", "name": "kage.personal.kage"}])
    result = launcher.resolve_profile("personal", "kage")
    assert result == ("kage.personal.kage", "fresh111", True)

def test_resolve_profile_creation_happy_path(launcher_env, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(launcher, "_read_storage_profiles", lambda: [{"location": "newhash1", "name": "kage.school.algorithms"}])
    result = launcher.resolve_profile("school", "algorithms")
    assert result == ("kage.school.algorithms", "newhash1", True)
    assert launcher.load_registry()["profiles"]["kage.school.algorithms"]["antigravity_hash"] == "newhash1"
    assert "kage.school.algorithms" in calls[0][0]

def test_resolve_profile_timeout_raises(launcher_env, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "_read_storage_profiles", lambda: [])
    monkeypatch.setattr(launcher, "PROFILE_CREATE_TIMEOUT_S", 0.2)
    monkeypatch.setattr(launcher, "PROFILE_POLL_INTERVAL_S", 0.05)
    with pytest.raises(RuntimeError):
        launcher.resolve_profile("personal", "x")

def test_preseed_profile_settings_writes_expected_keys(launcher_env, tmp_path):
    launcher.preseed_profile_settings("hash42", "personal", "kage")
    settings_path = tmp_path / "AntigravityUser" / "profiles" / "hash42" / "settings.json"
    with open(settings_path, "r") as f:
        settings = json.load(f)
    assert settings["security.workspace.trust.enabled"] is False
    assert settings["mcp.servers"]["kage"]["command"] == "uv"
    assert settings["mcp.servers"]["kage"]["args"][-4:] == ["--identity", "personal", "--project", "kage"]


def test_write_repo_mcp_json_creates_new_file(launcher_env, tmp_path):
    launcher.write_repo_mcp_json(tmp_path, "personal", "kage")
    with open(tmp_path / ".mcp.json") as f:
        data = json.load(f)
    assert data["mcpServers"]["kage"]["command"] == "uv"

def test_write_repo_mcp_json_preserves_other_servers(launcher_env, tmp_path):
    with open(tmp_path / ".mcp.json", "w") as f:
        json.dump({"mcpServers": {"other-tool": {"command": "foo"}}}, f)
    launcher.write_repo_mcp_json(tmp_path, "personal", "kage")
    with open(tmp_path / ".mcp.json") as f:
        data = json.load(f)
    assert data["mcpServers"]["other-tool"]["command"] == "foo"
    assert data["mcpServers"]["kage"]["command"] == "uv"

def test_write_repo_mcp_json_differing_entry_declines(launcher_env, tmp_path):
    with open(tmp_path / ".mcp.json", "w") as f:
        json.dump({"mcpServers": {"kage": {"type": "stdio", "command": "something-else", "args": []}}}, f)
    launcher.write_repo_mcp_json(tmp_path, "personal", "kage", confirm_overwrite=lambda msg: False)
    with open(tmp_path / ".mcp.json") as f:
        data = json.load(f)
    assert data["mcpServers"]["kage"]["command"] == "something-else"

def test_write_repo_mcp_json_differing_entry_accepts(launcher_env, tmp_path):
    with open(tmp_path / ".mcp.json", "w") as f:
        json.dump({"mcpServers": {"kage": {"type": "stdio", "command": "something-else", "args": []}}}, f)
    launcher.write_repo_mcp_json(tmp_path, "personal", "kage", confirm_overwrite=lambda msg: True)
    with open(tmp_path / ".mcp.json") as f:
        data = json.load(f)
    assert data["mcpServers"]["kage"]["command"] == "uv"

def test_launch_workspace_calls_subprocess_with_profile_and_folder(launcher_env, tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: calls.append(a))
    launcher.launch_workspace("kage.personal.kage", tmp_path)
    assert "kage.personal.kage" in calls[0][0]
    assert str(tmp_path) in calls[0][0]

def test_run_preseeds_only_on_fresh_profile_creation(launcher_env, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "resolve_workspace", lambda *a, **k: ("personal", "kage"))
    monkeypatch.setattr(launcher, "resolve_profile", lambda *a, **k: ("kage.personal.kage", "hash1", True))
    preseed_calls = []
    monkeypatch.setattr(launcher, "preseed_profile_settings", lambda *a, **k: preseed_calls.append(a))
    monkeypatch.setattr(launcher, "write_repo_mcp_json", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "launch_workspace", lambda *a, **k: None)
    launcher.run(tmp_path, None, None)
    assert len(preseed_calls) == 1

def test_run_skips_preseed_when_profile_reused(launcher_env, tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "resolve_workspace", lambda *a, **k: ("personal", "kage"))
    monkeypatch.setattr(launcher, "resolve_profile", lambda *a, **k: ("kage.personal.kage", "hash1", False))
    preseed_calls = []
    monkeypatch.setattr(launcher, "preseed_profile_settings", lambda *a, **k: preseed_calls.append(a))
    monkeypatch.setattr(launcher, "write_repo_mcp_json", lambda *a, **k: None)
    monkeypatch.setattr(launcher, "launch_workspace", lambda *a, **k: None)
    launcher.run(tmp_path, None, None)
    assert len(preseed_calls) == 0


def test_write_repo_mcp_json_corrupt_existing_file_raises_runtime_error(launcher_env, tmp_path):
    (tmp_path / ".mcp.json").write_text("{not valid json")
    with pytest.raises(RuntimeError):
        launcher.write_repo_mcp_json(tmp_path, "personal", "kage")
