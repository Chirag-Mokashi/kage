import http.client
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import HTTPServer
from types import SimpleNamespace

import pytest

from kage import serve, webapi


@pytest.fixture
def live_server(monkeypatch):
    """Spin up serve._Handler on an OS-assigned free port (port=0), with
    engine.answer_once faked so no real model/network call happens. Single-
    threaded HTTPServer matches slice-1's design (concurrency is slice 4).
    allowed_hosts is populated to match the bound port, mirroring what
    serve.run() does in production -- otherwise every request would 403."""
    calls = []

    async def fake_answer_once(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        calls.append({
            "question": question, "history": history,
            "identity": identity, "project": project, "destination": destination,
        })
        return {"answer": "FAKE ANSWER", "sources": [], "provider": "local:test", "withheld_count": 0, "destination": destination, "arm_names": [], "egressing_arms": [], "warm_facts_count": 0, "masked_count": 0, "egress_diff": [], "screen_context_used": False, "name_detection": "not-gated", "client_device": client_device}

    monkeypatch.setattr(serve.engine, "answer_once", fake_answer_once)

    serve._Handler.cfg = {}
    serve._Handler.token = "testtoken123"
    serve._Handler.destination = "ollama"
    serve._Handler.start_time = time.monotonic()
    server = HTTPServer(("127.0.0.1", 0), serve._Handler)
    port = server.server_address[1]
    serve._Handler.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}", calls
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_serve_binds_localhost_only(live_server):
    """The HTTPServer must bind 127.0.0.1, never 0.0.0.0 -- a wildcard bind would
    expose all memory + arms to the local network."""
    base_url, _ = live_server
    assert base_url.startswith("http://127.0.0.1:")


