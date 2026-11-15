import json
import socket
import threading
import time

import pytest

from kage import franky as F


def _tok(t, **extra):
    return json.dumps({"message": {"content": t}, "done": False, **extra}).encode() + b"\n"


DONE = json.dumps({"message": {"content": ""}, "done": True, "done_reason": "stop"}).encode() + b"\n"
FAST = {"first_s": 0.3, "quiet_s": 0.08, "kill_s": 0.2}


def _script(*runs):
    """A reader that plays one scripted run per attempt. A step is a (delay, kind, value)."""
    calls = []

    def reader(url, payload, q, holder, sock_timeout):
        calls.append(payload)
        for delay, kind, value in runs[len(calls) - 1]:
            time.sleep(delay)
            q.put((kind, value))
    reader.calls = calls
    return reader


def test_prompt_order_and_no_endpoint():
    """Role card, rulebook, precedent, contract, brief, then the previous page and defect; never the endpoint."""
    c = {"title": "T", "kind": "t", "endpoint": "/kage/limits", "fields": [{"path": "a", "type": "string"}]}
    p = F.build_prompt(c, "BRIEF-X", rulebook="RULE-X", precedents=["PREC-X"], previous="PREV-X", defect="DEF-X")
    assert "/kage/limits" not in p
    order = [p.index(s) for s in ("You write one small widget", "Theme kit.", "RULE-X", "PREC-X", '"title"', "BRIEF-X", "PREV-X", "DEF-X")]
    assert order == sorted(order)


def test_prompt_omits_empty_sections():
    """No rulebook, precedents or previous page means no headings for them."""
    p = F.build_prompt({"title": "T"}, "B")
    assert "Rules learned" not in p and "Example 1" not in p and "previous page" not in p


def test_skeleton_shows_the_real_shape():
    """Field paths become a nested example: top-level lists, nested lists and plain objects."""
    assert F.skeleton([{"path": "[].p", "type": "string"}, {"path": "[].ms.[].m", "type": "number"}]) \
        == [{"p": "<string>", "ms": [{"m": "<number>"}]}]
    assert F.skeleton([{"path": "a.b", "type": "bool"}, {"path": "c", "type": "string"}]) \
        == {"a": {"b": "<bool>"}, "c": "<string>"}


def test_required_elements_names_every_field():
    """Each field gets its exact data-field line; repeated fields say so."""
    text = F.required_elements([{"path": "[].p", "type": "string"}, {"path": "t", "type": "number"}])
    assert 'data-field="[].p"' in text and 'data-field="t"' in text
    assert text.splitlines()[0].endswith("every item.") and "every item" not in text.splitlines()[1]


def test_prompt_carries_shape_and_required_elements():
    """A contract with fields puts its shape and required elements ahead of the brief."""
    p = F.build_prompt({"fields": [{"path": "[].p", "type": "string"}]}, "BRIEF-X")
    assert p.index('"<string>"') < p.index("Required elements:\n") < p.index("BRIEF-X")


@pytest.mark.parametrize("text,want", [
    ("<div></div>", "<div></div>"),
    ("  <div></div>\n", "<div></div>"),
    ("```html\n<div>a</div>\n```", "<div>a</div>"),
    ("Note:\n```\nx\n```\nThe page:\n```html\n<b>long block</b>\n```", "<b>long block</b>"),
])
def test_extract_page(text, want):
    """The page comes out with or without fences; the largest fence wins."""
    assert F.extract_page(text) == want


def test_generate_joins_tokens_and_sends_the_right_payload():
    """Tokens are joined; the call is streaming, thinking off, with the configured context."""
    r = _script([(0, "line", _tok("he")), (0, "line", _tok("llo")), (0, "line", DONE)])
    out = F.generate("P", {"ollama_num_ctx": 123, "ollama_model": "m"}, reader=r, **FAST)
    assert out == {"text": "hello", "counts_try": True, "errors": []}
    pl = r.calls[0]
    assert pl["stream"] is True and pl["think"] is False and pl["model"] == "m"
    assert pl["options"]["num_ctx"] == 123 and pl["messages"] == [{"role": "user", "content": "P"}]


