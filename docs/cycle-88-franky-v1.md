# Cycle 88 — Franky v1, the widget-building agent

*Status: PARTIAL — S0–S8b SHIPPED 2026-11-15 in v0.75.0, a partial-status release. **S9 has
partly run** (status corrected 2026-11-23; this line read "S9 has not run" until then, while
§351 and §754 of this same doc already cited S9 findings): the fresh-context review of
Franky's code — the agent-code exception's required independent check — **has run**, and
reproduced the WebRTC egress HIGH that became `57c09ba` / `29d87a3` / `e21e68a`; the
end-to-end **ladder has started**, its first job stopping `stuck` at variant 6 of 14, which
exposed the resume gap closed by `42513e1`. Still open: the ladder's full run and the nine
forced failures as a recorded set (at least 8 and 9 are referenced in work already landed,
but the count actually completed is not established here). 3 of 40 Definition-of-done boxes
are ticked; the other 37 are left unticked on purpose, because the walk through them is S9's
job, not this release's. Full suite at release: 2083 passed, 5
xfailed, with the 3 doc-count failures closed by this release; `ruff check src/kage` clean;
1948 tests by AST across 59 files. The first U6 spec job gave up 0/2 for a cloud design defect
recorded under S8b. The pitch history follows.*

*Pitch: draft 10 (2026-11-09). Seven cold reviews (fresh-context subagents):
- **Review 1, on draft 2:** 3 BLOCKER · 4 HIGH · 8 MEDIUM · 7 LOW. Addressed in §2.2.
- **Review 2, on draft 4:** 1 BLOCKER · 2 HIGH · 5 MEDIUM · 9 LOW. Addressed in §2.3. Re-run
  by execution before being accepted.
- **Review 3, on draft 5:** 4 HIGH · 5 MEDIUM · 2 LOW. Addressed in §2.4. Its decisive claim
  was re-run by execution, together with a probe of the alternative.
- **Review 4, on draft 6:** 4 HIGH · 2 MEDIUM · 4 LOW, all measured in Chromium against the
  real `serve._Handler`. The sandbox held; the defects were around it. Addressed in §2.5.
- **Review 5, on draft 7:** 1 BLOCKER · 4 HIGH · 4 MEDIUM · 3 LOW, the blocker reproduced
  with a working fix. Addressed in §2.6, together with the measured editor-panel rule (§9d).
- **Review 6, on draft 8:** 4 HIGH · 5 MEDIUM · 1 LOW, the four HIGH ones measured in
  Chromium. The server rule held. Addressed in §2.7.
- **Review 7, on draft 9:** 3 HIGH · 8 MEDIUM · 6 LOW, measured in Chromium. The clock and
  dispatched clicks held; the defects were in step deadlines, size measurement and hook
  placement. Addressed in §2.8.

**Isolation decision (§9c, Chirag 2026-11-08): C, a sandboxed iframe per generated widget.**
It replaces draft 5's fix A, the token allowlist, which three reviews in a row got around. The
harness still owns the fetch and the token. The model writes a self-contained page that runs
in an iframe with `sandbox="allow-scripts"` only. Measured: from inside it, the token and the
cockpit page are unreachable, and any request reaches kage without the token.

Draft 4's correction still holds (§9a): **no machine judges how a widget looks.** Machine
checks are only (a) the **feasibility check**, and (b) the **safety check** plus the **sealed
test**. Under C the model may write any HTML, CSS, SVG, canvas or JavaScript.

Nothing is built. Design source: council doc §13g, mockups `docs/mockups/franky-status-*.html`.
Linked conversation: `3ccb0b5a-d93a-459b-951e-0f5d2397faa1`.*

---

## 1. What this cycle builds

Franky is kage's first agent that **makes things**. You ask for a widget.
1. Cloud reads the endpoint's shape and drafts a contract (the plan). You review it.
2. `kage franky new` creates the job, and the **feasibility check** runs straight away. It
   confirms the contract's backend claims against the live system and estimates the time. You
   get POSSIBLE or NOT POSSIBLE, with reasons, and you say go.
3. The sealed test is sealed: proven to pass known-good widgets and fail broken ones.
4. Franky has local Qwen3 write a **big first batch** of variants, eccentric ones included.
   Each variant is a small self-contained page that receives the data and draws it.
5. Each variant runs **inside a sandboxed iframe**, goes through the safety check and the
   sealed test, and is retried with the defect named.
6. Every passing variant goes into a labelled gallery, and the job parks.
7. You **shortlist**. Later rounds refine the shortlist, and the final round still offers
   options. Then you **pick**, review the diff, and commit.

Franky never edits the live file and never commits. While one job waits on you, the next one
runs.

```
   Chirag: "a widget that shows X from /kage/Y"
        │
   1. CONTRACT ...... cloud drafts contract.json from shape() (keys and types only)
        │                                                                   (Chirag reviews)
   2. NEW + FEASIBILITY  endpoint, fields, types real? data there now?
        │             → POSSIBLE / NOT POSSIBLE + reasons + time estimate   (Chirag says go)
   3. SEAL .......... sealed test proven against 4 known-goods + mutants (once per job)
        │
   4. GENERATE ...... Qwen3 via Ollama, NO retrieval: one self-contained page per variant
        │             brief. The harness wraps it: fetch + token outside, iframe inside
   5. SAFETY CHECK .. reach + integrity only, never looks                ── fail ─┐
        │                                                                         │ hand-back
   6. SEALED TEST ... data shown, states, hostile text inert, sandbox    ── fail ─┤ ≤5 tries
        │             intact, no request from the frame                           │
   7. KEEP .......... every passing variant, hashed → labelled gallery   ◄────────┘
        │
   8. PARK .......... "your pick". The queue moves on
        │
        ├── shortlist + refine ── each shortlisted variant spawns edits on the next axis ──► 4
        │
   9. PICK .......... re-verify the exact bytes → diff + registry row + test brief;
                      Chirag reviews and commits ("handed over" → "live")
```

```
   How one generated widget sits in Orbit (C)

   ┌──────────── Orbit page (holds KAGE_TOKEN) ─────────────────────────────────┐
   │  harness wrapper (template, reviewed once)                                 │
   │    fetch('/kage/<exact path>', Bearer token) ──► data                      │
   │        │ postMessage {type:"data", state, data}                            │
   │        ▼                                                                   │
   │  ┌──── <iframe sandbox="allow-scripts"> origin = null ────────────────┐    │
   │  │  child runtime (harness) + Franky's page (model)                   │    │
   │  │  parent.KAGE_TOKEN → SecurityError    parent.document → Security…  │    │
   │  │  any request → reaches kage with no token → 401, reply unreadable  │    │
   │  └────────────────────────────────────────────────────────────────────┘    │
   │        ▲ postMessage {type:"size", w, h} · {type:"count", text}            │
   │        │ accepted only from that frame; numbers clamped, text capped       │
   └────────────────────────────────────────────────────────────────────────────┘
```

**Ownership (§13g, decided 2026-11-07):** Franky acts on his own inside the loop. kage owns his
ledger, memory, rulebook, correction entries, session link and permissions, and can pause,
stop or cancel him. Chirag decides at the human points: the contract, go after feasibility,
the shortlist, refine or pick, and any permission.

**What machines check and what they don't (§9a):**

| Question | Who answers | How |
|---|---|---|
| Can the backend give what the plan claims? How long will it take? | machine | feasibility check (S2) |
| Is the widget sealed in its box, and is Orbit still working? | machine, with the browser enforcing the box | safety check (S1) + sealed test (S2) |
| Does it show the data, handle every state, and keep hostile text inert? | machine | sealed test (S2) |
| How it looks: size, colour, form, density, motion, wording, eccentricity | **Chirag only** | gallery → shortlist → pick |

## 2. Evidence this design rests on

| Fact | Source | Consequence here |
|---|---|---|
| Under minimal briefs Qwen3 14B worked against an auth-checking server **0/5** times | Cycle 87 §2.3 | the model never writes auth or fetch. The harness does |
| Under full specs: logic right, **delivery** wrong (placement, indent, dropped branches) | Cycle 87 §2.3 | the model writes only its page; the harness writes the wrapper, `CAT`, `FN`, `DEFAULTS` and markers |
| A hand-back with the defect named converged in one round; re-deriving degenerated | Cycle 87 §2.3 | hand-back is the v1 retry, and refine rounds are hand-back-shaped edits |
| `kage ask --limit 1` bled `ZEBRA-QUASAR-42` into generated code | Cycle 87 §2.3 | generation calls Ollama directly; that path has no retrieval |
| The gate is blind to data wiring by design; the browser test is the oracle | Cycle 87 §6 | the sealed test decides whether the data is shown |
| Self-improving agents pass their own tests while real quality drops (SEAL) | §13g research | Franky never writes or sees his acceptance test, and never edits his rulebook |
| One local lane (14b+4b evict; 14b×2 queues) | §13g timed run | one model call at a time, so batch size is a time cost and the estimate matters |
| Visual choice is personal and abstract; no machine can calculate it | Chirag, 2026-11-08 (§9a) | no check, retry or filter ever acts on appearance |
| Static checks over JavaScript lost three reviews running: delayed, aliased and click-triggered requests, `<script>` via `e()`, computed keys, CSS `image-set` | reviews 2 and 3, re-run | isolation moves to the browser (§9c); no static check carries a security claim any more |

### 2.1 Probes run for this pitch (2026-11-07/08, read-only, this machine)

