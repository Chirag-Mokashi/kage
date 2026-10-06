import asyncio
import datetime as _dt
import json
import pytest
from kage import runtime, webapi
from kage import identity as _id
from kage.config import Config
from kage import warm as _warm


@pytest.fixture
def scout_home(tmp_path, monkeypatch):
    (tmp_path / "scout").mkdir()
    monkeypatch.setattr(runtime, "config", Config(tmp_path))
    return tmp_path


def _write_dispatch(home, provider, ts):
    """Simulate a cli.py (kage ask) dispatch — outcome:dispatched shape."""
    line = json.dumps({"ts": ts, "provider": provider, "outcome": "dispatched"})
    (home / "audit.jsonl").open("a").write(line + "\n")


def _write_serve_dispatch(home, destination, ts):
    """Simulate an engine.py (kage serve) dispatch — type:chat_dispatch shape."""
    line = json.dumps({"ts": ts, "type": "chat_dispatch", "destination": destination})
    (home / "audit.jsonl").open("a").write(line + "\n")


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
    config_path = runtime.config.config_path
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
    monkeypatch.setattr(webapi._lib, "approve", lambda approval_id: True)
    result = webapi.post_queue_approve("a1")
    assert result == {"ok": True}


def test_post_queue_approve_exception(webapi_home, monkeypatch):
    def _raise_1(approval_id):
        raise ValueError("boom")
    monkeypatch.setattr(webapi._lib, "approve", _raise_1)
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
    assert result == {"events": [], "todos": [], "todos_synthetic": True, "brief": None}


def test_get_today_arm_failure_returns_empty_events(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        raise RuntimeError("arm down")
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    result = asyncio.run(webapi.get_today("personal"))
    assert result == {"events": [], "todos": [], "todos_synthetic": True, "brief": None}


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
    home = webapi_home["home"]
    now = _dt.datetime.now().astimezone()
    session_ts = now.isoformat(timespec="seconds")
    week_old_ts = (now - _dt.timedelta(days=3)).isoformat(timespec="seconds")
    very_old_ts = (now - _dt.timedelta(days=30)).isoformat(timespec="seconds")
    for ts in [session_ts, week_old_ts, very_old_ts]:
        _write_dispatch(home, "claude", ts)
    result = webapi.get_limits()
    claude_family = next(f for f in result if f["provider"] == "claude")
    model = claude_family["models"][0]
    assert model["total"] == 3
    assert model["week"] == 2
    assert model["session"] == 1


def test_get_limits_excludes_local_destination(webapi_home):
    home = webapi_home["home"]
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    _write_dispatch(home, "ollama", now)
    result = webapi.get_limits()
    assert result == []


def test_get_limits_groups_by_vendor_family_and_flags_configured(webapi_home):
    config_data = {"providers": {"gemini-3-1-pro": {"model": "gemini-3.1-pro-preview"}}}
    webapi_home["home"].joinpath("config.json").write_text(json.dumps(config_data))
    home = webapi_home["home"]
    ts = "2026-07-17T10:00:00+05:30"
    _write_dispatch(home, "gemini-3-1-pro", ts)
    _write_dispatch(home, "gemini-removed-model", ts)
    result = webapi.get_limits()
    gemini_family = next(f for f in result if f["provider"] == "gemini")
    labels = {m["m"]: m for m in gemini_family["models"]}
    assert labels["3-1-pro"]["configured"] is True
    assert labels["removed-model"]["configured"] is False


def test_get_moving_line_computes_weekly_pct_local(webapi_home):
    home = webapi_home["home"]
    _write_dispatch(home, "ollama", "2026-07-06T10:00:00+00:00")
    _write_dispatch(home, "claude", "2026-07-06T11:00:00+00:00")
    _write_dispatch(home, "ollama", "2026-07-06T12:00:00+00:00")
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
    home = webapi_home["home"]
    now = _dt.datetime.now().astimezone()
    recent_ts = (now - _dt.timedelta(hours=1)).isoformat(timespec="seconds")
    old_ts = (now - _dt.timedelta(hours=30)).isoformat(timespec="seconds")
    _write_dispatch(home, "claude", recent_ts)
    _write_dispatch(home, "ollama", recent_ts)
    _write_dispatch(home, "claude", old_ts)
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
    assert captured["home"] != runtime.config.home


def test_post_monitor_resume_targets_os_home_not_kage_home(webapi_home, monkeypatch):
    from pathlib import Path
    captured = {}
    monkeypatch.setattr(webapi._monitor, "resume", lambda home: captured.setdefault("home", home) or True)
    webapi.post_monitor_resume()
    assert captured["home"] == Path.home()
    assert captured["home"] != runtime.config.home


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
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: [])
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
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: [])
    result = webapi.get_openrouter_usage(cfg)
    assert result["usage_daily"] == 0.1
    assert result["usage_weekly"] == 0.3
    assert result["usage_monthly"] == 0.5
    assert result["is_free_tier"] is True


def test_get_openrouter_usage_computes_req_used_today_from_audit_jsonl(webapi_home, monkeypatch):
    """free_tier_req_used_today counts today's openrouter-* dispatches from audit.jsonl."""
    import datetime as _dt_mod
    cfg = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.setattr(webapi._http, "_get", lambda url, headers=None, timeout=30: json.dumps({
        "data": {"usage": 0.0, "is_free_tier": True}
    }))
    home = webapi_home["home"]
    today = _dt_mod.datetime.now().astimezone().date().isoformat()
    yesterday = (_dt_mod.datetime.now().astimezone() - _dt_mod.timedelta(days=1)).date().isoformat()
    _write_dispatch(home, "openrouter-reason", today + "T10:00:00")
    _write_dispatch(home, "openrouter-reason", today + "T10:01:00")
    _write_dispatch(home, "openrouter-reason", today + "T10:02:00")
    _write_dispatch(home, "openrouter-free", yesterday + "T10:00:00")
    _write_dispatch(home, "openrouter-free", yesterday + "T10:01:00")
    _write_dispatch(home, "claude-sonnet", today + "T11:00:00")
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
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: [])
    result = webapi.get_openrouter_usage(cfg)
    assert result["is_free_tier"] is False
    assert "free_tier_req_cap_per_day" not in result


def test_get_limits_counts_serve_dispatch_events(webapi_home):
    """engine.py chat_dispatch shape (destination field) is counted."""
    home = webapi_home["home"]
    now = _dt.datetime.now().astimezone().isoformat(timespec="seconds")
    _write_serve_dispatch(home, "claude", now)
    _write_serve_dispatch(home, "claude", now)
    result = webapi.get_limits()
    claude_family = next(f for f in result if f["provider"] == "claude")
    assert claude_family["models"][0]["total"] == 2


def test_get_limits_includes_configured_but_unused_providers(webapi_home):
    """Zero-fill: configured providers appear even with no dispatches."""
    config_data = {"providers": {"openrouter-free": {}, "gemini": {}}}
    webapi_home["home"].joinpath("config.json").write_text(json.dumps(config_data))
    result = webapi.get_limits()
    providers = {f["provider"] for f in result}
    assert "openrouter" in providers
    assert "gemini" in providers
    for f in result:
        for m in f["models"]:
            assert m["total"] == 0


def test_get_limits_no_daily_cap_on_gemini(webapi_home):
    """daily_cap was removed from the backend; assert it is absent."""
    config_data = {"providers": {"gemini": {}}}
    webapi_home["home"].joinpath("config.json").write_text(json.dumps(config_data))
    result = webapi.get_limits()
    gemini_family = next(f for f in result if f["provider"] == "gemini")
    assert "daily_cap" not in gemini_family


# ---------------------------------------------------------------------------
# Cycle 42: _cached, _claude_oauth_token, get_claude_quota,
#           _gemini_oauth_token, get_gemini_quota, get_openrouter_usage pct
# ---------------------------------------------------------------------------

# -- _cached -----------------------------------------------------------------

def test_cached_calls_compute_once_on_cold_cache():
    count = [0]
    def compute():
        count[0] += 1
        return {"available": True, "data": "x"}
    r1 = webapi._cached("c1", compute)
    r2 = webapi._cached("c1", compute)
    assert count[0] == 1
    assert r1 == r2


