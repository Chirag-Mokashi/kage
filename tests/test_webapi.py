import asyncio
import datetime as _dt
import json
import pytest
from kage import runtime, webapi
from kage import identity as _id
from kage.store import Store
from kage.config import Config
from kage import warm as _warm


@pytest.fixture
def webapi_home(tmp_path, monkeypatch):
    home = tmp_path / "kage_home"
    memory_dir = home / "memory"
    index_dir = home / "indexes"
    memory_dir.mkdir(parents=True)
    index_dir.mkdir(parents=True)
    db_path = index_dir / "kage.db"
    config_path = home / "config.json"
    config_path.write_text(json.dumps({}))
    store = Store(db_path)
    store.init_schema()
    monkeypatch.setattr(runtime, "store", store)
    monkeypatch.setattr(webapi, "KAGE_HOME", home)
    monkeypatch.setattr(webapi, "MEMORY_DIR", memory_dir)
    monkeypatch.setattr(webapi, "INDEX_DIR", index_dir)
    monkeypatch.setattr(webapi, "DB_PATH", db_path)
    monkeypatch.setattr(webapi, "CONFIG_PATH", config_path)
    return {
        "home": home,
        "memory_dir": memory_dir,
        "db_path": db_path,
        "store": store
    }


def test_get_status_counts_session_turns(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-17T09:00:00", "personal", "kage", "ollama", 0)
    )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s1", 0, None, "user", "hello", "[]", "ollama", "2026-07-17T10:00:00", 0)
    )
    conn.commit()
    conn.close()
    result = webapi.get_status({})
    assert result["session_turns"] == 1
    assert "identity" in result
    assert "ram_percent" in result


def test_get_doctor_healthy_store_reports_all_ok(webapi_home):
    result = webapi.get_doctor()
    for check in result["checks"]:
        assert check["ok"] is True
    assert result["alerts"] == []


def test_get_doctor_detects_config_unreadable(webapi_home):
    config_path = webapi.CONFIG_PATH
    config_path.write_text("{not valid json")
    result = webapi.get_doctor()
    found = False
    for check in result["checks"]:
        if check["label"] == "config.json readable":
            assert check["ok"] is False
            assert check["detail"] == "run: kage init"
            found = True
    assert found


def test_get_doctor_detects_orphan_identity_tag(webapi_home, monkeypatch):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO memories (id, content_path, project, created_at) VALUES (?, ?, ?, ?)",
        ("m1", "m1.md", "kage", "2026-07-17T00:00:00")
    )
    conn.execute(
        "INSERT INTO memory_identities (mem_id, identity) VALUES (?, ?)",
        ("m1", "orphan_tag")
    )
    conn.commit()
    conn.close()

    def mock_get_identity(tag):
        return {"group": "canonical_tag"}
    monkeypatch.setattr(_id, "get_identity", mock_get_identity)
    result = webapi.get_doctor()
    found = False
    for check in result["checks"]:
        if check["label"] == "identity tags canonical":
            assert check["ok"] is False
            assert "orphan_tag" in check["detail"]
            found = True
    assert found


def test_get_audit_missing_file_returns_empty(webapi_home):
    result = webapi.get_audit()
    assert result == {"rows": [], "total": 0}


def test_get_audit_filters_by_day_kind_and_fail(webapi_home):
    audit_path = webapi_home["home"] / "audit.jsonl"
    audit_path.write_text(
        json.dumps({"type": "egress", "ts": "2026-07-16T09:00:00", "ok": True}) + "\n"
        + json.dumps({"type": "arm_blocked", "ts": "2026-07-17T08:00:00", "ok": False}) + "\n"
        + json.dumps({"type": "egress", "ts": "2026-07-17T09:00:00", "ok": True}) + "\n"
        + json.dumps({"event": "scout_deposit_empty", "ts": "2026-07-17T10:00:00"})
    )
    result = webapi.get_audit(day="2026-07-17")
    assert result["total"] == 3
    assert all(row["ts"].startswith("2026-07-17") for row in result["rows"])
    result = webapi.get_audit(day="2026-07-17", kind="egress")
    assert result["total"] == 1
    assert result["rows"][0]["type"] == "egress"
    assert result["rows"][0]["ts"] == "2026-07-17T09:00:00"
    result = webapi.get_audit(fail_only=True)
    assert result["total"] == 1
    assert result["rows"][0]["type"] == "arm_blocked"
    result = webapi.get_audit()
    assert result["total"] == 4
    assert result["rows"][0].get("event") == "scout_deposit_empty"


