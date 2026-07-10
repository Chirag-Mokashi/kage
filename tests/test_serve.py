import json
import threading
import urllib.error
import urllib.request
from http.server import HTTPServer

import pytest

from kage import serve


@pytest.fixture
def live_server(monkeypatch):
    """Spin up serve._Handler on an OS-assigned free port (port=0), with
    engine.answer_once faked so no real model/network call happens. Single-
    threaded HTTPServer matches slice-1's design (concurrency is slice 4)."""
    calls = []

    async def fake_answer_once(question, history, identity, project, cfg, destination):
        calls.append({
            "question": question, "history": history,
            "identity": identity, "project": project, "destination": destination,
        })
        return {"answer": "FAKE ANSWER", "sources": [], "provider": "local:test", "withheld_count": 0}

    monkeypatch.setattr(serve.engine, "answer_once", fake_answer_once)

    serve._Handler.cfg = {}
    serve._Handler.token = "testtoken123"
    serve._Handler.destination = "ollama"
    server = HTTPServer(("127.0.0.1", 0), serve._Handler)
    port = server.server_address[1]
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
