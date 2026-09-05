# Cycle 66 — Hard ceilings + identity scope on read surfaces

*Status: **SHIPPED 2026-09-05, v0.65.0 (pitch doc itself at v7 after two pre-execution cold
review rounds). All four slices complete, DoD fully closed.** Slices 1
(server + client), 2, and 3 shipped and green; Slice 4 (security-critical, identity scoping)
shipped with two independent subagent security cold reviews (one on the core identity
parameter, one on wiring Cycle 61's deferred `queue`/`wall_integrity` dispatch through it),
both clean. Final full suite: 1526 passed, 5 xfailed (pre-existing), 3 failed (release-ritual
doc-currency gate, expected — closes automatically once a release is cut). Not yet released
(no version bump / CHANGELOG entry — that is `release-ritual`, a separate, gated step per
CLAUDE.md's "suggest, don't execute," awaiting explicit go-ahead). Scope agreed with Chirag
2026-09-05 after a full backlog inventory (66 open items) was cut down to a coherent
four-slice theme; three items were deliberately excluded — see §2.2.*

*Review history: **two independent subagent cold reviews on the pitch, one defect found
during execution, two mandatory security-critical subagent cold reviews during Slice 4's
implementation (both clean), and one consolidated whole-feature review after all four slices
shipped (found and fixed two documentation-drift issues, zero functional defects) — five
independent passes total.** Round 1: 0 fabricated claims, all citations verified, one gap
(config keys left unnamed) fixed. Round 2 caught a real design defect round 1 missed —
v2's slice-1 fix
(`_Handler.timeout`) does not bound the actual failure, since Python's stdlib handler timeout
only bounds idle socket I/O, not a synchronous in-handler hang (live-reproduced:
`Handler.timeout=2`, handler sleeps 5s, request still succeeds at 5.01s); round 2 also
corrected a wrong evidence citation and added a concrete test precedent for slice 4. **v4
corrects a defect in this pitch's own replacement design** — the corrected slice-1 sketch
used `with ThreadPoolExecutor(...) as ex:`, which does not bound anything, because
`Executor.__exit__` calls `shutdown(wait=True)` unconditionally and blocks until the abandoned
worker finishes. Found live while implementing slice 2 (1s deadline, 3s stall, caller exited
at 3.01s), not by reading the sketch. See §3 slice 1 and §1.1.*

*Discipline: 7-step dev-workflow gate. Local writes code/tests; cloud reviews every slice.
Slice 4 is security-critical and earns a subagent cold review on top of cloud-inline.*

---

## 1. Why this cycle exists

Two failure modes, one sentence each, both currently live:

1. **Nothing in kage's agent path has a ceiling.** A turn can hang for hours with no
   exception, no timeout that fires, and no error surfaced anywhere. Reproduced at
   **~3h11m** on 2026-09-02.
2. **Two read surfaces have no identity dimension at all**, while the data behind them is
   identity-partitioned. The identity wall is kage's core differentiator and it is silent
   when it is wrong.

They share a theme worth naming: **kage gives a confident signal that is wrong, or gives no
signal at all.** A hang is indistinguishable from work; `reachable: yes` is indistinguishable
from a working arm; an unscoped queue is indistinguishable from a correctly-scoped one.

### 1.1 The finding that reshaped slice 2 before drafting

The obvious framing — *"the Ollama call has no timeout, add one"* — **is wrong, and checking
the code before writing this pitch is what caught it.**

`engine.run_agent` **already sets one**: `urlopen(req, timeout=120)` (`engine.py:330`). A
**3h11m** hang happened anyway. `router.py:66-67`'s own docstring has documented this since
**2026-07-07**:

> *"Ollama can hang past a configured timeout with no exception ever raised."*

The mechanism this implies: `urllib`'s `timeout` is a **per-socket-operation** timeout, not a
total-duration budget. As long as the socket keeps becoming readable, no individual read
exceeds 120s and the call can run unbounded. **A larger or smaller `timeout=` value cannot
fix this.** What is needed is a **wall-clock deadline** enforced outside the socket layer.

Cycle 65 reached for that construction — `c1_path_check.py`'s `ThreadPoolExecutor` +
`future.result(timeout=CALL_TIMEOUT)`, run over 96 live agent calls on this machine the day
after the 3h11m hang. **v2 of this pitch cited that as proof the construction works. It is
not proof, and v4 retracts the claim:** 0 of those 96 calls ever entered the timeout branch,
so the bound was never exercised — and the form it uses (`with ThreadPoolExecutor(...) as
ex:`) is now known to be defective in exactly that untested branch (`docs/backlog.md`,
2026-09-05). The mechanism is still right; the *evidence* was fast calls completing normally,
which proves nothing about a hang. What the construction actually needed was established in
slice 2's execution, by inducing a real stall and timing when the exception reaches the
caller — see §3 slice 1.

---

## 2. What this cycle is and is not

### 2.1 Is
Four small, independently-shippable slices. Every one has a confirmed root cause already
written down; none requires new diagnosis.

### 2.2 Is NOT — three exclusions, each with a reason

- **NOT B4 (`kage serve`'s 502s).** Excluded because **it is not actionable.** The mechanism
  recorded since 2026-08-05 was *disproven* by Cycle 64's live probes (add/delete/
  delete_collection/`reindex --force`/8-thread concurrency all read back correctly), and
  Cycle 64 already shipped the diagnostics (`serve_request_failed` audit records with full
  tracebacks at all 4 swallowing sites). There is nothing left to fix until it recurs and
  the audit record says what actually broke. Inventing a fix for a mechanism nothing
  demonstrates is broken is how a cycle ships a regression.
- **NOT A7 (calendar-write identity references).** It is a **schema change plus
  backwards-compat migration for existing proposal files** on the HITL *write* path — a
  different discipline (REAL-SCHEMA TEST RULE, file migration, write-arm security review).
  Bundling a migration with timeout fixes is precisely how Cycles 48 and 49 were each
  re-cut after cold review. It earns its own cycle.
- **NOT "start SearXNG."** The websearch arm is dead because the service is not running —
  an environment fact, not a defect. Slice 3 fixes the *lie about it*, not the outage.

---

## 3. The slices

### Slice 1 — `/v1/agent` has no timeout on either end — ✅ **FULLY EXECUTED 2026-09-05** *(mechanical)*

**Confirmed by reading both ends, not assumed:**
- `serve.py:487` — `ThreadingHTTPServer((host, port), _Handler)`; `.timeout` is never set, so
  Python's default `None` holds a request open indefinitely.
- `static/cockpit.html` `agentSend()` — `fetch('/v1/agent', {...})` with **no
  `AbortController`, no `signal`**.

A genuinely stuck task and a legitimately long one are indistinguishable to the cockpit —
both render "…running…" forever. This is not a ceiling that is too low; **there is no
ceiling to tune.**

**DESIGN CORRECTION (second independent cold review, 2026-09-05 — a real defect, not a
phrasing note, caught before WRITE rather than after shipping a fix that fixes nothing).**
v1 of this slice proposed `_Handler.timeout = cfg.get("agent_request_timeout", 300)` on the
theory that it bounds the request. **It does not, and this was proven live, not just argued:**

```
Handler.timeout = 2   # a 2-SECOND bound, deliberately tiny
do_GET: sleep(5), then respond 200
-> result: HTTP 200 after 5.01s
```

`BaseHTTPRequestHandler.timeout` (via `socketserver.StreamRequestHandler.setup()`) calls
`self.connection.settimeout(self.timeout)` on the **client TCP socket** — it bounds idle
reads/writes on that connection (a slow or stalled client), not the wall-clock duration of
whatever Python code the handler runs between reading the request and writing the response.
`serve.py:408` calls `engine.run_agent(task, self.cfg)` **synchronously inside `do_POST`**
with zero socket activity while it runs — exactly the scenario `.timeout` cannot see. Setting
it to any value, 300 or otherwise, does not fire for this failure mode.

**Corrected design: bound the handler's own execution, not the idle socket** — the same
wall-clock-deadline construction Slice 2 already uses for the Ollama call, one layer up:

**Use the exact form slice 2 shipped (`engine.py:343-351`), NOT a `with` block:**

**Import gap (round-3 cold review, 2026-09-05 — caught by running the review, not by
reading the sketch): `serve.py` imports neither name this block needs.** Grepped the whole
file — zero hits for `ThreadPoolExecutor` or `concurrent.futures`. The implementation step
must add, at `serve.py`'s top-level imports:

```python
from concurrent.futures import ThreadPoolExecutor, TimeoutError as _FutTimeout
```

```python
_executor = ThreadPoolExecutor(max_workers=1)
try:
    result = _executor.submit(engine.run_agent, task, self.cfg).result(
        timeout=self.cfg.get("agent_request_timeout", 300))
except _FutTimeout as exc:
    _executor.shutdown(wait=False)          # MUST be wait=False, and MUST be explicit
    self._log_serve_failure("/v1/agent", exc)
    self._send_json(504, {"error": "agent request exceeded agent_request_timeout"})
    return
_executor.shutdown(wait=True)
```

**Why no `with` — this is load-bearing, not style.** `Executor.__exit__` calls
`shutdown(wait=True)` unconditionally, so a `with`-wrapped executor blocks on exit until the
abandoned worker thread finishes. The `except` branch is entered on time and the block still
does not exit until the hang resolves — which on the real 3h11m failure means the deadline
does nothing at all. Live-reproduced during slice 2: 1s deadline, 3s induced stall, caller
exited at **3.01s** with the `with`; at **1.01s** without it. A test that only asserts the
exception type passes against both.

**Exception ordering (a real spec gap, not a detail).** `_handle_agent` (`serve.py:399-412`)
already wraps `engine.run_agent` in `except Exception` → `_log_serve_failure` + **502**. Two
consequences the implementation step must settle explicitly:
- the new `_FutTimeout` branch must be ordered **before** that generic handler, or the 504
  never fires;
- `OllamaDeadlineExceeded` (slice 2, already shipped) currently reaches that generic handler
  and surfaces as a 502 `agent: Ollama call exceeded...`. Decide deliberately whether it also
  earns a 504 — do not let it be decided by exception-clause ordering.

**Slice 1 is NOT merely a backstop — corrected now that slice 2 has shipped and the inner
bounds are real numbers.** `run_agent` loops `max_steps=10` (`engine.py:300`), and each step
costs one Ollama call (now ≤`agent_ollama_deadline`, 150s) plus **one or more** bash calls
(each ≤`agent_bash_timeout`, 120s — the inner `for tc in tool_calls` loop has no per-step
cap). So a run in which *every inner bound is respected* can still legitimately occupy at
least `10 × (150 + 120) = 2700s` — **45 minutes**, and more with multiple tool calls per step.
Nothing bounds that accumulation today. That, not a redundant second guard, is what slice 1
actually buys.

With that said, the two bounds are genuinely dependent and the pitch should say so plainly:
**slice 1's bound sits above slice 2's inner Ollama deadline** — if Ollama itself is what hangs, slice 2's 150s deadline
fires first and produces the specific error; slice 1's 300s exists for a hang anywhere else
in `run_agent`'s loop (a slow bash step past `agent_bash_timeout`, or between steps) that
slice 2's Ollama-scoped deadline would not catch.

Client-side: `AbortController` at a matching or slightly longer bound than
`agent_request_timeout`, so the server-side `ThreadPoolExecutor` deadline — now real — fires
first and produces the specific `504`, not a generic client-aborted error.

**Pass criterion (pre-registered, corrected):** a deliberately-stalled `run_agent()` call
(inject a `time.sleep()` past the deadline in the test double, not a stalled socket — a
stalled-socket test would not have caught this defect and must not be the only test written)
surfaces a `504` within `agent_request_timeout`, and a legitimately long agent run (measured
real ceiling: **31.7s max, p99 18.3s, p95 9.7s across 1770 real trials**, excluding the one
confirmed 3h11m hang — `scripts/probes/cycle65/phase_c_harvest.jsonl`) still completes. Both
directions tested — a bound that kills real work is a regression, not a fix.

**✅ Server-side shipped 2026-09-05.** `serve.py` imports `ThreadPoolExecutor` and
`TimeoutError as _FutTimeout`; `_handle_agent` uses the bare-executor form (no `with`),
catching `_FutTimeout` (504, `shutdown(wait=False)`), `engine.OllamaDeadlineExceeded` (504,
ordered before the generic clause so it isn't shadowed), and the existing generic `Exception`
(502, unchanged) — settling the open 504-vs-502 question stated below by giving both ceiling
exceptions 504 and reserving 502 for "something else raised." 3 tests added to
`tests/test_agent.py` (32 pass in that file; 1515 pass full-suite, 2 pre-existing doc-currency
failures unrelated — see DoD).

**Mutation-tested, and the first attempt at the load-bearing test was itself wrong — caught
only by running it, not by review.** The initial test asserted on the CLIENT's own request
latency, on the theory this would distinguish the bare-executor fix from the `with`-wrapped
defect (the same pattern slice 2 used). It does not: `serve.py` writes the full HTTP response
to the client *before* `return` triggers a `with` block's `__exit__()`, so a single request's
observed latency cannot see the server thread still blocked afterward in
`shutdown(wait=True)`. Confirmed live: reintroducing the `with`-wrapped mutant, the original
test still passed in 2.04s. Fixed by adding a second, unrelated `GET /v1/models` probe
immediately after the first request and asserting *its* latency — this is what actually
detects the blocked accept-thread on `live_server`'s single-threaded `HTTPServer`. Re-verified
both directions: **fails** against the `with`-block mutant (2.54s, the queued second request
pays for it), **passes** against the shipped fix (0.86s total). Logged to `kage-corrections`
as a pattern: a timing assertion proves what it claims only when the resource being freed and
the thing being measured sit on the same side of the boundary; porting a passing pattern
across a client/server boundary needs re-verifying, not just re-using.

**Config key:** `agent_request_timeout` (new, default **300s**), following the precedent of
`agent_bash_timeout` (Cycle 54) and `ollama_num_ctx` — named and config-driven, not a literal
invented at write time. Cycle 54's own bug (a hardcoded 15s bash ceiling that killed real
`kage reindex`/`kage scout run` calls) is the direct precedent for why.

**✅ Client-side shipped 2026-09-05.** `agentSend()` in `static/cockpit.html` now creates an
`AbortController`, wires `signal: controller.signal` into the real `/v1/agent` fetch call,
and aborts at **310000ms (310s)** — 10s above the server's 300s default, so the server's
specific 504 wins the race instead of a generic client-side abort. The `catch` block
distinguishes `e.name === 'AbortError'` (renders "agent request exceeded the configured
timeout") from any other error (unchanged generic message). `clearTimeout(timeoutId)` runs
first in `finally`, before `sendBtn.disabled = false`, so the timer never leaks past a normal
completion — the same class of leak Cycle 52 found and fixed for an unrelated `setInterval`.

5 tests in a new `tests/test_cockpit_agent_abort.py`, using the same regex-extraction
convention `test_cockpit_render.py`/`test_cockpit_receipt.py` already use for JS in this
file — but as **string-presence assertions on the extracted source, not an eval in Node**,
since `agentSend()` is not a pure function (it does DOM/fetch/closures), and evaluating it in
isolation would repeat the exact "fragment not real thing" trap that shipped
`agentReceiptHtml` broken through a full release (`feedback_test_dont_just_research`-adjacent
lesson, same repo). One test specifically checks the `signal` property is wired inside the
*real* `/v1/agent` fetch call block, not just present somewhere in the function — closing
that same reachability gap directly. One test cross-checks the client's 310000ms against
`serve.py`'s own `agent_request_timeout` default via a second regex, so the two values can't
silently drift apart. **Mutation-tested:** all 5 fail against the pre-fix `agentSend()`, all 5
pass against the shipped version — confirmed by literally reverting the file and re-running
before trusting the tests. `node -e` script-parse of every inline `<script>` block confirmed
after every edit and every revert.

### Slice 2 — a wall-clock deadline on the Ollama call — ✅ **EXECUTED 2026-09-05** *(mechanical, but see §1.1)*

Per §1.1, the existing `timeout=120` is a socket timeout and demonstrably does not bound
total duration. Add a deadline enforced **outside** the socket — the construction Cycle 65
already proved on this machine.

**Stated honestly, in the pitch rather than discovered later: this is a MITIGATION, not a
root cause.** Which layer actually stalls — Ollama's scheduler/Metal queue, the HTTP read, or
something else — remains unknown. This converts a silent multi-hour stall into a visible,
audited error. It does not explain it. The backlog entry stays open, re-scoped to "root-cause
the hang," not closed by this cycle.

**Pass criterion:** a synthetically-stalled Ollama endpoint causes the call to fail with an
audited error within the deadline, and normal turns are unaffected. **Mutation check:**
revert the deadline and confirm the same test hangs — otherwise the test proves nothing.

**✅ Shipped 2026-09-05.** `engine.OllamaDeadlineExceeded` + the bare-executor construction at
`engine.py:343-351`; `agent_ollama_deadline` read at `engine.py:316`. 3 tests added to
`tests/test_agent.py` (29 pass in that file), including one that asserts the caller returns
*within* the deadline under an induced stall — the assertion that distinguishes the working
form from the `with`-block form, and the reason this slice's own design defect was caught
here rather than in production. Not audited yet: the exception currently surfaces through
`serve.py`'s generic `except Exception` as a 502 — settled in slice 1.

**Config key:** `agent_ollama_deadline` (new, default **150s**). **Evidence corrected
(second cold review, 2026-09-05):** v2 cited "~65s+" as the observed real-run ceiling, sourced
from harness log lines like `(65s elapsed)` — those are **cumulative sweep-elapsed time**
(`elapsed = time.time() - t0`, fixed at the sweep's start; `harness.py:195-223`), not per-call
duration, and were misread. The real per-call ceiling, computed directly from `duration_s`
across all 1770 real trials in `scripts/probes/cycle65/phase_c_harvest.jsonl`: **max 31.7s,
p99 18.3s, p95 9.7s**, excluding the one confirmed 3h11m hang. 150s is a ~4.7x margin above
the real max — *more* comfortable than believed, not less, so the default is unchanged; only
the cited evidence was wrong. Below slice 1's 300s outer bound, so this fires first and gives
the more specific error, per slice 1's corrected design above. Note: Cycle 65's own proven
construction (`c1_path_check.py:41`) used `CALL_TIMEOUT = 180` — only the *mechanism* is
inherited from that proof, not the value; 150s is this slice's own choice, stated as such
rather than implied to be the already-proven number.

### Slice 3 — `kage websearch status` reports health it never checked — ✅ **EXECUTED 2026-09-05** *(mechanical)*

`cli/commands/websearch.py:74` calls `_arms._check_arm_health("websearch")`. For an `http` transport
(`arms.py:490-497`) that does exactly one thing: `_http._get(base_url, ...)` and returns
`True` if nothing raised. **It never issues a search query.** So a SearXNG that is up and
returning zero results for every query reports `reachable: yes` — which is what the
2026-08-04 entry recorded.

**Pass criterion:** the status command distinguishes *"the server answers"* from *"the server
returns results"*, and says which. Naming the weaker guarantee honestly is an acceptable
outcome; silently implying the stronger one is not.

**Scope guard:** `_check_arm_health` is shared by every `http`-transport arm. Do **not**
change its contract for all callers — the enumerated call sites must be listed in the
implementation step and re-grepped independently by the reviewer (INVARIANT ENUMERATION RULE).

**✅ Shipped 2026-09-05.** `_check_arm_health` was left untouched; a new
`websearch.check_functional(base_url, timeout=10.0)` issues a real query and returns whether
any of `results`/`answers`/`infoboxes` came back. `kage websearch status` now prints a third
line: `functional: yes | no | unknown (unreachable)`, and **only calls `check_functional` when
`reachable` is true** — the regression test asserting that short-circuit is the load-bearing
one. 7 tests added across `tests/test_websearch.py` (4) and `tests/test_cli.py` (3).

### Slice 4 — A6: queue + audit have no identity dimension — ✅ **EXECUTED 2026-09-05** *(SECURITY-CRITICAL)*

**Confirmed signatures:**
- `webapi.get_queue()` (`webapi.py:480`) — takes no identity parameter at all
- `webapi.get_audit(day, kind, fail_only, limit)` (`webapi.py:426`) — no identity dimension

**Correction (2026-09-05, before writing any spec): the claim above that "the live log
carries `family`/`school`/`personal` records" is wrong, and was checked directly rather than
trusted from `docs/backlog.md`, which made the same claim.** A direct scan of the real
`~/.kage/audit.jsonl` found identity present on almost no records: 1 `arm_call` record out of
~200 sampled; the dominant types (`quota_check` 172, `chat_dispatch`, `calendar_write`) carry
none at all. The fix below is still correct and still closes the real vulnerability (a
caller that filters by identity gets a safe, if sparse, answer — never a cross-identity
leak), but an identity-scoped audit view will be honestly near-empty until a separate,
larger instrumentation project threads identity through every audit-writing call site.
Logged as a new backlog item, not fixed here.

- `webapi.get_wall_integrity()` (`webapi.py:1051`) — reports per-identity counts, accepts no
  identity filter

**Second correction, also found before writing any spec: two of `get_queue`'s four
sub-sources carry no identity field in their current schema at all.** `calendar_write.
get_queue()`'s underlying `propose_create()` has no identity parameter (confirmed by reading
its signature — this is exactly A7, already excluded from this cycle in §2.2), and
`gate.load_queue()`'s privacy-queue entries carry only `id`/`value`/`type`/`placeholder`/
`source`/`ts`/`status` — no identity field either. The pitch's original framing assumed all
of `get_queue`'s data could be filtered the way Cycle 61's `get_sessions`/`get_warm`
precedent could; that assumption doesn't hold for these two sub-sources. Both are excluded
(fail closed) under an identity filter rather than guessed at or left unfiltered — stated
explicitly in the shipped code as a one-line comment at each site, not left silent.

This is the same class Cycle 61's security review caught, and that review's workaround is
still in place: the screen-context dispatch was narrowed to `limits` only, with
`queue`/`wall_integrity` explicitly *"not wired until they're identity-scoped"*
(`docs/cycle-61-live-screen-context.md:259`). **Fixing A6 therefore also unblocks a feature
Cycle 61 deliberately deferred** — a real second payoff, not a speculative one.

**Confirmed by independent cold review (2026-09-05): this slice is not this pitch's
invention — `docs/backlog.md` already contains an unnumbered "Suggested cycle grouping"
section specifying this exact scope**, including a THIRD payoff beyond Cycle 61's dispatch:
*"any new HITL surface, ambient or voice, must render the approval queue — and would leak
across identities in exactly the way Cycle 61's cold review already caught once."* That
section also explicitly warns to keep `PreToolUse`/ambient-HITL **out** of this grouping —
consistent with this pitch's own scope, independently arrived at.

**Pass criterion:** each surface takes an identity and returns only that identity's rows,
proven by a test that fails against the pre-fix code (mutation-tested, per Cycle 58's lesson
where a regression test passed against the broken version). A cross-identity read must be
demonstrably impossible, not merely absent from the happy path.

**Not greenfield test-writing (second cold review, 2026-09-05):** `tests/test_webapi.py:122`
(`test_get_sessions_scopes_by_identity`) and `:309` (`test_get_warm_scopes_by_identity`) are
the exact pattern needed — insert rows under two identities via the real `webapi_home`
fixture, call the function once per identity, assert cross-contamination is impossible. The
implementation step should point at these directly rather than have local invent the pattern.

**Review requirement:** subagent cold review against the real repo, in addition to
cloud-inline review — the standing rule for egress/identity/auth work.

**✅ Shipped 2026-09-05, third code-level finding before any spec was written: a real
shadowing bug.** `get_wall_integrity()`'s existing internal loop variables were both already
named `identity` — adding a same-named parameter without renaming them would have silently
shadowed it, making the filter appear wired while actually doing nothing. Caught by reading
the function body directly before writing the spec, not by testing after the fact; the shipped
version renames the two internal uses to `rec_identity`/`registry_identity`/`ident_label` and
the spec given to local stated this explicitly as a hard requirement, not left to inference.

All three functions now take `identity: str | None = None` (default preserves every existing
caller's behavior — none of the real call sites in `serve.py`/`tests/` pass this new
parameter today, confirmed by enumeration, so this is purely additive). 5 new tests in
`tests/test_webapi.py`, following the file's own established conventions exactly (real
`audit.jsonl` writes via `webapi_home` for `get_audit`/`get_wall_integrity`, matching
`monkeypatch.setattr(webapi._lib, ...)`/`webapi._gate`/`webapi._calendar_write` stubs for
`get_queue`, matching the file's own pre-existing `test_get_queue_all_empty_when_no_sources`
pattern rather than introducing a different style). **Mutation-tested twice, not once:** a
coarse mutant (identity parameter removed entirely) makes all 5 new tests fail with
`TypeError`; a second, surgical mutant (parameter kept, but the fail-closed
calendar/privacy/delete-action exclusions silently dropped) was built specifically to prove
the tests catch the actual novel security decision, not merely the presence of a parameter —
confirmed all 3 relevant tests fail against it. 217/217 relevant tests pass on the shipped
code (`test_webapi.py` + `test_serve.py` + `test_calendar_write.py`), zero regressions.

`docs/backlog.md`'s A6 entry marked done, its own false claim corrected in place, and a new
entry added for the audit-instrumentation gap this slice's own pre-work surfaced (most
audit record types carry no identity field — a separate, larger, unfixed problem).

**✅ Mandatory security-critical subagent cold review PASSED, 2026-09-05 — no defects found.**
Independently re-derived every claim above against the real repo rather than trusting this
doc: confirmed the `write_identity=None` fail-closed exclusion for delete/read-only/
registry-corrupt librarian rows, confirmed `learn_items`' producer (`learn.py`'s
`run_learning_pass`) is genuinely non-identity data by reading it directly (queries only
`project = "kage-corrections"`, no identity dimension anywhere), confirmed the
`get_wall_integrity` shadowing-bug rename is complete (grepped the full function body for
any remaining bare `identity` use), confirmed `serve.py`'s three routes call all three
functions with zero args today (unchanged, intentional — the owner's own cockpit UI is a
different, out-of-scope threat surface from the machine-to-machine `get_screen_view` path
this slice actually protects). **Ran its own independent mutation test**, not just re-reading
mine: `git stash`ed `webapi.py` alone, confirmed all 5 new tests fail with `TypeError` against
the pre-fix code, `git stash pop`, re-confirmed 114/114 green and `git status` clean. Judged
both already-acknowledged limitations (audit-instrumentation gap, `get_screen_view` not yet
wired) as accurately stated, not understated. Zero changes recommended.