def test_get_sessions_scopes_by_identity(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-17T09:00:00", "personal", "kage", "ollama", 0),
    )
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s2", "2026-07-17T09:00:00", "school", "thesis", "ollama", 0),
    )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s1", 0, None, "user", "personal question", "[]", "ollama", "2026-07-17T10:00:00", 0),
    )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s2", 0, None, "user", "school question", "[]", "ollama", "2026-07-17T11:00:00", 0),
    )
    conn.commit()
    conn.close()
    result = webapi.get_sessions(identity="personal")
    assert len(result["turns"]) == 1
    assert result["turns"][0]["content"] == "personal question"
    result = webapi.get_sessions(identity="school")
    assert len(result["turns"]) == 1
    assert result["turns"][0]["content"] == "school question"


def test_get_sessions_respects_limit(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-17T09:00:00", "personal", "kage", "ollama", 0),
    )
    for i, ts in enumerate(["2026-07-17T10:00:00", "2026-07-17T10:01:00", "2026-07-17T10:02:00"]):
        role = "user" if i % 2 == 0 else "assistant"
        conn.execute(
            "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("s1", i, None, role, f"msg{i}", "[]", "ollama", ts, 0),
        )
    conn.commit()
    conn.close()
    result = webapi.get_sessions(identity="personal", limit=2)
    assert len(result["turns"]) == 2
    assert result["turns"][0]["content"] == "msg2"


def test_get_queue_all_empty_when_no_sources(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [])
    result = webapi.get_queue()
    assert result == {"librarian": [], "calendar": [], "privacy": [], "learn": []}


def test_get_queue_reads_pending_learned(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [])
    pending_path = webapi_home["home"] / "pending_learned.json"
    pending_path.write_text(json.dumps({"code": {"prompt": "do X", "trace": "t", "correction_count": 5}}))
    result = webapi.get_queue()
    assert len(result["learn"]) == 1
    assert result["learn"][0]["task_class"] == "code"
    assert result["learn"][0]["prompt"] == "do X"


def test_get_learn_reads_versions_and_state(webapi_home):
    (webapi_home["home"] / "learned_prompts.json").write_text(
        json.dumps({"code": {"active": "v2", "versions": {}}, "research": {"active": "v1", "versions": {}}})
    )
    (webapi_home["home"] / "learn_state.json").write_text(json.dumps({"last_learn_correction_count": 42}))
    (webapi_home["home"] / "pending_learned.json").write_text(json.dumps({"code": {"prompt": "x"}}))
    result = webapi.get_learn()
    assert result["versions"] == {"code": "v2", "research": "v1"}
    assert result["last_learn_correction_count"] == 42
    assert result["pending_count"] == 1


def test_get_learn_defaults_when_files_absent(webapi_home):
    result = webapi.get_learn()
    assert result == {"versions": {}, "last_learn_correction_count": 0, "pending_count": 0}


def test_post_queue_approve_success(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._lib, "write_note", lambda approval_id: True)
    result = webapi.post_queue_approve("a1")
    assert result == {"ok": True}


def test_post_queue_approve_exception(webapi_home, monkeypatch):
    def _raise_1(approval_id):
        raise ValueError("boom")
    monkeypatch.setattr(webapi._lib, "write_note", _raise_1)
    result = webapi.post_queue_approve("a1")
    assert result == {"ok": False, "error": "boom"}


def test_post_queue_reject_success(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._lib, "reject_approval", lambda approval_id, reason: True)
    result = webapi.post_queue_reject("a1", "bad")
    assert result == {"ok": True}


