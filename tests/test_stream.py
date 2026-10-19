import asyncio
import json
import re
import threading
import urllib.error
import urllib.request
from http.server import HTTPServer

import pytest

from kage import cli, engine, notes, retrieval, runtime, serve
from fakes import RecordingCloud

_PLACEHOLDER_RE = re.compile(r"\[[A-Z0-9_]+_\d+\]")
_ROW = ("id1", "proj", "2026-01-01T00:00:00+00:00", "memory/id1.md", "snip", None, None, None)


class _EchoCloud(RecordingCloud):
    def complete(self, provider_name, system, messages, cfg):
        self.calls.append({"system": system, "messages": list(messages)})
        return messages[-1]["content"]


async def _collect(agen):
    return [d async for d in agen]


def test_answer_stream_local_streams_and_never_gates(monkeypatch):
    """destination='ollama' -> masked is False -> the gate must NEVER run, and the
    local streaming reader's deltas pass straight through."""
    monkeypatch.setattr(retrieval, "_search", lambda *a, **kw: [])
    monkeypatch.setattr(cli, "_detect_arms", lambda *a, **kw: [])

    def boom(*a, **kw):
        raise AssertionError("gate must not run for local (masked=False)")
    monkeypatch.setattr(cli, "_disclosure_gate", boom)
    from kage import gate
    monkeypatch.setattr(gate, "two_pass_gate", boom)

    def fake_stream_local(prep, history, cfg):
        yield {"type": "reasoning", "delta": "thinking..."}
        yield {"type": "content", "delta": "hello there"}
    monkeypatch.setattr(engine, "_stream_local", fake_stream_local)

    deltas = asyncio.run(_collect(engine.answer_stream("hi", [], "personal", None, {}, "ollama")))
    assert {"type": "reasoning", "delta": "thinking..."} in deltas
    assert {"type": "content", "delta": "hello there"} in deltas
    assert deltas[-1]["type"] == "provenance"
    assert deltas[-1]["value"]["destination"] == "ollama"
    assert deltas[-1]["value"]["masked_count"] == 0
    assert deltas[-1]["value"]["egress_diff"] == []


def test_answer_stream_local_provenance_reflects_arm_masking(monkeypatch):
    """Cycle 58 A5: the LIVE cockpit path (answer_stream's local branch, since
    Cycle 52 made streaming unconditional) must derive masked_count/egress_diff
    from the arm's own masking event, not hardcode 0/[]."""
    monkeypatch.setattr(retrieval, "_search", lambda *a, **kw: [])
    monkeypatch.setattr(cli, "_detect_arms", lambda *a, **kw: ["browser"])

    async def fake_call_arm(arm_name, question, identity, mask_map=None):
        if mask_map is not None:
            mask_map["[EMAIL_1]"] = "leakme@synthetic.test"
        return "fetched page content"
    monkeypatch.setattr(cli, "_call_arm", fake_call_arm)
    monkeypatch.setattr(engine._arms, "arm_reaches_network", lambda arm_name, identity: True)

    def fake_stream_local(prep, history, cfg):
        yield {"type": "content", "delta": "hello there"}
    monkeypatch.setattr(engine, "_stream_local", fake_stream_local)

    deltas = asyncio.run(_collect(engine.answer_stream("fetch this page", [], "personal", None, {}, "ollama")))
    assert deltas[-1]["type"] == "provenance"
    assert deltas[-1]["value"]["masked_count"] == 1
    assert deltas[-1]["value"]["egress_diff"] == [{"placeholder": "[EMAIL_1]", "value": "leakme@synthetic.test"}]


def test_answer_stream_cloud_yields_exactly_one_content_delta_restored(monkeypatch):
    """LOAD-BEARING: the cloud path must buffer + restore whole, then yield ONE
    content delta. If someone makes cloud stream token-live, delta_count != 1 and
    this fails. Also proves restore happened and raw PII never reached the sink."""
    monkeypatch.setattr(retrieval, "_search", lambda *a, **kw: [_ROW])
    monkeypatch.setattr(notes, "_read_body", lambda *a, **kw: "call 9876543210@ybl for details")
    monkeypatch.setattr(cli, "_detect_arms", lambda *a, **kw: [])
    monkeypatch.setattr(cli, "_disclosure_gate", lambda rows, cfg, identity=None, project=None: (rows, [], {}))
    rec = _EchoCloud()
    monkeypatch.setattr(runtime, "cloud", rec)

    deltas = asyncio.run(_collect(engine.answer_stream("contact?", [], "personal", None, {}, "claude")))
    content_deltas = [d for d in deltas if d["type"] == "content"]
    assert len(content_deltas) == 1, "cloud must yield exactly one content delta (buffered, not token-live)"
    assert "9876543210@ybl" in content_deltas[0]["delta"], "restore() must reconstruct the real value"
    assert "9876543210@ybl" not in rec.all_text(), "raw PII must never reach the cloud sink"
    assert deltas[-1]["type"] == "provenance"
    assert deltas[-1]["value"]["destination"] == "claude"
    assert deltas[-1]["value"]["masked_count"] == 1