**✅ Cycle 61's deferred dispatch wired, 2026-09-05.** `get_screen_view(view_id, identity)`
now takes a required `identity` parameter; `_VIEW_HANDLERS`'s type changed from
`Callable[[], object]` to `Callable[[str], object]`, with `"queue": get_queue` and
`"wall_integrity": get_wall_integrity` added alongside the unchanged `"limits"` entry
(wrapped in `lambda identity: get_limits()` since limits stay identity-agnostic, Cycle 61's
own settled decision). `serve.py`'s `_capture_screen_context` — which already had `identity`
in scope but wasn't threading it — now passes it straight through. The old ponytail comment
marking this as deferred is removed; the upgrade path it named is done. 4 tests
updated/added in `tests/test_webapi.py`, 4 in `tests/test_serve.py` (one brand new:
`test_capture_screen_context_threads_identity_to_get_screen_view`, a spy proving the actual
identity value survives the call unchanged — the specific thing an argument-order or
wrong-default bug would break). **Mutation-tested twice:** hardcoded `serve.py`'s call to
always pass `"personal"` regardless of the real active identity — the threading test caught
it; separately dropped `"queue"`'s filter inside `_VIEW_HANDLERS` — the identity-scoping test
caught that too. Both restored, 251/251 relevant tests green.

