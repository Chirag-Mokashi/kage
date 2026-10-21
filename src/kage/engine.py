"""kage engine — the gated answer helpers the chat endpoint (kage serve) calls.

answer_once: buffered (MCP + non-streaming endpoint). answer_stream: SSE streaming
(Slice 3). Both share _prepare (retrieve / cloud-only disclosure gate / context /
read-arms / warm bar) and, for the buffered paths, _finish_buffered (mask ->
_answer -> restore). The privacy gate runs ONLY when masked is True (destination
!= ollama); local output is never masked, which is why only the local path
streams token-live -- a masked placeholder can never be split across an SSE chunk
because masked output is never streamed live.
"""
from __future__ import annotations

import datetime as _dt
import json as _json
import re as _re
import subprocess as _subprocess
import urllib.request as _urllib_req
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as _FutTimeout

from kage import answer as _answer_mod
from kage import arms as _arms
from kage import cli as _cli
from kage import notes as _notes
from kage import retrieval as _retrieval
from kage import runtime


async def _prepare(question: str, history: list[dict], identity: str, project: str | None, cfg: dict, destination: str, screen_context: str = "", client_device: str = "unknown") -> dict:
    masked = destination != "ollama"
    rows = _retrieval._search(question, project, 5, any_terms=True, identity=identity)
    withheld_count = 0
    if masked:
        rows, _withheld, _pii = _cli._disclosure_gate(rows, cfg, identity=identity, project=project)
        withheld_count = len(_withheld)

    context_parts = []
    sources = []
    for note_id, _proj, _created, path, _snip, section_title, char_start, char_end in rows:
        if char_start is not None and char_end is not None:
            text = _notes._read_section(path, char_start, char_end)
        else:
            try:
                text = _notes._read_body(path)
            except OSError:
                text = ""
        if text:
            context_parts.append(f"[{note_id}] {text}")
            sources.append(note_id)
    context = "\n\n".join(context_parts)

    arm_names = _cli._detect_arms(question, identity)
    egressing_arms = [a for a in arm_names if _arms.arm_reaches_network(a, identity)]
    arm_results = []
    arm_mask_map: dict[str, str] = {}
    for arm_name in arm_names:
        result = await _cli._call_arm(arm_name, question, identity, mask_map=arm_mask_map)
        if result:
            arm_results.append(f"[{arm_name}]\n{result}")
    arm_context = "\n\n".join(arm_results)
    if arm_context:
        from kage import guard
        arm_context, _findings = guard.neutralize(arm_context, source="serve")
        if _findings:
            _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "inbound_injection_flagged", "source": "serve", "count": len(_findings), "patterns": [f["pattern"] for f in _findings]})

    if arm_context:
        context = (context + "\n\nARM DATA:\n" + arm_context) if context else ("ARM DATA:\n" + arm_context)

    if screen_context:
        context = (context + "\n\nSCREEN CONTEXT:\n" + screen_context) if context else ("SCREEN CONTEXT:\n" + screen_context)

    context_bar = ""
    warm_facts_count = 0
    if cfg.get("warm_context", False):
        from kage import warm, warm_producers
        try:
            await warm_producers.refresh_kernel(runtime.config.warm_path, identity, keys=warm_producers._BAR_KEYS)
        except Exception:
            pass
        _facts = {f.key: f.value for f in warm.active_facts(runtime.config.warm_path, identity) if f.value}
        warm_facts_count = len(_facts)
        context_bar = warm_producers.render_s(identity, project, False, _facts)

    q_for_answer = f"[{context_bar}]\n{question}" if context_bar else question
    # a bare capture-failure marker (screen.py's own guaranteed non-empty output,
    # per Cycle 61 S3.1.1) is not "used" in any meaningful sense -- distinguishing
    # attempted from succeeded matters for receipt honesty (Cycle 58's principle).
    screen_context_used = bool(screen_context) and screen_context != "[screen content unavailable]"
    return {"q_for_answer": q_for_answer, "context": context, "sources": sources, "withheld_count": withheld_count, "masked": masked, "arm_names": arm_names, "egressing_arms": egressing_arms, "warm_facts_count": warm_facts_count, "arm_mask_map": arm_mask_map, "screen_context_used": screen_context_used, "client_device": client_device}