def test_answer_stream_never_emits_a_placeholder(monkeypatch):
    """Golden invariant: concatenate every delta across the (masking) cloud path;
    no placeholder-shaped substring may ever appear in the streamed output."""
    monkeypatch.setattr(retrieval, "_search", lambda *a, **kw: [_ROW])
    monkeypatch.setattr(notes, "_read_body", lambda *a, **kw: "email me at 9876543210@ybl or call 9998887777")
    monkeypatch.setattr(cli, "_detect_arms", lambda *a, **kw: [])
    monkeypatch.setattr(cli, "_disclosure_gate", lambda rows, cfg, identity=None, project=None: (rows, [], {}))
    rec = _EchoCloud()
    monkeypatch.setattr(runtime, "cloud", rec)

    deltas = asyncio.run(_collect(engine.answer_stream("contact?", [], "personal", None, {}, "claude")))
    joined = "".join(d["delta"] for d in deltas if d["type"] in ("content", "reasoning"))
    assert not _PLACEHOLDER_RE.search(joined), f"a placeholder leaked into the stream: {joined!r}"


@pytest.fixture
def stream_server(monkeypatch):
    async def fake_answer_stream(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        yield {"type": "reasoning", "delta": "let me think"}
        yield {"type": "content", "delta": "final answer"}
        yield {"type": "provenance", "value": {
            "destination": "claude",
            "arm_names": ["websearch"],
            "egressing_arms": ["websearch"],
            "warm_facts_count": 2,
            "masked_count": 1,
            "egress_diff": [{"placeholder": "[EMAIL_1]", "value": "real@example.test"}],
            "provider": "claude",
            "sources": ["note-abc123"],
            "screen_context_used": False,
        }}
    monkeypatch.setattr(serve.engine, "answer_stream", fake_answer_stream)

    async def fake_answer_once(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        return {"answer": "buffered answer", "sources": [], "provider": "local:test", "withheld_count": 0, "destination": destination, "arm_names": [], "egressing_arms": [], "warm_facts_count": 0, "masked_count": 0, "egress_diff": [], "screen_context_used": False, "name_detection": "not-gated", "client_device": client_device}
    monkeypatch.setattr(serve.engine, "answer_once", fake_answer_once)

    serve._Handler.cfg = {}
    serve._Handler.token = "tok"
    serve._Handler.destination = "ollama"
    server = HTTPServer(("127.0.0.1", 0), serve._Handler)
    port = server.server_address[1]
    serve._Handler.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_serve_stream_true_returns_sse(stream_server):
    body = json.dumps({"model": "kage", "stream": True, "messages": [{"role": "user", "content": "hi"}]}).encode()
    req = urllib.request.Request(f"{stream_server}/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer tok", "Content-Type": "application/json"})
    resp = urllib.request.urlopen(req, timeout=5)
    assert resp.headers.get("Content-Type") == "text/event-stream"
    raw = resp.read().decode()
    lines = [ln[len("data: "):] for ln in raw.splitlines() if ln.startswith("data: ")]
    assert lines[-1] == "[DONE]"
    chunks = [json.loads(ln) for ln in lines if ln != "[DONE]"]
    assert all(c["object"] == "chat.completion.chunk" for c in chunks)
    reasoning = "".join(c["choices"][0]["delta"].get("reasoning_content", "") for c in chunks)
    content = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks)
    assert "let me think" in reasoning
    assert "final answer" in content
    assert any(c["choices"][0].get("finish_reason") == "stop" for c in chunks)
    assert "· " in content and "ms]" in content, "footer must still be present without the opt-in"
    assert all("kage_provenance" not in c for c in chunks), "no opt-in -> no provenance on the wire"
    assert "real@example.test" not in raw, "no opt-in -> the real PII value must never reach the wire in ANY form, not just as a top-level key"


