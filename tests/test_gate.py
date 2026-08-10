import json
from pathlib import Path
import pytest
from kage import runtime, gate
from kage.config import Config

@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime, "config", Config(tmp_path))
    return tmp_path

def test_two_pass_gate_rejects_interactive_kwarg(home):
    """Cycle 56: interactive= was dead, unused API surface, deleted. Must now raise TypeError."""
    with pytest.raises(TypeError):
        gate.two_pass_gate("some text", interactive=True)

def test_add_and_load_allowlist(home):
    gate.add_allow("PUBLIC", "octocat@github.test")
    allowlist = gate.load_allowlist()["values"]
    assert len(allowlist) == 1
    assert gate.allowlist_values() == {"octocat@github.test"}

def test_allowlist_normalizes(home):
    gate.add_allow("PUBLIC", "Octocat@GitHub.TEST")
    assert "octocat@github.test" in gate.allowlist_values()

def test_remove_allow(home):
    gate.add_allow("PUBLIC", "octocat@github.test")
    allowlist = gate.load_allowlist()["values"]
    id_to_remove = allowlist[0]["id"]
    assert gate.remove_allow(id_to_remove) is True
    assert gate.allowlist_values() == set()
    assert gate.remove_allow("nope") is False

def test_append_and_load_queue(home):
    gate.append_queue({"value": "a@b.test"})
    gate.append_queue({"value": "c@d.test"})
    queue = gate.load_queue()
    assert len(queue) == 2
    assert gate.queue_values() == {"a@b.test", "c@d.test"}

def test_load_queue_skips_malformed(home):
    queue_file = home / "privacy_queue.jsonl"
    queue_file.write_text(json.dumps({"value": "a@b.test"}) + "\nnot json{{{ \n" + json.dumps({"value": "c@d.test"}))
    queue = gate.load_queue()
    assert len(queue) == 2
    assert queue[0]["value"] == "a@b.test"
    assert queue[1]["value"] == "c@d.test"

def test_load_queue_missing_file(home):
    queue = gate.load_queue()
    assert queue == []

def test_vault_value_masked_no_label_leak(home):
    vault_file = home / "sensitive.json"
    vault_file.write_text(json.dumps({"patterns": [{"label": "burner", "pattern": "evil@burner\\.test"}]}))
    masked, _ = gate.two_pass_gate("contact evil@burner.test")
    assert "evil@burner.test" not in masked
    assert "burner" not in masked.lower()
    assert "[REDACTED_1]" in masked

def test_new_hit_redacted_and_queued(home):
    masked, _ = gate.two_pass_gate("email new@person.test")
    assert "new@person.test" not in masked
    queue = gate.load_queue()
    assert len(queue) == 1
    assert queue[0]["value"] == "new@person.test"
    assert queue[0]["type"] == "EMAIL"
    assert queue[0]["status"] == "pending"

def test_allowlisted_value_kept_cleartext(home):
    gate.add_allow("P", "keep@public.test")
    masked, _ = gate.two_pass_gate("reach keep@public.test")
    assert "keep@public.test" in masked
    assert gate.load_queue() == []

def test_un_allowlistable_never_queued(home):
    masked, _ = gate.two_pass_gate("key AKIAIOSFODNN7EXAMPLE")
    assert "AKIAIOSFODNN7EXAMPLE" not in masked
    assert gate.load_queue() == []

def test_dedup_same_value_one_entry(home):
    masked, _ = gate.two_pass_gate("a@dup.test")
    masked, _ = gate.two_pass_gate("a@dup.test")
    queue = gate.load_queue()
    assert len(queue) == 1

def test_returns_mapping_for_restore(home):
    masked, mapping = gate.two_pass_gate("hi bob@x.test")
    assert any(key in mapping for key in mapping if mapping[key] == "bob@x.test")
    from kage.redact import restore
    restored = restore(masked, mapping)
    assert "bob@x.test" in restored


def test_vault_queue_entry_success(home, monkeypatch):
    from kage import sensitive
    (home / ".kage").mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    gate.append_queue({"id": "abc123", "value": "leaked@example.test", "type": "EMAIL", "status": "pending"})
    result = gate.vault_queue_entry("abc123")
    assert result == {"ok": True, "id": "abc123", "label": "review-email"}
    queue = gate.load_queue()
    assert queue[0]["status"] == "vaulted"
    vault = sensitive.load_vault()
    assert any(entry["label"] == "review-email" for entry in vault["patterns"])


def test_vault_queue_entry_no_matching_id(home):
    gate.append_queue({"id": "abc123", "value": "x@y.test", "type": "EMAIL", "status": "pending"})
    result = gate.vault_queue_entry("doesnotexist")
    assert result == {"ok": False, "error": "no pending entry with that id"}


def test_vault_queue_entry_already_vaulted_not_matched(home):
    gate.append_queue({"id": "abc123", "value": "x@y.test", "type": "EMAIL", "status": "vaulted"})
    result = gate.vault_queue_entry("abc123")
    assert result == {"ok": False, "error": "no pending entry with that id"}


def test_skip_queue_entry_success(home):
    gate.append_queue({"id": "def456", "value": "z@w.test", "type": "PHONE", "status": "pending"})
    result = gate.skip_queue_entry("def456")
    assert result == {"ok": True, "id": "def456"}
    queue = gate.load_queue()
    assert queue[0]["status"] == "skipped"


def test_skip_queue_entry_no_matching_id(home):
    gate.append_queue({"id": "def456", "value": "z@w.test", "type": "PHONE", "status": "pending"})
    result = gate.skip_queue_entry("doesnotexist")
    assert result == {"ok": False, "error": "no pending entry with that id"}


def test_load_queue_backfills_stable_id_for_legacy_entries(home):
    gate.append_queue({"value": "old@x.test", "type": "EMAIL", "status": "pending", "ts": "2026-07-01T10:00:00"})
    first = gate.load_queue()
    assert first[0].get("id")
    second = gate.load_queue()
    assert second[0]["id"] == first[0]["id"]
    result = gate.skip_queue_entry(first[0]["id"])
    assert result["ok"] is True
    assert gate.load_queue()[0]["status"] == "skipped"


def test_vault_and_skip_concurrent_different_ids_both_persist(home, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: home)
    (home / ".kage").mkdir()
    gate.append_queue({"id": "vault-id", "value": "a@b.test", "type": "EMAIL", "status": "pending"})
    gate.append_queue({"id": "skip-id", "value": "c@d.test", "type": "PHONE", "status": "pending"})
    import threading
    barrier = threading.Barrier(2)
    results = []
    def vault_task():
        barrier.wait()
        res = gate.vault_queue_entry("vault-id")
        results.append(res)
    def skip_task():
        barrier.wait()
        res = gate.skip_queue_entry("skip-id")
        results.append(res)
    t1 = threading.Thread(target=vault_task)
    t2 = threading.Thread(target=skip_task)
    t1.start()
    t2.start()
    t1.join(timeout=10)
    t2.join(timeout=10)
    assert all(r["ok"] for r in results)
    queue = gate.load_queue()
    vault_entry = next((e for e in queue if e["id"] == "vault-id"), None)
    skip_entry = next((e for e in queue if e["id"] == "skip-id"), None)
    assert vault_entry["status"] == "vaulted"
    assert skip_entry["status"] == "skipped"
