# Cycle 47 — Cockpit triage: probe plan for the 48-hour bug list

*Status: PLAN (cloud-authored, pre-fix diagnostic runbook). No code changes yet.*
*Date drafted: 2026-08-01*
*Sequencing: Phases 0 → 3 execute sequentially in the next Sonnet session, each pausing for Chirag to review findings before the next. Phase 4 (instrumentation) and Phase 5 (destructive) require separate approval and the 7-step gate.*
*Prerequisite reading: [memory/project_cockpit_bug_list_20260801.md](../.claude/projects/-Users-mokashi-Projects-kage/memory/project_cockpit_bug_list_20260801.md) — the 16 problems this cycle diagnoses.*

> **v2 changelog (cold review pass 1, 2026-08-01):** 3 BLOCKING + 5 HIGH + 3 MED/LOW findings patched.
> B1 wrong DB path (was `~/.kage/kage.db`, real is `~/.kage/indexes/kage.db` — the former exists as a 0-byte file, so every SQL probe would have silently returned empty).
> B2 wrong table/column names (`notes.path` → `memories.content_path`; identity lives on `memory_identities`, not on `memories`).
> B3 P9 SQL corrected — identity is on `sessions`, joined to `session_turns` via `session_id`.
> H1 no `_handle_chat` — chat is inline in `do_POST` around serve.py:186, streamed by `_stream_response`; P8 grep + Phase 4 wrapper target updated.
> H2 P7 hypothesis was already falsified — `engine.answer_once` line 46 already calls `_cli._detect_arms` and `_cli._call_arm`. Arms ARE wired. Rewrote the P7 probe to hunt for the real failure mode.
> H3 scout reports live at `~/.kage/scout/YYYY-MM-DD.md` directly, not under `reports/`.
> H4 queue is DB-backed at `~/.kage/state/queue.db` with `staging_queue`/`approval_queue` tables, not `~/.kage/queue/`.
> H5 Phase 5 backup now also covers `~/.kage/chroma/` and `~/.kage/state/warm.json`.
> M1 env-setup steps added (KAGE_TOKEN extraction, PORT discovery). M3 live DOM-inspect step added for #1. L1 cluster hypothesis decoupled — #13 is a parser bug, `reindex` won't touch it.

> **v3 changelog (cold review pass 2, 2026-08-01):** independently re-verified pass 1's fixes against the real DB schema and filesystem — B1/B2/B3/H3/H5 confirmed correct. Found pass 1's own H4 claim was wrong (not just hedged) and its M1 env-setup fix was still broken on both axes. 2 BLOCKING + 3 HIGH + 6 MED/LOW patched:
> **BLOCKING-1:** Phase 3 env-setup was reading the wrong stream and wrong file. `kage serve` prints the port and bearer token to **stdout**, not stderr — the runbook redirected stdout away and grepped stderr, so `KAGE_PORT` was never set and the script's own abort fired immediately. Token also isn't in `~/.kage/state.json` (that file only holds `identity`/`project`) — it's in `~/.kage/config.json`. Both fixed below.
> **BLOCKING-2:** `kage queue list` doesn't exist as a top-level command — only `kage librarian queue` and `kage calendar queue` are registered. P16 fixed to use `kage librarian queue`.
> **HIGH-3:** P8's grep scope missed `cli.py`'s `_post_json` (hardcoded 120s timeout at cli.py:389) — the most likely root cause given the "third retry sometimes works" symptom. Added `cli.py` to scope.
> **HIGH-4:** P8 live's test payload used `"model":"local"`, an unrecognized destination that only happens to resolve to Ollama by accident of current config. Changed to explicit `"model":"ollama"` to guarantee no accidental cloud-provider spend during a diagnosis-only phase.
> **HIGH-5:** P7(a)'s grep targeted `cli.py`, but `ARM_KEYWORDS` and the match logic live in `arms.py`. Fixed. (Reviewer ran the live probe directly — arm *detection* already works for the tested phrasing, so #7's failure is downstream of (a); kept all four candidates since the other three are still unconfirmed.)
> **MED:** H4's queue-location claim corrected to state plainly that both `approval_queue`/`staging_queue` live in `~/.kage/indexes/kage.db` — the "probe both" hedge is kept as a defensive fallback only.
> **MED:** P12 premise corrected — a static thinking-indicator (`addThinkingTurn`) already exists in cockpit.html; reframed from "confirm absence" to "confirm non-animated / disconnected from streaming."
> **MED:** Phase 0 gets a second legacy-path decoy note — `~/.kage/indexes/chroma/` (stale) sits next to the real, live `~/.kage/chroma/`.
> **MED:** the model tool-support control curl (previously gated in Phase 4) pulled forward into Phase 3 — it's read-only and P4 live needs it as a control to distinguish "model can't call tools" from "wiring bug."
> **MED:** live-phase `sqlite3` CLI probes now set `-cmd ".timeout 5000"` since the app's own `busy_timeout` is per-connection and isn't inherited by the CLI tool.
> **LOW:** P15 gets a note that `calendar_arm.scpt` ignores its date argument entirely (no `on run argv` handler) — don't misread results as date-parameterized.

