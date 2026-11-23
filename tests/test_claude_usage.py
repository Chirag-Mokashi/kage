import json
import os
from datetime import datetime, timezone, timedelta

import pytest

from kage import claude_usage, runtime


def make_jsonl_record(ts: datetime, model: str, input_tok: int, output_tok: int,
                      cache_read: int = 0, cache_creation: int = 0) -> str:
    """Return one JSONL line in the Claude Code transcript format.
    CRITICAL: timestamp is at TOP LEVEL, not inside message."""
    return json.dumps({
        "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "message": {
            "role": "assistant",
            "model": model,
            "usage": {
                "input_tokens": input_tok,
                "output_tokens": output_tok,
                "cache_read_input_tokens": cache_read,
                "cache_creation_input_tokens": cache_creation,
            }
        }
    })


@pytest.fixture
def usage_env(tmp_path, monkeypatch):
    """Redirect _claude_dir and _cursor_path to tmp directories."""
    claude_dir = tmp_path / "claude" / "projects" / "test-proj"
    claude_dir.mkdir(parents=True)
    state_dir = tmp_path / "state"
    state_dir.mkdir(parents=True)

    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: claude_dir.parent)
    monkeypatch.setattr(claude_usage, "_cursor_path", lambda: state_dir / "cursor.json")
    monkeypatch.setattr(claude_usage, "_lock_path", lambda: state_dir / "cursor.json.lock")

    return {"claude_dir": claude_dir, "state_dir": state_dir, "proj_dir": claude_dir}


def test_get_claude_usage_returns_unavailable_when_no_projects_dir(tmp_path, monkeypatch):
    """If ~/.claude/projects doesn't exist, return available=False with a reason."""
    missing = tmp_path / "nonexistent" / "projects"
    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: missing)
    result = claude_usage.get_claude_usage()
    assert result["available"] is False
    assert "reason" in result


def test_get_claude_usage_sums_across_windows(usage_env):
    """Records at different timestamps fall into the right rolling windows:
    5h ⊂ day ⊂ week ⊂ total."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(hours=1),  "claude-sonnet-4-6", 100, 50),   # 5h, day, week, total
        make_jsonl_record(now - timedelta(hours=12), "claude-sonnet-4-6", 200, 80),   # day, week, total
        make_jsonl_record(now - timedelta(days=3),   "claude-opus-4-8",   300, 100),  # week, total
        make_jsonl_record(now - timedelta(days=30),  "claude-opus-4-8",   400, 120),  # total only
    ]
    (proj / "session1.jsonl").write_text("\n".join(lines) + "\n")
    result = claude_usage.get_claude_usage(now=now)
    assert result["available"] is True
    w = result["windows"]
    assert w["five_hour"]["requests"] == 1
    assert w["day"]["requests"] == 2
    assert w["week"]["requests"] == 3
    assert w["total"]["requests"] == 4
    assert w["five_hour"]["input"] <= w["day"]["input"] <= w["week"]["input"] <= w["total"]["input"]


def test_get_claude_usage_handles_broken_jsonl_line(usage_env, monkeypatch):
    """A malformed JSON line must not stop the scan; valid lines still counted;
    exactly one audit event per file."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 100, 50),
        "NOT VALID JSON AT ALL",
        make_jsonl_record(now - timedelta(hours=2), "claude-sonnet-4-6", 200, 80),
    ]
    (proj / "session1.jsonl").write_text("\n".join(lines) + "\n")
    audits = []
    monkeypatch.setattr(claude_usage, "_write_audit", lambda r: audits.append(r))
    result = claude_usage.get_claude_usage(now=now)
    assert result["available"] is True
    assert result["windows"]["total"]["requests"] == 2
    parse_errors = [a for a in audits if a.get("event") == "claude_usage_parse_error"]
    assert len(parse_errors) == 1