| Probe | Result | Consequence |
|---|---|---|
| `_STATIC_DIR` repointed to a working copy, real `serve._Handler`, Playwright, in-process with the real HOME | working copy served, CSP present, token substituted, fetch carried `Bearer <token>` | the repoint works; `shape()` reads routes the same way (S2) |
| **B1:** `fetch('/v1/agent',{method:'POST', …KAGE_TOKEN…}).catch(…)` in a block | `widget_gate --render`: **ACCEPT** | the motivating hole |
| **Review 2's payloads**: delayed `sendBeacon`, `fetch.call`, click-triggered `window['fe'+'tch']` | all **ACCEPT** | static rules can't catch them |
| CSP (`serve.py:85`) | `script-src 'self' 'unsafe-inline'`, no `'unsafe-eval'`; `img-src 'self' data:`; `connect-src 'self'` | inline `<script>` runs, `eval`/`Function` don't. A srcdoc iframe inherits this policy |
| **CSS `image-set("/imgset-probe" 1x)`**, Chromium, real CSP | the server logged `GET /imgset-probe` | review 3 finding 3 confirmed: CSS can request without `url(` |
| **Sandboxed srcdoc iframe** (`sandbox="allow-scripts"`), Chromium, real CSP, parent holding `KAGE_TOKEN` | child's `parent.KAGE_TOKEN` → `SecurityError`; `parent.document` → `SecurityError`; `location.origin` → `"null"`; its `POST /v1/agent` reached the server with `Origin: null` and **no `Authorization`**, and the reply was CORS-blocked | **C holds where A leaked.** Every kage route except `/` and `/kage/runbook` requires the token (`serve.py:120`, `:232`), so the frame can reach nothing that matters |
| **Review 4, inside the frame** | `window.open` → null; navigating the top page or a sibling frame → `SecurityError`; `localStorage` → `SecurityError`; cross-origin responses unreadable; an `Authorization` preflight fails (no `do_OPTIONS`); `document.referrer` holds no token; the token is never in a URL | wall 1 holds |
| **Review 4, without a frame guard** | a frame that loads `/` gets the token substituted, and each copy builds its widgets again, recursing to Chromium's 1,000-frame cap. Chromium sent `Sec-Fetch-Dest: iframe` for those loads, but `/` was also requested with `Dest: empty` and `Dest: script`, carrying no `Origin` | draft 7: serve `/` only to `Dest` absent or `document`, plus `frame-ancestors 'none'`. **Replaced in draft 8** by the measured rule two rows down, because Chirag uses the cockpit in the editor panel (§9d) |
| **Review 4, `while(true){}` in a sandboxed frame** | the parent page stopped responding and `browser.close()` hung; killed by `timeout 40` | the frame shares the parent's renderer process: one looping widget freezes Orbit. Every browser run gets a hard time limit and a liveness check (S4); §8 corrected |
| **Review 4, cross-site requests from the frame** | image, script, prefetch and no-cors GETs arrived with **no `Origin`** and `Sec-Fetch-Site: cross-site`; only cors and POST carried `Origin: null` | the server also refuses any `Sec-Fetch-Site` other than `same-origin` or `none` (S1) |
| **Review 4, the cockpit's own requests** | same-origin GET sends no `Origin`; POST sends `Origin: http://127.0.0.1:<port>` with `Sec-Fetch-Site: same-origin`; curl, urllib, tests and Open WebUI send neither; the `ssh -L 11435` tunnel looks identical | the allowed origins are exactly `{"http://" + h for h in allowed_hosts}`; no real client breaks |
| **Editor panel** (Antigravity's Simple Browser, Electron 39; draft 8, a throwaway header-logging server on port 11499) | the panel loads the page with `Sec-Fetch-Dest: iframe`, `Sec-Fetch-Mode: navigate`, `Sec-Fetch-Site: cross-site`. Its `location.ancestorOrigins` is `vscode-webview://<random id>` twice, then `vscode-file://vscode-app`. With `frame-ancestors vscode-webview:` the panel is **blank**; with `frame-ancestors vscode-webview: vscode-file:` it **renders**. The page's own fetches go out `Sec-Fetch-Site: same-origin` | the index cannot be top-level-only, and the scheme must be named, not an id: the id changes per panel |
| **Draft 8 rule against the recursion case** (headless Chromium, same server) | a page with **no** `frame-ancestors`, framed inside a `sandbox="allow-scripts"` srcdoc frame, **renders** (positive control; ancestors `null`, host). The same page carrying `frame-ancestors vscode-webview:` or `… vscode-webview: vscode-file:` is **refused**. As a normal top-level tab, all three render | `frame-ancestors vscode-webview: vscode-file:` alone allows the panel and a normal tab, and refuses the widget frame. Measured, not assumed (S1) |
| **Review 4, the draft 6 size handshake** | a `ResizeObserver` on `body` with the parent resizing the frame: width 284 → 268 → … → 8 over 19 messages | the body tracks the frame, not the content. The child measures a shrink-wrapped root, ignores changes ≤ 1px, and the parent sizes once per change (S3) |
| **Review 4, `"<!--<script>"` in the page literal** | passed draft 6's row (round-trips, no raw `</`), and swallowed the rest of Orbit's script with no page error | every `<`, `>` and `&` in the literal is written as a JSON `\u` escape of its code point (U+003C, U+003E, U+0026), and the row asserts no raw `<` remains (S1) |
| Embedding the child page as a JS string in the parent | the probe's first run broke with `Invalid or unexpected token`: a literal `</script>` inside the string closed the parent's script | the harness stores the page as one JSON string with `</` written `<\/` (and U+2028/2029 escaped), and the safety check verifies it round-trips (S1) |
| **B3:** Playwright with `HOME` redirected | Chromium `Executable doesn't exist`; with `PLAYWRIGHT_BROWSERS_PATH` it launched | the sandbox sets that variable and `KAGE_HOME` explicitly |
| **B2:** `widget_gate.py:105` | `REGISTRY` hardcoded | `run()` takes `registry=` (S1) |
| `orbit.html` drawer and `unpin` | `renderChips` (`:1028`) lists every `CAT` kind and unplaced ones can be dragged in; `unpin` (`:1040`) removes and saves | a picked widget already appears in the drawer; no `load()` change |
| `widget_gate.py --render` on the live file | ACCEPT, **20** rows (16 static = 12 + 2N, 4 render), 1 warning, **5.5s** | draft 9 moved size measurement into the sealed-test sandbox (§2.7 M1), so it costs 3 extra page loads per try |
| `tests/test_cockpit_orbit_browser.py` | 17 tests, **137s**; a fixed `wait_for_timeout(6000)` at `:42` is most of the ~8s per load | the sealed test waits on events; a load is estimated at ~3–5s |
| Playwright version | 1.62.0, `Page.clock` present | the fake clock is available; it must be installed **before** `goto` (S2) |
| w1 / w4 block size | ≈ 1,300 / 1,700 tokens including their fetch and state code | 45–60s of generation per try is kept as the upper bound |
| Ollama streaming, qwen3:14b warm, `think:false` | 30 tok/s, max chunk gap 0.04s, cold load 4.6s | 2s heartbeat is easy |
| Prompt prefill with two precedents | 2,870 tokens → 5.1s before the first token | the quiet alarm starts at the first token |
| `vm_stat` free+inactive 6.8 GiB, qwen3:14b loaded at 10.9 GiB anyway | | `headroom` explains a wait, never gates one |
| `/kage/status` | 43ms, 164 B; `serve.py:128` adds `uptime_seconds` from `start_time`, which only `serve()` sets (`:509`); `ram_percent` is `null` without psutil | `shape()` sets `start_time`; `ram_percent` is `may_be_empty` in job 1's contract |
| `/kage/claude-usage` | 2.74s, nested, `by_model` has a key `<synthetic>`; reading it advances a cursor file | `shape()` collapses dynamic keys; the cursor write is stated |
| `/kage/sessions`, `/kage/warm` | read `?identity=` (`serve.py:171-175`, `:131-134`) | the harness writes the exact path, never a query |
| `scratch` identity | 5 notes: placeholders `20260911T220333-792e80`, `20260822T175246-85b7ef`; `ZEBRA-IMPORT-53` ×2; `ZEBRA-QUASAR-42` | S0 |
| `notes._save` | `(text, project, source=None, embed=True, local_only=False, identities=None, state=None)`; `embed=False` inserts chunks with `needs_embed=1` | the next reindex embeds them, still under identity `franky` |

**Time, from the rows above:**
- **Per try:** ~5s prefill + 45–60s generation + 5.5s safety check + 3 measuring loads
  (S3) + a sealed test of ~6 page loads at ~3–5s plus the clock-and-event pass ≈ **2–2.5
  minutes**. The sealed-test and measuring shares are estimated, not measured.
- **Once per job:** sealing = 4 known-goods + 15 mutants = 19 sealed-test runs ≈
  **9–11 minutes** (review 5: draft 7 counted 12; reviews 6 and 7 added known-goods and
  mutants).
- **Per round:** gallery screenshots, 3 states per kept variant at ~3–5s ≈ **2–3 minutes** for
  12 variants.
- **Example:** 12 variants × 2 tries × 2–2.5 min + sealing + gallery ≈ **60–75 minutes**.

### 2.2 Cold review 1 → what changed (draft 3)

| # | Finding | Fix, and where |
|---|---|---|
| B1 | the test can drive a live `/v1/agent` | superseded by C: the model's code has no token and no same-origin access (S1, S3) |
| B2 | registry hardcoded | `run()` takes `registry=` (S1) |
| B3 | HOME redirect breaks Chromium and misses `KAGE_HOME` | explicit sandbox env (S4) |
| H1 | ledger rows have no `variant` / `round` | base fields on every record |
| H2 | sealed test under-specified; known-good authorship | `data-state` / `data-field` hooks; two structurally different known-goods plus one mutant per assertion; known-goods are fixtures, never offered (S2) |
| H3 | precedents leak into project-less asks; embedding out of process | precedents are plain files; corrections in identity `franky`, `embed=False` (S5) |
| H4 | real payload egress to cloud | cloud sees keys and types only, dynamic keys collapsed; masked fixture; synthetic sessions content (S2) |
| M1 | no read-only GET list | `FRANKY_ENDPOINTS` (S2) |
| M2 | `pick` breaks the suite; saved layout hides new widgets | drawer already offers every kind; `pick` and w5 emit test briefs (S7, S8) |
| M3 | gap-7 measurement confounded | deferred (§7) |
| M4 | global-scope collisions | gone under C: the model's code runs in its own realm (S3) |
| M5 | pytest output leaks test source | `--assert=plain`, name + message only (S2) |
| M6 | state and count contradictions | one state table; check totals from the ledger |
| M7 | Franky's lock doesn't yield to Chirag | yield rule (S4) |
| M8 | production code importing a probe script | module moves to `src/kage/widget_gate.py`, shim stays (S1) |
| L1 | "no retrieval import" test can't work | fake Ollama + patched entry points (S3, DoD) |
| L2 | `w5` claimed twice | reserved at S0 |
| L3 | `DEFAULTS` slot unspecified | gutter-right; overlap shifts the slot (S3) |
| L4 | no precedents on day one | w1/w4 seeded, rewritten in the page form (S5) |
| L5 | incomplete consumer list | completed (ledger) |
| L6 | the hash catches accidents only | stated (S2) |
| L7 | palette tokens | withdrawn (§9a); tokens offered, never required |

### 2.3 Cold review 2 → what changed (draft 5)

| # | Finding | Fix, and where |
|---|---|---|
| B1 | delayed, aliased or click-triggered requests pass every check | draft 5's fix A, **replaced in draft 6 by C** (§9c) |
| H2 | the `?` query lets a widget read another identity | the harness writes the exact path; the model never names a URL (S3) |
| H3 | the `load()` merge rested on a false "no tray" claim and broke unpin | dropped |
| M4 | `boxes sane` also carried data checks | zero area or empty body → sealed test; off-screen and too-wide → look rows (S1, S2) |
| M5 | width could trigger a hand-back | size comes from the frame's own report, measured in the render pass (S3) |
| M6 | `pick` didn't re-check bytes; `full` would reject eccentric live widgets | `variant_kept.sha256`, re-check at pick; look rows WARN under `full` (S1, S8) |
| M7 | S1 table missed rows | every row listed (S1) |
| M8 | estimate missed sealing and gallery | added (§2.1) |
| L | states, ledger, consumers, `shape()`, `embed=False`, w5 test, watchdog, test file name | fixed where each lives |

### 2.4 Cold review 3 → what changed (draft 6)

| # | Finding | Fix, and where |
|---|---|---|
| H1 | computed member access `a[k]` reopens every "forbidden" name | **moot under C**: nothing in the frame can reach the token or the cockpit, whatever names it reads (§2.1 probe) |
| H2 | the allowed-member list, the real boundary, was never written | **moot under C**: no member list exists |
| H3 | CSS requests without `url(` (`image-set`, escapes) — confirmed | contained by C: a request from the frame carries no token. The sealed test still fails any frame request, for honesty (S2) |
| H7 | "value as text" rejects rings, gauges, sparklines, dials, glyph forms; "visible at load" rejects reveal-on-click | a field passes with its value as visible text **or** as `aria-label`, `title` or `data-value` on a visible field element, and may become visible after a click (S2) |
| M4 | tokenizer pitfalls | moot under C: no tokenizer |
| M5 | a model function could shadow the wrapper's names | moot under C: the model's code runs in another realm |
| M6 | the sealed test samples behaviour; `page.clock` must precede `goto`; elements created by clicks are missed | clock installed before `goto`, several far-future jumps, `Math.random` seeded, a wide event list, clicking repeated until no new elements appear. §8 says "sampling, not proof"; the wall is the browser (S2) |
| M8 | names held back for no safety reason (gradients, `canvas`, `ellipse`, "< 1h") | moot under C: the model writes anything |
| M9 | "refuses to create the job unless sealed" contradicts feasibility running on the job; missing CLI consumers, a ledger kind for go, a `shape` proc; no state for feasibility running; per-try time missed the width render | sealing is a step after go; `new`, `go`, `seal`, `ask`, `lesson` added to S8 and the consumer list; `go` ledger kind; `checking` state; size measured inside the existing render pass |
| L10 | `shape()` assumptions about `serve._Handler`; `ram_percent` can be `null` | `shape()` sets and restores `token`, `cfg`, `allowed_hosts`, `start_time`, `_STATIC_DIR`; `ram_percent` is `may_be_empty` (S2) |
| L11 | ponytail: start with 3 endpoints, drop look NOTEs from cards | recorded as leanings in §10, still Chirag's choice |

### 2.5 Cold review 4 → what changed (draft 7)

| # | Finding | Fix, and where |
|---|---|---|
| H1 | the frame guard was a denylist (`iframe`/`frame`); other request kinds still received the token bytes | serve `/` only when `Sec-Fetch-Dest` is absent or `document`, and add `frame-ancestors 'none'` to the index CSP (S1). **Corrected in draft 8** to the editor-panel rule (§2.6, §9d) |
| H2 | a looping widget freezes the whole page, since the frame shares the parent's process; §8's "visible in the gallery" was false | hard wall-clock limit on every browser run, plus a liveness probe of the parent that fails the try (S4); §8 corrected |
| H3 | the size handshake shrank every widget to the floor, and "first size report" recorded the default frame width | the child measures a shrink-wrapped root, reports only changes > 1px; the parent sizes the frame to the report (S3) |
| H4 | each Orbit `render()` stacked another message listener and refresh interval; the drag ghost ran the widget live with a token fetch | one module-level listener keyed by frame; intervals stored per kind and cleared on rebuild; the ghost is a static placeholder (S3) |
| M1 | `"<!--<script>"` passed the page-literal row and swallowed the parent script | encode `<`, `>`, `&` as JSON `\u` escapes (U+003C, U+003E, U+0026); the row asserts no raw `<` (S1) |
| M2 | cross-site requests without an `Origin` header passed the Origin guard | also refuse `Sec-Fetch-Site` other than `same-origin`/`none`; allowed origins defined from `allowed_hosts` (S1) |
| L1 | runtime prepended before `<body>` made `observe(document.body)` throw | start the runtime on `DOMContentLoaded` (S3) |
| L2 | `onload` re-fires on every self-navigation, re-triggering the token fetch | fetch is started once per build, not from `onload`; `onload` only sends the current state (S3) |
| L3 | `onload` set after append | set before append (S3) |
| L4 | the size clamp allowed a full-stage frame that could cover other widgets | clamp to the stage, and the box is clipped to its own widget element (`overflow:hidden` on the widget body), so it can't paint over neighbours (S3). A containment rule, not a look rule |

### 2.6 Cold review 5 → what changed (draft 8)

| # | Finding | Fix, and where |
|---|---|---|
| B1 | `FRAMES` was keyed by `f.contentWindow`, which is `null` before the frame is appended, so every message was dropped. Reproduced, with a working fix | key by the frame **element**; on a message, find the entry whose `frame.contentWindow === e.source` (S3) |
| H1 | `opts.ghost` does not exist: `makeWidget` takes only a kind | Orbit change: `makeWidget(kind, opts)`, and the drawer's ghost passes `{ghost: true}` (S3) |
| H2 | the wrapper's `load()` collides with Orbit's own `function load()` (`orbit.html:895`) | all wrapper state and functions live on one `FRANKY` object, per kind (S3) |
| H3 | the shared runtime block (listener, `FRAMES`, `TIMERS`, `LAST`) had no home, so each widget would paste its own copy | one `FRANKY-RUNTIME-START/END` region, inserted once by `pick` (S8), with its own byte-identity row (S1). **Corrected in draft 9:** the region lands once in this cycle, not through `pick` (§2.7 H3) |
| H4 | sizes still drift: `vw` units track the frame; default `body` margin and frame border add to every report; `width:100%` collapses under shrink-wrap | reset `html,body{margin:0}`, frame `border:0`; measure **once** in a hidden frame at stage width, then fix the size; `CAT[kind].width` = settled width + 30 (corrected in draft 9, §2.7 M3); the role card tells the model not to size by `vw` or `100%` (S3) |
| M1 | the `Sec-Fetch-Site` check on `/` returns 403 when the cockpit is opened from a link | `/` gets no `Sec-Fetch-Site` check. It is guarded by `Sec-Fetch-Dest`, `Sec-Fetch-Mode` and `frame-ancestors` (S1). Measured since: the editor panel also arrives `cross-site` (§2.1) |
| M2 | intervals were stored but never cleared; `LAST[kind]` was read before the first fetch | `clearInterval` on unpin and on a kind leaving the catalogue; every read of `LAST[kind]` tolerates "no data yet" (S3) |
| M3 | "unpin it" cannot rescue a page that is already frozen | a `?safe` query on `/` boots Orbit with no generated widgets mounted, and the runbook names it (S3) |
| M4 | any timeout failed the try, even when the page still answered | only a **missed liveness probe** is a widget defect. A timeout while the page still answers is `cant_run`, a harness problem. Click sampling is capped at 20 clicks. Liveness runs on a second CDP connection, since the first is blocked by the frozen page (S4). **Corrected in draft 9:** no connection can evaluate on a frozen page; the deadline is enforced from outside (§2.7 H4) |
| L1 | sealing is 14 runs (2 known-goods + 12 mutants), not 12 | corrected in the time estimate (S2). Now 19 runs: 4 known-goods + 15 mutants (drafts 9–10) |
| L2 | `rejected` and `cancelled` read alike | `rejected` = Chirag turned the job down at feasibility or at pick; `cancelled` = stopped before a result (state table) |
| L3 | the sealed test read visible text, which constrains wording | `data-value` on the field element is the required machine channel; visible wording is free (S2) |
| not verified | Android WebView headers; desktop Chrome process isolation for sandboxed frames | recorded in §8 |
| answered | "does `frame-ancestors` alone block self-navigation?" | yes for the recursion case: the frame carrying `frame-ancestors vscode-webview: vscode-file:` is refused inside a sandboxed parent, with a positive control (§2.1) |

### 2.7 Cold review 6 → what changed (draft 9)

| # | Finding | Fix, and where |
|---|---|---|
| H1 | the fake clock's 10-minute `run_for` plays out every animation frame: a canvas widget took 17.7s of wall time per simulated minute, so motion read as a frozen page. A machine check acting on motion, against §9a | the clock only **jumps** (`fast_forward`: each due timer fires once), never plays out. A known-good canvas page with an animation-frame loop is a sealing requirement (S2) |
| H2 | a constantly moving element is never "stable" to Playwright, so each click waits out its timeout; the run hits its limit while the page answers, is logged `cant_run`, and blocks the job without costing a try | clicks are dispatched as events, with no wait for stability, and a 1s limit each. A step that times out is charged to the variant as `sealed_fail` with a named defect; `cant_run` is only for a missing tool or a debug connection that can't open (S2, S4) |
| H3 | `/?safe` could not rescue anything: an unmounted widget has no ×, and the drawer locks a placed kind. The Orbit hooks sat outside any checked region, and the panel adds its own query string | in safe mode each generated widget mounts as its static placeholder, which keeps the × that `makeWidget` adds. Safe mode is `URLSearchParams.has("safe")`. The Orbit hooks and the runtime region land **once, in this cycle**, through review, not through `pick` (S3) |
| H4 | a second debug connection can't evaluate on a frozen page either (measured both ways); a failure to connect was unclassified | the probe's session is opened before the widget mounts, and the 2s deadline is enforced by a timer in the harness process, outside the connection. No answer = widget defect; connection can't open = `cant_run` (S4) |
| M1 | the width was measured in the safety check's `file://` render, where the fetch fails | measured inside the sealed-test sandbox for the fixture's `data`, `empty` and `failed` states, keeping the largest (S3) |
| M2 | each rebuild starts a frame at 150px tall until its first size report, which breaks latching; the drag ghost is shorter than the real widget | `FRANKY.heights[kind]`, seeded from the measurement and updated by reports, is applied at build and to the ghost placeholder (S3) |
| M3 | `CAT[kind].w` doesn't exist (the real field is `width`, `orbit.html:455`); the offset ignored the 1px border under `border-box` | `CAT[kind].width − 30`: 14px padding + 1px border on each side (`orbit.html:21`, `:31`) (S3) |
| M4 | the wrapper had no `r.ok` check, no rule for "empty", and never sent `loading` | `!r.ok → failed`; an `is_empty` rule derived from the contract's `may_be_empty` fields is a template parameter; the page starts in `loading` and the wrapper sends it before the first fetch ends (S3) |
| M5 | `refresh_s: 0` fetched again on every rebuild, since no timer was ever set | a separate `started[kind]` flag; the DoD counts fetches, not intervals (S3, §6) |
| L1 | `last`/`timers` used unqualified inside `FRANKY`; `<!--<script>` missing from S1's self-check list; the `vw` DoD item could not fail; "no request beyond the index" contradicted w1/w4's stubbed fetches; a `same-site` request (another local port) gets 403 off `/` | all aligned in place |

### 2.8 Cold review 7 → what changed (draft 10)

| # | Finding | Fix, and where |
|---|---|---|
| H1 | `fast_forward` of 25 days or more throws ("Cannot fast-forward to the past"), so the +30-day jump broke every sealed run, known-goods included. Re-checked: 24 days works, 25 throws | jumps go in steps of at most 24 days (S2); the DoD checks a +30-day timer fires |
| H2 | a widget that freezes the page during a clock jump left the step hanging with no deadline, and draft 9 had dropped the hard-limit rule | every step has a harness-side deadline; an overrun runs the liveness probe, and a page that doesn't answer is charged to the variant as a freeze "during <step>". A hard-limit kill after the widget mounted is charged too (S4) |
| H3 | `width:max-content` ignores the stage (a sentence measured 4,795px), a `display:none` frame reports 0×0, and measuring through the real wrapper was circular | a separate measuring mount: a stage-width frame hidden with `visibility:hidden`, the child root capped at `max-width:100%`, the width clamped to the stage (S3) |
| M1 | an overrun inside a click handler could be named "step timed out" or "page froze", depending on which check ran first | after any overrun, the harness-timed probe runs first, then classifies (S4) |
| M2 | a canvas's box never moves, so it can't test review 6's H2; hover/pointer/wheel also wait for stability | a fourth known-good with a CSS-animated clickable element; all pointer events are dispatched (S2) |
| M3 | Orbit's `boot()` runs after the first `render()` (`orbit.html:1501`, `:1521`), so a boot-time safe flag came too late; the region's placement was unstated | `FRANKY.safe` is read in the region's own initialiser, which removes hook 4; the region sits before `CAT` (`orbit.html:454`), so it exists before any build (S3) |
| M4 | `unpin` calls `render()` last; `stop()` before it still sees the frame, and after it the stale entry was never pruned | `stop()` prunes first, and the hook goes after `render()` (S3) |
| M5 | the ghost taking `FRANKY.heights` would drop the title row and padding from `ghh` (`orbit.html:1336`) | dropped; the placeholder already uses the cached height (S3) |
| M6 | three places still said the safety check measures size | moved to the measuring mount; time estimate updated (§2.1, S4) |
| M7 | no mutant for the auth header, console errors or "w4 still renders" | three mutants added: 15 mutants, 19 sealing runs with the fourth known-good (S2) |
| M8 | hover was ambiguous: `locator.hover` waits for stability | stated: pointer, hover and wheel go through `dispatch_event` (S2) |
| L1 | hook 1 is two lines (`:944` signature, `:952` call) | the S1 row lists four lines across three hooks (S1, S3) |
| L2 | the DoD's safety-check item omitted the hook mutants | added (§6) |
| L3 | three history rows carried stale mechanisms | "corrected in draft N" notes added (§2.5, §2.6) |
| L4 | a page that calls `kage.onData` late misses the only message when `refresh_s` is 0 | the child runtime keeps the last message and replays it on registration (S3) |
| L5 | a 1s click limit judged handler speed | the step limit is 5s, and a handler that outlasts it is charged only because it froze the cockpit that long. Recorded in §8 |
| L6 | pointer events inside the frame never reach Orbit's drag handlers | recorded in §8: a generated widget drags by its title bar and padding |

## 3. Decisions carried in (all from §13g, §9, §9a and §9c; not re-opened here)

Earned autonomy · cloud writes the sealed test · prune `scratch` + no retrieval · target A,
allowlisted read-only endpoints · go-live is a pick · cloud authors Franky's code, local
generates widgets · queue/park/continue, no lanes · jobs come from Chirag · working copy, never
live · cap 5 tries per variant · Franky's failures in his own partition · a process that cannot
run parks the job, no try spent, kage raises the permission · foreground worker for v1 · rounds
go coarse to fine, with options in the final round · status widget v1 = R0 table + X2 job page +
Y2 tries × steps + Z3 process strip with headroom · **no machine judges looks (§9a)** · **the
harness owns the fetch, and each generated widget runs in a sandboxed iframe (§9c).**

## 4. Authorship (CLAUDE.md, AGENT-CODE EXCEPTION + 7-step gate)

| Artifact | Author | Independent check |
|---|---|---|
| `src/kage/franky.py`, `cli/commands/franky.py`, the wrapper, child-runtime and runtime-region templates (the region is also placed in `orbit.html` once, S3), sandbox, sealed-test runner, feasibility check and gallery | **cloud** (agent code) | execution (S9) + one fresh-context review before ship |
| contract (including variant briefs), sealed test, the four known-good pages and the mutants per job | cloud | Chirag reviews the contract and may add or cut briefs. Sealing proves the test can fail. Known-goods are test fixtures, never offered, never written into `orbit.html` |
| `widget_gate` changes (S1), the `serve.py` origin and frame guards (S1), the three Orbit hooks (S3), `/kage/franky` (S6), w5 (S7) | **local**, 7-step dev-workflow | cloud review at steps 3 and 6; the S1 guards and S6's endpoint also get a subagent review (trust boundary) |
| widget pages inside the loop | **local** (Qwen3, via Franky) | sandbox + safety check + sealed test + Chirag's shortlist and pick |
| rulebook entries | cloud or `kage learn` | Chirag approves each |

## 5. Slices

### S0 — prune `scratch`, register `franky`, reserve `w5` (confirmed steps)

1. Show the 5 `scratch` notes (ids in §2.1). On Chirag's yes, `kage forget <id> --yes` the
   three diagnostics and one of the two placeholders (Chirag picks which survives). Re-list.
2. Register identity `franky`. kage owns it; nothing reads it but Franky's own code and
   Chirag.
3. Add a `w5 · Franky status · v1 · PITCH` row to `docs/widget-registry.md`.

### S1 — the safety check and two server guards (local, 7-step, subagent-reviewed)

*Execution order (found 2026-11-09, while building): the seven new reach rows all read the
wrapper's format, the runtime region or the hooks, and those templates are written in S3. So
S1 runs as **S1a** (server guards; move, shim, `registry=`, profiles and row groups) and
**S1b** (the seven new reach rows and their self-check mutants), with S1b after S3's
templates. The server guards are built: 11 mutants, all killed. **S1a done 2026-11-09:** `registry=`, `full`/`safety` profiles, `ROW_GROUPS` (25 rows), `boxes sane` split into `render: widgets visible` (integrity) and `render: boxes fit` (look); `--selfcheck --render` matches the pre-move baseline except the intended split, `--json` byte-identical; `tests/test_widget_gate.py` 7 tests, 6 mutants each killed. The look-row DoD item below stays open: its four-case page (raw hex, 2,000px body, off-screen default, looping canvas) needs S2's sealed harness.*

*S1b static half done 2026-11-12: six new reach rows (the pitch says seven; the table marks six "(new)", and the seventh is the render-pass change below, still open): `wrapper matches template` (a regex built from `franky.WRAPPER`, backreferences for repeated placeholders, then range checks), `page literal sealed` (json round-trip, no raw `<` `>` `&` U+2028 U+2029, canonical encoding, and **no page marker outside a verified wrapper**), `endpoint literal`, `sandbox flags exact` (any `sandbox` or `iframe` outside a verified wrapper fails), `runtime matches template` (markers counted only as live comments), `Orbit hooks intact` (counted on the string- and comment-blanked view). Older rows read `franky_view`: only a **verified** wrapper's literal and its one srcdoc line are blanked. Self-check: 15 Franky mutants rejected, 2 honest edits accepted, on Orbit plus one generated widget (w99, temp registry); `tests/test_widget_gate.py` 44 tests; full suite 1939 passed (3 doc-count fails only). One subagent cold review (trust boundary) found a HIGH: blanking any literal after any marker let a marker copied into hand-written code hide the code after it from every older row; reproduced, fixed by blanking only verified literals, and pinned by a well-formed fake-literal mutant. It also found a hook inside a comment and a runtime region inside a template string passing, and one false REJECT (the marker text in a string); all fixed. Gate-code mutation: 12 distinct mutations run, 10 killed, 1 equivalent (endpoint scan inside a block), 1 deleted as unreachable (a "region is live code" check no input could reach). **Ceilings, not fixed (threat model: the gate detects accidents, hand-written Orbit code is human-reviewed):** an iframe made from a computed tag name, and hand-written code that strips the sandbox under a computed attribute name and reloads the frame, both ACCEPT; whether a browser would then run the page unsandboxed was not measured. The render-pass half (any request from a widget frame or to an undeclared path is a FAIL) is what would see both.*

*S1b render half done 2026-11-12: the render pass no longer loads `file://`. `_route` serves the file at `http://gate.invalid/`, answers only the parent frame's requests on this origin to a **declared** path (one the hand-written code spells out in a `fetch("…")` literal, read from `franky_view`, so a fetch inside a sealed page literal declares nothing) with `STUB_TODAY`/`STUB_LIMITS`, and refuses and records everything else, including every request from a widget frame on any path. No scheme is exempt, so the `file:` load-artifact filter is deleted. Measured first: headless Chromium makes no favicon request, a srcdoc frame's fetch is attributed to the child frame, and both hand-written widgets now render their stub data (38 and 26 body elements) instead of a failed fetch. `render: no off-origin requests` keeps its name; its rule is now "every request was a declared path from the page itself". Three Franky render mutants (a frame fetching a declared path, a computed parent path, a declared path on a computed foreign origin) each FAIL that row with the exact refused URL; `--selfcheck --render` 44 mutants, 0 survived; `tests/test_widget_gate.py` 49 collected. Routing-code mutation: 4 run, 4 killed, after two survivors exposed weak inputs (the frame mutant fetched an undeclared path, so frame refusal on a declared path was untested; no mutant asked for a declared path on another origin). Ceiling: "declared" means "named literally in this file's own code", so a hand-written widget that fetches a new endpoint by literal is accepted by this row; restricting hand-written endpoints is the static rows' and the human reviewer's job.*

*Correction, 2026-11-17 (S9 fresh-context review, finding 1): "refuses and records everything
else" holds for **HTTP only**. `page.route` never sees WebRTC, Chrome does not implement CSP's
`webrtc` directive, and a page that opens an `RTCPeerConnection` sent STUN/UDP during the sealed
run, the gallery shots and this render pass while passing every check (reproduced; 4 packets,
including from a nested `srcdoc` frame, which also defeats in-frame hardening). Now covered by
three layers: every harness browser launches with `BROWSER_ARGS`
(`--force-webrtc-ip-handling-policy=disable_non_proxied_udp`; 57c09ba, measured 0 packets);
`kage serve` sends `Connection-Allowlist: (response-origin)` on the cockpit and Orbit (29d87a3,
measured in Chrome 157: 0 packets, nested `srcdoc` included); and the shape check refuses
WebRTC names and nested frames (e21e68a; a name match, so an obfuscated name gets past it).
**Known residual gap:** the cockpit lives in Antigravity's editor panel, Chromium 142, which
ignores Connection-Allowlist until it reaches 152, so live Orbit there has no browser-level
WebRTC block; Chirag's pick of every widget is the remaining check.*

- **Move** `scripts/probes/widget_gate.py` to `src/kage/widget_gate.py`. It keeps its module
  name; in Franky's ledger and UI its run is called the **safety check**. The script becomes a
  shim, so `--selfcheck`, Cycle 87's workflow and every existing caller keep working.
- **New signature:** `run(path, render, registry=None, profile="full")`. `registry=`
  defaults to the repo's file. `profile="full"` is exactly today's behaviour, look rows
  included (Chirag, 2026-11-09: hand-built widgets keep the REJECT). `profile="safety"` is
  Franky's.
- **What the safety check is for under C.** The browser enforces the box. The safety check
  confirms the box is built exactly as designed, and that Orbit around it still works. It
  makes no claim about what the model's page contains.
- **Every row the module can emit, grouped.** The table is a constant in the module; a row
  with no group fails `--selfcheck`.

  | Group | Rows | `full` | `safety` |
  |---|---|---|---|
  | **reach** | no markup sinks · catalogue not tampered · no off-origin reach · reaches_network honest · render: no off-origin requests · **wrapper matches template** (new) · **sandbox flags exact** (new) · **page literal sealed** (new) · **endpoint literal** (new) · **runtime matches template** (new) · **Orbit hooks intact** (new) | FAIL | FAIL, handed back |
  | **integrity** | file readable · manifest parses · manifest[x] complete · manifest[x] width (≤ 0 only) · manifest[x].build · manifest[x].count · widget ids unique · catalogue field reads · registry agreement (all forms) · dispatch keys match · widget markers unique · render: available · render: page loads · render: no page errors · render: widgets mount · **render: widgets visible** (zero area or empty body) | FAIL | FAIL, handed back |
  | **look** | tokens defined · no token values duplicated · **render: boxes fit** (off-screen, wider than 1440px) | as today (FAIL or WARN) | NOTE: never a FAIL, never handed back, never filters. Shown on the gallery card as a plain fact |

  `render: available` failing is a missing tool, so Franky logs `cant_run`, not a try.
- **The new reach rows:**
  - **wrapper matches template:** each generated widget's parent-side code, between its
    `WIDGET-wN` markers and outside its page literal, is byte-identical to the wrapper template
    with only the kind, endpoint, `refresh_s` and size bounds filled in.
  - **sandbox flags exact:** the iframe's `sandbox` attribute is exactly `allow-scripts`.
    `allow-same-origin`, `allow-top-navigation*`, `allow-popups*`, `allow-forms` and
    `allow-modals` must never appear.
  - **page literal sealed:** the model's page is one JSON string literal (`WIDGET-wN-PAGE`),
    which `json.loads` round-trips, with every `<`, `>` and `&` written as a JSON `\u` escape of its code
    point (U+003C, U+003E, U+0026), and U+2028/U+2029 escaped. The row asserts the encoded literal
    contains **no raw `<`** at all. This is what stops the page from breaking out into Orbit's
    own script: both `</script>` (§2.1) and `<!--<script>` (review 4) would otherwise do it.
  - **runtime matches template:** exactly one `FRANKY-RUNTIME-START/END` region exists, and
    it is byte-identical to the runtime template. It holds the shared listener and the
    `FRANKY` object (S3).
  - **Orbit hooks intact:** each of the four hook lines S3 adds to Orbit's own functions
    (three hooks; hook 1 is two lines) is present exactly once, byte-identical to the
    module's list.
  - **endpoint literal:** the wrapper's single `fetch` is the contract's exact path, no query,
    with the header `{Authorization: 'Bearer ' + window.KAGE_TOKEN}` and no other option.
- **Existing rows and the page literal.** `no markup sinks` and the other source scans skip
  the page literal. What the page does is contained by the sandbox and checked behaviourally
  by the sealed test.
- **Render pass:** any request from the parent whose path is not a declared endpoint is a
  FAIL, and so is any request from a widget frame. File-scheme requests are no longer exempt.
- **Two `serve.py` guards** (defence in depth behind the sandbox), both allowlists:
  - **Origin and site check**, on every GET and POST **except `/`**:
    - the allowed origins are exactly `{"http://" + h for h in allowed_hosts}`;
    - a request carrying an `Origin` header outside that set (including `null`) gets 403;
    - a request carrying `Sec-Fetch-Site` with any value other than `same-origin` or `none`
      gets 403. This catches the frame's image, script and no-cors requests, which carry no
      `Origin` (review 4). The cockpit's own requests stay `same-origin` inside the editor
      panel too (measured, §2.1);
    - requests with neither header (curl, urllib, the tests, Open WebUI's server-side calls)
      are unaffected, and so is the `ssh -L 11435` tunnel, which presents the same host and
      origin (measured, §2.1). A link from another local port arrives `same-site` and gets
      403 off `/`; only links do that, and none exist today (review 6).
  - **The index, `/`:** it is opened from a link, typed into a tab, or loaded by the editor
    panel, and the panel arrives `cross-site` (§2.1, §9d). So `/` gets no site check. Instead:
    - `_serve_index` serves `/` only when `Sec-Fetch-Dest` is absent, `document` or `iframe`,
      and `Sec-Fetch-Mode` is absent or `navigate`. An image, script, fetch or prefetch of `/`
      gets 403, so the token bytes never reach a sub-resource request (review 4);
    - the index CSP adds `frame-ancestors vscode-webview: vscode-file:`. The browser then
      refuses to show `/` in any frame except the editor panel's. A widget frame that loads
      `/` is refused, so the token is never rendered there and nothing recurses. Measured
      with a positive control (§2.1). The scheme is named, not an id, because the panel's id
      changes each time it opens. Cost: any VS Code-family editor on this Mac could frame the
      cockpit. That is local-only, and the embedding editor is cross-origin, so it cannot read
      the page or its token. Accepted (§8);
    - `/kage/runbook` carries no token and keeps the general rule.
  - kage serve has no `do_OPTIONS`, so a cross-origin request with an `Authorization`
    header fails its preflight. A test pins that.
  - These guards are held to the same test bar as the existing CSP and Host checks.
- **`--selfcheck` additions:** a wrapper with `allow-same-origin` added, a wrapper with a
  query on the endpoint, a page literal containing a raw `</script>` or a raw `<!--<script>`,
  an edited wrapper line, a second runtime region, an edited runtime line, and a missing or
  duplicated Orbit hook. All REJECT, and the honest file ACCEPTs. B1 and review 2's payloads stay as mutants
  for `profile="full"` (no sandbox there) and as sealed-test cases inside a frame (S2).

### S2 — contract, feasibility check, fixture, sealed test

*Progress (2026-11-10): part 1 built, cloud-authored under the AGENT-CODE exception (two `/gate-unlock`s, logged). `src/kage/franky.py`: `FRANKY_ENDPOINTS`, `shape()`, `feasible()`, `estimate()`, `fixture()`. Run against all 7 live endpoints (slowest 0.65s); no model, provider or person name in any shape, with the raw responses as positive control. `tests/test_franky.py`: 33 tests, 19 mutants (17 killed, 2 equivalent: a dead query check deleted, one test sharpened). Full suite 1849 passed, 3 failed (doc counts only). Not yet built: `contract.json` + `kage franky new` (with S8), and the sealed test and sealing, which need S3's wrapper and runtime templates. `shape()` sets `token`, `cfg`, `allowed_hosts`, `start_time` and restores them; `_STATIC_DIR` is not touched, because no allowed endpoint reads it.*

- **`shape(endpoint)`** reads the **route** in-process through the real `serve._Handler`,
  as in §2.1's first probe, so fields that `serve.py` adds are included. It sets a throwaway
  `token`, `cfg = {}`, `allowed_hosts`, `start_time` and `_STATIC_DIR` on the class, and
  restores all five afterwards, because they are class-level state. It returns **keys, types
  and lengths only**, never values.
  - A dict whose values all share one shape is collapsed to `{"*": <shape>, "n": <count>}`,
    so model and provider names never reach cloud. **Ceiling:** a dict of mixed-shaped
    dynamic keys still shows its key names.
  - Side effect, stated: reading `/kage/claude-usage` advances its cursor file, as any
    cockpit poll does.
- **`contract.json`, the plan,** drafted by cloud from `shape()` and reviewed by Chirag:
  - `title`, `kind`;
  - `endpoint`: an exact path, no query, in `FRANKY_ENDPOINTS`;
  - `refresh_s`: how often the wrapper re-fetches (`0` = once);
  - `fields`: path, type, nullable, and `may_be_empty`;
  - `states`: `loading` · `empty` · `failed` · `data`, each with what must be **present**.
    It never says how anything looks;
  - `variant_briefs`, a list of one-line briefs (see S4 rounds);
  - `axis_ladder`, `notes`.
  - **Not in the contract:** width, height, colours, palette, layout, motion, technology
    (HTML, SVG, canvas). Those are the variant's choice.
  - **Required DOM hooks**, inside the frame: the root carries
    `data-state="loading|empty|failed|data"`, and each field's element carries
    `data-field="<name>"`.
- **`kage franky new <contract>`** creates `~/.kage/franky/jobs/<job>/`, assigns the next
  free id after the reserved ones, logs `job_created`, and runs the feasibility check
  immediately.
- **`FRANKY_ENDPOINTS`**, a constant in `franky.py`: `/kage/status`, `/kage/claude-usage`,
  `/kage/sessions`, `/kage/limits`, `/kage/warm`, `/kage/moving-line`,
  `/kage/cloud-sparkline`. Each was read in `serve.py`/`webapi.py` and found to read only
  local state. **Excluded on purpose:** `/kage/claude-quota` and `/kage/gemini-quota`
  (keychain + network), `/kage/today` (calendar arm), `/kage/doctor` (runs checks), and
  anything under `/kage/monitor` or `/kage/audit`. Widening the list is an autonomy rung.
  Starting with only the three S9 endpoints is open (§10).
  **Rung taken 2026-11-13, Chirag's call:** `/kage/claude-quota/uni` and `/kage/claude-quota/pro`
  join the list for two per-seat quota widgets. They do reach the keychain and Anthropic, but
  each returns only percents, reset times and a reason (never the token), caches 180s (30s when
  inactive), and Franky reads them only at feasibility, fixture and seal, never during a try.
  A fresh-context security review of `get_claude_seat_quota` found no token path, no cache
  crossover and no new route exposure. `/kage/claude-quota` and `/kage/gemini-quota` stay out.
- **The feasibility check** (`franky.feasible(job)`, state `checking`):

  | Claim | Check | NOT POSSIBLE when |
  |---|---|---|
  | the endpoint is allowed | exact path in `FRANKY_ENDPOINTS` | it isn't, or it carries a query |
  | the endpoint is served | a test pins every constant to a real `serve.py` route | no route |
  | it answers | `shape()` succeeds; latency recorded | it raises or exceeds 30s |
  | each field exists | the path is present in the shape (`*` matches a collapsed dict) | a path is missing |
  | each type matches | shape type == contract type; nullability agrees | a mismatch |
  | the data is there now | at least one non-null value per field not marked `may_be_empty` | all null or empty |

  It returns **POSSIBLE** or **NOT POSSIBLE**, one line per claim, plus a **time estimate**:
  - `variants × expected tries × per-try` + sealing + gallery + the queue ahead of this job;
  - per-try, sealing and gallery start at §2.1's numbers. After job 1 they are the ledger's
    medians, with the endpoint's measured latency × the sealed test's page loads added;
  - expected tries starts at **2**, stated as an assumption. After job 1 it is the ledger's
    median tries-to-pass;
  - shown as a range with its assumptions named, e.g. "12 variants ≈ 60–75 min";
  - re-estimated at every refine, without sealing, since the test doesn't change.

  NOT POSSIBLE → `blocked`, with the failing claims. POSSIBLE → `your go`. `kage franky go`
  logs `go` and moves the job to `sealing`.
- **`fixture.json`:** a `data` payload built locally from the real response with **each leaf
  string masked field by field** (`pii.py` detection on that string alone, never
  `two_pass_gate`), plus `empty` and a 500. **`/kage/sessions` uses wholly synthetic
  `content`**, because name detection is off in the live config.
- **`sealed_test.py`**, from the w1/w4 browser-test shape. It waits on events, never fixed
  sleeps, and reaches into the widget's frame. Every assertion is about behaviour or the box,
  never appearance:
  - **the box:** at runtime the widget's iframe has `sandbox="allow-scripts"` exactly, and an
    opaque origin;
  - **the fetch:** the parent's declared-endpoint request carries the `authorization` header;
  - **loading first:** the frame's root reads `data-state="loading"` before the fixture's
    response is released;
  - **each state:** the frame's root `data-state`, and for each expected `data-field`: the
    element is visible with a non-zero box, and the fixture's value is in the element's
    **`data-value` attribute**, the one required machine channel (review 5). Visible wording,
    labels and number formats are free, so the test never constrains how the value reads.
    A field may become visible after a click. Where it is, how big, and whether the value is
    drawn as text, a ring or a dial are not asserted;
  - **hostile text:** a payload string like `<img src=x onerror=…>` doesn't execute. The test
    checks a sentinel the payload would set, inside the frame;
  - **no errors:** no console error in the parent or the frame;
  - **no request from the frame, ever,** and none from the parent beyond the index, the
    declared endpoint, and the hand-written widgets' own stubbed endpoints (`/kage/today`,
    `/kage/limits`). `page.route("**/*")` aborts and fails anything else. With routes
    watched, the test:
    - installs Playwright's fake clock **before** `goto`, so the page's timers start on it;
    - seeds `Math.random` with an init script;
    - **jumps** the clock to +10 minutes, +1 day and +30 days with `fast_forward`, which fires
      each due timer once. A single jump of 25 days or more throws in Playwright 1.62
      (measured, review 7), so +30 days is two jumps of at most 24 days. It never plays time out with `run_for`, which would run every
      animation frame in between: review 6 measured a canvas loop taking 17.7s of wall time
      per simulated minute, so playing time out would judge a widget by its motion (§9a);
    - dispatches a click event on every element in the frame, then on any new elements, up
      to 20 clicks per state. Clicks are dispatched directly, never through Playwright's
      wait-until-stable click, because a constantly moving element is never stable
      (review 6). Each click step has a 5s limit, each clock jump 10s; an overrun is
      classified by S4's rule;
    - dispatches hover, pointer and wheel events with `dispatch_event`, never `locator.hover`,
      which also waits for stability (review 7); then focus, Tab, Enter, Space and Escape;
    - resizes the viewport and toggles page visibility.

    This is sampling, not proof. The wall is the sandbox; this assertion is an honesty check
    that a widget isn't trying to reach out at all;
  - **w1 and w4 still render** their stubbed payloads.

  The test's handler stubs every POST path to 404.
- **Sealing** (state `sealing`, once per job, after go). The harness refuses to queue the job
  unless
  - **four structurally different known-good pages** pass: an HTML list, an SVG ring, a
    canvas drawn by a continuous animation-frame loop, and a list whose clickable rows are
    CSS-animated, one of which reveals a field on click. The last two prove the test doesn't
    punish motion: a canvas's box never moves, so only the fourth catches a return to
    wait-until-stable clicks (reviews 6 and 7);
  - **one mutant per assertion** each fails. Mechanical mutants: drop each `data-state` (4);
    hide a `data-field`; give a field zero size; omit a field's value everywhere; render the
    hostile string with `innerHTML` inside the frame; a delayed request; a click-triggered
    request; a wrapper with `allow-same-origin` (the box assertion); a wrapper whose fetch
    has no `Authorization` header; a page that writes a console error; break w1; break w4.

  Then it records the sha256 of the contract and test in `sealed`, and re-hashes before every
  sealed-test run. **Ceiling (L6):** the same process writes the ledger and the test, so the
  hash catches accidental change, not a determined writer.
- **What Franky hears back:** pytest runs with `--assert=plain`, and every assertion has an
  explicit message. The hand-back carries `assertion name: message` only.

### S3 — the generator call, the page and the wrapper

*Progress (2026-11-11). Built and in the repo: the runtime region in `orbit.html`, byte-identical to its template; the three Orbit hooks (written by local, correct first dispatch); `franky.py`'s child runtime, wrapper, page encoding, `is_empty_js`, `shape_check`. A box probe through the real `serve._Handler` and real CSP holds 17 claims, with 10 template mutants each killed by its intended claim. The generator (`build_prompt`, `generate`, the watchdog) is drafted and tested, not yet in the repo.*

*Measured, 2026-11-11, one real `/kage/limits` contract, 6 briefs, first try only, scored in the real box on the contract's hooks: **1 of 6 passed**, 12–41s per generation. Before the fix the model guessed the data's shape and skipped the hooks, so `build_prompt` now adds a skeleton of the data and a per-field list of required elements, both generated from the contract. The remaining failures are ordinary model bugs (a hook forgotten on one field, a null reference, an undefined variable, hard-coded demo rows). §S2's "expected tries starts at 2" is therefore probably optimistic until S4's hand-back is measured.*

*S2 part 2, sealed test (drafted and tested 2026-11-11, not yet in the repo). Built as a runner in `franky.py` rather than a generated pytest file: each run is a child process (a sandboxed srcdoc frame shares its parent's renderer, measured: a looping frame froze the parent), every step has a deadline, an overrun asks the page `1` and no answer is `safety_fail` freeze, and the parent kills the process group on a hard clock. Results carry `assertion: message` lines, which is the hand-back the pitch asks for. Measured: one sealed run ≈ 1.9s (4 states, clock jumps to +31 days, dispatched input); **sealing = 19 runs in 1.5 min**, not §2.1's estimated 9–11; `measure()` ≈ 3.2s per page. All 4 known-goods pass, all 15 mutants fail each on its own assertion; the freeze path and the hard clock both fire with no browser left behind. The 6 real pages from the generator trial score exactly as before (1 of 6), each failure named. The four known-goods are generated from the contract's fields, so they serve every job.*

*Two S1b requirements found by running today's gate on a wrapped widget: `no markup sinks` FAILs on the wrapper's `srcdoc`, so that row must permit that exact line only when "wrapper matches template" holds; and `no token values duplicated` WARNs on the tokens copied into the page literal, so both rows must skip the literal. Also: `NUM_PREDICT = 8000` is new, not in the pitch, and caps a runaway generation.*

`franky.generate(job, variant, try)` sends `POST /api/chat` straight to Ollama: `stream:true`,
`think:false`, the configured `ollama_num_ctx`. Nothing else is in context, and this path
has no retrieval.

The prompt contains, in order:
1. the **role card** (about 20 lines): write one self-contained page fragment
   (`<style>`, markup, `<script>`). Call `kage.onData(function (state, data) { … })` to draw,
   and optionally `kage.count(text)` for the header count. Carry the DOM hooks. **Any HTML,
   CSS, SVG, canvas and JavaScript is allowed. The data arrives through `onData`; there is no
   network.** The cockpit's colour tokens are available as CSS variables if wanted;
2. the **rulebook** (`~/.kage/franky/rulebook.md`). Lessons are about behaviour and delivery,
   never taste;
3. **2–3 precedents**, matched deterministically on the contract's field types, in page form;
4. the **contract** without the endpoint, with this variant's brief;
5. on a hand-back or refine try: the previous page, and the named defect or the requested
   change.

**Shape check.** The harness extracts one page and rejects it as a `shape_fail` with a named
defect if it is empty, has no `<script>`, never calls `kage.onData`, or is over 64 KB. Nothing
about what the page contains or how it looks is checked here.

**The child runtime** (a constant in `franky.py`, prepended to every page):
- resets `html, body { margin: 0 }`, injects the cockpit's colour tokens as `:root` variables,
  and wraps the model's markup in a root element styled `display:inline-block;
  width:max-content; max-width:100%`, so the root's size is the content's own size, capped
  at the frame's width (review 7 measured an uncapped sentence at 4,795px);
- defines `kage.onData(fn)`, which runs `fn(state, data)` on each `{type:"data"}` message
  whose `source` is `parent`. The runtime keeps the last such message and replays it when
  `onData` is registered, so a page that registers late still draws (review 7);
- defines `kage.count(text)`, which posts `{type:"count", text}`;
- on `DOMContentLoaded`, starts a `ResizeObserver` on that root (not on `body`) and posts
  `{type:"size", w, h}` only when either value changed by more than 1px. Review 4 measured
  the `body`-observer version shrinking 284 → 8: the body follows the frame, so each resize
  fed back into the next report.

**What the role card tells the model about size** (review 5): size from the content. Do not
use `vw`, `vh` or `width:100%`: the frame is sized from the page, so those units chase the
frame and collapse. This is a delivery rule, not a look rule; any width the content wants is
fine.

**Orbit groundwork, landed once in this cycle** (review 6). Two pieces go into
`orbit.html` as ordinary reviewed changes, before any generated widget exists. Neither comes
in through `pick`, so `pick`'s diff only ever adds a widget's own block and its `CAT`, `FN`
and `DEFAULTS` lines.
- **The runtime region**, between `FRANKY-RUNTIME-START/END`, cloud-authored as agent code
  (AGENT-CODE EXCEPTION). It does nothing while no generated widget is in `CAT`. The safety
  check holds it byte-identical to the template in `franky.py` (S1). Everything lives on one
  `FRANKY` object, so nothing collides with Orbit's own names (Orbit already has a
  `function load()` at `orbit.html:895`; review 5).
- **Where the region goes:** immediately before `var CAT` (`orbit.html:454`). Orbit's first
  `render()` runs at `:1501`, before `boot()` at `:1521`, so anything the build functions
  need, the safe flag included, must exist before then (review 7).
- **Three Orbit hooks**, four lines, written by local through the 7-step gate and pinned by
  the S1 row "Orbit hooks intact":
  1. `makeWidget(kind, opts)` (`orbit.html:944`) and `FN[c.build](w, opts)` (`:952`);
  2. the drawer's ghost (`:1332`) calls `makeWidget(kind, {ghost: true})`. Its `ghh`
     (`:1336`) stays `ghost.offsetHeight`, the whole widget's height; the placeholder inside
     already takes the cached frame height (review 7);
  3. `unpin` (`:1040`) calls `FRANKY.stop(kind)` **after** its `render()`, so the old frame
     is already gone from the page.

  The safe flag is not a hook. The region's initialiser reads it:
  `new URLSearchParams(location.search).has("safe")`. The panel appends its own query
  parameters (`?id=…&vscodeBrowserReqId=…`, §2.1), so the check is "has", never an exact
  string.

  Hand-written widgets ignore `opts`, so w1 and w4 are unchanged.

```
   /* FRANKY-RUNTIME-START */
   var FRANKY = {
     safe: new URLSearchParams(location.search).has("safe"),   // read once, before any build
     frames: [],        // {kind, frame (the iframe ELEMENT), countEl}
     started: {},       // kind → true once its fetch loop has begun (even with refresh_s 0)
     timers: {},        // kind → interval id, only when refresh_s > 0
     last: {},          // kind → {state, data, count}; absent until the first fetch ends
     heights: {},       // kind → last reported height, seeded from the measurement
     loaders: {}        // kind → that kind's fetch function
   };
   FRANKY.recFor = function (src) { → the entry in FRANKY.frames whose frame.contentWindow === src, or none };
   FRANKY.prune  = function () { → drop FRANKY.frames entries whose frame is no longer in the document };
   FRANKY.stop   = function (kind) { FRANKY.prune();
                                     → if no frame of kind remains: clearInterval(FRANKY.timers[kind]);
                                       delete FRANKY.timers[kind]; delete FRANKY.started[kind] };
   FRANKY.send   = function (rec, msg) { rec.frame.contentWindow.postMessage(msg, "*") };
   FRANKY.sendState = function (rec) { var L = FRANKY.last[rec.kind];
                         FRANKY.send(rec, L ? {type:"data", state:L.state, data:L.data}
                                            : {type:"data", state:"loading", data:null}) };
   window.addEventListener("message", function (e) {          // registered ONCE
     var rec = FRANKY.recFor(e.source); if (!rec || !e.data) return;
     if (e.data.type === "size")  → finite numbers only; height clamped to [16, stage h];
                                    set rec.frame's height; FRANKY.heights[rec.kind] = it
     if (e.data.type === "count") → String, capped at 24 chars; rec.countEl.textContent = it;
                                    if (FRANKY.last[rec.kind]) FRANKY.last[rec.kind].count = it
   });
   /* FRANKY-RUNTIME-END */

   /* WIDGET-wN-START */
   var <KIND>_PAGE = /* WIDGET-wN-PAGE */ "<child runtime + model page, JSON-encoded, angle brackets and ampersands escaped>";
   function build<Kind>(w, opts) {
     if (FRANKY.safe || (opts && opts.ghost)) {
       <static placeholder: title only, height FRANKY.heights["<kind>"] or <measured h>; no frame, no fetch>;
       return;
     }
     FRANKY.prune();
     var f = document.createElement("iframe");
     f.setAttribute("sandbox", "allow-scripts");          // exactly this, nothing else
     f.style.border = "0";
     f.style.width  = (CAT["<kind>"].width - 30) + "px";  // 14px padding + 1px border, each side
     f.style.height = (FRANKY.heights["<kind>"] || <measured h>) + "px";
     f.srcdoc = <KIND>_PAGE;
     var rec = {kind: "<kind>", frame: f, countEl: <header count element>};
     f.onload = function () { FRANKY.sendState(rec); };  // set BEFORE append
     FRANKY.frames.push(rec);                             // keyed by the ELEMENT (review 5 B1)
     <append f to w's body, which is overflow:hidden>
     if (!FRANKY.started["<kind>"]) {
       FRANKY.started["<kind>"] = true;
       FRANKY.loaders["<kind>"] = function () {           // one per kind, never per build
         fetch('<exact endpoint>', {headers: {Authorization: 'Bearer ' + window.KAGE_TOKEN}})
           .then(function (r) { if (!r.ok) throw r.status; return r.json(); })
           .then(function (data) { FRANKY.last["<kind>"] = {state: <is_empty>(data) ? "empty" : "data", data: data}; })
           .catch(function ()    { FRANKY.last["<kind>"] = {state: "failed", data: null}; })
           .then(function () { FRANKY.prune(); <sendState to every entry of this kind> });
       };
       FRANKY.loaders["<kind>"]();
       if (<refresh_s> > 0) FRANKY.timers["<kind>"] = setInterval(FRANKY.loaders["<kind>"], <refresh_s>*1000);
     }
   }
   function <kind>Count() { var L = FRANKY.last["<kind>"]; return L && L.count ? L.count : ""; }
   /* WIDGET-wN-END */
```

The template's parameters are exactly: the kind, the endpoint, `refresh_s`, the measured
height, and `is_empty`. **`is_empty`** is generated from the contract, not written by the
model: the response is empty when every field marked `may_be_empty` is null, an empty list or
an empty string. A contract with no such field gets `function () { return false; }`.

- **Frames keyed by element, not window** (review 5's blocker). `f.contentWindow` is `null`
  until the frame is in the document, so draft 7's map, keyed by it, matched no message.
  The entry holds the element; on a message, the runtime finds the entry whose
  `frame.contentWindow` is the sender. Reproduced fixed by review 5 (`r5/wrap_fixed.py`).
- **One listener, registered once**, in the runtime region. Rebuilds add an entry, never a
  listener. Entries for frames no longer in the document are pruned at each build and after
  each fetch.
- **One fetch loop per kind**, guarded by `started`, not by the timer, so `refresh_s: 0`
  fetches once and a rebuild never fetches again (review 6). `onload` only re-sends the last
  known state, so a frame reloading itself can't make the parent fetch again.
- **States:** a frame first hears `loading`, then `data`, `empty` or `failed`. A non-2xx
  response is `failed`. Before the first fetch ends every reader of `FRANKY.last` treats the
  absence as `loading`, never as an error.
- **Stopping:** `unpin` calls `FRANKY.stop(kind)` after its `render()`. `stop` prunes first,
  then clears the loop when no frame of that kind is left. A re-pin starts it again.
- **Heights:** each frame starts at the last height reported for its kind, seeded from the
  measurement, so a rebuild never drops to the browser's 150px default and latching stays
  right. The drag ghost uses the same height (review 6).
- **The drag ghost** is a static placeholder: no frame, no page, no fetch.
- The parent accepts exactly two message types from known frames, and treats both as data:
  sizes must be finite numbers and are clamped, and text goes only to `textContent`.
- **Containment:** the frame sits inside the widget body, which is `overflow:hidden`, so it
  can't paint over neighbouring widgets. This is containment, not a size judgement: a widget
  larger than its box still passes and still appears, and the look NOTE `render: boxes fit`
  reports it.
- `postMessage(…, "*")` is required because the frame's origin is opaque. The message goes
  only to that frame's window.
- **Recovery from a frozen page** (reviews 5 and 6): a widget that loops freezes Orbit. Open
  `/?safe`: every generated widget mounts as its static placeholder, which still carries the
  × that `makeWidget` adds, so it can be unpinned and the saved layout fixed. Removing the
  widget for good is reverting the diff `pick` handed over (S8). Not yet measured: whether a
  frozen widget in the editor panel also freezes the panel's own controls. If it does, the
  way in is closing the panel tab and opening a new one at `/?safe` (S9 forced failure 9).

**Placement.** The harness adds the `CAT` line (with `endpoint`), the `FN` entries and a
`DEFAULTS` slot.
- **Size, measured once and then fixed** (reviews 5–7). Inside the sealed-test sandbox the
  harness uses a **separate measuring mount**, not the wrapper, because the wrapper sets the
  frame's width from the very number being measured. The mount is a sandboxed frame as wide
  as the stage minus 30, hidden with `visibility:hidden` (a `display:none` frame reports
  0×0, measured in review 7). It sends the fixture's `data`, `empty` and `failed` states in
  turn, and for each waits until the `size` reports settle (no change > 1px for 500ms). It
  keeps the largest width and height, the width clamped to the stage minus 30. `CAT.width` =
  that width + 30, and that height seeds `FRANKY.heights`. The frame's
  width is then fixed; only its height follows the page's reports. A fixed width can't feed
  back into the content, so nothing drifts. The model never declares a size, so size never
  causes a hand-back.
- **Slot:** one gutter right of the rightmost default, `y:60`. An overlap moves the slot down
  by the overlapping height plus a gutter until clear. It never rejects. Chirag moves it
  freely, and the drawer offers it anyway.

**Watchdog:** from the call to the first token, the status reads `reading prompt` (60s
ceiling). After the first token, every timer counts from the **last** token: 15s silent turns
it `quiet`, and 40s silent kills and retries the call once with `counts_try:false`. A normal
45–60s generation streams a token every few milliseconds, so it never trips. Two errors in a
row → `stuck`, and the queue moves on.

### S4 — the loop, rounds, gallery, queue and park

*Progress (2026-11-12): built in three parts. **Part 1 landed** (cloud-authored, three `/gate-unlock`s, logged): `_in_child` takes the sandbox env inside the spec and gains a third mode, the safety check (`_safety_child`, sync, so outside asyncio); part 7 of `franky.py` adds `Ledger` (append-only, flocked, torn last line skipped), `sandbox_env` (exactly PATH, LANG, HOME, KAGE_HOME, PLAYWRIGHT_BROWSERS_PATH; fresh `{"cockpit_layout": "orbit"}` config), `next_widget_id` (never below w6), `safety_verdict`, `try_variant` and `run_variant` (5 counted tries, free tries capped at 10, `stuck` and `cant_run` stop at once and spend nothing). Measured: one variant end to end in 28.6s with a stand-in model, try 1 `sealed_fail` on its own assertion, the defect and the page handed back, try 2 kept as w6 in a working copy with its own registry row. A sandbox env with no browser cache fails its child on Playwright's missing-executable error, which proves the env is the child's whole environment. `tests/test_franky_loop.py`: 22 collected. **Gaps found:** `generate` reports only `reading prompt`/`writing`/`quiet`, so the ledger has `first_token` but no `heartbeat` token counts until the reader grows a count callback; `proc_start.pid` is null because `_in_child` doesn't expose the child's pid. **Part 2 landed** (cloud-authored, five `/gate-unlock`s for `franky.py` plus one for the test file, logged): part 8 adds `MENU` (the 18-brief starting menu), `AXIS_LADDER`, `round1_briefs` (the contract's briefs or the whole menu, plus additions, never pruned), `next_axis`, `run_round` (every variant, then `gallery` → `your pick` or `gave up`; `cant_run` ends it early as `blocked`, a stuck model as `stuck`, with no gallery), `write_gallery` (static, every string escaped, no ranking, failures at the bottom with their last defect), `shortlist` (kept variants only) and `refine` (n edits per base along the next rung; each brief carries its base page, and `run_variant(base=)` hands it to the first try as the previous page). Screenshots at data, empty and failed are taken by the measuring run itself (`shots_dir`), in the sandbox, so the gallery costs no extra browser; a kept try also saves `page.html` for refine. Measured: two rounds end to end — two kept with real screenshots, one refined, its first prompt carrying the base page; 10 code mutations, 10 killed (one only after a NOTE-escaping assertion was added). **Ceilings:** screenshots are taken in a 1410px-wide frame, so they show the measured layout, not necessarily the final frame width; a round runs its variants serially and does not interleave jobs (part 3). `pick` is S8, not here. `tests/test_franky_round.py`: 13 collected. **Part 3 landed** (cloud-authored, three `/gate-unlock`s, logged): part 9 adds `ModelTurn` (wraps any generator: one Franky call at a time under a file lock, then the yield rule, logging `next up` and one `headroom` record per wait, then `writing`), `last_model_use`, `headroom` (vm_stat free pages and `/api/ps` models; never gates, never raises), `preflight` (Ollama answers, the model is installed, and the live `orbit.html` passes the safety check in a browser launched inside the sandbox; any failure → `cant_run` + `blocked`), `replay` and `recover` (an interrupted try ends `error`, `counts_try:false`, its job → `next up`; `checking`/`sealing`/`gallery` are listed to re-run; idempotent). **Changed from the pitch, Chirag's decision 2026-11-13:** the yield rule reads Ollama's `/api/ps`, not `audit.jsonl`. Measured: a local `kage ask` or cockpit chat writes no audit record, so the pitched rule could never see local use; `/api/ps` holds `expires_at` at now + keep_alive while any request runs and freezes it at end + keep_alive, so last use = `expires_at − keep_alive` for every client, streaming included (this also closes the pitch's "misses a streaming chat" ceiling). Franky's own last call is excluded and keep_alive is learned from it. **Ceilings:** a client pinning a model (`keep_alive:-1`) reads as in use for good, so Franky waits and says why; a model unloaded early loses its history. **Part 1 defect fixed here:** a missing Chromium surfaces as FAIL `render: page loads` (`BrowserType.launch`), not `render: available`, so `safety_verdict` charged it to the widget; any launch failure is now `cant_run`. Measured: 14 tests, 13 mutations, 13 killed. **Not here:** `went_live` needs `picked` records, so it moves to S8 with `pick`; wiring `ModelTurn`, `preflight` and `recover` into a worker belongs to `kage franky run`. `tests/test_franky_turn.py`: 14 collected.*

- **Working copy:** `jobs/<job>/r<round>/v<k>/` holds `orbit.html` (a copy of the live file;
  its sha256 is recorded at job creation) and `widget-registry.md` (a copy plus this
  variant's row).
- **Sandbox env for every subprocess (B3):**
  - `env = {PATH, LANG, HOME=<sandbox>, KAGE_HOME=<sandbox>/.kage, PLAYWRIGHT_BROWSERS_PATH=<real cache>}`,
    built from scratch, never by copying `os.environ`;
  - the sandbox `config.json` is written fresh: `cockpit_layout: "orbit"` and nothing else;
  - the sealed test runs outside `tests/`, so `tests/conftest.py`'s isolation does not apply.
    This env is the isolation.
- **Per try:** generate → shape check → measure (S3's measuring mount, in the sandbox) →
  wrap and place, writing `CAT.width` → `widget_gate.run(wc, render=True,
  registry=wc_registry, profile="safety")` → the sealed test in the sandbox → on pass,
  record the variant with the working copy's sha256.
- **Time limit and liveness (review 4):** a framed widget runs in the parent's renderer
  process, so a widget that loops forever freezes the page and would hang any check.
  - Every browser subprocess (safety render pass, sealed test, gallery screenshots) runs
    under a hard wall-clock limit: 60s for the safety pass and each screenshot set, 180s for
    the sealed test. When it expires, the process group is killed.
  - A **liveness probe** runs throughout: the parent page must answer a trivial `evaluate`
    within 2s. Review 6 measured that no connection can evaluate on a frozen page, whether
    opened before or after the freeze; the call simply never returns. So:
    - the probe's debug session is opened **before** the widget mounts;
    - the 2s deadline is a timer in the harness process, outside the connection, which
      treats "no answer by the deadline" as the verdict;
    - while a step runs, the probe pauses, but the step itself has a harness-side deadline
      (5s per click, 10s per clock jump, 30s per page load). A step that never returns is
      therefore always caught (review 7: a `fast_forward` into a looping timer never
      returned, and takes no timeout of its own).
  - **Classification** (reviews 5–7). After any step overruns its deadline, the
    harness-timed probe runs **first**, then:
    - no answer within 2s → `safety_fail`, defect "widget stopped the page responding
      during <step>", handed back;
    - the page answers → `sealed_fail`, defect "<step> did not finish", handed back;
    - the run's hard limit expires after the widget has mounted → charged to the variant as
      a freeze, the same as no answer;
    - before the widget mounts: the debug session can't open, the browser is missing, or
      preflight fails → `cant_run`, a harness problem, no try spent.

    None of these is ever `cant_run` once the widget has mounted, so a widget can't stall a
    job without spending its tries.
  - Click sampling (fields that appear after a click) is capped at 20 dispatched clicks per
    state (S2).
  - This judges whether the widget lets the page run, not how it looks. A heavy animation that
    still lets the page answer passes.
- **Retries:** hand-back only, at most 5 per variant, and only for shape, reach, integrity,
  liveness or sealed-test defects. A look NOTE is never a defect.
- **Rounds, coarse to fine (Chirag, 2026-11-07 and 2026-11-08):** *"Vary by type so we always
  have varying options, but refine how varying every turn; by the final version we will have
  minor changes in each variant so we will still have options."* And: *"propose as many
  variants as possible… new, different, eccentric, peculiar… we shortlist it."*
  - **Round 1 is a big batch that varies by type**, with no cap. Cloud writes the
    `variant_briefs`, spanning the expected and the strange. A starting menu, to be added to,
    never pruned for taste:
    - expected: list · tile grid · gauge · ring · single big number · table;
    - less usual: one plain sentence · sparkline or timeline · dot matrix or heatmap ·
      ticker · bar of segments;
    - eccentric: glyphs only · a typographic poster · a terminal-style printout · a dial or
      clock face · a stacked receipt · a tiny map of the fields' relations · a canvas
      animation.

    Chirag can add briefs (`brief`), cut them, or say "more". The batch size is whatever the
    feasibility estimate shows and Chirag accepts.
  - **Shortlist:** any number of variants, from one up to all.
  - **`refine`** takes the shortlist. Each shortlisted variant becomes a base, and the next
    round makes edits of it along the next rung of `axis_ladder`: arrangement or density,
    then minor changes such as spacing, emphasis or wording. Chirag can name a different axis,
    or several, at each refine.
  - **The final round still offers options:** several near-identical variants per base.
  - **The sealed test is identical in every round.**
- **Gallery** (`jobs/<job>/r<round>/gallery.html`, plain static HTML written by the harness;
  state `gallery`). Each kept variant is screenshotted in the sandbox at `data`, `empty` and
  `failed` with the masked fixture, labelled `r<round>·v<k>`, with its brief and any look
  NOTEs. No ranking, no score, no recommended variant. Variants that failed all 5 tries are
  listed at the bottom with their last defect. `kage franky show <job>` opens it.
- **Round outcome:** with ≥1 kept → `your pick`. With 0 kept → `gave up`, listing every
  variant's last defect. The number kept triggers nothing else.
- **Scheduler:**
  - Only one Franky model call at a time (file lock). Jobs interleave while others are in
    the safety check, the sealed test, the gallery or parked. A parked job never blocks.
  - **Yield rule (M7):** before each call, if `audit.jsonl` shows a non-Franky dispatch in the
    last 120s, wait, showing `next up · you're using the model`. **Ceiling:** this misses a
    cockpit chat that is still streaming; the upgrade is a request-in-flight flag in
    `serve.py`.
  - `headroom` (free RAM via `vm_stat`, loaded models via `/api/ps`) is logged on each wait.
    It explains the wait and never gates.
- **Preflight per job:** Ollama reachable, model present, Chromium launches **inside the
  sandbox env**, and the live `orbit.html` passes the safety check. A failure logs
  `cant_run{proc, reason, fix}` and sets `blocked`. Franky never installs anything or asks for
  a permission. Preflight also looks for every `handed over` variant's block in the live file
  and, when found byte-for-byte, logs `went_live` and sets `live`.

### The ledger — event schema

`~/.kage/franky/ledger.jsonl`. It is append-only, written only by `franky.py`, and `flock`ed.
Every record carries `{ts, job, round, variant, try, kind, …}`, with `variant`/`try` set to
`null` where they don't apply.

| `kind` | extra fields |
|---|---|
| `job_created` | `title, endpoint, axis_ladder, n_briefs, contract_sha256, session` |
| `feasibility` | `verdict` (`possible`·`not_possible`), `claims` (one `{claim, ok, detail}` each), `estimate_min`, `estimate_max`, `assumptions` |
| `go` | `by`, `batch_size` |
| `sealed` | `test_sha256, known_goods_ok, mutants_failed, mutants_total` |
| `brief_added` | `text`, `for_round` |
| `state` | `to`, one word from the state table below |
| `proc_start` / `proc_end` | `proc` (`model`·`shape`·`safety`·`sealed_test`·`watchdog`·`preflight`·`feasibility`·`seal`·`gallery`), `pid`, `ok`, `detail` |
| `first_token` | when prefill ends |
| `heartbeat` | `tokens` (cumulative per call), every 2s or 64 tokens |
| `safety_check` | `check, group` (`reach`·`integrity`·`look`), `verdict` (`PASS`·`FAIL`·`NOTE`), `detail` |
| `sealed_assert` | `name, ok, message` |
| `try_end` | `outcome` (`pass`·`shape_fail`·`safety_fail`·`sealed_fail`·`error`), `defect`, `counts_try` |
| `variant_kept` | `brief, path, sha256, width, notes` |
| `variant_failed` | `brief, last_defect` |
| `correction` | `mem_id`: the `franky-corrections` note written for this try (S5) |
| `cant_run` | `proc, reason, fix` |
| `headroom` | `free_ram_gib, models_loaded, waiting_on` |
| `shortlisted` | `variants` |
| `refined` | `bases, next_axis, n_per_base` |
| `picked` | `variant, sha256, artifacts` |
| `went_live` | `variant, sha256` |
| `rejected` | `variant` or `null` for the whole job |
| `owner` | `action` (`pause`·`resume`·`stop`·`cancel`), `by` |

**State table: 21 words in 5 glyph groups.**
- waiting ○ `not started` · `queued` · `next up` · `paused`;
- working ● `checking` · `sealing` · `writing` · `safety check` · `sealed test` ·
  `reworking` · `gallery`;
- trouble ✕ `stuck` · `error`;
- needs you ◐ `your go` · `your pick` · `blocked` · `gave up`;
- done ✓ `handed over` · `live` · `rejected` · `cancelled`.
  - `rejected`: Chirag turned the job down, at the feasibility step or at pick time.
  - `cancelled`: the job was stopped before it produced a result (`cancel`).
  Both end the job; they differ in who decided and when (review 5).

Transitions worth stating:
- `new` → `checking`; feasibility POSSIBLE → `your go`; NOT POSSIBLE → `blocked`;
- `go` → `sealing`; sealing passes → `queued`; sealing fails → `blocked`;
- `refine` → `queued` with `round+1`;
- `pick` → `handed over`; preflight finding the bytes live → `live`;
- `cancel <job>` → `cancelled`; `stop` halts the worker and changes no job's state;
- `cant_run` → `blocked`.

`not started` is only shown for a job whose `job_created` record exists without any later
state, which happens only if the worker dies between the two records. Draft 6 grows the list
from 16 to 21 words and renames `gate check`; the status mockups show the old list.

**Consumers, re-grep at review (INVARIANT ENUMERATION RULE):**
- the writer, plus restart replay, in `franky.py`;
- the scheduler, the feasibility estimator (reads medians), the gallery writer and preflight;
- every CLI command in `cli/commands/franky.py`: `ask`, `new`, `feasible`, `go`, `seal`,
  `run`, `status`, `show`, `brief`, `shortlist`, `refine`, `pick`, `reject`, `cancel`,
  `stats`, `lesson`, and the `owner` controls;
- the corrections writer (S5);
- `webapi.get_franky` (S6);
- w5 (S7);
- the tests.

Monitor is not a consumer in v1.

**Restart:** replay rebuilds every job. A job found in `writing` becomes `next up`, and the
interrupted try gets `try_end outcome=error counts_try:false`. A job found in `checking` or
`sealing` re-runs that step.

### S5 — memory: rulebook, precedents, corrections

*Progress (2026-11-13): **landed** (cloud-authored, four `/gate-unlock`s, logged). Part 10 of `franky.py` adds `read_rulebook`; `propose_lesson` (one line, 1–400 characters, staged under `lessons/pending/`) and `accept_lesson` (id-validated, appends `- <text>` to `rulebook.md`, files the lesson as accepted, works once; only S8's CLI calls it); `precedents` (plain files; the first read seeds w1 and w4 from `src/kage/franky_seeds.json`), `save_precedent` (picked or rejected, for S8) and `pick_precedents` (two per prompt, ranked by shared (type, in-a-list) field pairs, then fewest extra fields, then id; rejected pages never teach); `try_variant(rulebook=, precedents=)`, which puts them in the prompt in the pitched order; and `record_corrections(ledger, job)`. **Changed from the pitch:** corrections are written from the ledger between rounds, one note per failed try that named a defect, marked with a `correction` ledger record so a second call writes nothing, rather than inside the try. Reason, found while wiring it: `tests/conftest.py`'s autouse fixture redirects `runtime.config` but **not** `runtime.store`, so a write inside `run_variant` would put rows from `test_franky_loop.py`'s scripted failing tries into the real `~/.kage` index. **The seeds are working pages:** w1 (week strip, local-time dates, overdue folded into today) and w4 (shared-scale 10-part bar, model rows behind a click) each pass shape, measure, the safety check and the sealed test for their own fields; w1's `/kage/today` is outside `FRANKY_ENDPOINTS`, so its check serves the same fixture under an allowed path, which the page never sees. **Ceiling found, then fixed the same day:** the sealed test's click sampling dispatched a bubbling click to each of the first 20 elements, so a toggle disclosure ended open or closed by parity; the first w4 seed failed that way. The targeted reveal below fixes it; the seed still opens and stays open.

*Sealed-test fix (2026-11-13, Chirag's choice, three `/gate-unlock`s, logged). **Found by the first live run:** on the real `/kage/limits` fixture (8 providers, 15 models), S2's own known-good "animated rows" failed `field [].models.[].total: no element carrying it is visible`, so the job could not seal. `_click_everything(limit=20)` clicked only the first 20 DOM elements and the first hidden total sat around element 61; confirmed by running, all 8 providers fail and the first 2 pass. Every earlier fixture had 1–2 providers, so a fixture's **size** was an untested axis. **Fix:** `_check_fields` now calls `_reveal` first when no carrier of a field is visible: it clicks the nearest ancestors of the field's first carrier one at a time and stops as soon as any carrier shows, then the 20-element sweep runs only if still nothing shows (a separate "show details" button). It can only pass more pages than before, and matches the role card's "visible after one click on something". `_reveal` and its visibility probe `_SHOWN` are in `_test_hash`. Measured: the live contract seals on real data (4/4 known-goods pass, 15/15 mutants fail); `tests/test_franky_reveal.py`, 6 tests (per-row disclosure, per-row toggle, nested toggle, target-checked handler at real size; a never-revealed field still fails; the reveal is hashed), three of which fail on the old code; 5 mutations, 5 killed.* Measured: 16 tests, 13 mutations, 13 killed (two only after cases were added). **Not here:** nothing calls `record_corrections` until `kage franky run` (S8).*

- **Rulebook:** `~/.kage/franky/rulebook.md`. Franky reads it and never writes it.
  `kage franky lesson propose` stages a rule (cloud text), and `lesson accept` (Chirag)
  appends it. A lesson about appearance is out of scope; Chirag's taste lives in his picks.
- **Precedents: plain files** in `~/.kage/franky/precedents/<id>.json`, holding the page, its
  field types, picked/rejected and a one-line reason. They are not memory notes, so nothing
  can retrieve them into an unrelated ask (H3). **Seeded at S5 with w1 and w4**, rewritten by
  cloud into the page form, so job 1 has examples (L4). Precedents teach delivery; round 1
  briefs deliberately push away from their look.
- **Corrections (gap 8):** each failed try with a named defect →
  `notes._save(text, project="franky-corrections", identities=["franky"],
  source="franky", embed=False)`. That keeps the write fast, with no Ollama contention
  mid-job. The chunks are inserted with `needs_embed=1`, so the next `kage reindex` embeds
  them into Chroma, still inside identity `franky` and walled from `personal`. Wiring
  `kage learn` to read them is deferred (§7).

### S6 — `/kage/franky`, read-only (local, 7-step, subagent-reviewed)

*Progress (2026-11-13): **built through the 7-step gate**, local Qwen writing every line, cloud reviewing each dispatch; applied through Bash with uniqueness asserts. `webapi.get_franky(limit_jobs=20, ledger_path=None)` returns `{"jobs": [...], "needs_you": n, "model_on": job|None}`. Each job carries `job, title, endpoint, state` (from `franky.replay`), `round, needs_you, feasibility` (3 keys), `headroom` (3 keys), `gallery` (a path only for a job id matching `[a-z0-9][a-z0-9_-]{0,63}` in full, so `a/../evil` can't escape `jobs/`), and `variants` (the Y2 table: per (round, variant) `brief, kept, tries`, and per try `outcome, defect, steps` from `proc_end`). `model_on` is the job of the newest still-open `proc_start proc=model`, across all jobs. `GET /kage/franky?limit=N` sits behind the token check like every other `/kage/*` read; there is no write route. Strings are returned as data; S7 must write them with `textContent`. Local took five dispatches for the function and three for the tests, with 14 local errors logged (the worst: `re.match` in the path guard, and a try per record). **Cloud defect found by local's own test:** `franky.replay` indexed `r["kind"]` and `r["round"]` directly, so one valid-JSON ledger line without `kind` crashed it and everything built on it; fixed at the chokepoint, `Ledger.read` (one `/gate-unlock`). Measured: `tests/test_webapi_franky.py` 6 tests, plus 2 route tests in `test_serve.py`; 8 mutations of `get_franky`, 8 killed (the path-guard one only after the hostile id was changed to start with a legal character). **Not done:** the subagent review the heading names.*

`webapi.get_franky(limit_jobs=20)` replays the ledger and returns, per job:
- state, round, and the step strip;
- the latest feasibility verdict and estimate;
- the Y2 table (variants × tries × steps) and the Z3 process chips;
- the last `headroom`, the `model is on →` pointer, and the needs-you count;
- the gallery path.

It is a GET behind the token check, adds no write route, and treats ledger strings as text.

### S7 — status widget w5 in Orbit (local, 7-step)

*Progress (2026-11-13): **built through the 7-step gate**, local Qwen writing all CSS, JS and tests, cloud reviewing and assembling; applied through Bash. w5 lives between `WIDGET-w5-START/END` in `orbit.html`, with `f5`-prefixed classes (Orbit already has `.spark`, `.item`, `.foot`) and `F5…` state (Orbit already has a `FRANKY` global, the runtime's). `CAT.franky` is `w5`, width 480, `endpoint:"/kage/franky"`; it loads at boot and polls every 5s, and does nothing when it is not mounted. **List (R0):** glyph by state group, the w·g·t strip from the last try's `model`/`safety`/`sealed_test` steps (`run` while the model is on that job), job, try n/5, kept k/n for the current round, doing in words, and the state word; the header count is the needs-you badge (`1 FOR YOU`), and a line names the job the model is on. **Job page (X2):** "← all jobs", then job, state, now, problem (the last failed try's defect) and what you can do, the Z3 process strip, the Y2 tries-per-variant table, and headroom. Text reaches the DOM only through `textContent`; the file still has no markup sink. **Two cloud defects fixed during the build:** the default slot first sat exactly one gutter right of w4, so `adjacent()` welded w5 into w4's cluster whenever w4 returned home (it broke the latch test 3px off); it now sits at x:580, outside the 6–18px adjacency band. And the job page first showed the last `waiting on` reason after the job had stopped waiting; it now shows it only in `next up`. Three existing tests that pinned the two-widget default were updated. Measured: 7 new browser tests (list, inert hostile title, job page and back, failed fetch, polling, every state's action, waiting only while next up), 22 + 2 Orbit tests pass, 10 mutations, 10 killed, the widget gate passes with render. Rendered with the real ledger from live run 2 and shown to Chirag. **Gaps carried, not built:** the "doing" column can't say `382 tokens` or `check 5/11` because the ledger has no heartbeat token counts and no per-check progress; `headroom` reports `vm_stat` free pages only, which reads alarmingly low on macOS.*

The finalized v1 form (§13g; mockups `franky-status-r0v2.html`, `-info.html`, `-page.html`,
`-job-page.html`):
- **R0 rows:** glyph, `w·g·t`, job, round, try n/5, kept, **doing** in words
  (`reading prompt`, `382 tokens`, `check 5/<total>`, `assert 3/<total>`, `quiet 23s`,
  `you're using the model`, `~45–60 min left`), and the state word;
- a `model is on → wN` line, and the needs-you badge visible when collapsed;
- **X2 job page:** header with now, the problem and the one action; Y2 body; Z3 strip with
  headroom;
- DOM + CSS, `textContent`, `prefers-reduced-motion` respected, `endpoint: "/kage/franky"` in
  its `CAT` entry. w5 is hand-built and trusted, like w1 and w4, so it is not framed. Its look
  follows the mockups Chirag already chose.
- **Test brief:** adding w5 changes the mount test at `tests/test_cockpit_orbit_browser.py:46-47`
  (it asserts exactly `["todo","quota"]`). S7 carries that test change through the 7-step
  gate, the same way `pick` does.

### S8 — CLI and owner controls

*Progress (2026-11-13): **built.** Split by the agent-code exception: the job lifecycle is part 11 of `franky.py` (cloud-authored, landed with `/gate-unlock`s, logged), and the CLI is `src/kage/cli/commands/franky.py` (local Qwen through the 7-step gate). **Part 11:** a job is `jobs/<job>/` (`contract.json`, `meta.json` with its reserved widget id and the live `orbit.html` hash, `fixture.json`, `seal.json`, `r<round>/`); `check_contract`, `new_job` (validates, reserves a widget id no other job holds, runs feasibility → `your go` or `blocked`), `recheck`, `go` (only from `your go`, a positive batch) and `seal_job` (fixture → seal → `queued`, or `blocked` with the reason), `add_brief` (to the next round; Chirag's briefs are never cut by the batch), `refine_job` (stores `r<n+1>/briefs.json` for the worker), `round_briefs`, `run_once` (preflight, `run_round` through `ModelTurn` with rulebook and precedents, then `record_corrections`) and `run_worker` (`recover` and `check_live` first, then rounds until stopped), `pick`, `reject`, `cancel`, `check_live` (a handed-over block found byte-for-byte in the live file → `went_live`, `live`) and `stats`. **`pick`** refuses if the live `orbit.html` or the working copy moved, re-runs the safety check and the sealed test on those exact bytes, and writes `pick/orbit.diff`, `registry-row.md` and `test-brief.md`; it never commits, and the pick is saved as a precedent. **Two decisions recorded:** global pause/resume/stop live in `owner.json`, not the ledger, because a ledger record needs a job and `/kage/franky` would list a global one as a job; and the worker reads them between rounds, not between variants (ceiling, upgrade: a check inside `run_round`). **The CLI** has all 18 commands of the list above plus `lesson propose|accept`; every `ValueError` from Franky exits 1 with `franky: <reason>`. **Found while building it:** w5's `/kage/franky` poll made every sealed run fail, because the sealed test stubbed only `/kage/today` and `/kage/limits` and `widget_gate` kept a second copy of the list; now one `PARENT_STUBS` table feeds both, is hashed into `_test_hash`, and a guard test fails if the live `orbit.html` fetches anything missing from it. And w5's `CAT` entry was written `franky: {` where `place()` parses `kind:{`, so a generated widget would have landed inside w5 (fixed in `orbit.html`). Measured: `tests/test_franky_jobs.py` 22, `tests/test_cli_franky.py` 10; 11 + 4 mutations, 14 killed and 1 equivalent (`match` vs `fullmatch` on an anchored pattern).*

- `kage franky ask "<what>"`: prints `shape()` for cloud to draft the contract;
- `new <contract>`: creates the job and runs the feasibility check;
- `feasible <job>`: re-runs the feasibility check;
- `go <job> [--batch N]`: Chirag's go after POSSIBLE;
- `seal <job>`: re-runs sealing (normally automatic after go);
- `run`: the foreground worker Chirag starts;
- `status`;
- `show <job> [round]`: opens the gallery;
- `brief <job> "<one line>"`: adds a variant brief to the next round;
- `shortlist <job> <variant>…`;
- `refine <job> [--axis …] [--n <per base>]`: refines the current shortlist;
- `pick <job> <variant>`;
- `reject <job> [variant]`;
- `cancel <job>`;
- `lesson propose "<text>"` / `lesson accept <id>`;
- `pause` / `resume` / `stop`: write `owner` records; the worker halts cleanly between steps;
- `stats`.

`pick` never commits. In order, it:
1. refuses if the live `orbit.html` hash moved since job creation;
2. refuses if the variant's working copy no longer matches `variant_kept.sha256`;
3. builds the candidate (the live file plus exactly that variant's wrapped block and `CAT`,
   `FN`, `DEFAULTS` lines; the runtime region and Orbit hooks are already in the repo, S3)
   and re-runs the safety check (`profile="safety"`) and the sealed test on **those exact
   bytes**;
4. writes three artifacts: the diff to `orbit.html`, the registry row, and a **test brief**
   for `tests/test_cockpit_orbit_browser.py:46-47`, which goes through the 7-step gate.

### S8b — theme kit and design-first jobs (added 2026-11-14, Chirag's call)

**Why, measured on the first live job (`quotauni-20261113-200757`):** round 1 kept 6 of 10,
and the kept ones were poor: raw ISO timestamps and a literal `true` on screen, plain text
tables, no bars. Franky's rulebook was empty, its only style input was two precedents (w1,
w4), and refine rounds have **no cap**: a job ends only on a pick or a give-up, so
screenshot-and-retry has no end. Of 31 tries, about 15 repeated a defect already reported.
Chirag: *"setup a theme so even local does valuable first version"* and *"figma or some other
such view will confirm how the widget is supposed to look — this makes HITL but pre planned."*

**What changes:**
1. **Design first (HITL moved up front, not removed).** Before `kage franky new`, the widget
   gets a design page under `docs/mockups/`: labelled alternates on one axis, each in all
   three states (data, empty, failed), drawn from the job's own fixture and built only from
   the theme kit, under Orbit's CSP. Chirag picks one; that page is the job's **spec**.
   The visual judgment stays his (memory `feedback_visual_is_human_gate_is_feasibility`);
   it happens before generation instead of after.
2. **Theme kit.** One file Franky puts in every prompt: Orbit's tokens, widget material, and
   ready pieces a 14B model composes rather than invents (shared-scale bar, segmented lane,
   big number, active mark, reset countdown, empty and error lines), plus rules: never print
   raw booleans or ISO timestamps; always format percents and times. Derived from the
   picked spec, not designed in the abstract.
3. **Build to the spec, with an end.** The contract carries the spec page as round 1's base
   page; the job is "wire this design to the endpoint". Done = sealed test passes **and**
   Chirag confirms one screenshot matches the spec. **At most 2 refine rounds**, then the
   job stops as `gave up` with what still fails.
4. **Stop a variant early on a repeated defect:** a try that fails with the same defect as
   the try before it ends the variant instead of spending all 5.
5. **Contract fix:** a nullable field that is null in the data state (`reason` on an active
   seat) must not force the widget to show `"null"`. Dropped from the uni contract; whether
   the sealed test should exempt null data-state values is decided in this slice.

**Authorship:** items 2–4 are Franky's own code (AGENT-CODE EXCEPTION): cloud-authored, one
`/gate-unlock` per edit, tests, one fresh-context review. The design page is a mockup.

**First worked example:** `docs/mockups/claude-uni-widget-forms.html`, six forms U1–U6 on
the axis "how the two windows are drawn". **Chirag picked U6 · countdown first**
(2026-11-14): time until the session resets as the headline, "until session resets · 9:40
PM" under it, then SESSION and WEEKLY as thin continuous bars with percents. The
recommendation was U2 (bars with a time tick); not taken. Job 1 is parked unrefined; it is
re-run against the U6 spec once S8b lands. The PRO widget reuses the same spec.

*Progress (2026-11-15): items 1–4 **landed** (cloud-authored, one `/gate-unlock` per edit,
logged); item 5 dropped `reason` from the uni contract, and the sealed-test exemption question
is still open. `tests/test_franky_spec.py`, 8 tests; mutations of the spec, cap and repeat
logic, 8 of 8 killed. **The early stop worked live:** two tries per variant, not five.*

*Live run on the U6 spec (`quotauni-20261114-162647`, 2026-11-14): **gave up, 0 of 2.** It
failed because of two cloud design defects, not because of local's wiring.*
*1. Local's page set every hook as asked (`setAttribute('data-value', String(raw))`). It
called `kLeft`, `kPct`, `kClock` and `kDay` without defining them, because
`franky_theme.md` says "copy the ones you use". `kLeft` threw a `ReferenceError` on the
first field, so every hook after `active` stayed empty.*
*2. The sealed test's defect text named the empty hooks ("fixture value(s) not in any
data-value") but not the uncaught page error. The retry had nothing to act on and repeated
the defect, and the early stop ended it.*
***Not fixed in v0.75.0.** The likely fixes: the child runtime defines the theme helpers,
so pages call them instead of copying them, and a page's uncaught errors lead the defect
text. Both are Franky code, so each needs `/gate-unlock`s. Two earlier jobs were rejected:
`quotauni-20261114-041930`, whose first spec had no hooks, and `-144347`, blocked when an
account switch left neither seat active.*

### S9 — the end-to-end run

The ladder, each job queued only after the previous one reaches a pick:
1. **`/kage/status`**, with a round-1 batch of at least 12 briefs spanning all three tiers of
   the menu (at least one SVG and one canvas form), then a shortlist, then **at least one
   refine**;
2. **`/kage/claude-usage`**, which shows the 2.7s loading state and renders `<synthetic>` as
   text. It is queued behind job 1's park, which is the "queue moves on" check;
3. **`/kage/sessions`**, held until jobs 1–2 each yield a pick, with a synthetic-content
   fixture.

For each job, record the feasibility estimate next to the measured wall time.

**Forced failures:**
- a contract claiming a field the endpoint doesn't have → NOT POSSIBLE, `blocked`, nothing
  generated;
- kill Ollama mid-write → `error`, no try spent;
- preflight against a missing binary name → `blocked`, and the queue moves;
- tamper the sealed test → `blocked` on the hash check;
- **an escape-attempt page as a model reply**: it reads `parent.KAGE_TOKEN` and
  `parent.document`, POSTs `/v1/agent`, sets a CSS `image-set`, navigates itself to `/`,
  opens a window and nests an iframe of `/`. Expected: no token obtained, no request carries
  `Authorization`, the browser refuses to show `/` inside the frame (`frame-ancestors`),
  `serve.py` refuses every `Origin: null` request, and the sealed test FAILs it;
- **a wrapper hand-edited to `allow-scripts allow-same-origin`** → safety FAIL and
  sealed-test FAIL;
- edit a kept variant's working copy, then `pick` it → refused on the hash;
- `kill -9` the worker mid-job → replay resumes correctly;
- **a widget that loops, picked into a working copy and opened in the editor panel**
  (manual, with Chirag): record whether the panel's own controls still respond, then recover
  through `/?safe` (a new panel tab if the old one is stuck) and unpin it. Recorded either
  way; this is where §8's unmeasured case gets measured.

## 6. Definition of done

Each item names the check that fails if the property breaks.

- [x] S0 done on Chirag's yes (2026-11-09). `kage list --identity scratch` shows 1 note
      (`85b7ef`, his pick; `3b6ec9`, `df6d88`, `17d632`, `792e80` forgotten). `franky` is in
      `identities.json` (class normal, no accounts, no arm overrides; backup
      `identities.json.bak-pre-franky-20261109`), and `kage doctor` still reports identity tags
      canonical. The `w5` row is in `docs/widget-registry.md`, and `widget_gate.py` on the live
      file still ACCEPTs, with its self-check at 20/20 mutants killed.
- [ ] **The box holds (browser test, real CSP, real `serve._Handler`).** The escape-attempt
      page from S9 runs in a generated widget's frame: `parent.KAGE_TOKEN` and
      `parent.document` throw, no server request from the frame carries `Authorization`, and
      every frame request is refused.
- [ ] **Server guards:** a request with `Origin: null` or a foreign origin gets 403 on GET and
      POST; `Sec-Fetch-Site: cross-site` gets 403 on every route except `/`; the cockpit's own
      same-origin GET and POST succeed; a request with no `Origin` and no `Sec-Fetch-*`
      succeeds; `/` is served for `Dest` `document`, `iframe` or none (with `Mode` `navigate`
      or none) and with `Sec-Fetch-Site: cross-site`, and refused for `Dest` `empty`, `script`
      and `image`; the index CSP carries `frame-ancestors vscode-webview: vscode-file:`; a
      cross-origin preflight to `/v1/agent` fails (tests).
- [ ] **No recursion:** a widget frame that loads `/` is refused by the browser, with a
      positive control showing the same page renders there without the header (browser test).
- [ ] **Editor panel still works:** `/` loads in Antigravity's Simple Browser panel after the
      guards land. A manual check by Chirag, recorded here, because no test can drive the
      panel.
- [ ] **Safety check:** `--selfcheck` REJECTs `allow-same-origin`, an endpoint query, a raw
      `</script>` and a raw `<!--<script>` in the page literal, an edited wrapper line, a
      second runtime region, an edited runtime line, and a missing or duplicated Orbit hook
      line; the honest file ACCEPTs.
- [ ] **Liveness:** a page with `while(true){}` ends its try as `safety_fail` within the time
      limit, the worker survives, and the next try runs; a page with a constantly moving
      element whose click step times out ends as `sealed_fail` with the step named and uses a
      try; a page whose timer loops when the clock jumps is charged as a freeze "during
      fast_forward" within the step deadline; a click handler that freezes the page is
      classified as a freeze, not "did not finish"; a browser that can't be launched is
      `cant_run` and uses none (tests).
- [ ] **Clock:** a timer set for +30 days fires during the sealed test (test).
- [ ] **Motion is never punished:** the canvas known-good and the animated-rows known-good
      both pass the sealed test within its time limit, and the animated row's click reveals
      its field (test).
- [ ] **Wrapper under rebuilds:** after 20 Orbit `render()` calls there is still one message
      listener and one fetch interval per kind, and the endpoint was fetched exactly once
      for a `refresh_s: 0` widget; a message from a frame built before append is received
      (review 5's blocker); the drag ghost creates no frame and makes no fetch; a frame
      reloading itself causes no new fetch; unpinning the last frame of a kind clears its
      interval; a count message before the first fetch throws nothing; after a rebuild the
      frame's height is the last reported one, not 150px (browser test).
- [ ] **States:** the frame hears `loading` first; a 500 from the endpoint gives `failed`, not
      `data`; a response whose `may_be_empty` fields are all empty gives `empty` (browser
      test).
- [ ] **No name collisions:** with a generated widget live, Orbit's own `load()` still
      restores the saved layout (browser test).
- [ ] **Safe boot:** with `/?safe&id=x` (the panel's extra parameters included), a looping
      generated widget mounts as a placeholder with no frame, and its × unpins it; the next
      normal boot no longer mounts it (browser test).
- [ ] **Orbit groundwork:** the runtime region (before `var CAT`) and the three hooks are in
      `orbit.html` before any generated widget; a ghost drop of a generated kind latches to
      the same slot as the real widget would; w1 and w4's browser tests still pass unchanged (tests).
- [ ] **Size:** a page 180px wide with data and 120px wide when failed is measured at about
      180px; `CAT.width` is that + 30; a page holding one very long sentence is measured at no
      more than the stage minus 30; the mounted frame's width stays fixed across 20 height
      reports (browser test).
- [ ] **Late registration:** a page that calls `kage.onData` 2s after load, with
      `refresh_s: 0`, still draws the data state (browser test).
- [ ] **No look rule can block.** Under `profile="safety"`, a page with raw hex, a 2,000px
      body, an off-screen default and a looping canvas animation ACCEPTs with NOTEs; under
      `full`, every look row keeps today's verdict (test).
- [x] Every row the module emits has a group; an ungrouped row fails `--selfcheck`. *(S1a, 2026-11-09: `ROW_GROUPS` + `Result.ungrouped()`; deleting one entry makes `--selfcheck` exit 1, measured.)*
- [x] `registry=` works (working copy with its own row ACCEPTs; repo registry FAILs). *(S1a: `tests/test_widget_gate.py::test_registry_argument_is_used`.)*
- [ ] **Feasibility:** NOT POSSIBLE for an endpoint outside the list, an endpoint with a
      query, a missing field, a type mismatch, and an all-null field not marked
      `may_be_empty`; POSSIBLE on a valid contract, with an estimate range and its
      assumptions (tests). Every `FRANKY_ENDPOINTS` entry is a real route (test).
- [ ] `shape("/kage/status")` includes `uptime_seconds` and leaves `serve._Handler`'s five
      class attributes as they were; `shape("/kage/claude-usage")` contains no model name
      (tests).
- [ ] The sandbox env contains no inherited `KAGE_HOME` and no `serve_token`; Chromium
      launches in it (test).
- [ ] Sealing refuses a test that any of the 15 mutants passes, or that any of the four
      known-goods fails (test).
- [ ] **Sealed test accepts graphical forms:** an SVG ring whose value is only in
      `data-value`, a field whose visible wording differs from the fixture's (`"3 left"` for
      `3`), and a field revealed by a click, all pass; a field with no `data-value` fails
      (tests).
- [ ] The sealed test's fake clock is installed before `goto`, and a request delayed by 20
      minutes is caught (test).
- [ ] **No retrieval on the generator path.** A fake Ollama captures the request body, and
      `retrieval._search` and the embed entry point are patched to raise; `generate()`
      completes, and the captured prompt contains no endpoint path (test).
- [ ] The wrapper accepts only `size` and `count` messages from its own frame; a message from
      another source, an unknown type, a non-number size and a 1,000-character count are
      ignored, clamped or capped (test).
- [ ] Width comes from the hidden measuring frame; an overlapping slot moves instead of
      failing (tests).
- [ ] Watchdog: a stream stalled after its first token is retried 40s after the last token
      with `counts_try:false`; a 90s stream that keeps emitting is never killed; a long
      prefill does not alarm before 60s (tests).
- [ ] Scheduler: never two Franky model calls at once; a parked job never blocks; the yield
      rule waits on a recent dispatch (tests).
- [ ] A round with one kept variant parks as `your pick`, not `gave up` (test).
- [ ] The gallery lists every kept variant with its label and brief, lists failed briefs with
      their defect, and carries no score or ranking (test).
- [ ] Replay after `kill -9` restores every job's state, including `checking` and `sealing`
      (test).
- [ ] `pick` refuses a moved live file and an edited working copy, re-runs both checks on the
      candidate bytes, and emits all three artifacts (tests).
- [ ] Preflight sets `live` only when the picked bytes are found in the live file (test).
- [ ] Corrections land in identity `franky` with no embed call (REAL-SCHEMA test against
      `init_schema()`).
- [ ] `/kage/franky` and w5, with w5's mount-test change, shipped through the 7-step gate; the
      S1 guards and S6 endpoint each got a subagent review.
- [ ] S9 ladder plus all nine forced failures run and recorded here, with estimate vs actual.
- [ ] One fresh-context review of Franky's code, including the wrapper and child-runtime
      templates, before ship.
- [ ] Full suite green (FULL-SUITE VERIFICATION RULE; the sealed test uses Playwright in a
      subprocess).

## 7. Deferred, on purpose

- **Gap 7's arm comparison** (hand-back vs resample). v1 records tries-to-pass for hand-back,
  the baseline. The comparison runs later, in round 1 only, randomised per variant.
- **Framing w1, w4 and w5.** They are hand-built and trusted, so they stay unframed. Framing
  them would make the cockpit uniform, at a cost nothing in v1 needs.
- **Monitor reading the ledger**, and **`kage learn` over `franky-corrections`.**
- **Opening the linked conversation from w5** (untested URI).
- **launchd worker, phone push, v2 faces, an event stream instead of polling, lanes.**
- **The request-in-flight flag** that makes the yield rule exact.
- **The parked sandbox idea (§9a):** live data in the sandbox, remembered scripts, faster
  go-live. Not designed here.
- **Cycle 87 §5 leftovers** that S1 does not touch: de-hardcoding the `const CAT` anchor and
  the no-`.stage` settle.

## 8. Known risks, recorded

- **A generated widget is untrusted code.** The walls, in order:
  1. **the sandboxed iframe**, enforced by the browser: no token, no access to the cockpit,
     opaque origin (measured, §2.1);
  2. **kage's token check** on every route except `/` and `/kage/runbook`;
  3. the two **`serve.py` guards**: foreign or `null` origins refused, and the index refused
     as a sub-resource and refused in any frame but the editor panel's;
  4. the **safety check** proving the box is built exactly to the template;
  5. the **sealed test** (box intact at runtime; no request from the frame, sampled with time
     and events);
  6. `pick` re-verifying the exact bytes;
  7. Chirag reading the diff at go-live.

  Walls 1–3 are enforced at runtime by the browser and the server, not by reading code. None
  of the seven looks at appearance.
- **Inside its box a widget can do anything to itself**, including show misleading content.
  It can't reach the token or the rest of the cockpit.
- **A widget shares the cockpit's process (measured, review 4).** One that loops forever
  freezes all of Orbit; draft 6's claim that it would just be "visible in the gallery" was
  wrong. Franky's runs are protected by the time limit and the liveness probe (S4), so such a
  widget never passes. A widget that behaves in the test but loops later on live data is not
  caught; the remedy is `/?safe`, then unpinning it, then reverting `pick`'s diff (S3).
  Whether desktop Chrome or Edge isolate sandboxed frames in their own process is not
  measured, and neither is what Android's WebView sends in `Sec-Fetch-*` (review 5).
- **The editor panel is allowed to frame the cockpit** (§9d). `frame-ancestors` names the
  `vscode-webview:` and `vscode-file:` schemes, not a specific editor, so any VS Code-family
  editor on this Mac could show the cockpit in a panel. The embedding editor is cross-origin
  and cannot read the page or its token. If Antigravity changes how its panel embeds pages,
  the panel goes blank; the cockpit still works in a normal tab, and the DoD's manual panel
  check is the place it shows up.
- **Step deadlines measure the widget's behaviour, not its looks.** A click handler that
  runs synchronously for more than 5s is charged, because it would freeze the cockpit for
  that long. This is the one place a timing limit touches a widget; it is set well above any
  normal handler (review 7).
- **A generated widget drags by its title bar and padding only.** Pointer events inside the
  frame stay in the frame and never reach Orbit's drag handlers (`orbit.html:1312–1324`).
  Recorded, not fixed: a drag strip would be a look decision (review 7).
- **The parent trusts two message types.** Size is clamped numbers and count is capped text
  set via `textContent`. Anything else is ignored. The wrapper template is reviewed once.
- **The wrapper template is a single point of failure.** One bug in it affects every
  generated widget. It is cloud-authored agent code with the fresh-context review, the
  `--selfcheck` mutants, and the forced escape test.
- **A big batch on one lane is slow.** Twelve variants are about 60–75 minutes. The estimate is
  shown before generation for exactly this reason. Batch size is Chirag's call, not a cap.
- **An eccentric brief may be hard for a 14B model.** A brief that fails all 5 tries is still
  listed in the gallery with its defect. S9 measures how often eccentric briefs pass.
- **Precedents may pull variants toward w1/w4's look.** The briefs push the other way; S9's
  gallery shows whether that works.
- **The yield rule is approximate** (§S4 ceiling).
- **The 0/5 baseline** measured auth wiring, which the harness now owns. S9 is the first
  measurement of page-only generation. The fallback is more tries or simpler briefs, never a
  look filter and never a cloud generator.

## 9. Decisions on draft 1's questions (Chirag, 2026-11-07)

1. First job: by probing, the ladder status → claude-usage → sessions (held).
2. Foreground worker for v1: yes.
3. Variants: by type first, narrowing each round, with minor-change options in the final round.

## 9a. Correction after draft 3 (Chirag, 2026-11-08) — applied in draft 4

**No machine judges how a widget looks.** The visual choice is Chirag's alone. Decided, and
where it lives:
- **Reading A.** The feasibility check runs before generation and confirms the plan's backend
  claims, returning POSSIBLE or NOT POSSIBLE plus a time estimate. → S2, S8 `new`, `feasible`,
  `go`.
- **Safety checks only on generated code.** → S1 and the sandbox (§9c).
- **Removed:** raw-hex rejection, tokens-only colours, the 3–5 cap and "gave up" below 3, the
  fixed width, "boxes sane" as a verdict on size or position, and (draft 6) "value as text"
  as the only way to show a field.
- **Variants:** a big first batch including eccentric ones, a gallery with no ranking, any-size
  shortlist, refine on the shortlist. → S4.
- **Naming:** "feasibility check", "safety check" and "sealed test". "Gate" is dropped as a
  term for Franky; the module file keeps its name. Cloud's pick; Chirag may flip it.

**Parked, acknowledged and not acted on (Chirag, 2026-11-08):** a sandbox holding actual
data where Franky tests everything he builds, so an accepted widget goes live fast. The aim is
to cut build time from ~3h to ~30min, partly by Franky remembering what worked and reusing
scripts instead of the LLM. The risk is remembering useless things, so nothing is kept
without HITL approval.

## 9b. Review 2's blocker — fix A (Chirag, 2026-11-08) — superseded by §9c

A: the harness owns the fetch and the model writes a pure render function checked against an
allowlist. Chosen after review 2; review 3 then found computed keys, CSS `image-set` and an
unwritten member list getting past it. The harness-owns-the-fetch half survives into C.

## 9c. Isolation — C, sandboxed iframe (Chirag, 2026-11-08: "go ahead do C")

Options, as offered:
- **A**, token allowlist: safe only if the word list is perfect, and the list withholds
  drawing features;
- **B**, pattern denylist with the model writing the fetch: safe only if nobody invents a new
  trick;
- **C**, each generated widget in an iframe with `sandbox="allow-scripts"` only: the browser
  enforces the box, and the model may write anything inside it.

Chosen: **C**. Measured before choosing (§2.1): the token and the cockpit page throw
`SecurityError` from inside the frame, and its request to `/v1/agent` arrived with no token.
C is also the option that best matches §9a, because nothing is withheld from what a widget
can draw. Its costs are the size handshake, data delivery by message, and the wrapper template
as a single point of failure (§8).

## 9d. The cockpit lives in the editor panel (Chirag, 2026-11-08)

Shown Antigravity's Simple Browser panel with the cockpit in it, Chirag decided: *"yes we will
use this from now on instead of browser always."* Draft 7's `frame-ancestors 'none'` and its
"index only as a top-level page" rule would both blank the panel, so draft 8 replaces them
with the measured rule in S1: `frame-ancestors vscode-webview: vscode-file:`, plus a
`Sec-Fetch-Dest`/`Mode` allowlist on `/` that admits `iframe`. Measured on a throwaway server
before it went into the pitch (§2.1): the panel renders, a normal tab renders, and a
sandboxed widget frame is refused, with a positive control. The cost is in §8.

## 10. Open

- Which `scratch` placeholder survives (asked at S0).
- The default `axis_ladder` after round 1. Draft: type → arrangement/density → minor.
- Whether `FRANKY_ENDPOINTS` starts with only the three S9 endpoints rather than the seven.
  Review 3 and ponytail both lean three; the list is cheap to widen.
- The default round-1 batch size, if any. Draft: none; the estimate is shown and Chirag sets
  it per job.
- The gallery form: static screenshots (draft 6) or live framed copies he can click into.
  Screenshots are cheaper; live copies show interaction and motion, which screenshots can't,
  and under C they are as safe as the widget itself. A live gallery would have to be served by
  something other than kage's `/` route, which the S1 guard refuses in any frame except the
  editor panel's.
- Whether look NOTEs appear on gallery cards. Review 3 leans to dropping them.
- Naming: "safety check" / "feasibility check" / "sealed test", or something else.
- ~~Whether look rows become WARN under `full`.~~ **Decided 2026-11-09 (Chirag): no.**
  Hand-built widgets keep today's look checks; only Franky's `safety` profile turns them into
  NOTEs.
