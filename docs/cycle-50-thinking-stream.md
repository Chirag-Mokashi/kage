# Cycle 50 — The thinking stream: SSE chat, live reasoning, and the receipt that must survive it

*Status: **PITCH v1** (cloud-authored). Not started. Inherits two cold reviews from `cycle-49`, where this work was scoped and then cut — every correction below came from those reviews, not from a fresh pass. **Still needs its own cold review before code.** All `engine.py` line references below were re-verified 2026-08-03 against Cycle 49's shipped diff — Slice 3 added 2 lines to `engine.py` (the `_arms` import and the `egressing_arms` list comprehension) after this doc was first drafted, so every citation shifted by +2 to +3. `serve.py` and `cockpit.html` references were unaffected and are unchanged.*
*Date: 2026-08-02*
*Origin: bug #12 on the Cycle 47 live-test list. Deferred by Cycle 48 (wrong reason), scoped by Cycle 49 v1–v2, cut from Cycle 49 v3 on size.*
*Discipline: 7-step dev-workflow gate. Local writes all code and tests; cloud reviews every step.*

> **Why this is its own cycle.** Cycle 49 v2 carried this as one slice. Two cold reviews
> later it had grown to `engine.py` + `serve.py` + a full `cockpit.html` SSE rewrite +
> three test-fixture changes + a network-arm signal threaded through four call sites —
> larger than all of Cycle 48 combined, and the only work in that cycle with no automated
> harness. Cycle 48's post-mortem names over-scoping as the recurring failure mode. Cut on
> size, not on doubt: **the diagnosis is airtight and the design below is fully specified.**
>
> **This is the highest-value item on the original 16-item list**, and it has now been
> deferred twice. It should be the next cycle after 49, ahead of the Cycle 51 diagnosis
> bucket.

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

The two zeros are not approximations. Both reviews independently confirmed there is no path
where `prep["masked"]` is False and masking occurred: `gate.two_pass_gate` is called at
exactly three sites (`engine.py:87, 90, 93`), all inside `if prep["masked"]`;
`_disclosure_gate` is likewise gated (`engine.py:28-30`); arm data goes through
`guard.neutralize` and warm facts through `warm_producers.render_s`, neither of which
populates `_req_map`. `prep`'s key set is confirmed at `engine.py:77`; `egress_diff` is a
literal `[]` when `masked` is False (`engine.py:103`).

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
- **Emit provenance unconditionally**, including on the exception path — see (c).

### 3. `cockpit.html` `send()`

- Send `stream: true`.
- **Read the body with `fetch` + `ReadableStream`, not `EventSource`.** `EventSource`
  cannot set an `Authorization` header and `serve.py:183` hard-requires `Bearer` — an
  immediate 401. (CSP is fine: `connect-src 'self'` permits the same-origin fetch.)
- Route `reasoning_content` to a live thinking area; accumulate `content`; consume the
  provenance frame for the existing `replaceThinking(…)` call.
- Thinking tokens land as `textContent`, same as the answer today (`cockpit.html:2322`).
  **No markdown renderer in this cycle** — that stays Cycle 51, behind Cycle 48's CSP.

**Three JS hazards to pin, because a small model will get them wrong:**

- **Frame splitting.** An SSE `data:` line can split across two `reader.read()` chunks.
  Buffer, split on `\n\n`, keep the trailing partial. This breaks *intermittently* — under
  load, not in a quick manual test.
- **`[DONE]`.** The stream ends with `data: [DONE]`, which is not JSON. Guard before
  `JSON.parse`.
- **Thinking-area lifecycle.** Reasoning arrives before content; the container must be
  collapsed or removed when the first content delta lands, or it stays on screen forever.

**Consider dropping the footer regex.** `serve.py:377-378` computes `prov` and `latency_ms`
and emits `\n\n[provider · Nms]` as a content delta. Since the cockpit renders content
progressively, the user will briefly *see* that telemetry footer in the answer body before
`replaceThinking` strips it. Putting both values in the provenance frame lets the cockpit
skip the regex at `cockpit.html:2362` entirely. **Keep emitting the footer delta** for
Open WebUI compat — just stop depending on it.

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

---

## Definition of done

- Suite green; the three test files above updated with both compensating assertions.
- Thinking tokens visibly stream for a local turn.
- **A local turn shows `◉ local`, not `☁ cloud`** — regression (a).
- **A failed local turn also shows `◉ local`** — regression (c).
- **A cloud turn still shows the full receipt**, including the `egress_diff` "what the cloud
  actually saw" rows.
- **`egress_diff` values appear nowhere inside any `choices[].delta`** — verified against raw
  SSE bytes.
- `session_turns.note_ids` is still populated after a streamed cockpit turn — regression (b).
- `_record` still writes clean conversation text — no provenance JSON.
- Cycle 49 Slice 3 has landed: the streamed receipt must carry `egressing_arms` too, and a
  streamed local turn with `browser`/`websearch` must not claim "nothing left your machine."
- Mistake log per step via `kage remember --project kage-corrections`.

## Non-goals

- No markdown renderer.
- No change to the masked/unmasked branching, the buffering rule, or the gate.
- No change to `kage ask`, `kage chat`, or the MCP paths — this is the `serve` surface only.

## Open question

**Is manual-only JS verification acceptable for the cockpit half?** The Python half
(provenance frame, `sources` threading, test updates) is fully unit-testable and must be.
The JS half has no automated harness and would be verified by hand plus a live Playwright
pass, as in Cycle 48. That is weaker than the rest and should be treated as such in review.
It is arguably acceptable here because the failure mode is immediately visible — no text
appears — unlike the markdown renderer's, which is silent and exploitable. **If the answer
is no, the honest options are to cut the JS half or build a JS harness first, and that
harness is its own cycle, not a slice of this one.**