---

## Why this is a separate cycle

The 48-hour live test surfaced 16 problems. Fixing them blind would spawn 16 tiny PRs and miss shared root causes. This cycle is the diagnostic pass that produces a fix ordering + root-cause clusters. Actual fixes get their own numbered cycles (48+) once the surface is known.

**Cluster hypothesis (revised v2):** #5 (Cycle-36 knowledge cap) and #14 (index drift 215/217) likely resolve together with one `kage reindex`. **#13 (Scout 0 cards) is a *separate* parser bug** — reindex won't touch it (Scout parses its own report file, not the index). Treat #13 as an independent diagnosis.

---

## The 16 problems (reference)

| # | Group | Problem |
|---|---|---|
| 1 | B UX | Raw markdown rendering (`**` shown literally) |
| 2 | B UX | Shift+Enter submits instead of newline |
| 3 | C gap | Chat has no local file access |
| 4 | C gap | Agent mode gives instructions, not execution |
| 5 | A infra | Knowledge capped at Cycle 36 |
| 6 | C gap | Scout/Librarian/Monitor not invokable from cockpit |
| 7 | C gap | Arms not callable from cockpit chat |
| 8 | A infra | 502s on complex/long queries |
| 9 | B UX | Identity switch keeps prior thread visible |
| 10 | B UX | Model limits SESS/WK tab cropped |
| 11 | B UX | Formulaic phrasing ("From my knowledge…") |
| 12 | B UX | No thinking/processing indicator |
| 13 | A infra | Scout 0 cards (header drift?) |
| 14 | A infra | Index drift 215 files / 217 rows |
| 15 | A infra | Calendar arm unreachable |
| 16 | A infra | Monitor & Librarian untested end-to-end |

---

## Phase 0 — Ground truth snapshot (5 min, no changes)

Baseline the current state so later probes can be compared against a fixed point.

**Assertion first — abort if the DB isn't where we expect it:**
```bash
KAGE_DB=~/.kage/indexes/kage.db
test -s "$KAGE_DB" || { echo "ABORT: $KAGE_DB missing or empty"; exit 1; }
# Also confirm the legacy path issue that poisoned the v1 plan:
[ -s ~/.kage/kage.db ] && echo "NOTE: ~/.kage/kage.db exists non-empty (unexpected — investigate)"
```

