import re
from pathlib import Path

COCKPIT_PATH = Path(__file__).resolve().parent.parent / "src" / "kage" / "static" / "cockpit.html"
SERVE_PATH = Path(__file__).resolve().parent.parent / "src" / "kage" / "serve.py"


def _extract_agent_send() -> str:
    content = COCKPIT_PATH.read_text()
    match = re.search(r"async function agentSend\(\) \{.*?\n    \}", content, re.DOTALL)
    assert match is not None, "Could not find agentSend() function in cockpit.html"
    return match.group(0)


def test_agent_send_creates_and_wires_abort_controller():
    src = _extract_agent_send()
    assert "new AbortController()" in src
    assert "signal: controller.signal," in src
    assert "setTimeout(function () { controller.abort(); }, 310000);" in src
    assert "clearTimeout(timeoutId);" in src


def test_agent_send_signal_is_wired_into_the_real_v1_agent_fetch_call():
    src = _extract_agent_send()
    fetch_start = src.find("fetch('/v1/agent',")
    assert fetch_start != -1, "Could not find the /v1/agent fetch call inside agentSend()"
    fetch_end = src.find("});", fetch_start)
    assert fetch_end != -1
    fetch_block = src[fetch_start:fetch_end]
    assert "signal: controller.signal," in fetch_block, (
        "the AbortController's signal is not wired into the actual /v1/agent "
        "fetch call -- it exists somewhere in the function but is not reachable "
        "from the real request"
    )
    assert fetch_block.find("method:") < fetch_block.find("signal:") < fetch_block.find("headers:") < fetch_block.find("body:")


def test_agent_send_clears_timeout_before_disabling_send_button():
    src = _extract_agent_send()
    finally_start = src.find("} finally {")
    assert finally_start != -1, "Could not find the finally block in agentSend()"
    finally_block = src[finally_start:]
    clear_pos = finally_block.find("clearTimeout(timeoutId);")
    disable_pos = finally_block.find("sendBtn.disabled = false;")
    assert clear_pos != -1 and disable_pos != -1
    assert clear_pos < disable_pos, (
        "clearTimeout(timeoutId) must run before sendBtn.disabled = false in "
        "the finally block, so the timer is never left pending"
    )


def test_agent_send_abort_error_renders_honest_timeout_message():
    src = _extract_agent_send()
    assert "e.name === 'AbortError'" in src
    assert "agent request exceeded the configured timeout" in src
    assert "agent error: " in src, (
        "the generic error fallback branch must still exist for non-abort errors"
    )


def test_client_abort_timeout_exceeds_server_agent_request_timeout_default():
    client_src = _extract_agent_send()
    client_match = re.search(r"setTimeout\(function \(\) \{ controller\.abort\(\); \}, (\d+)\);", client_src)
    assert client_match is not None
    client_timeout_ms = int(client_match.group(1))

    serve_src = SERVE_PATH.read_text()
    server_match = re.search(r'agent_request_timeout",\s*(\d+)\)', serve_src)
    assert server_match is not None, "Could not find agent_request_timeout default in serve.py"
    server_timeout_s = int(server_match.group(1))

    assert client_timeout_ms > server_timeout_s * 1000, (
        f"client-side abort ({client_timeout_ms}ms) must exceed the server-side "
        f"deadline ({server_timeout_s}s) so the server's specific 504 wins the "
        "race instead of a generic client-side abort"
    )
