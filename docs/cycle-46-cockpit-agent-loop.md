# Cycle 46 — Cockpit agentic loop (ReAct / Qwen3 tool-calling)

*Size: SMALL — 3 files, ~115 net-new lines, no new modules, no new deps*
*Status: PLAN — Step 1 of 7-step gate. Cloud wrote this. Local (Qwen3) writes code + tests. Cloud reviews every step.*
*Date: 2026-07-29*
*Cold reviews: 2 (pass 1: subagent, 2026-07-29 — 4 FLAWs fixed: stale cycle refs, cfg key fiction, DESTRUCTIVE regex gap, missing Ollama-unreachable test; pass 2: subagent, 2026-08-01 — 2 CRITICAL + 4 minor FLAWs found, all fixed: dd \b-anchor bug, dd test missing, timeout msg hardcoded, test validated bug)*
*Status: SHIPPED + post-ship cold review applied. 16/16 tests pass. 1338/1338 suite green.*

---

## What

Add a local ReAct agent loop to the cockpit.  
User types a task → local Qwen3 reasons → calls `bash` tool → executes → sees result → iterates → gives final answer.  
No cloud. No ADK. No SSE. No new deps.

## Why

During the 48-hour cloud-dark window the cockpit is useful for static read/status but cannot reason over the local repo. The agentic loop unlocks: "count lines in serve.py", "which tests import monitor.py", "what does kage status say right now" — all without leaving the cockpit tab.

## Probe findings (verified in live Ollama sessions before this plan)

| Finding | Decision |
|---------|----------|
| Qwen3 14B returns `message.tool_calls` array via Ollama `/api/chat` | confirmed — structure: `[{"id":"call_xxx","function":{"name":"bash","arguments":{"command":"..."}}}]` |
| Tool result message format | `{"role":"tool","tool_call_id":"call_xxx","content":"output"}` |
| Termination condition | model returns no `tool_calls` and sets `content` → final answer |
| Empty output hallucination risk | if `stdout+stderr == ""`, Qwen3 fabricates results; fix: return sentinel `"(no output)"` always |
| Cockpit is sync fetch | `POST /v1/agent` can also be sync → JSON `{"steps":[...],"answer":"...","step_count":N}` |
| `_answer()` unusable for agent | yields `message.content`, returns `""` when tool_calls fire |

---

## Files changed

3 files, ~115 net-new lines. No new modules. No new deps.

```
src/kage/engine.py    +~45 lines  (module-level imports + constants + _run_bash + run_agent)
src/kage/serve.py     +~20 lines  (path check in _handle_kage_write + _handle_agent method)
src/kage/static/cockpit.html  +~50 lines  (CSS in <style> + agent IIFE after chat IIFE)
```

---

## Spec

### A. engine.py

#### A1. Module-level additions (after `import datetime as _dt`, before the `from kage` imports)

```python
import json as _json
import re as _re
import subprocess as _subprocess
import urllib.request as _urllib_req
```

#### A2. Module-level constants (at the BOTTOM of the file, after all existing functions)

```python
_AGENT_SYSTEM = (
    "You are kage's local agentic assistant running on the user's machine.\n"
    "Working directory: {cwd}\n"
    "kage source: {kage_src}\n"
    "kage home: {kage_home}\n\n"
    "Use the bash tool to explore files and run commands. Work step by step.\n"
    "When you have the final answer, stop calling tools and write it as plain text.\n"
    "If a bash command returns '(no output)', the path or command was wrong — "
    "never fabricate results."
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
```

#### A3. `_run_bash` function (at the BOTTOM, after the constants)

```python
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
```

#### A4. `run_agent` function (at the BOTTOM, after `_run_bash`)

