# Cycle 32 · Slice 3 — Streaming + Thinking Narration (the "alive" feel)

*Status: **PITCH — v3, 2 cold reviews (both APPROVE-WITH-EDITS).** Review 1 (pitch): 4 edits. Review 2 (code, after implementation): found 2 of those 4 edits were only in the pitch text, NOT the code — a BLOCKER (mid-stream error hang on the cloud/retrieval path) + the unshared ollama payload / lost context-window audit. BOTH fixed 2026-07-11 (serve `_stream_response` now emits interrupt+[DONE] on any error; `cli._ollama_chat_payload` shared by `_answer` + `_stream_local`, audit restored). 935 tests green. Author: cloud (opus). Streaming tests still to write/run; not committed.*
*Parent: [cycle-32-chat-face.md](cycle-32-chat-face.md). This builds Slice 3 (partially) — the streaming + self-narration half. Rich HITL modals split to Slice 3b.*
*Target: v0.32.0-slice3. Date: 2026-07-10.*

---

## Problem

Slice 1 shipped the pipe: you talk to kage in Open WebUI, it answers. But the answer arrives as **one static blob after a pause** — no live typing, no visible "thinking," no sense that anything is happening. Chirag's reaction on first use: *"It's just a normal blob. Not even showing thinking or cooking… not really what I expected."*

That's **by design** — Slice 1 was explicitly non-streaming. The missing "alive" feel is exactly what this slice adds:

1. **Streaming** — tokens appear as they're generated, not all-at-once.
2. **Thinking blocks** — Qwen3's reasoning renders as a collapsible "Thought for Ns" block (the same mechanism Claude's UI uses), via OpenAI's `reasoning_content`.

Both are things Open WebUI already renders natively (verified live via the browser arm: it renders `reasoning_content` as a thinking block and streams `delta` chunks token-by-token). The gap is entirely in **kage's endpoint**, which today buffers and returns one dict. No new UI, no OWUI plugin — just teach the endpoint to stream.

## Appetite

Small, high-visual-payoff slice. The hard part is **not** the streaming plumbing (stdlib SSE is ~20 lines) — it's making streaming **safe** against the privacy gate. That single interaction gets the care; everything else is mechanical.

## The core security problem (why this slice needs a cold review)

The Cycle-23 gate masks real PII → `[PLACEHOLDER_N]` before cloud dispatch, then `restore()` swaps the real value back **into the final answer string**. `restore()` is a whole-string operation: it needs the *complete* answer to reliably find-and-replace `[PLACEHOLDER_N]`.

**Streaming breaks this if done naïvely.** If we forward cloud tokens live, a chunk boundary can split a placeholder — `[PLACEH` in one chunk, `OLDER_1]` in the next — and `restore()` (which runs per-chunk) never matches it. The masked placeholder, or worse a *partially-restored fragment*, leaks to the client in cleartext-adjacent form. This re-opens the exact leak Cycle 21/23 closed.

**The resolution — asymmetric streaming, keyed on whether the gate ran:**

```
   destination == "ollama"  (LOCAL)   →  gate NEVER runs (no masking at all)
                                          →  stream tokens LIVE, zero placeholder risk
                                          →  this is Chirag's default path — full live feel

   destination != "ollama"  (CLOUD)   →  gate runs (mask → answer → restore)
                                          →  BUFFER the full answer, restore ONCE on the
                                             complete string (exactly as Slice 1 does today),
                                             THEN emit the restored answer as SSE chunks
                                          →  visually "streams" but is really buffer-then-replay;
                                             restore() always sees the whole string → no split leak
```

The invariant, stated once: **a token is only ever streamed live if it never passed through the mask.** Local never masks → always safe to stream live. Cloud always masks → never streamed live; it is restored whole, then chunked for display. There is no code path where a chunk containing an un-restored `[PLACEHOLDER]` reaches the client. The build's cold review must confirm this holds at every `yield`.