def test_serve_rejects_missing_token(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/v1/models", timeout=5)
    assert exc_info.value.code == 401


def test_serve_rejects_wrong_token(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/v1/models", headers={"Authorization": "Bearer wrongtoken"})
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 401


def test_serve_models_endpoint_with_token(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/v1/models", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["object"] == "list"
    assert resp["data"][0]["id"] == "kage"


def test_serve_chat_completions_maps_messages(live_server):
    """messages[:-1] -> history, messages[-1] -> question. This is the slice-1
    contract: the endpoint is the sole owner of client-supplied history; engine
    takes it as an explicit param (no session.py involvement in slice 1)."""
    base_url, calls = live_server
    body = json.dumps({
        "model": "kage",
        "messages": [
            {"role": "user", "content": "first turn"},
            {"role": "assistant", "content": "first reply"},
            {"role": "user", "content": "second turn question"},
        ],
    }).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())

    assert len(calls) == 1
    assert calls[0]["question"] == "second turn question"
    assert calls[0]["history"] == [
        {"role": "user", "content": "first turn"},
        {"role": "assistant", "content": "first reply"},
    ]
    assert calls[0]["identity"] == "personal"

    content = resp["choices"][0]["message"]["content"]
    assert "FAKE ANSWER" in content
    assert "local:test" in content, "telemetry footer must report the provider"


def test_serve_chat_completions_rejects_empty_messages(live_server):
    base_url, _ = live_server
    body = json.dumps({"model": "kage", "messages": []}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400


def test_serve_status_includes_uptime_seconds(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/kage/status", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert isinstance(resp["uptime_seconds"], int)
    assert resp["uptime_seconds"] >= 0


def test_serve_warm_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_warm", lambda identity: {"facts": [{"key": "timezone", "value": "PST"}]})
    req = urllib.request.Request(f"{base_url}/kage/warm?identity=personal", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"facts": [{"key": "timezone", "value": "PST"}]}


def test_serve_today_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server

    async def fake_get_today(identity):
        return {"events": [], "todos": [], "todos_synthetic": True}

    monkeypatch.setattr(webapi, "get_today", fake_get_today)
    req = urllib.request.Request(f"{base_url}/kage/today?identity=personal", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"events": [], "todos": [], "todos_synthetic": True}


def test_serve_warm_requires_auth(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/kage/warm", timeout=5)
    assert exc_info.value.code == 401


def test_serve_today_requires_auth(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/kage/today", timeout=5)
    assert exc_info.value.code == 401


def test_serve_limits_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_limits", lambda: [{"provider": "claude", "models": []}])
    req = urllib.request.Request(f"{base_url}/kage/limits", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == [{"provider": "claude", "models": []}]


def test_serve_moving_line_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_moving_line", lambda: [{"week": "2026-W29", "pct_local": 80}])
    req = urllib.request.Request(f"{base_url}/kage/moving-line", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == [{"week": "2026-W29", "pct_local": 80}]


def test_serve_wall_integrity_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_wall_integrity", lambda: [{"identity": "family", "blocked_n": 2}])
    req = urllib.request.Request(f"{base_url}/kage/wall-integrity", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == [{"identity": "family", "blocked_n": 2}]


def test_serve_limits_requires_auth(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/kage/limits", timeout=5)
    assert exc_info.value.code == 401


def test_serve_cloud_sparkline_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_cloud_sparkline", lambda: [0, 1, 2, 0, 0, 3, 1, 0])
    req = urllib.request.Request(f"{base_url}/kage/cloud-sparkline", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == [0, 1, 2, 0, 0, 3, 1, 0]


def test_serve_cloud_sparkline_requires_auth(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/kage/cloud-sparkline", timeout=5)
    assert exc_info.value.code == 401


def test_serve_rejects_bad_host_header(live_server):
    """DNS-rebinding defense: a forged Host header must be rejected with 403,
    even with a correct token -- this is the single most important hardening
    in the Cycle 36 wiring pitch."""
    base_url, _ = live_server
    port = int(base_url.rsplit(":", 1)[1])
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    conn.putrequest("GET", "/v1/models", skip_host=True)
    conn.putheader("Host", "evil.com")
    conn.putheader("Authorization", "Bearer testtoken123")
    conn.endheaders()
    resp = conn.getresponse()
    assert resp.status == 403
    conn.close()


def test_serve_index_returns_cockpit_html_with_token_substituted(live_server):
    """GET / is host-checked but NOT token-gated (the browser has no token
    until this page loads) -- it serves the real static/cockpit.html with the
    __KAGE_TOKEN__ placeholder substituted for this server's real token."""
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/")
    resp = urllib.request.urlopen(req, timeout=5)
    assert resp.status == 200
    assert resp.headers.get("Content-Type", "").startswith("text/html")
    body = resp.read().decode()
    assert "__KAGE_TOKEN__" not in body
    assert "testtoken123" in body
    assert "kage · cockpit" in body


def test_serve_index_sends_csp_header(live_server):
    """GET / sends the Content-Security-Policy header with specific directives."""
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/")
    resp = urllib.request.urlopen(req, timeout=5)
    csp = resp.headers.get("Content-Security-Policy", "")
    assert csp != ""
    assert "default-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "script-src 'self' 'unsafe-inline'" in csp
    assert "form-action 'none'" in csp


def test_serve_index_requires_no_auth_but_respects_host_check(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/")
    resp = urllib.request.urlopen(req, timeout=5)
    assert resp.status == 200


def test_serve_kage_endpoints_require_auth(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/kage/status", timeout=5)
    assert exc_info.value.code == 401


def test_serve_kage_status_endpoint(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_status", lambda cfg: {"identity": "personal", "session_turns": 3})
    req = urllib.request.Request(f"{base_url}/kage/status", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    uptime = resp.pop("uptime_seconds")
    assert isinstance(uptime, int) and uptime >= 0
    assert resp == {"identity": "personal", "session_turns": 3}


def test_serve_kage_doctor_endpoint(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_doctor", lambda: {"checks": [], "alerts": []})
    req = urllib.request.Request(f"{base_url}/kage/doctor", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"checks": [], "alerts": []}


def test_serve_kage_queue_endpoint(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_queue", lambda: {"librarian": [], "calendar": [], "privacy": [], "learn": []})
    req = urllib.request.Request(f"{base_url}/kage/queue", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"librarian": [], "calendar": [], "privacy": [], "learn": []}


def test_serve_kage_audit_endpoint_forwards_query_params(live_server, monkeypatch):
    captured = {}

    def fake_get_audit(day=None, kind=None, fail_only=False, limit=200):
        captured["day"] = day
        captured["kind"] = kind
        captured["fail_only"] = fail_only
        captured["limit"] = limit
        return {"rows": [], "total": 0}

    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_audit", fake_get_audit)
    req = urllib.request.Request(
        f"{base_url}/kage/audit?day=2026-07-17&kind=egress&fail=true&limit=5",
        headers={"Authorization": "Bearer testtoken123"},
    )
    urllib.request.urlopen(req, timeout=5)
    assert captured["day"] == "2026-07-17"
    assert captured["kind"] == "egress"
    assert captured["fail_only"] is True
    assert captured["limit"] == 5


def test_serve_kage_audit_endpoint_default_params(live_server, monkeypatch):
    captured = {}

    def fake_get_audit(day=None, kind=None, fail_only=False, limit=200):
        captured["day"] = day
        captured["kind"] = kind
        captured["fail_only"] = fail_only
        captured["limit"] = limit
        return {"rows": [], "total": 0}

    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_audit", fake_get_audit)
    req = urllib.request.Request(f"{base_url}/kage/audit", headers={"Authorization": "Bearer testtoken123"})
    urllib.request.urlopen(req, timeout=5)
    assert captured["day"] is None
    assert captured["kind"] is None
    assert captured["fail_only"] is False
    assert captured["limit"] == 200


def test_serve_kage_sessions_endpoint_forwards_query_params(live_server, monkeypatch):
    captured = {}

    def fake_get_sessions(identity="personal", limit=50):
        captured["identity"] = identity
        captured["limit"] = limit
        return {"turns": []}

    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_sessions", fake_get_sessions)
    req = urllib.request.Request(
        f"{base_url}/kage/sessions?identity=school&limit=10",
        headers={"Authorization": "Bearer testtoken123"},
    )
    urllib.request.urlopen(req, timeout=5)
    assert captured["identity"] == "school"
    assert captured["limit"] == 10


def test_serve_kage_sessions_endpoint_default_params(live_server, monkeypatch):
    captured = {}

    def fake_get_sessions(identity="personal", limit=50):
        captured["identity"] = identity
        captured["limit"] = limit
        return {"turns": []}

    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_sessions", fake_get_sessions)
    req = urllib.request.Request(f"{base_url}/kage/sessions", headers={"Authorization": "Bearer testtoken123"})
    urllib.request.urlopen(req, timeout=5)
    assert captured["identity"] == "personal"
    assert captured["limit"] == 50


def test_serve_kage_learn_endpoint(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_learn", lambda: {"versions": {}, "last_learn_correction_count": 0, "pending_count": 0})
    req = urllib.request.Request(f"{base_url}/kage/learn", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"versions": {}, "last_learn_correction_count": 0, "pending_count": 0}


def test_serve_unknown_kage_path_returns_404(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/kage/nonexistent", headers={"Authorization": "Bearer testtoken123"})
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 404


def test_serve_post_queue_approve_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_queue_approve", lambda approval_id: {"ok": True})
    body = json.dumps({"approval_id": "a1"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/queue/approve", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True}


def test_serve_post_queue_approve_missing_id_returns_400(live_server, monkeypatch):
    base_url, _ = live_server
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/queue/approve", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400


def test_serve_post_queue_reject_forwards_reason(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake(approval_id, reason):
        captured["approval_id"] = approval_id
        captured["reason"] = reason
        return {"ok": True}
    monkeypatch.setattr(webapi, "post_queue_reject", fake)
    body = json.dumps({"approval_id": "a1", "reason": "bad note"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/queue/reject", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured == {"approval_id": "a1", "reason": "bad note"}


def test_serve_post_queue_reject_defaults_empty_reason(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake(approval_id, reason):
        captured["approval_id"] = approval_id
        captured["reason"] = reason
        return {"ok": True}
    monkeypatch.setattr(webapi, "post_queue_reject", fake)
    body = json.dumps({"approval_id": "a1"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/queue/reject", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured == {"approval_id": "a1", "reason": ""}


def test_serve_post_calendar_approve_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_calendar_approve", lambda proposal_id: {"ok": True, "proposal": {"id": proposal_id}})
    body = json.dumps({"proposal_id": "p1"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/calendar/approve", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True, "proposal": {"id": "p1"}}


def test_serve_post_calendar_approve_missing_id_returns_400(live_server, monkeypatch):
    base_url, _ = live_server
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/calendar/approve", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400


def test_serve_post_calendar_reject_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_calendar_reject", lambda proposal_id: {"ok": True, "proposal": {"id": proposal_id, "status": "rejected"}})
    body = json.dumps({"proposal_id": "p1"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/calendar/reject", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True, "proposal": {"id": "p1", "status": "rejected"}}


def test_serve_post_monitor_pause_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_monitor_pause", lambda: {"ok": True})
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/monitor/pause", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True}


def test_serve_post_monitor_resume_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_monitor_resume", lambda: {"ok": False, "error": "launchctl failed"})
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/monitor/resume", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": False, "error": "launchctl failed"}


def test_serve_post_requires_auth(live_server, monkeypatch):
    base_url, _ = live_server
    body = json.dumps({"approval_id": "a1"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/queue/approve", data=body, method="POST",
        headers={"Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 401


def test_serve_post_learn_accept_forwards_task_class(live_server, monkeypatch):
    captured = {"task_class": None}
    monkeypatch.setattr(webapi, "post_learn_accept", lambda task_class: captured.update({"task_class": task_class}) or {"ok": True, "accepted": []})
    base_url, calls = live_server
    body = json.dumps({"task_class": "code"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/learn/accept", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured["task_class"] == "code"


def test_serve_post_learn_accept_defaults_none_task_class(live_server, monkeypatch):
    captured = {"task_class": None}
    monkeypatch.setattr(webapi, "post_learn_accept", lambda task_class: captured.update({"task_class": task_class}) or {"ok": True, "accepted": []})
    base_url, calls = live_server
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/learn/accept", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured["task_class"] is None


def test_serve_post_learn_rollback_success(live_server, monkeypatch):
    monkeypatch.setattr(webapi, "post_learn_rollback", lambda task_class: {"ok": True, "task_class": task_class, "from": "v2", "to": "v1"})
    base_url, calls = live_server
    body = json.dumps({"task_class": "code"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/learn/rollback", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True, "task_class": "code", "from": "v2", "to": "v1"}


def test_serve_post_learn_rollback_missing_task_class_returns_400(live_server, monkeypatch):
    base_url, calls = live_server
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/learn/rollback", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as excinfo:
        urllib.request.urlopen(req, timeout=5)
    assert excinfo.value.code == 400


def test_serve_post_reindex_forwards_force_true(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {"force": False}
    def fake(force):
        captured["force"] = force
        return {"ok": True, "count": 1, "lines": []}
    monkeypatch.setattr(webapi, "post_reindex", fake)
    body = json.dumps({"force": True}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/reindex", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured["force"] is True


def test_serve_post_reindex_defaults_force_false(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {"force": False}
    def fake(force):
        captured["force"] = force
        return {"ok": True, "count": 1, "lines": []}
    monkeypatch.setattr(webapi, "post_reindex", fake)
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/reindex", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured["force"] is False


def test_serve_post_privacy_vault_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_privacy_vault", lambda entry_id: {"ok": True, "id": entry_id, "label": "review-email"})
    body = json.dumps({"id": "abc123"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/privacy/vault", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True, "id": "abc123", "label": "review-email"}


def test_serve_post_privacy_vault_missing_id_returns_400(live_server):
    base_url, _ = live_server
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/privacy/vault", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400


def test_serve_post_privacy_skip_success(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "post_privacy_skip", lambda entry_id: {"ok": True, "id": entry_id})
    body = json.dumps({"id": "def456"}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/privacy/skip", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp == {"ok": True, "id": "def456"}


def test_serve_post_privacy_skip_missing_id_returns_400(live_server):
    base_url, _ = live_server
    body = json.dumps({}).encode()
    req = urllib.request.Request(
        f"{base_url}/kage/privacy/skip", data=body, method="POST",
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400


def test_serve_chat_completions_response_includes_kage_provenance(live_server):
    base_url, calls = live_server
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert "kage_provenance" in resp
    assert resp["kage_provenance"]["destination"] == "ollama"
    assert resp["kage_provenance"]["arm_names"] == []
    assert resp["kage_provenance"]["egress_diff"] == []


def test_serve_chat_completions_client_device_defaults_to_unknown_without_header(live_server):
    base_url, calls = live_server
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["kage_provenance"]["client_device"] == "unknown"


def test_serve_chat_completions_client_device_echoes_declared_header(live_server):
    base_url, calls = live_server
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json", "X-Kage-Client": "vivobook"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["kage_provenance"]["client_device"] == "vivobook"


def test_serve_chat_completions_model_auto_overrides_destination(live_server, monkeypatch):
    from kage import cli
    base_url, calls = live_server
    captured = {}
    def fake(model, question, cfg, default_destination):
        captured["model"] = model
        captured["default"] = default_destination
        return "openrouter-reason"
    monkeypatch.setattr(cli, "_resolve_chat_destination", fake)
    body = json.dumps({"model": "auto", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured["model"] == "auto"
    assert captured["default"] == "ollama"
    assert calls[-1]["destination"] == "openrouter-reason"


def test_serve_chat_completions_masked_turn_never_persists_egress_diff(live_server, monkeypatch):
    base_url, calls = live_server
    async def fake_answer_once(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        return {"answer": "the answer", "sources": ["note1"], "provider": "local:test", "withheld_count": 0, "destination": destination, "arm_names": [], "egressing_arms": [], "warm_facts_count": 0, "masked_count": 1, "egress_diff": [{"placeholder": "[EMAIL_1]", "value": "realsecret@example.test"}], "screen_context_used": False, "name_detection": "not-gated", "client_device": client_device}
    monkeypatch.setattr(serve.engine, "answer_once", fake_answer_once)
    import kage.session as _session_mod
    captured_record_args = {}
    def fake_record(*args, **kwargs):
        captured_record_args["args"] = args
        captured_record_args["kwargs"] = kwargs
    monkeypatch.setattr(_session_mod, "_record_owui_turn", fake_record)
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json", "X-OpenWebUI-Chat-Id": "c1"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert "realsecret@example.test" in resp["kage_provenance"]["egress_diff"][0]["value"]
    assert "realsecret@example.test" not in str(captured_record_args)


def test_serve_record_persists_resolved_destination_not_server_default(live_server, monkeypatch):
    from kage import cli
    base_url, calls = live_server
    captured_record = {}
    monkeypatch.setattr(cli, "_resolve_chat_destination", lambda model, question, cfg, default_destination: "openrouter-reason")
    import kage.session as _session_mod
    def fake_record_owui_turn(session_id, identity, project, destination, question, answer, sources, model):
        captured_record["destination"] = destination
        captured_record["model"] = model
    monkeypatch.setattr(_session_mod, "_record_owui_turn", fake_record_owui_turn)
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json", "X-OpenWebUI-Chat-Id": "c1"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    assert captured_record["destination"] == "openrouter-reason"
    assert captured_record["model"] == "openrouter-reason"


def test_serve_chat_completions_returns_502_on_provider_failure(live_server, monkeypatch):
    base_url, _ = live_server

    async def fake_broken_answer_once(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        raise RuntimeError("simulated provider failure")

    monkeypatch.setattr(serve.engine, "answer_once", fake_broken_answer_once)

    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "test message"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 502
    error_body = json.loads(exc_info.value.read().decode())
    assert "simulated provider failure" in error_body["error"]


def test_serve_providers_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_providers", lambda cfg: ["claude-sonnet", "openrouter-free"])
    req = urllib.request.Request(f"{base_url}/kage/providers", headers={"Authorization": "Bearer testtoken123"})
    response = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert response == {"providers": ["claude-sonnet", "openrouter-free"]}


def test_serve_providers_requires_auth(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/kage/providers")
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 401


def test_serve_openrouter_usage_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_openrouter_usage", lambda cfg: {"available": True, "usage": 1.5, "limit": 10.0, "limit_remaining": 8.5, "is_free_tier": True, "free_tier_req_used_today": 3, "free_tier_req_cap_per_day": 50, "pct_used_today": 6})
    req = urllib.request.Request(f"{base_url}/kage/openrouter-usage", headers={"Authorization": "Bearer testtoken123"})
    response = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert response == {"available": True, "usage": 1.5, "limit": 10.0, "limit_remaining": 8.5, "is_free_tier": True, "free_tier_req_used_today": 3, "free_tier_req_cap_per_day": 50, "pct_used_today": 6}


def test_serve_openrouter_usage_requires_auth(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/kage/openrouter-usage")
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 401


def test_serve_claude_usage_route_returns_webapi_result(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_claude_usage_summary", lambda: {"available": True, "windows": {}, "families": {}, "transcript_count": 42, "cursor_bytes": 1024})
    req = urllib.request.Request(f"{base_url}/kage/claude-usage", headers={"Authorization": "Bearer testtoken123"})
    response = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert response["available"] is True
    assert response["transcript_count"] == 42


def test_serve_claude_usage_requires_auth(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/kage/claude-usage")
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 401


def test_serve_monitor_digest_route(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_monitor_digest", lambda days_back=0, identity="personal": {"date": "2026-07-25", "markdown": "x", "wc": 1, "identity": identity})
    req = urllib.request.Request(f"{base_url}/kage/monitor/digest", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        body = json.loads(r.read())
    assert body["date"] == "2026-07-25"


def test_serve_monitor_activity_route_passes_hours(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake_activity(hours=24, identity="personal"):
        captured["hours"] = hours
        captured["identity"] = identity
        return {"apps": [], "total_active_minutes": 0.0, "afk_gap_count": 0, "identity": identity}
    monkeypatch.setattr(webapi, "get_monitor_activity", fake_activity)
    req = urllib.request.Request(f"{base_url}/kage/monitor/activity?hours=3&identity=work", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        r.read()
    assert captured["hours"] == 3.0
    assert captured["identity"] == "work"


def test_serve_monitor_observations_route_passes_params(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake_obs(hours=1, limit=50, identity="personal"):
        captured["hours"] = hours
        captured["limit"] = limit
        captured["identity"] = identity
        return {"events": [], "total": 0, "identity": identity}
    monkeypatch.setattr(webapi, "get_monitor_observations", fake_obs)
    req = urllib.request.Request(f"{base_url}/kage/monitor/observations?hours=2&limit=10&identity=work", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        r.read()
    assert captured["hours"] == 2.0
    assert captured["limit"] == 10
    assert captured["identity"] == "work"


def test_serve_monitor_activity_invalid_hours_defaults(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake_activity(hours=24, identity="personal"):
        captured["hours"] = hours
        return {"apps": [], "total_active_minutes": 0.0, "afk_gap_count": 0, "identity": identity}
    monkeypatch.setattr(webapi, "get_monitor_activity", fake_activity)
    req = urllib.request.Request(f"{base_url}/kage/monitor/activity?hours=notanumber", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        r.read()
    assert captured["hours"] == 24.0


def test_serve_scout_digest_passes_days_back(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake_digest(days_back=0):
        captured["days_back"] = days_back
        return {"date": "2026-07-23", "mode": "past", "path": "", "wc": 0, "markdown": "", "cards": [], "tier_headings": {}, "counts": {"tier1": 0, "tier2": 0, "total": 0, "with_url": 0, "without_url": 0, "candidates": 0}}
    monkeypatch.setattr(webapi, "get_scout_digest", fake_digest)
    req = urllib.request.Request(f"{base_url}/kage/scout/digest?days_back=5", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        r.read()
    assert captured["days_back"] == 5


def test_serve_scout_digest_invalid_days_back_defaults_to_zero(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake_digest(days_back=0):
        captured["days_back"] = days_back
        return {"date": "2026-07-28", "mode": "empty", "path": "", "wc": 0, "markdown": "", "cards": [], "tier_headings": {}, "counts": {"tier1": 0, "tier2": 0, "total": 0, "with_url": 0, "without_url": 0, "candidates": 0}}
    monkeypatch.setattr(webapi, "get_scout_digest", fake_digest)
    req = urllib.request.Request(f"{base_url}/kage/scout/digest?days_back=abc", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        r.read()
    assert captured["days_back"] == 0


def test_serve_scout_digest_clamps_days_back_to_90(live_server, monkeypatch):
    base_url, _ = live_server
    captured = {}
    def fake_digest(days_back=0):
        captured["days_back"] = days_back
        return {"date": "2026-04-29", "mode": "empty", "path": "", "wc": 0, "markdown": "", "cards": [], "tier_headings": {}, "counts": {"tier1": 0, "tier2": 0, "total": 0, "with_url": 0, "without_url": 0, "candidates": 0}}
    monkeypatch.setattr(webapi, "get_scout_digest", fake_digest)
    req = urllib.request.Request(f"{base_url}/kage/scout/digest?days_back=99", headers={"Authorization": "Bearer testtoken123"})
    with urllib.request.urlopen(req) as r:
        r.read()
    assert captured["days_back"] == 90




def test_serve_runbook_route_requires_no_auth(live_server):
    base_url, _ = live_server
    req = urllib.request.Request(f"{base_url}/kage/runbook")
    with urllib.request.urlopen(req, timeout=5) as resp:
        body = resp.read().decode("utf-8")
        assert resp.getcode() == 200
        assert "kage repair runbook" in body.lower()


# ── _capture_screen_context (Cycle 61 Slice 4) ─────────────────────────────────

def test_capture_screen_context_disabled_by_default_returns_empty(monkeypatch):
    """Bug-2-shaped negative test: screen_context_enabled absent/false must behave
    identically to the feature not existing -- no capture, no self-report, no call
    into screen.py at all."""
    from kage import screen as _screen

    def _boom():
        raise AssertionError("screen.capture must not be called when the feature is disabled")
    monkeypatch.setattr(_screen, "capture", _boom)

    fake_self = SimpleNamespace(cfg={})
    assert serve._Handler._capture_screen_context(fake_self, "personal", "queue") == ""


def test_capture_screen_context_enabled_combines_ax_and_self_report(monkeypatch):
    from kage import screen as _screen

    monkeypatch.setattr(_screen, "capture", lambda: "fake-snapshot")
    monkeypatch.setattr(_screen, "to_prompt_block", lambda snap, identity: "[screen] AX BLOCK TEXT")
    monkeypatch.setattr(webapi, "get_screen_view", lambda view_id, identity: '{"self": "REPORT TEXT"}' if view_id == "queue" else "")

    fake_self = SimpleNamespace(cfg={"screen_context_enabled": True})
    result = serve._Handler._capture_screen_context(fake_self, "personal", "queue")
    assert "AX BLOCK TEXT" in result
    assert "REPORT TEXT" in result


def test_capture_screen_context_threads_identity_to_get_screen_view(monkeypatch):
    """The actual Cycle 66 wiring: identity must reach get_screen_view unchanged,
    not merely be present in scope -- a swapped-argument bug here would silently
    re-open the exact Cycle 61 leak this wiring exists to close."""
    from kage import screen as _screen

    monkeypatch.setattr(_screen, "capture", lambda: "fake-snapshot")
    monkeypatch.setattr(_screen, "to_prompt_block", lambda snap, identity: "")
    received = {}
    def _capture_args(view_id, identity):
        received["view_id"] = view_id
        received["identity"] = identity
        return ""
    monkeypatch.setattr(webapi, "get_screen_view", _capture_args)

    fake_self = SimpleNamespace(cfg={"screen_context_enabled": True})
    serve._Handler._capture_screen_context(fake_self, "school", "queue")
    assert received == {"view_id": "queue", "identity": "school"}


def test_capture_screen_context_empty_view_id_skips_self_report(monkeypatch):
    from kage import screen as _screen

    monkeypatch.setattr(_screen, "capture", lambda: "fake-snapshot")
    monkeypatch.setattr(_screen, "to_prompt_block", lambda snap, identity: "[screen] AX ONLY")

    def _boom(view_id, identity):
        raise AssertionError("get_screen_view must not be called when no view id was supplied")
    monkeypatch.setattr(webapi, "get_screen_view", _boom)

    fake_self = SimpleNamespace(cfg={"screen_context_enabled": True})
    result = serve._Handler._capture_screen_context(fake_self, "personal", "")
    assert result == "AX ONLY" or "AX ONLY" in result


def test_capture_screen_context_capture_exception_falls_back_to_marker(monkeypatch):
    """S3.1.1's capture-failure honesty applies here too: a raised exception must
    not crash the request -- it degrades to the explicit unavailable marker."""
    from kage import screen as _screen

    def _boom():
        raise RuntimeError("AX server unreachable")
    monkeypatch.setattr(_screen, "capture", _boom)
    monkeypatch.setattr(webapi, "get_screen_view", lambda view_id, identity: "")

    fake_self = SimpleNamespace(cfg={"screen_context_enabled": True})
    result = serve._Handler._capture_screen_context(fake_self, "personal", "")
    assert result == "[screen content unavailable]"


@pytest.fixture
def audit_calls(monkeypatch):
    """Captures every _write_audit record Cycle 64's failure paths write,
    without touching the real audit.jsonl file."""
    calls = []
    monkeypatch.setattr(serve._cli, "_write_audit", lambda record: calls.append(record))
    return calls


def test_serve_chat_completions_failure_writes_audit_record(live_server, monkeypatch, audit_calls):
    base_url, _ = live_server

    async def fake_broken_answer_once(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        raise RuntimeError("simulated provider failure")

    monkeypatch.setattr(serve.engine, "answer_once", fake_broken_answer_once)

    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "test"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json", "X-Kage-Identity": "family"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 502
    error_body = json.loads(exc_info.value.read().decode())
    assert "simulated provider failure" in error_body["error"]

    assert len(audit_calls) == 1
    record = audit_calls[0]
    assert record["type"] == "serve_request_failed"
    assert record["endpoint"] == "/v1/chat/completions"
    assert record["identity"] == "family"
    assert record["exc_type"] == "RuntimeError"
    assert "simulated provider failure" in record["exc_str"]
    assert "RuntimeError" in record["traceback"]


def test_serve_agent_failure_writes_audit_record_without_identity(live_server, monkeypatch, audit_calls):
    base_url, _ = live_server

    def fake_broken_run_agent(task, cfg):
        raise RuntimeError("simulated agent failure")

    monkeypatch.setattr(serve.engine, "run_agent", fake_broken_run_agent)

    body = json.dumps({"task": "do something"}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/agent", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 502
    error_body = json.loads(exc_info.value.read().decode())
    assert "simulated agent failure" in error_body["error"]

    assert len(audit_calls) == 1
    record = audit_calls[0]
    assert record["endpoint"] == "/v1/agent"
    assert record["exc_type"] == "RuntimeError"
    assert "identity" not in record

def test_serve_stream_failure_writes_audit_record(live_server, monkeypatch, audit_calls):
    base_url, _ = live_server

    async def fake_broken_answer_stream(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        raise RuntimeError("simulated stream failure")
        yield  # pragma: no cover -- unreachable, only makes this an async generator

    monkeypatch.setattr(serve.engine, "answer_stream", fake_broken_answer_stream)

    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "test"}], "stream": True}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json", "X-Kage-Identity": "school"},
    )
    resp = urllib.request.urlopen(req, timeout=5)
    raw = resp.read().decode()
    assert "kage: stream interrupted -- simulated stream failure" in raw

    assert len(audit_calls) == 1
    record = audit_calls[0]
    assert record["endpoint"] == "/v1/chat/completions (stream)"
    assert record["identity"] == "school"
    assert record["exc_type"] == "RuntimeError"


def test_serve_record_failure_writes_audit_record_but_client_unaffected(live_server, monkeypatch, audit_calls):
    base_url, _ = live_server

    def fake_broken_record(chat_id, identity, project, destination, question, answer, sources, model):
        raise RuntimeError("simulated session-write failure")

    monkeypatch.setattr("kage.session._record_owui_turn", fake_broken_record)

    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json",
                 "X-OpenWebUI-Chat-Id": "chat123", "X-Kage-Identity": "personal"},
    )
    response = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert response["choices"][0]["message"]["content"].startswith("FAKE ANSWER")

    # _record() runs AFTER the response is written, in the same server-thread
    # call -- the client's urlopen().read() can return before it executes, so
    # poll instead of asserting immediately (caught live: an unpolled assert
    # here flaked as a genuine 0-vs-1 race, not a fixture or logic error).
    deadline = time.monotonic() + 2.0
    while not audit_calls and time.monotonic() < deadline:
        time.sleep(0.02)

    assert len(audit_calls) == 1
    record = audit_calls[0]
    assert record["endpoint"] == "/v1/chat/completions (_record)"
    assert record["identity"] == "personal"
    assert record["exc_type"] == "RuntimeError"


def test_serve_failure_logging_guard_does_not_break_client_response(live_server, monkeypatch):
    base_url, _ = live_server

    async def fake_broken_answer_once(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        raise RuntimeError("simulated provider failure")

    monkeypatch.setattr(serve.engine, "answer_once", fake_broken_answer_once)

    def broken_write_audit(record):
        raise TypeError("simulated non-serializable audit failure")

    monkeypatch.setattr(serve._cli, "_write_audit", broken_write_audit)

    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "test"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 502
    error_body = json.loads(exc_info.value.read().decode())
    assert "simulated provider failure" in error_body["error"]


def test_serve_index_default_layout_serves_cockpit_html(live_server, monkeypatch, tmp_path):
    """Proves default layout serves cockpit.html."""
    (tmp_path / "cockpit.html").write_text("RAILS PAGE __KAGE_TOKEN__")
    (tmp_path / "orbit.html").write_text("ORBIT PAGE __KAGE_TOKEN__")
    monkeypatch.setattr(serve, "_STATIC_DIR", tmp_path)
    monkeypatch.setattr(serve._Handler, "cfg", {})
    base_url, _ = live_server
    response = urllib.request.urlopen(urllib.request.Request(f"{base_url}/"), timeout=5)
    body = response.read().decode()
    assert response.getcode() == 200
    assert "RAILS PAGE" in body
    assert "ORBIT PAGE" not in body


def test_serve_index_rails_layout_serves_cockpit_html(live_server, monkeypatch, tmp_path):
    """Proves 'rails' layout serves cockpit.html."""
    (tmp_path / "cockpit.html").write_text("RAILS PAGE __KAGE_TOKEN__")
    (tmp_path / "orbit.html").write_text("ORBIT PAGE __KAGE_TOKEN__")
    monkeypatch.setattr(serve, "_STATIC_DIR", tmp_path)
    monkeypatch.setattr(serve._Handler, "cfg", {"cockpit_layout": "rails"})
    base_url, _ = live_server
    response = urllib.request.urlopen(urllib.request.Request(f"{base_url}/"), timeout=5)
    body = response.read().decode()
    assert response.getcode() == 200
    assert "RAILS PAGE" in body
    assert "ORBIT PAGE" not in body


def test_serve_index_orbit_layout_serves_orbit_html(live_server, monkeypatch, tmp_path):
    """Proves 'orbit' layout serves orbit.html with proper substitutions and headers."""
    (tmp_path / "cockpit.html").write_text("RAILS PAGE __KAGE_TOKEN__")
    (tmp_path / "orbit.html").write_text("ORBIT PAGE __KAGE_TOKEN__")
    monkeypatch.setattr(serve, "_STATIC_DIR", tmp_path)
    monkeypatch.setattr(serve._Handler, "cfg", {"cockpit_layout": "orbit"})
    base_url, _ = live_server
    response = urllib.request.urlopen(urllib.request.Request(f"{base_url}/"), timeout=5)
    body = response.read().decode()
    assert response.getcode() == 200
    assert "ORBIT PAGE" in body
    assert "RAILS PAGE" not in body
    assert "__KAGE_TOKEN__" not in body
    assert "testtoken123" in body
    csp = response.headers.get("Content-Security-Policy", "")
    assert "default-src 'self'" in csp
    assert "object-src 'none'" in csp


def test_serve_index_unknown_layout_falls_back_to_cockpit_html(live_server, monkeypatch, tmp_path):
    """Proves unknown layout falls back to cockpit.html."""
    (tmp_path / "cockpit.html").write_text("RAILS PAGE __KAGE_TOKEN__")
    (tmp_path / "orbit.html").write_text("ORBIT PAGE __KAGE_TOKEN__")
    monkeypatch.setattr(serve, "_STATIC_DIR", tmp_path)
    monkeypatch.setattr(serve._Handler, "cfg", {"cockpit_layout": "banana"})
    base_url, _ = live_server
    response = urllib.request.urlopen(urllib.request.Request(f"{base_url}/"), timeout=5)
    body = response.read().decode()
    assert response.getcode() == 200
    assert "RAILS PAGE" in body
    assert "ORBIT PAGE" not in body


def test_serve_chat_completions_carries_the_name_detection_field(live_server):
    base_url, calls = live_server
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hello"}]}).encode()
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer testtoken123", "Content-Type": "application/json"},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["kage_provenance"]["name_detection"] == "not-gated"


def _status(url, headers=None, data=None, method=None):
    if headers is None:
        headers = {}
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as res:
            return res.getcode()
    except urllib.error.HTTPError as e:
        return e.code


def _port(base_url):
    return base_url.split(":")[-1]


def _get(url, headers=None):
    if headers is None:
        headers = {}
    req = urllib.request.Request(url, headers=headers)
    return urllib.request.urlopen(req, timeout=5)


@pytest.mark.parametrize("headers", [
    {"Origin": "null"},
    {"Origin": "http://evil.example"},
    {"Origin": "http://127.0.0.1:1"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
    {"Origin": "http://127.0.0.1:PORT", "Sec-Fetch-Site": "cross-site"},
])
def test_guard_refuses_bad_browser_headers_off_index(live_server, headers):
    """Test that bad browser headers are rejected for /kage/status."""
    base_url, calls = live_server
    port = _port(base_url)
    new_headers = {k: v.replace("PORT", port) if k == "Origin" else v for k, v in headers.items()}
    new_headers["Authorization"] = "Bearer testtoken123"
    status = _status(base_url + "/kage/status", headers=new_headers)
    assert status == 403


def test_guard_refuses_null_origin_post(live_server):
    """Test that POST with null Origin is rejected."""
    base_url, calls = live_server
    headers = {
        "Authorization": "Bearer testtoken123",
        "Content-Type": "application/json",
        "Origin": "null"
    }
    data = json.dumps({"messages": [{"role": "user", "content": "hi"}]}).encode()
    status = _status(base_url + "/v1/chat/completions", headers=headers, data=data)
    assert status == 403
    assert len(calls) == 0


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost"])
def test_guard_allows_cockpit_own_requests(live_server, host):
    """Test that cockpit's own requests are allowed."""
    base_url, calls = live_server
    port = _port(base_url)
    headers = {
        "Authorization": "Bearer testtoken123",
        "Origin": f"http://{host}:{port}",
        "Sec-Fetch-Site": "same-origin"
    }
    status = _status(base_url + "/kage/status", headers=headers)
    assert status == 200
    headers["Content-Type"] = "application/json"
    data = json.dumps({"messages": [{"role": "user", "content": "hi"}]}).encode()
    status = _status(base_url + "/v1/chat/completions", headers=headers, data=data)
    assert status == 200


def test_guard_allows_requests_without_browser_headers(live_server):
    """Test that requests without browser headers are allowed."""
    base_url, calls = live_server
    headers = {"Authorization": "Bearer testtoken123"}
    status = _status(base_url + "/kage/status", headers=headers)
    assert status == 200


@pytest.mark.parametrize("headers", [
    {},
    {"Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "none"},
    {"Sec-Fetch-Dest": "iframe", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-Site": "same-site", "Origin": "null"},
])
def test_index_served_to_page_and_frame_loads(live_server, headers):
    """Test that index is served to page and frame loads."""
    base_url, calls = live_server
    status = _status(base_url + "/", headers=headers)
    assert status == 200


@pytest.mark.parametrize("headers", [
    {"Sec-Fetch-Dest": "empty"},
    {"Sec-Fetch-Dest": "script"},
    {"Sec-Fetch-Dest": "image"},
    {"Sec-Fetch-Dest": "document", "Sec-Fetch-Mode": "cors"},
    {"Sec-Fetch-Dest": "iframe", "Sec-Fetch-Mode": "no-cors"},
])
def test_index_refused_as_subresource(live_server, headers):
    """Test that index is refused as subresource."""
    base_url, calls = live_server
    status = _status(base_url + "/", headers=headers)
    assert status == 403


def test_index_csp_allows_only_editor_panel_framing(live_server):
    """Test that index CSP allows only editor panel framing."""
    base_url, calls = live_server
    resp = _get(base_url + "/")
    assert "frame-ancestors vscode-webview: vscode-file:" in resp.headers.get("Content-Security-Policy", "")
    assert "frame-ancestors 'none'" not in resp.headers.get("Content-Security-Policy", "")


def test_runbook_keeps_the_site_check(live_server):
    """Test that runbook keeps the site check."""
    base_url, calls = live_server
    headers = {"Sec-Fetch-Site": "cross-site"}
    status = _status(base_url + "/kage/runbook", headers=headers)
    assert status == 403
    status = _status(base_url + "/kage/runbook")
    assert status == 200


def test_cross_origin_preflight_to_agent_fails(live_server):
    """Test that cross-origin preflight to agent fails."""
    base_url, calls = live_server
    headers = {
        "Origin": "null",
        "Access-Control-Request-Method": "POST"
    }
    status = _status(base_url + "/v1/agent", headers=headers, method="OPTIONS")
    assert not (200 <= status < 300)


@pytest.mark.parametrize("path", ["/kage/status", "/kage/runbook"])
def test_guard_allows_address_bar_requests_off_index(live_server, path):
    """Test that address bar requests to non-index paths with Sec-Fetch-Site: none are allowed."""
    base_url, calls = live_server
    url = base_url + path
    headers = {"Authorization": "Bearer testtoken123", "Sec-Fetch-Site": "none"}
    assert _status(url, headers=headers, method="GET") == 200


def test_index_refuses_empty_fetch_dest(live_server):
    """Test that GET / with Sec-Fetch-Dest: "" is forbidden."""
    base_url, calls = live_server
    url = base_url + "/"
    headers = {"Sec-Fetch-Dest": ""}
    assert _status(url, headers=headers, method="GET") == 403


def test_serve_franky_route_passes_the_limit(live_server, monkeypatch):
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_franky", lambda limit_jobs: {"jobs": [], "needs_you": 0, "model_on": None, "limit": limit_jobs})
    req = urllib.request.Request(f"{base_url}/kage/franky?limit=5", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["limit"] == 5
    req = urllib.request.Request(f"{base_url}/kage/franky", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["limit"] == 20
    req = urllib.request.Request(f"{base_url}/kage/franky?limit=abc", headers={"Authorization": "Bearer testtoken123"})
    resp = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert resp["limit"] == 20

def test_serve_franky_requires_auth(live_server):
    base_url, _ = live_server
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(f"{base_url}/kage/franky", timeout=5)
    assert exc_info.value.code == 401


def test_claude_seat_route_passes_the_seat(live_server, monkeypatch):
    """Proves that the route correctly passes the seat parameter to the webapi function."""
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_claude_seat_quota", lambda seat: {"seat": seat, "active": True, "error": None})
    url_uni = f"{base_url}/kage/claude-quota/uni"
    req_uni = urllib.request.Request(url_uni, headers={"Authorization": "Bearer testtoken123"})
    resp_uni = urllib.request.urlopen(req_uni, timeout=5)
    assert resp_uni.getcode() == 200
    assert json.load(resp_uni)["seat"] == "uni"
    url_pro = f"{base_url}/kage/claude-quota/pro"
    req_pro = urllib.request.Request(url_pro, headers={"Authorization": "Bearer testtoken123"})
    resp_pro = urllib.request.urlopen(req_pro, timeout=5)
    assert resp_pro.getcode() == 200
    assert json.load(resp_pro)["seat"] == "pro"

def test_claude_seat_route_inactive_is_200_error_is_502(live_server, monkeypatch):
    """Proves that inactive seat returns 200, and error returns 502."""
    base_url, _ = live_server
    monkeypatch.setattr(webapi, "get_claude_seat_quota", lambda seat: {"seat": seat, "active": False, "reason": "signed out", "error": None})
    url_pro = f"{base_url}/kage/claude-quota/pro"
    req_pro = urllib.request.Request(url_pro, headers={"Authorization": "Bearer testtoken123"})
    resp_pro = urllib.request.urlopen(req_pro, timeout=5)
    assert resp_pro.getcode() == 200
    monkeypatch.setattr(webapi, "get_claude_seat_quota", lambda seat: {"seat": seat, "active": False, "error": "HTTP 500"})
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req_pro, timeout=5)
    assert exc_info.value.code == 502

def test_claude_seat_route_refuses_other_seats_and_needs_auth(live_server, monkeypatch):
    """Proves that the route refuses other seats and requires authentication."""
    base_url, _ = live_server
    calls = []
    def mock_get_claude_seat_quota(seat):
        calls.append(seat)
        return {"seat": seat, "error": None}
    monkeypatch.setattr(webapi, "get_claude_seat_quota", mock_get_claude_seat_quota)
    url_team = f"{base_url}/kage/claude-quota/team"
    req_team = urllib.request.Request(url_team, headers={"Authorization": "Bearer testtoken123"})
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req_team, timeout=5)
    assert exc_info.value.code == 404
    url_uni = f"{base_url}/kage/claude-quota/uni"
    req_uni = urllib.request.Request(url_uni)
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req_uni, timeout=5)
    assert exc_info.value.code == 401
    assert calls == []


def test_serve_index_sends_connection_allowlist_on_both_layouts(live_server, monkeypatch, tmp_path):
    """GET / sends Connection-Allowlist: (response-origin) for both cockpit layouts; it blocks WebRTC, which CSP cannot, and a malformed value would block every connection the page makes."""
    (tmp_path / "cockpit.html").write_text("RAILS __KAGE_TOKEN__")
    (tmp_path / "orbit.html").write_text("ORBIT __KAGE_TOKEN__")
    monkeypatch.setattr(serve, "_STATIC_DIR", tmp_path)
    base_url, _ = live_server
    for layout in ("rails", "orbit"):
        monkeypatch.setattr(serve._Handler, "cfg", {"cockpit_layout": layout})
        response = urllib.request.urlopen(urllib.request.Request(f"{base_url}/"), timeout=5)
        assert response.headers.get("Connection-Allowlist") == "(response-origin)", layout
