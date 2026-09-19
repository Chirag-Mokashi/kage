import json
import threading
import urllib.request
from http.server import HTTPServer
from types import SimpleNamespace

import pytest

from kage import runtime, serve, session
from kage.store import Store


@pytest.fixture
def rec_store(monkeypatch, tmp_path):
    db = tmp_path / "kage.db"
    store = Store(db)
    store.init_schema()
    monkeypatch.setattr(runtime, "store", store)
    return store


def _turns(store, session_id):
    conn = store.connect()
    try:
        return conn.execute(
            "SELECT role, content, note_ids FROM session_turns WHERE session_id=? ORDER BY idx", (session_id,)
        ).fetchall()
    finally:
        conn.close()


def _fake_handler(destination="ollama"):
    return SimpleNamespace(cfg={}, destination=destination)


def test_records_user_and_assistant(rec_store):
    session._record_owui_turn("owui-c1", "personal", None, "ollama", "hello?", "hi there", [], "local:test")
    rows = [(r[0], r[1]) for r in _turns(rec_store, "owui-c1")]
    assert rows == [("user", "hello?"), ("assistant", "hi there")]


def test_dedup_resend_records_user_once(rec_store):
    session._record_owui_turn("owui-c1", "personal", None, "ollama", "hello?", "ans1", [], "local:test")
    session._record_owui_turn("owui-c1", "personal", None, "ollama", "hello?", "ans2", [], "local:test")
    users = [r for r in _turns(rec_store, "owui-c1") if r[0] == "user"]
    assert len(users) == 1, "user turn must be recorded once on resend"


def test_session_created_once_no_integrity_error(rec_store):
    session._record_owui_turn("owui-c2", "personal", None, "ollama", "q1", "a1", [], "m")
    session._record_owui_turn("owui-c2", "personal", None, "ollama", "q2", "a2", [], "m")
    conn = rec_store.connect()
    try:
        n = conn.execute("SELECT COUNT(*) FROM sessions WHERE session_id=?", ("owui-c2",)).fetchone()[0]
    finally:
        conn.close()
    assert n == 1


def test_dedup_survives_long_prior_turn(rec_store):
    session._record_owui_turn("owui-c3", "personal", None, "ollama", "q", "x" * 40000, [], "m")
    session._record_owui_turn("owui-c3", "personal", None, "ollama", "q", "y", [], "m")
    users = [r for r in _turns(rec_store, "owui-c3") if r[0] == "user"]
    assert len(users) == 1, "dedup must survive a long prior assistant turn (direct SELECT, not budgeted read)"


def test_identity_bound_at_session_create(rec_store):
    session._record_owui_turn("owui-c4", "personal", None, "claude", "q", "a", [], "claude")
    conn = rec_store.connect()
    try:
        ident = conn.execute("SELECT identity FROM sessions WHERE session_id=?", ("owui-c4",)).fetchone()[0]
    finally:
        conn.close()
    assert ident == "personal"


def test_no_chat_id_no_recording(rec_store):
    serve._Handler._record(_fake_handler(), "", "hello?", "hi", [], "personal", "ollama")
    assert _turns(rec_store, "owui-") == []


def test_title_gen_filtered(rec_store):
    serve._Handler._record(_fake_handler(), "c9", "### Task:\nGenerate a title\n### Chat History:\n...", "Some Title", [], "personal", "ollama")
    assert _turns(rec_store, "owui-c9") == []


def test_empty_answer_not_recorded(rec_store):
    serve._Handler._record(_fake_handler(), "c10", "hello?", "", [], "personal", "ollama")
    assert _turns(rec_store, "owui-c10") == []


@pytest.fixture
def stream_rec_server(monkeypatch, rec_store):
    async def fake_answer_stream(question, history, identity, project, cfg, destination, screen_context="", client_device=""):
        yield {"type": "reasoning", "delta": "thinking"}
        yield {"type": "content", "delta": "the "}
        yield {"type": "content", "delta": "answer"}
        yield {"type": "provenance", "value": {
            "destination": "ollama", "arm_names": [], "egressing_arms": [],
            "warm_facts_count": 0, "masked_count": 0, "egress_diff": [],
            "provider": "local:test", "sources": ["note-xyz789"],
            "screen_context_used": False,
        }}
    monkeypatch.setattr(serve.engine, "answer_stream", fake_answer_stream)
    serve._Handler.cfg = {}
    serve._Handler.token = "tok"
    serve._Handler.destination = "ollama"
    server = HTTPServer(("127.0.0.1", 0), serve._Handler)
    port = server.server_address[1]
    serve._Handler.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    t = threading.Thread(target=server.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        t.join(timeout=2)


def test_streaming_records_content_not_footer(stream_rec_server, rec_store):
    body = json.dumps({"model": "kage", "stream": True, "messages": [{"role": "user", "content": "q?"}]}).encode()
    req = urllib.request.Request(
        f"{stream_rec_server}/v1/chat/completions", data=body,
        headers={"Authorization": "Bearer tok", "Content-Type": "application/json", "X-OpenWebUI-Chat-Id": "cs1"},
    )
    urllib.request.urlopen(req, timeout=5).read()
    rows = _turns(rec_store, "owui-cs1")
    assistant = [r[1] for r in rows if r[0] == "assistant"]
    assert assistant == ["the answer"], f"assistant turn must be joined engine content only, got {assistant}"
    assert all("ms]" not in r[1] for r in rows), "telemetry footer must not be recorded into a turn"
    note_ids = json.loads([r[2] for r in rows if r[0] == "assistant"][0])
    assert note_ids == ["note-xyz789"], f"streamed turn must record note_ids from the engine's provenance frame, got {note_ids}"
