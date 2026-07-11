"""kage serve — local OpenAI-compatible chat endpoint (the face's spine).

Single-threaded, localhost-only, token-gated. Non-streaming (slice 1).
"""
from __future__ import annotations
import asyncio
import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from kage import engine


class _Handler(BaseHTTPRequestHandler):
    cfg: dict = {}
    token: str = ""
    destination: str = "ollama"

    def _send_json(self, code: int, obj: dict) -> None:
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _authed(self) -> bool:
        return self.headers.get("Authorization", "") == f"Bearer {self.token}"

    def do_GET(self) -> None:
        if not self._authed():
            self._send_json(401, {"error": "unauthorized"})
            return
        if self.path.rstrip("/") == "/v1/models":
            self._send_json(200, {"object": "list", "data": [{"id": "kage", "object": "model", "created": int(time.time()), "owned_by": "kage"}]})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if not self._authed():
            self._send_json(401, {"error": "unauthorized"})
            return
        if self.path.rstrip("/") != "/v1/chat/completions":
            self._send_json(404, {"error": "not found"})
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
        history = [{"role": m["role"], "content": m["content"]} for m in messages[:-1] if m.get("role") in ("user", "assistant") and m.get("content")]
        chat_id = self.headers.get("X-OpenWebUI-Chat-Id", "")
        if body.get("stream"):
            self._stream_response(question, history, chat_id)
            return
        t0 = time.monotonic()
        result = asyncio.run(engine.answer_once(question, history, "personal", None, self.cfg, self.destination))
        latency_ms = int((time.monotonic() - t0) * 1000)
        content = f"{result['answer']}\n\n[{result['provider']} · {latency_ms}ms]"
        self._send_json(200, {
            "id": "chatcmpl-kage",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        })
        self._record(chat_id, question, result["answer"], result["sources"])

    def _stream_response(self, question: str, history: list[dict], chat_id: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        t0 = time.monotonic()
        parts: list[str] = []

        def _emit(delta: dict) -> None:
            chunk = {"id": "chatcmpl-kage", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": delta}]}
            self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
            self.wfile.flush()

        async def _run() -> None:
            async for d in engine.answer_stream(question, history, "personal", None, self.cfg, self.destination):
                if d["type"] == "reasoning":
                    _emit({"reasoning_content": d["delta"]})
                else:
                    parts.append(d["delta"])
                    _emit({"content": d["delta"]})

        try:
            try:
                asyncio.run(_run())
            except Exception as exc:
                _emit({"content": f"\n\n[kage: stream interrupted -- {exc}]"})
            latency_ms = int((time.monotonic() - t0) * 1000)
            prov = f"local:{self.cfg.get('ollama_model', 'qwen3:14b')}" if self.destination == "ollama" else self.destination
            _emit({"content": f"\n\n[{prov} · {latency_ms}ms]"})
            stop = {"id": "chatcmpl-kage", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            self.wfile.write(f"data: {json.dumps(stop)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except OSError:
            pass
        self._record(chat_id, question, "".join(parts), [])

    def _record(self, chat_id: str, question: str, answer: str, sources: list) -> None:
        if not chat_id or question.lstrip().startswith("### Task:") or not answer:
            return
        try:
            from kage import session as _session
            model = f"local:{self.cfg.get('ollama_model', 'qwen3:14b')}" if self.destination == "ollama" else self.destination
            _session._record_owui_turn(f"owui-{chat_id}", "personal", None, self.destination, question, answer, sources, model)
        except Exception:
            pass

    def log_message(self, *args) -> None:
        pass


def run(cfg: dict, host: str = "127.0.0.1", port: int | None = None, token: str | None = None) -> None:
    port = port or cfg.get("serve_port", 11435)
    token = token or cfg.get("serve_token") or secrets.token_urlsafe(24)
    _Handler.cfg = cfg
    _Handler.token = token
    _Handler.destination = cfg.get("serve_destination", "ollama")
    server = HTTPServer((host, port), _Handler)
    print(f"kage serving on http://{host}:{port}/v1  (destination: {_Handler.destination})")
    print(f"Bearer token: {token}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
