# Cycle 50 — The thinking stream, backend: the receipt must survive SSE

*Status: **PITCH v4 — ready to build.** Not started. **Scoped to Slice A (backend) only**, per Chirag 2026-08-03.*

*The cockpit half — `stream: true`, the collapsed thinking panel, the receipt rebuild — is fully specified in **[`docs/cycle-52-cockpit-thinking-ui.md`](cycle-52-cockpit-thinking-ui.md)** and is a separate cycle. **Bug #12 is not closed by this cycle; this cycle makes closing it safe.** Everything below about `cockpit.html` is retained only as the reason the backend must be shaped this way.*

*Review history — four passes. v1 inherited two cold reviews from `cycle-49`, where this work was scoped and then cut. **v2 (2026-08-03) was an independent from-scratch re-draft** — rewritten blind against the live code, then diffed against v1 — which confirmed v1's three findings, corrected one framing error in the re-draft itself, and added five things v1 lacked (live probe evidence, the orphaned `.think` CSS, the cloud-turn panel hazard, the A/B split, the think-flag provenance). **v3 applied an adversarial subagent cold review** that found **5 blockers and 6 spec gaps neither authoring pass could see** — every one independently re-verified before acceptance. The two that mattered most: v2's "drop the footer regex" recommendation would have pushed telemetry into conversation history and back out to the provider, and v2's claim that Slice A "adds a frame nothing yet consumes" was **false** — Open WebUI is the streaming consumer, and Slice A as written would have started shipping real unmasked PII to it. Both are closed by one request header (§3b). **v4 is the scope cut.** All `engine.py` citations were re-verified at HEAD `32c9fdc` after Cycle 49 shifted them by +2/+3; the reviewer re-checked every one and found a single off-by-one, now fixed.*

*Date: 2026-08-02 (v1) · 2026-08-03 (v2–v4)*
*Origin: bug #12 on the Cycle 47 live-test list. Deferred by Cycle 48 (wrong reason), scoped by Cycle 49 v1–v2, cut from Cycle 49 v3 on size, split from its own UI half in v4.*
*Successor: Cycle 52 (the cockpit panel). Depends on nothing; Cycle 52 depends on this.*
*Discipline: 7-step dev-workflow gate. Local writes all code and tests; cloud reviews every step.*

> **Why the backend is worth its own cycle.** It is the half with a real test harness, and
> it is the half that carries every honesty guarantee: the receipt Cycle 49 shipped
> yesterday does not currently survive the streaming path at all. Shipping it alone changes
> nothing a user sees — by design, and verified by the `X-Kage-Client` gate — which is
> exactly what makes it safe to land ahead of an untestable UI change.
>
> **Bug #12 is the highest-value item on the original 16-item list** and has now been
> deferred four times. Cycle 52 should be scheduled deliberately rather than allowed to
> slip a fifth.

---

## What this fixes

The user pays for a reasoning model. `ollama_think: True` is live in config. Ollama emits
thinking tokens, `engine.py` yields them, `serve.py` forwards them over SSE — and the
cockpit throws them away by never asking for them.

**The one line responsible** — `cockpit.html:2356`, the `send()` request body:

```js
body: JSON.stringify({ model: (…), messages: history.concat([{ role: 'user', content: text }]) }),
//                            ^ no `stream` field → serve.py:206 is never true
```

**What already works, verified at HEAD:**

```
engine.py:145-147   msg.get("thinking")  → yield {"type": "reasoning", "delta": th}
serve.py:365-366    d["type"] == "reasoning" → _emit({"reasoning_content": d["delta"]})
serve.py:206-207    if body.get("stream"): → self._stream_response(...)
```

**And verified live, not just read (v2, 2026-08-03).** A `curl -N` with `"stream": true`
against the *running* `kage serve` returned real token-by-token reasoning:

```
data: {… "delta": {"reasoning_content": "Okay"}}
data: {… "delta": {"reasoning_content": ","}}
data: {… "delta": {"reasoning_content": " let"}}      … and so on
```

