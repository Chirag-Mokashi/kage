import json
from pathlib import Path
import pytest
from kage import fm, gate, runtime
from kage.config import Config
from kage.pii import _PII_PATTERNS
from kage.redact import substitute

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


def test_name_stage_is_off_when_the_flag_is_absent(home, monkeypatch):
    calls = []
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (calls.append(text), (["Meenakshi Iyer"], None))[1])
    status = {}
    masked, mapping = gate.two_pass_gate("Meenakshi Iyer wrote in", source="t", stage_status=status)
    assert calls == []
    assert status["name_detection"] == "off"
    assert masked == "Meenakshi Iyer wrote in"


def test_longer_name_is_masked_before_a_shorter_one_inside_it(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    calls = []
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (calls.append(text), (["Iyer", "Meenakshi Iyer"], None))[1])
    status = {}
    masked, mapping = gate.two_pass_gate("Meenakshi Iyer met Iyer", source="t", stage_status=status)
    assert calls == ["Meenakshi Iyer met Iyer"]
    assert mapping["[PERSON_1]"] == "Meenakshi Iyer"
    assert "Meenakshi" not in masked
    # the ordering defect: a surname masking first leaves the given name in cleartext


def test_a_person_is_never_written_to_the_privacy_queue(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    calls = []
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (calls.append(text), (["Meenakshi Iyer"], None))[1])
    status = {}
    masked, mapping = gate.two_pass_gate("Meenakshi Iyer wrote in", source="t", stage_status=status)
    assert calls == ["Meenakshi Iyer wrote in"]
    assert "[PERSON_1]" in masked
    queue = gate.load_queue()
    assert not any(entry.get("type") == "PERSON" for entry in queue)


def test_a_raising_name_stage_degrades_instead_of_blocking(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    def fm_names(text, budget=20000, timeout=30.0):
        raise RuntimeError("fm exploded")
    monkeypatch.setattr(fm, "fm_names", fm_names)
    status = {}
    masked, mapping = gate.two_pass_gate("Meenakshi Iyer at m.iyer@example.test", source="t", stage_status=status)
    assert status["name_detection"] == "error-RuntimeError"
    assert "[EMAIL_1]" in masked


def test_a_name_found_earlier_is_still_masked_when_the_detector_fails(home, monkeypatch):
    # carry-forward is what bounds the miss rate exactly when the detector is unavailable
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: ([], "timeout"))
    status = {}
    masked, mapping = gate.two_pass_gate("Wei Zhang sent it", source="t", existing_mapping={"[PERSON_1]": "Wei Zhang"}, stage_status=status)
    assert status["name_detection"] == "timeout"
    assert "[PERSON_1]" in masked
    assert "Wei" not in masked


def test_stage_status_is_optional(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (["Meenakshi Iyer"], None))
    masked, mapping = gate.two_pass_gate("Meenakshi Iyer wrote in", source="t")
    assert "[PERSON_1]" in masked
    assert isinstance(mapping, dict)


def test_a_candidate_matching_an_existing_placeholder_is_dropped(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (["EMAIL_1"], None))
    masked, mapping = gate.two_pass_gate("write to m.iyer@example.test today", source="t")
    assert "[EMAIL_1]" in masked
    assert not any(key.startswith("[PERSON_") for key in mapping.keys())


def test_add_allow_refuses_a_person(home, monkeypatch):
    with pytest.raises(ValueError):
        gate.add_allow("PERSON", "Meenakshi Iyer")
    assert gate.allowlist_values() == set()


def test_add_allow_still_accepts_an_ordinary_label(home, monkeypatch):
    gate.add_allow("PUBLIC", "octocat@github.test")
    assert "octocat@github.test" in gate.allowlist_values()


def test_a_name_on_the_allowlist_under_another_label_is_still_masked(home, monkeypatch):
    gate.add_allow("PUBLIC", "Meenakshi Iyer")
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (["Meenakshi Iyer"], None))
    masked, mapping = gate.two_pass_gate("Meenakshi Iyer wrote in", source="t")
    assert "[PERSON_1]" in masked
    assert "Meenakshi" not in masked


