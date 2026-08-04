# Cycle 50 — The thinking stream, backend: the receipt must survive SSE

*Status: **SHIPPED — committed `24c8df4`, pushed, released as v0.51.0 (bundled with Cycle 51.1) on 2026-08-04.** Executed 2026-08-03 via the 7-step gate: local (Qwen3) wrote all code and tests across 5 dispatches, 4 byte-perfect on the first attempt. 3 required meta-checks (omit the provenance case; delete the opt-in gate; invert it) all confirmed red on the predicted exact failure mode, then restored byte-identical. 1373/1373 suite green, zero `~/.kage` pollution. A consolidated subagent cold review of the full applied diff found **zero blockers** — the cleanest consolidated pass this project has run — and two spec gaps worth fixing before commit: a leak-detection test that only checked top-level dict keys (missed a route where the same PII value could reach a nested location), and a `stream_options` parse that crashed on a non-dict value, regressing the *buffered* path this cycle claims not to touch. Both fixed and reverified. Five smaller gaps were named and deliberately left open, following the reviewer's own priority read, not silently dropped. **Scoped to Slice A (backend) only**, per Chirag 2026-08-03.*

*The cockpit half — `stream: true`, the collapsed thinking panel, the receipt rebuild — is fully specified in **[`docs/cycle-52-cockpit-thinking-ui.md`](cycle-52-cockpit-thinking-ui.md)** and is a separate cycle. **Bug #12 is not closed by this cycle; this cycle makes closing it safe.** Everything below about `cockpit.html` is retained only as the reason the backend must be shaped this way.*

*Review history — five passes. v1 inherited two cold reviews from `cycle-49`, where this work was scoped and then cut. **v2 (2026-08-03) was an independent from-scratch re-draft** — rewritten blind against the live code, then diffed against v1 — which confirmed v1's three findings, corrected one framing error in the re-draft itself, and added five things v1 lacked (live probe evidence, the orphaned `.think` CSS, the cloud-turn panel hazard, the A/B split, the think-flag provenance). **v3 applied an adversarial subagent cold review** that found **5 blockers and 6 spec gaps neither authoring pass could see** — every one independently re-verified before acceptance. The two that mattered most: v2's "drop the footer regex" recommendation would have pushed telemetry into conversation history and back out to the provider, and v2's claim that Slice A "adds a frame nothing yet consumes" was **false** — Open WebUI is the streaming consumer, and Slice A as written would have started shipping real unmasked PII to it. **v4 was the scope cut**, and fixed those two blockers by inventing an `X-Kage-Client: cockpit` header that no reviewer had seen. **v5 applies a fifth pass — a full top-to-bottom cold review of v4** — which found 3 more blockers and 6 spec gaps, all independently re-verified before acceptance: the test plan contradicted its own gate (every named test would have failed as written); the frame omitted `provider`, which would have shipped Cycle 52 with a silently-empty provider label; and the header's stated rationale was a **false security claim**, the same overstatement pattern review #3 had caught v2 on, now committed by the author while fixing v2. **v5 also replaces the header with a request-body opt-in** (`stream_options.include_provenance`) on the reviewer's argument that gating on client *identity* rather than capability *requested* would force every future kage client to impersonate the cockpit. All line citations re-verified at HEAD; one off-by-one found and fixed.*

*Date: 2026-08-02 (v1) · 2026-08-03 (v2–v5)*
*Origin: bug #12 on the Cycle 47 live-test list. Deferred by Cycle 48 (wrong reason), scoped by Cycle 49 v1–v2, cut from Cycle 49 v3 on size, split from its own UI half in v4.*
*Successor: Cycle 52 (the cockpit panel). Depends on nothing; Cycle 52 depends on this.*
*Discipline: 7-step dev-workflow gate. Local writes all code and tests; cloud reviews every step.*

