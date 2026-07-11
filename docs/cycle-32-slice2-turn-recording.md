# Cycle 32 · Slice 2 — Turn-Recording (make the face's conversations visible to the agents)

*Status: **PITCH — v2, 1 cold review (NEEDS-REWORK → all 3 blockers + 2 should-fixes reworked in; now build-ready).** Author: cloud (opus, planning). Build via the 7-step gate.*
*Parent: [cycle-32-chat-face.md](cycle-32-chat-face.md). Scope narrowed 2026-07-11: **turn-recording only.** Chat-path failover moved to the Fallback thread (it fights streaming — you can't cleanly switch providers mid-stream).*
*Target: v0.32.0-slice2. Date: 2026-07-11.*

---

## Problem

kage's chat face (Slices 1+3) works — you talk to it, it streams, it thinks. But the conversations are **write-nowhere**: the endpoint is stateless (Slice 1 deliberately touched `session.py` zero times). So **Monitor never sees what you discuss.** The face is a mouth with no memory of having spoken.

Slice 2 gives the face **eyes/ears for the agents**: every real chat turn is written to `session_turns` (the same temporary session layer `kage chat` already uses), so **Monitor observes the conversations** (`monitor.py` `read_session_log`). *(Framing corrected per cold review: this does NOT directly feed `kage learn` — `learn` reads `kage-corrections` notes, not `session_turns`; turning conversations into corrections is separate, later work. This slice's payoff is Monitor visibility.)* This is the **"eyes/ears"** half of the face (the cognitive-architecture doc's sensory cortex), and the first step of the C2 memory model: *turns land in `session_turns` (temporary); promotion to permanent memory stays gated (Librarian/`remember`) exactly as before.* No firehose, no bypass — recording ≠ promoting.

## Appetite

Small. The engine stays stateless; **the endpoint owns recording** (matches the parent pitch's history contract: "the endpoint is the sole owner of client-supplied history → engine"). The hard parts are all *correctness* (idempotent de-dup, filtering OWUI's title-gen requests), not volume.

## The correlation key (verified)

OWUI sends stateless full-`messages[]` on every request, so we need a stable per-conversation key. **Verified in the installed OWUI source:** when launched with `ENABLE_FORWARD_USER_INFO_HEADERS=true` (default off — `env.py:878`), OWUI forwards the conversation id as header **`X-OpenWebUI-Chat-Id`** (`env.py:885`). That is the correlation key.

- **The launch changes:** add `ENABLE_FORWARD_USER_INFO_HEADERS=true` to the OWUI `uvx` invocation (documented, not code).
- **kage session id** is derived deterministically: `session_id = f"owui-{chat_id}"`.
- **Fail-safe:** if the header is **absent** (flag off, or a non-OWUI client), **skip recording entirely** — never fabricate a session or hash-derive a fragile key. Log once at info. A missing header must never break answering.

### NEW session-layer helper (cold-review BLOCKER 1+2 — this is NOT a "reuse")

`session._session_create` (session.py:16) **hardcodes `uuid.uuid4()`** — it can neither accept nor return a chosen id, and its bare `INSERT` on the `sessions` PK (store.py:38) would raise `IntegrityError` on turn 2 of every conversation (OWUI resends → repeated create). So the build **adds** a new idempotent helper to `session.py`:

```
def _session_get_or_create(session_id, identity, project, destination) -> None:
    # _session_load(session_id) guard → if absent, INSERT the sessions row with THIS id.
    # (or INSERT OR IGNORE). Deterministic id = f"owui-{chat_id}", set ONCE.
```

This is genuine new session-layer code, not a reuse of `_session_create`. `_session_append` (which already takes `session_id`) is reused unchanged.

## The design

### Where it lives
All in `serve.py`. The engine (`answer_once`/`answer_stream`) is unchanged — it returns the answer/deltas; **serve records**. For streaming, serve **accumulates the `content` deltas** (NOT `reasoning_content` — thinking is not a turn) and records the full answer after `[DONE]`.

### What gets recorded, per request
OWUI resends the whole conversation each turn; we record only the **new exchange**:
1. the user's latest message — `messages[-1]` → a `user` turn
2. the assistant's answer (buffered, or accumulated from the stream) → an `assistant` turn

via the existing `session._session_append(session_id, role, content, note_ids, destination, model, reason, tokens)`.

### Idempotent de-dup (the load-bearing correctness bit)
Because OWUI resends full history — and fires **retries, regenerations, and a separate title-generation request** — naive appending would fill `session_turns` with duplicates and garbage (Monitor/`learn` would ingest noise; the parent pitch's explicit warning).

Two guards, both required:

1. **Skip the user turn if it's already recorded.** Before appending, read the session's last `user` turn; if its content == `messages[-1]["content"]`, this is a resend/regeneration → **don't re-record the user turn.** **Cold-review SHOULD-FIX:** read that last user turn with a **direct unbounded SELECT** (`SELECT content FROM session_turns WHERE session_id=? AND role='user' AND deleted=0 ORDER BY idx DESC LIMIT 1`), NOT via `_session_turns()` — that helper trims to a 4000-token budget (session.py:78) and returns `[]` when the previous (long, cloud) answer alone exceeds it, which would silently defeat de-dup and re-record. (Ceiling — `ponytail:` — a regeneration still appends a *second* assistant turn for the same prompt; acceptable, Monitor sees both. Upgrade: `parent_idx` threading, already a column.)

2. **Drop OWUI task/title-gen requests — filter on MESSAGE SHAPE, not a header (cold-review BLOCKER 3, verified in OWUI source).** OWUI's auto-title / tag / follow-up / query completions carry the **same `X-OpenWebUI-Chat-Id`** (tasks.py sets `chat_id` in metadata, forwarded as the header) and the `task` marker lives only in `metadata`, which OWUI **pops off before dispatch** (openai.py:1127) — so **no `X-OpenWebUI-Task` header ever reaches kage** (`grep` across OWUI returns nothing). The only usable signal is the request body: title-gen arrives as a single `user` message whose content begins `### Task:` and contains `### Chat History:` (config.py:2135), `stream:false`. **The filter keys on that shape** (content starts with `### Task:`). If unfiltered, every auto-title records as a real turn. Recording is gated only — these requests are still answered normally.

### Identity binding
`_session_create(identity="personal", project=None, destination=self.destination)` — **explicit**, matching Slices 1/3. Turns inherit identity/project from the `sessions` row (not per-turn — this is the `observe.py` incident the parent pitch cites: mis-binding at session-create silently mistags every turn). Multi-window identity from the `model` field is **Slice 4**, not here.

### Fields
`note_ids`: the retrieved sources for non-streaming (engine `answer_once` returns `sources`); **`[]` for streamed turns** (the async delta stream doesn't surface sources — acceptable, Monitor needs content, not citations; `ponytail:` upgrade = a final metadata delta). `destination` = `self.destination`; `model` = the provider label; `reason` = None; `tokens` = `len(content)//4`.

## The build — one slice

1. **`session._session_get_or_create(session_id, identity, project, destination)`** — the new idempotent helper (BLOCKER 1+2): `_session_load` guard → INSERT with the chosen id if absent. Real-schema tested.
2. **`serve.py` recording helper** — `_record_turns(chat_id, question, answer, sources)`: no-op if `chat_id` falsy or `question` matches the title-gen shape (`### Task:`); `_session_get_or_create(f"owui-{chat_id}", "personal", None, self.destination)`; de-dup the user turn via the **direct unbounded SELECT**; `_session_append` user + assistant turns. **Wrapped so any DB error is caught + logged, never raised** (the answer already went out).
3. **Wire both paths** — non-stream `do_POST` calls `_record_turns` **after `_send_json`** (response already flushed) with `answer_once`'s `sources`; `_stream_response` **accumulates only the engine's `content` deltas inside `_run()`** (`d["delta"]` where `d["type"]=="content"`) — this naturally **excludes** the serve-level footer `[prov · Nms]` and any interrupt marker (SHOULD-FIX 4) — and calls `_record_turns` after `[DONE]` (sources `[]`).
4. **Read + filter the header** — `do_POST` extracts `X-OpenWebUI-Chat-Id` and passes it through; the `### Task:` shape-filter lives in `_record_turns`.
5. **OWUI launch** — add `ENABLE_FORWARD_USER_INFO_HEADERS=true` (doc/runbook).

## Tests (REAL-SCHEMA rule — mandatory)

Any module executing SQL gets ≥1 test against a real `init_schema()` DB, not a monkeypatched connection (the `observe.py`/`sessions.updated_at` incident). **The existing serve/stream fixtures fake the engine but do NOT set `runtime.store` — the build must extend the fixture to wire a real `Store(tmp_db)` + `init_schema()`** (pattern: `test_cli.py:53`, `test_monitor.py:32`). Tests:

- **records a user+assistant turn** against a real `init_schema()` store; assert 2 rows in `session_turns` with correct role/content/session_id (`owui-<id>`).
- **idempotent session + resend de-dup** — two requests with the same `messages[-1]` and same chat-id → session created **once** (no IntegrityError), user turn recorded **once**.
- **de-dup survives a long prior turn** — seed a >4000-token assistant turn, then resend; assert the direct-SELECT guard still de-dups (would fail if it read via budgeted `_session_turns`).
- **no chat-id → no recording** — request without the header records **zero** turns and still answers.
- **title-gen filtered** — a request whose content starts with `### Task:` records zero turns (still answered).
- **session identity bound at create** — the `sessions` row has `identity="personal"` (guards the observe.py mistag).
- **streaming records accumulated content, NOT the footer** — `fake_answer_stream` yields known content deltas; serve appends `[prov · Nms]`; assert the recorded assistant turn contains the answer and **excludes** `· ms]`.

## Non-goals (explicit)

- **No chat-path failover** — moved to the Fallback thread (streaming can't cleanly re-route mid-stream).
- **No permanent-memory promotion** — turns stay in `session_turns`; promotion is still Librarian/`remember`-gated (unchanged).
- **No multi-window identity** — `"personal"`/`None` only; model-field binding is Slice 4.
- **No sources on streamed turns** — `[]` for now.
- **No `parent_idx`/regeneration threading** — accept the extra assistant turn.

## Security / correctness — for the cold review

1. **De-dup must actually prevent duplicate user turns** on OWUI's resends, or `session_turns` bloats and Monitor/`learn` ingest N-fold noise. Re-verify the guard against a real resend.
2. **Title-gen/task requests must not be recorded as conversation** — verify the filter against a live OWUI title-gen request (don't trust this pitch's guess at the mechanism).
3. **Recording must never break answering** — any DB error in `_record_turns` is caught and logged, not propagated to the response (the answer already streamed/returned).
4. **Identity bound at session-create**, not per-turn (observe.py incident); confirm turns can't be mistagged.
5. **REAL-SCHEMA tests**, not monkeypatched connections.
