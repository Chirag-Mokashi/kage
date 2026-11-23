import json
import pytest
from urllib.error import HTTPError
import http.client
from kage import webapi

def _body(weekly_kind):
    return json.dumps({
        "limits": [
            {"kind": "session", "percent": 29, "resets_at": "2026-11-14T02:40:00+00:00"},
            {"kind": weekly_kind, "percent": 3, "resets_at": "2026-11-19T19:00:00+00:00"}
        ]
    })

def _raiser(exc):
    def _get(*a, **kw):
        raise exc
    return _get

def _setup(monkeypatch, token, get):
    audit_logs = []
    monkeypatch.setattr(webapi, "_claude_oauth_token_for", lambda config_dir: token)
    monkeypatch.setattr(webapi._http, "_get", get)
    monkeypatch.setattr(webapi, "_write_audit", lambda record: audit_logs.append(record))
    return audit_logs

def test_unknown_seat_raises(monkeypatch):
    """Test that get_claude_seat_quota raises ValueError for unknown seat."""
    audit_logs = _setup(monkeypatch, "token", lambda *a, **kw: None)
    with pytest.raises(ValueError):
        webapi.get_claude_seat_quota("team")

def test_no_token_is_inactive_and_makes_no_request(monkeypatch):
    """Test that no token results in inactive status and no request made."""
    calls = []
    audit_logs = _setup(monkeypatch, None, lambda *a, **kw: calls.append(1))
    result = webapi.get_claude_seat_quota("uni")
    assert result["active"] is False
    assert result["available"] is False
    assert result["error"] is None
    assert "no token" in result["reason"]
    assert calls == []

def test_401_is_inactive_not_an_error(monkeypatch):
    """Test that HTTP 401 error results in inactive status and audit log."""
    audit_logs = _setup(monkeypatch, "token", _raiser(HTTPError("u", 401, "Unauthorized", http.client.HTTPMessage(), None)))
    result = webapi.get_claude_seat_quota("uni")
    assert result["active"] is False
    assert result["available"] is False
    assert result["error"] is None
    assert "active when" in result["reason"]
    assert audit_logs[-1]["outcome"] == "inactive"
    assert audit_logs[-1]["seat"] == "uni"

def test_other_http_error_is_an_error(monkeypatch):
    """Test that HTTP 500 error results in an error status and audit log."""
    audit_logs = _setup(monkeypatch, "token", _raiser(HTTPError("u", 500, "Internal Server Error", http.client.HTTPMessage(), None)))
    result = webapi.get_claude_seat_quota("uni")
    assert result["active"] is False
    assert result["error"] == "HTTP 500"
    assert audit_logs[-1]["outcome"] == "error"

def test_active_uni_returns_both_windows(monkeypatch):
    """Test that active seat returns both windows with correct percentages."""
    audit_logs = _setup(monkeypatch, "token", lambda *a, **kw: _body("weekly_scoped"))
    result = webapi.get_claude_seat_quota("uni")
    assert result["active"] is True
    assert result["available"] is True
    assert result["session"]["percent"] == 29.0
    assert result["weekly"]["percent"] == 3.0
    assert result["reason"] is None
    assert result["error"] is None
    assert audit_logs[-1]["outcome"] == "ok"

def test_slot_answering_as_other_seat_shows_nothing(monkeypatch):
    """Test that querying a different seat returns no data and audit log."""
    audit_logs = _setup(monkeypatch, "token", lambda *a, **kw: _body("weekly_scoped"))
    result = webapi.get_claude_seat_quota("pro")
    assert result["active"] is False
    assert result["session"] is None
    assert result["weekly"] is None
    assert "uni" in result["reason"]
    assert audit_logs[-1]["outcome"] == "seat_mismatch"

def test_token_never_leaks(monkeypatch):
    """Test that the token is not leaked in result or audit logs."""
    audit_logs = _setup(monkeypatch, "sk-ant-secret-123456", _raiser(ValueError(f"boom sk-ant-secret-123456")))
    result = webapi.get_claude_seat_quota("uni")
    assert "sk-ant-secret-123456" not in json.dumps(result)
    assert "sk-ant-secret-123456" not in json.dumps(audit_logs)

def test_seats_are_cached_separately(monkeypatch):
    """Test that seats are cached separately and calls are counted."""
    calls = []
    audit_logs = _setup(monkeypatch, "token", lambda *a, **kw: calls.append(1) or _body("weekly_scoped"))
    result1 = webapi.get_claude_seat_quota("uni")
    result2 = webapi.get_claude_seat_quota("uni")
    result3 = webapi.get_claude_seat_quota("pro")
    assert len(calls) == 2
    assert result1 == result2
    assert result1["seat"] == "uni"
    assert result3["seat"] == "pro"


