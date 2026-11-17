"""kage serve — local OpenAI-compatible chat endpoint (the face's spine).

Threaded (Cycle 36), localhost-only, Host-checked, token-gated. Serves the cockpit UI at / and /kage/* read endpoints alongside the existing /v1/* chat API.
"""
from __future__ import annotations

import asyncio
import datetime as _dt
import json
import secrets
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as _FutTimeout
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar

from kage import cli as _cli
from kage import engine, webapi

_STATIC_DIR = Path(__file__).parent / "static"


class _Handler(BaseHTTPRequestHandler):
    cfg: ClassVar[dict] = {}
    token: str = ""
    destination: str = "ollama"
    allowed_hosts: ClassVar[set[str]] = set()
    start_time: float = 0.0

    def _log_serve_failure(self, endpoint: str, exc: Exception, identity: str | None = None) -> None:
        """Cycle 64 -- durable record for a failure that would otherwise vanish
        with zero trace (see docs/cycle-64-serve-error-diagnostics.md). Never
        raises: a broken audit write must not suppress the caller's own error
        response -- the outer bare except is load-bearing, not decorative."""
        try:
            record = {
                "ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                "type": "serve_request_failed",
                "endpoint": endpoint,
                "exc_type": type(exc).__name__,
                "exc_str": str(exc),
                "traceback": traceback.format_exc(),
            }
            if identity is not None:
                record["identity"] = identity
            _cli._write_audit(record)
            print(traceback.format_exc(), file=sys.stderr)
        except Exception:
            pass

    def _send_json(self, code: int, obj: dict | list) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self) -> bool:
        return secrets.compare_digest(self.headers.get("Authorization", ""), f"Bearer {self.token}")

    def _host_ok(self) -> bool:
        return self.headers.get("Host", "") in self.allowed_hosts

    def _fetch_ok(self, is_index: bool) -> bool:
        """Check if the request is from a browser and meets fetch policy rules."""
        if is_index:
            dest = self.headers.get("Sec-Fetch-Dest")
            if dest not in {"document", "iframe"} and dest is not None:
                return False
            mode = self.headers.get("Sec-Fetch-Mode")
            return mode is None or mode == "navigate"
        allowed_origins = {"http://" + h for h in self.allowed_hosts}
        origin = self.headers.get("Origin")
        if origin not in allowed_origins and origin is not None:
            return False
        site = self.headers.get("Sec-Fetch-Site")
        return site is None or site in {"same-origin", "none"}

    def _serve_index(self) -> None:
        layout = self.cfg.get("cockpit_layout", "rails")
        if layout == "orbit":
            filename = "orbit.html"
        else:
            filename = "cockpit.html"
        try:
            with open(_STATIC_DIR / filename, "r", encoding="utf-8") as f:
                text = f.read()
        except OSError:
            self._send_json(404, {"error": f"{filename} not found"})
            return
        text = text.replace("__KAGE_TOKEN__", self.token)
        bytes_content = text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(bytes_content)))
        self.send_header("Content-Security-Policy", "default-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors vscode-webview: vscode-file:")
        self.send_header("Connection-Allowlist", "(response-origin)")
        self.end_headers()
        self.wfile.write(bytes_content)

    def _serve_runbook(self) -> None:
        # /kage/runbook is intentionally unauthenticated; it's a static, non-sensitive operational doc
        try:
            content = (Path(__file__).parent.parent.parent / "docs" / "kage-repair-runbook.md").read_text()
        except OSError:
            self._send_json(404, {"error": "runbook not found"})
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        encoded_content = content.encode("utf-8")
        self.send_header("Content-Length", str(len(encoded_content)))
        self.end_headers()
        self.wfile.write(encoded_content)

    def _query(self) -> dict:
        from urllib.parse import parse_qs, urlsplit
        qs = parse_qs(urlsplit(self.path).query)
        return {k: v[0] for k, v in qs.items()}

    def do_GET(self) -> None:
        from urllib.parse import urlsplit
        if not self._host_ok():
            self._send_json(403, {"error": "forbidden host"})
            return
        path = urlsplit(self.path).path.rstrip("/")
        if not self._fetch_ok(path == ""):
            self._send_json(403, {"error": "forbidden request"})
            return
        if path == "":
            self._serve_index()
            return
        if path == "/kage/runbook":
            self._serve_runbook()
            return
        if not self._authed():
            self._send_json(401, {"error": "unauthorized"})
            return
        if path == "/v1/models":
            self._send_json(200, {"object": "list", "data": [{"id": "kage", "object": "model", "created": int(time.time()), "owned_by": "kage"}]})
            return
        elif path == "/kage/status":
            result = webapi.get_status(self.cfg)
            result["uptime_seconds"] = int(time.monotonic() - self.start_time)
            self._send_json(200, result)
            return
        elif path == "/kage/warm":
            q = self._query()
            identity = q.get("identity", "personal")
            self._send_json(200, webapi.get_warm(identity))
            return
        elif path == "/kage/today":
            q = self._query()
            identity = q.get("identity", "personal")
            self._send_json(200, asyncio.run(webapi.get_today(identity)))
            return
        elif path == "/kage/limits":
            self._send_json(200, webapi.get_limits())
            return
        elif path == "/kage/franky":
            q = self._query()
            limit = int(q["limit"]) if q.get("limit", "").isdigit() else 20
            self._send_json(200, webapi.get_franky(limit_jobs=limit))
            return
        elif path == "/kage/providers":
            self._send_json(200, {"providers": webapi.get_providers(self.cfg)})
            return
        elif path == "/kage/openrouter-usage":
            self._send_json(200, webapi.get_openrouter_usage(self.cfg))
            return
        elif path == "/kage/claude-usage":
            self._send_json(200, webapi.get_claude_usage_summary())
            return
        elif path == "/kage/moving-line":
            self._send_json(200, webapi.get_moving_line())
            return
        elif path == "/kage/wall-integrity":
            self._send_json(200, webapi.get_wall_integrity())
            return
        elif path == "/kage/cloud-sparkline":
            self._send_json(200, webapi.get_cloud_sparkline())
            return
        elif path == "/kage/doctor":
            self._send_json(200, webapi.get_doctor())
            return
        elif path == "/kage/audit":
            q = self._query()
            fail_only = q.get("fail", "").lower() in ("1", "true")
            limit = int(q["limit"]) if q.get("limit", "").isdigit() else 200
            self._send_json(200, webapi.get_audit(day=q.get("day"), kind=q.get("kind"), fail_only=fail_only, limit=limit))
            return
        elif path == "/kage/sessions":
            q = self._query()
            identity = q.get("identity", "personal")
            limit = int(q["limit"]) if q.get("limit", "").isdigit() else 50
            self._send_json(200, webapi.get_sessions(identity=identity, limit=limit))
            return
        elif path == "/kage/queue":
            self._send_json(200, webapi.get_queue())
            return
        elif path == "/kage/learn":
            self._send_json(200, webapi.get_learn())
            return
        elif path == "/kage/claude-quota":
            self._send_json(200, webapi.get_claude_quota())
            return
        elif path == "/kage/claude-quota/uni" or path == "/kage/claude-quota/pro":
            seat = path.rsplit("/", 1)[-1]
            result = webapi.get_claude_seat_quota(seat)
            if result.get("error"):
                self._send_json(502, result)
            else:
                self._send_json(200, result)
            return
        elif path == "/kage/gemini-quota":
            self._send_json(200, webapi.get_gemini_quota())
            return
        elif path == "/kage/monitor/digest":
            q = self._query()
            days_back_str = q.get("days_back", "0")
            days_back = int(days_back_str) if days_back_str.isdigit() else 0
            identity = q.get("identity", "personal")
            self._send_json(200, webapi.get_monitor_digest(days_back=days_back, identity=identity))
            return
        elif path == "/kage/monitor/activity":
            q = self._query()
            try:
                hours = float(q.get("hours", "24"))
            except ValueError:
                hours = 24.0
            identity = q.get("identity", "personal")
            self._send_json(200, webapi.get_monitor_activity(hours=hours, identity=identity))
            return
        elif path == "/kage/monitor/observations":
            q = self._query()
            try:
                hours = float(q.get("hours", "1"))
            except ValueError:
                hours = 1.0
            limit_str = q.get("limit", "50")
            limit = int(limit_str) if limit_str.isdigit() else 50
            identity = q.get("identity", "personal")
            self._send_json(200, webapi.get_monitor_observations(hours=hours, limit=limit, identity=identity))
            return
        elif path == "/kage/scout/digest":
            q = self._query()
            days_back_str = q.get("days_back", "0")
            if days_back_str.isdigit():
                days_back = min(int(days_back_str), 90)
            else:
                days_back = 0
            self._send_json(200, webapi.get_scout_digest(days_back=days_back))
            return
        else:
            self._send_json(404, {"error": "not found"})
            return

    def do_POST(self) -> None:
        if not self._host_ok():
            self._send_json(403, {"error": "forbidden host"})
            return
        if not self._fetch_ok(False):
            self._send_json(403, {"error": "forbidden request"})
            return
        if not self._authed():
            self._send_json(401, {"error": "unauthorized"})
            return
        path = self.path.rstrip("/")
        if path != "/v1/chat/completions":
            self._handle_kage_write(path)
            return
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid json"})
            return
        messages = body.get("messages", [])
        model = body.get("model", "kage")
        if not messages:
            self._send_json(400, {"error": "no messages"})
            return
        question = messages[-1].get("content", "")
        destination = _cli._resolve_chat_destination(model, question, self.cfg, self.destination)
        history = [{"role": m["role"], "content": m["content"]} for m in messages[:-1] if m.get("role") in ("user", "assistant") and m.get("content")]
        chat_id = self.headers.get("X-OpenWebUI-Chat-Id", "")
        identity = self.headers.get("X-Kage-Identity", "personal")
        screen_view = self.headers.get("X-Kage-Screen-View", "")
        client_device = self.headers.get("X-Kage-Client", "") or "unknown"
        screen_context = self._capture_screen_context(identity, screen_view)
        stream_options = body.get("stream_options")
        include_provenance = bool(stream_options.get("include_provenance")) if isinstance(stream_options, dict) else False
        if body.get("stream"):
            self._stream_response(question, history, chat_id, identity, destination, include_provenance, screen_context, client_device)
            return
        t0 = time.monotonic()
        try:
            result = asyncio.run(engine.answer_once(question, history, identity, None, self.cfg, destination, screen_context, client_device))
        except Exception as exc:
            self._log_serve_failure("/v1/chat/completions", exc, identity)
            self._send_json(502, {"error": f"kage: request failed -- {exc}"})
            return
        latency_ms = int((time.monotonic() - t0) * 1000)
        content = f"{result['answer']}\n\n[{result['provider']} · {latency_ms}ms]"
        self._send_json(200, {
            "id": "chatcmpl-kage",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
            "kage_provenance": {"destination": result["destination"], "arm_names": result["arm_names"], "egressing_arms": result["egressing_arms"], "warm_facts_count": result["warm_facts_count"], "masked_count": result["masked_count"], "egress_diff": result["egress_diff"], "screen_context_used": result["screen_context_used"], "name_detection": result["name_detection"], "client_device": result["client_device"]},
        })
        self._record(chat_id, question, result["answer"], result["sources"], identity, result["destination"])

    def _capture_screen_context(self, identity: str, screen_view: str) -> str:
        """Cycle 61 Slice 4 -- joins the AX/OCR leg (screen.py) and the cockpit
        self-report leg (webapi.get_screen_view) into one block for engine._prepare.
        Default off; both legs are best-effort so a capture failure never breaks
        the chat turn itself."""
        if not self.cfg.get("screen_context_enabled", False):
            return ""
        from kage import screen as _screen
        from kage import webapi as _webapi
        try:
            snapshot = _screen.capture()
            ax_block = _screen.to_prompt_block(snapshot, identity)
        except Exception:
            ax_block = "[screen content unavailable]"
        self_report = _webapi.get_screen_view(screen_view, identity) if screen_view else ""
        parts = [p for p in (ax_block, self_report) if p]
        return "\n\n".join(parts)

    def _read_json_body(self) -> dict | None:
        length = int(self.headers.get("Content-Length", 0))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid json"})
            return None
        return body

    def _handle_kage_write(self, path: str) -> None:
        if path == "/v1/agent":
            self._handle_agent()
            return
        if path == "/kage/queue/approve":
            body = self._read_json_body()
            if body is None:
                return
            approval_id = body.get("approval_id", "")
            if not approval_id:
                self._send_json(400, {"error": "approval_id required"})
                return
            self._send_json(200, webapi.post_queue_approve(approval_id))
            return
        if path == "/kage/queue/reject":
            body = self._read_json_body()
            if body is None:
                return
            approval_id = body.get("approval_id", "")
            if not approval_id:
                self._send_json(400, {"error": "approval_id required"})
                return
            reason = body.get("reason", "")
            self._send_json(200, webapi.post_queue_reject(approval_id, reason))
            return
        if path == "/kage/calendar/approve":
            body = self._read_json_body()
            if body is None:
                return
            proposal_id = body.get("proposal_id", "")
            if not proposal_id:
                self._send_json(400, {"error": "proposal_id required"})
                return
            self._send_json(200, webapi.post_calendar_approve(proposal_id))
            return
        if path == "/kage/calendar/reject":
            body = self._read_json_body()
            if body is None:
                return
            proposal_id = body.get("proposal_id", "")
            if not proposal_id:
                self._send_json(400, {"error": "proposal_id required"})
                return
            self._send_json(200, webapi.post_calendar_reject(proposal_id))
            return
        if path == "/kage/monitor/pause":
            self._send_json(200, webapi.post_monitor_pause())
            return
        if path == "/kage/monitor/resume":
            self._send_json(200, webapi.post_monitor_resume())
            return
        if path == "/kage/learn/accept":
            body = self._read_json_body()
            if body is None:
                return
            task_class = body.get("task_class")
            self._send_json(200, webapi.post_learn_accept(task_class))
            return
        if path == "/kage/learn/rollback":
            body = self._read_json_body()
            if body is None:
                return
            task_class = body.get("task_class", "")
            if not task_class:
                self._send_json(400, {"error": "task_class required"})
                return
            self._send_json(200, webapi.post_learn_rollback(task_class))
            return
        if path == "/kage/reindex":
            body = self._read_json_body()
            if body is None:
                return
            force = bool(body.get("force", False))
            self._send_json(200, webapi.post_reindex(force=force))
            return
        if path == "/kage/privacy/vault":
            body = self._read_json_body()
            if body is None:
                return
            entry_id = body.get("id", "")
            if not entry_id:
                self._send_json(400, {"error": "id required"})
                return
            self._send_json(200, webapi.post_privacy_vault(entry_id))
            return
        if path == "/kage/privacy/skip":
            body = self._read_json_body()
            if body is None:
                return
            entry_id = body.get("id", "")
            if not entry_id:
                self._send_json(400, {"error": "id required"})
                return
            self._send_json(200, webapi.post_privacy_skip(entry_id))
            return
        self._send_json(404, {"error": "not found"})

    def _handle_agent(self) -> None:
        body = self._read_json_body()
        if body is None:
            return
        task = (body.get("task") or "").strip()
        if not task:
            self._send_json(400, {"error": "task required"})
            return
        timeout = self.cfg.get("agent_request_timeout", 300)
        _executor = ThreadPoolExecutor(max_workers=1)
        try:
            result = _executor.submit(engine.run_agent, task, self.cfg).result(timeout=timeout)
        except _FutTimeout as exc:
            _executor.shutdown(wait=False)
            self._log_serve_failure("/v1/agent", exc)
            self._send_json(504, {"error": "agent request exceeded agent_request_timeout"})
            return
        except engine.OllamaDeadlineExceeded as exc:
            _executor.shutdown(wait=True)
            self._log_serve_failure("/v1/agent", exc)
            self._send_json(504, {"error": f"agent: {exc}"})
            return
        except Exception as exc:
            _executor.shutdown(wait=True)
            self._log_serve_failure("/v1/agent", exc)
            self._send_json(502, {"error": f"agent: {exc}"})
            return
        _executor.shutdown(wait=True)
        self._send_json(200, result)

    def _stream_response(self, question: str, history: list[dict], chat_id: str, identity: str, destination: str, include_provenance: bool, screen_context: str = "", client_device: str = "unknown") -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        t0 = time.monotonic()
        parts: list[str] = []
        provenance: dict | None = None

        def _emit(delta: dict) -> None:
            chunk = {"id": "chatcmpl-kage", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta}]}
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.flush()

        async def _run() -> None:
            nonlocal provenance
            async for d in engine.answer_stream(question, history, identity, None, self.cfg, destination, screen_context, client_device):
                if d["type"] == "reasoning":
                    _emit({"reasoning_content": d["delta"]})
                elif d["type"] == "provenance":
                    provenance = d["value"]
                else:
                    parts.append(d["delta"])
                    _emit({"content": d["delta"]})

        try:
            try:
                asyncio.run(_run())
            except Exception as exc:
                self._log_serve_failure("/v1/chat/completions (stream)", exc, identity)
                _emit({"content": f"\n\n[kage: stream interrupted -- {exc}]"})
            latency_ms = int((time.monotonic() - t0) * 1000)
            if not include_provenance:
                prov = f"local:{self.cfg.get('ollama_model', 'qwen3:14b')}" if destination == "ollama" else destination
                _emit({"content": f"\n\n[{prov} · {latency_ms}ms]"})
            stop = {"id": "chatcmpl-kage", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            if include_provenance:
                if provenance is not None:
                    wire_provenance = {k: v for k, v in provenance.items() if k != "sources"}
                else:
                    wire_provenance = {"destination": destination}
                stop["kage_provenance"] = wire_provenance
            self.wfile.write(f"data: {json.dumps(stop)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except OSError:
            pass
        sources = provenance["sources"] if provenance is not None else []
        self._record(chat_id, question, "".join(parts), sources, identity, destination)

    def _record(self, chat_id: str, question: str, answer: str, sources: list, identity: str, destination: str) -> None:
        if not chat_id or question.lstrip().startswith("### Task:") or not answer:
            return
        try:
            from kage import session as _session
            model = f"local:{self.cfg.get('ollama_model', 'qwen3:14b')}" if destination == "ollama" else destination
            _session._record_owui_turn(f"owui-{chat_id}", identity, None, destination, question, answer, sources, model)
        except Exception as exc:
            self._log_serve_failure("/v1/chat/completions (_record)", exc, identity)

    def log_message(self, *args) -> None:
        pass


def run(cfg: dict, host: str = "127.0.0.1", port: int | None = None, token: str | None = None) -> None:
    port = port or cfg.get("serve_port", 11435)
    token = token or cfg.get("serve_token") or secrets.token_urlsafe(24)
    _Handler.cfg = cfg
    _Handler.token = token
    _Handler.destination = cfg.get("serve_destination", "ollama")
    _Handler.start_time = time.monotonic()
    layout = cfg.get("cockpit_layout", "rails")
    if layout not in ("rails", "orbit"):
        print(f"Unrecognised cockpit_layout: {layout}, using default 'rails'", file=sys.stderr)
    server = ThreadingHTTPServer((host, port), _Handler)
    bound_port = server.server_address[1]
    _Handler.allowed_hosts = {f"127.0.0.1:{bound_port}", f"localhost:{bound_port}"}
    print(f"kage serving on http://{host}:{bound_port}/v1  (destination: {_Handler.destination})")
    print(f"Bearer token: {token}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
