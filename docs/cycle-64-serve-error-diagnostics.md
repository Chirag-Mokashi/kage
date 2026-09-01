# Cycle 64 — `kage serve` error diagnostics (and what B4 actually is)

*Status: **SHIPPED 2026-08-29, v3 pitch (two independent cold reviews) + a caught-live
test-race fix.** Slice 1 executed via the 7-step dev workflow: cloud wrote the exact spec,
local (Qwen3) reproduced it byte-identical (verified via whitespace-insensitive diff on
every fragment), applied to `src/kage/serve.py` and `tests/test_serve.py` via anchor-based
Bash script (not Edit/Write). All 4 sites (`:234`/`:384`/`:418`/`:446`) now write
`serve_request_failed`; the 5 new tests (`test_serve.py`) proved audit-write-on-failure at
each site, honest identity-omission at `:384`, and — the DoD's own explicit requirement —
that the client response survives even when `_write_audit` itself raises. One real bug
caught during test execution (not review): the first version of the `_record`-path test
asserted on `audit_calls` immediately after `urlopen().read()`, which can return before the
server-thread's post-response `_record()` call actually runs — a genuine 0-vs-1 race,
confirmed via direct reproduction with debug prints, fixed with a deterministic poll,
re-verified clean across 3 repeated runs. `docs/backlog.md`'s B4 entry rewritten: root
cause reopened, not fixed. 1501 passed + 5 xfailed (1506 collected — matches the documented
AST-vs-collected parametrize gap); `ruff` carries only the same 7 pre-existing findings in
`test_serve.py`, confirmed present before this change too; `git diff --stat src/` touches
only `serve.py`. Drafted 2026-08-28.
Research for this pitch re-ran B4's root cause against live code and a copy of the real
index. **The root cause recorded in `docs/backlog.md` does not reproduce.** This pitch
therefore proposes something different from what the backlog entry implies.

The v1→v2 review independently re-verified every factual claim below (call-site count,
the version pin, the `ids=`-vs-`where=` distinction) against live code and found them all
to hold — but found a real scope hole in v1's slice 1: it patched 2 of `serve.py`'s
exception-swallowing sites and missed `:418`, the SSE streaming path the cockpit actually
uses by default since Cycle 52 (`cockpit.html:2627` hardcodes `stream: true`
unconditionally). Shipping v1 as scoped would have left the cockpit's real, daily-use
failure path exactly as silent as it is today. v2 expanded to three sites and added an
`identity` field to the audit record to close a cross-identity exposure concern the same
review raised.

**The v2→v3 review, a fresh independent pass with no visibility into the v1→v2 review,
found that v2's own fix doesn't fully hold**, plus two smaller gaps — all four
independently re-verified against live code before being folded in:

- **The `identity` field claim is false at `:384` (the agent endpoint).** `_handle_agent`
  never reads `X-Kage-Identity`, and `engine.run_agent(task, cfg)` takes no identity
  parameter — `/v1/agent` is architecturally identity-blind today. Confirmed by direct
  read of `serve.py:374-386`. v2's "carries an explicit `identity` field (as above)"
  language claimed uniformity across all three sites without checking each site's actual
  variable scope — the same undercount shape Cycle 63 and Cycle 28.1 both hit on this
  exact kind of claim.
- **`serve.py` has 5 `except Exception` blocks, not 3** (`:234`, `:262`, `:384`, `:418`,
  `:446`). `:262` (screen-context AX/OCR fallback) is legitimately out of scope — it
  already degrades to a visible `"[screen content unavailable]"` marker per Cycle 61's
  design, not a silent zero-signal failure. `:446` (`_record`, wrapping
  `_session._record_owui_turn`) is genuinely in scope and was missed: `identity` is
  already a parameter there, and a session-history write failing silently is the exact
  pattern this cycle exists to close.