def test_cached_ok_ttl_expires_after_180s(monkeypatch):
    times = iter([0.0, 181.0])
    class _T:
        def time(self): return next(times)
    monkeypatch.setattr(webapi, "time", _T())
    count = [0]
    def compute():
        count[0] += 1
        return {"available": True}
    webapi._cached("c2", compute)
    webapi._cached("c2", compute)
    assert count[0] == 2


def test_cached_ok_ttl_still_valid_at_179s(monkeypatch):
    times = iter([0.0, 179.0])
    class _T:
        def time(self): return next(times)
    monkeypatch.setattr(webapi, "time", _T())
    count = [0]
    def compute():
        count[0] += 1
        return {"available": True}
    webapi._cached("c3", compute)
    webapi._cached("c3", compute)
    assert count[0] == 1


def test_cached_error_ttl_expires_after_30s(monkeypatch):
    times = iter([0.0, 31.0])
    class _T:
        def time(self): return next(times)
    monkeypatch.setattr(webapi, "time", _T())
    count = [0]
    def compute():
        count[0] += 1
        return {"available": False, "reason": "err"}
    webapi._cached("c4", compute)
    webapi._cached("c4", compute)
    assert count[0] == 2


# -- _claude_oauth_token -----------------------------------------------------

def test_claude_oauth_token_nested_structure(monkeypatch):
    payload = json.dumps({"claudeAiOauth": {"accessToken": "sk-nested"}}).encode()
    monkeypatch.setattr(webapi.subprocess, "check_output", lambda *a, **kw: payload)
    assert webapi._claude_oauth_token() == "sk-nested"


def test_claude_oauth_token_flat_access_token(monkeypatch):
    payload = json.dumps({"accessToken": "flat-tok"}).encode()
    monkeypatch.setattr(webapi.subprocess, "check_output", lambda *a, **kw: payload)
    assert webapi._claude_oauth_token() == "flat-tok"


def test_claude_oauth_token_raw_string_fallback(monkeypatch):
    monkeypatch.setattr(webapi.subprocess, "check_output", lambda *a, **kw: b"sk-ant-not-json")
    assert webapi._claude_oauth_token() == "sk-ant-not-json"


def test_claude_oauth_token_subprocess_error_returns_none(monkeypatch):
    def _raise(*a, **kw):
        raise webapi.subprocess.CalledProcessError(1, "security")
    monkeypatch.setattr(webapi.subprocess, "check_output", _raise)
    assert webapi._claude_oauth_token() is None


def test_claude_oauth_token_timeout_returns_none(monkeypatch):
    def _raise(*a, **kw):
        raise webapi.subprocess.TimeoutExpired("security", 3)
    monkeypatch.setattr(webapi.subprocess, "check_output", _raise)
    assert webapi._claude_oauth_token() is None


# -- get_claude_quota --------------------------------------------------------

def test_get_claude_quota_no_token_returns_unavailable(monkeypatch):
    monkeypatch.setattr(webapi, "_claude_oauth_token", lambda: None)
    result = webapi.get_claude_quota()
    assert result["available"] is False
    assert "claude login" in result["reason"]


def test_get_claude_quota_success(monkeypatch):
    monkeypatch.setattr(webapi, "_claude_oauth_token", lambda: "tok")
    resp = json.dumps({
        "five_hour": {"utilization": 42, "resets_at": "2026-07-25T12:00:00Z"},
        "seven_day": {"utilization": 10, "resets_at": "2026-07-31T00:00:00Z"},
    })
    monkeypatch.setattr(webapi._http, "_get", lambda *a, **kw: resp)
    result = webapi.get_claude_quota()
    assert result["available"] is True
    assert result["five_hour"]["utilization"] == 42
    assert result["seven_day"]["utilization"] == 10


def test_get_claude_quota_http_error(monkeypatch):
    import http.client
    from urllib.error import HTTPError
    monkeypatch.setattr(webapi, "_claude_oauth_token", lambda: "tok")
    def _raise(*a, **kw):
        raise HTTPError("url", 401, "Unauthorized", http.client.HTTPMessage(), None)
    monkeypatch.setattr(webapi._http, "_get", _raise)
    result = webapi.get_claude_quota()
    assert result["available"] is False
    assert result["reason"] == "HTTP 401"


def test_get_claude_quota_network_error(monkeypatch):
    from urllib.error import URLError
    monkeypatch.setattr(webapi, "_claude_oauth_token", lambda: "tok")
    def _raise(*a, **kw):
        raise URLError("connection refused")
    monkeypatch.setattr(webapi._http, "_get", _raise)
    result = webapi.get_claude_quota()
    assert result["available"] is False
    assert result["reason"].startswith("network:")


def test_get_claude_quota_cached_on_second_call(monkeypatch):
    monkeypatch.setattr(webapi, "_claude_oauth_token", lambda: "tok")
    count = [0]
    def fake_get(*a, **kw):
        count[0] += 1
        return json.dumps({"five_hour": {"utilization": 5}})
    monkeypatch.setattr(webapi._http, "_get", fake_get)
    webapi.get_claude_quota()
    webapi.get_claude_quota()
    assert count[0] == 1


# -- _gemini_oauth_token -----------------------------------------------------

def test_gemini_oauth_token_no_file_returns_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(webapi.Path, "home", staticmethod(lambda: tmp_path))
    token, reason = webapi._gemini_oauth_token()
    assert token is None
    assert reason is not None
    assert "gemini-cli" in reason


def test_gemini_oauth_token_expired_returns_reason(tmp_path, monkeypatch):
    monkeypatch.setattr(webapi.Path, "home", staticmethod(lambda: tmp_path))
    creds_dir = tmp_path / ".gemini"
    creds_dir.mkdir()
    past_ms = int((_dt.datetime.now().timestamp() - 3600) * 1000)
    (creds_dir / "oauth_creds.json").write_text(json.dumps({
        "access_token": "tok", "expiry_date": past_ms
    }))
    token, reason = webapi._gemini_oauth_token()
    assert token is None
    assert reason is not None
    assert "expired" in reason


def test_gemini_oauth_token_valid(tmp_path, monkeypatch):
    monkeypatch.setattr(webapi.Path, "home", staticmethod(lambda: tmp_path))
    creds_dir = tmp_path / ".gemini"
    creds_dir.mkdir()
    future_ms = int((_dt.datetime.now().timestamp() + 3600) * 1000)
    (creds_dir / "oauth_creds.json").write_text(json.dumps({
        "access_token": "valid-tok", "expiry_date": future_ms
    }))
    token, reason = webapi._gemini_oauth_token()
    assert token == "valid-tok"
    assert reason is None


def test_gemini_oauth_token_invalid_json(tmp_path, monkeypatch):
    monkeypatch.setattr(webapi.Path, "home", staticmethod(lambda: tmp_path))
    creds_dir = tmp_path / ".gemini"
    creds_dir.mkdir()
    (creds_dir / "oauth_creds.json").write_text("not valid json")
    token, reason = webapi._gemini_oauth_token()
    assert token is None
    assert reason is not None
    assert "not valid JSON" in reason


def test_gemini_oauth_token_missing_access_token(tmp_path, monkeypatch):
    monkeypatch.setattr(webapi.Path, "home", staticmethod(lambda: tmp_path))
    creds_dir = tmp_path / ".gemini"
    creds_dir.mkdir()
    future_ms = int((_dt.datetime.now().timestamp() + 3600) * 1000)
    (creds_dir / "oauth_creds.json").write_text(json.dumps({"expiry_date": future_ms}))
    token, reason = webapi._gemini_oauth_token()
    assert token is None
    assert reason is not None
    assert "access_token" in reason


# -- get_gemini_quota --------------------------------------------------------

def test_get_gemini_quota_no_token(monkeypatch):
    monkeypatch.setattr(webapi, "_gemini_oauth_token", lambda: (None, "no creds"))
    result = webapi.get_gemini_quota()
    assert result["available"] is False
    assert result["reason"] == "no creds"


def test_get_gemini_quota_success(monkeypatch):
    monkeypatch.setattr(webapi, "_gemini_oauth_token", lambda: ("tok", None))
    quotas = [{"modelId": "models/gemini-2.0-flash", "remainingFraction": 0.6, "resetTime": "2026-07-26T00:00:00Z"}]
    monkeypatch.setattr(webapi._http, "_post_json", lambda *a, **kw: {"quotas": quotas})
    result = webapi.get_gemini_quota()
    assert result["available"] is True
    assert len(result["quotas"]) == 1
    assert result["quotas"][0]["modelId"] == "models/gemini-2.0-flash"