def test_post_calendar_approve_success(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._calendar_write, "approve", lambda proposal_id: {"id": "p1", "status": "executed"})
    result = webapi.post_calendar_approve("p1")
    assert result == {"ok": True, "proposal": {"id": "p1", "status": "executed"}}


def test_post_calendar_approve_exception(webapi_home, monkeypatch):
    def _raise_2(proposal_id):
        raise ValueError("no such proposal: p1")
    monkeypatch.setattr(webapi._calendar_write, "approve", _raise_2)
    result = webapi.post_calendar_approve("p1")
    assert result == {"ok": False, "error": "no such proposal: p1"}


def test_post_calendar_reject_success(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._calendar_write, "reject", lambda proposal_id: {"id": "p1", "status": "rejected"})
    result = webapi.post_calendar_reject("p1")
    assert result == {"ok": True, "proposal": {"id": "p1", "status": "rejected"}}


def test_post_monitor_pause_success(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._monitor, "pause", lambda home: True)
    result = webapi.post_monitor_pause()
    assert result == {"ok": True}


def test_post_monitor_resume_exception(webapi_home, monkeypatch):
    def _raise_3(home):
        raise RuntimeError("launchctl failed")
    monkeypatch.setattr(webapi._monitor, "resume", _raise_3)
    result = webapi.post_monitor_resume()
    assert result == {"ok": False, "error": "launchctl failed"}


def test_get_queue_includes_calendar_items(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._calendar_write, "get_queue", lambda: [{"id": "p1", "title": "Dentist"}])
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [])
    result = webapi.get_queue()
    assert result["calendar"] == [{"id": "p1", "title": "Dentist"}]


def test_post_reindex_forwards_force_and_returns_result(webapi_home, monkeypatch):
    captured = {"force": False}
    def fake(force):
        captured["force"] = force
        return {"ok": True, "count": 3, "lines": ["ok"]}
    monkeypatch.setattr(webapi, "_reindex_run", fake)
    result = webapi.post_reindex(force=True)
    assert captured["force"] is True
    assert result == {"ok": True, "count": 3, "lines": ["ok"]}


def test_post_reindex_exception_returns_error_dict(webapi_home, monkeypatch):
    def fake(force):
        raise RuntimeError("chroma down")
    monkeypatch.setattr(webapi, "_reindex_run", fake)
    result = webapi.post_reindex()
    assert result == {"ok": False, "error": "chroma down"}


def _fmt_cal_dt(dt):
    return dt.strftime("%A, %B %d, %Y at %I:%M:%S %p")


def test_get_warm_returns_active_facts_for_identity(webapi_home, monkeypatch):
    cfg = Config(webapi_home["home"])
    monkeypatch.setattr(runtime, "config", cfg)
    _warm.refresh(cfg.warm_path, _warm.WarmFact(
        key="timezone", value="PST", identity="personal",
        valid_from="2026-07-18T09:00:00-07:00", ttl_seconds=3600, provenance="test",
    ))
    result = webapi.get_warm("personal")
    assert len(result["facts"]) == 1
    assert result["facts"][0]["key"] == "timezone"
    assert result["facts"][0]["value"] == "PST"


def test_get_warm_absent_file_returns_empty(webapi_home, monkeypatch):
    cfg = Config(webapi_home["home"])
    monkeypatch.setattr(runtime, "config", cfg)
    result = webapi.get_warm("personal")
    assert result == {"facts": []}


def test_get_warm_scopes_by_identity(webapi_home, monkeypatch):
    cfg = Config(webapi_home["home"])
    monkeypatch.setattr(runtime, "config", cfg)
    _warm.refresh(cfg.warm_path, _warm.WarmFact(
        key="timezone", value="PST", identity="personal",
        valid_from="2026-07-18T09:00:00-07:00", ttl_seconds=3600, provenance="test",
    ))
    _warm.refresh(cfg.warm_path, _warm.WarmFact(
        key="timezone", value="EST", identity="school",
        valid_from="2026-07-18T09:00:00-07:00", ttl_seconds=3600, provenance="test",
    ))
    result = webapi.get_warm("school")
    assert len(result["facts"]) == 1
    assert result["facts"][0]["value"] == "EST"