def test_get_claude_usage_handles_partial_last_line(usage_env):
    """A partial (unterminated) last line is silently skipped — no audit, no error."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    good_line = make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 100, 50)
    partial = '{"timestamp": "2026-07-20T12:00:00.000Z", "message": {"role": "ass'
    content = good_line + "\n" + partial  # no trailing \n on partial
    (proj / "session1.jsonl").write_bytes(content.encode())
    result = claude_usage.get_claude_usage(now=now)
    assert result["available"] is True
    assert result["windows"]["total"]["requests"] == 1


def test_get_claude_usage_family_grouping(usage_env):
    """Models are grouped into families by substring: sonnet/opus/haiku/other."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 10, 5),
        make_jsonl_record(now - timedelta(hours=2), "claude-opus-4-8", 20, 8),
        make_jsonl_record(now - timedelta(hours=3), "claude-haiku-4-5-20251001", 5, 2),
        make_jsonl_record(now - timedelta(hours=4), "claude-fable-5", 1, 1),
    ]
    (proj / "session1.jsonl").write_text("\n".join(lines) + "\n")
    result = claude_usage.get_claude_usage(now=now)
    assert set(result["families"].keys()) == {"sonnet", "opus", "haiku", "other"}
    assert result["families"]["sonnet"]["requests"] == 1
    assert result["families"]["opus"]["requests"] == 1
    assert result["families"]["haiku"]["requests"] == 1
    assert result["families"]["other"]["requests"] == 1


def test_get_claude_usage_cursor_reuses_cached_totals(usage_env):
    """Second call on an unchanged file uses the cursor; cursor file is written."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    jfile = proj / "session1.jsonl"
    jfile.write_text(make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 100, 50) + "\n")
    r1 = claude_usage.get_claude_usage(now=now)
    assert r1["windows"]["total"]["requests"] == 1
    r2 = claude_usage.get_claude_usage(now=now)
    assert r2["windows"]["total"]["requests"] == 1
    cursor_path = claude_usage._cursor_path()
    assert cursor_path.exists()
    cursor = json.loads(cursor_path.read_text())
    assert cursor.get("version") == 1
    assert len(cursor["files"]) == 1


def test_get_claude_usage_cursor_appends_on_growth(usage_env):
    """When new lines are appended to a file, only the tail is parsed on next call."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    jfile = proj / "session1.jsonl"
    line1 = make_jsonl_record(now - timedelta(hours=2), "claude-sonnet-4-6", 100, 50)
    jfile.write_text(line1 + "\n")
    r1 = claude_usage.get_claude_usage(now=now)
    assert r1["windows"]["total"]["requests"] == 1
    line2 = make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 200, 80)
    with open(jfile, "a") as f:
        f.write(line2 + "\n")
    r2 = claude_usage.get_claude_usage(now=now)
    assert r2["windows"]["total"]["requests"] == 2


def test_get_claude_usage_cursor_reset_on_shrink(usage_env):
    """If a file shrinks (rotation), cursor is discarded and the file re-scanned."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    jfile = proj / "session1.jsonl"
    line1 = make_jsonl_record(now - timedelta(hours=2), "claude-sonnet-4-6", 100, 50)
    line2 = make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 200, 80)
    jfile.write_text(line1 + "\n" + line2 + "\n")
    r1 = claude_usage.get_claude_usage(now=now)
    assert r1["windows"]["total"]["requests"] == 2
    line3 = make_jsonl_record(now - timedelta(minutes=30), "claude-opus-4-8", 50, 20)
    jfile.write_text(line3 + "\n")
    r2 = claude_usage.get_claude_usage(now=now)
    assert r2["windows"]["total"]["requests"] == 1


def test_get_claude_usage_uses_top_level_timestamp(usage_env):
    """Aggregator buckets by d['timestamp'] (top-level), not message.created_at."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    record = {
        "timestamp": (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "message": {
            "role": "assistant",
            "model": "claude-sonnet-4-6",
            "created_at": (now - timedelta(days=10)).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "usage": {
                "input_tokens": 100,
                "output_tokens": 50,
                "cache_read_input_tokens": 0,
                "cache_creation_input_tokens": 0,
            }
        }
    }
    (proj / "session1.jsonl").write_text(json.dumps(record) + "\n")
    result = claude_usage.get_claude_usage(now=now)
    assert result["windows"]["five_hour"]["requests"] == 1


