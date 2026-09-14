import inspect
import io
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import MagicMock

import pytest

from kage import engine, serve


def _make_urlopen(responses):
    """responses: list of dicts, each is the full Ollama /api/chat JSON response for one call.
    Returns a fake urlopen that pops from the list each call."""
    calls = list(responses)

    def fake_urlopen(req, timeout=None):
        data = calls.pop(0)

        class _Resp:
            def read(self):
                return json.dumps(data).encode()
            def __enter__(self):
                return self
            def __exit__(self, *a):
                pass

        return _Resp()

    return fake_urlopen


@pytest.fixture
def live_server(monkeypatch):
    """Spin up _Handler on a free port. Patches engine.answer_once so no real model call happens."""
    serve._Handler.cfg = {}
    serve._Handler.token = "testtoken123"
    serve._Handler.destination = "ollama"
    serve._Handler.start_time = time.monotonic()

    async def fake_answer_once(question, history, identity, project, cfg, destination):
        return {"answer": "FAKE", "sources": [], "provider": "local:test",
                "withheld_count": 0, "destination": destination,
                "arm_names": [], "egressing_arms": [], "warm_facts_count": 0, "masked_count": 0, "egress_diff": []}

    monkeypatch.setattr(serve.engine, "answer_once", fake_answer_once)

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


def test_run_bash_happy():
    result = engine._run_bash("echo hello")
    assert result == "hello"


def test_run_bash_empty():
    result = engine._run_bash("true")
    assert result == "(no output)"


def test_run_bash_timeout():
    result = engine._run_bash("sleep 100", timeout=1)
    assert "timed out after 1s" in result


def test_run_bash_stderr():
    result = engine._run_bash("echo err >&2")
    assert result == "err"


def test_destructive_blocks_rm_rf():
    assert engine._DESTRUCTIVE.search("rm -rf /tmp/foo") is not None


def test_destructive_blocks_git_reset():
    assert engine._DESTRUCTIVE.search("git reset --hard HEAD") is not None


def test_destructive_blocks_dd():
    assert engine._DESTRUCTIVE.search("dd if=/dev/zero of=/dev/sda") is not None
    assert engine._DESTRUCTIVE.search("dd of=/dev/null bs=4M") is not None


def test_destructive_allows_safe():
    assert engine._DESTRUCTIVE.search("ls -la /tmp") is None
    assert engine._DESTRUCTIVE.search("cat pyproject.toml") is None
    assert engine._DESTRUCTIVE.search("grep -r 'def run' src/") is None


def test_run_agent_no_tool_calls(monkeypatch):
    responses = [{"message": {"content": "hello", "tool_calls": None}}]
    monkeypatch.setattr(engine._urllib_req, "urlopen", _make_urlopen(responses))
    result = engine.run_agent("say hello", {})
    assert result["answer"] == "hello"
    assert result["steps"] == []
    assert result["step_count"] == 0


def test_run_agent_one_tool_call(monkeypatch):
    responses = [
        {"message": {"content": "", "tool_calls": [{"id": "c1", "function": {"name": "bash", "arguments": {"command": "echo hi"}}}]}},
        {"message": {"content": "The output is: hi", "tool_calls": None}},
    ]
    monkeypatch.setattr(engine._urllib_req, "urlopen", _make_urlopen(responses))
    result = engine.run_agent("run something", {})
    assert result["steps"] == [{"cmd": "echo hi", "output": "hi"}]
    assert result["answer"] == "The output is: hi"
    assert result["step_count"] == 1


def test_run_agent_destructive_blocked(monkeypatch):
    responses = [
        {"message": {"content": "", "tool_calls": [{"id": "c2", "function": {"name": "bash", "arguments": {"command": "rm -rf /tmp"}}}]}},
        {"message": {"content": "done", "tool_calls": None}},
    ]
    monkeypatch.setattr(engine._urllib_req, "urlopen", _make_urlopen(responses))
    result = engine.run_agent("delete stuff", {})
    assert result["steps"][0]["output"].startswith("[BLOCKED")


def test_run_agent_max_steps(monkeypatch):
    responses = [{"message": {"content": "", "tool_calls": [{"id": "cx", "function": {"name": "bash", "arguments": {"command": "echo loop"}}}]}}] * 10
    monkeypatch.setattr(engine._urllib_req, "urlopen", _make_urlopen(responses))
    result = engine.run_agent("loop forever", {}, max_steps=3)
    assert result["answer"] == "(max steps reached without final answer)"
    assert len(result["steps"]) == 3