The same probe over a complete 266-line stream returned `grep -c kage_provenance` → **0**,
which is problem (a) below, observed rather than inferred. Two supporting facts from the
same pass: `cli._ollama_chat_payload` (`cli.py:432-448`) is the single source of truth for
the `think` flag across *both* the buffered and streaming paths, so the flag cannot drift
between them; and the buffered path already discards thinking correctly (`cli.py:482`
yields `message.content` only), so there is nothing to fix there and nobody should try.

**The panel is already designed.** `cockpit.html:334-339` defines `.think`, `.th-head`,
`.car` (caret), `.steps`, and `.steps .m` — a collapsible thinking panel from the locked
mockup spec. Grep finds **zero markup using any of them**: the CSS shipped, the wiring
never did. Jugaad — use it, do not invent a second thinking style next to it.

**Cycle 48's stated blocker was wrong, and this is settled.** It deferred #12 because
flipping chat to SSE "touches Cycle 32's asymmetric mask invariant." It does not.
`engine.answer_stream` (`engine.py:165-172`) already self-enforces that invariant:
`if not prep["masked"]` streams local live, `else` calls `_finish_buffered` and yields the
cloud answer as one whole content delta. `masked = destination != "ollama"` is set once
(`engine.py:25`) and never re-evaluated. Both cold reviews confirmed this independently.
**This cycle does not modify that branching, the buffering, or the gate.**

---

## The three real problems, in severity order

### (a) Streaming without provenance renders a FALSE destination chip

Not a missing receipt — a lying one. `cockpit.html:2291` does `prov = prov || {}`, then
`loc = prov.destination === 'ollama'`. With provenance absent, `loc` is `false`, so a
**purely local turn renders `☁ cloud`** with `0 arms · 0 masked`, and neither the
egress-diff branch nor the `else if (loc)` "stayed local" branch fires.

`_stream_response` emits content deltas, reasoning deltas, and a `[provider · Nms]` footer,
and nothing else. The buffered path's `kage_provenance` (`serve.py:224`) has no streaming
counterpart. **Turning on streaming without fixing this is strictly worse than leaving it
off.**

### (b) The streaming path silently loses `sources`

`serve.py:385` passes a hardcoded `[]` to `_record`; `serve.py:226` passes
`result["sources"]`. `answer_stream` never surfaces `prep["sources"]` at all. Making
streaming the cockpit default zeroes `session_turns.note_ids` for every future turn.

Cycle 49 explicitly decided that column is a provenance record worth preserving — it is the
one reference `forget` deliberately does *not* clean. Emptying it here would make that
decision meaningless.

**Verified shape-safe:** `engine.py:111` returns `"sources": prep["sources"]` — the same
object, a `list[str]` of note ids. `_record` (`serve.py:387`) →
`_session._record_owui_turn(…, sources, model)` takes exactly that. No conversion needed.

### (c) The error path re-opens (a)

If `_run()` raises, `serve.py:374-375` emits an interrupt delta and the engine never yields
provenance — so a *failed local* turn renders `☁ cloud`. Serve knows `destination`; it is a
parameter. **Provenance must be emitted unconditionally: engine-supplied, or
serve-synthesized as a minimum `{"destination": destination}`.**

---

## Why the fix is bounded

Both branches already hold everything needed:

| Field | Local branch (streaming) | Cloud branch (buffered-in-stream) |
|---|---|---|
| `destination` | argument in scope | argument in scope |
| `arm_names` | `prep["arm_names"]` | `result["arm_names"]` |
| `egressing_arms` | `prep["egressing_arms"]` | `result["egressing_arms"]` |
| `warm_facts_count` | `prep["warm_facts_count"]` | `result["warm_facts_count"]` |
| `sources` | `prep["sources"]` | `result["sources"]` |
| `masked_count` | **0 by construction** | `result["masked_count"]` |
| `egress_diff` | **`[]` by construction** | `result["egress_diff"]` |

The two zeros hold — **but v1/v2's stated reason for them was factually wrong, and cold
review #3 caught it by re-running the grep.**