**Second mandatory security-critical subagent cold review PASSED, 2026-09-05 — no defect
found**, with one finding worth recording explicitly rather than silently accepting: identity
in this whole path (`X-Kage-Identity` HTTP header, `serve.py` ~line 249) is **client-supplied,
not server-derived from an authenticated session** — meaning the actual trust boundary this
wiring inherits, not introduces, is "the single localhost bearer-token-authed user's own
declared identity tab," not a cryptographic identity guarantee. The review confirmed this is
pre-existing (every other identity-scoped route in `serve.py`, e.g. `/kage/monitor/*`, and
the cockpit's own `window.curId` already work this way) and unchanged by this slice — not a
regression, but flagged here as the honest description of what "identity-scoped" actually
means on this specific machine (single owner, no multi-tenant threat model), should it ever
need re-examining for a different deployment shape. The reviewer independently mutation-tested
the fix itself (temporarily dropped `"queue"`'s filter, confirmed the test catches it, restored
byte-exact, confirmed clean `git status`) rather than trusting my own mutation test's report.

---

## 4. Definition of done

- [x] Slice 1 — server-side wall-clock deadline shipped (NOT `_Handler.timeout`; NOT a `with`-wrapped executor — both defects proven by live reproduction); mutation-tested against the exact `with`-block regression via a follow-up-request probe, after the first test attempt was itself proven not to catch it
- [x] Slice 1 — the 504-vs-502 ordering decided: `_FutTimeout` and `OllamaDeadlineExceeded` both -> 504 (a ceiling fired), generic `Exception` unchanged at 502 (something else raised)
- [x] Slice 1 — client-side `AbortController` in `static/cockpit.html`'s `agentSend()`, mutation-tested against the pre-fix file
- [x] Slice 2 — wall-clock deadline shipped; the test asserts the caller returns *within* the deadline under an induced stall, which is what distinguishes it from the defective form
- [x] Slice 2 — backlog entry **re-scoped, not closed**: "root-cause the hang" stays open (confirmed in `docs/backlog.md` — the mitigation is stated as a mitigation, not a fix, and the entry stays unstruck)
- [x] Slice 3 — status distinguishes reachable from functional; `_check_arm_health` left unchanged, so no shared-contract enumeration was needed
- [x] Slice 4 — identity parameter on all three surfaces, each with a test that fails pre-fix (5 tests, double mutation-tested: coarse `TypeError` mutant + surgical fail-closed-logic-removed mutant)
- [x] Slice 4 — subagent cold review passed (2026-09-05, zero defects found, independently re-verified every claim + ran its own mutation test)
- [x] Cycle 61's deferred `queue`/`wall_integrity` screen-context dispatch re-evaluated now that A6 is fixed — **wired**, not deferred further; its own second mandatory security cold review also passed clean (2026-09-05)
- [x] Full suite green (`uv run pytest -q`): final run after all four slices + the Cycle 61 wiring follow-up: **1526 passed**, 5 xfailed (pre-existing D1/D2/D3 markers), 3 failed -- all 3 are the release-ritual's own doc-currency enforcement (test counts + new-file listing), expected mid-cycle per dev-workflow's gated step 8, not a regression, and will close automatically once the release ritual runs. FULL-SUITE VERIFICATION RULE applied after every slice touching server/socket or shared static-asset state.
- [x] Two stale backlog entries struck (`'reply'` gmail trigger, `kage ask --limit 0`) — both re-verified 2026-09-05 by direct code read (not by trusting the earlier claim) and struck in `docs/backlog.md`
- [x] `docs/backlog.md` updated with anything found but not fixed — the latent `with ThreadPoolExecutor` defect in `scripts/probes/cycle65/c1_path_check.py` is recorded (2026-09-05); not fixed, those probes are retired

## 4.5. Consolidated whole-feature cold review (2026-09-05)

Per this project's standing rule that a whole feature gets one consolidated subagent cold
review before it's considered done — distinct from the four per-slice reviews and the two
security-critical reviews already run during Slice 4 — a fifth, independent pass reviewed the
entire cycle's diff together, specifically hunting for cross-slice interactions and doc/code
drift that a per-file or per-slice review has no reason to catch.

**Verdict: no functional defects.** Every slice's code matched the doc's own claims exactly
(citations, line numbers, evidence numbers independently recomputed); the cross-slice
exception flow between Slice 1's outer `_FutTimeout`/`OllamaDeadlineExceeded` handling and
Slice 2's inner deadline was traced and confirmed correct, including confirming
`OllamaDeadlineExceeded` and `_FutTimeout` share no inheritance relationship that could cause
clause-ordering ambiguity; nothing outside Slice 4 touches `_VIEW_HANDLERS`/`get_screen_view`;
full suite reconfirmed at 1526 passed / 5 pre-existing xfailed / 3 pre-existing doc-currency
failures, nothing else broken.

**Two real documentation-drift findings, both fixed on the spot:**
1. `docs/backlog.md`'s "Suggested cycle grouping" section (§ near A6) still marked item 2
   (Cycle 61's `_VIEW_HANDLERS` wiring) as "Still open" — stale from before the wiring
   follow-up was done later in the same session. Corrected to reflect all three grouped
   items closed.
2. `static/cockpit.html`'s `send()` still carried a comment claiming `queue`/`wall_integrity`
   "were dropped... this dispatch has no identity parameter to scope them" — no longer true
   once Slice 4's wiring shipped. No functional bug (`screenView` was and remains hardcoded
   to `'limits'` regardless), but the comment misdescribed the system. Rewritten to state the
   real, current reason the client still requests only `'limits'`: expanding what a live chat
   turn self-reports is a separate product decision, not a safety constraint anymore.

One minor documentation-precision note, not treated as a defect: Slice 2's evidence numbers
(31.7s max / p99 18.3s / p95 9.7s) measure a full `run_agent()` task's duration in the source
dataset, not a single Ollama call in isolation — still a valid, conservative upper bound (a
call can't outlast the task containing it), just imprecisely labeled. Left as-is; the 150s
default is not undermined by this.

This is exactly the review class — integration across files a per-slice pass never opens —
that this project's own history shows catches real drift per-slice reviews miss. Confirmed
again here, on documentation rather than logic this time.

## 5. Risks

- **Slice 2 mitigates without explaining.** Accepted deliberately and stated in §3. The risk
  is that a visible timeout *feels* like closure and the real hang is never chased. The DoD
  item keeping the entry open exists to prevent exactly that.
- **A bound that is too aggressive breaks real work.** Cycle 54 already shipped this exact
  bug in reverse — a hardcoded 15s agent-bash timeout that killed real tasks. Both slices 1
  and 2 must test the long-but-legitimate direction, not only the stalled one.
- **Slice 3 could over-reach into `_check_arm_health` and change behaviour for every http
  arm.** Guarded by the enumeration requirement.
- **Slice 4 touches the identity wall.** Highest-impact surface in the codebase; hence the
  mandatory subagent review and the mutation-tested pass criterion.

## 6. Ponytail ceiling

`ponytail:` slice 2's deadline is a **watchdog, not a cure** — it bounds a symptom whose
mechanism is unidentified, and it will fire identically whether the cause is Ollama's
scheduler, a Metal stall, or a socket that never closes. Upgrade path when it bites:
instrument which layer is blocked at the moment the deadline fires (thread stack at timeout,
plus Ollama's own server log correlated by timestamp) rather than widening the bound. Not
built here — one confirmed occurrence in ~885 calls does not yet justify the instrumentation.