def test_get_gemini_quota_http_error(monkeypatch):
    import http.client
    from urllib.error import HTTPError
    monkeypatch.setattr(webapi, "_gemini_oauth_token", lambda: ("tok", None))
    def _raise(*a, **kw):
        raise HTTPError("url", 403, "Forbidden", http.client.HTTPMessage(), None)
    monkeypatch.setattr(webapi._http, "_post_json", _raise)
    result = webapi.get_gemini_quota()
    assert result["available"] is False
    assert result["reason"] == "HTTP 403"


def test_get_gemini_quota_cached(monkeypatch):
    monkeypatch.setattr(webapi, "_gemini_oauth_token", lambda: ("tok", None))
    count = [0]
    def fake_post(*a, **kw):
        count[0] += 1
        return {"quotas": []}
    monkeypatch.setattr(webapi._http, "_post_json", fake_post)
    webapi.get_gemini_quota()
    webapi.get_gemini_quota()
    assert count[0] == 1


# -- get_openrouter_usage pct fields -----------------------------------------

_OR_CFG = {"providers": {"openrouter-free": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OR_KEY"}}}


def test_get_openrouter_usage_free_tier_pct_used_today(monkeypatch):
    monkeypatch.setenv("OR_KEY", "k")
    today = _dt.datetime.now().astimezone().date().isoformat()
    dispatches = [("openrouter-reason", today + "T10:00:00")] * 5
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: dispatches)
    monkeypatch.setattr(webapi._http, "_get", lambda *a, **kw: json.dumps({"data": {"is_free_tier": True}}))
    result = webapi.get_openrouter_usage(_OR_CFG)
    assert result["pct_used_today"] == 10
    assert result["free_tier_req_cap_per_day"] == 50


def test_get_openrouter_usage_paid_tier_pct_used(monkeypatch):
    monkeypatch.setenv("OR_KEY", "k")
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: [])
    monkeypatch.setattr(webapi._http, "_get", lambda *a, **kw: json.dumps({"data": {
        "is_free_tier": False, "limit": 100.0, "limit_remaining": 25.0
    }}))
    result = webapi.get_openrouter_usage(_OR_CFG)
    assert result["pct_used"] == 75
    assert "pct_used_today" not in result


def test_get_openrouter_usage_paid_tier_no_limit(monkeypatch):
    monkeypatch.setenv("OR_KEY", "k")
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: [])
    monkeypatch.setattr(webapi._http, "_get", lambda *a, **kw: json.dumps({"data": {"is_free_tier": False}}))
    result = webapi.get_openrouter_usage(_OR_CFG)
    assert "pct_used" not in result
    assert "pct_used_today" not in result


def test_get_openrouter_usage_free_tier_zero_requests(monkeypatch):
    monkeypatch.setenv("OR_KEY", "k")
    monkeypatch.setattr(webapi, "_read_dispatch_turns", lambda: [])
    monkeypatch.setattr(webapi._http, "_get", lambda *a, **kw: json.dumps({"data": {"is_free_tier": True}}))
    result = webapi.get_openrouter_usage(_OR_CFG)
    assert result["pct_used_today"] == 0


def test_get_monitor_digest_returns_file_contents(webapi_home):
    monitor_dir = webapi_home["home"] / "monitor"
    monitor_dir.mkdir()
    today = _dt.date.today().isoformat()
    (monitor_dir / f"{today}.md").write_text("hello world\nfoo bar")
    result = webapi.get_monitor_digest()
    assert result["date"] == today
    assert result["markdown"] == "hello world\nfoo bar"
    assert result["wc"] == 4
    assert result["identity"] == "personal"


def test_get_monitor_digest_absent_file_returns_empty(webapi_home):
    (webapi_home["home"] / "monitor").mkdir()
    result = webapi.get_monitor_digest()
    assert result["markdown"] == ""
    assert result["wc"] == 0


def test_get_monitor_digest_days_back(webapi_home):
    monitor_dir = webapi_home["home"] / "monitor"
    monitor_dir.mkdir()
    yesterday = (_dt.date.today() - _dt.timedelta(days=1)).isoformat()
    (monitor_dir / f"{yesterday}.md").write_text("yesterday content")
    result = webapi.get_monitor_digest(days_back=1)
    assert result["date"] == yesterday
    assert result["markdown"] == "yesterday content"


def test_get_monitor_activity_aggregates_and_filters_identity(monkeypatch):
    events = [
        {"ts": 1000.0, "app": "Safari", "bundle": "com.apple.Safari", "duration": 30.0, "identity": "personal"},
        {"ts": 1031.0, "app": "Safari", "bundle": "com.apple.Safari", "duration": 0.0,  "identity": "personal"},
        {"ts": 1062.0, "app": "Slack",  "bundle": "com.slack.Slack",  "duration": 20.0, "identity": "work"},
    ]
    monkeypatch.setattr(webapi._observe, "read_observe_log", lambda hours: events)
    result = webapi.get_monitor_activity(hours=24, identity="personal")
    assert len(result["apps"]) == 1
    assert result["apps"][0]["bundle"] == "com.apple.Safari"
    assert result["apps"][0]["minutes"] == round(40.0 / 60, 1)
    assert result["total_active_minutes"] == round(40.0 / 60, 1)
    assert result["identity"] == "personal"


def test_get_monitor_activity_counts_afk_gaps(monkeypatch):
    events = [
        {"ts": 1000.0, "app": "A", "bundle": "a", "duration": 10.0, "identity": "personal"},
        {"ts": 1001.0, "app": "A", "bundle": "a", "duration": 10.0, "identity": "personal"},
        {"ts": 1300.0, "app": "A", "bundle": "a", "duration": 10.0, "identity": "personal"},
    ]
    monkeypatch.setattr(webapi._observe, "read_observe_log", lambda hours: events)
    result = webapi.get_monitor_activity(hours=24, identity="personal")
    assert result["afk_gap_count"] == 1


def test_get_monitor_observations_sorts_descending_and_limits(monkeypatch):
    events = [{"ts": float(t), "app": "A", "bundle": "a", "duration": 5.0, "identity": "personal"} for t in [100, 200, 300, 400, 500]]
    monkeypatch.setattr(webapi._observe, "read_observe_log", lambda hours: events)
    result = webapi.get_monitor_observations(hours=1, limit=3, identity="personal")
    assert result["total"] == 5
    assert len(result["events"]) == 3
    assert result["events"][0]["ts"] == 500.0


def test_get_monitor_observations_filters_identity(monkeypatch):
    events = [
        {"ts": 1.0, "app": "A", "bundle": "a", "duration": 5.0, "identity": "personal"},
        {"ts": 2.0, "app": "B", "bundle": "b", "duration": 5.0, "identity": "personal"},
        {"ts": 3.0, "app": "C", "bundle": "c", "duration": 5.0, "identity": "work"},
        {"ts": 4.0, "app": "D", "bundle": "d", "duration": 5.0, "identity": "work"},
    ]
    monkeypatch.setattr(webapi._observe, "read_observe_log", lambda hours: events)
    result = webapi.get_monitor_observations(hours=24, limit=50, identity="work")
    assert result["total"] == 2
    assert all(e["identity"] == "work" for e in result["events"])


def test_get_scout_digest_today_happy_path(scout_home):
    import datetime
    md = """# Scout Report — {today}

## Tier 1 — Actionable

### [arxiv] Paper One
**Tech relevance:** Introduces novel LLM defense mechanisms.
**Source:** https://arxiv.org/abs/1234
**Cycle candidate:** [x] yes

### [github] repo/two
**Tech relevance:** Minimal example repo.
**Cycle candidate:** [-] no

## Tier 2 — Good to Know

### [hn] Thread Three
**What happened:** Interesting discussion about AI.
**Source:** https://news.ycombinator.com/item?id=1
**Cycle candidate:** [ ] undecided
""".format(today=datetime.date.today().isoformat())
    (scout_home / "scout" / (datetime.date.today().isoformat() + ".md")).write_text(md)
    d = webapi.get_scout_digest()
    assert d["mode"] == "today"
    assert len(d["cards"]) == 3
    assert d["counts"] == {"tier1": 2, "tier2": 1, "total": 3, "with_url": 2, "without_url": 1, "candidates": 1}
    assert d["cards"][0]["cycle_candidate"] is True
    assert d["cards"][1]["cycle_candidate"] is False
    assert d["cards"][2]["cycle_candidate"] is False
    assert d["cards"][0]["excerpt"] != ""
    assert d["cards"][2]["excerpt"] != ""
    assert d["tier_headings"]["1"] != ""
    assert d["tier_headings"]["2"] != ""