def test_parse_calendar_events_parses_today_event():
    today = _dt.datetime.now().replace(hour=14, minute=0, second=0, microsecond=0)
    end = today.replace(hour=14, minute=30)
    raw = f"Advisor sync\n  calendar: Work\n  start:    {_fmt_cal_dt(today)}\n  end:      {_fmt_cal_dt(end)}\n\n"
    events = webapi._parse_calendar_events(raw)
    assert len(events) == 1
    assert events[0]["title"] == "Advisor sync"
    assert events[0]["time"] == "14:00"
    assert events[0]["tag"] == "30m"


def test_parse_calendar_events_excludes_tomorrow():
    tomorrow = _dt.datetime.now() + _dt.timedelta(days=1)
    tomorrow = tomorrow.replace(hour=10, minute=0, second=0, microsecond=0)
    end = tomorrow.replace(hour=11, minute=0)
    raw = f"Lecture\n  calendar: School\n  start:    {_fmt_cal_dt(tomorrow)}\n  end:      {_fmt_cal_dt(end)}\n\n"
    events = webapi._parse_calendar_events(raw)
    assert events == []


def test_parse_calendar_events_no_events_string_returns_empty():
    assert webapi._parse_calendar_events("No events today or tomorrow.") == []
    assert webapi._parse_calendar_events(None) == []


def test_parse_calendar_events_malformed_date_skips_gracefully():
    raw = "Weird event\n  calendar: Work\n  start:    not-a-real-date\n  end:      also-bad\n\n"
    events = webapi._parse_calendar_events(raw)
    assert events == []


def test_parse_calendar_events_multi_hour_duration_tag():
    today = _dt.datetime.now().replace(hour=9, minute=0, second=0, microsecond=0)
    end = today.replace(hour=11, minute=15)
    raw = f"Workshop\n  calendar: Work\n  start:    {_fmt_cal_dt(today)}\n  end:      {_fmt_cal_dt(end)}\n\n"
    events = webapi._parse_calendar_events(raw)
    assert events[0]["tag"] == "2h15m"


def test_get_today_returns_events_and_synthetic_todos_flag(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    result = asyncio.run(webapi.get_today("personal"))
    assert result == {"events": [], "todos": [], "todos_synthetic": True}


def test_get_today_arm_failure_returns_empty_events(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        raise RuntimeError("arm down")
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    result = asyncio.run(webapi.get_today("personal"))
    assert result == {"events": [], "todos": [], "todos_synthetic": True}


def test_get_today_parses_real_events_from_arm(monkeypatch):
    today = _dt.datetime.now().replace(hour=16, minute=0, second=0, microsecond=0)
    end = today.replace(hour=16, minute=30)
    raw = f"Gym block\n  calendar: Personal\n  start:    {_fmt_cal_dt(today)}\n  end:      {_fmt_cal_dt(end)}\n\n"
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return raw
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    result = asyncio.run(webapi.get_today("personal"))
    assert result["events"][0]["title"] == "Gym block"
    assert result["todos"] == []
    assert result["todos_synthetic"] is True


def test_get_limits_counts_cloud_destinations_by_window(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-01T09:00:00", "personal", "kage", "claude", 0),
    )
    now = _dt.datetime.now().astimezone()
    session_ts = now.isoformat(timespec="seconds")
    week_old_ts = (now - _dt.timedelta(days=3)).isoformat(timespec="seconds")
    very_old_ts = (now - _dt.timedelta(days=30)).isoformat(timespec="seconds")
    for i, ts in enumerate([session_ts, week_old_ts, very_old_ts]):
        conn.execute(
            "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("s1", i, None, "assistant", "answer", "[]", "claude", ts, 0),
        )
    conn.commit()
    conn.close()
    result = webapi.get_limits()
    claude_family = next(f for f in result if f["provider"] == "claude")
    model = claude_family["models"][0]
    assert model["total"] == 3
    assert model["week"] == 2
    assert model["session"] == 1


def test_get_limits_excludes_local_destination(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-01T09:00:00", "personal", "kage", "ollama", 0),
    )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s1", 0, None, "assistant", "answer", "[]", "ollama", "2026-07-17T10:00:00", 0),
    )
    conn.commit()
    conn.close()
    result = webapi.get_limits()
    assert result == []


def test_get_limits_groups_by_vendor_family_and_flags_configured(webapi_home):
    config_data = {"providers": {"gemini-3-1-pro": {"model": "gemini-3.1-pro-preview"}}}
    webapi_home["home"].joinpath("config.json").write_text(json.dumps(config_data))
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-01T09:00:00", "personal", "kage", "gemini-3-1-pro", 0),
    )
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s2", "2026-07-01T09:00:00", "personal", "kage", "gemini-removed-model", 0),
    )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s1", 0, None, "assistant", "answer", "[]", "gemini-3-1-pro", "2026-07-17T10:00:00", 0),
    )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s2", 0, None, "assistant", "answer", "[]", "gemini-removed-model", "2026-07-17T10:00:00", 0),
    )
    conn.commit()
    conn.close()
    result = webapi.get_limits()
    gemini_family = next(f for f in result if f["provider"] == "gemini")
    labels = {m["m"]: m for m in gemini_family["models"]}
    assert labels["3-1-pro"]["configured"] is True
    assert labels["removed-model"]["configured"] is False