def test_a_response_that_names_no_seat_shows_nothing(monkeypatch):
    """Test that when no seat is named, nothing is shown."""
    fake_get = lambda *a, **kw: json.dumps({"five_hour": {"utilization": 40, "resets_at": "2026-11-14T02:40:00+00:00"}, "seven_day": {"utilization": 5, "resets_at": "2026-11-19T19:00:00+00:00"}})
    _setup(monkeypatch, "token", fake_get)
    for seat in ("uni", "pro"):
        result = webapi.get_claude_seat_quota(seat)
        assert result["active"] is False
        assert result["session"] is None
        assert result["weekly"] is None


def _two_slots(monkeypatch, default, second):
    """Give each slot its own token and answer; returns (calls, audit_logs)."""
    tokens = {webapi._CLAUDE_SLOT_DIRS[0]: "tok-default-0001", webapi._CLAUDE_SLOT_DIRS[1]: "tok-second-0002"}
    answers = {"tok-default-0001": default, "tok-second-0002": second}
    def _claude_oauth_token_for(config_dir):
        token = tokens[config_dir]
        return token if answers[token] is not None else None
    monkeypatch.setattr(webapi, "_claude_oauth_token_for", _claude_oauth_token_for)
    calls = []
    def _get(url, headers=None, timeout=None):
        token = headers["Authorization"][7:]
        calls.append(token)
        result = answers[token]
        if isinstance(result, Exception):
            raise result
        return result
    monkeypatch.setattr(webapi._http, "_get", _get)
    audit_logs = []
    def _write_audit(record):
        audit_logs.append(record)
    monkeypatch.setattr(webapi, "_write_audit", _write_audit)
    return calls, audit_logs

def test_pro_in_the_default_slot_is_found_and_uni_is_not_in_use(monkeypatch):
    """pro is found in default slot, uni is not in use and mismatched."""
    calls, audit_logs = _two_slots(monkeypatch, _body("weekly_all"), HTTPError("u", 401, "Unauthorized", http.client.HTTPMessage(), None))
    pro = webapi.get_claude_seat_quota("pro")
    assert pro["active"] is True
    assert pro["session"]["percent"] == 29.0
    assert pro["weekly"]["percent"] == 3.0
    uni = webapi.get_claude_seat_quota("uni")
    assert uni["active"] is False
    assert uni["error"] is None
    assert uni["session"] is None
    assert "pro" in uni["reason"]
    assert audit_logs[-1]["outcome"] == "seat_mismatch"

def test_uni_in_the_second_slot_is_found(monkeypatch):
    """uni is found in second slot, pro is found in default slot."""
    calls, audit_logs = _two_slots(monkeypatch, _body("weekly_all"), _body("weekly_scoped"))
    uni = webapi.get_claude_seat_quota("uni")
    assert uni["active"] is True
    pro = webapi.get_claude_seat_quota("pro")
    assert pro["active"] is True

def test_an_error_in_one_slot_beats_a_mismatch(monkeypatch):
    """error in second slot beats a mismatch."""
    calls, audit_logs = _two_slots(monkeypatch, _body("weekly_all"), HTTPError("u", 500, "Internal Server Error", http.client.HTTPMessage(), None))
    uni = webapi.get_claude_seat_quota("uni")
    assert uni["active"] is False
    assert uni["error"] == "HTTP 500"
    assert uni["reason"] is None
    assert audit_logs[-1]["outcome"] == "error"
    assert audit_logs[-1]["reason"] == "HTTP 500"

def test_each_slot_is_requested_once_for_both_seats(monkeypatch):
    """each slot is requested once for both seats."""
    calls, audit_logs = _two_slots(monkeypatch, _body("weekly_all"), _body("weekly_scoped"))
    webapi.get_claude_seat_quota("uni")
    webapi.get_claude_seat_quota("pro")
    webapi.get_claude_seat_quota("uni")
    webapi.get_claude_seat_quota("pro")
    assert sorted(calls) == ["tok-default-0001", "tok-second-0002"]


PRO_LIMITS = [
    {"kind": "session", "group": "session", "percent": 88, "severity": "warning", "resets_at": "2026-11-16T08:59:59+00:00", "scope": None, "is_active": True},
    {"kind": "weekly_all", "group": "weekly", "percent": 45, "severity": "normal", "resets_at": "2026-11-21T07:59:59+00:00", "scope": None, "is_active": False},
    {"kind": "weekly_scoped", "group": "weekly", "percent": 0, "severity": "normal", "resets_at": "2026-11-21T08:00:00+00:00", "scope": {"model": {"id": None, "display_name": "Fable"}, "surface": None}, "is_active": False},
]