def test_serve_stream_provenance_only_when_opted_in(stream_server):
    body = json.dumps({
        "model": "kage", "stream": True,
        "stream_options": {"include_provenance": True},
        "messages": [{"role": "user", "content": "hi"}],
    }).encode()
    req = urllib.request.Request(f"{stream_server}/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer tok", "Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=5).read().decode()
    lines = [ln[len("data: "):] for ln in raw.splitlines() if ln.startswith("data: ")]
    chunks = [json.loads(ln) for ln in lines if ln != "[DONE]"]
    content = "".join(c["choices"][0]["delta"].get("content", "") for c in chunks)
    assert "ms]" not in content, "footer must be suppressed when opted in"
    stop_chunks = [c for c in chunks if c["choices"][0].get("finish_reason") == "stop"]
    assert len(stop_chunks) == 1
    prov = stop_chunks[0]["kage_provenance"]
    assert prov["destination"] == "claude"
    assert prov["egressing_arms"] == ["websearch"]
    assert prov["provider"] == "claude"
    assert prov["egress_diff"] == [{"placeholder": "[EMAIL_1]", "value": "real@example.test"}]
    assert "sources" not in prov, "sources must be stripped before serialization"
    non_stop_bytes = "\n".join(json.dumps(c) for c in chunks if c["choices"][0].get("finish_reason") != "stop")
    assert "real@example.test" not in non_stop_bytes, "egress_diff value must appear ONLY on the stop chunk, never inside a content/reasoning delta"


def test_serve_stream_error_emits_provenance_when_opted_in(stream_server, monkeypatch):
    async def boom_stream(question, history, identity, project, cfg, destination):
        raise RuntimeError("backend exploded")
        yield {"type": "content", "delta": "unreachable"}
    monkeypatch.setattr(serve.engine, "answer_stream", boom_stream)
    body = json.dumps({
        "model": "kage", "stream": True,
        "stream_options": {"include_provenance": True},
        "messages": [{"role": "user", "content": "hi"}],
    }).encode()
    req = urllib.request.Request(f"{stream_server}/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer tok", "Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=5).read().decode()
    lines = [ln[len("data: "):] for ln in raw.splitlines() if ln.startswith("data: ")]
    chunks = [json.loads(ln) for ln in lines if ln != "[DONE]"]
    stop_chunks = [c for c in chunks if c["choices"][0].get("finish_reason") == "stop"]
    assert len(stop_chunks) == 1
    assert stop_chunks[0]["kage_provenance"] == {"destination": "ollama"}, "fallback must carry ONLY destination -- no zero-filled reassurance fields"


def test_serve_stream_false_still_returns_json(stream_server):
    """Regression: omitting stream must keep the Slice-1 non-streaming JSON path."""
    body = json.dumps({"model": "kage", "messages": [{"role": "user", "content": "hi"}]}).encode()
    req = urllib.request.Request(f"{stream_server}/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer tok", "Content-Type": "application/json"})
    resp = urllib.request.urlopen(req, timeout=5)
    assert resp.headers.get("Content-Type") == "application/json"
    obj = json.loads(resp.read())
    assert obj["object"] == "chat.completion"
    assert "buffered answer" in obj["choices"][0]["message"]["content"]


def test_serve_stream_error_still_emits_done(stream_server, monkeypatch):
    """Blocker fix: if answer_stream raises after the 200 headers are sent, the
    client must still receive an interrupt delta + [DONE], never hang."""
    async def boom_stream(question, history, identity, project, cfg, destination):
        raise RuntimeError("backend exploded")
        yield {"type": "content", "delta": "unreachable"}
    monkeypatch.setattr(serve.engine, "answer_stream", boom_stream)
    body = json.dumps({"model": "kage", "stream": True, "messages": [{"role": "user", "content": "hi"}]}).encode()
    req = urllib.request.Request(f"{stream_server}/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer tok", "Content-Type": "application/json"})
    raw = urllib.request.urlopen(req, timeout=5).read().decode()
    assert raw.rstrip().endswith("[DONE]")
    assert "stream interrupted" in raw


class _FakeOllamaResp:
    def __init__(self, lines):
        self._lines = lines
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def __iter__(self):
        return iter(self._lines)


def test_stream_local_parses_ndjson_and_audits(monkeypatch):
    """Exercise the REAL _stream_local: NDJSON line parsing, thinking->reasoning and
    content->content delta extraction, no empty deltas, and the context-window audit
    firing on the done line when prompt_eval_count is near num_ctx."""
    lines = [
        b'{"message":{"thinking":"hmm","content":""}}\n',
        b'{"message":{"thinking":"","content":"hello"}}\n',
        b'{"message":{"content":""},"done":true,"prompt_eval_count":16380}\n',
    ]
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **kw: _FakeOllamaResp(lines))
    audits = []
    monkeypatch.setattr(cli, "_write_audit", lambda r: audits.append(r))
    prep = {"context": "", "q_for_answer": "hi"}
    deltas = list(engine._stream_local(prep, [], {"ollama_num_ctx": 16384}))
    pairs = [(d["type"], d["delta"]) for d in deltas]
    assert ("reasoning", "hmm") in pairs
    assert ("content", "hello") in pairs
    assert all(d["delta"] for d in deltas), "no empty deltas may be yielded"
    assert any(a.get("type") == "context_window_filled" for a in audits)


def test_stream_local_error_yields_interrupt(monkeypatch):
    """If urlopen raises mid-stream, _stream_local must degrade to a single
    interrupt content delta, never propagate the exception."""
    def boom(*a, **kw):
        raise urllib.error.URLError("ollama down")
    monkeypatch.setattr("urllib.request.urlopen", boom)
    prep = {"context": "", "q_for_answer": "hi"}
    deltas = list(engine._stream_local(prep, [], {"ollama_num_ctx": 16384}))
    assert len(deltas) == 1
    assert deltas[0]["type"] == "content"
    assert "stream interrupted" in deltas[0]["delta"]
