# Cycle 48 — Cockpit bug fixes, Part 1 of 3: the confirmed-and-bounded set

*Status: **SHIPPED** (commit `f34eaea`, 2026-08-02; released as v0.48.0; pushed to `origin/main` 2026-08-02). Pitch v3 (cloud-authored). Five cold reviews total — four on the pitch, plus one consolidated pre-merge pass on the applied diff that caught an `int(timeout)` truncation bug. Cycles 49–50 carry the remaining items.*
*Date: 2026-08-02*
*Predecessor: `docs/cycle-47-cockpit-triage.md` (diagnosis only, complete).*
*Successors: Cycle 49 (confirmed but complex), Cycle 50 (needs more diagnosis). Numbers reserved below.*

> **Renumbering note, added 2026-08-02 after Cycle 49 was drafted.** The "needs more
> diagnosis" bucket this document calls **Cycle 50** is now **Cycle 51**. Cycle 49 v3 cut
> the thinking stream (#12) into its own fully-specified pitch, which took the number 50
> (`docs/cycle-50-thinking-stream.md`) under the draft-time numbering rule. Every "Cycle 50"
> reference below means Cycle 51. Recorded rather than silently rewritten, so the number is
> not reused without a trace.
*Discipline: 7-step dev-workflow gate per slice. Local writes all code and tests; cloud reviews every slice.*

> **v3 changelog — re-scoped after cold review #4.**
>
> v1 and v2 tried to fix the whole 16-item list in one cycle. Four cold reviews later
> the conclusion is that the list is not one cycle's worth of work and pretending
> otherwise is what produced two broken pitches. Splitting into three.
>
> **This document now contains only items that meet a hard inclusion bar** (below).
> Everything else moved to Cycle 49 or Cycle 50 — not dropped, and in several cases
> *upgraded* in priority on the way out.
>
> Substantive corrections carried in from review #4:
> - **#12 was closed wrongly, and it is the highest-value item on the whole list.** The
>   thinking-token pipeline is already built end to end; the cockpit just never asks for
>   it. Cycle 47 recorded this and v2 compressed it away. Moved to **Cycle 49** as its
>   lead item — not here, because flipping the chat path to SSE touches Cycle 32's
>   asymmetric mask invariant, and that is not a "bounded" change.
> - **#4's stale-process explanation is invalid.** `/v1/agent` and `run_agent` return
>   zero hits in HEAD (uncommitted working-tree code), and `_serve_index` re-reads the
>   HTML per request — so a stale process would have rendered "agent error: HTTP 404",
>   not prose. Re-opened, moved to **Cycle 50**.
> - **New bug, worse than the two v2 folded in:** the queue drawer renders a *hardcoded*
>   `identity personal` label on Librarian and Calendar **approve** rows. Partial fix
>   here (stop lying); real fix needs backend work, Cycle 49.
> - **v2's Slice 0 fix does not work.** `librarian.py`, `webapi.py` and
>   `claude_usage.py` do `from kage.privacy import _write_audit`, binding by value —
>   patching `privacy._write_audit` misses all three. Correct seam verified below.
> - **Slice 2b (orphan prune) cut.** It built a permanent confirmation-gated destructive
>   CLI command to delete two rows. `forget`'s repair (Cycle 49) is the part worth doing.
> - Corrected counts: **30** test files, not 33. `conftest` fixture is at **25-27**.
>   `_DESTRUCTIVE` has **10** patterns, not 9.

---

## The inclusion bar for this cycle

An item is in Cycle 48 only if **all four** hold:

1. **The diagnosis was verified first-hand** — code read and/or a command run, not inherited
   from a summary or a review's assertion.
2. **The fix is bounded** — a known number of lines at known locations, no new mechanism.
3. **No dangerous surface** — no destructive SQL, no egress change, no prompt-semantics
   change, no new sink for untrusted content.
4. **The check is obvious** — it is clear what test proves it, and the harness to run
   that test already exists.

Anything failing even one of those goes to 49 or 50. That bar is the entire point of
this rewrite: the previous two versions failed because items with soft diagnoses got
bundled with items that had hard ones, and the soft ones set the pace.

---

## In scope

### 1. Test suite writes to real user state  `tests/conftest.py`

The suite pollutes `~/.kage/audit.jsonl` and `~/.kage/privacy_queue.jsonl`. Live:
`privacy_queue.jsonl` is 44 lines of which 12 are fixtures
(`unique-pii-test@example.com`, `admin@example.com`, `foo@bar.com`) — rows
`kage privacy review` shows Chirag for approval. The audit log carries
`scout_deposit_empty` records with `report_chars` in {42, 21, 23, 6, 41}, each appearing
exactly 122 times = 122 suite runs × 5 fixtures.

**The seam — verified, and it is not the obvious one.** Three modules bind the function
by value at import time:

```
claude_usage.py:7   from kage.privacy import _write_audit
librarian.py:10     from kage.privacy import _write_audit
webapi.py:28        from kage.privacy import _write_audit
```

so patching `privacy._write_audit` silently misses them (proven: after patching,
`librarian._write_audit is privacy._write_audit` → the patch did not propagate). This is
*why* the existing autouse fixture at `conftest.py:25-27` targets `webapi._write_audit`.

`privacy._write_audit` reads `runtime.config.audit_path` **at call time**
(`privacy.py:19-21`), so **redirecting `runtime.config.audit_path` — and the home that
`privacy_queue.jsonl` derives from — is the one seam every writer shares**, regardless of
import style. `tests/test_cli.py` already does this per-test; promote it to autouse.

**Hard constraint: redirect, never no-op.** A no-op fixture would silently disable live
security assertions — `test_engine.py:89` (*"flagged finding must be audited"*),
`test_scout.py:993` (`inbound_injection_flagged`), `test_engine.py:138,156`
(`chat_dispatch`), `test_observe.py:203`, `test_cli.py:5782,5802`, plus ~15 sites in
`test_cli.py` that read a real `h / "audit.jsonl"`. Making the Transparent invariant
unfalsifiable suite-wide would be worse than the pollution it fixes.

**Runs first.** Every other slice runs the suite repeatedly; fixing this later makes any
purge a moving target.

*Note: the total polluted-line count is disputed (v2 said ~634; review #3 computed ~2900
from 122 runs × 24 records/run, and neither number accounts for `quota_check` at 2554
records / 44% of the log). **The fix does not depend on the count.** Purging existing
lines is a separate decision — see Open Questions — and must not be approved against a
number nobody has settled.*

### 2. Calendar arm reported unreachable  `src/kage/arms.py`

Measured first-hand: `osascript /Users/mokashi/.kage/calendar_arm.scpt` → **14.2s,
rc=0**, `"No events today or tomorrow."` The arm works. Its config says `"timeout": 60`.
`_check_arm_health` ignores that at three hardcoded sites, all inside
`try: … except Exception: return False`:

```
arms.py:455   subprocess.run(..., timeout=10.0)     shell      ← calendar dies here
arms.py:462   _http._get(base_url, timeout=5)       http
arms.py:467   async with asyncio.timeout(10.0)      stdio/sse
```

The real call path already honours config (`effective_timeout = merged.get('timeout',
timeout)`, `arms.py:344`). Only the health probe doesn't.

**Fail-loud requirement.** Reading a user-editable value into these expressions creates
two *new* silent failures: a string `"60"` in `config.json` raises `TypeError` into the
same `except Exception: return False` — reporting "unreachable" again with a new cause
and zero signal — and a bare `.get('timeout')` returning `None` makes
`asyncio.timeout(None)` mean *no timeout*, hanging `kage doctor` forever. Coerce with
`float()`, default on absence, clamp to a ceiling, and make a bad config value a
**distinct audited failure**, not a fold into `return False`.

**Pinned values (cold review #5 — these were unspecified in v3 and a small model would
have invented them; corrected during Slice 2 implementation, see below).** Default on
absence = **30.0 seconds**, matching `_call_arm`'s own default (`arms.py:316`) so the
health check and the real call path agree when config is silent. Ceiling = **120.0
seconds**, matching the timeouts already used elsewhere in this codebase
(`cloud.py:83`, `http.py`'s default) — **not 30.0**: an earlier draft of this pin used
30.0 as the ceiling, which would have rejected the calendar arm's own legitimate
`"timeout": 60` config value and defeated the fix this slice exists to ship. On a
coercion failure or a value above the 120.0 ceiling, audit
`{"type": "arm_health_bad_timeout", "arm": arm_name, "raw_value": ...}` and treat the
health check as failed (still `return False`, but with a signal in the audit log
distinguishing "arm didn't respond" from "config is malformed"). A value that coerces
cleanly and is within the ceiling (e.g. calendar's 60) is used directly, no audit needed.

*Recommendation to Chirag, not code: `calendar` has no `health_command`, so its probe
runs the full 14s query. `gmail` has `"health_command": "pgrep -x Mail"`.*

### 3. Cockpit truth and UX  `src/kage/static/cockpit.html`

Seven bounded edits in one file. Grouped because they share a file, not because they
share a cause.

**(a) Identity switch leaves the previous thread on screen (#9).**
`__resetChatContext` (`:2273`) resets `chatId` and `history` and never touches the
visible `#thread` DOM. Called from the identity menu at `:1309`. The backend is correctly
isolated; the user is looking at another identity's pixels. Note the receipt renders
**real PII values** into the DOM (the `egress_diff` "what the cloud actually saw" rows,
`:2310`), so this is a wall obligation, not cosmetics — and the clear must run *before*
the new `chatId` is issued.

**(b) Sessions drawer is hardcoded to one identity.**
```js
2229:  fetch('/kage/sessions?identity=personal&limit=50', …)
```
`serve.py:120-124` parameterizes it correctly and `webapi.get_sessions` filters on it —
the frontend just never passes the current identity. So the drawer shows personal
conversation turns while the cockpit is badged `burner` (*"quarantined — nothing bridges
out"*) or `family`. One line.

**(c) Queue drawer states a false identity on a write gate.**
```js
1972:  '<span>· identity personal</span>'     ← Librarian approve rows
1984:  '<span>identity personal</span>'       ← Calendar approve rows
```
Hardcoded literals, not query params. Chirag reads "identity personal", clicks APPROVE,
and `post_queue_approve` → `librarian.write_note` commits a memory write — or on the
calendar row creates a real EventKit event — under whatever identity the row actually
carries.

**Scope note (this is a partial fix, deliberately):** the honest label cannot be rendered
yet — `webapi.get_queue()` (`webapi.py:475-504`) takes no identity argument and
`librarian.list_pending_approvals()` (`librarian.py:534-540`) does not SELECT the
identity column. **Cycle 48 removes the false claim; Cycle 49 adds the true one.**
Showing nothing is strictly better than showing a confident lie on a write gate.

**(d) Model-limits toggle clipped (#10).** `.lim-head` (`:265-268`) is a 3-child flex
row: `.lim-local-mini` (`white-space: nowrap`, no shrink control), `#limits-ts`, and
`.win-toggle` (`flex: none`, three buttons at markup `:778-784`). Two children refuse to
shrink, the third can't absorb enough. Confirmed by live bounding-box measurement during
triage (`.win-toggle` right edge 248.9-293px vs parent right edge 231-244px). CSS only.

**(e) Composer newline is invisible, and Enter fires mid-IME (#2, narrowed).** Both
keydown handlers are correct — `:2379` (chat, bubble) and `:2412-2419` (agent, capture),
both gated on `!e.shiftKey` — so the original "Shift+Enter submits" report does **not**
reproduce, and that closure stands. Two real defects remain underneath it: neither
handler guards `e.isComposing`, so under an IME the Enter that confirms a composition
submits the buffer; and the textarea (`:352`, markup `:868`) has no `rows`, no auto-grow,
`min-height: 52px` — a Shift+Enter newline goes into a 2-line box that silently scrolls,
which reads to a user as "nothing happened."

**Pinned approach (cold review #5 — "no auto-grow" named the defect but not the fix):**
add an `input` listener on the composer textarea that sets `this.style.height = 'auto'`
then `this.style.height = this.scrollHeight + 'px'`, capped at a `max-height` (recommend
`160px`, matching the existing `--` spacing scale) with `overflow-y: auto` past the cap.
Reset height to the CSS `min-height` (52px) after send, in the same place `history`/`chatId`
already reset per-turn state. Both keydown handlers additionally gate on `!e.isComposing`.

**(f) `replaceThinkingError` builds `innerHTML` unescaped** (`:2333`, called from
`:2371` with `'kage: … — ' + e.message`). Not attacker-reachable today, but it is an
unescaped sink and the shape an implementer copies. One `escapeHtml` call.

**(g) Stale copy.** `:753` says *"Digest status not wired yet"* while `:1795` fetches
`/kage/scout/digest`. Text only.

### 4. No security headers on the cockpit  `src/kage/serve.py`

`_serve_index` (`:41-52`) emits only `Content-Type` and `Content-Length`; grep confirms
**zero** security headers anywhere in `src/`. Every fetch the page makes is same-origin,
so the high-value directives cost nothing:

```python
self.send_header("Content-Security-Policy",
    "default-src 'self'; connect-src 'self'; img-src 'self' data:; "
    "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
    "object-src 'none'; base-uri 'none'; form-action 'none'")
```

`'unsafe-inline'` for script is unavoidable (inline `onclick` at `:2299`, one large
inline `<script>`) — which is exactly why the other directives matter. This lands here,
ahead of Cycle 49's markdown renderer, so the bound exists *before* the sink does.

**Verification is manual and mandatory:** load the cockpit and confirm every drawer,
menu, and the chat path still work. A wrong directive is a visible regression.

---

## Deferred — with reasons, not just labels

### Cycle 49 — confirmed diagnosis, unbounded or dangerous fix

| Item | Why not Cycle 48 |
|---|---|
| **#12 thinking stream** *(lead item)* | Diagnosis is airtight: `engine.py:142-144` yields `{"type":"reasoning"}`, `serve.py:364-365` emits `reasoning_content`, config has `ollama_think: True` live, and `cockpit.html:2355` sends no `stream` field. **But** flipping chat to SSE touches Cycle 32's asymmetric mask invariant (local streams live; cloud must buffer→restore→chunk-once so a masked token can't leak mid-stream). Fails inclusion bar 3. |
| **#1 markdown renderer** | XSS→RCE surface (the cockpit reaches `POST /v1/agent`, an unsandboxed `bash -c` guarded only by a 10-pattern regex). Needs an implementation contract that does not exist, and the repo has no JS test harness. Fails bars 2 and 4. |
| **`forget` repair** | `forget` crashes on missing files (`cli.py:1495` reads before deleting) and cleans 3 of the tables a note touches. The full reference set is contested — `approval_queue.note_id`, `session_turns.note_ids` (46 non-empty rows), `memories.superseded_by` are all unresolved. Fails bar 1 until enumerated. |
| **#14 orphan rows** | Two rows. Blocked on `forget` above; delete by hand under Chirag's eye rather than building destructive CLI surface for a one-off. |
| **#13 Scout validation** | v2 named "returncode never checked" as the root cause, but nothing establishes the provider exited non-zero — `claude -p` printing a rate-limit notice plausibly exits 0. The load-bearing fix is the structural `## Tier 1` assertion. Fails bar 1. |
| **Queue + audit identity backend** | `get_queue` takes no identity; `list_pending_approvals` doesn't SELECT it; `/kage/audit` has no identity dimension at all while the live log carries `family`/`school`/`personal-us` records. Real backend work. |

### Cycle 50 — needs more diagnosis before it can be scoped
*(renumbered to **Cycle 51** — see the note at the top of this file)*

> **SUPERSEDED 2026-08-03 — this table is no longer authoritative.**
> Cycle 51 finally got its own file: **[`cycle-51-cockpit-triage-part-two.md`](cycle-51-cockpit-triage-part-two.md)**,
> which consolidates these rows with Cycle 49's deferral table and classifies every item as
> **D** (already diagnosed — needs a fix cycle, not a probe), **P** (genuine probe work), or
> **Q** (a decision for Chirag that no probe can answer). The split matters: only 5 of the
> 16 are actually probe work. Read the rows below for their original reasoning; take scope
> and status from Cycle 51.

| Item | Why |
|---|---|
| **#4 agent gives prose, not execution** | Re-opened. `engine.py:268-270` breaks immediately when step 1 returns no `tool_calls` — one prose turn, zero steps, no signal. `run_agent` also hardcodes `"think": False` (`engine.py:254`), overriding the user's `ollama_think: True`, and Qwen3 tool-calling degrades with thinking off. That is a hypothesis needing an A/B, not a known fix. Also `kage_src` derives from `Path.cwd()` (`:231-232`). |
| **#3 chat has no file access** | v2 closed this as "as-designed." That was an assumption — no design artifact says kage shouldn't read files, no file arm exists (`arms.py:284-312` registers four), and agent mode *does* have bash. It is a spec gap needing a decision, not a bug. |
| **#7a websearch triggering** | Real, but v2's mechanism was wrong: adding `"look up"` / `"search for"` re-runs the experiment Cycle 33 already failed when it dropped `'google '` for over-triggering. kage already has local intent classifiers (`_triage_simple`, `_scout_triage`) — route detection through one instead of growing a substring list. Also an egress change. |
| **#11 formulaic phrasing** | 4 prompt sites + 2 `Context:` wrapper sites, all load-bearing anti-fabrication text hardened across Cycles 30.2 and 33.1. Behavioural success criterion, needs a live A/B across local and cloud. Research task in a bug-fix costume; payoff is an opening phrase. |
| **#5 knowledge cap** | Probed 2026-08-02, separately: it is an **ingestion** gap, not retrieval. `kage recall "Cycle 46…"` returns zero Cycle-46 content because none is indexed; 90 docs in `docs/`, 8 ever imported, all on 2026-06-05. `kage import` has no dedup on `source` (`cli.py:741`). Blocked on `forget` (Cycle 49) so the import is reversible. |
| **#6 agents not invokable from cockpit** | New surface, own cycle. |
| **#7b browser arm hallucinates after success** | Never diagnosed. |
| **#8 timeout ceiling** | Latent, unobserved since the stale-process fix. v2 also cited the wrong file — `engine.py:262` is the *agent* loop; chat runs through `_post_json` (`http.py:15`), streaming through `engine.py:132` at 300s. |

**Closed as non-bugs, unchanged:** #2's original report (Shift+Enter submitting) does not
reproduce — both handlers gate on `!e.shiftKey`. #16 (Monitor/Librarian untested) —
both are wired end to end; testing is a task, not a defect.

---

## Slices

```
   Slice 1    tests/conftest.py   pollution stop        zero prod risk   RUN FIRST
   Slice 2    arms.py             health timeouts ×3    isolated
   Slice 3a   cockpit.html        edits (a)(b)(c)(f)    truth/security
   Slice 3b   cockpit.html        edits (d)(e)(g)        cosmetic
   Slice 4    serve.py            CSP header            manual verify
```

**Slice 3 split into 3a/3b (cold review #5, sizing):** seven edits across a ~2500-line
HTML file exceeds the local model's reliable prompt+output budget (~1500 lines) once
enough surrounding context is shown per edit for a safe change. 3a groups the ones with a
correctness/security dimension (identity clearing, sessions identity, queue false label,
unescaped error sink); 3b is pure CSS/UX polish. Dispatch each independently.

Five slices, four files, no destructive SQL, no egress change, no prompt change, no new
sink. Every item's diagnosis was verified first-hand.

**Review plan.** This pitch has had four cold reviews; that is enough. Slices 1-4 get
cloud-inline review only — they are mechanical, and the dangerous work was deliberately
moved out. One consolidated cloud review before merge. **No subagent reviews this
cycle** — if a slice turns out to need one, that is a signal it belongs in Cycle 49.

## Definition of done

- All four slices merged; suite green (**30** test files, 1338 tests as of Cycle 46).
- A full suite run under an isolated `KAGE_HOME` writes **zero** records to real
  `~/.kage` state — verified by diffing `audit.jsonl` and `privacy_queue.jsonl`
  line counts before and after.
- `kage doctor` reports the calendar arm reachable.
- Cockpit loaded by hand with CSP active: every drawer, menu, and the chat path work.
- Identity switched live: thread clears, sessions drawer follows the badge, queue drawer
  claims no identity it cannot prove.
- Mistake log per slice via `kage remember --project kage-corrections`.

## Non-goals

- No renderer, no streaming, no prompt edits, no DB deletion. Those are Cycles 49-50.
- No push to `origin/main`; the Kaggle post-deadline push freeze is still in force.

## Open questions for Chirag

1. **Branch.** Still landing on `cycle-31-3a-warm-context`, ~17 cycles stale. Cut
   `cycle-48-cockpit-bug-fixes`, or keep going where we are?
2. **Purge of existing polluted lines.** Slice 1 stops new pollution; removing the
   existing rows is a separate edit to real state. Recommend deferring the purge until
   after Slice 1 lands and the true count can be measured cleanly against a known-clean
   baseline — the three estimates so far (~634, ~2900, plus 2554 unexamined
   `quota_check` records) disagree, and approving a destructive edit against a disputed
   number is how the last two versions of this document went wrong.