**Baseline capture:**
```bash
git status; git log --oneline -5
kage doctor > /tmp/kage-doctor-before.txt
kage status  > /tmp/kage-status-before.txt

# Filesystem counts
find ~/.kage/memory -name '*.md' 2>/dev/null | wc -l
ls ~/.kage/memory 2>/dev/null | head -5   # confirm structure (UUID-named files, per schema)

# DB counts — correct schema (memories table, content_path column)
sqlite3 "$KAGE_DB" ".tables"
sqlite3 "$KAGE_DB" "SELECT COUNT(*) FROM memories;"
sqlite3 "$KAGE_DB" "SELECT COUNT(*) FROM session_turns;"
sqlite3 "$KAGE_DB" "SELECT COUNT(*) FROM memory_identities;"
# Queue tables — cold review pass 2 confirmed both live in indexes/kage.db (state/queue.db
# does not exist). Kept as a fallback loop only in case that changes.
for DB in ~/.kage/indexes/kage.db ~/.kage/state/queue.db; do
  [ -s "$DB" ] || continue
  echo "=== $DB ==="
  sqlite3 -cmd ".timeout 5000" "$DB" "SELECT COUNT(*) FROM approval_queue;" 2>/dev/null | sed 's/^/  approval_queue: /'
  sqlite3 -cmd ".timeout 5000" "$DB" "SELECT COUNT(*) FROM staging_queue;"  2>/dev/null | sed 's/^/  staging_queue:  /'
done

# Correct paths for state + queue + scout
ls ~/.kage/state/ 2>/dev/null
ls ~/.kage/scout/*.md 2>/dev/null | tail -5     # reports live directly under ~/.kage/scout/
ls ~/.kage/monitor/  2>/dev/null | tail -5
tail -100 ~/.kage/audit.jsonl > /tmp/kage-audit-before.txt

# Second legacy-path decoy (cold review pass 2) — same shape as the 0-byte ~/.kage/kage.db
# trap already flagged above. ~/.kage/indexes/chroma/ is a stale leftover; the real, live
# Chroma vector store is ~/.kage/chroma/ (CHROMA_DIR = KAGE_HOME/"chroma" in cli.py:79).
ls -la ~/.kage/indexes/chroma 2>/dev/null && echo "NOTE: this is STALE — real store is ~/.kage/chroma/"
ls -la ~/.kage/chroma 2>/dev/null
```

**Deliverable:** `/tmp/phase0-baseline.md` — one-page summary of counts + working tree state. Everything after Phase 0 is compared to this.

---

## Phase 1 — Static probes (grep + code read, no live server, no changes)

Half of the 16 problems can be answered by reading code. Do these first.

### P1 — Markdown rendering
```bash
grep -n 'innerHTML\|marked\|DOMPurify\|renderMarkdown\|textContent' src/kage/static/cockpit.html
```
Then, Phase-3 addendum (live): open cockpit in browser, send a prompt that will return markdown (e.g. "list 3 bullet points"), open DevTools > Elements, and inspect the assistant-message node. Check whether `**foo**` sits in the DOM as raw text or as `<strong>foo</strong>`.
**Decides:** static grep tells us whether a renderer is imported. Live DOM inspect distinguishes "no renderer at all" from "renderer imported but not applied to the assistant role."
**Fix surface:** frontend only.

### P2 — Shift+Enter
```bash
grep -n 'keydown\|Enter\|shiftKey\|isComposing' src/kage/static/cockpit.html
```
**Decides:** does the composer keydown handler check `e.shiftKey`? Standard pattern is `if (e.key==='Enter' && !e.shiftKey) submit();`.
**Fix surface:** frontend only, likely 1 line.

### P7 — Arms not invoked in cockpit chat (hypothesis rewritten v2, grep target fixed v3)
**Cold-review pass 1 finding:** `engine.answer_once` line 46 **already calls** `_cli._detect_arms` + `_cli._call_arm`. Arms ARE wired in the cockpit chat path. The v1 hypothesis ("design gap") was wrong. The real bug is elsewhere. Probe the four candidate failure modes:

**Cold-review pass 2 finding:** candidate (a)'s grep targeted the wrong file — `cli._detect_arms` is a one-line delegator; the real `ARM_KEYWORDS` dict and match logic live in `arms.py`. Also: the reviewer ran the live probe directly and confirmed detection already returns `['browser']` for the tested phrasing — so (a) is likely NOT the failure mode, but keep it in the probe set since it isn't proven false for every phrasing, and (b)/(c)/(d) remain fully open.

```bash
# (a) Does the detector match the natural-language phrasing the user tried?
grep -n 'def _detect_arms\|ARM_KEYWORDS\|arm_patterns\|_ARM_' src/kage/arms.py | head -20
grep -n 'def _detect_arms' src/kage/cli.py   # confirm it's just a delegator to arms.py

# (b) Does the caller actually pass detector output to the model context?
grep -n '_detect_arms\|_call_arm\|arm_context\|arm_output' src/kage/engine.py

# (c) Does the egress gate strip arm output before the model sees it?
grep -n 'two_pass_gate\|neutralize\|sanitize' src/kage/engine.py | head -10

# (d) Does the cockpit frontend surface arm invocation to the user?
grep -n 'arm_names\|arm_output\|arm-' src/kage/static/cockpit.html
```
**Decides:** which of (a)/(b)/(c)/(d) is the failure. Confirmed at Phase 3 P7-live via `audit.jsonl` `arm_call` events during a live prompt.
**Fix surface:** depends on which candidate — could be detector regex (a), engine wiring (b), gate config (c), or frontend rendering (d). Do NOT conclude "P7 = design gap" without eliminating all four.