def test_get_scout_digest_missing_falls_back_to_bootstrap(scout_home):
    (scout_home / "scout" / "bootstrap.md").write_text("1. Entry one\n2. Entry two\n")
    d = webapi.get_scout_digest()
    assert d["mode"] == "bootstrap"
    assert d["cards"] == []
    assert d["counts"]["tier1"] == 0
    assert d["counts"]["tier2"] == 0
    assert d["wc"] > 0


def test_get_scout_digest_empty_when_no_report(scout_home):
    d = webapi.get_scout_digest()
    assert d["mode"] == "empty"
    assert d["markdown"] == ""
    assert d["cards"] == []
    assert d["wc"] == 0


def test_get_scout_digest_days_back_no_walk(scout_home):
    import datetime
    day2 = datetime.date.today() - datetime.timedelta(days=2)
    (scout_home / "scout" / (day2.isoformat() + ".md")).write_text("### [hn] anything\n")
    d = webapi.get_scout_digest(days_back=1)
    assert d["mode"] == "empty"


def test_get_scout_digest_url_missing_and_unsafe(scout_home):
    import datetime
    md = """# Scout Report — {today}

## Tier 1 — Actionable

### [hn] Card A
**Tech relevance:** No URL here.
**Cycle candidate:** [-] no

### [hn] Card B
**Source:** javascript:alert(1)
**Tech relevance:** Unsafe URL.
**Cycle candidate:** [-] no

### [hn] Card C
**Source:** http://legit.example.com/
**Tech relevance:** Legit URL.
**Cycle candidate:** [-] no
""".format(today=datetime.date.today().isoformat())
    (scout_home / "scout" / (datetime.date.today().isoformat() + ".md")).write_text(md)
    d = webapi.get_scout_digest()
    assert d["cards"][0]["url"] == ""
    assert d["cards"][1]["url"] == ""
    assert d["cards"][2]["url"] == "http://legit.example.com/"


def test_get_scout_digest_card_regex_matches_scout_module(scout_home):
    # ADK import happens at test-execution time, not collection time
    # If this test fails, update _SCOUT_CARD_HEADER in webapi.py to match scout.py
    import kage.scout
    assert webapi._SCOUT_CARD_HEADER.pattern == kage.scout._CARD_HEADER.pattern


def test_get_scout_digest_days_back_past_mode(scout_home):
    import datetime
    yesterday = datetime.date.today() - datetime.timedelta(days=1)
    (scout_home / "scout" / (yesterday.isoformat() + ".md")).write_text(
        "# Scout Report\n## Tier 1 — Actionable\n### [hn] Old News\n**Tech relevance:** x\n**Cycle candidate:** [-] no\n"
    )
    d = webapi.get_scout_digest(days_back=1)
    assert d["mode"] == "past"
    assert d["date"] == yesterday.isoformat()


# ── screen self-report view-id dispatch (Cycle 61 Slice 3) ────────────────────

def test_view_handlers_key_set_is_exactly_v1_scope():
    """The pitch's own drift guard: the closed dict must not silently grow beyond
    the views locked for this scope without a matching test case. 'queue' and
    'wall_integrity' were added in Cycle 66 once get_queue/get_wall_integrity
    became identity-scoped (A6) -- see the comment history on _VIEW_HANDLERS."""
    assert set(webapi._VIEW_HANDLERS.keys()) == {"limits", "queue", "wall_integrity"}


def test_get_screen_view_queue_is_identity_scoped(monkeypatch):
    """Direct regression guard for the exact Cycle 61 finding this wiring closes:
    a self-report 'queue' view for one identity must never surface a DIFFERENT
    identity's pending item."""
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [
        {"id": "a1", "action": "create", "write_identity": "personal", "identity_state": "resolved", "sanitized_preview": "personal item"},
        {"id": "a2", "action": "create", "write_identity": "school", "identity_state": "resolved", "sanitized_preview": "school item"},
    ])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [])
    monkeypatch.setattr(webapi._calendar_write, "get_queue", lambda: [])
    result = webapi.get_screen_view("queue", "personal")
    assert "personal item" in result
    assert "school item" not in result


def test_get_screen_view_wall_integrity_is_identity_scoped(webapi_home):
    """Same regression guard as above, for the 'wall_integrity' view."""
    audit_path = webapi_home["home"] / "audit.jsonl"
    audit_path.write_text(
        json.dumps({"type": "arm_blocked", "ts": "2026-09-05T09:00:00", "identity": "personal"}) + "\n"
        + json.dumps({"type": "arm_blocked", "ts": "2026-09-05T09:01:00", "identity": "school"}) + "\n"
    )
    result = webapi.get_screen_view("wall_integrity", "personal")
    assert json.loads(result) == [{"identity": "personal", "blocked_n": 1}]
    assert "school" not in result


def test_get_screen_view_dispatches_known_id(monkeypatch):
    monkeypatch.setitem(webapi._VIEW_HANDLERS, "limits", lambda identity: {"a": 1})
    result = webapi.get_screen_view("limits", "personal")
    assert json.loads(result) == {"a": 1}


def test_get_screen_view_rejects_unknown_id():
    assert webapi.get_screen_view("nope", "personal") == ""


def test_get_screen_view_rejects_parameterized_shaped_id():
    """audit/scout-digest-shaped ids need a client-supplied day/hours param and are
    explicitly out of v1 scope (S3.2) -- must be rejected like any other unknown
    id, never silently accepted via a getattr-style guess."""
    assert webapi.get_screen_view("audit", "personal") == ""
    assert webapi.get_screen_view("scout_digest", "personal") == ""


def test_get_screen_view_empty_id_rejected():
    assert webapi.get_screen_view("", "personal") == ""


def test_get_screen_view_handler_exception_returns_empty(monkeypatch):
    def _boom(identity):
        raise RuntimeError("panel data unavailable")
    monkeypatch.setitem(webapi._VIEW_HANDLERS, "limits", _boom)
    assert webapi.get_screen_view("limits", "personal") == ""


def test_get_audit_scopes_by_identity(webapi_home):
    audit_path = webapi_home["home"] / "audit.jsonl"
    audit_path.write_text(
        json.dumps({"type": "egress", "ts": "2026-09-05T09:00:00", "identity": "personal", "detail": "personal-secret"}) + "\n"
        + json.dumps({"type": "egress", "ts": "2026-09-05T09:01:00", "identity": "school", "detail": "school-secret"}) + "\n"
        + json.dumps({"type": "egress", "ts": "2026-09-05T09:02:00", "detail": "no-identity-record"}) + "\n"
    )
    result = webapi.get_audit(identity="personal")
    assert result["total"] == 1
    assert result["rows"][0]["detail"] == "personal-secret"
    assert "school-secret" not in json.dumps(result)
    assert "no-identity-record" not in json.dumps(result)
    result = webapi.get_audit()
    assert result["total"] == 3


def test_get_wall_integrity_scopes_by_identity(webapi_home):
    audit_path = webapi_home["home"] / "audit.jsonl"
    audit_path.write_text(
        json.dumps({"type": "arm_blocked", "ts": "2026-09-05T09:00:00", "identity": "personal"}) + "\n"
        + json.dumps({"type": "arm_blocked", "ts": "2026-09-05T09:01:00", "identity": "personal"}) + "\n"
        + json.dumps({"type": "arm_blocked", "ts": "2026-09-05T09:02:00", "identity": "school"}) + "\n"
    )
    result = webapi.get_wall_integrity(identity="personal")
    assert result == [{"identity": "personal", "blocked_n": 2}]
    assert "school" not in json.dumps(result)
    result = webapi.get_wall_integrity()
    identities_seen = {row["identity"] for row in result}
    assert identities_seen == {"personal", "school"}