**Cold-review edit #1 (load-bearing):** the live-vs-buffer decision must NOT be a second `destination == "ollama"` string compare in `answer_stream` — that's a *proxy* for "was masked" that can silently diverge from the actual gate guard if a backend name or the guard ever changes. Instead, `_prepare(...)` (below) returns an explicit **`masked: bool`** (True iff the gate ran on this request), and `answer_stream` streams live **iff `not masked`**. The streaming decision and the masking decision then read the *same* value and cannot disagree.

*(Ceiling — `ponytail:`): true live cloud streaming (restore-aware incremental replacement with a placeholder-boundary buffer) is deferred. The buffer-then-chunk approach means cloud answers still have the Slice-1 latency-then-appear feel; only local is truly live. This is the correct trade for now — Chirag's default is local, and it removes the entire class of split-placeholder bugs. Upgrade path: a streaming restorer that holds back any tail matching a partial `[…` until the token completes.)*

## The shape

### New: `engine.answer_stream(...)` — an async generator

Slice 1's `engine.answer_once(...) -> dict` stays **untouched** (MCP/non-streaming callers keep using it). Slice 3 adds a sibling:

```
async def answer_stream(question, history, identity, project, cfg, destination)
    -> async iterator of {"type": "reasoning" | "content", "delta": str}
```

- **Shared front half (identical to `answer_once`):** retrieve → disclosure-gate (cloud only) → build context → read-arms + `guard.neutralize` → warm bar. *(Refactor note for the build: factor the shared retrieve→context→arms prologue into one helper `_prepare(...)` that both `answer_once` and `answer_stream` call, so the gate/arms logic lives in ONE place, not two copies — a second copy is exactly the divergence risk the invariant-enumeration rule warns about.)*
- **Local branch (`not masked`):** call ollama `/api/chat` with `"stream": true`. **Cold-review edit #2:** the payload MUST reuse `_answer`'s exact construction (cli.py:421-438) — same system prompt, `options.num_ctx` + `num_predict` from `budget` (else generation is unbounded), and `think` key — factored into a shared helper so the streaming reader and `_answer` can't diverge. Read the NDJSON response line-by-line (new streaming reader — `http._post_json` is buffered-only, so this is net-new; also preserve `_answer`'s `context_window_filled` audit on `prompt_eval_count`). For each line yield `{"type":"reasoning","delta": msg["thinking"]}` and/or `{"type":"content","delta": msg["content"]}` as present. **No gate, no restore.**
- **Cloud branch (`masked`):** `answer_stream` already ran `_prepare`, so the cloud branch calls **`_finish_buffered(prep, ...)`** directly (NOT `answer_once`, which would re-run `_prepare` and double retrieve/gate/arms) — buffered, gated, restored — then yields its final answer as a **single** `{"type":"content","delta": answer}`. One yield = nothing to split. *(2nd-cold-review fix: earlier pitch text said "call answer_once" — that was wrong; the code correctly calls `_finish_buffered`.)*
- **Cold-review edit #3 (mid-stream errors):** once `200 text/event-stream` headers are sent, the status can't change. If ollama dies mid-stream (`OllamaUnavailable`) or any branch raises after the first chunk, `answer_stream` must yield a final `{"type":"content","delta": "\n\n[kage: stream interrupted — <reason>]"}` and the endpoint must still emit `[DONE]`, never leave the client hanging.

### Endpoint: honor `stream: true`

`serve.py`'s `do_POST` branches on `body.get("stream")`:

- **`stream` falsy** → exactly today's path (`answer_once` → one JSON dict). Unchanged. Non-streaming clients and the golden tests keep working.
- **`stream` truthy** (what OWUI sends) → respond `Content-Type: text/event-stream`. **Cold-review edit #7:** this is hand-written (`send_response(200)` + header + per-chunk `wfile.write` + `wfile.flush()`) — `_send_json` can't be reused (it sets `Content-Length`); `BaseHTTPRequestHandler` is HTTP/1.0 so use connection-close semantics, no chunked encoding. The `_authed()` check at the top of `do_POST` still runs first — the SSE branch is added *after* it, never bypassing auth. Iterate `answer_stream(...)`; for each delta write one OpenAI streaming chunk:
  ```
  data: {"id":"chatcmpl-kage","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"reasoning_content": "..."}}]}\n\n     # for type=="reasoning"
  data: {"id":"chatcmpl-kage","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content": "..."}}]}\n\n              # for type=="content"
  ```
  flush after each; finish with a final `finish_reason:"stop"` chunk + the telemetry footer as a content delta + `data: [DONE]\n\n`.