def test_a_name_whose_edge_is_not_a_word_character_is_still_masked(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (["Iyer Jr.", "Iyer"], None))
    masked, mapping = gate.two_pass_gate("Iyer Jr. signed the form", source="t")
    assert mapping["[PERSON_1]"] == "Iyer Jr."
    # a trailing \b after "Jr." can never match, which would let the shorter "Iyer" partial-mask it
    assert masked == "[PERSON_1] signed the form"


def test_a_config_file_holding_a_non_object_does_not_raise(home, monkeypatch):
    (home / "config.json").write_text("[]")
    status = {}
    masked, mapping = gate.two_pass_gate("write to m.iyer@example.test", source="t", stage_status=status)
    assert status["name_detection"] == "off"
    assert "[EMAIL_1]" in masked


def test_a_carried_value_that_is_too_short_is_dropped(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: ([], "timeout"))
    masked, mapping = gate.two_pass_gate("a cat sat on a mat", source="t", existing_mapping={"[PERSON_1]": "a"})
    assert masked == "a cat sat on a mat"


def test_a_short_name_does_not_mask_a_longer_word_containing_it(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (["Ann"], None))
    masked, mapping = gate.two_pass_gate("Announcement: Ann wrote in", source="t")
    # without a word boundary, re.escape("Ann") also masks the "Ann" inside "Announcement"
    assert masked == "Announcement: [PERSON_1] wrote in"
    assert mapping["[PERSON_1]"] == "Ann"


def test_a_degraded_name_stage_writes_an_audit_record(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: ([], "timeout"))
    masked, mapping = gate.two_pass_gate("Wei Zhang wrote in", source="chat")
    lines = runtime.config.audit_path.read_text().splitlines() if runtime.config.audit_path.exists() else []
    types = [json.loads(line)["type"] for line in lines]
    assert "gate_name_stage_unavailable" in types
    record = json.loads(lines[0])
    assert record["status"] == "timeout"
    assert record["source"] == "chat"


def test_a_healthy_name_stage_writes_no_audit_record(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: (["Wei Zhang"], None))
    masked, mapping = gate.two_pass_gate("Wei Zhang wrote in", source="chat")
    lines = runtime.config.audit_path.read_text().splitlines() if runtime.config.audit_path.exists() else []
    types = [json.loads(line)["type"] for line in lines]
    assert "gate_name_stage_unavailable" not in types


def test_the_name_stage_being_off_writes_no_audit_record(home, monkeypatch):
    monkeypatch.setattr(fm, "fm_names", lambda text, budget=20000, timeout=30.0: ([], "timeout"))
    masked, mapping = gate.two_pass_gate("Wei Zhang wrote in", source="chat")
    lines = runtime.config.audit_path.read_text().splitlines() if runtime.config.audit_path.exists() else []
    types = [json.loads(line)["type"] for line in lines]
    assert "gate_name_stage_unavailable" not in types


