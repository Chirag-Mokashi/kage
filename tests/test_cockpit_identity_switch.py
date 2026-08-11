"""Cycle 57: proves B4 (Cycle 52's identity-wall crossing bug) is real, and
now guards against its regression.

`history` is IIFE-scoped in cockpit.html and reassigned (not mutated) by
`__resetChatContext` when identity switches. An in-flight `send()` closure
resolves `history` at push time, so switching identity mid-request lets
identity A's Q&A leak into identity B's history and get resent under B's
identity on B's next turn. This bug existed on the buffered path and Cycle
52 (streaming) made it worse -- both fixed by the same AbortController +
`thread.contains(thinking)` guard, landed in the same change that removed
this test's `xfail` marker. If this test ever fails again, the regression
is real; it originally proved the bug live (confirmed genuinely failing via
--runxfail before the fix existed, not a setup artifact).

The mock response is SSE-framed (see `_sse_response` below) to match
serve.py's real streaming wire format -- Cycle 52 makes `send()` always
request `stream: true`, so a raw buffered JSON body (this test's original
mock, matching the pre-Cycle-52 client) no longer represents what the
server actually sends.

Playwright is managed manually (`with sync_playwright()`), not via the
pytest-playwright plugin's `page`/`browser` fixtures. Confirmed live: those
fixtures are session-scoped and leave asyncio's running-loop state set on
the main thread for the rest of the pytest session, breaking every other
test in this suite that calls `asyncio.run()` directly (test_stream.py and
others) -- a real, reproduced, order-dependent suite failure, not a
hypothetical. A manually-opened-and-closed `with sync_playwright()` block,
scoped to this single test, tears down cleanly with no leakage. Only bare
`playwright` is a dependency here, not `pytest-playwright`.
"""
import json
import threading
import time
from http.server import ThreadingHTTPServer

import pytest

pytest.importorskip("playwright")

from playwright.sync_api import sync_playwright  # noqa: E402

from kage import observe, serve  # noqa: E402

TURN1_ANSWER = "IDENTITY-A-SECRET-ANSWER"
TURN2_ANSWER = "identity B answer"


def _sse_response(content: str) -> bytes:
    """SSE-framed to match serve.py's real streaming wire format (Cycle 52) --
    a raw buffered JSON body no longer matches what send() parses now that it
    always requests stream: true."""
    chunk = json.dumps({
        "id": "chatcmpl-test", "object": "chat.completion.chunk",
        "choices": [{"index": 0, "delta": {"content": content}}],
    })
    stop = json.dumps({
        "id": "chatcmpl-test", "object": "chat.completion.chunk",
        "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
        "kage_provenance": {"destination": "local:test"},
    })
    return f"data: {chunk}\n\ndata: {stop}\n\ndata: [DONE]\n\n".encode()


@pytest.fixture
def cockpit_server(webapi_home, monkeypatch):
    """Real ThreadingHTTPServer serving the cockpit, with webapi_home's temp
    home composed and observe.Path.home patched on top of it.

    webapi_home alone does not isolate this test: observe.read_observe_log
    (called by GET /kage/monitor/activity and /kage/monitor/observations,
    both of which the cockpit fires unconditionally on page load) hardcodes
    Path.home() directly rather than reading a webapi.* module constant.
    Reuses the exact pattern already tested in
    tests/test_observe.py::test_read_observe_log_multi_day.

    ThreadingHTTPServer (not live_server's single-threaded HTTPServer,
    tests/test_serve.py) because the cockpit fires ~15-20 concurrent
    /kage/* fetches on page load; a single-threaded server risks
    serialization stalls that would misread as product flake.
    """
    monkeypatch.setattr(observe.Path, "home", staticmethod(lambda: webapi_home["home"]))

    serve._Handler.cfg = {}
    serve._Handler.token = "testtoken123"
    serve._Handler.destination = "ollama"
    serve._Handler.start_time = time.monotonic()
    server = ThreadingHTTPServer(("127.0.0.1", 0), serve._Handler)
    port = server.server_address[1]
    serve._Handler.allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        thread.join(timeout=2)


def test_identity_switch_mid_generation_does_not_leak_history(cockpit_server):
    base_url = cockpit_server
    pending = {}
    call_count = {"n": 0}

    def handle_chat(route):
        call_count["n"] += 1
        if call_count["n"] == 1:
            # Turn 1: capture the route, do NOT fulfill yet -- leave the
            # request open while the main thread switches identity. This
            # is the store-and-fulfill-later pattern (not threading.Event
            # -- that was tried, empirically proven to deadlock, and
            # discarded; see Cycle 57 pitch v4 D2).
            pending["route"] = route
        else:
            # Turn 2: fulfill immediately with a canned response.
            route.fulfill(
                status=200,
                headers={"Content-Type": "text/event-stream"},
                body=_sse_response(TURN2_ANSWER),
            )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        try:
            page.route("**/v1/chat/completions", handle_chat)
            page.goto(base_url)

            with page.expect_request("**/v1/chat/completions"):
                page.fill(".composer textarea", "IDENTITY-A-SECRET-QUESTION")
                page.click(".composer .send")

            # Turn 1 is now in flight, held open inside handle_chat. Switch
            # identity while it's outstanding -- this is the exact race B4
            # exploits.
            page.click("#context")
            page.click('#idmenu .mopt[data-id="school"]')

            # Release turn 1 only now -- AFTER the identity switch has happened.
            pending["route"].fulfill(
                status=200,
                headers={"Content-Type": "text/event-stream"},
                body=_sse_response(TURN1_ANSWER),
            )

            with page.expect_request("**/v1/chat/completions") as req2_info:
                page.fill(".composer textarea", "identity B question")
                page.click(".composer .send")

            turn2_request = req2_info.value
            assert turn2_request.post_data is not None, "turn 2 reached the server with no body -- setup is broken, not the assertion"
            turn2_messages = json.loads(turn2_request.post_data)["messages"]
            turn2_text = json.dumps(turn2_messages)
        finally:
            browser.close()

    # Positive control (D5): prove the switch actually happened, so a "pass"
    # here can't mean "nothing switched." Playwright lower-cases header names.
    assert turn2_request.headers["x-kage-identity"] == "school"

    # Primary assertion: identity A's question/answer must not appear in
    # identity B's outgoing history.
    assert "IDENTITY-A-SECRET-QUESTION" not in turn2_text
    assert TURN1_ANSWER not in turn2_text