def test_get_queue_librarian_scopes_by_identity(monkeypatch):
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [
        {"id": "a1", "action": "create", "write_identity": "personal", "identity_state": "resolved", "sanitized_preview": "personal item"},
        {"id": "a2", "action": "create", "write_identity": "school", "identity_state": "resolved", "sanitized_preview": "school item"},
    ])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [])
    monkeypatch.setattr(webapi._calendar_write, "get_queue", lambda: [])
    result = webapi.get_queue(identity="personal")
    assert len(result["librarian"]) == 1
    assert result["librarian"][0]["id"] == "a1"
    assert "school item" not in json.dumps(result)
    result = webapi.get_queue()
    assert len(result["librarian"]) == 2


def test_get_queue_excludes_delete_action_items_when_identity_given(monkeypatch):
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [
        {"id": "d1", "action": "delete", "write_identity": None, "identity_state": "n/a", "sanitized_preview": "delete this note"},
    ])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [])
    monkeypatch.setattr(webapi._calendar_write, "get_queue", lambda: [])
    result = webapi.get_queue(identity="personal")
    assert result["librarian"] == []
    result = webapi.get_queue()
    assert len(result["librarian"]) == 1


def test_get_queue_excludes_calendar_and_privacy_items_when_identity_given(monkeypatch):
    monkeypatch.setattr(webapi._lib, "list_pending_approvals", lambda: [])
    monkeypatch.setattr(webapi._gate, "load_queue", lambda: [
        {"id": "p1", "status": "pending", "value": "some-secret-value", "type": "email"},
    ])
    monkeypatch.setattr(webapi._calendar_write, "get_queue", lambda: [
        {"title": "some-calendar-title", "status": "pending"},
    ])
    result = webapi.get_queue(identity="personal")
    assert result["calendar"] == []
    assert result["privacy"] == []
    assert "some-secret-value" not in json.dumps(result)
    assert "some-calendar-title" not in json.dumps(result)
    result = webapi.get_queue()
    assert len(result["calendar"]) == 1
    assert len(result["privacy"]) == 1