### P6 — Scout/Librarian/Monitor not invokable
```bash
grep -n 'do_POST\|do_GET\|self.path ==\|/v1/\|/kage/' src/kage/serve.py
grep -n '^def \|^async def ' src/kage/webapi.py
```
**Decides:** enumerate every endpoint the server exposes. Confirm whether there is any Scout/Librarian/Monitor trigger endpoint. Cross-reference with cockpit.html to see if any button targets one.
**Fix surface:** serve.py + webapi.py + cockpit.html — new endpoints + UI.

### P4 — Agent gives instructions
```bash
grep -n '_AGENT_SYSTEM\|_BASH_TOOL\|tool_calls\|tools=' src/kage/engine.py
```
Read `_AGENT_SYSTEM` verbatim. Confirm the model used for the agent endpoint (same as chat? different?) and whether Ollama's `/api/chat` is called with `tools=[_BASH_TOOL]`.
**Decides:** three possible failure modes — (a) model not receiving tools param, (b) model receiving but not emitting tool_calls, (c) receiving and emitting but serve.py drops them. Each has a different fix.
**Fix surface:** likely engine.py `run_agent` call to Ollama.

### P11 — Formulaic phrasing
```bash
grep -n 'system\|role.*system\|"You are"\|"From my knowledge"\|"Based on"' src/kage/engine.py
```
Read the system prompt verbatim. Note whether cloud providers get the same system prompt or a different one.
**Decides:** is the opener forced by prompt (deterministic — remove the phrase) or a model habit (probabilistic — need explicit "do not open with…" instruction).
**Fix surface:** engine.py system prompt, 1 constant.

