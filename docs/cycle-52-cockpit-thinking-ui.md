# Cycle 52 — The cockpit thinking panel: consume the stream, render it collapsed

*Status: **SHIPPED, v7** (2026-08-11). Executed via the 7-step dev-workflow gate: local
transcribed all 4 `cockpit.html` fragments and all 5 test-file fragments (byte-verified
against cloud's plan both times, both dispatches exact on the first attempt — see
`kage-corrections` for the one incidental finding, an unrelated arm-trigger false-positive
from the substring "Event" in `addEventListener`, harmless/local-only). One real gap found
mid-execution, not caught by any of the three prior cold reviews: `send()` unconditionally
sending `stream: true` made Cycle 57's existing mock (`_openai_response`, a raw buffered JSON
body) silently stale against the real wire format — fixed by replacing it with
`_sse_response`, which frames the mock exactly like `serve.py`'s real SSE output, in the same
pass that removed the `xfail` marker per the DoD requirement below. Verified, not assumed:
`tests/test_cockpit_identity_switch.py` genuinely **PASSES** (not xfail) — `1421 passed, 0
xfailed`, full suite, twice, including the order-sensitive check (this test first, then the
three files a real asyncio leak would have broken). A separate live-browser happy-path probe
(11 checks, real Chromium, real `kage serve`, faked `engine.answer_stream`) confirmed:
lazy panel creation, collapsed-by-default, expand/collapse + chevron flip, reasoning text
genuinely accumulates across deltas, the panel persists as "THOUGHT FOR Ns" after completion,
the answer renders via `renderMarkdown`, no telemetry footer leaks into the answer, and the
receipt shows `qwen3:14b` — not `local:qwen3:14b` (confirming the label-stripping fix a v6
cold review found). Ruff clean on both changed files.

**A dedicated code-review pass (subagent, adversarial, live-testing) on the applied diff found
two real bugs the three pitch-level cold reviews couldn't have caught — implementation
details, not design gaps.** (1) The pre-existing Enter-key composer handler
(`cockpit.html:2654`) never checked `sendBtn.disabled`, so pressing Enter twice fired two
overlapping `send()` calls; harmless under the old buffered path, but this cycle's new
single-slot `activeAbort` variable meant the second call's controller silently clobbered the
first's, leaving an earlier request running unaborted — live-reproduced: a slow-then-fast
overlapping pair posted `history` chronologically scrambled. Fixed with a one-line guard.
(2) `finalizeThink` (the only place `clearInterval` was called) was reachable only via
`replaceThinking`/`replaceThinkingError`, but every early-return guard in the streaming loop
(`if (!thread.contains(thinking)) return;`, three sites) and the silent-`AbortError` catch
branch bypassed both — an identity switch mid-reasoning left the elapsed-timer `setInterval`
running forever against a detached node. Live-reproduced (interval count rose and never
dropped across a switch) and fixed with a single line in `send()`'s `finally` block, which
runs on every exit path -- one fix point instead of four. Both fixes verified live afterward,
6/6 checks, including a sanity check that the leak-detection instrumentation itself was
working (caught one bug in my own first verification attempt -- a stale `.think` panel from
a prior, persisted turn was satisfying the wrong `querySelector`, producing a false negative
before the probe itself was fixed). Full suite re-run clean: `1421 passed, 0 xfailed`.

**Nothing here is committed to git yet.**