def test_get_moving_line_computes_weekly_pct_local(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-01T09:00:00", "personal", "kage", "ollama", 0),
    )
    for i, (dest, ts) in enumerate([
        ("ollama", "2026-07-06T10:00:00"),
        ("claude", "2026-07-06T11:00:00"),
        ("ollama", "2026-07-06T12:00:00"),
    ]):
        conn.execute(
            "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("s1", i, None, "assistant", "a", "[]", dest, ts, 0),
        )
    conn.commit()
    conn.close()
    result = webapi.get_moving_line()
    assert len(result) == 1
    assert result[0]["pct_local"] == 67


def test_get_moving_line_empty_when_no_turns(webapi_home):
    assert webapi.get_moving_line() == []


def test_get_wall_integrity_counts_blocked_events_per_identity(webapi_home, monkeypatch):
    audit_path = webapi_home["home"] / "audit.jsonl"
    audit_path.write_text(
        json.dumps({"type": "arm_blocked", "identity": "family", "arm": "gmail", "ts": "2026-07-17T10:00:00"}) + "\n" +
        json.dumps({"type": "arm_blocked", "identity": "family", "arm": "calendar", "ts": "2026-07-17T11:00:00"}) + "\n" +
        json.dumps({"type": "arm_call", "identity": "personal", "arm": "calendar", "ts": "2026-07-17T12:00:00"}) + "\n"
    )
    monkeypatch.setattr(_id, "load_identities", lambda: {"identities": [{"label": "family"}, {"label": "personal"}, {"label": "burner"}]})
    result = webapi.get_wall_integrity()
    by_identity = {r["identity"]: r["blocked_n"] for r in result}
    assert by_identity == {"family": 2, "personal": 0, "burner": 0}


def test_get_wall_integrity_zero_fills_when_no_blocks(webapi_home, monkeypatch):
    monkeypatch.setattr(_id, "load_identities", lambda: {"identities": [{"label": "personal"}]})
    result = webapi.get_wall_integrity()
    assert result == [{"identity": "personal", "blocked_n": 0}]


def test_get_queue_excludes_resolved_privacy_entries(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [
        {"id": "p1", "value": "x", "type": "phone", "status": "pending"},
        {"id": "p2", "value": "y", "type": "email", "status": "skipped"},
        {"id": "p3", "value": "z", "type": "email", "status": "vaulted"},
    ])
    result = webapi.get_queue()
    assert [p["id"] for p in result["privacy"]] == ["p1"]


def test_get_status_includes_monitor_running(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi._monitor, "is_running", lambda home: True)
    result = webapi.get_status({})
    assert result["monitor_running"] is True


