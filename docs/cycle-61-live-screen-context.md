# Cycle 61 — Live screen context (the on-demand probe)

*Status: SHIPPED 2026-08-22, all 5 slices (v0.58.0 not yet tagged — see release ritual).*
*Four design-stage subagent cold reviews (2026-08-18) before any code — three on design*
*(found and fixed real gaps each time), one on document consistency after the patching*
*(found and fixed three editorial gaps, no design changes). Slice 0 EXECUTED (§5.1.1) —*
*real data reversed decision 3 to AX+OCR together by default; found and fixed two*
*independent real bugs along the way. Slices 1-2 (screen.py) shipped 2026-08-18-21, one*
*post-implementation subagent cold review found and fixed a real bug (§3.3's `snapshot.app`*
*unneutralized, case-sensitive identity match). Slices 3-4 (cockpit self-report + engine*
*wiring) shipped 2026-08-22; a mandatory post-implementation subagent cold review (required*
*per §4's security-critical marking) found a real cross-identity leak — `get_queue`/*
*`get_wall_integrity` return data across ALL identities with no filter, and the dispatch had*
*no identity parameter to scope them. Fixed by narrowing v1's wired self-report view to*
*`limits` only (§3.2, §5 decision 6 updated below); `queue`/`wall_integrity` deferred until*
*identity-scoped. Full details: `docs/backlog.md`'s 2026-08-18/2026-08-22 entries.*
*Date: 2026-08-18, shipped 2026-08-22.*
*Depends on: nothing. Depended on by: the voice front-end pitch (unnumbered, not yet drafted).*

> **v2 changelog (cold review #1, subagent, against the real repo):** independently verified
> every code citation and the full `two_pass_gate` call-site enumeration (both held). Found one
> load-bearing flaw: v1's local-only egress lock only guarded the *current turn's capture* — it
> did not stop an already-generated screen-grounded answer from riding along in conversation
> history when the cockpit's model picker switches a thread from `ollama` to a cloud
> destination (an ordinary, already-shipped action, not an edge case). Two citation slips also
> fixed: `engine.py:60` → `:58` (§3.3), and §3.5's call-chain description corrected —
> `q_for_answer` is built inside `_prepare` (`engine.py:77`), the `two_pass_gate` call is in
> the separate `_finish_buffered` (`engine.py:88`), and the local-streaming branch bypasses
> gating entirely by design.
>
> **v3 changelog (same day, Chirag):** v2's proposed fix (a `screen_grounded` tag + explicit
> withhold, mirroring `local_only`-note handling) is dropped. Chirag's call: don't give screen
> content a bespoke, stricter security model — keep everything local by default, gate whatever
> genuinely needs cloud like everything else already is, and treat the gate's known
> imperfection as accepted and improvable, not a reason to special-case one input surface.
> §3.4 now locks option (B) (gated like arm/note context) instead of (A) (local-only). Verified
> this actually closes v2's finding mechanically, not just philosophically: `_finish_buffered`'s
> existing per-turn loop (`engine.py:90-92`) already re-gates every history turn — including a
> prior local answer — on every cloud dispatch, so the "already-answered turn rides along"
> path was already covered once screen content stopped being treated as a special local-only
> case. No new withhold code needed.
>
> **v4 changelog (third cold review, deliberately targeting previously-unreviewed surface):**
> found real gaps outside §3.4 — the view-id dispatch mechanism was unspecified and its "no
> untrusted data crosses" claim didn't survive contact with `webapi.py`'s real parameterized
> functions (fixed: closed dict, v1 scoped to parameter-free views only, §3.2); total
> AX+OCR capture failure had no defined behavior, risking a silent reintroduction of this
> cycle's own motivating bug (fixed: explicit `"[screen content unavailable]"` marker, §3.1.1);
> §3.1's diagram disagreed with §4's slice table about where the cockpit branch lives (fixed,
> §3.1); Slice 1 alone would ship in exactly the inert shape of this pitch's own Bug 2 (fixed:
> slices locked to ship as one unit, §4). The sharpest finding: screen capture has no relation
> to which identity is active, unlike notes/arm data — Chirag's proposed fix (cross-check
> captured email addresses against the identity registry's existing `accounts` list, verified
> real and buildable) is now locked as §3.6, honest about its real coverage limit (email
> markers only; the common no-marker case still falls back to §3.4(B)'s disclosed residual
> risk, not a false "verified" claim).
>
> **v5 changelog (fourth cold review, document-consistency audit — not a design re-check):**
> three editorial gaps from iterative patching, all fixed, no design changes: a dangling
> `§5.3` reference (repointed to §5.1, the only place that ever held that content); §5's
> Decisions list only reflected 1 of the third review's 4 newly-locked items (all 4 now
> present as decisions 5-7); §3.6's identity-provenance ceiling was never rolled up into §6
> despite its own text saying it should be (added). No dangling references, contradictions,
> or terminology drift found elsewhere — the (A)/local-only and withhold-tag traces that
> remain are all correctly framed as history, not live decisions.