def test_get_claude_usage_atomic_write_pattern(usage_env, monkeypatch):
    """Cursor writes go through warm.atomic_write_json (not direct file writes)."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    (proj / "session1.jsonl").write_text(
        make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 100, 50) + "\n"
    )
    write_calls = []
    real_aw = claude_usage.atomic_write_json
    def spy_aw(path, data):
        write_calls.append(path)
        return real_aw(path, data)
    monkeypatch.setattr(claude_usage, "atomic_write_json", spy_aw)
    claude_usage.get_claude_usage(now=now)
    assert any(str(p).endswith("cursor.json") for p in write_calls)


def test_get_claude_usage_pre_90d_rollover(usage_env):
    """Records older than 90 days fold into pre_90d and still contribute to total."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(days=100), "claude-sonnet-4-6", 1000, 500),
        make_jsonl_record(now - timedelta(days=3),   "claude-sonnet-4-6", 200, 80),
    ]
    (proj / "session1.jsonl").write_text("\n".join(lines) + "\n")
    r1 = claude_usage.get_claude_usage(now=now)
    assert r1["windows"]["total"]["requests"] == 2
    assert r1["windows"]["week"]["requests"] == 1
    cursor_path = claude_usage._cursor_path()
    cursor = json.loads(cursor_path.read_text())
    file_entry = list(cursor["files"].values())[0]
    assert "pre_90d" in file_entry
    assert any(v.get("requests", 0) > 0 for v in file_entry["pre_90d"].values())