def test_get_today_reads_morning_brief_todos_and_text(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("# Morning brief\nAll checks green.\n- [ ] Tap away-on\n- [x] Dock the phone\n")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos_synthetic"] is False
    assert result["todos"] == [{"text": "Tap away-on", "done": False, "date": None, "source": "brief"}, {"text": "Dock the phone", "done": True, "date": None, "source": "brief"}]
    assert result["brief"] == "# Morning brief\nAll checks green."

def test_get_today_accepts_star_uppercase_and_indented_todos(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("* [X] Star upper\n  - [ ] Indented open\n")
    result = asyncio.run(webapi.get_today("personal"))
    assert [(t["text"], t["done"]) for t in result["todos"]] == [("Star upper", True), ("Indented open", False)]
    assert result["brief"] == ""

@pytest.mark.parametrize("bad_identity", ["../secret", "../../secret", "a/b", "Personal", "", "x" * 65, "../morning/personal", "personal\x00"])
def test_get_today_rejects_unsafe_identity_without_reading_files(monkeypatch, bad_identity):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    (morning / "a").mkdir(parents=True)
    for decoy in (runtime.config.home / "state" / "secret.md", runtime.config.home / "secret.md", morning / "a" / "b.md"):
        decoy.write_text("- [ ] LEAKED\n")
    (morning / "personal.md").write_text("- [ ] PERSONAL-ONLY\n")
    result = asyncio.run(webapi.get_today(bad_identity))
    assert result["todos_synthetic"] is True
    assert result["todos"] == []
    assert result["brief"] is None


def test_get_today_rejects_symlink_escaping_morning_dir(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    outside = runtime.config.home / "outside.md"
    outside.write_text("- [ ] LEAKED\n")
    (morning / "personal.md").symlink_to(outside)
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos_synthetic"] is True
    assert result["brief"] is None

def test_get_today_undecodable_brief_degrades_without_raising(monkeypatch):
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_bytes(b"\xff\xfe\xfa not utf-8")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos_synthetic"] is True
    assert result["brief"] is None


def test_get_today_parses_a_dated_entry(monkeypatch):
    """Proves that a dated entry is parsed correctly."""
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("- [ ] 2026-09-30 ship the workbench\n")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos"] == [{"text": "ship the workbench", "done": False, "date": "2026-09-30", "source": "brief"}]


def test_get_today_treats_an_impossible_day_as_plain_text(monkeypatch):
    """Proves that an impossible day is treated as plain text."""
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("- [ ] 2026-09-31 the ninth month has thirty days\n")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos"] == [{"text": "2026-09-31 the ninth month has thirty days", "done": False, "date": None, "source": "brief"}]


def test_get_today_entry_retains_original_text(monkeypatch):
    """Confirms an entry containing only a date retains its original text without a day stamp."""
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("- [ ] 2026-09-30\n")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos"] == [{"text": "2026-09-30", "done": False, "date": None, "source": "brief"}]
    assert result["todos"][0]["text"] != ""


def test_get_today_text_remains_unchanged_without_stamp(monkeypatch):
    """Verifies the entry's text remains unchanged with no day stamp added."""
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("- [x] 2026 was a long year\n")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos"] == [{"text": "2026 was a long year", "done": True, "date": None, "source": "brief"}]


def test_get_today_stamp_followed_only_by_spaces_is_not_a_stamp(monkeypatch):
    """Proves that a stamp followed by only whitespace is not split into a stamp and empty text."""
    async def fake_call_arm(arm_name, question, identity, timeout=30.0):
        return "No events today or tomorrow."
    monkeypatch.setattr(webapi._arms, "_call_arm", fake_call_arm)
    morning = runtime.config.home / "state" / "morning"
    morning.mkdir(parents=True)
    (morning / "personal.md").write_text("- [ ] 2026-09-30   \n")
    result = asyncio.run(webapi.get_today("personal"))
    assert result["todos"] == [{"text": "2026-09-30", "done": False, "date": None, "source": "brief"}]
    assert result["todos"][0]["text"].strip() != ""


def test_normalize_quota_live_shape_keeps_session_and_flags_missing_weekly():
    raw = {"five_hour": {"utilization": 23.0, "resets_at": "2026-10-02T20:20:00Z"}, "seven_day": None}
    result = webapi._normalize_quota(raw)
    assert result["session"]["percent"] == 23.0
    assert result["session"]["resets_at"] == "2026-10-02T20:20:00Z"
    assert result["session"]["kind"] is None
    assert result["weekly"] is None
    assert result["error"] == "no weekly limit in either shape"
    assert result["source"] == "flat"


def test_normalize_quota_limits_shape_records_the_weekly_kind():
    raw = {"limits": [{"kind": "session", "percent": 4, "resets_at": "a"}, {"kind": "weekly_scoped", "percent": 18, "resets_at": "b"}]}
    result = webapi._normalize_quota(raw)
    assert result["seat"] == "uni"
    assert result["weekly"]["percent"] == 18.0
    assert result["weekly"]["kind"] == "weekly_scoped"
    assert result["source"] == "limits"
    assert result["error"] is None


def test_normalize_quota_limits_wins_over_flat_when_both_present():
    raw = {"limits": [{"kind": "session", "percent": 4, "resets_at": "a"}, {"kind": "weekly_all", "percent": 18, "resets_at": "b"}], "five_hour": {"utilization": 99, "resets_at": "flat"}, "seven_day": {"utilization": 99, "resets_at": "flat"}}
    result = webapi._normalize_quota(raw)
    assert result["session"]["resets_at"] == "a"
    assert result["weekly"]["percent"] == 18.0


def test_seat_comes_from_limit_kind_never_a_folder_name():
    assert webapi._seat({"limits": [{"kind": "weekly_scoped"}]}) == "uni"
    assert webapi._seat({"limits": [{"kind": "weekly_all"}]}) == "pro"
    assert webapi._seat({"limits": []}) == "unknown"
    assert webapi._seat({}) == "unknown"
    assert webapi._seat({"limits": [{"kind": "session"}]}) == "unknown"


def test_normalize_quota_never_raises_on_malformed_input():
    inputs = [None, 5, "x", [], {}, {"limits": 5}, {"limits": "abc"}, {"limits": [None]}, {"limits": [{"kind": None}]}]
    for raw in inputs:
        result = webapi._normalize_quota(raw)
        assert isinstance(result, dict)
        assert isinstance(webapi._seat(raw), str)


def test_normalize_quota_preserves_a_null_reset_time():
    raw = {"five_hour": {"utilization": 23.0, "resets_at": None}, "seven_day": None}
    result = webapi._normalize_quota(raw)
    assert result["session"]["resets_at"] is None


def test_normalize_quota_treats_a_weekly_without_a_number_as_missing():
    raw = {"five_hour": {"utilization": 1}, "seven_day": {}}
    result = webapi._normalize_quota(raw)
    assert result["weekly"] is None
    assert result["error"] == "no weekly limit in either shape"


def test_same_seat_detects_one_account_read_twice():
    result1 = webapi._normalize_quota({"limits": [{"kind": "session", "percent": 4, "resets_at": "a"}, {"kind": "weekly_scoped", "percent": 18, "resets_at": "b"}]})
    assert webapi._same_seat(result1, result1) is True
    result2 = webapi._normalize_quota({"limits": [{"kind": "session", "percent": 9, "resets_at": "c"}, {"kind": "weekly_all", "percent": 1, "resets_at": "d"}]})
    assert webapi._same_seat(result1, result2) is False
    assert webapi._same_seat("x", result1) is False


# test_redact_removes_a_known_secret
def test_redact_removes_a_known_secret():
    assert webapi._redact("Bearer sk-SECRET tail", "sk-SECRET") == "Bearer <redacted> tail"
    assert webapi._redact("nothing here", None) == "nothing here"
    assert webapi._redact("nothing here", "") == "nothing here"
    assert webapi._redact(12345, None) == "12345"


# test_claude_oauth_token_never_returns_the_whole_blob
def test_claude_oauth_token_never_returns_the_whole_blob(monkeypatch):
    json_text = '{"claudeAiOauthRENAMED": {"accessToken": "sk-ant-SECRET", "refreshToken": "sk-ant-REFRESH"}}'
    monkeypatch.setattr(webapi.subprocess, 'check_output', lambda *args, **kwargs: json_text.encode())
    result = webapi._claude_oauth_token()
    assert result is None
    assert result != json_text
    assert "refreshToken" not in str(result)


# test_claude_oauth_token_still_reads_a_normal_blob
def test_claude_oauth_token_still_reads_a_normal_blob(monkeypatch):
    json_text = '{"claudeAiOauth": {"accessToken": "sk-ant-REAL"}}'
    monkeypatch.setattr(webapi.subprocess, 'check_output', lambda *args, **kwargs: json_text.encode())
    result = webapi._claude_oauth_token()
    assert result == "sk-ant-REAL"
    monkeypatch.setattr(webapi.subprocess, 'check_output', lambda *args, **kwargs: b'sk-ant-bare')
    result = webapi._claude_oauth_token()
    assert result == "sk-ant-bare"


# test_claude_quota_audit_never_contains_the_credential
def test_claude_quota_audit_never_contains_the_credential(monkeypatch):
    audit_records = []
    monkeypatch.setattr(webapi, '_claude_oauth_token', lambda: "sk-ant-oat01-SECRET")
    def _raise_with_secret(*args, **kwargs):
        raise ValueError("Invalid header value b'Bearer sk-ant-oat01-SECRET'")
    monkeypatch.setattr(webapi._http, '_get', _raise_with_secret)
    monkeypatch.setattr(webapi, '_write_audit', lambda record: audit_records.append(record))
    result = webapi.get_claude_quota()
    assert len(audit_records) == 1
    assert "sk-ant-oat01-SECRET" not in audit_records[0]["reason"]
    assert "<redacted>" in audit_records[0]["reason"]
    assert "sk-ant-oat01-SECRET" not in result["reason"]
    assert not result["available"]


# test_claude_quota_audit_keeps_its_other_fields
def test_claude_quota_audit_keeps_its_other_fields(monkeypatch):
    audit_records = []
    monkeypatch.setattr(webapi, '_claude_oauth_token', lambda: "sk-ant-oat01-SECRET")
    def _raise_with_secret(*args, **kwargs):
        raise ValueError("Invalid header value b'Bearer sk-ant-oat01-SECRET'")
    monkeypatch.setattr(webapi._http, '_get', _raise_with_secret)
    monkeypatch.setattr(webapi, '_write_audit', lambda record: audit_records.append(record))
    webapi.get_claude_quota()
    assert audit_records[0]["type"] == "quota_check"
    assert audit_records[0]["provider"] == "claude"
    assert audit_records[0]["outcome"] == "error"
    assert "ts" in audit_records[0]


def test_newer_shape_session_survives_old():
    # older shape used to overwrite newer when newer had no weekly
    raw = {
        "limits": [{"kind": "session", "percent": 73, "resets_at": "LIMITS-TRUTH"}],
        "five_hour": {"utilization": 9.0, "resets_at": "FLAT-STALE"},
        "seven_day": None,
    }
    result = webapi._normalize_quota(raw)
    assert result["session"] == {"percent": 73.0, "resets_at": "LIMITS-TRUTH", "kind": "session"}
    assert result["source"] == "limits"


def test_one_slot_from_each_shape_reports_mixed():
    # older shape filled weekly, newer filled session
    raw = {
        "limits": [{"kind": "session", "percent": 73, "resets_at": "LIMITS-TRUTH"}],
        "five_hour": None,
        "seven_day": {"utilization": 85.0, "resets_at": "FLAT-STALE"},
    }
    result = webapi._normalize_quota(raw)
    assert result["session"] == {"percent": 73.0, "resets_at": "LIMITS-TRUTH", "kind": "session"}
    assert result["weekly"] == {"percent": 85.0, "resets_at": "FLAT-STALE", "kind": None}
    assert result["source"] == "mixed"


def test_older_shape_filling_both_slots_reports_flat():
    # older shape filled both slots
    raw = {
        "five_hour": {"utilization": 73.0, "resets_at": "FLAT-STALE"},
        "seven_day": {"utilization": 85.0, "resets_at": "FLAT-STALE"},
    }
    result = webapi._normalize_quota(raw)
    assert result["source"] == "flat"
    assert result["source"] != "mixed"


def test_two_different_accounts_are_never_collapsed():
    # two results with same numbers but different seat
    result1 = webapi._normalize_quota({"limits": [{"kind": "session", "percent": 0, "resets_at": None}, {"kind": "weekly_scoped", "percent": 0, "resets_at": None}]})
    result2 = webapi._normalize_quota({"limits": [{"kind": "session", "percent": 0, "resets_at": None}, {"kind": "weekly_all", "percent": 0, "resets_at": None}]})
    assert result1["seat"] == "uni"
    assert result2["seat"] == "pro"
    assert not webapi._same_seat(result1, result2)
    assert not webapi._same_seat(
        {"seat": "account1", "session": {"percent": 0, "resets_at": None}, "weekly": {"percent": 0, "resets_at": None}},
        {"seat": "account2", "session": {"percent": 0, "resets_at": None}, "weekly": {"percent": 0, "resets_at": None}},
    )
    result3 = webapi._normalize_quota({"limits": [{"kind": "session", "percent": 4, "resets_at": "2026-10-02T20:20:00Z"}, {"kind": "weekly_scoped", "percent": 4, "resets_at": "2026-10-02T20:20:00Z"}]})
    result4 = webapi._normalize_quota({"limits": [{"kind": "session", "percent": 4, "resets_at": "2026-10-02T20:20:00Z"}, {"kind": "weekly_all", "percent": 4, "resets_at": "2026-10-02T20:20:00Z"}]})
    assert not webapi._same_seat(result3, result4)




def test_without_reset_marker_no_duplicate_claimed():
    # no reset marker, so no duplicate
    result1 = webapi._normalize_quota({"five_hour": {"utilization": 0, "resets_at": None}, "seven_day": {"utilization": 0, "resets_at": None}})
    result2 = webapi._normalize_quota({"five_hour": {"utilization": 0, "resets_at": None}, "seven_day": {"utilization": 0, "resets_at": None}})
    assert result1["seat"] == "unknown"
    assert result2["seat"] == "unknown"
    assert result1["weekly"] is not None
    assert result2["weekly"] is not None
    assert not webapi._same_seat(result1, result2)
    result3 = webapi._normalize_quota({"five_hour": {"utilization": 4, "resets_at": "2026-10-02T20:20:00Z"}, "seven_day": {"utilization": 4, "resets_at": "2026-10-02T20:20:00Z"}})
    result4 = webapi._normalize_quota({"five_hour": {"utilization": 4, "resets_at": "2026-10-02T20:20:00Z"}, "seven_day": {"utilization": 4, "resets_at": "2026-10-02T20:20:00Z"}})
    assert webapi._same_seat(result3, result4)




def test_no_exception_on_hostile_input():
    # test _normalize_quota on hostile input
    for raw in [None, 5, "x", [], {}, {"limits": 5}, {"limits": [None]}, {"limits": [{"kind": None}]}]:
        result = webapi._normalize_quota(raw)
        assert isinstance(result, dict)
        assert result["source"] in ["limits", "flat", "mixed", "none"]
    # test _same_seat on hostile input
    for pair in [
        ("x", {"seat": "unknown", "session": {"percent": 0, "resets_at": None}, "weekly": {"percent": 0, "resets_at": None}}),
        ({}, {}),
        (
            {"session": {"percent": 0}, "weekly": {"percent": 0}},
            {"session": {"percent": 0}, "weekly": {"percent": 0}},
        ),
    ]:
        assert not webapi._same_seat(*pair)


# Test that a pair where only one side identifies itself is never collapsed
def test_unknown_is_not_a_name():
    a = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    b = {
        'seat': 'unknown',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, b) is False

    a2 = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    b2 = {
        'seat': 'pro',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a2, b2) is False

    a3 = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    b3 = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a3, b3) is True

# Test that two unidentified results can still be recognised as one account
def test_unidentified_results_can_match():
    a = {
        'seat': 'unknown',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    b = {
        'seat': 'unknown',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, b) is True

# Test that a slot of the wrong type answers no instead of raising
def test_wrong_type_slots_answer_no():
    a = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z', 'percent': 18},
        'source': None,
        'error': None
    }
    b = {
        'seat': 'uni',
        'session': 'x',
        'weekly': 'y',
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, b) is False

    b = {
        'seat': 'uni',
        'session': [1],
        'weekly': 2,
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, b) is False

    b = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z', 'percent': 4},
        'weekly': 'z',
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, b) is False





# Test that missing keys do not crash the comparison
def test_missing_keys_do_not_crash():
    a = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z'},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z'},
        'source': None,
        'error': None
    }
    b = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z'},
        'weekly': {'resets_at': '2026-10-09T20:20:00Z'},
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, b) is True

    a3 = {
        'seat': 'uni',
        'session': {'resets_at': '2026-10-02T20:20:00Z'},
        'weekly': {'resets_at': '2026-10-10T20:20:00Z'},
        'source': None,
        'error': None
    }
    assert webapi._same_seat(a, a3) is False