> **Why the backend is worth its own cycle.** It is the half with a real test harness, and
> it is the half that carries every honesty guarantee: the receipt Cycle 49 shipped
> yesterday does not currently survive the streaming path at all. Shipping it alone changes
> nothing a user sees — by design, and enforced by the opt-in in §3b — which is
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
| `provider` | `f"local:{cfg['ollama_model']}"` | `result["provider"]` |

**`provider` is a v5 addition, and it is load-bearing — not a nicety.** §3b suppresses the
`[provider · Nms]` footer for opting-in clients, and the cockpit's *only* source for the
provider name is that footer's regex (`cockpit.html:2364`), which has **no fallback**:
`m ? m[1].replace(/^local:/, '') : ''`. Suppress the footer without adding `provider` to the
frame and the receipt's provider span renders **empty**, and `__reportEngineTurn` gets an
empty label — precisely the silent degradation Cycle 52 warns about. Cold review #4 caught
this as a drift spanning both documents: v4's §3b and Cycle 52 both promised "read provider
and latency from the frame" while the frame v4 specified contained neither.

**Latency is deliberately NOT added.** `cockpit.html:2365` already has a client-side
fallback (`m ? m[2] : ms`, where `ms` is measured with `performance.now()`), so the client
can always compute it. Provider it cannot. One key, not two — the smallest addition that
closes the gap.

**Consequence for the shape-parity rule:** the streaming frame is now a documented
**superset** of the buffered one — seven keys to six. That is a deliberate, stated exception
rather than drift: the streaming path suppresses a footer the buffered path still emits, so
it owes the client the datum that footer carried. Anything beyond `provider` needs its own
justification in a future cycle.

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
  reach `_record`, and shipping note ids to the client serves no purpose. (This is a
  separate question from `provider`, which *is* serialized: `provider` replaces a datum the
  opt-in removes from the wire, `sources` replaces nothing. See the field table above.)
- **Emit provenance unconditionally**, including on the exception path — see (c).
  **HARD RULE: the serve-synthesized fallback carries `destination` and nothing else.**
  The natural thing to write is a "complete" default —
  `{"destination": …, "arm_names": [], "egressing_arms": [], "masked_count": 0, "egress_diff": []}`
  — and that renders `cockpit.html:2315`'s absolute claim **"🛡 Stayed fully local — nothing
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

### 3b. The provenance opt-in — `stream_options.include_provenance` (v5)

Cold review #3 found two problems that share one fix; cold review #4 rejected the fix's
first form. Both are recorded, because the second attempt is only defensible against the
first.