def test_an_empty_later_call_does_not_erase_an_earlier_failure(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    def flaky(text, budget=20000, timeout=30.0):
        if text:
            return ([], "timeout")
        else:
            return ([], "not-run")
    monkeypatch.setattr(fm, "fm_names", flaky)
    status = {}
    gate.two_pass_gate("Wei Zhang sent it", source="chat", stage_status=status)
    gate.two_pass_gate("", source="chat", stage_status=status)
    # the three real gate calls share one dict and the last is `context`, empty on most turns
    assert status["name_detection"] == "timeout"


def test_carry_forward_survives_a_raising_detector(home, monkeypatch):
    (home / "config.json").write_text(json.dumps({"gate_name_detection": True}))
    def boom(text, budget=20000, timeout=30.0):
        raise RuntimeError("fm exploded")
    monkeypatch.setattr(fm, "fm_names", boom)
    status = {}
    masked, mapping = gate.two_pass_gate("Wei Zhang sent it", source="chat", existing_mapping={"[PERSON_1]": "Wei Zhang"}, stage_status=status)
    # a soft error keeps carry-forward; a raise must not silently un-mask an earlier name
    assert masked == "[PERSON_1] sent it"
    assert status["name_detection"] == "error-RuntimeError"


_UN_ALLOWLISTABLE_SAMPLES = {
    "API_KEY_IN_CONTEXT": "api_key=abcd1234efgh",
    "AWS_ACCESS_KEY": "AKIAIOSFODNN7EXAMPLE",
    "BEARER_TOKEN": "Bearer abc123XYZtoken",
    "CREDIT_DEBIT_CARD": "4111111111111111",
    "CVV": "cvv: 123",
    "DB_CONNECTION_STRING": "postgres://user:pw@192.168.1.10:5432/app",
    "ENV_SECRET": "KEY=abcdefgh12",
    "GITHUB_OAUTH": "gho_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "GITHUB_PAT": "ghp_bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
    "GOOGLE_KEY": "AIzaccccccccccccccccccccccccccccccccccc",
    "JWT_TOKEN": "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NSJ9.SflKxwRJSMeKKF2QT4",
    "OPENAI_ANTHROPIC_KEY": "sk-dddddddddddddddddddddddddddddddd",
    "PASSWORD_FIELD": "password: hunter2abc",
    "SECRET_TOKEN_IN_CONTEXT": "access key: abcdefgh12",
    "SSH_PRIVATE_KEY": "-----BEGIN RSA PRIVATE KEY-----"
}

def test_un_allowlistable_samples_cover_every_member():
    """A member with no sample can be deleted from the set with nothing failing."""
    missing = set(gate._UN_ALLOWLISTABLE) - set(_UN_ALLOWLISTABLE_SAMPLES)
    extra = set(_UN_ALLOWLISTABLE_SAMPLES) - set(gate._UN_ALLOWLISTABLE)
    assert set(_UN_ALLOWLISTABLE_SAMPLES) == set(gate._UN_ALLOWLISTABLE), f"Missing: {sorted(missing)}, Extra: {sorted(extra)}"

@pytest.mark.parametrize("label", sorted(_UN_ALLOWLISTABLE_SAMPLES))
def test_un_allowlistable_member_cannot_be_allowlisted(label, home):
    """Each member must be individually enforced, not just the set as a whole."""
    sample = _UN_ALLOWLISTABLE_SAMPLES[label]
    _, mapping = substitute(sample, _PII_PATTERNS)
    detected = {key[1:-1].rsplit("_", 1)[0] for key in mapping.keys()}
    assert label in detected, f"Sample '{sample}' detected as {sorted(detected)}; expected '{label}'"
    with pytest.raises(ValueError):
        gate.add_allow(f"test-{label}", sample)


@pytest.mark.parametrize("value", [
    "postgres://user:pw@dbhost:5432/db",
    "postgres://user:pw@db.example.com:5432/app",
    "postgres://user:pw@192.168.1.10:5432/app",
    "postgres://user:pw@/var/run/pg",
])
def test_db_connection_string_is_never_allowlistable(value, home):
    """a hostname host must reach the same label an IP host does, or the credential is allowlistable."""
    mapping = substitute(value, _PII_PATTERNS)[1]
    detected = set()
    for key in mapping:
        detected.add(key[1:-1].rsplit("_", 1)[0])
    assert detected == {"DB_CONNECTION_STRING"}, f"detected: {sorted(detected)}"
    with pytest.raises(ValueError):
        gate.add_allow("db", value)


@pytest.mark.parametrize("value,expected", [
    ("octocat@github.test", "EMAIL"),
    ("chirag@okaxis", "UPI_ID"),
])
def test_ordinary_contact_values_stay_allowlistable(value, expected, home):
    """moving the DB pattern earlier must not make ordinary contact values un-allowlistable."""
    mapping = substitute(value, _PII_PATTERNS)[1]
    detected = set()
    for key in mapping:
        detected.add(key[1:-1].rsplit("_", 1)[0])
    assert expected in detected, f"detected: {sorted(detected)}"
    gate.add_allow("ok", value)
    assert value.lower() in gate.allowlist_values()