def test_weekly_not_text_does_not_fill():
    # Guard against kind that is not text filling the weekly slot
    assert webapi._normalize_quota({"limits": [{"kind": True}]})["weekly"] is None
    assert webapi._normalize_quota({"limits": [{"kind": True}]})["seat"] == "unknown"
    assert webapi._normalize_quota({"limits": [{"kind": 5}]})["weekly"] is None
    assert webapi._normalize_quota({"limits": [{"kind": 5}]})["seat"] == "unknown"

def test_large_number_does_not_crash():
    # Guard against whole numbers too large to represent crashing
    big = 10 ** 400
    assert webapi._normalize_quota({"five_hour": {"utilization": big}}) is not None
    assert webapi._normalize_quota({"seven_day": {"utilization": big}}) is not None
    assert webapi._normalize_quota({"limits": [{"kind": "session", "percent": big}]}) is not None
    assert webapi._normalize_quota({"limits": [{"kind": "weekly_all", "percent": big}]}) is not None
    assert webapi._normalize_quota({"limits": [{"kind": "session", "percent": big}]})["session"] is None

def test_unusable_newer_does_not_block_older():
    # Guard against unusable newer shape blocking older shape
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_all", "percent": None, "resets_at": "2026-10-09T20:20:00Z"}],
        "seven_day": {"utilization": 3, "resets_at": "2026-10-09T20:20:00Z"}
    })["weekly"]["percent"] == 3.0
    assert webapi._normalize_quota({
        "limits": [{"kind": "session", "resets_at": "LIMITS"}],
        "five_hour": {"utilization": 77, "resets_at": "FLAT"},
        "seven_day": {"utilization": 5, "resets_at": "FLATW"}
    })["session"]["percent"] == 77.0
    assert webapi._normalize_quota({
        "limits": [{"kind": "session", "resets_at": "LIMITS"}],
        "five_hour": {"utilization": 77, "resets_at": "FLAT"},
        "seven_day": {"utilization": 5, "resets_at": "FLATW"}
    })["session"]["resets_at"] == "FLAT"

def test_newer_first_entry_wins():
    # Guard against newer shape first entry not winning
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_scoped", "percent": 10, "resets_at": "w1"},
                   {"kind": "weekly_all", "percent": 90, "resets_at": "w2"}]
    })["seat"] == "uni"
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_scoped", "percent": 10, "resets_at": "w1"},
                   {"kind": "weekly_all", "percent": 90, "resets_at": "w2"}]
    })["weekly"]["kind"] == "weekly_scoped"
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_scoped", "percent": 10, "resets_at": "w1"},
                   {"kind": "weekly_all", "percent": 90, "resets_at": "w2"}]
    })["weekly"]["percent"] == 10.0
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_scoped", "percent": 10, "resets_at": "w1"},
                   {"kind": "weekly_all", "percent": 90, "resets_at": "w2"}]
    })["weekly"]["resets_at"] == "w1"
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_scoped", "percent": None, "resets_at": "w1"},
                   {"kind": "weekly_all", "percent": 90, "resets_at": "w2"}]
    })["weekly"]["percent"] == 90.0
    assert webapi._normalize_quota({
        "limits": [{"kind": "weekly_scoped", "percent": None, "resets_at": "w1"},
                   {"kind": "weekly_all", "percent": 90, "resets_at": "w2"}]
    })["weekly"]["kind"] == "weekly_all"
    assert webapi._normalize_quota({
        "limits": [{"kind": "session", "percent": 4, "resets_at": "s1"},
                   {"kind": "session", "percent": 99, "resets_at": "s2"},
                   {"kind": "weekly_all", "percent": 50, "resets_at": "w3"}]
    })["session"]["percent"] == 4.0
    assert webapi._normalize_quota({
        "limits": [{"kind": "session", "percent": 4, "resets_at": "s1"},
                   {"kind": "session", "percent": 99, "resets_at": "s2"},
                   {"kind": "weekly_all", "percent": 50, "resets_at": "w3"}]
    })["session"]["resets_at"] == "s1"


def test_invalid_input_never_returns_a_real_account_name():
    # the bare name is the DEFAULT account's real keychain item; returning it on bad input hands back another seat's credential
    assert webapi._claude_slot(None) == "Claude Code-credentials"
    assert webapi._claude_slot("") == "Claude Code-credentials"
    for val in [5, True, b"x", [], {}, 3.5, webapi.Path("/Users/mokashi/.claude-pro")]:
        assert webapi._claude_slot(val) == "Claude Code-credentials-invalid"
        assert webapi._claude_slot(val) != "Claude Code-credentials"


def test_two_spellings_of_one_directory_give_two_names():
    # vendor v2.1.280 hashes the raw value, so a non-canonical spelling fails closed rather than resolving to the same account
    assert webapi._claude_slot("/Users/mokashi/./.claude-pro") != webapi._claude_slot("/Users/mokashi/.claude-pro")
    assert webapi._claude_slot("/Users/mokashi/.claude-pro/") != webapi._claude_slot("/Users/mokashi/.claude-pro")
    assert webapi._claude_slot("/Users/mokashi/.claude-pro/../.claude-pro") != webapi._claude_slot("/Users/mokashi/.claude-pro")
    assert webapi._claude_slot("/Users/mokashi/./.claude-pro") == "Claude Code-credentials-314d7697"


def test_tilde_is_rejected_rather_than_expanded():
    # expanding it would hash a different string than the vendor does; rejecting it lets config validation say why
    assert webapi._claude_slot("~/.claude-pro") == "Claude Code-credentials-invalid"
    assert webapi._claude_slot("~") == "Claude Code-credentials-invalid"
    assert webapi._claude_slot("/Users/mokashi/~weird") == "Claude Code-credentials-invalid"
    assert webapi._claude_slot("~/.claude-pro") != webapi._claude_slot(str(webapi.Path.home() / ".claude-pro"))