**Problem 1 — v2 said "drop the footer regex." That was wrong and would have leaked
telemetry into conversation history.** `serve.py:376-378` computes `latency_ms` and `prov`
and emits `\n\n[provider · Nms]` as a **content delta**. The regex at `cockpit.html:2362-2365`
does **three** jobs, and v2 noticed only one (v4 said two — still an undercount, caught by
review #4):

```js
var m = raw.match(/\n\n\[(.+) · (\d+)ms\]$/);
var answerText   = m ? raw.slice(0, m.index) : raw;                 // 1. STRIP  — not replaceable by the frame
var providerLabel = m ? m[1].replace(/^local:/, '') : '';           // 2. LABEL  — no fallback. Degrades to ''.
var latency       = m ? m[2] : ms;                                  // 3. LATENCY — HAS a fallback (client-side ms)
```

`answerText` feeds `history.push` (`:2369`), resent as `messages` next turn (`:2356`) →
`_prepare` → the prompt → and on a cloud turn, through the gate to the provider. Drop the
regex while the footer still arrives and every turn's telemetry becomes permanent
conversation context.

**Problem 2 — v2's claim that this slice "adds a frame nothing yet consumes" is false.**
Open WebUI is the streaming consumer — `serve.py:206` exists for it. The buffered
`kage_provenance` (`serve.py:224`) has never reached OWUI, because OWUI does not use the
buffered path. And `egress_diff[].value` is the **real, unmasked** value —
`tests/test_serve.py:700` asserts exactly that. Merging provenance onto the stop chunk
unconditionally would start shipping real PII into a third-party front-end.

#### The mechanism: a request-body opt-in

```jsonc
POST /v1/chat/completions
{ "model": "kage", "stream": true,
  "stream_options": { "include_provenance": true },   // ← the opt-in
  "messages": [ … ] }
```

When `stream_options.include_provenance` is truthy, `_stream_response`:

- **merges `kage_provenance` into the stop chunk** (top level, sibling of `choices` — never
  inside `choices[].delta`, see §2);
- **skips the `[provider · Nms]` footer delta.** The caller opted into structured
  provenance, so the human-readable footer is redundant for it. This removes the strip
  requirement, the history-poisoning risk, and the "user briefly sees telemetry in the
  answer body" flash.

Absent or falsy, the response is unchanged from today. OWUI never sends it, so OWUI's wire
shape is untouched — which is what makes this cycle's no-op claim true **by construction**
rather than by assumption, the exact thing v2 got wrong.

#### Why a body field and not a header (v4 used `X-Kage-Client: cockpit`)

v4 gated on a custom request header. Cold review #4 rejected it and was right on every
count:

| | header (`X-Kage-Client: cockpit`) | body field (chosen) |
|---|---|---|
| Gates on | **client identity** — "I am the cockpit" | **capability requested** — "send me provenance" |
| Future kage clients | must **impersonate the cockpit** to get an honest receipt | ask for it directly |
| Convention | custom, undocumented, non-standard | mirrors OpenAI's own `stream_options.include_usage` — upstream's opt-in for exactly "add extra data to the stream" |
| Parsing traps | trailing whitespace survives header parsing — **verified**: `'cockpit ' != 'cockpit'` | JSON boolean, none |
| Cost | reads `self.headers` | body already parsed at `serve.py:190-194`, already read for `stream` at `:206` |

The identity-vs-capability distinction is the load-bearing one. This document's Open
Question 1 (does `kage chat` get this later?) and Cycle 52's open question (a Playwright
script) both describe future **kage-authored** consumers that, under exact-equality against
`"cockpit"`, would have had to claim to be the cockpit. That is a design that punishes its
own successors.

**On `X-Kage-Identity` as precedent:** it is not one. That header carries a property *of the
client* (which identity is speaking). Provenance-inclusion is a property *of the request*.
Same endpoint, different kind of thing.

#### What this is not

**It is not a security boundary, and v4 said otherwise.** v4 claimed exact-string-equality
meant "a future client cannot opt itself into PII delivery." That protection does not
exist — the only boundary here is the bearer token (`serve.py:36`, `secrets.compare_digest`),
and anything holding it can send any body it likes, including this flag. The buffered path
already hands `kage_provenance` to every authenticated caller unconditionally.

**What the opt-in actually buys** is a safe *default*: a client that has not asked for
`egress_diff` does not receive it. That is worth having on its own terms. Overstating it as
a security control is the same category of error review #3 caught v2 on, now committed by
the author while fixing v2 — recorded here rather than quietly corrected.

#### Two shapes that were considered and rejected

- **Drop `egress_diff[].value` from the streaming frame and send placeholders only.** Then
  no raw PII crosses this new path at all and no opt-in is needed. **Rejected:** the
  cockpit's egress panel renders real→placeholder rows (`cockpit.html:2310`); without
  `value` the "what the cloud actually saw" feature is gutted, and that panel is one of the
  clearest expressions of honest egress accounting in the product. Named here because a
  cycle about egress honesty should reject this on the record, not by omission.
- **Gate on presence of any opt-in rather than a specific value.** Effectively what the body
  field does, and why it needs no exact-match rule at all.

#### The buffered path is unchanged

