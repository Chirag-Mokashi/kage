# Cycle 36 — Cockpit ↔ Backend Wiring

*Status: **SHIPPED** (commit `7e9f430`; released as v0.36.0; pushed to `origin/main` 2026-08-02). Author: cloud (Opus). Pitch: v4 — three independent cold reviews passed (all GO-WITH-CHANGES). Grounded in a live read of `serve.py`, `engine.py`, `store.py`, `identity.py`, `gate.py`, `librarian.py`, `warm.py`, `monitor.py` and `~/.kage/*` on 2026-07-17. Subsequent working-tree modifications to `serve.py`, `webapi.py`, `cockpit.html` (Cycle 40/41 usage tracking additions) are not yet committed.*

> **Cold review 1 (independent subagent): GO-WITH-CHANGES.** Both HARD-RULE invariant greps re-run and confirmed accurate (egress ~30 sites match §5a; identity-tag exactly 4 writers match §5b — no Cycle-28-class miss). Folded into v2: **C1** `/kage/memory` wall-scoping not `_disclosure_gate`; **C2** §4b symbol names corrected (`write_note`, `add_pattern`, `add_allow`, `calendar_write.approve`, `gate.load_queue`) + arity/label fixes; **C3/M1** three inline-in-Typer callables → §6.8 extraction tasks; **M2/M3** privacy/skip composition + Slice-0 ordering.
>
> **Cold review 2 (independent subagent, distinct angles — security, frontend↔endpoint completeness, provenance persistence): GO-WITH-CHANGES.** Confirmed C1's fix IS implementable via `cli._allowed_note_ids` (no new retrieval code) but caught that C1's *wording* invited a raw JOIN bypassing `active_group` — reworded (§4a). New criticals folded into v3: **(sec)** DNS-rebinding **Host-header allowlist** + `GET /` auth-exempt carve-out + strike the cookie option + `/kage/privacy/allow` stays deliberate (§3); **(privacy)** **provenance-never-persisted** invariant — egress-diff real values must never reach `audit.jsonl`/`session_turns` (§6.3); **(completeness)** two unmapped write surfaces resolved — engine-override rides the standard `/v1` `model` field (§4b), learn-rollback got `/kage/learn/rollback`; plus `/kage/today`, `/kage/scout`, monitor-state-read + shadow-log folded into `/kage/status`. Minors: label-namespace collision, transient-locked-SQLite seam (§8), doctor output-pinning test.

*Companion: `docs/cycle-36c-coverage-master-list.md` (the gap buckets this pitch drains). This pitch is the plan; local (Qwen3) writes the code per the 7-step gate.*

---

## 1 · Problem

The cockpit (`docs/.cockpit-mockup-backup.html`, live at artifact `1235fd2d`) is a complete honest-seam **mockup**. Every rail shows a real committed *shape*, but the data is hardcoded. To make it kage's actual front-door, each surface must read from (and, for HITL, write back to) the real backend — **without a new parallel stack** ([[project_additive_layer_principle]]) and **without any write path bypassing the two chokepoints kage already enforces** (the egress gate and the identity-tag resolver).

The MASTER list already bucketed the work:
- **§1 WIRE** (~17 items) — backend exists, just expose it.
- **§2 COMPUTE** — derive from `audit.jsonl` (small helpers, no new store).
- **§3 NET-NEW** — the real build: identity bootstrap, per-turn provenance, `browser.open`, Today task-assembly, `warm.json` lifecycle, uptime.
- **§4 ADD-UI** — already surfaced in the mockup (2026-07-17); folds into §1 once wired.
- **§5 SKIP** — intentional.

This pitch turns those buckets into a concrete endpoint catalog + a sliced build order, with the §3 net-new backend appearing exactly where a rail needs it (so it's built to a known output contract, never blind).

## 2 · Non-goals

- **Not** building a second web server or framework. Extend the existing `serve.py`.
- **Not** a settings/control panel. "Awareness over control" holds ([[feedback_ux_is_not_differentiator]]) — most surfaces are **readouts**; only the HITL queue + maintenance actions (reindex, monitor pause/resume) write.
- **Not** touching the OpenAI-compat contract (`/v1/chat/completions`, `/v1/models`) except to *enrich* what the chat turn returns (provenance).
- **Not** Phase 2 (multi-user, per-user keys, packaging). Single-user, localhost, one token — as `serve.py` already is.
- **Not** re-solving what OWUI nails (markdown, history) — the chat pane stays lean.

## 3 · Architecture decision — one origin, two route families on `serve.py`

**Recommendation: serve the cockpit HTML *and* its data from the single `serve.py` process, same-origin.**

Today `serve.py` is a single-threaded, localhost-only, `Bearer`-token-gated `HTTPServer` exposing `/v1/models` (GET) and `/v1/chat/completions` (POST). We add two things to the same handler:

```
GET  /                      → the cockpit HTML (kage becomes its own front-end host)
GET  /kage/<resource>       → read endpoints (the rails)          — 12 read routes
POST /kage/<resource>/<verb>→ HITL + maintenance write endpoints  —  8 write routes
```

Why same-origin (not a separate static host + CORS):
- The page's `fetch` calls are same-origin ⇒ **no CORS**, and the `Bearer` token is injected into the served HTML at request time (server-side), never shipped in a file. (Localhost, single user — a session cookie is the fallback if we'd rather not inline.)
- One process, one lifecycle (`kage serve`), one token. Lazy: no new daemon, no new port.
- Matches the locked end-state in memory: *"kage serves this as a local web app; center pane streams from the already-built `/v1/chat/completions`; rails wire to new small local JSON read-endpoints."*