def test_nfd_and_nfc_spellings_agree():
    # NFC is the one normalisation the vendor does apply, so the two Unicode spellings of one real directory must find one item
    nfc = "/Users/mokashi/.claude-caf" + chr(0xe9)
    nfd = "/Users/mokashi/.claude-cafe" + chr(0x301)
    assert nfc != nfd
    assert webapi._claude_slot(nfc) == webapi._claude_slot(nfd)
    assert webapi._claude_slot(nfc) != "Claude Code-credentials"



def test_known_real_item_names():
    # Defect: real item names are not correctly derived
    assert webapi._claude_slot(None) == "Claude Code-credentials"
    assert webapi._claude_slot("/Users/mokashi/.claude-pro") == "Claude Code-credentials-d1cbf149"
    assert webapi._claude_slot("/Users/mokashi/.claude-university") == "Claude Code-credentials-43017753"
    assert webapi._claude_slot("/Users/mokashi/.claude") == "Claude Code-credentials-42f967c7"


def test_the_guard_refuses_the_secret_that_produced_a_real_header_failure(monkeypatch):
    # the secret and the exception are REAL, produced by http.client itself: an earlier hand-written specimen used a newline-free secret, a case that cannot occur, and so passed against broken code
    # _redact no longer cleans this message and no longer needs to, because _usable_token refuses the secret before any header is built
    import http.client
    import socket
    def _no_network(*a, **k):
        raise AssertionError("the test attempted a network connection")
    monkeypatch.setattr(socket, "create_connection", _no_network)
    secret = "sk-ant-oat01-FAKE" + chr(10) + "accessToken=sk-ant-oat01-ALSO" + chr(10)
    conn = http.client.HTTPSConnection("example.invalid")
    conn.putrequest("GET", "/")
    captured = None
    try:
        conn.putheader("Authorization", "Bearer " + secret)
    except ValueError as exc:
        captured = str(exc)
    assert captured is not None
    assert "sk-ant-oat01-FAKE" in captured
    assert webapi._usable_token(secret) is None
    assert webapi._usable_token("sk-ant-oat01-ORDINARY") == "sk-ant-oat01-ORDINARY"


def test_usable_token_rejects_what_cannot_be_a_header():
    # every specimen here is 8 or more characters, so it can only be rejected for its control character and not for its length
    # http.client itself accepts a folded newline and a null byte; this guard is deliberately stricter, so those two cases matter most
    for token in ["sk-ant-TOKEN" + chr(10) + "second-line", "sk-ant-TOKEN" + chr(10) + " X-Injected: yes", "sk-ant-TOKEN" + chr(13) + "second-line", "sk-ant-TOKEN" + chr(0) + "trailing", "sk-ant-TOKEN" + chr(127) + "trailing", "sk-ant-TOKEN" + chr(9) + "trailing", None, 5, b"bytes-that-are-long-enough", ["x"]]:
        assert webapi._usable_token(token) is None
    assert webapi._usable_token("") is None
    assert webapi._usable_token("k") == "k"
    assert webapi._usable_token("sk-ant-oat01-NORMAL") == "sk-ant-oat01-NORMAL"
    assert webapi._usable_token("x" * 8192) == "x" * 8192
    assert webapi._usable_token("x" * 8193) is None


def test_oauth_token_rejects_a_garbled_multiline_blob(monkeypatch):
    # the non-JSON fallback is kept because a bare token is a real stored shape, but a multi-line blob carries refreshToken and mcpOAuth secrets and must not become a bearer
    blob = "NOT-JSON" + chr(10) + "refreshToken=sk-ant-ort01-FAKE" + chr(10)
    monkeypatch.setattr(webapi.subprocess, "check_output", lambda *a, **kw: blob.encode())
    assert webapi._claude_oauth_token() is None


def test_oauth_token_keeps_the_legitimate_bare_token(monkeypatch):
    # the fallback still has to work for the shape it exists for
    monkeypatch.setattr(webapi.subprocess, "check_output", lambda *a, **kw: b"sk-ant-oat01-BARE")
    assert webapi._claude_oauth_token() == "sk-ant-oat01-BARE"


def test_redact_leaves_the_diagnostic_readable_for_a_short_secret():
    # a two-character value once turned "nodename nor servname" into "nodename n<redacted> servname", destroying the message this cycle exists to make readable
    message = "urlopen error nodename nor servname provided"
    for tiny in ["or", "e", "not", "provid"]:
        assert webapi._redact(message, tiny) == message
    assert webapi._redact(message + " sk-ant-oat01-REALKEY", "sk-ant-oat01-REALKEY") != message


def test_gemini_token_with_a_folded_newline_is_refused(monkeypatch):
    # http.client accepts a folded newline, so without this guard the injected header reaches googleapis
    import json as _json
    creds = {"access_token": "ya29.FAKE-TOKEN" + chr(10) + " X-Injected: yes", "expiry_date": 9999999999999}
    monkeypatch.setattr(webapi.Path, "home", staticmethod(lambda: webapi.Path("/nonexistent-home")))
    monkeypatch.setattr(webapi.json, "loads", lambda *a, **kw: creds)
    monkeypatch.setattr(webapi.Path, "read_text", lambda self, *a, **kw: _json.dumps(creds))
    monkeypatch.setattr(webapi.Path, "exists", lambda self: True)
    token, reason = webapi._gemini_oauth_token()
    assert token is None
    assert "not a usable header value" in reason


def test_openrouter_key_with_a_folded_newline_is_refused(monkeypatch):
    # same guard on the third credential path, and this is the reachable shape: os.environ refuses a null byte outright, but accepts a newline
    # a newline followed by a space is legal header folding, which http.client accepts, so the injected header would reach openrouter
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-v1-FAKE" + chr(10) + " X-Injected: yes")
    cfg = {"providers": {"openrouter": {"base_url": "https://openrouter.ai/api/v1", "api_key_env": "OPENROUTER_API_KEY"}}}
    result = webapi.get_openrouter_usage(cfg)
    assert result["available"] is False
    assert "not a usable header value" in result["reason"]


def test_token_for_a_config_dir_asks_for_that_dirs_slot(monkeypatch):
    # the whole point of the new function: a second seat must be read from its own keychain item, never the default one
    captured = []
    def fake(*a, **kw):
        captured.append(a[0])
        return b"sk-ant-oat01-FAKESEAT"
    monkeypatch.setattr(webapi.subprocess, "check_output", fake)
    result = webapi._claude_oauth_token_for("/Users/mokashi/.claude-pro")
    assert result == "sk-ant-oat01-FAKESEAT"
    assert captured[0][3] == "Claude Code-credentials-d1cbf149"
    assert captured[0][3] == webapi._claude_slot("/Users/mokashi/.claude-pro")


def test_the_zero_argument_reader_still_asks_for_the_default_slot(monkeypatch):
    # regression guard: seven tests replace this function with a zero-argument lambda, so its signature and its slot must both stay as they were
    captured = []
    def fake(*a, **kw):
        captured.append(a[0])
        return b"sk-ant-oat01-FAKESEAT"
    monkeypatch.setattr(webapi.subprocess, "check_output", fake)
    result = webapi._claude_oauth_token()
    assert result == "sk-ant-oat01-FAKESEAT"
    assert captured[0][3] == "Claude Code-credentials"


def test_token_for_a_tilde_path_fails_closed(monkeypatch):
    # a tilde is rejected by the slot derivation, so the lookup asks for a name no real item can have
    captured = []
    def fake(*a, **kw):
        captured.append(a[0])
        return b"sk-ant-oat01-FAKESEAT"
    monkeypatch.setattr(webapi.subprocess, "check_output", fake)
    webapi._claude_oauth_token_for("~/.claude-pro")
    assert captured[0][3] == "Claude Code-credentials-invalid"
    assert captured[0][3] != "Claude Code-credentials"


def test_token_for_a_config_dir_inherits_the_usable_token_guard(monkeypatch):
    # the new entry point must not bypass the control-character guard the default one goes through
    blob = "NOT-JSON" + chr(10) + "refreshToken=sk-ant-ort01-FAKE"
    monkeypatch.setattr(webapi.subprocess, "check_output", lambda *a, **kw: blob.encode())
    assert webapi._claude_oauth_token_for("/Users/mokashi/.claude-pro") is None