def test_get_active_model_returns_most_recent_model(usage_env):
    """Prove the most recent model is returned."""
    proj_dir = usage_env["proj_dir"]
    file_path = proj_dir / "test1.jsonl"
    with open(file_path, "w") as f:
        f.write(json.dumps({"message": {"model": "filler-ignored"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:20:00", "message": {"model": "claude-sonnet-5"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:21:00", "message": {"model": "claude-opus-5"}}) + "\n")
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"
    assert result["family"] == "opus"

def test_get_active_model_skips_synthetic_records(usage_env):
    """Prove synthetic records are skipped."""
    proj_dir = usage_env["proj_dir"]
    file_path = proj_dir / "test2.jsonl"
    with open(file_path, "w") as f:
        f.write(json.dumps({"message": {"model": "filler-ignored"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:20:00", "message": {"model": "claude-opus-5"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:21:00", "message": {"model": "<synthetic>"}}) + "\n")
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"

def test_get_active_model_picks_most_recently_modified_file(usage_env):
    """Prove the most recently modified file is used."""
    proj_dir = usage_env["proj_dir"]
    file1_path = proj_dir / "test3.jsonl"
    file2_path = proj_dir / "test4.jsonl"
    with open(file1_path, "w") as f:
        f.write(json.dumps({"message": {"model": "filler-ignored"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:20:00", "message": {"model": "claude-sonnet-5"}}) + "\n")
    with open(file2_path, "w") as f:
        f.write(json.dumps({"message": {"model": "filler-ignored"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:21:00", "message": {"model": "claude-opus-5"}}) + "\n")
    import os
    st_mtime = os.stat(file1_path).st_mtime
    os.utime(file2_path, (st_mtime + 10000, st_mtime + 10000))
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"

def test_get_active_model_unknown_when_dir_missing(tmp_path, monkeypatch):
    """Prove unknown is returned when the directory is missing."""
    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: tmp_path / "nonexistent")
    result = claude_usage.get_active_model()
    assert result["model"] == "unknown"
    assert result["family"] == "unknown"
    assert result["ts"] is None
    assert result["age_seconds"] is None

def test_get_active_model_ts_is_float_not_datetime(usage_env):
    """Prove ts is a float, not a datetime."""
    proj_dir = usage_env["proj_dir"]
    file_path = proj_dir / "test5.jsonl"
    with open(file_path, "w") as f:
        f.write(json.dumps({"message": {"model": "filler-ignored"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:20:00", "message": {"model": "claude-opus-5"}}) + "\n")
    result = claude_usage.get_active_model()
    assert isinstance(result["ts"], float)
    json.dumps(result)

def test_get_active_model_tolerates_malformed_records(usage_env):
    """Prove malformed records are skipped without raising."""
    proj_dir = usage_env["proj_dir"]
    file_path = proj_dir / "test6.jsonl"
    with open(file_path, "w") as f:
        f.write(json.dumps({"message": {"model": "filler-ignored"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:22:00", "message": {"model": "claude-opus-5"}}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:23:00", "message": None}) + "\n")
        f.write(json.dumps({"timestamp": "2026-08-24T17:24:00"}) + "\n")
        f.write("not json\n")
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"


def test_get_active_model_keeps_only_line_in_small_file(usage_env):
    """Prove that a small file with one genuine line is not discarded."""
    path = usage_env["proj_dir"] / "test1.jsonl"
    data = json.dumps({"timestamp": "2026-08-24T17:21:07Z", "message": {"model": "claude-opus-5"}}) + "\n"
    with open(path, "w") as f:
        f.write(data)
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"


def test_get_active_model_small_file_with_no_usable_record_returns_unknown(usage_env):
    """Prove that a small file with no usable model returns 'unknown'."""
    path = usage_env["proj_dir"] / "test2.jsonl"
    data = json.dumps({"timestamp": "2026-08-24T17:21:07Z"}) + "\n"
    with open(path, "w") as f:
        f.write(data)
    result = claude_usage.get_active_model()
    assert result["model"] == "unknown"


def test_get_active_model_prefers_env_session_id_over_newer_file(usage_env, monkeypatch):
    """Proves environment variable overrides newer file by modification time."""
    proj_dir = usage_env["proj_dir"]
    old_file_path = proj_dir / "old-session.jsonl"
    new_file_path = proj_dir / "new-session.jsonl"
    with open(old_file_path, "w") as f:
        json.dump({"timestamp": "2023-01-01T00:00:00Z", "message": {"model": "claude-sonnet-5"}}, f)
        f.write("\n")
    with open(new_file_path, "w") as f:
        json.dump({"timestamp": "2023-01-01T00:00:00Z", "message": {"model": "claude-opus-5"}}, f)
        f.write("\n")
    old_mtime = old_file_path.stat().st_mtime
    os.utime(new_file_path, (old_mtime + 10000, old_mtime + 10000))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "old-session")
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-sonnet-5"


def test_get_active_model_falls_back_when_env_session_id_has_no_matching_file(usage_env, monkeypatch):
    """Proves function falls back to most recent file when no matching session file exists."""
    proj_dir = usage_env["proj_dir"]
    file_path = proj_dir / "real-session.jsonl"
    with open(file_path, "w") as f:
        json.dump({"timestamp": "2023-01-01T00:00:00Z", "message": {"model": "claude-opus-5"}}, f)
        f.write("\n")
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "nonexistent-session-id")
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"


def test_get_correction_rates_computes_rate_correctly(monkeypatch, correction_notes):
    """Test that rate is computed correctly when all conditions are met."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-opus-5": {"requests": 100, "family": "opus"}}})
    correction_notes("some-name.md", "project: kage-corrections\ncloud_model: claude-opus-5\nSome text with CLOUD: in it.", "kage-corrections")
    result = claude_usage.get_correction_rates()
    assert result["claude-opus-5"]["requests"] == 100
    assert result["claude-opus-5"]["corrections"] == 1
    assert result["claude-opus-5"]["rate"] == 0.01
def test_get_correction_rates_insufficient_data_below_threshold(monkeypatch, correction_notes):
    """Test that rate is 'insufficient_data' when requests is below threshold."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-sonnet-5": {"requests": 5, "family": "sonnet"}}})
    result = claude_usage.get_correction_rates()
    assert result["claude-sonnet-5"]["rate"] == "insufficient_data"
def test_get_correction_rates_zero_requests_no_division_by_zero(monkeypatch, correction_notes):
    """Test that rate is 'insufficient_data' when requests is zero."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-fable-5": {"requests": 0, "family": "other"}}})
    result = claude_usage.get_correction_rates()
    assert result["claude-fable-5"]["rate"] == "insufficient_data"
def test_get_correction_rates_ignores_note_without_cloud_marker(monkeypatch, correction_notes):
    """Test that notes without 'CLOUD:' are ignored."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-opus-5": {"requests": 100, "family": "opus"}}})
    correction_notes("some-name.md", "project: kage-corrections\ncloud_model: claude-opus-5\nLOCAL only, no cloud section here.", "kage-corrections")
    result = claude_usage.get_correction_rates()
    assert result["claude-opus-5"]["corrections"] == 0
def test_get_correction_rates_ignores_note_from_other_project(monkeypatch, correction_notes):
    """Test that notes from other projects are ignored."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-opus-5": {"requests": 100, "family": "opus"}}})
    correction_notes("some-name.md", "project: some-other-project\ncloud_model: claude-opus-5\nCLOUD: here.", "some-other-project")
    result = claude_usage.get_correction_rates()
    assert result["claude-opus-5"]["corrections"] == 0
def test_get_correction_rates_model_with_corrections_but_no_usage_history(monkeypatch, correction_notes):
    """Test that models with corrections but no usage history are handled correctly."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {}})
    correction_notes("some-name.md", "project: kage-corrections\ncloud_model: claude-opus-4-7\nCLOUD: here.", "kage-corrections")
    result = claude_usage.get_correction_rates()
    assert "claude-opus-4-7" in result
    assert result["claude-opus-4-7"]["requests"] == 0
    assert result["claude-opus-4-7"]["corrections"] == 1
    assert result["claude-opus-4-7"]["family"] == "unknown"
    assert result["claude-opus-4-7"]["rate"] == "insufficient_data"
def test_get_correction_rates_survives_claude_code_not_installed(monkeypatch, correction_notes):
    """Test that get_correction_rates survives when claude code is not installed."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"available": False, "reason": "claude code not installed"})
    correction_notes("note-a.md", "project: kage-corrections\ncloud_model: claude-opus-5\nText with CLOUD: marker.", "kage-corrections")
    result = claude_usage.get_correction_rates()
    assert result["claude-opus-5"]["requests"] == 0
    assert result["claude-opus-5"]["corrections"] == 1
    assert result["claude-opus-5"]["family"] == "unknown"
    assert result["claude-opus-5"]["rate"] == "insufficient_data"
def test_get_correction_rates_survives_no_transcript_files(monkeypatch, correction_notes):
    """Test that get_correction_rates survives when no transcript files are found."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"available": False, "reason": "no transcript files found"})
    correction_notes("note-b.md", "project: kage-corrections\ncloud_model: claude-sonnet-5\nText with CLOUD: marker.", "kage-corrections")
    result = claude_usage.get_correction_rates()
    assert result["claude-sonnet-5"]["requests"] == 0
    assert result["claude-sonnet-5"]["corrections"] == 1
    assert result["claude-sonnet-5"]["family"] == "unknown"
    assert result["claude-sonnet-5"]["rate"] == "insufficient_data"
def test_get_active_model_returns_unknown_when_directory_listing_raises(monkeypatch):
    """Test that get_active_model returns unknown when directory listing raises."""
    class _VanishingDir:
        def exists(self):
            return True
        def iterdir(self):
            raise FileNotFoundError("rotated")
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: _VanishingDir())
    result = claude_usage.get_active_model()
    assert result == {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

def test_get_active_model_returns_unknown_when_transcript_vanishes_before_stat(monkeypatch, tmp_path):
    """Test that get_active_model returns unknown when transcript vanishes before stat."""
    class _SubDir:
        def is_dir(self):
            return True
        def glob(self, pattern):
            return [tmp_path / "vanished.jsonl"]
    class _Root:
        def exists(self):
            return True
        def iterdir(self):
            return [_SubDir()]
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: _Root())
    result = claude_usage.get_active_model()
    assert result == {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}

def test_autouse_fixture_points_claude_dir_at_tmp_path(tmp_path):
    """Default isolation: no test reads the real ~/.claude/projects."""
    assert claude_usage._claude_dir() == tmp_path / "_autouse_claude_projects"

def test_usage_env_override_wins_over_autouse_default(usage_env):
    """A test's own _claude_dir patch still overrides the autouse default."""
    assert claude_usage._claude_dir() == usage_env["claude_dir"].parent


@pytest.fixture
def correction_notes(monkeypatch):
    """Fixture to create an isolated store and add notes for testing correction rates."""
    from kage.store import Store
    home = runtime.config.home
    os.makedirs(home / "indexes", exist_ok=True)
    store = Store(home / "indexes" / "kage.db")
    store.init_schema()
    monkeypatch.setattr(runtime, "store", store)
    os.makedirs(home / "memory", exist_ok=True)

    def add(name, text, project):
        path = home / "memory" / name
        with open(path, "w") as f:
            f.write(text)
        conn = store.connect()
        try:
            mem_id = name.removesuffix(".md")
            content_path = f"memory/{name}"
            created_at = "2026-09-14T00:00:00"
            conn.execute(
                "INSERT INTO memories (id, content_path, project, created_at) VALUES (?, ?, ?, ?)",
                (mem_id, content_path, project, created_at),
            )
            conn.execute(
                "INSERT INTO memory_projects (mem_id, project) VALUES (?, ?)",
                (mem_id, project),
            )
            conn.commit()
        finally:
            conn.close()

    return add


def test_get_correction_rates_ignores_other_project_note_quoting_the_marker(monkeypatch, correction_notes):
    """Test that notes in other projects are not counted even if they quote the marker."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-opus-5": {"requests": 100, "family": "opus"}}})
    correction_notes("design-note.md", "project: kage-corrections\ncloud_model: claude-opus-5\nThis design note quotes the marker. CLOUD: here.", "design-notes")
    result = claude_usage.get_correction_rates()
    assert result["claude-opus-5"]["corrections"] == 0


def test_get_correction_rates_counts_note_by_database_membership(monkeypatch, correction_notes):
    """Test that note membership is determined by the database, not the file text."""
    monkeypatch.setattr(claude_usage, "get_claude_usage", lambda: {"by_model": {"claude-opus-5": {"requests": 100, "family": "opus"}}})
    correction_notes("real-correction.md", "cloud_model: claude-opus-5\nNo project line in this file at all. CLOUD: here.", "kage-corrections")
    result = claude_usage.get_correction_rates()
    assert result["claude-opus-5"]["corrections"] == 1


def test_get_active_model_widens_past_large_trailing_record(monkeypatch, tmp_path):
    """Test that get_active_model widens the window past a large trailing record."""
    projects = tmp_path / "projects" / "proj"
    projects.mkdir(parents=True)
    line1 = json.dumps({"timestamp": "2026-09-14T10:00:00.000Z", "message": {"model": "claude-opus-5"}}) + "\n"
    line2 = json.dumps({"type": "tool_result", "content": "x" * 400000}) + "\n"
    (projects / "session.jsonl").write_text(line1 + line2)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: tmp_path / "projects")
    result = claude_usage.get_active_model()
    assert result["model"] == "claude-opus-5"


def test_get_active_model_stops_at_16mb_cap(monkeypatch, tmp_path):
    """Test that get_active_model stops at the 16 MB cap when no model line is found."""
    projects = tmp_path / "projects" / "proj"
    projects.mkdir(parents=True)
    line1 = json.dumps({"timestamp": "2026-09-14T10:00:00.000Z", "message": {"model": "claude-opus-5"}}) + "\n"
    line2 = json.dumps({"type": "tool_result", "content": "x" * 17_000_000}) + "\n"
    (projects / "session.jsonl").write_text(line1 + line2)
    monkeypatch.delenv("CLAUDE_CODE_SESSION_ID", raising=False)
    monkeypatch.setattr(claude_usage, "_claude_dir", lambda: tmp_path / "projects")
    result = claude_usage.get_active_model()
    assert result == {"model": "unknown", "family": "unknown", "ts": None, "age_seconds": None}


def test_get_claude_usage_excludes_synthetic_from_by_model_and_families(usage_env):
    """Synthetic records are excluded from by_model and families."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 10, 5),
        make_jsonl_record(now - timedelta(hours=2), "<synthetic>", 7, 3),
    ]
    (proj / "session2.jsonl").write_text("\n".join(lines) + "\n")
    result = claude_usage.get_claude_usage(now=now)
    assert "<synthetic>" not in result["by_model"]
    assert "claude-sonnet-4-6" in result["by_model"]
    assert "other" not in result["families"]


def test_get_claude_usage_synthetic_does_not_inflate_request_counts(usage_env):
    """Synthetic records do not inflate request counts."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(hours=1), "claude-sonnet-4-6", 10, 5),
        make_jsonl_record(now - timedelta(hours=2), "<synthetic>", 7, 3),
    ]
    (proj / "session3.jsonl").write_text("\n".join(lines) + "\n")
    result = claude_usage.get_claude_usage(now=now)
    assert result["windows"]["total"]["requests"] == 1
    assert result["windows"]["total"]["input"] == 10
    assert result["windows"]["total"]["output"] == 5


def test_get_claude_usage_synthetic_does_not_set_last_message_at(usage_env):
    """Synthetic records do not set last_message_at to their timestamp."""
    now = datetime(2026, 7, 20, 12, 0, 0, tzinfo=timezone.utc)
    proj = usage_env["proj_dir"]
    lines = [
        make_jsonl_record(now - timedelta(hours=5), "claude-sonnet-4-6", 1, 1),
        make_jsonl_record(now - timedelta(hours=1), "<synthetic>", 1, 1),
    ]
    (proj / "session4.jsonl").write_text("\n".join(lines) + "\n")
    result = claude_usage.get_claude_usage(now=now)
    assert result["last_message_at"] is not None
    assert result["last_message_at"].startswith((now - timedelta(hours=5)).astimezone().strftime("%Y-%m-%dT%H"))