def _finish_buffered(prep: dict, history: list[dict], destination: str, cfg: dict) -> dict:
    q_for_answer = prep["q_for_answer"]
    context = prep["context"]
    _req_map: dict[str, str] = dict(prep.get("arm_mask_map") or {})
    hist = history
    if prep["masked"]:
        from kage import gate
        _stage: dict = {}
        q_for_answer, _req_map = gate.two_pass_gate(q_for_answer, source="chat", existing_mapping=_req_map, stage_status=_stage)
        _masked = []
        for _t in history:
            _mc, _req_map = gate.two_pass_gate(_t["content"], source="chat", existing_mapping=_req_map, stage_status=_stage)
            _masked.append({**_t, "content": _mc})
        hist = _masked
        context, _req_map = gate.two_pass_gate(context, source="chat", existing_mapping=_req_map, stage_status=_stage)

    answer = next(iter(_answer_mod._answer(q_for_answer, hist, context, destination, cfg, _answer_mod._CHAT_SYSTEM_PROMPT)))

    if prep["masked"] and _req_map and answer:
        from kage.redact import restore as _restore
        answer = _restore(answer, _req_map)
        pii_type_counts = {t: sum(1 for k in _req_map if k.lstrip("[").rsplit("_", 1)[0] == t) for t in sorted({k.lstrip("[").rsplit("_", 1)[0] for k in _req_map})}
        _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "chat_dispatch", "destination": destination, "substitution_count": len(_req_map), "pii_type_counts": pii_type_counts})

    egress_diff = [{"placeholder": k, "value": v} for k, v in _req_map.items()]

    if destination == "ollama":
        used_provider = f"local:{cfg.get('ollama_model', 'qwen3:14b')}"
    else:
        used_provider = destination
    return {
        "answer": answer,
        "sources": prep["sources"],
        "provider": used_provider,
        "withheld_count": prep["withheld_count"],
        "destination": destination,
        "arm_names": prep["arm_names"],
        "egressing_arms": prep["egressing_arms"],
        "warm_facts_count": prep["warm_facts_count"],
        "masked_count": len(_req_map),
        "egress_diff": egress_diff,
        # ponytail: three gate calls share one dict, so this reports the LAST call's status.
        # A mid-request degradation is never lost -- gate writes its own audit record per call.
        # The `if prep["masked"]` arm is load bearing: _stage only exists inside that branch.
        "screen_context_used": prep["screen_context_used"],
        "name_detection": _stage.get("name_detection", "not-gated") if prep["masked"] else "not-gated",
        "client_device": prep["client_device"],
    }


def _stream_local(prep: dict, history: list[dict], cfg: dict):
    import json
    import urllib.request

    context = prep["context"]
    question = prep["q_for_answer"]
    user_content = f"Context:\n{context}\n\nQuestion: {question}" if context else question
    messages = [{"role": t["role"], "content": t["content"]} for t in history] + [{"role": "user", "content": user_content}]
    payload = _answer_mod._ollama_chat_payload(messages, cfg, True, _answer_mod._CHAT_SYSTEM_PROMPT)
    url = cfg.get("ollama_url", "http://localhost:11434") + "/api/chat"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "User-Agent": "kage/0.42"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            for line in resp:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except json.JSONDecodeError:
                    continue
                msg = o.get("message", {})
                th = msg.get("thinking")
                if th:
                    yield {"type": "reasoning", "delta": th}
                ct = msg.get("content")
                if ct:
                    yield {"type": "content", "delta": ct}
                if o.get("done"):
                    _num_ctx = payload["options"]["num_ctx"]
                    _peval = o.get("prompt_eval_count")
                    if _peval is not None and _peval >= _num_ctx - 8:
                        _cli._write_audit({"ts": _dt.datetime.now().astimezone().isoformat(timespec="seconds"), "type": "context_window_filled", "prompt_eval_count": _peval, "num_ctx": _num_ctx})
    except Exception as exc:
        yield {"type": "content", "delta": f"\n\n[kage: stream interrupted -- {exc}]"}