*Superseded status line (v6). Not started — **cleared to build: W6 discharged
2026-08-11, no open questions remain within this cycle's scope.** v6 (2026-08-11) is a
subagent cold review of the v5 refresh, run independently against the live repo rather than
re-reading the document's own prose — it live-tested B4's proposed fix (patched cockpit.html
in memory only, drove Cycle 57's exact sequence against the patch, confirmed the leak closes
and the abort doesn't throw), independently reproduced W6's progressive-delivery result with a
different fake schedule, and confirmed the xfail/DoD interaction live (`1420 passed, 1
xfailed` on unmodified HEAD). Every citation, the B4 fix, W6, and the xfail/DoD interaction:
confirmed clean. One real finding: the justification paragraph for `textContent`-over-
`innerHTML` cited a `renderMarkdown` bug (unclosed fence dropping content) that no longer
reproduces — already fixed. The paragraph is rewritten below on the reason that does verify:
`renderMarkdown` is tested only against complete input, never a live-growing prefix. The
review's own live-testing of that citation surfaced a real, more severe, unrelated bug
instead — language-tagged fence openers (`` ```js ``, `` ```python ``, etc.) aren't recognized
as fences at all (`cockpit.html:1910`, exact-string match), and the real closing fence then
gets misread as a fresh opener, silently swallowing everything after it — already shipping on
the answer path today, cited here as corroborating evidence, not fixed by this cycle, filed
separately as its own paragraph inside the Definition of done, just above Non-goals. The
cycle's own decision (keep thinking tokens as `textContent`) does not change. A second
follow-up review pass then checked these specific edits against the repo and found the fence
bug's *description* understated its own severity (missing the "swallows subsequent content"
mechanism) and that the paragraph's illustrative example (an unclosed fence) was actually the
best-tested, safest shape in the file, undercutting its own point — both corrected in place.

