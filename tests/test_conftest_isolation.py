import pathlib

from kage import runtime, privacy, gate


def test_isolate_kage_home_redirects_config(tmp_path):
    assert runtime.config.home == tmp_path / "_autouse_kage_home"
    assert runtime.config.home != pathlib.Path.home() / ".kage"


def test_write_audit_lands_in_isolated_home(tmp_path):
    real_audit = pathlib.Path.home() / ".kage" / "audit.jsonl"
    real_audit_exists = real_audit.exists()
    real_audit_size = real_audit.stat().st_size if real_audit_exists else 0

    privacy._write_audit({"type": "test_isolation_probe"})

    assert runtime.config.audit_path == tmp_path / "_autouse_kage_home" / "audit.jsonl"
    assert (tmp_path / "_autouse_kage_home" / "audit.jsonl").exists()
    assert "test_isolation_probe" in (tmp_path / "_autouse_kage_home" / "audit.jsonl").read_text()

    assert real_audit.exists() == real_audit_exists
    if real_audit.exists():
        assert real_audit.stat().st_size == real_audit_size


def test_gate_stores_dir_follows_isolated_home(tmp_path):
    assert gate._stores_dir() == runtime.config.home
    assert gate._stores_dir() == tmp_path / "_autouse_kage_home"