def test_status_goes_reading_writing():
    """The status starts at reading prompt and moves to writing on the first token."""
    seen = []
    F.generate("P", {}, on_status=seen.append,
               reader=_script([(0.02, "line", _tok("a")), (0, "line", DONE)]), **FAST)
    assert seen == ["reading prompt", "writing"]


def test_quiet_then_writing_again():
    """A silence past quiet_s reports quiet, and the next token returns to writing."""
    seen = []
    out = F.generate("P", {}, on_status=seen.append, reader=_script(
        [(0, "line", _tok("a")), (0.14, "line", _tok("b")), (0, "line", DONE)]), **FAST)
    assert seen == ["reading prompt", "writing", "quiet", "writing"] and out["text"] == "ab"


def test_slow_stream_that_keeps_moving_is_not_killed():
    """Total time past kill_s is fine as long as tokens keep arriving."""
    run = [(0.06, "line", _tok("x")) for _ in range(8)] + [(0, "line", DONE)]
    out = F.generate("P", {}, reader=_script(run), **FAST)
    assert out["text"] == "x" * 8 and out["errors"] == []


def test_no_first_token_retries_without_counting():
    """No token by first_s stalls; the retry succeeds and does not count as a try."""
    r = _script([(1.0, "line", _tok("late"))], [(0, "line", _tok("ok")), (0, "line", DONE)])
    out = F.generate("P", {}, reader=r, **FAST)
    assert out["text"] == "ok" and out["counts_try"] is False and "no first token" in out["errors"][0]


def test_mid_stream_silence_retries():
    """Silence past kill_s after the first token stalls and retries."""
    r = _script([(0, "line", _tok("a")), (1.0, "line", DONE)], [(0, "line", _tok("b")), (0, "line", DONE)])
    out = F.generate("P", {}, reader=r, **FAST)
    assert out["text"] == "b" and "silent" in out["errors"][0]


def test_two_failures_raise_stuck():
    """Two errors in a row raise Stuck, naming both."""
    r = _script([(0, "error", OSError("one"))], [(0, "error", OSError("two"))])
    with pytest.raises(F.Stuck, match="one.*two"):
        F.generate("P", {}, reader=r, **FAST)
    assert len(r.calls) == 2


@pytest.mark.parametrize("run,word", [
    ([(0, "line", json.dumps({"error": "model gone"}).encode())], "model gone"),
    ([(0, "line", _tok("a")), (0, "end", None)], "without a done"),
    ([(0, "line", b"not json")], "Expecting value"),
    ([(0, "line", json.dumps({"message": {"content": "a"}, "done": True, "done_reason": "length"}).encode())], "cap"),
], ids=["ollama error frame", "stream ends early", "bad json", "hit the cap"])
def test_bad_streams_are_errors_not_pages(run, word):
    """Each broken stream is an attempt's error, and never returned as a page."""
    good = [(0, "line", _tok("ok")), (0, "line", DONE)]
    out = F.generate("P", {}, reader=_script(run, good), **FAST)
    assert out["text"] == "ok" and word in out["errors"][0]


def test_stall_really_drops_the_connection():
    """On a stall the real reader's socket is shut down, which is what stops Ollama generating."""
    srv = socket.create_server(("127.0.0.1", 0))
    port = srv.getsockname()[1]
    dropped = []

    def serve():
        for _ in range(2):
            conn, _addr = srv.accept()
            conn.recv(65536)
            conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nConnection: close\r\n\r\n" + _tok("a"))
            conn.settimeout(3)
            try:
                while conn.recv(65536):
                    pass
                dropped.append(True)
            except TimeoutError:
                dropped.append(False)
            conn.close()
    t = threading.Thread(target=serve, daemon=True)
    t.start()
    with pytest.raises(F.Stuck):
        F.generate("P", {"ollama_url": f"http://127.0.0.1:{port}"}, **FAST)
    t.join(4)
    srv.close()
    assert dropped == [True, True]
