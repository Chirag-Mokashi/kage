# Cycle 52 — The cockpit thinking panel: consume the stream, render it collapsed

*Status: **PITCH v2** (cloud-authored). Not started. Split out of `cycle-50-thinking-stream.md` on 2026-08-03 when Chirag scoped Cycle 50 down to its backend slice. Every finding below was produced by Cycle 50's review passes and carried here intact rather than re-derived.*

*v2 (2026-08-03) applies Cycle 50's **fifth** cold review, which found a real drift spanning both documents: v1 of this file promised to "read provider + latency from the frame," while the frame Cycle 50 specified contained neither. Since Cycle 50 also suppresses the `[provider · Nms]` footer for opted-in clients, and `cockpit.html:2364`'s provider fallback is the empty string, shipping both as written would have rendered a **silently empty provider label** — the exact class of quiet degradation this document warns about elsewhere. Resolved by Cycle 50 adding `provider` to the frame while latency stays client-measured. The opt-in mechanism also changed from an `X-Kage-Client` header to a request-body field.*

***Still needs its own cold review before code**, because the split changed what "done" means, and because no reviewer has yet read this document as a standalone cycle rather than as an appendix to Cycle 50.*
*Date: 2026-08-03*
*Origin: bug #12 on the Cycle 47 live-test list. Deferred by Cycle 48, scoped by Cycle 49 v1–v2, cut from Cycle 49 v3 on size, cut from Cycle 50 on scope.*
*Depends on: **Cycle 50 must have shipped.** This cycle is the consumer of the frame Cycle 50 produces.*
*Discipline: 7-step dev-workflow gate. Local writes all code and tests; cloud reviews every step.*

---

## What this fixes

Cycle 50 makes the SSE path carry a full, honest provenance frame and gates it behind
`stream_options.include_provenance`. Nothing consumes it yet. **The cockpit still sends no `stream`
field** (`cockpit.html:2356`), so it still takes the buffered path and still shows a static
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

## The change — `cockpit.html` `send()` (`:2338-2376`)

- Send `stream: true` in the request body (`:2356`).
- **Opt in to provenance** by adding `stream_options: {"include_provenance": true}` to the
  request body. Cycle 50 gates both the provenance frame *and* the suppression of the
  `[provider · Nms]` footer delta on this flag. Without it the cockpit gets today's stream
  shape and no provenance. (Cycle 50 v4 used an `X-Kage-Client: cockpit` header; v5 replaced
  it with this body field so that clients ask for a *capability* rather than declaring an
  *identity* — otherwise a Playwright harness or `kage chat` would have to impersonate the
  cockpit to get an honest receipt.)
- **Read the body with `fetch` + `ReadableStream`, not `EventSource`.** `EventSource` cannot
  set an `Authorization` header and `serve.py:183` hard-requires `Bearer` — an immediate
  401. CSP is fine: `connect-src 'self'` permits the same-origin fetch.
- Route `reasoning_content` into the collapsed panel; accumulate `content` into the answer.
- **Because Cycle 50 suppresses the footer once opted in, drop the footer regex** at
  `:2362-2365`. The regex does **three** jobs, not two — strip, label, latency — and each
  needs a different replacement:
  - **strip** — unnecessary once the footer stops arriving;
  - **label** (`providerLabel`) — read `kage_provenance.provider` from the frame. Cycle 50 v5
    added this key *specifically* for this: `cockpit.html:2364`'s fallback is `''`, so
    suppressing the footer without it renders an **empty provider span** and passes an empty
    label to `__reportEngineTurn`. This was a real drift between the two documents, caught by
    Cycle 50's fifth cold review.
  - **latency** — keep the existing client-side fallback (`:2365`, `m ? m[2] : ms`, where `ms`
    comes from `performance.now()`). Cycle 50 deliberately does **not** put latency on the
    frame, because the client can always measure it.

  Dropping the regex while the footer still arrives would push telemetry into `history` and
  back out to the provider on the next turn. **Verify the suppression actually works before
  deleting anything.**
- **Keep `window.__reportEngineTurn(prov && prov.destination, providerLabel)`** (`:2367`,
  defined `:1122`). It drives the engine indicator, is not on the answer render path, and a
  rewrite will drop it with nothing failing visibly.
- Thinking tokens land as `textContent`, never `innerHTML` — same rule as the answer today
  (`:2322`). **No markdown renderer in this cycle**; that stays Cycle 51, behind Cycle 48's
  CSP, because the cockpit can reach `POST /v1/agent`.