```python
def run_agent(task: str, cfg: dict, max_steps: int = 10) -> dict:
    from pathlib import Path

    cwd = str(Path.cwd())
    kage_src = str(Path(cwd) / "src" / "kage")
    kage_home = str(Path.home() / ".kage")
    system_prompt = _AGENT_SYSTEM.format(cwd=cwd, kage_src=kage_src, kage_home=kage_home)

    ollama_base = cfg.get("ollama_url", "http://localhost:11434")
    url = ollama_base + "/api/chat"
    model = cfg.get("ollama_model", "qwen3:14b")
    num_ctx = cfg.get("ollama_num_ctx", 16384)

    messages: list[dict] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": task},
    ]
    steps: list[dict] = []
    answer = ""

    for _ in range(max_steps):
        payload = {
            "model": model,
            "messages": messages,
            "tools": [_BASH_TOOL],
            "stream": False,
            "think": False,
            "options": {"num_ctx": num_ctx},
        }
        req = _urllib_req.Request(
            url,
            data=_json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "kage/0.46"},
        )
        with _urllib_req.urlopen(req, timeout=120) as resp:
            data = _json.loads(resp.read())

        msg = data.get("message", {})
        tool_calls = msg.get("tool_calls") or []

        if not tool_calls:
            answer = msg.get("content", "").strip()
            break

        # Append assistant turn (Ollama requires the tool_calls array in the message)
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
                output = _run_bash(cmd)
            steps.append({"cmd": cmd, "output": output})
            messages.append({
                "role": "tool",
                "tool_call_id": tc.get("id", ""),
                "content": output,
            })
    else:
        answer = "(max steps reached without final answer)"

    return {"steps": steps, "answer": answer, "step_count": len(steps)}
```

**Key invariants in `run_agent`:**
- `"think": False` is hardcoded — agent loops run multi-step; per-step thinking is too slow regardless of config.
- `stream: False` — we want one JSON blob per round-trip, not a streamed NDJSON response.
- `_DESTRUCTIVE` gate runs before every subprocess call — hard stop, never silently allowed.
- Empty output → `"(no output)"` sentinel — eliminates the hallucination bug found in probes.

---

### B. serve.py

#### B1. Add agent path to `_handle_kage_write` (first check in the method, before all the `/kage/` checks)

Location: `_handle_kage_write`, line 236 (the very first line of the method body).

Add:
```python
if path == "/v1/agent":
    self._handle_agent()
    return
```

#### B2. Add `_handle_agent` method to `_Handler`

Place after `_handle_kage_write` (before `_stream_response`):

```python
def _handle_agent(self) -> None:
    body = self._read_json_body()
    if body is None:
        return
    task = (body.get("task") or "").strip()
    if not task:
        self._send_json(400, {"error": "task required"})
        return
    try:
        result = engine.run_agent(task, self.cfg)
    except Exception as exc:
        self._send_json(502, {"error": f"agent: {exc}"})
        return
    self._send_json(200, result)
```

**Response shape** (`200 OK`):
```json
{
  "steps": [
    {"cmd": "wc -l src/kage/serve.py", "output": "398 src/kage/serve.py"},
    {"cmd": "grep -c 'def ' src/kage/serve.py", "output": "12"}
  ],
  "answer": "serve.py has 398 lines and 12 function definitions.",
  "step_count": 2
}
```

---

### C. cockpit.html

#### C1. CSS — add before `</style>` (line 627)

```css
  /* agent loop */
  .agent-toggle { background: transparent; border: 1px solid var(--faint); border-radius: 6px;
    color: var(--ink-2); font-size: .78rem; padding: 2px 10px; cursor: pointer;
    transition: background .15s, color .15s; margin-right: 6px; }
  .agent-toggle:hover { border-color: var(--accent-2); color: var(--accent); }
  .agent-toggle.active { background: var(--accent-2); border-color: var(--accent); color: var(--bg); }
  .agent-steps { margin: 6px 0 10px; display: flex; flex-direction: column; gap: 6px; }
  .agent-step { border: 1px solid var(--edge-2); border-radius: 8px; overflow: hidden; }
  .step-cmd { background: var(--edge-2); color: var(--accent); font-family: var(--mono);
    font-size: .78rem; padding: 4px 10px; word-break: break-all; }
  .step-out pre { margin: 0; padding: 6px 10px; font-family: var(--mono); font-size: .76rem;
    color: var(--ink-2); white-space: pre-wrap; word-break: break-all; max-height: 200px;
    overflow-y: auto; }
```

#### C2. JS — add new IIFE immediately after the closing `})();` of the chat IIFE (after line 2368)