`stream_options` is a streaming concept; on `stream: false` the flag is **ignored**.
`serve.py:213-226` is untouched by this cycle, including its unconditional
`kage_provenance`. This leaves a real asymmetry — buffered provenance is ungated, streaming
provenance is opt-in — which is an **accepted, known state**, not an oversight: the buffered
shape is load-bearing for existing callers and tests (`tests/test_serve.py:649-660, 700`),
and narrowing it is a separate decision with its own blast radius. Do not "harmonise" them
in this cycle.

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

### B1 (cold review #4) — the test plan contradicts the gate. Every named test fails as written.

§3b was written **after** §4 and the two were never reconciled. Both tests the plan leans on
send no opt-in:

```
tests/test_stream.py:112   headers={"Authorization": "Bearer tok", "Content-Type": "application/json"}
tests/test_stream.py:146   headers={"Authorization": "Bearer tok", "Content-Type": "application/json"}
```

and neither body sets `stream_options`. Under the opt-in they receive **no provenance**, so
every "the stop chunk carries `kage_provenance`" assertion below fails. Not one of the six
test artifacts named in this section covers the opt-in-present case that DoD item 3 makes a
hard requirement.

**The fix, which costs nothing and buys the negative case for free:** the two existing tests
**keep their current bodies** and become the **negative** assertion — they now enforce DoD
item 2 (a caller that did not opt in gets today's stream, footer included, no
`kage_provenance`). The positive assertions move into new opt-in-bearing tests:

| New test | Sends | Asserts |
|---|---|---|
| `test_serve_stream_provenance_only_when_opted_in` | `stream_options: {"include_provenance": true}` | stop chunk has `kage_provenance` with `destination`, `egressing_arms`, `provider`, and the fixture's non-empty `egress_diff`; **no** `sources` key; **no** `[provider · Nms]` footer delta |
| `test_serve_stream_no_provenance_without_opt_in` *(may reuse `test_serve_stream_true_returns_sse`)* | nothing | no `kage_provenance` on any chunk; footer delta **still present** |
| `test_serve_stream_error_emits_provenance_when_opted_in` | `stream_options` + `boom_stream` | stop chunk still carries `kage_provenance` with `destination == "ollama"` and **nothing else** (the S1 fallback rule) |

**Required positive assertions** (now in the opt-in test, not `test_serve_stream_true_returns_sse`):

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
                                        + provenance opt-in + tests
   CYCLE 52     cockpit.html            stream: true, collapsed thinking panel,
                                        receipt rebuild, AbortController
```

**This cycle is observably a no-op.** With the opt-in (§3b), no existing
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
  must go **red**, not green. Verify by meta-check **three** ways, because there are three
  independent things to break and they fail in different directions: (1) omit the
  `"provenance"` case in `_stream_response`; (2) **delete the opt-in condition** so provenance
  goes to *everyone* — the dangerous direction, since that ships real `egress_diff` values to
  Open WebUI; (3) **invert the opt-in condition** so provenance goes to *no one* — the quiet
  direction, which would hand Cycle 52 a dead frame. Confirm red on each, then restore. v4's
  meta-check covered only (1), which was the pre-existing case; the gate it introduced had
  none.
- **A request that does not opt in gets a stream identical to today, modulo the latency
  integer** — no `kage_provenance`, footer delta still present. (Byte-identity is literally
  unassertable: the footer embeds wall-clock `latency_ms` (`serve.py:376-378`), which differs
  between any two runs. Normalise with a `\d+ms` substitution before comparing against a
  captured baseline, or the assertion is flaky by construction.) This is what keeps Open
  WebUI safe and makes the no-op claim true rather than assumed.
- **A request that opts in gets `kage_provenance` on the stop chunk**, carrying
  `destination`, `arm_names`, `egressing_arms`, `warm_facts_count`, `masked_count`,
  `egress_diff`, and `provider` — and **not** `sources`. It also gets **no**
  `[provider · Nms]` footer delta.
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