---

## 1. The problem, stated as observed

Chirag, 2026-08-17:

> *"It still guesses on what is on my screen instead of actually pulling things that are
> actually present on my screen. So what tends to happen is we might have something that is
> old data, or the model might start hallucinating or guessing things that we might have
> built or maybe we built in another way... these things make it not a smooth process, not a
> seamless design as we have in our characteristics."*

This is a **Seamless** and **Aware** characteristic failure, and the audit below found the
mechanical cause is worse than "stale": kage has **never** told a model what is on screen.

## 2. Audit — what Monitor and Layer 3 actually do today

Done by reading the code, not the docs (2026-08-18).

### 2.1 Already exists, already on-demand, directly reusable

Every one of these is a pure, synchronous function with no cron coupling and no log read.
**This cycle writes almost no new capture code — it composes what is already here.**

| Function | Returns | Notes |
|---|---|---|
| `observe._read_ax_focused()` (`observe.py:118`) | `(ax_text, window_title, ax_document)` | System-wide focused element, read live. Already refuses `AXSecureTextField` (password fields) — a security property we inherit for free. **The core primitive.** |
| `vision.ocr_window(pid, budget_ms=3000)` (`vision.py:11`) | OCR text | Picks the largest layer-0 window for a pid, `screencapture -l<id>`, OCR in an isolated subprocess (MF-1 memory-leak invariant). |
| `observe._get_browser_url(bundle)` (`observe.py:151`) | URL string | JXA, 1s timeout, Safari/Chrome/Brave/Canary/Kagi. |
| `observe._pii_strip(text)` (`observe.py:76`) | scrubbed text | Wraps `gate.two_pass_gate(source="daemon")` via `pii.py:63`. |
| `guard.neutralize(text, source=)` | sentinel-delimited text + findings | The untrusted-content wrapper already used for arm output. |

The **only** capture code that does not exist as a callable is the frontmost-app lookup, which
is inline in the poll loop at `observe.py:208-213` (`NSWorkspace.frontmostApplication()` →
`localizedName()`, `bundleIdentifier()`, `processIdentifier()`). That is a ~6-line extraction,
not new work.

### 2.2 Exists, and is precisely the thing that must NOT be reused

`warm_producers.produce_frontmost_app()` (`warm_producers.py:120`) is the current answer to
"what is the user looking at," and it is stale by construction:

```python
events = _monitor.read_observe_log(hours=0.25)      # up to 15 min of history
value = events[-1].get("ax_text") if events else None
```

…then wrapped by `_make_fact` in a **300-second TTL** (`warm_producers.py:36`).

Three compounding staleness layers, and a fourth hiding underneath: `_observe_loop` **skips
writing entirely** while the user is AFK (`_AFK_THRESHOLD = 180.0`, checked at
`observe.py:203`), so after any break "the last event" can be arbitrarily old.

```
   worst-case staleness  =  AFK gap (unbounded)
                         +  log lookback window (15 min)
                         +  warm TTL (5 min)
```

### 2.3 Two real bugs found during the audit

