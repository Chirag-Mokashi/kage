# Cycle 32 — kage's Face: the Chat Surface

*Status: **SLICE 1 SHIPPED (2026-07-10), v0.32.0-slice1.** `engine.answer_once` (new, endpoint-only helper) + `kage serve` (single-threaded, localhost-only, token-gated `/v1/chat/completions` + `/v1/models`) built via the 7-step gate. `kage_ask`/`chat`/`ask` untouched. 9 new tests (`test_engine.py`, `test_serve.py`) + all 926 pre-existing pass → 935 total. Live end-to-end smoke confirmed: token enforced, local Qwen3 answer round-trips through the endpoint. Slices 2-4 (turn-recording, chat-path failover, streaming/narration/HITL, multi-window/concurrency/multimodal) remain open.*
*Target: v0.32.0. Date: 2026-07-11.*
*Thread 1 of 3 (Chat · Cockpit · Fallback). This pitch is **Chat only.** Cockpit and Fallback are separate pitches.*
*Companion brainstorm state: `memory/project_kage_frontdoor_brainstorm.md`, `docs/cognitive-architecture.md`.*

---

## Problem

kage is **not alive.** Everything is present but silent: the agents (Scout, Librarian, Monitor), the arms, the memory, the router — all exist, but Chirag never talks to kage *directly.* Today the arrow points **Chirag → Claude → kage** (kage is a tool Claude occasionally calls). So kage gets zero real-usage feedback, its agents have nowhere to surface to, and when Claude rate-limits or expires, Chirag is simply blocked.

The fix is to **invert the arrow → Chirag → kage → cloud.** kage becomes the front door you talk to; the clouds (Claude/Gemini/etc.) and the local model become backends it routes to. This starts the **dogfooding flywheel** (you can't feel kage's gaps until you live in it) and ends the "Claude expired, I'm stuck" problem.

**What this is:** a **face** for kage — two-way (mouth + ears) — that makes the *existing* brain reachable and visible. It adds **zero new *intelligence*** (the brain stays kage) — but it is **real new plumbing**: extracting a shared engine, moving the gate inside it, a non-terminal push-HITL channel, and chat-path failover are all net-new (cold-review finding). "Wrap the existing engine" was wrong — the pipeline is inlined 3×; slice 1 extracts **just the `kage_ask` body** into a shared helper and reuses it (chat/ask unification deferred — cold review 3).

**What this is NOT:** not a Claude alternative, not a coding IDE, not a new brain. Positioning: *a personal, local-first, memory-aware **gateway with a face.*** The moat stays the engine (partitioned memory + privacy gate + arms), never the UI.

## Appetite

Phase 1 = "kage alive for Chirag." Reuse a mature chat UI; build only kage's endpoint + a thin plugin layer. Slice 1 should be dogfoolable **this week.** Multi-user/adoption is Phase 2, explicitly out of scope.

## The shape

### Architecture

```
   You  ──talk──►  Open WebUI (PWA)  ──OpenAI /v1/chat/completions──►  kage endpoint
                     (reused renderer)        (localhost only)              │
                                                                           ▼
                                              existing engine: retrieve · route (Layer 4) ·
                                              PRIVACY GATE · local(Qwen3)/cloud answer · arms
                                                                           │
                     ◄───────── stream (text · reasoning · narration) ─────┘
```

- **Spine:** a local **OpenAI-compatible endpoint** (`/v1/chat/completions`). `mcp_server.kage_ask`'s **stateless body** (mcp_server.py:152-291) is *already* a non-terminal, gate-complete, arm-calling, value-returning version of the pipeline. So slice 1 **extracts that body into one `engine.answer_once()` helper** and points **both** `kage_ask` and the endpoint at it — **leaving `chat`/`ask` untouched** (their unification is a later cleanup cycle). No 4th ungated copy: net egress sites stay at **3** (`chat`, `ask`, `engine.answer_once`) and the gate stays **inside the reused path** — the security property *by construction*, without the refactor. **Not MCP as the transport** (MCP makes kage a tool the client *calls*) — but MCP's handler *is* the engine. **Server tech:** **single-threaded** stdlib `http.server` — **not** FastAPI (ponytail).
- **Client posture:** **agnostic core + blessed layer.** The endpoint speaks clean OpenAI-compat (works in *any* client). A **kage Open WebUI plugin pack** (Filters/Actions/event-system) adds the rich affordances *on top*, only in OWUI. The endpoint never depends on OWUI → "build the brain once, wear any face."
- **Surface:** **Open WebUI, installed as a PWA** (standalone app window, lighter than native, `Shift+Cmd+I` floating bar for ambient access). Browser tab / native app are alternate forms of the same thing. Verified via `gh` that OWUI supports custom OpenAI endpoints, per-model selection, multimodal, and Python plugins with `__event_call__`/`__event_emitter__` (interactive modals + live status).
- **Lifecycle (slice 1):** **on-demand** — a `kage serve` command starts the endpoint. Always-on launchd daemon is deferred (a later slice, part of "aliveness").