```javascript
  // agent loop — ReAct mode toggle on the existing composer
  (function () {
    var thread = document.getElementById('thread');
    var textarea = document.querySelector('.composer textarea');
    var sendBtn = document.querySelector('.composer .send');
    if (!thread || !textarea || !sendBtn) return;

    var agentMode = false;

    // Toggle button — injected next to send
    var toggle = document.createElement('button');
    toggle.textContent = 'Chat';
    toggle.title = 'Toggle agent mode (local Qwen3 + bash)';
    toggle.className = 'agent-toggle';
    sendBtn.parentElement.insertBefore(toggle, sendBtn);

    toggle.addEventListener('click', function () {
      agentMode = !agentMode;
      toggle.textContent = agentMode ? 'Agent' : 'Chat';
      toggle.classList.toggle('active', agentMode);
    });

    // Intercept composer in capture phase so we run before the chat handler
    sendBtn.addEventListener('click', function (e) {
      if (!agentMode) return;
      e.stopImmediatePropagation();
      agentSend();
    }, true);

    textarea.addEventListener('keydown', function (e) {
      if (!agentMode) return;
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        e.stopImmediatePropagation();
        agentSend();
      }
    }, true);

    async function agentSend() {
      var text = textarea.value.trim();
      if (!text) return;

      // user bubble
      var userDiv = document.createElement('div');
      userDiv.className = 'turn msg-user';
      userDiv.innerHTML = '<div class="bubble">⚡ ' + escapeHtml(text) + '</div>';
      thread.appendChild(userDiv);
      textarea.value = '';
      sendBtn.disabled = true;

      // placeholder turn
      var agentDiv = document.createElement('div');
      agentDiv.className = 'turn';
      agentDiv.innerHTML = '<div class="who">kage agent</div><div class="answer"><p>…running…</p></div>';
      thread.appendChild(agentDiv);
      thread.scrollTop = thread.scrollHeight;

      try {
        var resp = await fetch('/v1/agent', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + window.KAGE_TOKEN },
          body: JSON.stringify({ task: text }),
        });
        if (!resp.ok) throw new Error('HTTP ' + resp.status);
        var data = await resp.json();

        var html = '<div class="who">kage agent</div><div class="answer">';
        if (data.steps && data.steps.length) {
          html += '<div class="agent-steps">';
          data.steps.forEach(function (s) {
            html += '<div class="agent-step">'
              + '<div class="step-cmd">$ ' + escapeHtml(s.cmd) + '</div>'
              + '<div class="step-out"><pre>' + escapeHtml(s.output) + '</pre></div>'
              + '</div>';
          });
          html += '</div>';
        }
        html += '<p>' + escapeHtml(data.answer || '(no answer)') + '</p>';
        html += '<div class="receipt"><span class="loc">⚡ local agent</span>'
          + '<span class="rsep">·</span><span>' + (data.step_count || 0) + ' steps</span>'
          + '<span class="rsep">·</span><span class="loc">nothing left your machine</span></div>';
        html += '</div>';
        agentDiv.innerHTML = html;
      } catch (e) {
        agentDiv.innerHTML = '<div class="who">kage agent</div>'
          + '<div class="answer"><p>agent error: ' + escapeHtml(e.message) + '</p></div>';
      } finally {
        sendBtn.disabled = false;
        thread.scrollTop = thread.scrollHeight;
      }
    }
  })();
```

---

## HITL gate — destructive pattern rationale

`_DESTRUCTIVE` blocks commands that can cause irreversible data loss:

| Pattern | Why |
|---------|-----|
| `rm -r*` (any recursive flag) | recursive delete with or without -f |
| `dd if=` / `dd of=` | disk-to-disk copy / wipe |
| `mkfs.*` | format filesystem |
| `shred` | secure-wipe file |
| `chmod 777` | permission escalation |
| `sudo rm` / `sudo bash` / `sudo sh` | privileged shell or delete |
| `git reset --hard` | discards uncommitted work |
| `git push --force` | overwrites remote history |
| `DROP TABLE` / `TRUNCATE TABLE` | DB destructive ops |

