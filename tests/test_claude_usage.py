import json
from datetime import datetime, timezone, timedelta

import pytest

from kage import claude_usage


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
        make_jsonl_record(now - timedelta(hours=4), "<synthetic>", 1, 1),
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