v2 claimed `gate.two_pass_gate` is "called at exactly three sites (`engine.py:87, 90, 93`),
all inside `if prep["masked"]`." `grep -rn "two_pass_gate(" src/` returns **22 sites**, and
one of them — **`arms.py:356`** — is reachable on the local, unmasked path:

```
engine.py:47    arm_names = _cli._detect_arms(question, identity)   # runs regardless of masked
engine.py:51    result = await _cli._call_arm(arm_name, question, identity)
arms.py:355     if arm.get('egresses_query', egressing_default):
arms.py:356         question = gate.two_pass_gate(question, source=f'{transport}-arm')[0]
```

So on a **local** turn that triggers `browser` or `websearch`, the gate *does* run and PII
*is* substituted before a real network egress.

**The zeros still hold, for a narrower and correct reason:** `arms.py:356` passes no
`existing_mapping` and discards the returned map (`[0]`), so it cannot populate
`_finish_buffered`'s `_req_map`. The three sites that share `_req_map` are
`engine.py:87/90/93`, all inside `if prep["masked"]`. `_disclosure_gate` is likewise gated
(`engine.py:28-30`); arm data goes through `guard.neutralize` and warm facts through
`warm_producers.render_s`, neither of which populates `_req_map`. `prep`'s key set is at
`engine.py:77`; `egress_diff` is a literal `[]` when `masked` is False (`engine.py:103`).

**The honesty consequence, stated rather than hidden.** A streamed *local* turn that ran
`browser`/`websearch` renders `1 arm · 0 masked` even though the gate substituted values at
a genuine egress. This is **pre-existing** — `answer_once` has the identical gap today — and
fixing it is out of scope. But a cycle whose entire subject is a receipt that must not lie
does not get to print "**0 by construction**" in bold and move on. Carry this to Cycle 51.

**`egressing_arms` (added to the table above) is real, not speculative** — Cycle 49 Slice
3 shipped it. The streaming provenance frame must carry it, or the receipt regresses on
exactly the axis Slice 3 just fixed.

---

## The change

### 1. `engine.answer_stream`

Yield a terminal `{"type": "provenance", "value": {…}}` frame in **both** branches, built
from the table above. Must be the last yield in each branch.

**The payload key is `value`, not `delta`.** Naming it `delta` would (a) let it fall
through `serve.py:367-369`'s unconditional `parts.append` into the user's conversation
history, and (b) make `test_stream.py:79`'s golden invariant fail *correctly*, since
`egress_diff[].placeholder` is by definition placeholder-shaped.

### 2. `serve._stream_response`

- **Handle `"provenance"` as an explicit third case.** The existing `else` appends to
  `parts` unconditionally (`serve.py:367-369`), and `parts` feeds `_record`.
- **Never route it through `_emit`.** `_emit` (`serve.py:358-361`) wraps its argument into
  `choices[0].delta`. `egress_diff[].value` is the **real unmasked value** (`engine.py:103`);
  the buffered path deliberately keeps `kage_provenance` at the top level, a sibling of
  `choices` (`serve.py:224`), outside the message-content namespace that OpenAI-compat
  clients persist and forward. Open WebUI is a live consumer of this endpoint.
- **Preferred shape: merge into the existing stop chunk** (`serve.py:379`). It already has
  correct `choices`/`finish_reason` structure, so no new chunk type is introduced and no
  client-compat surface is added. Capture the frame into a local during `_run()`, merge at
  write time.

  *Why this matters concretely:* `test_stream.py:119-124` iterates **every** chunk doing
  `c["object"]`, `c["choices"][0]["delta"].get(…)` and `c["choices"][0].get("finish_reason")`.
  A standalone provenance chunk with no `choices` key raises `KeyError` there. Merging into
  the stop chunk sidesteps this entirely. If a standalone chunk is chosen instead, it
  **must** carry `"choices": [{"index": 0, "delta": {}}]`.
- **Thread `sources` into `_record`** (`serve.py:385`) instead of the hardcoded `[]`.
  **`sources` must be stripped from the frame before serialization** — it exists only to
  reach `_record`. Left in, the streaming `kage_provenance` gains a seventh key the buffered
  one (`serve.py:224`, six keys) does not have, giving one documented contract two shapes,
  and ships note ids to the client for no reason.
- **Emit provenance unconditionally**, including on the exception path — see (c).
  **HARD RULE: the serve-synthesized fallback carries `destination` and nothing else.**
  The natural thing to write is a "complete" default —
  `{"destination": …, "arm_names": [], "egressing_arms": [], "masked_count": 0, "egress_diff": []}`
  — and that renders `cockpit.html:2314`'s absolute claim **"🛡 Stayed fully local — nothing
  left your machine"** on a turn where `_prepare` may have already invoked the `browser` arm
  before crashing. Cycle 49 wrote this trap down in advance: *"an absent key means empty
  means the reassurance still renders — so every path that forgets to thread the field
  silently regresses, **starting with the streaming path Cycle 50 adds next**."* An absent
  `egressing_arms` must make the cockpit render *no* reassurance, not a false one.

### 3. `cockpit.html` — NOT IN THIS CYCLE

Moved in full to **`docs/cycle-52-cockpit-thinking-ui.md`**: `stream: true`, the
`fetch` + `ReadableStream` reader, the collapsed-by-default thinking panel, the
`replaceThinking` change, the `AbortController` fix for the identity-switch crossing, and
the four JS hazards. Cycle 52 also carries the locked UX decision (the panel persists,
collapsed from the first token, expandable at any time).

**What matters here is only this:** every constraint in §3b below exists because of what
Cycle 52 will do with the frame. Get the shape wrong now and Cycle 52 inherits a receipt
that lies.

### 3b. The client hint — `X-Kage-Client: cockpit` (v3, closes two blockers with one header)

Cold review #3 found two independent problems that share one fix.

**Problem 1 — v2 said "drop the footer regex." That was wrong and would have leaked
telemetry into conversation history.** `serve.py:376-378` computes `latency_ms` and `prov`
and emits `\n\n[provider · Nms]` as a **content delta**. The regex at `cockpit.html:2362-2364`
does *two* jobs, and v2 only noticed one:

```js
var m = raw.match(/\n\n\[(.+) · (\d+)ms\]$/);
var answerText = m ? raw.slice(0, m.index) : raw;   // ← the STRIP. Not replaceable by the frame.
var providerLabel = m ? m[1].replace(/^local:/, '') : '';   // ← the LABEL. This one the frame replaces.
```

`answerText` feeds `history.push` (`cockpit.html:2369`), which is resent as `messages` on
the next turn (`:2356`) → `_prepare` → the prompt → and on a cloud turn, through the gate to
the provider. Drop the regex and every turn's telemetry becomes permanent conversation
context, growing monotonically. Server-side `parts` correctly excludes the footer, so
`session_turns` would stay clean while the client's history silently diverged from it.

**Problem 2 — v2's claim that Slice A "adds a frame nothing yet consumes" is false.**
Open WebUI is the streaming consumer — `serve.py:206` exists *for* it. The buffered
`kage_provenance` (`serve.py:224`) has never reached OWUI, because OWUI does not use the
buffered path. And `egress_diff[].value` is the **real, unmasked** value —
`tests/test_serve.py:700` asserts exactly that (`"realsecret@example.test" in
resp["kage_provenance"]["egress_diff"][0]["value"]`). Merging provenance onto the stop chunk
unconditionally would start shipping real PII into a third-party front-end process on every
streamed cloud turn, where it previously did not go.

**The fix — one request header.** The cockpit already sends `X-Kage-Identity`; it sends
`X-Kage-Client: cockpit` too. `serve._stream_response` then:

- **merges `kage_provenance` into the stop chunk only when the hint is present.** OWUI's
  wire shape is byte-for-byte unchanged, so Slice A becomes *genuinely* behaviour-neutral
  for every existing consumer — which is what makes the "independently shippable" claim
  honest rather than assumed.
- **skips the `[provider · Nms]` footer delta only when the hint is present.** OWUI keeps
  it for compat; the cockpit stops receiving it, which removes the strip requirement, the
  history-poisoning risk, *and* the "user briefly sees telemetry in the answer body" flash
  v2 flagged as an unavoidable downside. The cockpit reads provider and latency from the
  frame instead.

This is the ponytail answer: one header, two blockers, no new endpoint, no new mechanism,
and it strictly *reduces* what crosses the wire. **The `X-Kage-Client` check must be exact
string equality against `"cockpit"`** — not truthiness, not a prefix — so a future client
cannot opt itself into PII delivery by sending any non-empty value.

### 4. Tests that must change — named, because weakening one without replacing it is the trap

| File:line | What it is | Required change |
|---|---|---|
| `test_stream.py:79` | **Golden invariant** — `"".join(d["delta"] for d in deltas)` across every delta; `KeyError`s on a `value`-keyed frame | Narrow the comprehension to `d["type"] in ("content", "reasoning")`. **Do not** rename the frame key to make it pass. |
| `test_stream.py:84` | `stream_server` fixture — fake `answer_stream` yields only reasoning + content | Must also yield a provenance frame with a **non-empty `egress_diff`**, or the new assertions pass vacuously |
| `test_turn_recording.py:93` | `stream_rec_server` fixture — same stale fake | Same, plus keep `test_streaming_records_content_not_footer` asserting the recorded turn is unchanged |

**Two compensating assertions must be added** to replace what the narrowing gives up:

1. No chunk's `choices[0]`, serialized, contains any `egress_diff` **value**. Assert against
   the **raw SSE bytes**, not the rendered page.
2. The recorded assistant turn contains no provenance JSON — `session_turns` stays clean.

### B3 — every assertion above passes green while the feature is completely broken

This is the most dangerous finding in cold review #3, because the test plan *looks*
thorough. Trace the state where the fixtures are updated but `serve._stream_response` never
gets its explicit `"provenance"` case:

1. Fake yields `{"type": "provenance", "value": {…}}`.
2. `serve.py:367-369`'s `else:` → `parts.append(d["delta"])` → **`KeyError: 'delta'`**.
3. Raised inside `_run()` → caught by `serve.py:374 except Exception` → `_emit({"content":
   "…stream interrupted…"})`.
4. Footer, stop chunk, and `[DONE]` are all still written (`serve.py:376-382`).

| assertion | result in the fully-broken state |
|---|---|
| `test_stream.py:119` all chunks are `chat.completion.chunk` | **passes** |
| `:122` reasoning contains "let me think" | **passes** — emitted before the failure |
| `:123` content contains "final answer" | **passes** — emitted before the failure |
| `:124` some chunk has `finish_reason == "stop"` | **passes** |
| `test_turn_recording.py:123` recorded turn is clean | **passes** — the interrupt is never `parts.append`ed |
| compensating assertion 1 (no `egress_diff` value on the wire) | **passes vacuously** |
| compensating assertion 2 (no provenance JSON recorded) | **passes vacuously** |

Both compensating assertions are **negative-only**, and total failure satisfies them most
strongly of all. The entire Slice A plan yields zero signal on whether the feature works.

**Required positive assertions** in `test_serve_stream_true_returns_sse`:

- the chunk carrying `finish_reason == "stop"` has `kage_provenance`, with `destination`
  **and** the fixture's non-empty `egress_diff`;
- `"stream interrupted" not in raw` — the one assertion that fails loudly on the path above.

### Three more tests the v2 table missed

| Test | Why it must change |
|---|---|
| `test_stream.py:139-151` `test_serve_stream_error_still_emits_done` | This **is** DoD item (c) — its `boom_stream` fake (`:142`) raises before any yield, i.e. the failed-local-turn scenario. Must assert the stop chunk still carries `kage_provenance` with `destination == "ollama"`. Without it, "a failed local turn shows ◉ local" is an unenforced promise. |
| `test_turn_recording.py` (`rec_store` fixture, `:13-19`) | DoD item (b) — `session_turns.note_ids` populated after a streamed turn — has no assertion at all. This fixture builds a real `Store` + `init_schema()`, satisfying the **real-schema test rule**. Its `_turns()` helper (`:22-29`) selects only `role, content`; add `note_ids`. |
| `test_stream.py:182` `assert all(d["delta"] for d in deltas)` | Runs against the **real** `_stream_local`. If the provenance yield is put inside `_stream_local` — the plausible misreading, since that is where the loop lives — this fails with `KeyError`. **That failure is correct.** The fix is to move the yield up into `answer_stream`, never to soften this assertion. |

---

## Scope (v4)

```
   THIS CYCLE   engine.py + serve.py    provenance frame + sources threading
                                        + X-Kage-Client gate + tests
   CYCLE 52     cockpit.html            stream: true, collapsed thinking panel,
                                        receipt rebuild, AbortController
```

**This cycle is observably a no-op.** With the `X-Kage-Client` gate (§3b), no existing
client's wire shape changes: Open WebUI keeps its footer and receives no provenance, MCP and
`kage ask`/`kage chat` never touch this path at all, and the cockpit stays on the buffered
path because it does not yet send `stream: true`.

That is the point, and it is the thing to verify hardest. v2 claimed behaviour-neutrality
by assumption and was wrong — Open WebUI *is* the streaming consumer. v4 claims it by
construction, and the DoD below makes it an assertion rather than a belief.

---

## Definition of done

- Suite green; the test files above updated with both compensating assertions **and the two
  positive assertions from B3** — a run where `serve` never handles the provenance frame
  must go **red**, not green. Verify by meta-check: omit the `"provenance"` case on purpose,
  confirm the suite fails, then restore.
- **A request without `X-Kage-Client: cockpit` gets a byte-identical stream to today** — no
  `kage_provenance`, footer delta still present. This is the assertion that keeps Open WebUI
  safe and makes the no-op claim true rather than assumed.
- **A request with the header gets `kage_provenance` on the stop chunk**, carrying
  `destination`, `arm_names`, `egressing_arms`, `warm_facts_count`, `masked_count`,
  `egress_diff` — and **not** `sources`.
- **A failed local turn still gets provenance**, serve-synthesized, carrying `destination`
  and nothing else — no zero-filled `egressing_arms` (S1).
- **`egress_diff` values appear nowhere inside any `choices[].delta`** — asserted against
  the raw SSE bytes, not a parsed object.
- `session_turns.note_ids` is populated after a streamed turn — regression (b), asserted
  against a real `init_schema()` database per the real-schema rule.
- `_record` still writes clean conversation text — no provenance JSON, no footer.
- Mistake log per step via `kage remember --project kage-corrections`.

**Explicitly NOT in this cycle's DoD** (they belong to Cycle 52, and claiming them here
would be the same overreach v2 made): thinking tokens visibly streaming, the `◉ local` chip
on a streamed turn, the identity-switch abort. None of them are observable until a client
sends `stream: true`.