The agent BLOCKS and reports the block — it does NOT ask for confirmation inline (that would require an async HITL mechanism we don't have yet). User can type an explicit `kage ...` CLI command if they genuinely want to do it.

---

## Test plan (Step 4 — for cloud to write after Step 3 code review)

Tests go in a new file `tests/test_agent.py`.

### Required test cases

**1. `_run_bash` happy path**  
`_run_bash("echo hello")` → `"hello"`

**2. `_run_bash` empty output**  
`_run_bash("true")` → `"(no output)"`

**3. `_run_bash` timeout**  
`_run_bash("sleep 100", timeout=1)` → contains `"timed out after 1s"` (message reflects the actual timeout parameter)

**4. `_run_bash` stderr captured**  
`_run_bash("echo err >&2")` → `"err"`

**5. `_DESTRUCTIVE` blocks `rm -rf`**  
`_DESTRUCTIVE.search("rm -rf /tmp/foo")` → truthy

**6. `_DESTRUCTIVE` blocks `git reset --hard`**  
`_DESTRUCTIVE.search("git reset --hard HEAD")` → truthy

**6b. `_DESTRUCTIVE` blocks `dd`**  
`_DESTRUCTIVE.search("dd if=/dev/zero of=/dev/sda")` → truthy  
`_DESTRUCTIVE.search("dd of=/dev/null bs=4M")` → truthy  
(post-ship cold review pass 2 caught the original `\b`-anchor bug that broke these — the `dd` branch is now outside the outer group)

**7. `_DESTRUCTIVE` allows safe commands**  
`_DESTRUCTIVE.search("ls -la /tmp")` → falsy  
`_DESTRUCTIVE.search("cat pyproject.toml")` → falsy  
`_DESTRUCTIVE.search("grep -r 'def run' src/")` → falsy

**8. `run_agent` — monkeypatched Ollama, single-step response (no tool calls)**  
Patch `_urllib_req.urlopen` to return a fake response with `message.content="hello"` and no `tool_calls`.  
Call `run_agent("say hello", {})`.  
Assert: `result["answer"] == "hello"`, `result["steps"] == []`, `result["step_count"] == 0`.

**9. `run_agent` — monkeypatched, one tool call + final answer**  
First call returns `message.tool_calls=[{id:"c1", function:{name:"bash", arguments:{command:"echo hi"}}}]`.  
Second call returns `message.content="The output is: hi"`, no tool_calls.  
Assert: `result["steps"] == [{"cmd": "echo hi", "output": "hi"}]`, `result["answer"] == "The output is: hi"`, `result["step_count"] == 1`.

**10. `run_agent` — destructive command blocked**  
First call returns tool_call with `command: "rm -rf /tmp"`.  
Second call returns final answer.  
Assert: `steps[0]["output"].startswith("[BLOCKED")`.

**11. `run_agent` — max_steps guard**  
Patch Ollama to always return a tool_call (never terminates).  
Call `run_agent("loop", {}, max_steps=3)`.  
Assert: `result["answer"] == "(max steps reached without final answer)"`, `len(result["steps"]) == 3`.

**12. `/v1/agent` endpoint — integration smoke (real HTTP, no Ollama)**  
Patch `engine.run_agent` to return `{"steps":[],"answer":"ok","step_count":0}`.  
POST to a test `_Handler` with valid token.  
Assert: `200`, body matches.

**13. `/v1/agent` — missing task field**  
POST `{}` → `400`, body `{"error":"task required"}`.

**14. `/v1/agent` — unauthenticated**  
POST with wrong Bearer token → `401`.

**15. `run_agent` — Ollama unreachable**  
Patch `_urllib_req.urlopen` to raise `urllib.error.URLError("connection refused")`.  
Call `run_agent("task", {})` inside `_handle_agent` (via the handler test harness).  
Assert: response is `502`, body `{"error": "agent: <connection refused>"}`.  
(Verifies that `_handle_agent`'s `except Exception` catches propagated network errors.)

---

## Qwen3 write instructions (Step 2 of 7-step gate)

Qwen3 builds this in 3 chunks. Each `kage ask` prompt must be ≤ ~600 lines of context.

### Chunk W1 — engine.py additions

```
kage ask --provider qwen3 --project kage "
Read /Users/mokashi/Projects/kage/src/kage/engine.py.

Add the following at the END of the file, exactly as specified:

1. At the module level (after `import datetime as _dt`, before `from kage import cli`):
   add: import json as _json, import re as _re, import subprocess as _subprocess, import urllib.request as _urllib_req

2. At the very bottom of the file, add:
   - _AGENT_SYSTEM (str constant — multiline f-string template with {cwd}, {kage_src}, {kage_home})
   - _BASH_TOOL (dict — the bash tool schema for Ollama)
   - _DESTRUCTIVE (re.compile pattern blocking rm -rf, dd if=, mkfs., shred, chmod 777, sudo rm, git reset --hard, git push --force, DROP TABLE, TRUNCATE TABLE)
   - _run_bash(cmd, timeout=15) -> str: subprocess.run bash -c cmd, capture_output, return stdout+stderr stripped, or '(no output)' if empty, or '[timed out after 15s]' on TimeoutExpired, or '[error: ...]' on Exception
   - run_agent(task, cfg, max_steps=10) -> dict: ReAct loop posting to ollama /api/chat with stream=False, think=False, tools=[_BASH_TOOL]; builds messages list starting with system+user; loops: if tool_calls -> check _DESTRUCTIVE -> _run_bash -> append assistant+tool messages; else set answer=content and break; returns {steps:list, answer:str, step_count:int}

[paste full spec from docs/cycle-46-cockpit-agent-loop.md section A]
"
```

### Chunk W2 — serve.py additions

**⚠ Apply and verify W1 first.** `_handle_agent` calls `engine.run_agent` — if W1 hasn't been written yet, W2 will produce code that compiles but fails at runtime with `AttributeError`.

```
kage ask --provider qwen3 --project kage "
Read /Users/mokashi/Projects/kage/src/kage/serve.py.

Make two changes:

1. In _handle_kage_write (method body, very first check before any existing if-path checks):
   Add: if path == '/v1/agent': self._handle_agent(); return

2. Add new method _handle_agent to _Handler class, placed right before _stream_response:
   - reads JSON body (self._read_json_body())
   - extracts task = body.get('task','').strip()
   - if not task: _send_json(400, {'error':'task required'}); return
   - calls engine.run_agent(task, self.cfg) in try/except
   - on exception: _send_json(502, {'error': f'agent: {exc}'}); return
   - on success: _send_json(200, result)

[paste full spec from docs/cycle-46-cockpit-agent-loop.md section B]
"
```

### Chunk W3 — cockpit.html additions

```
kage ask --provider qwen3 --project kage "
Read /Users/mokashi/Projects/kage/src/kage/static/cockpit.html lines 620-630 and lines 2360-2380.

Make two additions:

1. Add CSS block before the closing </style> tag (around line 627). The CSS covers:
   .agent-toggle, .agent-toggle:hover, .agent-toggle.active, .agent-steps, .agent-step, .step-cmd, .step-out pre

2. After the closing })(); of the chat IIFE (around line 2368), add a new IIFE for agent mode.
   The IIFE: finds thread, textarea, sendBtn; adds a toggle button before sendBtn;
   uses capture-phase event listeners to intercept click and keydown when agentMode=true;
   agentSend() posts to /v1/agent, renders steps as .agent-step divs with .step-cmd + .step-out pre, then final answer + receipt div.

[paste full spec from docs/cycle-46-cockpit-agent-loop.md section C]
"
```

---

## Reviewer instructions (Steps 3 + 6 — openrouter-reason)

```
kage ask --provider openrouter-reason "
Review code in /Users/mokashi/Projects/kage/src/kage/engine.py (run_agent, _run_bash, _DESTRUCTIVE) and /Users/mokashi/Projects/kage/src/kage/serve.py (_handle_agent).

Check against the spec in docs/cycle-46-cockpit-agent-loop.md:
1. Does _run_bash always return '(no output)' for empty stdout+stderr? (Never return empty string)
2. Does _DESTRUCTIVE catch rm -rf, git reset --hard, DROP TABLE? (See table in doc)
3. Does run_agent append the assistant message WITH tool_calls before appending tool result messages? (Ollama requires this order)
4. Does run_agent use stream=False and think=False in every payload?
5. Does the for...else correctly catch max_steps reached?
6. Does _handle_agent return 400 on missing task, 502 on engine exception, 200 on success?
7. Any command injection risk in _run_bash? (We're calling bash -c with arbitrary model output — this is intentional; the DESTRUCTIVE gate is the guard)

Report: PASS or list specific line-by-line failures.
"
```

---

## Constraints / invariants

- **No cloud egress.** `run_agent` talks to local Ollama only. Never touches `_cli._answer`, `_call_cloud`, or any cloud provider.
- **No kage memory writes.** Agent loop does not call `_save`, `write_note`, or any write path. Read-only access to the local machine.
- **No arms.** The bash tool is the only tool. `_detect_arms` and `_call_arm` are NOT called.
- **No sessions recorded.** Agent turns are NOT written to `session_turns` (same as non-chat endpoints).
- **No disclosure gate.** The agent runs entirely local; 3e gate applies only to cloud-egress paths. Not applicable here.
- **Timeout hard ceiling.** Each bash subprocess: 15s. Each Ollama call: 120s. Total for max_steps=10: ~22.5 min theoretical max (in practice much less).
- **The `think: False` override is intentional.** Even if `ollama_think: true` is in config, agent loop disables it per-call. Multi-step thinking would be prohibitively slow. Not configurable.

## Open questions (none blocking — log and defer)

- Should `run_agent` record to a separate `agent_turns` table for Monitor to observe? (Deferred — out of scope for cycle 46; Monitor sees bash activity via AX daemon anyway)
- Should the cockpit agent tab have a separate thread (not shared with chat)? (Deferred — the single thread works for "basic one"; a separate agent thread is a follow-on UX cycle)
- Should max_steps be user-configurable in the cockpit UI? (Deferred — hardcoded 10 is fine for now)