### P12 — Thinking indicator (premise corrected v3)
**Cold-review pass 2 finding:** the v2 premise ("confirm absence") is stale — a static thinking-state implementation already exists in cockpit.html (`addThinkingTurn()` / `replaceThinking()`, lines ~2283–2330): a "…" bubble shown on send. It is not absent, just non-animated and disconnected from `reasoning_content` (which `_stream_response` supports server-side but the cockpit chat path never triggers, since it doesn't send `stream:true`). Reframe the probe:
```bash
grep -n 'addThinkingTurn\|replaceThinking\|thinking\|reasoning_content\|stream.*true' src/kage/static/cockpit.html
```
**Decides:** confirm the existing indicator is static/non-animated and never receives live "thinking" tokens. Check whether switching the cockpit chat call to `stream:true` would let it hook `reasoning_content` for a genuine live indicator, vs needing a separate polling/animation mechanism.
**Fix surface:** frontend only, plus possibly the fetch call's `stream` flag. Cheap.

### P9 — Identity isolation
```bash
grep -n 'identity\|history\|thread\|conversation\|localStorage\|sessionStorage' src/kage/static/cockpit.html
grep -n 'session_turns\|session_id\|identity' src/kage/engine.py src/kage/serve.py
```
**Decides:** where is chat history stored? Frontend localStorage keyed by what? Backend `session_turns` keyed by what? Both need to be identity-scoped for isolation to work.
**Fix surface:** could be frontend-only OR backend session model — probe answers which.

### P10 — SESS/WK tab cropped
Load cockpit in browser. Screenshot the model-limits panel. Inspect the SESS/WK tab element (DOM inspector). Read the CSS around it.
**Decides:** pure CSS. Probably `overflow:hidden` or a flex-shrink issue.
**Fix surface:** cockpit.html CSS, minutes to fix.

### P13 — Scout header drift
```bash
grep -n '_parse_report\|deposit_parse\|Tier 1\|Tier 2\|^##\|scout_deposit' src/kage/scout.py
ls -t ~/.kage/scout/*.md | head -3    # reports live directly under ~/.kage/scout/, not reports/
```
Read the parser's expected headers. Read the last non-empty report. Diff them — the header format the parser expects vs what the report actually writes.
**Decides:** direct diff answers what changed. Cycle 30.3 already added a fail-loud audit event for this exact case (`scout_deposit_empty`), so `audit.jsonl` will confirm it fired.
**Fix surface:** scout.py parser OR the Scout prompt that generates the report — pick the one that's changed.

**Phase 1 deliverable:** annotated table — one row per probe (P1, P2, P4, P6, P7, P9, P10, P11, P12, P13), columns: `answer`, `hypothesis`, `fix surface`, `blocking?`. Chirag reviews before Phase 2.

---

## Phase 2 — CLI diagnostic probes (state-reading, no writes, no server)

Everything read-only. No `reindex`, no `resume`, no writes.

### P5 + P14 — Cluster probe (Cycle-36 cap + index drift)
```bash
KAGE_DB=~/.kage/indexes/kage.db
kage doctor
ls docs/cycle-*.md | wc -l                                 # source count in repo docs
find ~/.kage/memory -name '*.md' | wc -l                   # source count in kage memory (UUID-named)
sqlite3 "$KAGE_DB" "SELECT COUNT(*) FROM memories;"
sqlite3 "$KAGE_DB" "SELECT COUNT(*) FROM memories WHERE content_path LIKE '%cycle-4%';"
# Note: memory files under ~/.kage/memory are UUID-named, so filtering DB rows by 'docs/'
# is only meaningful when a doc was explicitly imported. Cross-reference with `git log` +
# `kage import` audit events to confirm which docs are supposed to be indexed.
```
Then, without executing it, **read** `src/kage/cli.py::reindex` (search for `def reindex\|_reindex_force` — cold review noted lines ~751–897) to see what it would do — does it drop + rebuild, or additive? Would running it lose anything? Also read what other stores it touches (Chroma vectors, warm cache).

**Decides:** confirms the drift. Confirms Cycles 37–46 are absent from index. Read of reindex tells us whether Phase 5's `kage reindex` is safe to run AND what needs backing up beyond the SQLite DB.

### P15 — Calendar arm
```bash
kage doctor 2>&1 | grep -i calendar
cat ~/.kage/calendar_arm.scpt 2>/dev/null | head -30
osascript ~/.kage/calendar_arm.scpt list 2026-08-01 2>&1 | head -20
```
**Decides:** if osascript works but `kage doctor` says arm fails → arm-side bug. If osascript itself fails → macOS 27 broke Calendar.app control (per memory, icalbuddy already broke once on 25).
**Cold-review pass 2 note:** `calendar_arm.scpt` has no `on run argv` handler — the `list 2026-08-01` date argument is silently ignored; the script hardcodes "today + tomorrow" regardless of what's passed. Don't misread a passing/failing result as date-parameterized — it always runs against the real current date.

### P16 — Monitor + Librarian
```bash
KAGE_DB=~/.kage/indexes/kage.db
kage monitor status
kage monitor last 2>&1 | head -30
ls -lt ~/.kage/monitor/ 2>/dev/null | head -5              # digest files: YYYY-MM-DD.md
stat -f %Sm ~/.kage/monitor/$(date +%Y-%m-%d).md 2>/dev/null # freshness of today's digest
# NOTE: there is no top-level `kage queue` command (cold review pass 2 — this errored in v2).
# The real CLI surface is `kage librarian queue`.
kage librarian queue 2>&1 | head -20
# Queue tables confirmed in ~/.kage/indexes/kage.db (approval_queue, staging_queue):
sqlite3 -cmd ".timeout 5000" ~/.kage/indexes/kage.db \
  "SELECT id, kind, created_at FROM approval_queue ORDER BY created_at DESC LIMIT 10;" 2>/dev/null
tail -50 ~/.kage/audit.jsonl | grep -E 'monitor|librarian|scout'
```
**Decides:** are the daemons even running? Anything in the queue? When was the last observation? Last digest? Answers "untested" → "here's the last thing they did."

### P8 — 502 hypothesis (read only)
Cold-review pass 1 finding: there is **no `_handle_chat` symbol**. Chat is inline in `do_POST` around serve.py:186, streamed via `_stream_response`. Cold-review pass 2 finding: the v2 grep scope was still too narrow — it misses `cli.py`'s `_post_json` (hardcoded 120s timeout at cli.py:389), which the non-streaming chat path calls into and which matches the "third retry sometimes works" symptom exactly. `cli.py` added to scope.
```bash
grep -n 'do_POST\|/v1/chat/completions\|/v1/agent\|_stream_response\|502\|send_error' src/kage/serve.py
grep -n 'ollama_num_ctx\|OLLAMA_TIMEOUT\|timeout=' src/kage/engine.py src/kage/serve.py
grep -n '_post_json\|def _answer\|timeout' src/kage/cli.py | head -20
```
Read the `do_POST` chat branch AND `_stream_response` end-to-end. Also read `cli.py::_post_json` and `_answer` — trace the call chain from the cockpit chat path down to whatever HTTP call actually hits Ollama, and note every timeout value on that chain. Look for: unhandled exceptions that fall through to a 502, Ollama timeout config, request body size limits, num_ctx truncation, and whether the streaming path can surface a mid-stream error as 502.
**Decides:** narrows where Phase 4 instrumentation goes if Phase 3 live probe doesn't produce a clear trace.

**Phase 2 deliverable:** table for P5, P14, P15, P16, P8 with actual counts and outputs. Chirag reviews. Explicit go/no-go before Phase 3.

---

## Phase 3 — Live reproduction (needs `kage serve` running)

Bring up the server. Keep two panes open: `tail -f /tmp/serve.log` and `tail -f ~/.kage/audit.jsonl`.

**Env setup (must run before any Phase-3 probe):**

Cold review pass 2 caught this whole block broken on both axes in v2: `kage serve` prints the port line and the bearer-token line via plain `print()` to **stdout**, not stderr — so redirecting stdout to `serve.out` and grepping `serve.log` (stderr) for the port found nothing. The token also isn't in `state.json` — it's in `config.json`. Fixed:

```bash
# Start server, capture BOTH streams (port + token print to stdout)
kage serve > /tmp/serve.out 2> /tmp/serve.log &
SERVE_PID=$!
sleep 2
# Discover the actual port kage bound to — grep stdout (serve.out), not stderr
export KAGE_PORT=$(grep -Eo 'http://127.0.0.1:[0-9]+' /tmp/serve.out | head -1 | grep -Eo '[0-9]+$')
[ -z "$KAGE_PORT" ] && { echo "ABORT: could not discover kage serve port — check /tmp/serve.out and /tmp/serve.log"; kill $SERVE_PID; exit 1; }
# Token lives in config.json, not state.json (state.json only holds identity/project)
export KAGE_TOKEN=$(python3 -c "import json,os; c=json.load(open(os.path.expanduser('~/.kage/config.json'))); print(c.get('serve_token',''))" 2>/dev/null)
[ -z "$KAGE_TOKEN" ] && { echo "ABORT: could not find serve_token in ~/.kage/config.json"; kill $SERVE_PID; exit 1; }
# Confirm alive
curl -s "http://127.0.0.1:$KAGE_PORT/v1/models" -H "Authorization: Bearer $KAGE_TOKEN" | head -50

# Read-only control test (pulled forward from Phase 4 — no gate needed, distinguishes
# "model can't call tools" from "wiring bug" for P4 live below).
# Confirm the actual agent-endpoint model name first (do not assume qwen3:14b):
grep -n 'model.*=\|AGENT_MODEL\|OLLAMA_MODEL' src/kage/engine.py | head -10
AGENT_MODEL="<paste the model name found above>"
curl -s http://127.0.0.1:11434/api/chat -H "Content-Type: application/json" -d "{
  \"model\": \"$AGENT_MODEL\",
  \"messages\": [{\"role\":\"user\",\"content\":\"list files in /tmp\"}],
  \"tools\": [{\"type\":\"function\",\"function\":{\"name\":\"bash\",\"description\":\"run a shell command\",\"parameters\":{\"type\":\"object\",\"properties\":{\"command\":{\"type\":\"string\"}},\"required\":[\"command\"]}}}],
  \"stream\": false
}" | python3 -m json.tool
```
Every `curl` below uses `$KAGE_PORT` and `$KAGE_TOKEN` — do not hardcode. Live-phase `sqlite3` invocations should add `-cmd ".timeout 5000"` since the app's own `PRAGMA busy_timeout=5000` is per-connection and not inherited by the CLI tool against a running `kage serve`.

**Teardown at end of Phase 3:** `kill $SERVE_PID`.

### P3 — Chat file access
In cockpit: `"Read the file at /Users/mokashi/Projects/kage/README.md and quote its first paragraph."`
**Capture:** exact response text. Does it refuse, fabricate, or actually cite?
**Decides:** if it fabricates → hallucination risk. If it refuses cleanly → design as intended. If it partially cites (matching an indexed chunk) → RAG-only, no true file access. Baseline for whether "file access" is a bug or a spec gap.

### P4 live — Agent gives instructions
Toggle agent ON. Send: `"Run 'ls /tmp' and tell me what's there."`
**Capture:** full JSON response from `/v1/agent` (open browser devtools Network tab). Note `steps[]`, `answer`, `step_count`.
**Then repeat via curl direct** to `/v1/agent` — isolate frontend vs backend:
```bash
curl -X POST http://127.0.0.1:$KAGE_PORT/v1/agent \
  -H "Authorization: Bearer $KAGE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"task":"Run ls /tmp and tell me what is there"}'
```
**Decides:** `steps` empty + text-only answer → model isn't emitting tool_calls (fix in engine.py). `steps` populated but frontend shows instructions → frontend isn't rendering the steps (fix in cockpit.html).

### P8 live — 502s
Progressive payload probe. Curl `/v1/chat/completions` with body sizes: 1KB, 10KB, 50KB, 100KB, 500KB. 3 reps per size. Note the first size where 502 appears.

**Cold-review pass 2 fix:** the payload used `"model":"local"`, which is not a destination `_resolve_chat_destination` recognizes — it only happened to fall through to Ollama by accident of current config (nothing named `local` is special-cased; it'd silently take `default_destination`). Use explicit `"model":"ollama"` so this diagnosis-only phase can't accidentally hit a paid cloud provider and spend money/tokens.
```bash
for size in 1 10 50 100 500; do
  python3 -c "import json,sys; print(json.dumps({'model':'ollama','messages':[{'role':'user','content':'x'*$size*1000}]}))" \
    > /tmp/payload-${size}k.json
  for i in 1 2 3; do
    echo "=== ${size}KB attempt $i ==="
    curl -s -o /tmp/resp.txt -w "%{http_code} %{time_total}s\n" \
      -X POST http://127.0.0.1:$KAGE_PORT/v1/chat/completions \
      -H "Authorization: Bearer $KAGE_TOKEN" \
      -H "Content-Type: application/json" \
      -d @/tmp/payload-${size}k.json
  done
done
```
For each 502, grep `/tmp/serve.log` for stack trace. If no trace → serve silently 502s (needs Phase 4 instrumentation).
**Decides:** size threshold, whether it's Ollama timeout vs serve crash vs body limit.

### P9 live — Identity isolation
1. Send 2 messages under identity `personal`.
2. Switch to `school` via identity switcher.
3. Observe: does the transcript pane clear? What does DevTools > Application > Local Storage show?
4. Send 1 message under `school`.
5. Switch back to `personal`. Do the original 2 messages reappear?
6. Check backend session ownership by identity — identity lives on `sessions`, NOT on `session_turns`, so we JOIN:
   ```bash
   sqlite3 ~/.kage/indexes/kage.db \
     "SELECT s.identity, COUNT(*) FROM session_turns t JOIN sessions s USING(session_id) GROUP BY s.identity;"
   ```
**Decides:** frontend-only fix (storage key by identity) vs backend session model change. If the JOIN shows both identities' turns commingled under one session_id, the bug is at the session-creation layer (not tagging by identity). If turns are properly split by identity in the DB but the frontend shows the wrong thread → frontend storage-key bug.

### P7 live — Arms from cockpit
**Reminder (v2):** arms ARE wired in `engine.answer_once` (line 46). This probe hunts which of P7's (a)/(b)/(c)/(d) failure modes is real.

Two prompts back-to-back in chat:
- `"Use the browser arm to fetch example.com and give me the H1 tag."`
- `"Use the websearch arm to search for 'kage personal AI Chirag Mokashi'."`

**Capture:**
1. Response text — does it describe the arm, refuse, or invoke and return results?
2. `tail -20 ~/.kage/audit.jsonl` immediately after each prompt — look for `arm_call` / `arm_detected` / `arm_output` events.
3. Direct detector probe (isolates candidate a):
   ```bash
   python3 -c "from kage import cli; print(cli._detect_arms('use browser arm to fetch example.com', 'personal'))"
   python3 -c "from kage import cli; print(cli._detect_arms('use websearch arm to search for kage', 'personal'))"
   ```

**Decides:**
- Detector returns `[]` for both → candidate (a) confirmed (regex/keyword miss). Fix in `cli._detect_arms`.
- Detector returns arm names but no `arm_call` event in audit → candidate (b) or (c) — `engine.answer_once` isn't calling `_call_arm`, or gate is stripping output. Read engine.py:46 context to distinguish.
- `arm_call` event fires but frontend shows only description → candidate (d), cockpit isn't surfacing arm output.

### P11 live — Phrasing
Send 5 varied prompts (question / imperative / short / long / code-request) across 2 providers (local Qwen3, one cloud e.g. openrouter-reason). Count "From my knowledge" / "Based on the context" openers out of 10.
**Decides:** if all 10 open the same way → deterministic (system prompt). If mixed → probabilistic (need explicit prompt rule).

### P12 live — Thinking indicator
Send a slow prompt. Screen-record from click to first token. Confirm absence of any indicator.
**Decides:** baseline. Note where in the DOM the indicator should attach.

**Phase 3 deliverable:** completed table for P3, P4 live, P8 live, P9 live, P7 live, P11 live, P12 live. Cross-reference with Phase 1 static findings — do the live behaviors match the static hypotheses?

---

## Phase 4 — Instrumentation additions (7-step gate, plan-only in this doc)

Only add if Phases 1–3 leave gaps. Each needs cloud plan → local write → cloud review → cloud plan tests → local write tests → cloud review → local run.

- **502 tracer:** wrap the chat branch inside `serve.do_POST` (around line 186) AND `_stream_response` (both sync setup and async `_run`) in try/except that logs full traceback + request byte size + prompt token estimate + Ollama HTTP status. Log to `/tmp/serve.log`. There is no `_handle_chat` seam to wrap — this is inline, so instrumentation lives at the two touch points.
- **Agent tool_calls tracer:** in `engine.run_agent`, before returning, log the raw Ollama response body (masked via existing gate) so we can see `tool_calls` field state (missing/null/empty-list/malformed).
- **Model tools-support probe:** direct curl to Ollama `/api/chat` with the exact `_BASH_TOOL` schema — confirm the local model supports the `tools` parameter at all. Some Qwen3 quants don't emit function calls reliably.

Each becomes a candidate sub-cycle (47a/b/c) after Phase 3 finishes.

---

## Phase 5 — Destructive / state-changing (last resort, separate approval)

**Do not run without explicit approval per probe.**

- `kage reindex` — likely fixes P5+P14 (NOT P13 — that's a parser bug). **Full pre-run backup** (Phase 2 must confirm this list matches what `_reindex_force` actually touches):
  ```bash
  BAK=~/.kage/backup-$(date +%Y%m%d-%H%M%S)
  mkdir -p "$BAK"
  cp -R ~/.kage/indexes "$BAK/"           # SQLite: memories, sessions, session_turns, queue tables
  cp -R ~/.kage/chroma  "$BAK/"           # vector store — reindex rebuilds this
  cp    ~/.kage/state/warm.json "$BAK/" 2>/dev/null || true   # warm cache; may be invalidated
  echo "backup at $BAK"
  ```
- `kage monitor resume` — only if Phase 2 P16 shows monitor is paused.
- Calendar arm re-registration — only if Phase 2 P15 confirms the arm is stale.

---

## Handoff format — what Sonnet reports back after each phase

Per phase, Sonnet writes to `/tmp/phase-N-findings.md`:
1. Filled probe table (one row per probe).
2. Root-cause hypothesis per problem.
3. Fix surface (file:line).
4. Estimated LOC / cycle scope.
5. Any surprises (bugs worse or better than surface description).

Then **pause and wait for Chirag's review** before the next phase.

After all phases:
- Root-cause clusters (which of 16 collapse into shared fixes).
- Fix ordering recommendation.
- Proposed cycle numbers for follow-on fix work (48+).

---

## Non-goals

- No fixes in this cycle. Diagnosis only.
- No cold review needed on this doc — it's a runbook, not architecture. (One cold-review pass optional before Phase 3 if Chirag wants an independent read on the 502 hypothesis.)
- No push to origin/main — Kaggle freeze still in force. *(Superseded: results came in 2026-08-02, kage was not selected, and this cycle shipped as `26f46cb` and reached `origin/main` the same day.)*