### `replaceThinking` must change (S6)

`cockpit.html:2326` does `node.innerHTML = '<div class="who">kage</div>'` — it wipes the
whole node, including a streamed `.think` panel, before appending the answer. The locked
decision (persist) is therefore **not** compatible with "consume the provenance frame for
the existing `replaceThinking(…)` call." `replaceThinking` must preserve an existing
`.think` child and re-attach it above the answer.

### The identity-wall crossing this rewrite must not re-ship (B4)

`__resetChatContext` (`:2273`, wired at `:1309` on identity switch) does
`thread.innerHTML = ''; chatId = …; history = []`. That **rebinds** the IIFE-scoped
`history`, and an in-flight `send()` closure resolves `history` at push time (`:2369`) — so
it pushes identity A's question and answer into identity B's array, which is resent as
`messages` on B's next turn, under B's identity, and on a cloud destination through the gate
to the provider.

Pre-existing (`await fetch` has the same window today), but this cycle rewrites exactly this
function, and streaming makes it strictly worse: the detached `thinking` node keeps receiving
tokens for the rest of the generation, and there is no `AbortController` anywhere in
`send()`, so the Ollama generation keeps running too.

**Required, not optional:** register an `AbortController` that `__resetChatContext` aborts,
and guard with `if (!thread.contains(thinking)) return;` before any render or `history.push`.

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
- **Autoscroll only when already pinned to the bottom.** `scrollDown()` (`:2278`) is
  `thread.scrollTop = thread.scrollHeight`, a forced layout. Calling it per delta while the
  user is reading scrollback yanks the view away from them.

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

## Before writing any code (W6)

**Confirm progressive delivery in an actual browser.** Cycle 50's `curl -N` probe proves the
*server* streams. `BaseHTTPRequestHandler` is HTTP/1.0 with `Connection: close` and no
`Content-Length`; `fetch` + `ReadableStream` *should* deliver progressively, but nothing has
confirmed it in a browser. It is the single assumption this entire cycle rests on and it
costs one manual check. If it buffers, the cycle is dead on arrival and better known now.

---

## Definition of done

- Thinking tokens stream live for a local turn, in a panel that is **collapsed by default**
  and expandable mid-stream.
- The panel **persists** in the finished turn as `▸ THOUGHT FOR Ns`, still expandable.
- A cloud turn shows no panel and no fake activity — a plain "waiting on `<provider>`…".
- **A local turn shows `◉ local`, not `☁ cloud`** — the receipt is rebuilt from Cycle 50's
  frame, not from an absent object. (`prov = prov || {}` at `:2291` means absent provenance
  renders the *cloud* chip — an active lie, not a blank.)
- **A failed local turn also shows `◉ local`**, from Cycle 50's serve-synthesized fallback —
  which carries `destination` and **nothing else**. The render must therefore show **no**
  "Stayed fully local" reassurance on that turn: an absent `egressing_arms` means *unknown*,
  not *empty*. Today's code is already correct here (`cockpit.html:2315` guards on
  `Array.isArray(prov.egressing_arms) && prov.egressing_arms.length === 0`, so absent → not
  an array → no claim), **but this cycle rewrites `receiptHtml`'s caller and nothing else
  pins it.** Assert it.
- **A local turn that ran `browser`/`websearch` does not claim "nothing left your machine."**
- Switching identity mid-generation aborts the request, renders nothing into the new
  identity's thread, and pushes nothing into its `history`.
- No telemetry footer appears in the rendered answer or in `history`.
- Full suite still green (this cycle touches no Python).
- Mistake log per step via `kage remember --project kage-corrections`.

## Non-goals

- No markdown renderer (Cycle 51).
- No streaming for `/v1/agent` — Cycle 46's agent path is a separate buffered POST with its
  own receipt.
- No Python changes. If this cycle needs one, Cycle 50 got something wrong and that is the
  finding, not a scope extension.

## Open question

**Is manual-only verification acceptable here?** There is no JS harness in this repo and
building one is its own cycle, not a slice of this one. The argument for accepting manual
verification: this cycle's failure mode is loud and immediate — no text appears — unlike the
markdown renderer's, which is silent and exploitable. The argument against: B4 (the identity
crossing) is a *quiet* failure mode in exactly the way that argument assumes away, and it is
the one thing here that touches the identity wall. **A single Playwright script covering
"switch identity mid-generation" would retire the only quiet risk in the cycle** and is
worth costing before deciding.