### The five pillars

1. **Self-narrating activity** — kage *is* the agent; it narrates its work (thinking, which arm it's calling, what it masked) into the stream. The client just renders. (Not client-driven agentic — kage narrates; the client is a screen.)
2. **Narrate-and-pause control** — kage narrates intent and **pauses before every irreversible action**; you stop/redirect conversationally. The real guarantee lives in the engine (`propose → approve → execute`), not the UI.
3. **Unified HITL prompting** — the face is kage's single surface for approvals/questions, flipping HITL from **pull → push**. Conversational inline in chat; rich clickable modals (`give_options`/`ask_user`) in the blessed layer.
4. **Multi-window identity partitioning** — each conversation pins its own `(identity, project)` via the model dropdown (`model` field = partition). Stateless-per-request → windows are self-describing; the identity wall holds. kage, as the single gateway, sees + budgets all windows (an edge Claude structurally lacks).
5. **Unified multimodal routing** — one window; kage routes each turn by modality (text→reasoning model, image→Gemini, vision-in→multimodal, simple→local) and renders it all inline. This is **Seamless**, the broker made visible.

### Memory model (C2 — unchanged from how kage was built)

The chat is a new **mouth feeding the same stomach.** It does not alter the memory model:

```
   in-session   →  turns tagged (identity/project) live, sit in session_turns (TEMPORARY)
                   Monitor + `learn` observe them here (the face becomes kage's eyes/ears)
   the push     →  YOU say "remember" (direct — you're the authority)
                   OR Librarian proposes → you approve (gated — for agent-surfaced content)
       ↓
   permanent memory (~/.kage/memory)  —  already-tagged content moved across the wall
```

The chat feeds the **session layer** (so agents finally see conversations); permanent-memory promotion stays **gated** exactly as built. No firehose, no bypass.

### Failover (E1)

**Basic failover lives here:** chosen brain errors/429s → retry the next candidate → don't drop the turn → **narrate the event** ("Claude rate-limited → switching to Gemini…"). ⚠️ The existing `--auto` loop (cli.py:1303) is **NOT reuse for chat** — the router maps `"chat": []` (router.py:30), so conversational turns get no candidate list and fall through with no failover (and `kage chat` has none at all). Slice 2 builds a **net-new chat-path fallback chain.** Rich resilience (health/quota/cooldowns/ordering + the state dashboard) is the **Fallback thread + Cockpit**, fed by Layer 3a warm facts + Monitor. Rule: **chat narrates events; cockpit shows state.**

## Runtime & refactor constraints (from cold review 2)

**Invariant #1 (safe by construction — must stay so):** the Cycle-23 mask maps are per-call **local** variables (`_req_map`, `sub_mapping`, `_mcp_*_map`), built fresh and discarded after `restore()`. Cross-window PII bleed does **not** occur *provided the extracted engine keeps the map local.* Do not lift it to module scope.

**Concurrency → DEFERRED to slice 4 (cold review 3 — was premature).** Slice 1 is single-user/single-window, so it ships **single-threaded `HTTPServer`** — nothing concurrent to guard. (OWUI's title-gen may fire a 2nd request; single-threaded it just *queues* — or disable the OWUI toggle.) The concurrency work lives in the slice that *introduces* concurrency (slice 4): `ThreadingHTTPServer` + connection-per-request + `PRAGMA busy_timeout` (store.py:68 is WAL-only) + a lock/per-request client for the shared `runtime.vector`/ChromaDB (not concurrent-safe) + a ban on reusing module-global caches (`_session_approvals` cli.py:471) + a real-schema concurrency test.

**History contract (two callers, opposite semantics):** `chat`/MCP own history (session store + `_condense_query`); an OpenAI client (OWUI) sends the **full `messages[]` every request.** Contract: the engine takes **history as an explicit parameter**; the endpoint is the sole owner of "client-supplied history → engine." Turn-recording (slice 2) writes **each real turn once** (de-dupe on `chat_id`/idx), **never** re-appending re-sent history — else `session_turns` fills with N-fold duplicates and Monitor/`learn` ingest garbage.

**Arm scope (resolves the v2 contradiction):** the extracted engine **keeps `kage_ask`'s read-arm path (`_detect_arms`/`_call_arm`) + `guard.neutralize` (injection guard) from day one.** Auto-detected arms are **read-only** (write-arms like calendar-write are already excluded from `_detect_arms` and HITL-gated), so no terminal-HITL is needed → safe over HTTP. Consequences: (a) MCP does **not** regress its arms/injection-guard; (b) chat + endpoint **gain read-arms in slice 1** (desirable — the mediator working); (c) slice 3's "arms" is only **narration** of the call, not new execution. WRITE-arm HITL still waits for push-HITL (slice 3+).

**Chat grounding prompt (a decision — defaulted, confirm):** `_answer`'s prompt (used by `chat`) is **conversational**; `kage_ask`/`ask` use a **strict** "answer only from context, else 'I don't know'" prompt. The chat *face* keeps the **conversational** prompt (you want kage to converse / route to cloud, not refuse when nothing's in your notes); strict stays for pure recall (`ask`/MCP). ⇒ the engine takes a **prompt-mode parameter**; it must not hardcode kage_ask's strict prompt onto chat.

**Identity under the endpoint:** slice 1 passes `identity="personal"` **explicitly** (source=explicit) — never relying on the sticky `state.json` cascade, or a terminal `kage use school` would flip the endpoint's identity mid-session (cross-surface contamination). Multi-window identity (slice 4) comes **only** from the `model` field, never `state.json`.

**Narration timing:** in non-streaming slices 1–2, failover narration is a **static prefix** in the buffered answer (not live). True live self-narration (pillar 1) lands with **streaming in slice 3.**

## The build — 4 slices (pipe → meaningful → comfortable → powerful)

**◆ Slice 1 — "the pipe" (start dogfooding)**
- **Build `engine.answer_once(question, history, identity, project, cfg, destination) -> async dict`** — a **new endpoint-only helper** modelled on `chat`'s already-gated egress block (mask-under-one-map → `_answer(history)` → restore, cli.py:2046-2085) **plus** `kage_ask`'s read-arms + `guard.neutralize` + `_disclosure_gate`. **Build-time decision (2026-07-11, supersedes v4's "back both callers"):** `kage_ask`/`chat`/`ask` are **left untouched** → literally **~0 risk to the 926 tests**. Cost: **4 gated egress sites** instead of 3 (the endpoint's `answer_once` joins the Cycle-12 golden tests like the rest); the kage_ask↔answer_once unification (the "stay at 3" elegance) is deferred to a later cleanup slice. Rationale: reshaping `kage_ask` (strict→conversational prompt, string→messages dispatch) risks the MCP tests for an elegance-only win — exactly the over-building cold-review-3 warned against. `destination` is an explicit param (endpoint reads `cfg["serve_destination"]`, default `ollama`); async because `_call_arm` is async; conversational prompt = `_answer`'s existing one (no `prompt_mode` needed while kage_ask keeps its own body).
- `kage serve`: **single-threaded** stdlib `HTTPServer`, **localhost-bind + a static token** (the `Authorization: Bearer` key OWUI already sends). Calls `answer_once`. **Non-streaming** (buffer → restore → return; streaming → slice 3).
- **History is stateless:** endpoint maps inbound `messages[:-1]` → `history`, `messages[-1]` → `question`. **Touches `session.py` zero times** in slice 1 (turn-recording is slice 2).
- `identity="personal"` passed **explicitly** (not the sticky cascade); `prompt_mode="conversational"` (kage_ask's strict prompt is wrong for a chat face); read-arms ride the reused path for free.
- OWUI installed as PWA, pointed at the endpoint; telemetry footer (`model · latency`); endpoint joins the **Cycle-12 egress golden tests**.
- **Outcome:** you talk to kage in OWUI; it answers from memory, routes local↔cloud, masks PII, can call read-arms. *Living in it — this week.*

**◆ Slice 2 — "meaningful + reliable"**
- C2 turn-recording → `session_turns` (Monitor/`learn` see the chat). **Bind identity at session-create from the `model` field** — turn identity is inherited from the `sessions` row, not per-turn (session.py:49-75), so mis-binding silently tags everything `personal` (the observe.py incident). Tests run against a real `init_schema()` DB (REAL-SCHEMA rule).
- **Chat-path failover (net-new)** — the `--auto` loop does *not* cover chat (router `"chat": []`); slice 2 adds a real dest-level fallback chain, narrated.

**◆ Slice 3 — "comfortable" (the blessed OWUI layer + streaming)**
- **Streaming** — own item, explicit **buffer-until-restore** design: gate the whole answer + restore *first*, then stream the safe text; never emit a chunk containing an unrestored `[PLACEHOLDER]` (a split placeholder must not leak).
- Self-narration via OWUI event system (thinking + arm-call status). *Net-new: arms + narration must be added to the extracted engine — they live only in `ask`/`mcp` today, not `_answer`/`chat`.*
- Rich HITL modals (`give_options`/`ask_user` via OWUI Actions). *Net-new plumbing: push-HITL — every approval today blocks on `typer.prompt`/`input()` (terminal-bound); a non-terminal approval channel is genuinely new.*

**◆ Slice 4 — "powerful"**
- Multiple identity/project models in the dropdown (multi-window partitioning).
- **Concurrency (moved here from slice 1):** `ThreadingHTTPServer` + connection-per-request + `busy_timeout` + `runtime.vector`/ChromaDB lock + real-schema concurrency test — this is the slice that actually introduces concurrent windows.
- Multimodal routing (image→Gemini inline; vision-in).

Each slice is independently dogfoolable; single-identity text chat is usable on day one.

## Non-goals (E3 — explicit)

- **Not** a coding agent; **not** driving Antigravity (that's a future "Antigravity arm," a separate capability).
- **No** rich clickable buttons, tiled image reveal, voice, or proactive/orchestrator behavior in early slices.
- **No** cockpit (thread 2) or rich resilience (thread 3) here.
- **No** multi-user / adoption work (Phase 2).
- **No** always-on daemon in slice 1 (on-demand `kage serve`).

## Deferred to draft (implementation details, not decisions)

- **Self-narration encoding:** thinking via `reasoning_content`; arm-activity as **styled text in content**, *not* real `tool_calls` (a client would try to execute those).
- **Model → (identity, project) mapping** and the dropdown naming scheme.
- **Image-out path:** inline data-URI vs a localhost URL kage serves.
- **`chat_id` → kage session** correlation for turn-recording.
- **OWUI single-user setup** (disable/simplify login).
- **"Budget" definition** (tokens/cost/quota) → belongs to the Fallback thread.

## Security-critical — flagged for the mandated cold-review

Security is the moat; these get a **subagent cold-review** against the real repo before build (per the dev-workflow rule):

1. **Gate stays inside the reused path (C4).** `_answer` (cli.py:456) egresses with **zero gating** — so the endpoint must **not** call it directly. It calls `engine.answer_once`, which does its **own** mask+restore *around* `_answer` (the same one-map pattern `chat` uses, cli.py:2063-2085) — the gate is inside `answer_once` *by construction*. The endpoint joins the **Cycle-12 egress golden tests**. Enumerated egress sites after slice 1 — **now 4** (endpoint-only decision above): `ask` cli.py:1263-1268/1375 · `chat` cli.py:2068-2074/2083-2085 · `mcp_server.kage_ask` mcp_server.py:118-131/218-221 · **`engine.answer_once`** (new, gated) · `arms` sse-arm outbound. `_answer` is in **none** of them. Build must re-run this grep and confirm `answer_once` masks before every `_answer` call. *(Streaming/restore interaction deferred with streaming to slice 3 — buffer-until-restore.)*
   **F13 single-map invariant (restate — cold review 2):** ONE `_req_map` must span **condensed query + warm context bar (Cycle 31) + every history turn + retrieved context**, restored once over the full answer. The template `kage_ask` has **no context-bar path** — but `chat`/`ask` mask the warm bar into egress (cli.py:2060-2068 / 1267-1268). The extraction must add the warm bar to the masked set **under the same map**, or a warm-fact email egresses in cleartext (re-opening F13). Enumerate `context_bar` egress in the build's re-grep, not just `two_pass_gate`.
2. **Endpoint bind + auth (C5).** `kage serve` **must** bind **localhost only** (never `0.0.0.0`) and gate access with a token. A local server exposing all memory + arms is a real attack surface.

## Risks / rabbit holes

- **Resource footprint** — OWUI + endpoint + Ollama + Antigravity + daemons on 24GB (prior memory-pressure history). *Pre-flight check before slice 1.*
- **Streaming integration** — if OWUI↔endpoint streaming is fiddly, de-risk with a non-streaming slice-1a, then add SSE.
- **OWUI license branding clause** — irrelevant for Phase-1 single-user; a Phase-2 decision if kage rebrands the UI.

## Thread map (where this sits)

```
   THREAD 1  Chat      (this pitch)  →  the face you talk to; basic failover; eyes/ears
   THREAD 2  Cockpit   (next pitch)  →  the control deck: provider state, rich control,
                                        the "kage needs you" HITL inbox, in-IDE dock
   THREAD 3  Fallback  (later pitch) →  rich resilience logic (health/quota/ordering)
   FUTURE    Orchestrator            →  proactive brain + ambient menubar face (aliveness)
```

The chat is the keystone: it gives the agents somewhere to surface, which is what makes everything after it worth building.