def test_run_agent_respects_configured_bash_timeout(monkeypatch):
    responses = [
        {"message": {"content": "", "tool_calls": [{"id": "c3", "function": {"name": "bash", "arguments": {"command": "sleep 5"}}}]}},
        {"message": {"content": "done", "tool_calls": None}},
    ]
    monkeypatch.setattr(engine._urllib_req, "urlopen", _make_urlopen(responses))
    result = engine.run_agent("run slow thing", {"agent_bash_timeout": 1})
    assert "timed out after 1s" in result["steps"][0]["output"]


def test_run_agent_default_bash_timeout_is_120(monkeypatch):
    captured = {}

    def fake_run_bash(cmd, timeout=15):
        captured["timeout"] = timeout
        return "hi"

    monkeypatch.setattr(engine, "_run_bash", fake_run_bash)
    responses = [
        {"message": {"content": "", "tool_calls": [{"id": "c4", "function": {"name": "bash", "arguments": {"command": "echo hi"}}}]}},
        {"message": {"content": "done", "tool_calls": None}},
    ]
    monkeypatch.setattr(engine._urllib_req, "urlopen", _make_urlopen(responses))
    engine.run_agent("run something", {})
    assert captured["timeout"] == 120


def test_agent_endpoint_success(live_server, monkeypatch):
    base_url = live_server
    monkeypatch.setattr(engine, "run_agent", MagicMock(return_value={"steps": [], "answer": "ok", "step_count": 0}))
    req = urllib.request.Request(
        base_url + "/v1/agent",
        data=json.dumps({"task": "do something"}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer testtoken123"},
        method="POST",
    )
    body = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert body["answer"] == "ok"


def test_agent_endpoint_missing_task(live_server):
    base_url = live_server
    req = urllib.request.Request(
        base_url + "/v1/agent",
        data=json.dumps({}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer testtoken123"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 400
    body = json.loads(exc_info.value.read())
    assert body["error"] == "task required"


def test_agent_endpoint_unauthenticated(live_server):
    base_url = live_server
    req = urllib.request.Request(
        base_url + "/v1/agent",
        data=json.dumps({"task": "do something"}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer wrongtoken"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 401


def test_agent_endpoint_ollama_unreachable(live_server, monkeypatch):
    base_url = live_server
    monkeypatch.setattr(engine, "run_agent", MagicMock(side_effect=urllib.error.URLError("connection refused")))
    req = urllib.request.Request(
        base_url + "/v1/agent",
        data=json.dumps({"task": "do something"}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer testtoken123"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 502


def test_agent_system_mentions_python_and_uv():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='h', serve_port=1234
    )
    assert 'uv run pytest' in result
    assert 'Python' in result


def test_agent_system_hedges_subcommands_not_note():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='h', serve_port=1234
    )
    assert 'remember' in result
    assert 'recall' in result
    assert 'doctor' in result
    assert 'kage --help' in result
    assert "there is no 'note' subcommand" in result


def test_agent_system_states_doctor_http_boundary():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='h', serve_port=1234
    )
    assert "does NOT check whether `kage serve`'s HTTP server is responding" in result


def test_agent_system_formats_real_serve_port():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='h', serve_port=9999
    )
    assert '9999' in result
    assert '11435' not in result


def test_agent_system_formats_real_kage_home_not_tilde():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='/Users/mokashi/.kage', serve_port=1234
    )
    assert '~' not in result


def test_agent_system_states_tests_live_under_tests_dir():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='h', serve_port=1234
    )
    assert 'tests/' in result
    assert "find tests -iname" in result


def test_agent_system_ambiguity_instructs_stop_and_ask():
    result = engine._AGENT_SYSTEM.format(
        cwd='c', kage_src='s', kage_home='h', serve_port=1234
    )
    assert "do not pick one for the user. Instead, STOP, list every candidate file" in result


def test_agent_system_curl_example_is_valid_bash():
    class TestRequestHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            auth = self.headers.get('Authorization', '')
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'received_auth': auth}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(('localhost', 0), TestRequestHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    try:
        temp_dir = tempfile.mkdtemp()
        config_path = os.path.join(temp_dir, 'config.json')
        with open(config_path, 'w') as f:
            json.dump({"serve_token": "TESTTOKEN123"}, f)

        result = engine._AGENT_SYSTEM.format(
            cwd='c', kage_src='s', kage_home=temp_dir, serve_port=server.server_address[1]
        )

        lines = result.split('\n')
        curl_line = next(line for line in lines if 'curl -s -H' in line)
        curl_line = curl_line.strip()

        process = subprocess.run(
            ['bash', '-c', curl_line],
            capture_output=True,
            text=True
        )

        assert process.returncode == 0
        assert 'TESTTOKEN123' in process.stdout
        assert process.stderr.strip() == ''
    finally:
        server.shutdown()
        thread.join()
        shutil.rmtree(temp_dir)

def test_run_agent_raises_on_ollama_deadline_exceeded(monkeypatch):
    def slow_and_raises(req, timeout=None):
        time.sleep(0.3)
        raise TimeoutError("should never get here")
    monkeypatch.setattr(engine._urllib_req, "urlopen", slow_and_raises)
    start_time = time.time()
    with pytest.raises(engine.OllamaDeadlineExceeded):
        engine.run_agent("hi", {"agent_ollama_deadline": 0.1}, max_steps=1)
    assert time.time() - start_time < 0.3


def test_run_agent_ollama_deadline_default_is_150():
    source = inspect.getsource(engine.run_agent)
    assert 'cfg.get("agent_ollama_deadline", 150)' in source


def test_run_agent_succeeds_within_configured_deadline(monkeypatch):
    class FakeResponse:
        def __init__(self, content):
            self.content = content
        def read(self):
            return self.content
        def __enter__(self):
            return self
        def __exit__(self, exc_type, exc_val, exc_tb):
            return None
    def slow_and_returns(req, timeout=None):
        time.sleep(0.05)
        return FakeResponse(json.dumps({"message": {"content": "ok", "tool_calls": None}}).encode())
    monkeypatch.setattr(engine._urllib_req, "urlopen", slow_and_returns)
    result = engine.run_agent("hi", {"agent_ollama_deadline": 5}, max_steps=1)
    assert result["answer"] == "ok"


def test_agent_endpoint_timeout_returns_504_within_deadline(live_server, monkeypatch):
    base_url = live_server
    def _slow_run_agent(task, cfg):
        time.sleep(2)
        return {"steps": [], "answer": "late", "step_count": 0}
    monkeypatch.setattr(engine, "run_agent", _slow_run_agent)
    serve._Handler.cfg = {"agent_request_timeout": 0.3}
    try:
        req = urllib.request.Request(
            base_url + "/v1/agent",
            data=json.dumps({"task": "do something"}).encode(),
            headers={"Content-Type": "application/json", "Authorization": "Bearer testtoken123"},
            method="POST",
        )
        start_time = time.monotonic()
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(req, timeout=5)
        assert exc_info.value.code == 504
        elapsed = time.monotonic() - start_time
        assert elapsed < 1.0

        # The 504 alone proves the deadline fires -- it does not prove the
        # executor's worker thread was actually released, since the HTTP
        # response is fully written to this client before a with-wrapped
        # executor's __exit__ would block on shutdown(wait=True). A second,
        # unrelated request right after the first is what surfaces that: the
        # live_server fixture's HTTPServer runs a single-threaded accept
        # loop, so if the prior handler thread is still stuck in a blocking
        # shutdown, this next request queues behind it and pays the
        # remaining ~1.7s of the stub's sleep. This is the actual case that
        # distinguishes the correct bare-executor + shutdown(wait=False)
        # form from the with-wrapped form -- confirmed by mutation-testing
        # against the with-wrapped form live before trusting this test.
        probe_req = urllib.request.Request(
            base_url + "/v1/models",
            headers={"Authorization": "Bearer testtoken123"},
            method="GET",
        )
        probe_start = time.monotonic()
        urllib.request.urlopen(probe_req, timeout=5)
        probe_elapsed = time.monotonic() - probe_start
        assert probe_elapsed < 1.0
    finally:
        serve._Handler.cfg = {}


def test_agent_endpoint_ollama_deadline_exceeded_returns_504(live_server, monkeypatch):
    base_url = live_server
    monkeypatch.setattr(engine, "run_agent", MagicMock(side_effect=engine.OllamaDeadlineExceeded("boom")))
    req = urllib.request.Request(
        base_url + "/v1/agent",
        data=json.dumps({"task": "do something"}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer testtoken123"},
        method="POST",
    )
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        urllib.request.urlopen(req, timeout=5)
    assert exc_info.value.code == 504
    body = json.loads(exc_info.value.read())
    assert body["error"] == "agent: boom"


def test_handle_agent_default_agent_request_timeout_is_300():
    source = inspect.getsource(serve._Handler._handle_agent)
    assert 'cfg.get("agent_request_timeout", 300)' in source