async def answer_once(question: str, history: list[dict], identity: str, project: str | None, cfg: dict, destination: str, screen_context: str = "", client_device: str = "unknown") -> dict:
    prep = await _prepare(question, history, identity, project, cfg, destination, screen_context, client_device)
    return _finish_buffered(prep, history, destination, cfg)


async def answer_stream(question: str, history: list[dict], identity: str, project: str | None, cfg: dict, destination: str, screen_context: str = "", client_device: str = "unknown"):
    prep = await _prepare(question, history, identity, project, cfg, destination, screen_context, client_device)
    if not prep["masked"]:
        for delta in _stream_local(prep, history, cfg):
            yield delta
        provenance = {
            "destination": destination,
            "arm_names": prep["arm_names"],
            "egressing_arms": prep["egressing_arms"],
            "warm_facts_count": prep["warm_facts_count"],
            "masked_count": len(prep["arm_mask_map"]),
            "egress_diff": [{"placeholder": k, "value": v} for k, v in prep["arm_mask_map"].items()],
            "provider": f"local:{cfg.get('ollama_model', 'qwen3:14b')}",
            "sources": prep["sources"],
            # this is the local, unmasked branch: two_pass_gate never runs, so the stage did not run
            "screen_context_used": prep["screen_context_used"],
            "name_detection": "not-gated",
            "client_device": prep["client_device"],
        }
        yield {"type": "provenance", "value": provenance}
    else:
        result = _finish_buffered(prep, history, destination, cfg)
        yield {"type": "content", "delta": result["answer"]}
        provenance = {
            "destination": result["destination"],
            "arm_names": result["arm_names"],
            "egressing_arms": result["egressing_arms"],
            "warm_facts_count": result["warm_facts_count"],
            "masked_count": result["masked_count"],
            "egress_diff": result["egress_diff"],
            "provider": result["provider"],
            "sources": result["sources"],
            "screen_context_used": result["screen_context_used"],
            "name_detection": result["name_detection"],
            "client_device": result["client_device"],
        }
        yield {"type": "provenance", "value": provenance}


_AGENT_SYSTEM = (
    "You are kage's local agentic assistant running on the user's machine.\n"
    "Working directory: {cwd}\n"
    "kage source: {kage_src}\n"
    "kage home: {kage_home}\n\n"
    "Use the bash tool to explore files and run commands. Work step by step.\n"
    "When you have the final answer, stop calling tools and write it as plain text.\n"
    "If a bash command returns '(no output)', the path or command was wrong — "
    "never fabricate results.\n"
    "\n"
    "This project (kage) is Python, managed with `uv`. Run tests with "
    "`uv run pytest <path>`. Check local setup health with `uv run kage doctor`.\n"
    "\n"
    "kage has many subcommands (remember, recall, doctor, serve, calendar, scout, "
    "monitor, identity, and others) — there is no 'note' subcommand. Use "
    "`kage remember '<text>' --project <name>` to save and "
    "`kage recall '<query>' --project <name>` to retrieve. For anything else, run "
    "`kage --help` first to confirm a command actually exists before asserting it "
    "does or does not.\n"
    "`kage doctor` only checks local setup health (arms, index, MCP config). It does NOT "
    "check whether `kage serve`'s HTTP server is responding — never cite doctor output as "
    "evidence about the HTTP server. To check that, curl it directly, e.g.:\n"
    "  curl -s -H \"Authorization: Bearer $(python3 -c \"import json;print(json.load(open('{kage_home}/config.json'))['serve_token'])\")\" "
    "http://localhost:{serve_port}/kage/status\n"
    "\n"
    "All tests live in the top-level `tests/` directory "
    "(e.g. `tests/test_calendar_write.py`), "
    "never under `src/`. If you're given a topic instead of an exact filename, first run "
    "`find tests -iname '*<keyword>*'` to discover candidates — never guess a path.\n"
    "You are skeptical by design: if `find` returns exactly one file, run it. "
    "If it returns more than one file, you do NOT know which one the user meant — "
    "do not run any of them and do not pick one for the user. Instead, STOP, list every "
    "candidate file `find` returned, and ask the user which one they meant. "
    "Guessing on a genuine ambiguity is a worse outcome than asking."
)