- **The traceback/PII resolution overclaims for chained exceptions.** Verified live: an
  inner exception's secret-bearing message does not appear in the outer exception's own
  `str()` (what's already sent to the client) when re-raised via `raise ... from inner` —
  but it **does** appear in `traceback.format_exc()`'s full causal chain. The two fields
  carry different content; the doc's "resolved" language covered only `exc_str`.
- **`_write_audit` can raise on a non-JSON-serializable value** — its `except OSError`
  does not catch a `TypeError` from `json.dumps`, contradicting its own "never raises"
  docstring. Confirmed by reading `privacy.py:16-23`. Not expected to fire given this
  pitch's fields are all plain strings, but the new logging call has no guard of its own,
  so *any* failure inside it — not just this one — would reach the client as nothing
  instead of today's clean error, silently breaking the pitch's own byte-identical-error
  DoD bullet.

All four resolved below (identity honestly scoped to two sites, `:446` added as a fourth
call site, PII language corrected to name both fields, the new logging wrapped so it
cannot itself break the client response).*

---

## Recommendation, first

**Build the diagnostics, not the fix.** B4 has sat in the backlog for 23 days marked
"probably the highest-value item on this list," and it is still unfixed for one concrete
reason that has nothing to do with difficulty: **every failing request destroys its own
evidence.** `serve.py:234` catches every exception and returns `str(exc)` — no traceback,
no exception type, no audit record. `traceback` is not even imported in that module. Three
days of a live server throwing deterministic 502s in August left **zero** durable
diagnostic record, which is exactly why Cycle 51 could name a mechanism but never the
trigger.

So the honest scope is: **make the next occurrence self-diagnosing**, and do *not* build
the speculative fix the backlog entry gestures at. The "obvious" fix (close the chroma
client so its System is rebuilt) turns out to require a 10-call-site seam change, and
every reproduction attempt below says it would be fixing something that is not currently
broken.

This is the skeptical value applied to kage's own record rather than to an outside source:
a prior finding that contradicts fresh hands-on evidence gets re-checked, not built upon.

---

## What B4 was believed to be

From `docs/backlog.md`, via `docs/cycle-51-cockpit-triage-part-two.md` (2026-08-05):

> `kage serve`'s long-lived process caches ChromaDB's `System` per-directory at process
> level and never re-reads disk; an out-of-process write (`remember`/`forget`/`reindex`/a
> Librarian approve) desyncs it, and every subsequent `/v1/chat/completions` call throws
> ChromaDB's own `Error finding id`.

That diagnosis was live and real — a `curl` reproduced `HTTP 502` 3/3, and restarting the
server cleared it 3/3. Nothing below disputes what was *observed*. What does not survive
re-testing is the **stated mechanism**.

---

## What the probes actually found

Seven probes, all against a **copy** of the real `~/.kage/chroma` (260 chunks, 98 notes,
768-dim) — the real index was never written to. Scripts listed in the appendix.

### Confirmed true

| # | Finding | Evidence |
|---|---|---|
| **C1** | The process-wide System cache is real. | `chromadb/api/shared_system_client.py:15` — `_identifier_to_system: ClassVar[Dict[str, System]]`, keyed by `persist_directory`. |
| **C2** | kage never closes a chroma client, so the refcount **never** reaches zero and the System is pinned for the life of the process. | 300 `_get_chroma()`-shaped calls drove the refcount `2 → 602`, monotonic, +2 per call (each `Client.__init__` also builds an `AdminClient`, and both increment). |
| **C3** | ChromaDB 1.5.9 **did not change** between the diagnosis and today — "upstream fixed it" is ruled out. | `git show c7c100c:uv.lock` (2026-08-05, the diagnosis commit) → `chromadb "1.5.9"`; identical at HEAD. |
| **C4** | The failing request logs nothing, at **four** relevant sites (of 5 total `except Exception` blocks in `serve.py`). | `serve.py:234-235` (`/v1/chat/completions`, non-streaming) and `:384-385` (`/v1/agent`) both do `self._send_json(502, {"error": f"...{exc}"})` — no traceback, no `_write_audit`, no stderr. `:418-419` (the SSE streaming path) is the same defect in a different shape: `_emit({"content": f"...stream interrupted -- {exc}"})` — headers are already flushed as `200` by the time this fires, so there is not even a status code to signal failure. `:446-447` (`_record`, wrapping `_session._record_owui_turn`) silently drops a session-history write on any exception. `log_message` is also overridden to a no-op (`serve.py:449`), so even the stdlib's default stderr access-log line is suppressed. **`:262`** (the screen-context AX/OCR fallback) is the 5th `except Exception` and is deliberately excluded — it already degrades to a visible `"[screen content unavailable]"` marker per Cycle 61's design, not a silent failure. Caught by the v1→v2 review: `cockpit.html:2627` hardcodes `stream: true` unconditionally, so `:418` is the path every real cockpit chat request takes, not `:234`. Caught by the v2→v3 review: `:446` was still missed after v2's "three sites" framing. |

### Does **not** reproduce

Every write shape the diagnosis names, executed from a genuinely separate process while a
long-lived process held the cached System, then re-read through kage's own
`_search_vec` call shape (`get(where=…)` then `query(where=…, n_results=…)`):

| Cross-process write | Long-lived reader saw | Verdict |
|---|---|---|
| `add` (≈ `kage remember`) | the new record, immediately | correct |
| `delete` of one note's 10 chunks (≈ `kage forget`) | count `260 → 250`, filtered query correct | correct |
| `delete_collection`, left empty | 0 rows, no error | correct |
| `delete_collection` + re-add all 260 chunks (≈ `kage reindex --force`) | all 260, correct ids | correct |
| 8 threads × 15 concurrent searches | 120/120 | 0 errors |

**The cached System re-reads cross-process writes correctly** as long as the collection is
re-fetched — which is exactly what kage does: `_get_chroma()` (`cli/__init__.py:228`) calls
`runtime.vector.collection()`, which builds a fresh client and calls
`get_or_create_collection` on **every** call. Nothing in kage caches a collection or a
client (the only module-level cache in `retrieval.py` is `_reranker_cache`, unrelated).

### The two genuine breakages found — neither is kage's call shape

- **A held collection handle dies across a `delete_collection`.** Reusing a collection
  object across a concurrent reindex raises
  `NotFoundError: Collection [c4cff892-…] does not exist`. Real and reproducible. kage
  re-fetches every call, so it does not hit this today — but nothing *enforces* that.
- **An unfiltered `.query()` can return a deleted id.** After a cross-process delete,
  `count()` and `.get(ids=…)` were both correct while a bare `.query()` still returned the
  deleted id — a genuinely stale vector segment. kage always passes a `where` filter, and
  every filtered query tested came back correct.

For completeness: ChromaDB's own suite raises the literal `Error finding id` from
`collection.query(ids=<deleted_id>, …)` (`chromadb/test/test_api.py:1900`). **kage never
passes `ids=` to `query`** — only `where`. So the one call shape known to produce that
exact string is not a shape kage makes.

### What that leaves

The 502s were real. The mechanism recorded for them is not confirmed, and the trigger was
never identified because it could not be — see C4. **B4's root cause should be treated as
reopened, not settled.**

---

## Scope — one slice

### Slice 1: `kage serve` failure paths record what actually failed

**Four** `except Exception` handlers in `serve.py` gain, before sending their error to the
client — `:234` (chat, non-streaming), `:384` (agent), `:418` (the SSE streaming path, the
one the cockpit actually uses by default since Cycle 52), and `:446` (`_record`, the
session-history write):

- an `_write_audit` record — `type: "serve_request_failed"`, plus `endpoint`, `exc_type`
  (the class name, not just `str(exc)`), `exc_str`, and `traceback.format_exc()`, and
  `identity` **where the site actually has one** (see below — `:234`, `:418`, `:446` do;
  `:384` does not)
- the same traceback to stderr, so it lands wherever `kage serve` is being watched
- the new logging wrapped in its own bare `except Exception: pass`, **around** the
  audit-write + stderr-print, so a failure inside the diagnostic itself (e.g. a
  non-serializable field reaching `_write_audit` — see the `_write_audit` note below)
  cannot suppress or replace the client-facing error the handler already produces

The client-facing error **does not change** — same string, same status/inline-text shape
per path. This is purely additive: a failure that today vanishes becomes a durable record
naming the raising frame. `:418` needs one adjustment the other three don't: headers are
already flushed as `200` by the time its handler runs, so there is no status code to
change — only the audit write is new there.

Stdlib `traceback` only; no new dependency; `_cli._write_audit` is the established seam
(`engine.py:63/112/167` are the pattern). ~20 lines across four call sites.

**Why this is the whole cycle:** it is the difference between "B4 recurs and we learn
nothing again" and "B4 recurs once and is then solvable." Cycle 37 and Cycle 30.3 are the
direct precedent — both replaced silent failure with an audited, visible one, and both
found real bugs immediately afterward.

**The identity field — honestly scoped, not claimed uniform.** `:234`, `:418`, and `:446`
all derive `identity` from `X-Kage-Identity` (or receive it as a parameter, `:446`'s case)
before their respective try/except. **`:384` does not** — `_handle_agent` never reads an
identity header, and `engine.run_agent(task, cfg)` takes no identity parameter at all;
`/v1/agent` is architecturally identity-blind today, a pre-existing gap this cycle does
not fix. Its `serve_request_failed` record ships without an `identity` field (or with
`identity: null`, made explicit rather than defaulted to a guessed value) — a smaller,
honest version of the same gap Cycle 49's `list_pending_approvals` fix chose over
guessing. Giving `/v1/agent` real identity awareness is out of scope here; if picked up,
it is its own cycle (backlog's C1/C2 neighborhood), not a line item inside this one.

**The PII question — two distinct fields, resolved separately.** Verified directly:
`traceback.format_exc()` does **not** capture local-variable values — a frame shows only
its file/line/function and the literal *source text* of the raising line, never an
interpolated value. `exc_str` (the exception's own `str()`) is the one place a query or
note fragment can appear when it was folded into the message itself (e.g.
`Error finding id: <the id>`) — and that content is **already sent to the client** today,
to the same identity that made the request, so writing it to `exc_str` creates no new
exposure by itself. The **`traceback` field is not the same content and can be strictly
larger**: verified live that a chained exception (`raise ... from inner`) can carry an
inner secret-bearing message into the full traceback text even when the outer exception's
own `str()` — what actually reaches the client — does not. So the traceback field carries
a real, if narrow, chance of surfacing more than what the client already saw.

What both fields share is the same destination: `audit.jsonl` is a single shared file
with no identity partition (confirmed: `_write_audit` in `cli/__init__.py:199` appends one
record per line, no per-identity split), so a `serve_request_failed` record from identity
A's session becomes readable from a later session running as identity B — the same class
of gap Cycle 61 found and fixed for `get_queue()`/`get_wall_integrity()`. Resolution: the
record carries an explicit `identity` field at the three sites that have one, so a future
identity-scoped audit read (already a named gap — backlog's A6) can filter it; this cycle
does not attempt to partition the file itself, matching Cycle 61's own precedent of
narrowing to what's provably safe rather than building the general mechanism inline.

**`_write_audit` itself can raise, and that's why the new logging is wrapped.** Its
`except OSError` (`privacy.py:22`) does not catch a `TypeError` from `json.dumps` on a
non-serializable value — contradicting its own "never raises" docstring. Every field this
cycle adds is a plain string, so this shouldn't fire in practice — but "shouldn't" is not
a guarantee, and an unwrapped call would mean any failure inside the new diagnostic code
reaches the client as nothing, silently breaking this cycle's own byte-identical-error
requirement. The wrapping `except Exception: pass` above is the fix; it is not a broader
fix to `_write_audit` itself, which stays out of scope.

---

## Deliberately **not** in this cycle

**Closing the chroma client / rebuilding the System per call.** This is the fix the
backlog entry implies, and it should not be built yet. Measured cost and shape:

- A collection object is **dead** after its client closes —
  `AttributeError: 'RustBindingsAPI' object has no attribute 'bindings'`. So
  `VectorIndex.collection()` cannot keep returning a bare collection; the seam would have
  to become a context manager, changing **all 10 call sites** (`notes.py:104`,
  `index.py:42`, `index.py:125`, `retrieval.py:55`, `forget.py:65`, `doctor.py:117`,
  `monitor.py:266`, `librarian.py:773`, `librarian.py:927`, plus the direct
  `PersistentClient` at `index.py:20` that bypasses the seam entirely).
- Runtime cost is genuinely small: a fresh System per search is **9.1ms** median vs
  **2.2ms** cached — `+6.9ms`, 4.1×, but **0.14–0.34%** of a 2–5s local answer.
- The concurrency risk it would introduce does **not** materialise: 8 threads ×
  40 open→search→close rounds, 320/320 clean, refcount returning to `{}`. (Measured at
  that scale only — not a proof of race-freedom.)

So it is affordable and probably harmless. It is still the wrong thing to build **now**,
because every reproduction attempt says it fixes nothing currently broken, and a
10-call-site seam change on speculation is precisely the over-scoping that forced Cycles
48 and 49 to be re-cut. Revisit it the moment slice 1 produces a traceback that implicates
chroma state.

Also out of scope: the refcount leak on its own (real, but costs `+0.1MB` RSS and `0` file
descriptors over 300 clients — cosmetic); any change to the 502 response body; anything in
`vector.py`, `retrieval.py`, or `index.py`.

---

## Options

1. **Slice 1 only, as scoped.** ~20 lines, four call sites, no client-visible behavior
   change.
   *Recommended.*
2. **Slice 1 + the context-manager refactor.** Closes the leak and restores chroma's own
   self-healing as insurance. Costs a 10-call-site change and `+6.9ms` per search for a
   benefit nothing currently demonstrates.
3. **Slice 1 + a standing reproduction harness** — run `kage serve` under real cockpit
   load for days with the new audit record armed, to catch B4 in the wild. Higher
   confidence, but it is a waiting game, not a build.
4. **Reopen B4 as diagnosis-only first** (the Cycle 47/51/63 shape) and ship no code.
   Cleanest bookkeeping, but slice 1 is small enough that withholding it just guarantees
   the next occurrence is also unreadable.

---

## Definition of done

- [x] All **four** `serve.py` failure paths (`:234` chat, `:384` agent, `:418` stream,
      `:446` `_record`) emit `serve_request_failed` with `endpoint`, `exc_type`,
      `exc_str`, and `traceback`, and to stderr; `identity` included at `:234`/`:418`/
      `:446`, explicitly omitted (not guessed) at `:384`
- [x] The client-facing error is byte-identical to today's at each of the four paths
      (regression test per path — the 502 body at `:234`/`:384`, the inline stream text
      at `:418`, silent return at `:446`) — including under an injected failure inside
      the new logging code itself (proves the wrapping guard actually protects the
      client response, not just the happy path)
- [x] A test proves the audit record is written on a raising request, at each of the
      four paths, with the real exception type — not merely that an error surfaced to
      the client
- [x] `docs/backlog.md`'s B4 entry rewritten: root cause **reopened**, with this doc's
      reproduction table as the evidence, replacing the current unqualified claim
- [x] `uv run pytest -q` green (1501 passed, 5 xfailed); `uvx ruff@0.16.2 check src/kage/
      tests/` — the 7 findings in `test_serve.py` are pre-existing, confirmed via `git
      stash` diff against the unmodified file; no new findings
- [x] `git diff --stat src/` touches `serve.py` only

---

## Appendix — probe inventory

Scratchpad, not committed. All read-only against a copy of `~/.kage/chroma`.

| Probe | Question | Result |
|---|---|---|
| `b4_probe.py` | Does a long-lived process see another's writes? | Yes — but a bare `.query()` returned a deleted id |
| `b4_probe2.py` | `delete` / `delete_collection`, synthetic | No reproduction |
| `b4_probe3.py` | Same, against a copy of the real index | No reproduction |
| `b4_probe4.py` | Full `reindex --force` + repopulate, warmed reader | No reproduction; held handle → `NotFoundError` |
| `b4_probe5.py` | Does never closing leak? Concurrency? | Refcount `2→602`; RSS `+0.1MB`; fds `+0`; 120 concurrent searches, 0 errors |
| `b4_probe6.py` | True cost of a genuinely fresh System | 9.1ms vs 2.2ms (`+6.9ms`) |
| `b4_probe7.py` | Is `close()` safe as a fix? | Collection dies after close; 320/320 concurrent close/reopen clean |

**Two probe-hygiene notes, both self-caught, both worth carrying forward.** `b4_probe.py`
printed `FIX WORKS? YES` from assertions (`count()`, `.get()`) that were *already passing
before* the fix — a false-pass of exactly the kind Cycle 63's cold review caught in
`test_ask_pipeline_drift.py`. And `b4_probe5.py`'s "fresh System" timing was invalid:
300 earlier unclosed clients pinned the refcount above zero, so `close()` never actually
evicted anything and the "fresh" path was measuring the cached one. `b4_probe6.py` asserts
`_identifier_to_system == []` before every cold measurement for that reason.