*v5 (2026-08-11) is a **refresh pass, not a fresh cold review** — the design held up under v4 and none of the drift below touches the threat model, so re-running a full adversarial pass would be re-reviewing an already-reviewed design. What changed is the world, not the argument: `cockpit.html` moved twice since v4 (Cycle 55's markdown renderer `b86e5d7`, the repair-runbook link `06e8f3f`), and Cycle 57 shipped a Playwright harness that did not exist when v4 was written. Four fixes: (1) **every line citation was stale and all are re-derived against live HEAD** — the drift is ~190 lines, not the 1–3 lines earlier freshness passes found, so no citation here survived; (2) the thinking-token rule's justification was **factually false** — it claimed to match the answer's `textContent`, but Cycle 55 made the answer `renderMarkdown(answerText)` (`:2511`); the rule survives on a **stronger** reason, now stated, but it is a different one; (3) **the DoD's "touches no Python" line was wrong in both halves** and would have turned CI red on success — see the `xfail` entry below, the one finding here that actually blocks execution; (4) the Open question is **answered and closed** — Cycle 57 costed and built the harness it asked about. The `.think` CSS at `:334-339` is the only citation that did not move.*

*Superseded status line (v4) — kept as history. **Any line number appearing in this paragraph or
the v2 note below is stale by ~190 lines; do not use them.** The live citations are in the body.
Split out of `cycle-50-thinking-stream.md` on 2026-08-03 when Chirag scoped Cycle 50 down to its backend slice. Every finding below was produced by Cycle 50's review passes and carried here intact rather than re-derived. v3 (2026-08-04): a freshness pass now that both dependencies (Cycle 50 shipped, Cycle 51 got locked as the triage runbook) resolved — fixed a stale "Cycle 51 = markdown renderer" reference left over from before Cycle 51 was locked to a different meaning, confirmed `cockpit.html` is untouched since Cycle 49 so the line citations still hold (one 3-line drift on `scrollDown()` fixed), and noted the Cycle 50 dependency is now satisfied. v4 (2026-08-04) is this document's first real pre-code cold review, as a standalone cycle rather than a Cycle 50 appendix: independently re-derived every wire-protocol, DOM, and closure-race claim against live HEAD. No contradictions in the core design — B4's closure-race threat model checked out exactly, the wire-protocol gating (`stream_options.include_provenance`) behaves exactly as documented, and every JS hazard is implementable against what's actually in the file. Two real findings, both fixed: one more stale citation the freshness pass missed (`cockpit.html:2315` → `:2314`), and a strengthened W6 — Cycle 32's shipped streaming does **not** already validate this cycle's browser-fetch mechanism, because Cycle 32's consumer (Open WebUI) proxies through its own backend rather than fetching kage directly, so the one manual browser check W6 asks for is real evidence this repo doesn't otherwise have, not a formality. Also documented a non-blocking implementation nuance: the abort is not instant server-side, but the `thread.contains(thinking)` guard is what actually matters, not abort speed.*

*v2 (2026-08-03) applies Cycle 50's **fifth** cold review, which found a real drift spanning both documents: v1 of this file promised to "read provider + latency from the frame," while the frame Cycle 50 specified contained neither. Since Cycle 50 also suppresses the `[provider · Nms]` footer for opted-in clients, and `cockpit.html:2364`'s provider fallback is the empty string, shipping both as written would have rendered a **silently empty provider label** — the exact class of quiet degradation this document warns about elsewhere. Resolved by Cycle 50 adding `provider` to the frame while latency stays client-measured. The opt-in mechanism also changed from an `X-Kage-Client` header to a request-body field.*

*Date: 2026-08-03*
*Origin: bug #12 on the Cycle 47 live-test list. Deferred by Cycle 48, scoped by Cycle 49 v1–v2, cut from Cycle 49 v3 on size, cut from Cycle 50 on scope.*
*Depends on: **Cycle 50 must have shipped — it has** (v0.51.0, 2026-08-04, `24c8df4`). This
cycle is the consumer of the frame Cycle 50 produces. **Cycle 57 also now exists** and is a
hard mechanical dependency in one direction: it ships a `strict=True` xfail that this cycle's
success will flip to XPASS, which fails the suite unless removed in the same commit — see the
Definition of done. As of v5, `cockpit.html` has moved ~190 lines since Cycle 49 (Cycle 55's
renderer, then the repair-runbook link); every citation below is re-derived against live HEAD
at 2026-08-11.*
*Discipline: 7-step dev-workflow gate. Local writes all code and tests; cloud reviews every step.*

---

## What this fixes

Cycle 50 makes the SSE path carry a full, honest provenance frame and gates it behind
`stream_options.include_provenance`. Nothing consumes it yet. **The cockpit still sends no `stream`
field** (`cockpit.html:2544` — re-verified at HEAD, the request body carries only `model` and
`messages`), so it still takes the buffered path and still shows a static
`…` while kage works. Bug #12 is not closed until this cycle lands.

**This has now been deferred four times.** It should be scheduled deliberately rather than
allowed to slip again — the reason it keeps getting cut is that it is the only work in the
area with no automated test harness, and that fact does not improve by waiting.

---

## The locked UX decision (Chirag, 2026-08-03)

The thinking panel **persists in the finished turn, and is collapsed by default** — not
collapsed *after* completion, but collapsed **from the first reasoning token**. It is
expandable at any time, including mid-stream. The reference implementation is the Claude
extension in Antigravity.

```
   while streaming                    after completion
   ┌──────────────────────────┐       ┌──────────────────────────┐
   │ kage                     │       │ kage                     │
   │                          │       │                          │
   │  ▸ THINKING…      3s  ⌄  │  →    │  ▸ THOUGHT FOR 12s    ⌄  │
   │                          │       │                          │
   │                          │       │  17 × 23 = 391.          │
   │                          │       │                          │
   │                          │       │  ◉ local · qwen3:14b ·   │
   │                          │       │    0 arms · 0 masked     │
   └──────────────────────────┘       └──────────────────────────┘

   expanded (either state — click ▸)
   ┌────────────────────────────────────────────┐
   │  ▾ THINKING…                      3s   ⌃   │
   │    Okay, let's see. The user is asking     │
   │    for 17 multiplied by 23. I can break    │
   │    this into 17 × 20 plus 17 × 3…          │
   └────────────────────────────────────────────┘
```

**Why collapsed-by-default is the better spec, not just the chosen one.** It closes W2 from
Cycle 50's cold review for free: with the panel collapsed, thousands of reasoning tokens do
not each force a layout and do not push the answer off screen. The live elapsed timer on the
collapsed row *is* the processing indicator bug #12 asked for — "no visual signal exists"
was the complaint, and a ticking `▸ THINKING… 3s` is that signal. Expanding is opt-in
transparency, which is the correct default for a characteristic named **Silent** sitting
next to one named **Transparent**.

---

## The change — `cockpit.html` `send()` (`:2526-2564`)

- Send `stream: true` in the request body (`:2544`).
- **Opt in to provenance** by adding `stream_options: {"include_provenance": true}` to the
  request body. Cycle 50 gates both the provenance frame *and* the suppression of the
  `[provider · Nms]` footer delta on this flag. Without it the cockpit gets today's stream
  shape and no provenance. (Cycle 50 v4 used an `X-Kage-Client: cockpit` header; v5 replaced
  it with this body field so that clients ask for a *capability* rather than declaring an
  *identity* — otherwise a Playwright harness or `kage chat` would have to impersonate the
  cockpit to get an honest receipt.)
- **Read the body with `fetch` + `ReadableStream`, not `EventSource`.** `EventSource` cannot
  set an `Authorization` header and `serve.py:201` hard-requires `Bearer` on every POST (via
  `_authed`, `serve.py:36-37`) — an immediate
  401. CSP is fine: `connect-src 'self'` permits the same-origin fetch.
- Route `reasoning_content` into the collapsed panel; accumulate `content` into the answer.
- **Because Cycle 50 suppresses the footer once opted in, drop the footer regex** at
  `:2550-2553`. The regex does **three** jobs, not two — strip, label, latency — and each
  needs a different replacement:
  - **strip** — unnecessary once the footer stops arriving (`:2550-2551`);
  - **label** (`providerLabel`) — read `kage_provenance.provider` from the frame, **then strip
    a leading `local:` the same way the old regex-derived label did**
    (`cockpit.html:2552`, `.replace(/^local:/, '')`). `provenance.provider` for the local path
    is the raw `f"local:{model}"` string (`engine.py:177`), not the display form — wiring
    `providerLabel = prov.provider` verbatim would visually regress the receipt chip from
    `qwen3:14b` to `local:qwen3:14b`. Found by the v6 third cold review (2026-08-11). Cycle 50
    v5 added the `provider` key *specifically* for this label: `cockpit.html:2552`'s fallback
    is `''`, so suppressing the footer without reading it renders an **empty provider span**
    and passes an empty label to `__reportEngineTurn`. This was a real drift between the two
    documents, caught by Cycle 50's fifth cold review.
  - **latency** — keep the existing client-side fallback (`:2553`, `m ? m[2] : ms`, where `ms`
    comes from `performance.now()` at `:2548`). Cycle 50 deliberately does **not** put latency
    on the frame, because the client can always measure it.

  Dropping the regex while the footer still arrives would push telemetry into `history` and
  back out to the provider on the next turn. **Verify the suppression actually works before
  deleting anything.**
- **Keep `window.__reportEngineTurn(prov && prov.destination, providerLabel)`** (`:2555`,
  defined `:1124`). It drives the engine indicator, is not on the answer render path, and a
  rewrite will drop it with nothing failing visibly.
- **Thinking tokens land as `textContent`, never `innerHTML` — as a deliberate divergence from
  the answer, not a match to it (v5 correction, wording corrected in the v5 cold review).**
  Every prior version of this pitch justified this as "the same rule as the answer today."
  **That justification is now false.** Cycle 55 shipped `renderMarkdown` and the answer is
  `answer.innerHTML = renderMarkdown(answerText)` (`:2511`). The rule survives, on a
  *stronger* reason than the one it lost — but the v5 cold review found the first draft of
  that reason cited a bug that no longer exists, so this is the corrected version:

  `renderMarkdown` (`:1895`) is escape-first and was **verified and tested only against
  complete, final message text** — `tests/test_cockpit_render.py` calls it exactly once per
  case, on a whole finished string, for all 13 cases; nothing calls it repeatedly on a
  live-growing prefix, which is what per-delta rendering would require. (One example this
  paragraph previously led with does *not* actually make the point: an unclosed fence at
  end-of-input hits the exact flush path `tests/test_cockpit_render.py` already covers and
  passes — that shape is well-tested, not risky. It's dropped as the illustration below in
  favor of one that's genuinely untested.)

  The v6 cold review live-tested this directly rather than assume it, and the real,
  genuinely-untested risk it found is worse than "an edge case exists" — it's a **concrete,
  reproducible corruption mechanism that streaming would trigger repeatedly, not once.**
  Fence detection at `cockpit.html:1910` (`if (line === '```')`) is an **exact string match**,
  so a language-tagged opener — `` ```js ``, `` ```python ``, `` ```html `` — the normal form
  any real LLM output uses — is never recognized as a fence at all. `inFence` never flips on.
  Then the block's *real* closing ` ``` ` line arrives later, is an exact match, and gets read
  as a fresh **opener** instead (`:1919` never checks whether a segment is already open before
  flipping `inFence = true`) — so every real line of content after that closer is silently
  swallowed into a spurious, never-closed code block. Confirmed live: `renderMarkdown("before\n
  \`\`\`js\nlet x = 1;\n\`\`\`\nafter")` renders `after` inside a bogus `<pre><code>`, not as
  the paragraph it should be. Confirmed 4/4 language-tag variants; a bare fence as a working
  control renders correctly. **This bug is already live on the answer path today, is unrelated
  to streaming, and is not fixed by this cycle** — cited here because per-delta rendering
  during a streaming tagged code block would hit this exact misparse on every intermediate
  render, not just once at the end: real content arriving *after* an in-progress tagged fence
  would be swallowed on every re-render until the stream completes and the corrupted state
  happens to resolve. That is what "untested shape, not an edge case" concretely means here —
  it is cited as evidence that `renderMarkdown`'s line-based parsing is more fragile
  against the variety of real markdown shapes than "escape-first and safe" alone would
  suggest, which argues for *more* caution running it against per-delta partial input, not
  less. Filed separately for its own fix; see the note below.

  `textContent` is the correct call for the thinking panel, on the narrower, verified reason:
  a function tested only against complete input should not be run per-delta against
  input that is incomplete by construction. This is a divergence the implementer must make on
  purpose — a reviewer comparing this cycle's thinking panel against the neighbouring answer
  render will see an inconsistency and should find this paragraph rather than "fix" it.

  Rendering markdown in the *finished* thinking panel is a legitimate future question and
  explicitly **out of scope** — it would need its own once-at-end call, not a per-delta one.
- **No markdown renderer changes in this cycle.** Cycle 55 already shipped one (`:1895`); this
  cycle neither extends nor calls it. (v1/v2 of this doc called that future work "Cycle 51,"
  which was wrong twice over: Cycle 51 became the triage-part-two runbook, and the renderer
  itself shipped as Cycle 55 from that runbook's Phase 4 item C4.)

### `replaceThinking` must change (S6)

`cockpit.html:2514` does `node.innerHTML = '<div class="who">kage</div>'` — it wipes the
whole node, including a streamed `.think` panel, before appending the answer. The locked
decision (persist) is therefore **not** compatible with "consume the provenance frame for
the existing `replaceThinking(…)` call." `replaceThinking` must preserve an existing
`.think` child and re-attach it above the answer.

### The identity-wall crossing this rewrite must not re-ship (B4)

`__resetChatContext` (`:2462`, wired at `:1311` on identity switch) does
`thread.innerHTML = ''; chatId = …; history = []`. That **rebinds** the IIFE-scoped
`history`, and an in-flight `send()` closure resolves `history` at push time (`:2556-2557`) — so
it pushes identity A's question and answer into identity B's array, which is resent as
`messages` on B's next turn, under B's identity, and on a cloud destination through the gate
to the provider.

Pre-existing (`await fetch` has the same window today), but this cycle rewrites exactly this
function, and streaming makes it strictly worse: the detached `thinking` node keeps receiving
tokens for the rest of the generation, and there is no `AbortController` anywhere in
`send()`, so the Ollama generation keeps running too.

**This is no longer a reasoned threat model — it is a reproduced bug (v5).**
`tests/test_cockpit_identity_switch.py` (Cycle 57) drives a real Chromium against a real
`kage serve`, holds turn 1's response open, switches identity mid-flight, then releases it.
Turn 2's outgoing body then contains **all three** messages — identity A's question, A's
answer, and B's question — verified 2026-08-11. A positive control asserts
`x-kage-identity == school` *first*, so the failure cannot be a "nothing actually switched"
artifact. The test is deterministic, not timing-dependent: the identity-switch handler
(`:1311`) is fully synchronous, so `page.click()` returning guarantees the rebind already
happened.

**Required, not optional:** register an `AbortController` that `__resetChatContext` aborts,
and guard with `if (!thread.contains(thinking)) return;` before any render or `history.push`.

**The abort is not instant server-side, and the guard is what actually matters, not the
abort's speed.** `serve.py`'s local-stream path reads from a blocking `urlopen`; closing the
browser fetch only surfaces on the server's *next* write attempt, caught by a bare
`except OSError: pass`. Ollama keeps generating for a beat after the client aborts. This
doesn't weaken the fix — the `thread.contains(thinking)` guard is what actually prevents a
stray late token from rendering or pushing into history, independent of how fast the
generation itself stops. Don't scope a faster server-side cancel into this cycle; the guard
already closes the gap that matters.

### Four JS hazards to pin, because a small model will get them wrong

- **Frame splitting.** An SSE `data:` line can split across two `reader.read()` chunks.
  Buffer, split on `\n\n`, keep the trailing partial. This breaks *intermittently* — under
  load, not in a quick manual test.
- **`[DONE]`.** The stream ends with `data: [DONE]`, which is not JSON. Guard before
  `JSON.parse`.
- **A cloud turn produces no reasoning at all — ever.** `answer_stream`'s masked branch
  yields exactly one content delta and nothing else (the Cycle 32 invariant). The panel must
  be created **lazily, on the first reasoning delta**, not eagerly on send — created eagerly
  it opens empty on every cloud turn and then vanishes, which reads as a glitch. The honest
  cloud state is a plain "waiting on `<provider>`…" line. Silence, not a fabricated thought
  stream. This is the one place the local/cloud asymmetry is visible to the user, and it
  should look deliberate.
- **Autoscroll only when already pinned to the bottom.** `scrollDown()` (`:2464`) is
  `thread.scrollTop = thread.scrollHeight`, a forced layout. Calling it per delta while the
  user is reading scrollback yanks the view away from them. Note it is called from five sites
  (`:2469`, `:2475`, `:2517`, `:2523`, and itself) — this cycle changes only the new per-delta
  call site, not the existing four.

### The `.think` CSS needs one new rule (W1)

`cockpit.html:334-339` defines `.think`, `.th-head`, `.car`, `.steps`, `.steps .m` — real,
unused, and from the locked mockup. But its shape is a **labeled discrete-step list**:
`.steps li` is a flex row and `.steps .m` is an uppercase mono label with
`min-width: 46px; flex: none`. That is a design for `RECALL — 4 notes`, not a token stream.
Reused verbatim it produces one `<li>` with an empty label and a 46px dead gutter. Jugaad
says use what exists; it does not say pretend a step-list is a token stream. Budget one rule
for a flowing-text variant, and keep `.th-head` / `.car` exactly as they are — that part
fits the collapsed row perfectly.

---

## Before writing any code (W6) — ✅ DISCHARGED 2026-08-11

**Result: PROGRESSIVE, confirmed in a real browser. Cycle 52's core assumption holds.**

Probed with a real Chromium loading the **real cockpit page** (real origin, real CSP header,
real injected token) against a real `serve._Handler`, with `engine.answer_stream` faked to emit
8 deltas on a fixed 300ms schedule so arrival timing measures the *transport* rather than the
model. Everything under test was real; only the emit schedule was synthetic.

| Server emits | Browser sees | Lag |
|---|---|---|
| 300ms | 307ms | +7ms |
| 600ms | 605ms | +5ms |
| 900ms | 906ms | +6ms |
| 1200ms | 1207ms | +7ms |
| 2400ms | 2411ms | +11ms |

Arrival spread 2.10s against a ~2.4s emit window; first chunk at 0.31s. Buffering would have
produced a single arrival at ~2.4s. So delivery is not merely progressive — it adds
**essentially zero latency**, despite HTTP/1.0 + `Connection: close` + no `Content-Length` +
no `Transfer-Encoding: chunked`, which is exactly the combination that entitled a client to
buffer and was the reason W6 existed.

Four things this cycle depends on were confirmed in the same run, each previously an
assumption:

- **`reasoning_content` deltas arrive** — the thinking panel has real data to render.
- **`kage_provenance` arrives on the stop frame** — `stream_options.include_provenance` works
  end-to-end *from a browser*, not just from `curl`.
- **`data: [DONE]` is really there** — the non-JSON sentinel the `[DONE]` hazard guards against
  is real, not defensive folklore.
- **CSP permits it.** The fetch ran from inside the cockpit page under its real
  Content-Security-Policy header, so `connect-src 'self'` allows this. The pitch asserted this;
  it is now evidence.

Frame count was exactly 10 = 5 reasoning + 3 content + 1 stop + 1 `[DONE]` (9 arrivals, because
the stop frame and `[DONE]` share one flush).

**Honest limit: this proves Chromium.** Safari's `fetch` could in principle differ on a
bodiless HTTP/1.0 response. Not worth blocking on — Chromium-family is the cockpit's real
target and a Safari regression would be loud and immediate — but it is untested, not proven.

*Original W6 statement, kept because its reasoning is why the probe was worth running:*

**Confirm progressive delivery in an actual browser.** Cycle 50's `curl -N` probe proves the
*server* streams. `BaseHTTPRequestHandler` is HTTP/1.0 with `Connection: close` and no
`Content-Length`; `fetch` + `ReadableStream` *should* deliver progressively, but nothing has
confirmed it in a browser. It is the single assumption this entire cycle rests on and it
costs one manual check. If it buffers, the cycle is dead on arrival and better known now.

**This is not already answered by Cycle 32's shipped streaming, and it would be easy to
assume it is.** Cycle 32 dogfoods real, working streaming — but its consumer is Open WebUI
(`docs/cycle-50-thinking-stream.md:271`), and Open WebUI's own backend proxies the request
and re-delivers to its frontend over its own channel, not a direct browser `fetch()` against
kage's server. So Cycle 32's success never exercised the exact mechanism this cycle newly
needs: a browser doing `fetch` + `ReadableStream` directly against kage's
`BaseHTTPRequestHandler`. W6's one manual check is not a formality — it is the only evidence
this repo will have for that specific path, and skipping it on the assumption that "streaming
already works" would be a real mistake, not a shortcut.

**W6 is only partly discharged by Cycle 57, and the gap is the whole point (v5).** Cycle 57
proves a real browser drives this cockpit against a real `kage serve` — that removes all the
*scaffolding* risk (server fixture, routing, selectors, token injection). It does **not**
answer W6, because its test exercises the **buffered** path; it never opens a
`ReadableStream`. The one thing W6 asks about is the one thing Cycle 57 does not touch. What
changed is the cost, not the requirement: satisfying W6 properly is now a short script on
proven infrastructure rather than a from-scratch harness. Do it as a probe before writing
cycle code — a `curl -N` and a browser `fetch` can disagree, and that disagreement is exactly
what W6 exists to catch.

---

## Definition of done

- Thinking tokens stream live for a local turn, in a panel that is **collapsed by default**
  and expandable mid-stream.
- The panel **persists** in the finished turn as `▸ THOUGHT FOR Ns`, still expandable.
- A cloud turn shows no panel and no fake activity — a plain "waiting on `<provider>`…".
- **A local turn shows `◉ local`, not `☁ cloud`** — the receipt is rebuilt from Cycle 50's
  frame, not from an absent object. (`prov = prov || {}` at `:2480` means absent provenance
  renders the *cloud* chip — an active lie, not a blank.)
- **A failed local turn also shows `◉ local`**, from Cycle 50's serve-synthesized fallback —
  which carries `destination` and **nothing else**. The render must therefore show **no**
  "Stayed fully local" reassurance on that turn: an absent `egressing_arms` means *unknown*,
  not *empty*. Today's code is already correct here (`cockpit.html:2503` guards on
  `Array.isArray(prov.egressing_arms) && prov.egressing_arms.length === 0`, so absent → not
  an array → no claim), **but this cycle rewrites `receiptHtml`'s caller and nothing else
  pins it.** Assert it.
- **A local turn that ran `browser`/`websearch` does not claim "nothing left your machine."**
- Switching identity mid-generation aborts the request, renders nothing into the new
  identity's thread, and pushes nothing into its `history`.
- **Remove the `xfail` marker from `tests/test_cockpit_identity_switch.py` in the same commit
  as the B4 fix. This is a blocker, not housekeeping (v5).** That test is
  `xfail(strict=True, raises=AssertionError)`. The line directly above is exactly what it
  asserts — so the moment this cycle succeeds, the test **XPASSes**, and `strict=True` turns an
  unexpected pass into a **failure**. Shipping the fix without removing the marker takes CI red
  *because the cycle worked*. Delete the `@pytest.mark.xfail(...)` line and its docstring
  paragraph explaining the marker; the test then stands as the permanent regression guard it
  was always built to become. If it does **not** pass once the marker is gone, the B4 fix is
  incomplete — that is the signal, and it is the entire reason Cycle 57 was built first.
- **Full suite still green.** Note this cycle *does* touch Python after all — one marker in
  `tests/test_cockpit_identity_switch.py` (prior versions said "touches no Python," written
  before Cycle 57 existed). That single deletion is the sole permitted Python change; the
  Non-goal below still holds for `src/`.
- Mistake log per step via `kage remember --project kage-corrections`.

**Found, not fixed here — filed separately (v6):** `renderMarkdown` (`cockpit.html:1910`)
does not recognize language-tagged fence openers (`` ```js ``, `` ```python ``, `` ```html ``,
etc.) — the fence check is an exact string match (`line === '```'`). The consequence is worse
than the opener alone rendering wrong: because the tagged opener is never recognized,
`inFence` never flips on, so the block's *real* closing ` ``` ` line — also an exact match —
gets read as a fresh **opener** instead (`:1919` never checks whether a segment is already
open). Every real line of content after that misread closer is then silently swallowed into a
spurious, never-closed code block. Confirmed live:
`renderMarkdown("before\n\`\`\`js\nlet x = 1;\n\`\`\`\nafter")` renders the word `after`
trapped inside a bogus `<pre><code>` instead of as its own paragraph. Confirmed 4/4
language-tag variants; a bare fence as a working control renders correctly. This is already
shipping on the real answer-render path today, is unrelated to streaming, and is **out of
scope for this cycle** — Cycle 55's markdown renderer is a Non-goal here (see below). The fix
needs to check `currentSegment`/fence state before treating any ` ``` ` line as an opener, not
just widen the line-1910 comparison to accept a trailing language tag — widening it alone
would still misread the real closer as a second opener whenever the *original* tagged opener
is ever missed for any other reason. Needs its own hotfix cycle.

## Non-goals

- **No markdown rendering of thinking tokens** — not per-delta (see the reasoning above: the
  input is malformed by construction mid-stream), and not once-at-end either, which is a
  legitimate but separate question. Cycle 55's renderer is untouched by this cycle.
- No streaming for `/v1/agent` — Cycle 46's agent path is a separate buffered POST with its
  own receipt.
- **No changes to `src/`.** If this cycle needs a Python change in `src/`, Cycle 50 got
  something wrong and that is the finding, not a scope extension. (The one `tests/` change —
  removing Cycle 57's xfail marker — is required, and is in the Definition of done.)

## ~~Open question~~ — CLOSED 2026-08-10

**Was: "Is manual-only verification acceptable here?"** It asked whether a Playwright script
covering "switch identity mid-generation" was worth costing before deciding.

**Answered: it was costed, approved by Chirag, and built** as
[Cycle 57](cycle-57-cockpit-browser-harness.md) — deliberately *before* this cycle, so the fix
lands against a guard that already exists and already fails. That inverted the risk this
question was worried about: B4's quiet failure mode is now the single **loudest** thing in the
cycle, because a `strict=True` xfail fails the suite in *both* directions — if B4 is left
unfixed, and if it is fixed without removing the marker.

The residual answer to the original question is that manual verification remains acceptable
for the rest of the cycle — the panel, the collapse behaviour, the receipt — because those
failure modes really are loud and immediate. The one quiet risk was the identity wall, and it
now has a test. W6 was the one open verification item left; it was probed and **discharged
2026-08-11** (progressive delivery confirmed). **There are no open questions or unverified
assumptions blocking this cycle.**