_BASH_TOOL: dict = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Run a bash command on the local machine and return stdout+stderr.",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The bash command to execute.",
                }
            },
            "required": ["command"],
        },
    },
}

# ponytail: pattern-matching shell strings is inherently bypassable (split flags, shell quoting,
# aliases). This is a best-effort guard, not a sandbox. Upgrade path: explicit allowlist or
# a restricted shell (rbash / firejail).
_DESTRUCTIVE = _re.compile(
    r"\b(rm\s+-[a-zA-Z]*[rR][a-zA-Z]*|mkfs\.|shred\b|"
    r"chmod\s+777|sudo\s+(?:rm|bash|sh)\b|"
    r"git\s+reset\s+--hard|git\s+push\s+--force|"
    r"DROP\s+TABLE|TRUNCATE\s+TABLE)\b"
    r"|dd\s+(?:if|of)=",
    _re.IGNORECASE,
)


def _run_bash(cmd: str, timeout: int = 15) -> str:
    try:
        r = _subprocess.run(
            ["bash", "-c", cmd],
            capture_output=True, text=True, timeout=timeout,
        )
        out = (r.stdout + r.stderr).strip()
        return out if out else "(no output)"
    except _subprocess.TimeoutExpired:
        return f"[timed out after {timeout}s]"
    except Exception as exc:
        return f"[error: {exc}]"


class OllamaDeadlineExceeded(Exception):
    """Raised when a single Ollama /api/chat call in run_agent's loop exceeds
    agent_ollama_deadline -- a wall-clock bound, since urlopen's own `timeout`
    only bounds idle socket reads and does not bound total call duration."""


def run_agent(task: str, cfg: dict, max_steps: int = 10) -> dict:
    from pathlib import Path

    cwd = str(Path.cwd())
    kage_src = str(Path(cwd) / "src" / "kage")
    kage_home = str(Path.home() / ".kage")
    serve_port = cfg.get("serve_port", 11435)
    system_prompt = _AGENT_SYSTEM.format(
        cwd=cwd, kage_src=kage_src, kage_home=kage_home, serve_port=serve_port,
    )

    ollama_base = cfg.get("ollama_url", "http://localhost:11434")
    url = ollama_base + "/api/chat"
    model = cfg.get("ollama_model", "qwen3:14b")
    num_ctx = cfg.get("ollama_num_ctx", 16384)
    bash_timeout = cfg.get("agent_bash_timeout", 120)
    ollama_deadline = cfg.get("agent_ollama_deadline", 150)

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": task},
    ]
    steps: list[dict] = []
    answer = ""

    def _ollama_call(payload: dict) -> dict:
        req = _urllib_req.Request(
            url,
            data=_json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "kage/0.46"},
        )
        with _urllib_req.urlopen(req, timeout=120) as resp:
            return _json.loads(resp.read())

    for _ in range(max_steps):
        payload = {
            "model": model,
            "messages": messages,
            "tools": [_BASH_TOOL],
            "stream": False,
            "think": False,
            "options": {"num_ctx": num_ctx},
        }
        _executor = ThreadPoolExecutor(max_workers=1)
        try:
            data = _executor.submit(_ollama_call, payload).result(timeout=ollama_deadline)
        except _FutTimeout:
            _executor.shutdown(wait=False)
            raise OllamaDeadlineExceeded(
                f"Ollama call exceeded agent_ollama_deadline ({ollama_deadline}s)"
            ) from None
        _executor.shutdown(wait=True)

        msg = data.get("message", {})
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            answer = msg.get("content", "").strip()
            break

        messages.append({
            "role": "assistant",
            "content": msg.get("content", ""),
            "tool_calls": tool_calls,
        })

        for tc in tool_calls:
            cmd = (tc.get("function") or {}).get("arguments", {}).get("command", "")
            if _DESTRUCTIVE.search(cmd):
                output = "[BLOCKED: destructive command — requires explicit user confirmation]"
            else:
                output = _run_bash(cmd, timeout=bash_timeout)
            steps.append({"cmd": cmd, "output": output})
            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": output,
            })
    else:
        answer = "(max steps reached without final answer)"

    return {"steps": steps, "answer": answer, "step_count": len(steps)}