Single-threaded `HTTPServer` streams fine to one client (OWUI). Concurrency stays deferred to Slice 4.

## The build — one slice, ordered

1. **`_prepare(...)` extraction (mechanical):** pull the shared retrieve→gate→context→arms→warm-bar prologue out of `answer_once` into a helper; `answer_once` calls it and is otherwise unchanged. Run the 935 tests — must stay green (pure refactor).
2. **`engine.answer_stream(...)`:** local live-stream branch (new NDJSON line reader) + cloud buffer-then-single-yield branch.
3. **`serve.py` SSE branch:** `stream:true` → `text/event-stream`, OpenAI chunk format, `reasoning_content` for thinking, footer, `[DONE]`.
4. **Tests** (steps 4-7 of the gate): see below.

## Tests (the security proof)

- **`answer_stream` local yields content+reasoning deltas, never gates** — monkeypatch the ollama reader to emit `thinking` + `content` lines; assert both delta types surface; assert `two_pass_gate` / `_disclosure_gate` are **never called** for `destination="ollama"`.
- **`answer_stream` cloud yields exactly ONE content delta, fully restored (LOAD-BEARING — cold-review edit #4)** — feed a PII note; `assert cloud_content_delta_count == 1` (this is the test that fails the instant someone later makes the cloud path stream token-live); assert the delta contains the **real** value (restored) and no placeholder; assert `runtime.cloud` saw only masked text (reuse `_EchoCloud` from `test_engine.py`).
- **Golden invariant — no placeholder ever streamed** — concatenate every yielded delta; assert no substring matches `\[[A-Z0-9_]+_\d+\]` (cold-review edit #4: regex includes the leading `[`, trailing `]`, and digits in the label — `redact._label` allows `[^A-Z0-9]+`, so `[SHA256_1]` is a valid placeholder the old regex missed).
- **`serve.py` SSE shape** — `stream:true` request returns `text/event-stream`, chunks parse as OpenAI `chat.completion.chunk`, ends with `[DONE]`; `stream:false` still returns the Slice-1 JSON dict (regression guard).

## Non-goals (explicit)

- **No rich HITL modals** (`give_options`/`ask_user`) — that's **Slice 3b**, genuinely new push-HITL plumbing (today every approval blocks on terminal `input()`/`typer.prompt`; a non-terminal channel is separate work). Not here.
- **No arm-call live status via `__event_emitter__`** — needs an OWUI *Filter plugin*, a separate surface. Deferred to 3b. (Arms still *run* in this slice — they're in the shared prologue — they just aren't *narrated* live yet.)
- **No true live cloud streaming** — buffer-then-chunk only (see ceiling above).
- **No concurrency** — single-threaded, Slice 4.

## Security-critical — for the cold review

1. **The asymmetric-streaming invariant** (the whole §"core security problem"): confirm against the real repo that (a) the gate runs only on `destination != "ollama"`, (b) the cloud branch calls `answer_once` and yields its restored output whole, (c) no `yield` on any path can emit an un-restored placeholder. Re-grep `two_pass_gate` / `restore` call sites; confirm `answer_stream` adds no new *ungated* egress.
2. **`_prepare` extraction keeps the gate inside:** the refactor must not move masking out of the cloud path. After extraction, `answer_once`'s egress behavior is byte-identical (the 935 tests + the `test_engine.py` gate tests are the proof).
3. **Endpoint still localhost + token** (unchanged from Slice 1, but the SSE branch must not bypass the auth check).