def test_seat_is_pro_whatever_the_order_of_weekly_kinds():
    assert webapi._seat({"limits": PRO_LIMITS}) == "pro"
    assert webapi._seat({"limits": list(reversed(PRO_LIMITS))}) == "pro"
    assert webapi._seat({"limits": [PRO_LIMITS[0], PRO_LIMITS[2]]}) == "uni"
    assert webapi._seat({"limits": [PRO_LIMITS[0]]}) == "unknown"
    assert webapi._seat({"limits": "not a list"}) == "unknown"

def test_limits_are_titled_like_claude_code():
    r = webapi._labelled_limits({"limits": PRO_LIMITS})
    assert [x["title"] for x in r] == ["Current session", "Current week (all models)", "Current week (Fable)"]
    assert [x["label"] for x in r] == [None, "all models", "Fable"]
    assert [x["group"] for x in r] == ["session", "weekly", "weekly"]
    assert [x["percent"] for x in r] == [88.0, 45.0, 0.0]
    assert [x["severity"] for x in r] == ["warning", "normal", "normal"]
    assert [x["binding"] for x in r] == [True, False, False]
    assert r[0]["resets_at"] == "2026-11-16T08:59:59+00:00"

def test_hostile_limit_entries_are_cleaned_or_dropped():
    limits = [
        "not a dict",
        {"kind": "monthly", "percent": 5},
        {"kind": "session", "percent": "abc"},
        {"kind": "session", "percent": "inf"},
        {"kind": "weekly_scoped", "percent": 1, "scope": {"model": {"display_name": "   "}}},
        {"kind": "weekly_scoped", "percent": 2, "scope": {"model": {"display_name": 7}}},
        {"kind": "weekly_scoped", "percent": 3, "scope": {"model": {"display_name": "x" * 100}}},
        {"kind": "weekly_all", "percent": 4, "severity": "<b>", "is_active": "yes", "resets_at": 12},
    ]
    r = webapi._labelled_limits({"limits": limits})
    assert [x["percent"] for x in r] == [1.0, 2.0, 3.0, 4.0]
    assert r[0]["title"] == "Current week (scoped)" and r[1]["title"] == "Current week (scoped)"
    assert r[2]["label"] == "x" * 40
    assert r[3]["severity"] == "normal" and r[3]["binding"] is False and r[3]["resets_at"] is None
    assert webapi._labelled_limits("nope") == [] and webapi._labelled_limits({"limits": None}) == []

def test_an_active_seat_carries_its_labelled_limits(monkeypatch):
    body = json.dumps({"limits": PRO_LIMITS})
    _two_slots(monkeypatch, body, None)
    pro = webapi.get_claude_seat_quota("pro")
    uni = webapi.get_claude_seat_quota("uni")
    assert pro["active"] is True and [x["title"] for x in pro["limits"]] == ["Current session", "Current week (all models)", "Current week (Fable)"]
    assert pro["weekly"]["kind"] == "weekly_all" and pro["weekly"]["percent"] == 45.0
    assert uni["active"] is False and uni["limits"] == []


def test_a_surface_scoped_limit_is_titled_by_its_surface():
    """The university seat's weekly limit is scoped to a surface (Cowork), not a model, and Claude Code titles it by that name; a model name still wins, and a blank or missing one falls back to scoped."""
    def title(scope):
        return webapi._labelled_limits({"limits": [{"kind": "weekly_scoped", "percent": 1, "scope": scope}]})[0]["title"]
    assert title({"model": None, "surface": {"display_name": "Cowork"}}) == "Current week (Cowork)"
    assert title({"model": {"display_name": "Fable"}, "surface": {"display_name": "Cowork"}}) == "Current week (Fable)"
    assert title({"model": {"display_name": "  "}, "surface": {"display_name": "Cowork"}}) == "Current week (Cowork)"
    assert title({"model": None, "surface": {"display_name": 7}}) == "Current week (scoped)"
    assert title({"model": None, "surface": None}) == "Current week (scoped)"


def test_a_response_that_names_no_seat_says_so(monkeypatch):
    """A usage response in the older flat shape carries no limits, so it cannot say which seat it is: say that, rather than 'signed in as the unknown seat'."""
    flat = json.dumps({"five_hour": {"utilization": 40, "resets_at": "2026-11-14T02:40:00+00:00"}, "seven_day": {"utilization": 5, "resets_at": "2026-11-19T19:00:00+00:00"}})
    calls, audit_logs = _two_slots(monkeypatch, flat, None)
    r = webapi.get_claude_seat_quota("uni")
    assert r["active"] is False and r["error"] is None
    assert r["reason"] == "signed in here, but the usage response does not say which seat it is"
    assert "unknown" not in r["reason"]
    assert audit_logs[-1]["outcome"] == "seat_unknown"