**Concurrency — `ThreadingHTTPServer` is a Slice-0 requirement (revised by the 2026-07-17 research pass §12; thread-safety audited by cold review 3).** Originally scoped as a named-not-built ceiling. But the cockpit polls rails *continuously*, and a chat answer buffers/streams for seconds (a cloud turn can be 5–10s). On the current single-threaded `HTTPServer`, a rail poll **blocks behind the answer** — every rail freezes for its length, and a poll in flight when the user hits send stalls the chat. That is the opposite of "smooth." So `serve.py` moves to `ThreadingHTTPServer` (one-line mixin) in Slice 0.

**Thread-safety cost — audited, and SMALLER than first feared.** Cold review 3 traced every path the endpoints hit: SQLite already opens a **fresh connection per call, closed in the same thread** (`store.connect()`, `session.py`, `librarian.py`, `learn.py`) — so the dreaded "per-thread connection refactor across N modules" **does not exist**; `check_same_thread` never fires because no connection is shared. The `runtime.*` seams are **read-only after a one-time import-level `reset()`** (no per-request mutation). The per-request mask map is **function-local** (`engine._req_map`; `gate.two_pass_gate` returns the map by value — no module-global mask state). The guard sentinel is a per-call local. Handler class attrs (`cfg/token/destination`) are set once *before* `serve_forever()`, read-only per request. `asyncio.run()` makes a fresh loop per request-thread. And kage **already** runs a concurrent multi-writer model today (launchd Scout/Librarian/Monitor processes write the same WAL SQLite + append-only `audit.jsonl`; `librarian.py` already holds a `threading.Lock`) — in-process threading introduces **no new hazard class** at the data layer. **The ONE real item:** the shared **ChromaDB / embed client** (`runtime.vector`/`runtime.embed`, hit by `_search_vec` on chat turns *and* `/kage/memory` polls) — concurrent *reads* are fine; the only hazard is `POST /kage/reindex` (a write) running concurrently with a read. Low risk (reindex is rare + user-triggered): either serialize reindex against reads or accept-and-seam it (§8's transient-seam pattern). Plus the `secrets.compare_digest` fix (§3 security). That's the whole cost — not the N-module refactor the earlier draft implied. *Further ceiling still named-not-built:* SSE **push** for rails (`/kage/events`) — deferred (§12-C); polling is enough for one local user (and a long-lived `EventSource` would pin one thread per connection, so it'll want a connection cap when built).

### Route naming
`/kage/*` is deliberately **not** under `/v1/*` — the OpenAI-compat namespace stays clean for OWUI/other clients; kage-native data lives under `/kage/`.

### Security model — localhost is not a free pass (added by cold review 2, CRITICAL)
Serving a **secret token inside HTML** from a localhost HTTP server opens two attacker paths a naive "it's just localhost" design misses. Both MUST be closed before Slice 0:

1. **`GET /` is the ONE auth-exempt route** — the browser has no token until it loads the page, so `GET /` cannot be `Bearer`-gated (every other route stays 401-first as `serve.py` is today). This is a deliberate, stated carve-out, and it is exactly what makes the token harvestable if #2 isn't enforced.
2. **Host-header allowlist (the real defense).** `serve.py` today validates no `Host` header. A site the user visits can **DNS-rebind** its name to `127.0.0.1` after load; the browser then treats `evil.com` ↔ `127.0.0.1` as same-origin, `fetch('/')` reads the injected token, and it forges any write. **Fix: reject any request whose `Host` ∉ {`127.0.0.1:<port>`, `localhost:<port>`} before serving `/` or any route.** This is the single most important hardening in the pitch.

**Anti-CSRF is already correct — keep it that way.** The `Bearer`-in-`Authorization`-header design *blocks* classic cross-origin CSRF: a malicious page can fire no-cors POSTs at the port but cannot set `Authorization` cross-origin (CORS preflight it can't satisfy) nor read the token from an opaque `GET /` response. **Therefore the §10.1 "session cookie" option is struck** — a same-origin cookie auto-attaches and *re-introduces* CSRF on every write endpoint. Bearer-in-header only.

**Constant-time compare:** `_authed()` uses `==` (serve.py:29); switch to `secrets.compare_digest`. (Low practical risk with a 192-bit token on localhost, but correct.)

**Write blast-radius nuance:** ID-bound writes (`queue/approve|reject`, `calendar/approve`) can at worst act on an item *already staged* — a forged request injects nothing. The **freeform** `/kage/privacy/allow` is different: `gate.add_allow` **weakens the cloud egress gate** (an allowlisted PII type then flows to cloud next turn). So it stays **deliberate — CLI or an explicit two-step confirm, never a one-click web button** (this is the one place "awareness over control" argues for control friction). See §4b + §10.5.

## 4 · The endpoint catalog

Each row: **route → backing function/store that ALREADY exists (or §3 to build) → return shape → honest-seam fallback when the backend is absent.** "Reuse" means the endpoint calls the named function; it does **not** re-implement it.

### 4a · Read endpoints (GET `/kage/*`) — the rails

| Route | Backs onto (verified symbol) | Returns | Seam when absent |
|---|---|---|---|
| `/kage/status` | `context._resolve_context` + arms health + `warm` miss + `session_turns` count + RAM + uptime(§3) + **monitor state** (`monitor.is_running(home)`, monitor.py — the mock's `mon-state`/`mon-sched` READ, distinct from pause/resume writes) + **shadow-log** counts (§2, `scout_runs`/staging/corrections — the "while you were away" strip) | `{identity, project, project_source, engine, arms[], warm_miss, session_turns, ram, uptime, monitor:{running,sched}, shadow:{scout,staged,events,corrections}}` | uptime → `null` until §3 |
| `/kage/doctor` | the `kage doctor` check assembly (refactor into a callable `doctor.run_checks()`) + `monitor_alerts` (cli.py:1576 query) | `{checks:[{name,state,detail}], alerts:[]}` | — (all real) |
| `/kage/audit?day=&kind=&fail=` | tail+parse `~/.kage/audit.jsonl` (new `audit.read(day,kind,fail)` helper — §2) | `[{ts,type,fields…}]` newest-first, capped | — (211KB real log) |
| `/kage/queue` | `librarian.list_pending_approvals()` + `get_staging_queue("pending")` + `gate.load_queue()` (privacy_queue.jsonl, gate.py:78) + `pending_learned.json` + calendar proposals | `{librarian:[], calendar:[], privacy:[], learn:[], resolved:[]}` | any empty source → `[]` (empty-state, honest) |
| `/kage/memory?identity=&q=` | **reuse `cli._search` / `list_`, which scope through `cli._allowed_note_ids(identity, project)` → `store.allowed_note_ids(active_group(identity), project)` (cli.py:301, store.py:157).** Wall-scoping ONLY, **NOT `_disclosure_gate`** (boundary note below). Do **not** hand-write a raw `memory_identities` JOIN in the handler — that bypasses `active_group` and re-opens the Cycle-28 group-canonicalization bug. | `{notes:[{title,proj,upd,local,url,path}], count}` | — |
| `/kage/today?identity=&project=` | calendar-arm events (real) + synthetic to-dos with seam (§10.2) | `{events:[], todos:[], todos_synthetic:true}` | events `[]` if calendar arm down |
| `/kage/scout` | `panel-scout` digest + `scout-new` count — `scout_runs` + latest digest file | `{new_count, tier1:[], tier2:[], sources_n}` | never-run → `{new_count:0}` |
| `/kage/sessions?identity=` | `session_turns` query, this identity | `[{q,ts,dest,provider,masked,id}]` | — |
| `/kage/limits?window=session\|week\|total` | compute call-counts from `audit.jsonl` provider+ts (new `usage.counts(window)` — §2) | `[{provider, models:[{m,count}]}]` | provider not in config.json → `configured:false` |
| `/kage/moving-line` | weekly `%local` buckets from audit.jsonl (§2) | `[{week, pct_local}]` | `[]` |
| `/kage/wall-integrity` | `arm_blocked` events per identity from audit.jsonl (§2) | `[{identity, blocked_n}]` | `0` each |
| `/kage/warm?identity=` | `warm.active_facts(warm_path, identity)` (needs warm.json — §3 lifecycle) | `[{text, ttl}]` | file absent → `[]` + seam |
| `/kage/learn` | `learned_prompts.json` + `learn_state.json` + `pending_learned.json` | `{router_version, epm_version, ctm_precedents, since_last_learn, pending}` | — (all real files) |
| `/kage/identities` | `identity.load_identities()` (post-bootstrap — §3) | `[{label, class, account, group}]` | registry empty → 1 synthetic `personal` + seam |

### 4b · Write endpoints (POST `/kage/*`) — HITL + maintenance

**INVARIANT (load-bearing): every write endpoint delegates to an existing chokepoint function. A POST handler MUST NOT open its own DB connection and INSERT/UPDATE.** This is what keeps the wiring inside the egress + identity-tag walls (see §5).

| Route | Delegates to (verified symbol) | Chokepoints inherited |
|---|---|---|
| `POST /kage/queue/approve` `{approval_id}` | `librarian.write_note(approval_id)` (librarian.py:613 — the real approve path; does the `UPDATE staging_queue SET status='approved'` @758 + `UPDATE approval_queue` @763) | `resolve_write_identity` @666 + gate (already inside `write_note`) |
| `POST /kage/queue/reject` `{approval_id, reason}` | `librarian.reject_approval` (librarian.py:970) | — (no write to memory) |
| `POST /kage/privacy/vault` `{label, value}` | `sensitive.add_pattern(label, pattern)` (sensitive.py:29 — **needs a label**) | vault store |
| `POST /kage/privacy/allow` `{label, value}` | `gate.add_allow(label, value)` (gate.py:48 — **needs a label**) — **deliberate, NOT one-click** (weakens the egress gate): two-step confirm in the cockpit, or defer to CLI (§3 security, §10.5) | allowlist.json |
| `POST /kage/learn/rollback` `{task_class}` | `learn` rollback (learned_prompts.json version restore — confirm/extract like §6.8; the mock's `⟲ rollback`) | learned_prompts.json |
| `POST /kage/privacy/skip` `{id}` | compose `gate.load_queue()` (gate.py:78) → remove entry → `gate.save_queue()` (gate.py:105) — no single drain fn | privacy_queue.jsonl |
| `POST /kage/learn/accept` | `learn.accept_pending(...)` — **must be extracted first** (§6.8); logic is inline in cli.py `learn` @2749 today | learned_prompts.json |
| `POST /kage/calendar/approve` `{proposal_id}` | `calendar_write.approve(proposal_id)` (calendar_write.py:131; `reject` @164) — HITL create-only | write-arm HITL gate |
| `POST /kage/reindex` | `reindex` (cli.py:752 — **Typer-bound**; extract a plain callable or invoke out-of-process, §6.8) | — |
| `POST /kage/monitor/pause` \| `/resume` | `monitor.pause(home)` (monitor.py:830) / `monitor.resume(home)` (monitor.py:838) — **already shipped Cycle 35** | launchctl bootout/bootstrap |

Chat (`POST /v1/chat/completions`) already exists; Slice 3 only enriches its **return** (provenance), not its route.

**Engine override (the cockpit's `engmenu` model picker) — NOT a §2 violation, and NOT a new route.** The mock lets you pin `auto | local | a specific cloud model` per turn. This rides the **standard OpenAI `model` field** that `/v1/chat/completions` already parses (`serve.py` reads `body.get("model", "kage")` but currently ignores it, mapping all to one destination). Wiring = interpret `body.model` → destination in the existing POST handler. That is *using* the OpenAI-compat contract as designed, not extending it — §2's non-goal ("don't touch the contract") is about not adding kage-proprietary fields, which this doesn't. Belongs to **Slice 3** (alongside provenance, since both live in the chat handler).

## 5 · Invariant enumeration (HARD RULE — pasted greps, re-run by the cold reviewer)

Per the locked INVARIANT-ENUMERATION RULE, the pitch pastes the real call-site lists and the cold review **re-runs both greps** rather than trusting this doc. The wiring's write endpoints must appear in **neither list as new raw sites** — they only *call* functions already in these lists.

### 5a · Egress invariant — `grep -rn 'two_pass_gate\|_disclosure_gate' src/kage/` (2026-07-17)
Gate/mask call sites (the cloud-egress chokepoints), by file:
- `librarian.py:335` · `arms.py:339` · `scout.py:275` · `pii.py:63` (daemon) · `learn.py:133, 215`
- `engine.py:24, 79, 82, 85`
- `mcp_server.py:94, 118, 121, 124, 159, 218, 220, 221`
- `cli.py:504 (wrapper), 1136, 1298, 1300, 1301, 1303, 2055, 2107, 2110, 2113`

**Wiring rule (CORRECTED by cold review — C1): the serve boundary is NOT the cloud boundary.** `_disclosure_gate` (privacy.py:28) is the *cloud-egress* filter — it withholds `local_only`/always-local notes and PII-masks bodies *before dispatch to a cloud provider*. But the cockpit is the **owner's own localhost browser**, token-gated; content rendered there has **not** left the Mac. Passing `/kage/memory` through the full gate would hide the user's own local-only notes and render their own PII masked *to themselves* — a functional regression, and the opposite of a memory browser's job. So `/kage/memory` applies **only the identity-wall scoping** (the `memory_identities` JOIN, store.py:164) — the cross-identity wall, which IS a real trust edge even locally — and **never** the `local_only`/PII-mask branches. No new egress site is created because `/kage/memory` deliberately is not a cloud-egress path. (The cloud egress from a serve *chat* turn still goes through the gate inside the engine, unchanged — that path is untouched.)

### 5b · Identity-tag invariant — `grep -rn 'resolve_write_identity' src/kage/` (2026-07-17)
The 4 writers to `memory_identities`, each already routing through `identity.resolve_write_identity`:
- `librarian.py:587, 666, 1032` (3 sites — the sole memory writer)
- `cli.py:218` (the `_save` CLI path)

**Wiring rule:** `POST /kage/queue/approve` writes memory **only** by calling `librarian.approve_*`, which already routes through `resolve_write_identity`. The endpoint adds **zero** new `memory_identities` writers. The cold review confirms the grep still returns exactly these 4 after the slice.

## 6 · The §3 net-new backend (built to the contract, where a rail needs it)

Each item names the invariant it must honor.

1. **Identity bootstrap** — `kage identity bootstrap`: populate `identities.json` (today `{"identities":[]}`) with the 4 identities; seed accounts by mapping the vault `patterns` (`sensitive.json`) emails → identities (EMAIL1/2→personal, 3→school, 4→family, 5→burner — confirmed in [[project_kage_frontdoor_brainstorm]]); write per-identity arm overrides (all arms today route `personal`). *Honors:* `resolve_write_identity` canonicalization ([[project_cycle28_1_hotfix]]); read-only/quarantine classes; declared-only identity (never inferred — [[project_identity_correction_is_librarian_job]]).
2. **`serve.py` accepts identity** — stop hardcoding `"personal"` (serve.py `answer_stream(..., "personal", ...)` + `_record_owui_turn(..., "personal", ...)`). The cockpit sends its **declared** active identity per request; serve threads it into the engine + turn recorder. *Honors:* declared-only; the wall + gate already key on identity, so this is plumbing once bootstrap makes the 4 real.
3. **Per-turn provenance emission** — enrich `engine.answer_once`/`_finish_buffered` (today returns `{answer, sources, provider, withheld_count}`) to also emit `{triage_rating, task_class, arms_fired[], egress_diff:[{real→dummy}], notes:[{title, id, gate_outcome}]}`. The mock's receipt/egress-diff/provenance-chips ARE this contract. *Honors:* the egress-diff pairs come from the existing per-request mask map (`_req_map` = `{dummy→real}`, redact.py:56) — surfaced, not recomputed; the cloud-bound direction carries only the *dummy* side.
   **Token capture (added by §12 research; corrected by cold review 3 — NOT "free"):** also emit `{tokens_in, tokens_out}` per turn. The APIs *return* these (Ollama `eval_count`/`prompt_eval_count`; cloud `usage` — and because kage **never streams cloud** (masked/cloud buffers through `_finish_buffered`), the usual streaming-`usage`-drop doesn't bite us), but **kage currently discards them at 4 sites**: `_answer` yields content-only (cli.py:482), `_stream_local` reads only `prompt_eval_count` for the tripwire (engine.py:130), and the cloud egress sink returns a bare `str` (`cloud.complete() -> str`, cloud.py:111; all three `_dispatch_*`). So capturing is a **modest, real Slice-3 refactor** — surface counts from `_answer` + change `cloud.complete()`/`_dispatch_*` return types + thread through `_finish_buffered`. It touches the single cloud egress sink (reviewable; counts don't weaken the gate). `tokens_*` are non-sensitive integers ⇒ safe to persist (the one part of provenance that MAY be logged). **Schema is already fine but currently *fake*:** `session_turns.tokens` exists (store.py:55) and today stores a `len(answer)//4` *estimate* (session.py:32); the two-row turn layout holds `tokens_in` on the user row + `tokens_out` on the assistant row with **no new column** — B replaces the fake estimate with the real count (a correctness upgrade, not just new signal). Cost (dollars) stays deferred: needs a per-model pricing table (§10 optional ledger).
   **PROVENANCE-NEVER-PERSISTED INVARIANT (added by cold review 2, CRITICAL):** the egress-diff necessarily carries **real PII values** (that's the whole point — to show the user "we sent `[EMAIL_1]` instead of `school@…`"). Over `/kage/*` (local, token-gated) that is fine *in transit*, but the payload is **response-ephemeral: it MUST NOT be written to `audit.jsonl` or `session_turns`, ever.** Cycle 23 F1 deliberately scrubbed real values from the audit log in favor of `pii_type_counts`; emitting egress-diff into any audit event would re-surface real PII in `audit.jsonl` **and** in the audit drawer that reads it (a cross-surface regression). Only `pii_type_counts` may be logged. Today this is safe by accident (`serve._record` passes only `sources`, serve.py:76/122; the return dict never includes `_req_map`) — Slice 3 must keep it safe *by invariant + test*, not by accident.
4. **`warm.json` lifecycle** — create `~/.kage/state/` + write on the producers' cadence (`warm_producers.produce_*`); `/kage/warm` reads via `warm.active_facts`. *Honors:* `guard.sanitize_fact` already gates what enters warm.
5. **Today task-assembly** — synthesize from calendar arm + note follow-ups + agent queue (no task store exists; `grep` found only routing `task_class`). Either a thin assembler or accept synthetic-with-seam. *Decision for Chirag — see §10.*
6. **Uptime** — `serve` process start-time (trivial) or launchd daemon uptime. Recommend serve start-time for the vitals bar.
7. **`browser.open` identity-scoped arm** — new arm that opens a URL in the *identity's* browser profile (never default). The mock already seams this disabled-with-reason. *Honors:* the feed-isolation requirement ([[project_identity_algorithm_separation]]); lowest priority (nice-to-have on the memory browser).
8. **Extraction tasks (small, but real — not "reuse")** — three pieces of logic the endpoints need are today *inline in Typer commands*, not callables, so they must be lifted into plain functions first (each: extract → both CLI and endpoint call it, no behavior change):
   - `learn.accept_pending(task_class=None, home=…)` ← from cli.py `learn` @2749 (the `pending_learned.json` → `save_learned_prompt` loop). Backs `POST /kage/learn/accept`.
   - `doctor.run_checks() -> {checks:[…], …}` ← from the Typer `doctor` @cli.py:1590 (today it `typer.echo`s; needs a return-structured version). Backs `GET /kage/doctor`.
   - a plain `reindex` callable ← from the Typer `reindex` @cli.py:752 (or invoke out-of-process). Backs `POST /kage/reindex`.
   *`ponytail:` ceiling* — these are the only "typer-command-called-from-a-handler" cases; if more appear, prefer one shared "run a CLI command as a callable" seam over N extractions.

## 7 · Slice plan (each slice = one full 7-step gate pass; independently shippable)

**Ordering principle: walking skeleton first.** Prove the transport with endpoints that need *zero* new backend, then build §3 where the next rail needs it.

- **Slice 0 — Read-only walking skeleton** (§1/§2, low risk). Serve `/` (cockpit HTML + injected token) + GET `/kage/status`, `/kage/doctor` (needs the §6.8 `run_checks()` extraction), `/kage/audit`, `/kage/sessions`, `/kage/queue`, `/kage/learn`. Point 2–3 rails at them. *Deliverable:* a partially-live cockpit reading real data; validates same-origin + token injection. **Mechanical review (cloud-inline).** *Ordering note (cold review M3): Slice 0's `identity=`-parameterized reads resolve against a registry that stays empty until Slice 1 — this is safe, NOT a bug, because the current world is de-facto single-identity (`personal`): every note/turn is tagged `personal` and `/kage/identities` already seams "empty → synthetic personal". Do not "fix" the empty registry inside Slice 0.*
- **Slice 1 — Identity bootstrap** (§3). `kage identity bootstrap` + vault-email mapping + per-identity arm overrides + `serve.py` accepts declared identity. Unblocks the real identity switcher + wall-scoped `/kage/memory`. **Security-critical → subagent cold review** (touches identity walls + `resolve_write_identity`).
- **Slice 2 — Queue write endpoints** (§1 wire, security-critical). POST approve/reject/vault/allow/skip/accept/calendar, each delegating to the existing chokepoint. **Subagent cold review** — re-run both §5 greps; confirm no new egress/identity-tag site.
- **Slice 3 — Per-turn provenance** (§3). Enrich engine return; flow to the receipt/egress-diff/provenance-chips + topbar engine indicator. **Security-critical (egress-diff surfaces the mask map) → subagent cold review.**
- **Slice 4 — Remaining net-new** (§3). `warm.json` lifecycle + `/kage/warm`; Today task-assembly; uptime; `browser.open` arm. **Mechanical, except `browser.open` (arm → subagent).**
- **Slice 5 — Compute helpers** (§2). `/kage/limits` counts, `/kage/moving-line`, `/kage/wall-integrity`. **Mechanical.**
- **Consolidated whole-feature subagent cold review before the PR** (locked rule).

Slices 0, 5 are pure wiring/compute; 1, 2, 3 carry the security weight and each gets an independent subagent pass against the real repo.

## 8 · Honest-seam contract (unchanged discipline)

Every endpoint returns a **truthful empty/absent state**, never fabricated data:
- Absent store (warm.json before Slice 4, empty registry before Slice 1) → `[]`/`null` + the rail shows its existing dashed `not configured` / `— no ledger` seam.
- A dead backend (SearXNG down, browser arm 429) → the honest failure marker, never invented content (the arm-trust rule, [[project_cycle33_websearch]]).
- Nothing the mock shows as live may render from fabricated data once wired — if the compute isn't built yet, the rail stays in its seam state.
- **Transient locked read (added by cold review 2):** the launchd agents (Scout/Librarian/Monitor) write the same SQLite while rails poll it. WAL is on (store.py:70) so this is mostly fine, but a read endpoint must catch `sqlite3.OperationalError` (set an explicit `busy_timeout`) and render a **transient seam** ("refreshing…"), not surface a 500 that the single-threaded handler shows as a broken rail.

## 9 · Test plan (local writes tests, per gate)

- **Slice 0:** endpoint tests against a real `init_schema()` DB (REAL-SCHEMA TEST RULE — no monkeypatched connections) + a token-auth test (401 without Bearer) + a same-origin token-injection test + a **Host-header rejection test** (a request with `Host: evil.com` is refused before serving `/` or `/kage/*`; `Host: localhost:<port>` passes). **`/kage/memory` boundary test (C1, corrected by cold review 2):** a `local_only` note **IS** visible to `/kage/memory` for its owning identity (owner-on-localhost sees their own notes); a note in a **different group** is **NOT** returned but a note in the **same group** (shared pool) **IS** (the wall keys on `active_group`, not raw identity — asserting "different identity" would encode a group-blind wall). This pins the corrected boundary model.
- **Slice 1:** bootstrap populates 4 identities; vault map correct; `resolve_write_identity` canonical after; read-only class blocks a write-arm; `kage doctor` "identity tags canonical" still passes.
- **Slice 2:** each POST routes through its chokepoint (assert the existing function is called, not a raw INSERT); approve actually writes via librarian; **re-run both §5 greps in a test-adjacent check** — writer counts unchanged.
- **Slice 3:** provenance payload shape; egress-diff never contains a real value in the cloud-bound field; local-answer path emits no egress-diff; **provenance-never-persisted (CRITICAL): after a masked cloud turn, assert NO real value appears in `audit.jsonl` or `session_turns` — only `pii_type_counts`**; engine-override via `body.model` selects the right destination.
- **`doctor.run_checks()` extraction:** an output-pinning test on the CLI `doctor` command so the inline→structured refactor can't regress its echoed output.
- **Slice 4/5:** warm.json round-trips through `active_facts`; usage counts match a fixture audit.jsonl; wall-integrity counts `arm_blocked` correctly.
- One runnable assert-based check minimum per non-trivial slice (ponytail).

## 10 · Decisions — RESOLVED 2026-07-17 (Chirag)

**All locked before Slice 1:**
- **Delivery form:** kage is a **local web app** — `serve.py` hosts the cockpit at `GET /`, opened in the user's own browser. NOT a packaged/Electron/Tauri desktop app (deferred, Phase 2). Matches the locked "replaces OWUI" end-goal.
- **Today:** wire **calendar events for real** (calendar arm); to-do list stays **synthetic-with-seam** until a real task store exists.
- **`browser.open` arm:** **deferred** (memory-browser "open link" keeps its honest disabled-with-reason seam).
- **`/kage/privacy/allow`:** **CLI-only.** The cockpit shows the gate/allowlist as a *readout* but can NEVER weaken the egress gate from the web UI — allowlisting stays a deliberate `kage allow` act. (Chirag's privacy cornerstone: nothing important leaves for cloud; the front-end must not be able to loosen that wall.)
- **Vault/allow labels:** **auto-derived** from the detected PII type, using a scheme distinct from the bootstrap's `EMAIL1..5` (e.g. `VAULT_EMAIL_<hash>`) to avoid namespace collision.
- **Token to browser:** **inject-at-serve** (cookie option struck for CSRF).
- **Commit granularity:** **one commit per slice** (mistake-log signal).

*Original framing kept below for context.*

### (original) Open decisions

1. **Token to the browser page** — inject the Bearer into the served HTML at request time. *(The "session cookie" alternative is **struck** per cold review 2 — a same-origin cookie auto-attaches and re-introduces CSRF that the Bearer-in-header design otherwise blocks. Inject-at-serve + the §3 Host-header allowlist is the answer; not a real open question anymore.)*
2. **Today task-assembly** (§3 item 5) — build a real assembler (calendar + note-follow-ups + agent-queue), or keep the Today to-do list synthetic-with-seam and only wire the calendar events half? *Recommend: wire calendar events (real) now; leave to-dos synthetic-with-seam until there's a real task store — smallest honest slice.*
3. **`browser.open` arm** (§3 item 7) — build it this cycle, or defer (the memory browser keeps its honest disabled-with-reason seam)? *Recommend: defer to a later cycle; it's the lowest-value net-new and the seam is already honest.*
4. **Slice granularity for the gate** — ship each slice as its own local commit (more mistake-log signal), or batch 0+5 (both mechanical)? *Recommend: separate — the mistake log is the deliverable.*
5. **Label for vault/allow writes** (cold review 1 C2 + review 2) — `sensitive.add_pattern(label, pattern)` and `gate.add_allow(label, value)` each need a **label** the mock's VAULT/ALLOW buttons don't supply. *Recommend: derive from the detected PII **type** so VAULT stays low-friction — but **do NOT auto-mint `EMAIL{n}`**: §6.1's identity bootstrap already owns `EMAIL1..5` as vault→identity keys in the same `sensitive.json` namespace, so a fresh `EMAIL{n}` could collide with / shift the numbering bootstrap depends on. Use a distinct scheme (e.g. `VAULT_EMAIL_<hash>` or the bare type without an index).* And note `/kage/privacy/allow` is the deliberate/two-step one (§3), so it isn't one-click regardless.

## 11 · Cold-review checklist (the independent pass must confirm)

- [ ] **Host-header allowlist** rejects any `Host` ∉ {`127.0.0.1:<port>`, `localhost:<port>`} before serving `/` or `/kage/*` (DNS-rebinding defense — the top hardening).
- [ ] `GET /` is the only auth-exempt route; every `/kage/*` and `/v1/*` stays 401-without-Bearer; `_authed()` uses `secrets.compare_digest`.
- [ ] **Provenance-never-persisted:** no real PII value in `audit.jsonl` or `session_turns` after a masked turn (only `pii_type_counts`); a test asserts it.
- [ ] `/kage/memory` calls `cli._allowed_note_ids` / `store.allowed_note_ids` (via `_search`/`list_`), **not** a hand-written `memory_identities` JOIN — so `active_group` is honored (groups + quarantine correct).
- [ ] Re-run `grep -rn 'two_pass_gate\|_disclosure_gate' src/kage/` — the wiring added **no new egress site**; `/kage/memory` deliberately is NOT a cloud-egress path (wall-scoping only).
- [ ] Re-run `grep -rn 'resolve_write_identity' src/kage/` — still exactly the 4 writers; no POST handler INSERTs into `memory_identities` directly.
- [ ] `serve.py` no longer hardcodes `"personal"` after Slice 1; identity is declared-only (never inferred from content).
- [ ] Every write endpoint delegates to a named existing function (§4b) — no raw DB write in a handler.
- [ ] Provenance egress-diff never carries a real value in the cloud-bound direction.
- [ ] Same-origin token injection doesn't write the token to any file on disk.
- [ ] Honest-seam: every absent-backend path returns a truthful empty state, no fabrication.
- [x] The pitch's endpoint→symbol mapping (§4) verified against real code by cold review 1 — corrected names now: `write_note`, `reject_approval`, `add_pattern(label,pattern)`, `add_allow(label,value)`, `gate.load_queue`/`save_queue`, `calendar_write.approve`, `monitor.pause/resume`. Remaining to confirm at code time: the three §6.8 extractions land as clean callables with no behavior change.
- [ ] (Per-slice, still to run) each security-critical slice (1, 2, 3) gets its own independent subagent pass against the real repo, re-running both §5 greps; plus the consolidated whole-feature pass before the PR.

## 12 · Research addendum (2026-07-17) — smoothing/improvement pass

A web-research pass on "what makes a local AI cockpit smoother/better," filtered through ponytail/YAGNI. Four findings:

- **A · `ThreadingHTTPServer` → Slice 0 (ADOPTED, folded into §3; thread-safety AUDITED by cold review 3 → clean).** Single-threaded `HTTPServer` freezes every rail for the length of a chat answer. `ThreadingHTTPServer` is the one-line fix, and the audit found the cost is *smaller* than first feared: SQLite is already per-call-connection, seams are read-only post-startup, the mask map is function-local, and kage already runs concurrent multi-writer. The ONE real item = the shared ChromaDB/embed client under `reindex`-vs-read (serialize or seam) + `secrets.compare_digest`. *Correction to the pitch's original "named ceiling" framing AND to the first draft's over-pessimistic "N-module refactor" cost.* ([python http.server](https://docs.python.org/3/library/http.server.html))
- **B · Token capture per turn (ADOPTED, folded into §6.3; "free" corrected by cold review 3).** Modern agent dashboards surface per-hop tokens/latency/cost. The APIs return token counts, but **kage discards them at 4 sites** (incl. the `cloud.complete()->str` egress sink) — so capturing is a *modest Slice-3 refactor*, not free. Streaming-`usage`-drop doesn't bite (kage never streams cloud). `session_turns.tokens` already exists but stores a fake `len//4` estimate today; B replaces it with the real count, no new column. Non-sensitive integers ⇒ safe to persist. Cost-in-dollars still deferred (pricing table). ([groundcover](https://www.groundcover.com/learn/observability/ai-agent-observability), [aimultiple](https://aimultiple.com/agentic-monitoring))
- **C · SSE push for rails (`/kage/events`) — DEFERRED, named upgrade path.** A real smoother (server pushes on Scout-run/queue-arrival instead of the cockpit polling), native `EventSource`, and kage already does SSE for chat. But YAGNI for one local user whose rails change slowly; polling is enough for v1. Named-not-built; also *depends on* the ThreadingHTTPServer move (a long-lived SSE rail connection would otherwise pin the single thread). ([SSE dashboards 2026](https://medium.com/@coders.stop/building-a-live-dashboard-with-sse-because-your-users-deserve-real-time-updates-without-breaking-fb0a397bdcc6))
- **D · htmx/Alpine — REJECTED (jugaad call).** The cockpit is already self-contained vanilla JS that must run in a CDN-blocked artifact sandbox; a framework dependency breaks that constraint for zero gain. Vanilla `fetch`/`EventSource` is the right zero-dependency path. ([htmx vs alpine vs vanilla](http://aidev.fit/en/compare/htmx-vs-alpine-vs-vanilla-js.html)) *Recorded so the decision isn't re-litigated.*

**Cold review 3 (independent subagent, 2026-07-17): GO-WITH-CHANGES → addendum accepted.** Full thread-safety audit of A against the real code came back essentially clean (SQLite already per-call-connection; `runtime.*` read-only post-startup; mask map function-local; kage already multi-writer) — A is ADOPT, the only real item being the shared Chroma/embed client under reindex-vs-read. B corrected: token counts are discarded at 4 sites (a Slice-3 refactor, not "free"); `session_turns.tokens` is a fake `len//4` estimate today that B upgrades to the real count. C (defer SSE) and D (reject htmx) confirmed sound. All corrections folded above + into §3/§6.3.

---

### Status
**v3 — two independent cold reviews passed (GO-WITH-CHANGES), all findings folded in.** Design accepted; both invariants verified; the security model (Host-header + Bearer-in-header + no-persist provenance) and frontend↔endpoint two-way completeness are now closed. Two items for Chirag before Slice 1: the §10 open decisions (now 5, mostly recommended-defaults) and whether `/kage/privacy/allow` is two-step-in-cockpit vs CLI-only. Next gate before ANY code: switch the model (Opus → local Qwen3, per Chirag) and run **Slice 0** through the 7-step workflow — local writes, cloud reviews. Slices 1/2/3 each still owe their own security cold review at build time (identity wall / write chokepoints / mask map). Model switch happens before execution, as Chirag noted.