def test_get_status_includes_mask_restored_count(webapi_home, monkeypatch):
    monkeypatch.setattr(webapi, "_PROCESS_START_ISO", "2026-07-17T00:00:00")
    audit_path = webapi_home["home"] / "audit.jsonl"
    audit_path.write_text(
        json.dumps({"type": "chat_dispatch", "destination": "claude", "substitution_count": 2, "ts": "2026-07-17T10:00:00"}) + "\n" +
        json.dumps({"type": "chat_dispatch", "destination": "claude", "substitution_count": 3, "ts": "2026-07-16T10:00:00"}) + "\n" +
        json.dumps({"type": "chat_dispatch", "destination": "claude", "substitution_count": 1, "ts": "2026-07-17T11:00:00"}) + "\n"
    )
    result = webapi.get_status({})
    assert result["mask_restored_count"] == 3


def test_get_status_mask_restored_count_zero_when_no_audit(webapi_home):
    result = webapi.get_status({})
    assert result["mask_restored_count"] == 0


def test_get_cloud_sparkline_buckets_last_24h(webapi_home):
    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", "2026-07-01T09:00:00", "personal", "kage", "claude", 0),
    )
    now = _dt.datetime.now().astimezone()
    recent_ts = (now - _dt.timedelta(hours=1)).isoformat(timespec="seconds")
    old_ts = (now - _dt.timedelta(hours=30)).isoformat(timespec="seconds")
    for i, (dest, ts) in enumerate([("claude", recent_ts), ("ollama", recent_ts), ("claude", old_ts)]):
        conn.execute(
            "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("s1", i, None, "assistant", "a", "[]", dest, ts, 0),
        )
    conn.commit()
    conn.close()
    result = webapi.get_cloud_sparkline()
    assert len(result) == 8
    assert sum(result) == 1


def test_get_cloud_sparkline_empty_when_no_turns(webapi_home):
    result = webapi.get_cloud_sparkline()
    assert result == [0] * 8


def test_post_monitor_pause_targets_os_home_not_kage_home(webapi_home, monkeypatch):
    from pathlib import Path
    captured = {}
    monkeypatch.setattr(webapi._monitor, "pause", lambda home: captured.setdefault("home", home) or True)
    webapi.post_monitor_pause()
    assert captured["home"] == Path.home()
    assert captured["home"] != webapi.KAGE_HOME


def test_post_monitor_resume_targets_os_home_not_kage_home(webapi_home, monkeypatch):
    from pathlib import Path
    captured = {}
    monkeypatch.setattr(webapi._monitor, "resume", lambda home: captured.setdefault("home", home) or True)
    webapi.post_monitor_resume()
    assert captured["home"] == Path.home()
    assert captured["home"] != webapi.KAGE_HOME


def test_get_providers_returns_sorted_keys():
    cfg = {"providers": {"zebra": {}, "alpha": {}, "mid-dle": {}}}
    assert webapi.get_providers(cfg) == ["alpha", "mid-dle", "zebra"]


def test_get_providers_empty_when_no_providers_key():
    assert webapi.get_providers({}) == []


def test_get_openrouter_usage_no_openrouter_provider_configured():
    cfg = {"providers": {"mistral": {"base_url": "https://api.mistral.ai/v1", "api_key_env": "MISTRAL_API_KEY"}}}
    result = webapi.get_openrouter_usage(cfg)
    assert result == {"available": False, "reason": "no openrouter provider configured"}


def test_get_openrouter_usage_env_var_not_set(monkeypatch):
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    result = webapi.get_openrouter_usage(cfg)
    assert result == {"available": False, "reason": "OPENROUTER_API_KEY not set"}


def test_get_openrouter_usage_success(monkeypatch):
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-123")
    monkeypatch.setattr(webapi._http, "_get", lambda url, headers=None, timeout=30: json.dumps({"data": {"usage": 1.5, "limit": 10.0, "limit_remaining": 8.5, "is_free_tier": True, "usage_daily": 0.1, "usage_weekly": 0.5, "usage_monthly": 1.2}}))
    monkeypatch.setattr(webapi, "_read_assistant_turns", lambda: [])
    result = webapi.get_openrouter_usage(cfg)
    assert result["available"] is True
    assert result["is_free_tier"] is True
    assert result["usage"] == 1.5
    assert result["limit"] == 10.0
    assert result["limit_remaining"] == 8.5
    assert result["usage_daily"] == 0.1
    assert result["usage_weekly"] == 0.5
    assert result["usage_monthly"] == 1.2
    assert result["free_tier_req_used_today"] == 0
    assert result["free_tier_req_cap_per_day"] == 50
    assert "note" in result