**Bug 1 — `produce_frontmost_app` reads the wrong field.** `ObserveEvent` (`observe.py:50`)
carries `app` (the real app name, from `NSWorkspace.localizedName()`) *and* `ax_text` (the
focused element's text content) as separate fields. The producer reads **`ax_text`**. The
warm fact named `frontmost_app` has therefore never contained an app name — it contains
whatever text happened to be in the focused control.

Both covering tests (`tests/test_warm_producers.py:153`, `:160`) assert only that the producer
reads the last log event and returns `None` on an empty log. Neither can distinguish `app`
from `ax_text`, so both pass against the bug. This is the *fragment-not-the-real-thing* class
the `test-strategy` skill exists to catch (cf. Cycle 49, Cycle 58, `agentReceiptHtml`).

**Bug 2 — the fact is inert for every model.** `warm_producers.render_s()` is the only
function that builds the context bar reaching a prompt — called at `engine.py:75`,
`cli.py:1302`, `cli.py:2149`. It renders exactly: `identity`, `project`, `pending_approvals`,
`calendar_next`, day-part, and a 5-min-bucketed `now`. **`frontmost_app` is never read by it.**

Full reference list for the key (independently re-run for this pitch, per the
INVARIANT ENUMERATION RULE):

```
$ grep -rn "frontmost_app" src/kage/*.py
src/kage/warm_producers.py:36:    "frontmost_app": 300,
src/kage/warm_producers.py:120:def produce_frontmost_app(identity: str) -> WarmFact:
src/kage/warm_producers.py:126:    return _make_fact("frontmost_app", identity, value, "monitor-observe")
src/kage/warm_producers.py:165:    "frontmost_app": produce_frontmost_app,
```

Its only consumer outside the producer registry is `webapi.get_warm()` (`webapi.py:895`),
which feeds the cockpit's warm display rail. So the fact is produced, sanitized, and written
to `~/.kage/state/warm.json` on a 300s cadence, and reaches a human's eyes but never a model's
prompt. Same inert-surface class as Cycle 56's `kage learn --all`.

**Consequence, and the real answer to Chirag's complaint:** the model was not reasoning from
stale screen data. It had *none*, and filled the gap by guessing. Fixing both bugs alone would
still leave answers up to ~20 minutes stale — **fixing Layer 3 does not solve this problem.**

### 2.4 Why this is not a Layer 3 fix

```
   LAYER 3 (warm)                    THIS CYCLE
   a CACHE                           a PROBE
   "what is generally true now?"     "what is he looking at THIS INSTANT?"
   bounded staleness is the FEATURE  zero staleness is the entire point
   persisted to warm.json            in-memory, one request, never written down
   identity-scoped, survives reboot  dies with the request
```

Setting `TTL=0` inside a page-fault cache buys none of a cache's benefits and all of its costs
(file I/O plus an `fcntl.flock` on every query). And the privacy posture differs materially:
screen contents are the most sensitive input surface kage has, and warm facts are **persisted
to disk**. Passing screen text through memory for the life of one request and letting it go is
a strictly better 3e posture than durably storing it.

## 3. Design

### 3.1 Shape

New module `src/kage/screen.py`. **Two separate code paths, merging only at `engine._prepare`**
— corrected per third cold review, which found the original single-function diagram here
disagreed with §4's slice table (which always assigned them separately). Stated explicitly now
to prevent two implementers building genuinely different shapes:

```
   screen.snapshot(identity)             cockpit's own request, carrying a view id
   -- Slices 1-2, screen.py --           -- Slice 3, serve.py/webapi.py --
                  |                                    |
        AX (primary)     OCR (fallback)      server looks up view id in a
        _read_ax_focused()  ocr_window(pid)  CLOSED dict (§3.2), calls the
        + frontmost app     only if AX text  matching webapi.py function
        + browser url       empty AND        -> TRUSTED (kage's own data,
        -> UNTRUSTED         Electron bundle     never client-supplied)
                  |                                    |
        guard.neutralize()                  (no neutralize needed --
        on this leg only                     nothing untrusted entered)
                  +--------------------+---------------+
                                       |
                            engine._prepare joins both
                            into ScreenSnapshot (Slice 4)
```

Total-capture-failure behavior (§3.1.1) and the view-id dispatch mechanism (§3.2) are both
specified below, per the same review.

### 3.1.1 When capture fails entirely — LOCKED, per third cold review

**§1's own motivating problem was kage guessing when it has no screen signal.** A `screen.py`
that silently returns nothing on total AX+OCR failure reintroduces exactly that bug with a new
name — indistinguishable, from the model's side, from "no screen-context feature exists at
all." **Locked: `ScreenSnapshot` always renders a block, one of two shapes** —

- capture succeeded: the actual AX/OCR/self-report content, as designed above;
- capture failed (AX empty, OCR unavailable/timed out, no cockpit view supplied): an explicit
  `"[screen content unavailable]"` marker, not an omitted block.

This lets the model say "I can't see your screen right now" instead of confidently guessing —
the whole point of the cycle — even in the failure case. Cheap to build, and Slice 2's test
plan (§7) must assert this explicitly rather than just "AX returns empty" with no stated
expected behavior (the third review's finding: §7 listed the case without specifying the
assertion).

### 3.2 The cockpit self-report leg — a client sends a *view id*, never data

Chirag's ask includes "help me navigate the cockpit… explain what I'm seeing." The cockpit is
kage's own surface, so the correct mechanism is **not** vision and **not** trusting a client
payload:

- the cockpit sends a small **view identifier** alongside the request — precedent exists, it
  already sends `X-OpenWebUI-Chat-Id` (`cockpit.html:2614`);
- the **server re-derives that panel's data itself** from the existing `webapi.py` functions.

This is better on three axes at once: it is authoritative (same source the panel rendered
from), it is fresh (recomputed at query time), and **no untrusted data crosses the boundary**
— an unknown view id is rejected, and numbers are never accepted from the client. A compromised
page can at worst name a different panel, not inject text.

**Dispatch mechanism and scope — LOCKED, per third cold review (v1's "bounded enum" claim was
true in prose but unspecified in code, and didn't survive contact with `webapi.py`'s real
surface):**

- Dispatch is a **closed dict**, `_VIEW_HANDLERS: dict[str, Callable]`, defined in `screen.py`
  or `webapi.py` — never `getattr(webapi, "get_" + view_id)` or any string-to-attribute
  pattern. An unknown key is rejected. A test asserts the dict's key set doesn't silently grow
  without a matching test case (closes the third review's drift-risk finding — the cockpit has
  gained a new panel almost every cycle since 43).
- **v1 scope is deliberately narrow: only parameter-free views.** `get_limits`, `get_queue`,
  `get_wall_integrity` — panels whose data doesn't vary by a client-supplied `day`/`hours`/
  `days_back`. **Correction, post-implementation (2026-08-22):** a mandatory cold review of
  the shipped Slice 3 code found `get_queue`/`get_wall_integrity` are identity-*unfiltered* —
  they return every registered identity's data, and this dispatch has no identity parameter
  to scope them. Actually wired: **`limits` only** (provider call-counts, genuinely
  identity-agnostic). `queue`/`wall_integrity` stay in the closed dict's *design* as
  candidates but are not wired until they're identity-scoped — see `docs/backlog.md`'s
  2026-08-22 entry for the full leak scenario and fix.
  Views like `get_audit(day, ...)` or `get_scout_digest(days_back)` are **out of
  scope for v1** — the third review correctly identified that plumbing those params through
  would quietly reopen "client sends data, not just an id," undoing the design's own point.
  If "explain what I'm seeing" needs to describe a non-default audit/digest view later, that's
  a follow-up decision, not an implicit extension of this dict.

### 3.3 Trust classes — and why `neutralize`, not `sanitize_fact`

`engine._prepare` already treats arm output as untrusted and wraps it in
`guard.neutralize(arm_context, source="serve")` (`engine.py:58`), auditing
`inbound_injection_flagged` on findings. **AX text and OCR text from arbitrary third-party
apps are the same trust class** — attacker-influenceable text arriving from outside kage — so
they get the same treatment. `sanitize_fact` (the warm bar's fenceless variant) is *not*
sufficient here: it is built for short fact values in a compact bar, not arbitrary window text.

The cockpit self-report leg is exempt because no external text enters it (§3.2).

*Reconciled per cold review:* `observe.py` already applies `guard.sanitize_fact` (not
`neutralize`) to this same OCR text today (`observe.py:221,305`) — not a contradiction, since
that call is for warm-fact *storage* (a short cached value), while this cycle's use is prompt
*content* (arbitrary-length window text reaching a model directly) — but the pitch should say
so explicitly rather than presenting `sanitize_fact` as purely "the warm bar's" mechanism.

### 3.4 Egress — LOCKED 2026-08-18 (Chirag, revised after cold review): option (B), gated like
everything else

Screen context is folded into `context` the same way arm data already is (`engine._prepare`,
alongside the `arm_context` join) and flows through the *existing* `two_pass_gate` machinery
on every cloud dispatch — no bespoke mechanism, no new tag.

Chirag's framing, which is the actual operating principle here: **keep everything local by
default; when cloud is genuinely needed, route it through the gate; the gate is imperfect and
known to be, and gets improved over time — that known imperfection is an accepted, general
property of kage's cloud egress, not a reason to give one input surface a stricter, bespoke
rule than every other kind of content already gets.** Screen content plays by the same rules
notes and arm data do. Nothing about it is exempted or specially blocked.

**Why this isn't the weaker choice it might sound like — it mechanically closes the exact gap
the cold review found, using code that already exists:**

```python
# engine.py:86-94, _finish_buffered -- already runs on every dispatch where destination != "ollama"
if prep["masked"]:
    q_for_answer, _req_map = gate.two_pass_gate(q_for_answer, ...)
    for _t in history:                                    # <- every past turn, INCLUDING
        _mc, _req_map = gate.two_pass_gate(_t["content"], ...)   #   a prior local answer that
        ...                                                #   quoted screen content
    context, _req_map = gate.two_pass_gate(context, ...)
```

The cold review's finding (v2 of this doc had it as §3.4.1, since removed) was that a
screen-grounded local answer could ride along in history to a later cloud turn. But this loop
already re-gates **every** history turn on **every** dispatch, regardless of what generated it
— that's not new behavior this cycle needs to add, it's what already happens today for any
chat turn. The residual risk (content that isn't PII-shaped slips through) is real, but it is
the *same* residual risk every other kind of content in kage's chat history already carries.
Screen content doesn't make that risk worse; it just makes it visible, because it's the first
input surface expected to routinely produce non-PII-shaped sensitive text.

*Reconciling this with §2.4's "most sensitive input surface kage has" framing, per second cold
review:* that line was made in service of the *persistence* decision (never write screen text
to `warm.json`), and it still holds there. On the *egress* axis there is a real asymmetry
worth naming honestly rather than glossing over: notes are user-authored and self-selected,
arm data is scoped to a granted account and topically narrowed by the keyword that triggered
it — screen content has neither property. It's captured indiscriminately from whatever's
focused, unchosen and unbounded, making it structurally the highest-entropy, least-curated
input kage will ever gate. §3.4(B)'s "same rules as everything else" is still the right call —
but it's a call to accept a real, larger residual-risk surface under the umbrella of an
existing, imperfect mechanism, not a claim that the surface is equivalent in kind. The
mitigating factor that makes this an acceptable tradeoff: Slice 4 wires this behind
`screen_context_enabled`, **default off** — the exposure is opt-in.

**v2's proposed fix (a `screen_grounded` per-turn tag + explicit withhold, mirroring
`local_only`-note handling) is dropped as unnecessary** — it solved a problem that doesn't
exist once (B) is chosen instead of (A). Simpler is correct here per ponytail: don't build a
bespoke mechanism when the general one already does the job.

*What the earlier (A) local-only option would have bought, for the record:* zero chance of a
non-PII-shaped screen leak, at the cost of a second security model living alongside the one
every other input surface uses, plus the one-cycle detour (v2's now-dropped tag/withhold
machinery) that patching (A)'s own gap required. (B) is simpler, consistent with the rest of
kage, and Chirag's explicit call.


### 3.5 Placement, and the invariant that must hold

Whichever option lands, screen context must never reach a cloud provider ungated. The
prompt-assembly sites that would need to honor this, **enumerated by re-running the grep for
this pitch rather than describing it from memory** (INVARIANT ENUMERATION RULE):

```
$ grep -rn "two_pass_gate" src/kage/*.py | grep -v "^src/kage/gate.py"
src/kage/arms.py:357         (arm egress)
src/kage/cli.py:1338,1340,1341,1343      <- `kage ask`   (context, arm_context, question, context_bar)
src/kage/cli.py:2157,2160,2163           <- `kage chat`  (condensed, history turns, context)
src/kage/engine.py:88,91,94              <- serve/cockpit (q_for_answer, history turns, context)
src/kage/mcp_server.py:37,163,166,169,272,274,275   <- MCP surfaces
src/kage/learn.py:137,221 · librarian.py:309 · pii.py:63   (non-prompt paths)
```

**Four prompt-assembly surfaces** would each need the rule applied if screen context were
offered everywhere. **This cycle deliberately wires exactly one — the serve/cockpit path**
(the only surface the voice front-end will use). `kage ask`, `kage chat`, and MCP are
explicitly out of scope; a follow-up cycle can extend, with this list as its checklist. Narrow
scope is the lesson from Cycles 48/49 being re-cut for over-scoping.

*Corrected per cold review — the call chain spans two functions, not one:* `q_for_answer`
(which the screen snapshot would join) is assembled inside `_prepare` (`engine.py:77`); the
`two_pass_gate` call is in the separate `_finish_buffered`, invoked after `_prepare` returns
(`engine.py:88`). The local-streaming branch (`_stream_local`) bypasses gating entirely by
design — correct for text notes/arm data, since `masked = destination != "ollama"`
(`engine.py:25`) already means nothing needs masking on that branch. The existing per-turn
gate loop inside `_finish_buffered` (`engine.py:90-92`, §3.4) — not a bespoke fix — is what
actually closes the gap this single-turn framing missed: it re-gates every history turn,
including a prior local answer, on every cloud dispatch, unconditionally.

Note the useful existing property: `engine._prepare` folds `context_bar` into `q_for_answer`
*before* the gate runs at `engine.py:88`, so context placed there inherits masking correctly.

### 3.6 Identity-provenance check — LOCKED, per third cold review + Chirag's design (2026-08-18)

**The gap:** screen capture reads whatever's physically frontmost, with no inherent relationship
to which identity the active cockpit thread is declared under. A "work" thread could capture a
"personal" Mail/Slack window. This is a routing-side identity-wall concern, distinct from
storage (screen text is never persisted, per §2.4).

**Chirag's proposal, verified buildable against real code:** kage's identity registry already
stores per-identity email accounts — `identity.add_account(label, account)` /
`get_identity(label)["accounts"]` (`identity.py:43,82-88`), real strings like
`"b@synthetic.test"`, already used for account-scoped arm routing (Cycle 28). Reuse this,
rather than accepting the risk with no check at all:

1. Run kage's existing email-address pattern (already used by `pii._PII_PATTERNS`) over
   captured AX/OCR text — no new detection logic, an existing pattern applied to a new input.
2. **Match found, belongs to the active identity's `accounts`** → proceed normally, no friction.
3. **Match found, belongs to a *different* registered identity's `accounts`** → a concrete,
   high-confidence mismatch, not a guess. Don't silently include it as this identity's content.
   Instead of building a separate confirmation UI, the captured block is annotated inline
   (e.g. `[captured content appears to belong to identity 'work', not the active 'personal'
   thread]`) and the *model* is instructed to surface this conversationally rather than treat
   the content as belonging to the active identity — this is what lets "the voice model ask
   questions... if there's any ambiguity" (Chirag's own framing) happen without new UI plumbing.
4. **No email address found in the captured text at all** — the common case (code, generic
   docs, most chat/UI chrome has no visible account header). **This is not "verified safe," it
   is "unverifiable," and the pitch says so explicitly** rather than silently treating absence
   of a signal as a pass. Falls back to inclusion with the same residual-risk framing as §3.4's
   "gated like everything else" — the same accepted, disclosed-in-receipt tradeoff, now scoped
   correctly as the fallback for the un-checkable majority rather than the whole policy.

**Ponytail ceiling (recorded in code, not just here):** only catches an **email-address**
match/mismatch — the one identity-linking signal kage's registry already stores. Doesn't
catch a username, a phone number, an account display name with no visible email, or a mismatch
where neither identity's registered email appears in the capture. Real coverage improvement
over "accept everything," not a complete fix. Upgrade path: extend `accounts` to also register
known usernames/display-name strings per identity if this proves insufficient in practice.

This closes the third review's Finding C with a concrete mechanism rather than accepting the
risk outright, while being honest that it only covers the subset of captures containing a
registered email address.

## 4. Slices

| # | Slice | Surface | Security-critical? |
|---|---|---|---|
| 0 | **OCR latency spike** (§5.1) — throwaway, decides Slice 2's default. Gates Slice 2. | `scripts/experiments/` | no |
| 1 | `screen.py` — extract frontmost-app read; compose AX + URL + OCR into `ScreenSnapshot`. No callers. | new module | no |
| 2 | Trust handling — `guard.neutralize` on untrusted legs, audit `inbound_injection_flagged`, the §3.6 identity-provenance email check, the §3.1.1 capture-failure marker, render to a prompt block. | `screen.py` | **yes** |
| 3 | Cockpit self-report — view-id enum, server-side re-derivation via `webapi`. | `cockpit.html`, `serve.py`, `webapi.py` | **yes** (trust boundary) |
| 4 | Wire into `engine._prepare` behind `screen_context_enabled` (default off) — join into `context` alongside `arm_context`, inheriting the existing gate on cloud dispatch — plus provenance/receipt fields. | `engine.py` | **yes** |

Slices 2–4 each get a subagent cold review against the real repo, per CLAUDE.md's
security-critical rule. Slice 1 is mechanical → cloud-inline review.

**Slices 1–4 ship as one unit — LOCKED, per third cold review.** Slice 1 alone ("No callers")
is exactly the shape of this pitch's own Bug 2 (§2.3): produced, but never reaching a model.
kage has real precedent for slices landing and staying stalled for cycles (Cycle 38, still
`[proposed, not started]` after 20+ cycles) — this pitch does not get to be the next instance
of the pattern it spent §2 diagnosing. If Slices 3–4 slip past Slice 1–2 for any reason,
`screen.py` gets a module-level docstring flagging it as unwired, not silent inertness.

## 5. Decisions — all LOCKED 2026-08-18 (Chirag)

1. **Egress → (B) gated like everything else** (superseded from v2's (A) local-only, same
   day — §3.4 has the full reasoning). Screen context flows through the standard
   `two_pass_gate` path on every cloud dispatch, same as notes and arm data. No omission, no
   bespoke withhold mechanism.
2. **The two Layer 3 bugs → backlog, and `produce_frontmost_app` is DELETED, not repaired.**
   Both logged in `docs/backlog.md` under "Found 2026-08-18". This cycle's live probe
   supersedes the producer's purpose, and no model ever consumed it. Deletion removes: the
   function, its `_TTL` entry (`warm_producers.py:36`), its `_SYNC_PRODUCERS` registration
   (`:165`), and both tests (`tests/test_warm_producers.py:153`, `:160`). Not in this cycle's
   scope — a separate small change.
3. **OCR → measured (§5.1.1), resolved: AX+OCR together by default.** Real cost is ~0.33–0.41s
   steady-state, not the 3000ms budget ceiling the original caution was scoped against —
   AX+OCR together adds ~0.4–0.5s to a voice turn, not the multi-second risk originally
   worried about. No gate, no opt-in; both run together by default in Slice 2. Two real,
   independent bugs found and fixed en route (§5.1.1), both logged in `docs/backlog.md`.
4. **Identity-provenance → check what can be checked (§3.6), disclose what can't.** Reuse the
   existing email-address pattern against the identity registry's `accounts` list; a confirmed
   mismatch is surfaced conversationally by the model, not silently included; the common
   no-marker-found case falls back to (1)'s accepted-and-disclosed residual risk, honestly
   labeled as unverified rather than treated as a pass.
5. **Capture failure → always render a block, never omit one (§3.1.1).** Total AX+OCR failure
   renders an explicit `"[screen content unavailable]"` marker. Silent omission would be
   indistinguishable from the feature not existing — reintroducing this cycle's own motivating
   bug (kage guessing with zero signal) under a new name.
6. **Cockpit view-id dispatch → closed dict, v1 scoped to parameter-free views only (§3.2).**
   No `getattr`/string-to-attribute pattern. Views needing client-supplied parameters
   (`get_audit(day, ...)`, `get_scout_digest(days_back)`) are explicitly out of v1 scope — that
   plumbing would reopen "client sends data, not just an id," the exact door the design closes.
   **Revised, post-implementation (2026-08-22):** further narrowed at ship time to `limits`
   only, after a mandatory cold review found `get_queue`/`get_wall_integrity` are also
   identity-unfiltered — a second, previously-unconsidered reason a view can be unsafe to wire
   beyond "needs a client parameter." See §3.2's correction and `docs/backlog.md`.
7. **Slices 1–4 ship as one unit, not independently (§4).** Slice 1 alone would land in the
   same inert, produced-but-unreachable shape as this pitch's own Bug 2 (§2.3). If Slices 3–4
   slip, `screen.py` gets a module-level docstring flagging it as unwired, not silent inertness.

### 5.1 Slice 0 — the OCR latency spike (new, gates Slice 2)

Per decision 3, and per the `test-strategy` skill's **Experiment / spike** class:
`scripts/experiments/` (throwaway, time-boxed, deliverable is an answer not code).

- **Measures:** wall-clock for `_read_ax_focused()` alone, vs `+ ocr_window()`, per app.
- **Reports:** per-app median/p90, and specifically whether AX returns usable text at all for
  each Electron bundle (if AX is empty there, OCR is the *only* option for the apps Chirag
  actually works in — which changes the tradeoff from "nice to have" to "required").
- **Run ≥3×** per app and report disagreement between runs as a finding, not noise (skill §6.5).
- **Decides:** AX-only default, AX+OCR default, or OCR opt-in behind a config key.

### 5.1.1 Real results (2026-08-18) — **AX+OCR together by default**, reversing the deferred caution

Executed via `scripts/experiments/cycle61_slice0_ocr_latency.py`, 3 runs × 5 apps, real numbers
in `scripts/experiments/_results/cycle61_slice0_ocr_latency.json`.

**Two real bugs found and fixed en route, both independent of the spike's own result and
logged in `docs/backlog.md`:** (1) v1 of this script never called `observe._enable_electron_ax()`
before reading AX — the real production path (`observe.py`'s app-switch handler) always does,
and skipping it made every Electron app show false-empty AX. (2) `vision.ocr_window()` had been
silently non-functional on this machine since Cycle 43 shipped it — `_vision_ocr.py` imported a
`CoreImage` module that doesn't exist as a standalone package; the real fix is `from Quartz
import CIImage` (`CIImage` is exposed through the already-installed `pyobjc-framework-Quartz`).
Zero test coverage of `_vision_ocr.py` existed, which is why this shipped broken and stayed
broken through a full cycle with no signal anywhere.

**Timing, 14 of 15 runs (the 15th is discussed below):** real steady-state OCR cost is
**~0.33–0.41s**, not the 3000ms budget ceiling the original caution was scoped against. AX cost
is negligible throughout (0.0002–0.0749s). **Combined AX+OCR worst-case per turn: ~0.4–0.5s** —
a small, easily-acceptable addition to a voice turn's response budget, nowhere near the
multi-second-silence concern that motivated deferring this decision twice. The original
rationale (§5, decision 3) assumed the 3000ms budget was representative of the real cost; it
was a ceiling, not a typical case — the same class of wrong assumption as Cycle 60's "int8 will
obviously be the lean choice" and "Kokoro is obviously using CoreML."

**The 15th run (Safari, run 2) is a real, reportable disagreement, not noise:** AX and OCR both
fast-failed in ~0.06s on that one run, vs. Safari's own other two runs (0.5–0.76s, real OCR
work). Most likely a transient window-not-yet-enumerable race right after `open -a` activation
— consistent with `vision.ocr_window`'s `best_wid is None` fast-return path. Not investigated
further (throwaway spike, real production code doesn't cold-launch apps on every turn the way
this spike does) but recorded per the skill's "run ≥3×, report disagreement" rule rather than
averaged away.

**AX reliability, corrected from the mid-session ad-hoc probe that suggested Antigravity's AX
was broken:** with `_enable_electron_ax()` correctly called first, Antigravity returned real,
non-empty AX text on all 3 runs — the earlier isolated diagnostic (which showed empty AX even
after calling the same function) was measuring a less representative state, most likely
insufficient settle time. Terminal (native) also returned real text on all 3 runs. Chrome and
WhatsApp returned empty AX *and* empty OCR consistently — but this reflects genuinely blank
launch-state content (a fresh new-tab page), not a capture failure; the launch-state
methodology caveat (§ script docstring) is doing real work here, not a red flag.

**App-coverage correction:** decision 3's original list (VS Code, Brave, Notion, Slack,
Discord) assumed a generic dev machine — `mdfind` confirmed none of those five are installed
on this one. Retargeted to what's real: Safari, Terminal (native), Antigravity, Chrome
(kage's own `_ELECTRON_BUNDLES`), and WhatsApp — a real Electron app on this machine that is
**not** in kage's `_ELECTRON_BUNDLES` set, logged as a minor follow-up (not blocking) rather
than fixed here.

**Locked, superseding decision 3's original framing:** Slice 2 ships AX+OCR together as the
default — not AX-only with OCR gated behind measurement, and not opt-in. The measured cost
doesn't justify the extra config surface a gate would add.

- **`_read_ax_focused` reads only the *focused element*, not the whole window tree.** Ceiling:
  kage sees the field you are in, not the panel beside it. Upgrade: walk `AXChildren` with a
  node budget.
- **OCR triggers only for `_ELECTRON_BUNDLES`.** Ceiling: a non-Electron app with an empty AX
  tree yields nothing. Upgrade: trigger on empty-AX-text regardless of bundle, behind the
  latency budget measured in §5.1.
- **Self-report covers the cockpit only.** Ceiling: no structured view for any other app.
  Upgrade: per-app adapters, or fall through to the AX/OCR leg (already the default).
- **No caching, deliberately.** Ceiling: every query pays the full capture cost. This is the
  point of the cycle; if capture cost ever becomes the bottleneck, the upgrade is a
  sub-second request-scoped memo, never a persisted TTL fact.
- **Identity-provenance check catches an email-address match/mismatch only** (§3.6). Ceiling:
  a username, phone number, or display-name-only mismatch with no visible email goes
  undetected — falls back to the same disclosed residual risk as the no-marker case. Upgrade:
  extend the identity registry's `accounts` list to also register known usernames/display
  names per identity, if this proves insufficient in practice.

## 7. Test plan (per the `test-strategy` skill)

- **Fake, not mock** (REAL-SCHEMA rule's sibling): a fake `ScreenSnapshot` source for wiring
  tests; the real AX/OCR path is exercised by a **live check**, not a unit test — it depends on
  a real window server.
- **The mutation question** (§4 of the skill), applied to Bug 2's lesson: any test claiming
  "screen context reaches the prompt" must be run against a build where the wiring is removed
  and must fail. A test that merely asserts `snapshot()` returns text would pass while the
  fact stays inert — exactly how Bug 2 survived.
- **Negative/decision-table cases:** AX returns empty AND OCR unavailable (must render the
  explicit `"[screen content unavailable]"` marker per §3.1.1, not an omitted block) · secure
  text field (must yield nothing) · unknown view id from client (must be rejected) · a
  parameterized view id (`get_audit`-shaped) correctly rejected as out-of-v1-scope, not
  silently accepted · OCR timeout · injection pattern in AX text (must be neutralized +
  audited) · a history turn containing screen-derived content, resent on a cloud destination
  (must pass through `two_pass_gate`, same as any other turn) · `screen_context_enabled`
  absent/false (must behave identically to the feature not existing — the exact class of test
  that would have caught Bug 2 earlier, per §7's own opening rationale) · captured text
  containing an email matching a *different* registered identity (must annotate as a mismatch,
  not include silently) · captured text with no email marker at all (must include with the
  same disclosed-residual-risk framing as any other case, not silently escalated or withheld).
- **Metamorphic:** for any screen content containing a recognizable PII pattern, a cloud-destined
  request's outbound payload must have that pattern substituted — the existing gate's own
  guarantee (`redact.py` round-trip), now asserted with screen-sourced text as the input rather
  than a note or arm result. This does **not** assert screen content is unconditionally withheld
  — §3.4(B) explicitly accepts the gate's known non-PII-shaped-content limitation as a general,
  pre-existing property of kage's cloud egress, not a per-feature guarantee.

---

*Cold review history: three subagent passes, 2026-08-18. #1 found and #2 verified the fix to*
*the egress design (§3.4). #3 covered previously-unreviewed surface — cockpit dispatch (§3.2),*
*capture-failure behavior (§3.1.1), slice sequencing (§4), and identity provenance (§3.6) — all*
*findings resolved above. No further review scheduled; next step is Slice 0.*