## Carried notes from cold review #3

**Applies to this cycle:**

- **`ollama_think` defaults to `False`** (`cli.py:445`). It is `True` on this machine, so the
  feature works here; on a fresh install the whole thing is invisible with nothing anywhere
  explaining why. One line in `kage status` or `doctor` closes it. "Adoptable" is one of
  the 10. Small enough to fold in here rather than defer.

**Moved to Cycle 52 with the UI half** (recorded here so they are not lost in the split):
the `.think` CSS being a step-list rather than a token stream; unbounded reasoning length
and scroll thrash; and the unverified browser-side progressive delivery, which Cycle 52
must confirm in a real browser *before* any code is written — it is the single assumption
that whole cycle rests on.

## Non-goals

- No markdown renderer.
- No change to the masked/unmasked branching, the buffering rule, or the gate.
- No change to `kage ask`, `kage chat`, or the MCP paths — this is the `serve` surface only.
- **No `cockpit.html` changes at all.** If this cycle needs one, the scope cut was wrong and
  that is the finding.

## Open questions

**1. Does `kage chat` (the CLI REPL) get the same treatment later?** Out of scope — this is
the `serve` surface only — but it is the other place a user watches kage think, and the
answer determines whether the provenance frame should be shaped for reuse now or left
`serve`-specific. Cheap to leave open; expensive to guess wrong in the other direction by
generalising a frame nothing else will ever consume.

---

## Resolved

- **Does the thinking panel persist?** *(Chirag, 2026-08-03)* **Yes — and collapsed by
  default from the first token**, expandable at any time including mid-stream, on the model
  of the Claude extension in Antigravity. Recorded in Cycle 52, which owns the
  implementation. Collapsed-by-default also retires the scroll-thrash concern for free.
- **Is manual-only JS verification acceptable?** *(Chirag, 2026-08-03)* Sidestepped by the
  scope cut — the untestable half is now its own cycle, and the question is Cycle 52's to
  answer rather than a caveat attached to otherwise well-covered work.