def test_get_openrouter_usage_handles_request_failure(monkeypatch):
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key-123")
    def _boom(url, headers=None, timeout=30):
        raise RuntimeError("connection refused")
    monkeypatch.setattr(webapi._http, "_get", _boom)
    result = webapi.get_openrouter_usage(cfg)
    assert result == {"available": False, "reason": "connection refused"}


def test_get_openrouter_usage_forwards_daily_weekly_monthly(monkeypatch):
    """All daily/weekly/monthly fields from the API must flow through."""
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(webapi._http, "_get", lambda url, headers=None, timeout=30: json.dumps({
        "data": {"usage": 0.5, "usage_daily": 0.1, "usage_weekly": 0.3, "usage_monthly": 0.5,
                 "limit": None, "limit_remaining": None, "is_free_tier": True}
    }))
    monkeypatch.setattr(webapi, "_read_assistant_turns", lambda: [])
    result = webapi.get_openrouter_usage(cfg)
    assert result["usage_daily"] == 0.1
    assert result["usage_weekly"] == 0.3
    assert result["usage_monthly"] == 0.5
    assert result["is_free_tier"] is True


def test_get_openrouter_usage_computes_req_used_today_from_session_turns(webapi_home, monkeypatch):
    """free_tier_req_used_today counts today's openrouter-* assistant turns.
    Uses a REAL init_schema() database (Cycle 28.1 real-schema test rule)."""
    import datetime as _dt_mod
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(webapi._http, "_get", lambda url, headers=None, timeout=30: json.dumps({
        "data": {"usage": 0.0, "is_free_tier": True}
    }))
    today = _dt_mod.datetime.now().astimezone().date().isoformat()
    yesterday = (_dt_mod.datetime.now().astimezone() - _dt_mod.timedelta(days=1)).date().isoformat()

    conn = webapi_home["store"].connect()
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s1", today + "T09:00:00", "personal", "kage", "openrouter-free", 0)
    )
    for i in range(3):
        conn.execute(
            "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("s1", i, None, "assistant", "ans", "[]", "openrouter-reason", today + "T10:0" + str(i) + ":00", 0)
        )
    conn.execute(
        "INSERT INTO sessions (session_id, created_at, identity, project, destination, deleted) VALUES (?, ?, ?, ?, ?, ?)",
        ("s2", yesterday + "T09:00:00", "personal", "kage", "openrouter-free", 0)
    )
    for i in range(2):
        conn.execute(
            "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ("s2", i, None, "assistant", "ans", "[]", "openrouter-free", yesterday + "T10:0" + str(i) + ":00", 0)
        )
    conn.execute(
        "INSERT INTO session_turns (session_id, idx, parent_idx, role, content, note_ids, destination, ts, deleted) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        ("s1", 10, None, "assistant", "ans", "[]", "claude-sonnet", today + "T11:00:00", 0)
    )
    conn.commit()
    conn.close()
    result = webapi.get_openrouter_usage(cfg)
    assert result["available"] is True
    assert result["free_tier_req_used_today"] == 3


def test_get_openrouter_usage_hides_req_cap_when_paid_tier(monkeypatch):
    """free_tier_req_cap_per_day must be absent when is_free_tier is False."""
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(webapi._http, "_get", lambda url, headers=None, timeout=30: json.dumps({
        "data": {"usage": 5.0, "usage_daily": 2.0, "usage_weekly": 10.0, "usage_monthly": 30.0,
                 "limit": 100.0, "limit_remaining": 70.0, "is_free_tier": False}
    }))
    monkeypatch.setattr(webapi, "_read_assistant_turns", lambda: [])
    result = webapi.get_openrouter_usage(cfg)
    assert result["is_free_tier"] is False
    assert "free_tier_req_cap_per_day" not in result
