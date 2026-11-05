# Cycle 87 — w4v1 provider quota, and the seam that makes a second widget possible

*Status: **SHIPPED 2026-11-05, v0.74.0.** S1+S2 `582335e` (2026-10-27); S3+S4 `e138d15`,
environment-test fixes `1e5f7a4`, cluster tests + clock layering `37dbc26`. Every Definition of
Done item ticked, the by-hand one on Chirag's own look at the real ledger. Full suite 1787
passed, 5 xfailed; `ruff check src/kage` clean. Every code and test step written by local Qwen3
and reviewed by cloud; corrections logged to `kage-corrections`. Remote CI had not run on these
commits at tag time (no open PR) — see the release commit.*

*Pitch history: draft 4. Three cold
reviews.*
Round 1 found 18 defects (6 HIGH), including an INVARIANT ENUMERATION failure in draft 1's own
enumeration section. Round 2 found 19 more (8 HIGH) — draft 2 had fixed the enumeration it was
asked about and then undercounted a **different** invariant, the test suite, by the same
method. Round 3 found 17 more (8 HIGH), including a **third** consecutive undercount of the
same shape: draft 3 said "seven existing tests" where there are **10**. All HIGH findings from
all three rounds are folded in.*

*Three draft-3 claims that execution falsified, corrected in place rather than left standing:
§4's "tests this slice breaks" listed **three**, and only `test_cockpit_orbit.py:33` breaks at
S1+S2 — `:46` and `:239` stay green until w4 enters `DEFAULTS` at S3; §4's D6a claim that
`x:310` makes the pair "latched" is wrong, because `g` is never assigned at boot; and the
dispatch-key-rename mutant is **two** mutants, not one, for the reason recorded in §4.*

*Cycle 88 (Smith, the widget generator) depends on this one and is deliberately not in scope.*

---

## 1. Why this cycle exists

`widget_gate.py` shipped in `6793930` after five cold-review rounds, rounds 2–5 each finding the
defect inside the previous round's fix. The file's own conclusion drives this cycle:

> the instrument that settles this is a second widget, not a sixth review round.

Cycle 80 §11.15 states the same constraint precisely, and §7 of this pitch is built to discharge
it rather than cite it:

> **M12 — putting the widget kind back into the cluster bucket key — survives, legitimately.**
> […] Nothing detects it because **`CAT` ships one widget**, so no cluster can exist to tear.

Three mechanics — latching, rigid cluster drag, rigid clamp — are each built for N widgets and
verifiable only at N ≥ 2. This cycle ships the second widget to retire all three, and the
Definition of Done names each one separately.

## 2. The evidence base

Measured 2026-10-21/23. Draft 1 got three of these wrong, draft 2 got two more wrong; every
correction is marked and was re-measured by an independent reviewer.

### 2.1 A widget wired to nothing passes the gate

A second catalogue entry whose `build` appends three hardcoded strings, no `fetch`, `count()`
returning a constant: **ACCEPT, 18 checks, 0 failed**, render included. (One widget plus
`--render` is 16 rows; a second adds `manifest[quota] complete` and `registry agreement [w4]`.)

The gate verifies a widget does not *misbehave* and renders *something*. Never that it is real.

### 2.2 What the render pass can and cannot see — corrected in draft 2

Draft 1 claimed the gate blind-passes a fetch-wired widget. **Backwards**, and the truth is a
hard constraint on S3. Measured both ways on a real two-widget file:

```
with a synchronous skeleton : quota 234x122@(340,60) body=20 els      -> PASS
skeleton loop emptied       : quota bodyDesc: 0  -> FAIL render: boxes sane
```

`render: boxes sane` fails on `bodyDesc == 0`, and an async fetch has not resolved at measure
time. So **a correct, honestly-wired w4 fails the gate** without a synchronous skeleton.

Genuinely true:

- the render pass loads over `file://`, so no `fetch` can succeed;
- `_LOAD_ARTIFACT` filters only the **console-level** artifact. An **uncaught** rejection
  surfaces as `pageerror: Failed to fetch` and FAILs — verified by deleting w1's `.catch`.
  Draft 1 said the error is filtered full stop; it is narrower;
- `render: widgets mount` only asserts the box list is non-empty, so a new widget that never
  mounts passes while the existing one does.

**gate-accept does not mean works** (§2.1 proves it), but for *this* widget the failure mode is a
false REJECT.

### 2.3 Local Qwen3 under minimal instructions, n=5 identical briefs

```
gate ACCEPT 0/5 · used fetch() 5/5 · sent auth header 0/5 · avoided a sink 1/5
correct sums 4/5 · WORKS against an auth-enforcing server 0/5
```

No run got both halves right: 4/5 correct arithmetic **with** a markup sink; the 1/5 sink-free
run rendered `provider.models.length`, showing OpenRouter as **3** instead of **41**. All five
called `fetch('/kage/limits')` **with no options object**, so the missing header is structural.
An exploratory run before these five was accepted on attempt 1 and wrongly reported as
capability; at n=5 it was the lucky sample. See S3 for what this changes.

**S1+S2's own 11 dispatches — 6 accepted, 5 rejected in review — measured a second axis — and it is the one that
costs time.** Those eight ran under *full* specifications (file, insertion point, signature,
every edge case named), the opposite of §2.3's minimal briefs, so what they measure is
delivery, not capability:

- **Logic right, delivery wrong, repeatedly.** Zero dispatches misunderstood the task. Every
  rejected one failed on placement or whitespace: a `re.match` anchored at column 0; a
  correct fix that silently dropped the `count > 1` branch it was told to keep; an order test
  moved **out** of its `else` while fixing the message beside it, turning a reportable defect
  into a `KeyError`; and three attempts at two leading spaces on a comment line, where the
  model's own *other* marker line in the same output had the indent right.
- **What recovers it is handing back its own answer with the defect named** — not a
  re-derivation. The one re-derivation attempted in this cycle degenerated (it invented
  `buildDone`/`doneCount`); every surgical hand-back converged in one round.
- **`--limit 1` caps retrieval bleed at one note; it does not prevent it, and it can select
  the worst one.** Dispatch 6 emitted `/* ZEBRA-QUASAR-42: diagnostic marker about project
  timelines */` into generated code. That string is in **no** spec — it is the verbatim text
  of `~/.kage/memory/20260824T172042-17d632.md`, a leftover `[diag2]` note in the `scratch`
  identity. The spec kept saying *"marker comment"*, so the single retrieved note was the one
  matching *"diagnostic marker"*. Rewording to *"delimiter comment"* cleared it in one shot.
  The `scratch` identity holds **5** notes where it is documented as holding one placeholder:
  three are dead diagnostics from 2026-08-24.
- **Why this is a Cycle 88 blocker, not a footnote.** Smith generates widget code *through
  this same path*. A stale memory note's text can be written verbatim into a shipped widget,
  and the gate would not catch it: it is not a sink, not a network call, not a manifest field.
  `check_markers` would catch it only in the one case where it lands on a delimiter. Recorded
  as an open item; the fix (prune `scratch`, or dispatch generation with retrieval disabled
  rather than limited) is a **decision**, not something to do silently.

### 2.4 The fixture oracle already exists — do not build one

`tests/test_cockpit_orbit_browser.py` carries `orbit_server` (the real `serve._Handler`, token
`orbittoken123`) and `test_orbit_w1_renders_fetched_todos`, routing a known payload in and
asserting rendered counts and the `"1 OPEN"` badge out.

**Its gap:** `route.fulfill` (`:119-124`) never inspects `route.request.headers`, so it would
pass a widget sending no auth header — the 0/5 defect. The fixture is a **real server for the
HTML and a mock for the JSON**, because `page.route` intercepts before the server.

### 2.5 Live data facts

```
8 providers from /kage/limits; session and week are ZERO for every one -- only `total` has values
configured: fireworks, mistral, openrouter{free,reason,code,fast,general,long}
ever used : claude=4, gemini=1, gemini/2-5-pro=1, groq=1, mistral=6, openai=3
            totally/unconfigured-provider-xyz=1   <- test junk in the real ledger
```

**Only `mistral` is in both sets**, so the widget's real signal is *drift*, not consumption.
OpenRouter is the only provider with a true denominator (free tier, 50 req/day); per-model caps
are not exposed upstream, so per-model figures are counts.

`webapi.get_limits()` takes **no identity parameter** — genuinely identity-agnostic, and the only
view id Cycle 61 shipped after the other two leaked across identities. w4 adds no identity
surface.

**`RUNTIME_TOKENS` — draft 2 had this backwards.** `check_tokens` computes `defined` from
`findall(r"(--[\w-]+)\s*:", src)` over the **whole source**, so any way w4 writes `--v`/`--c`
puts them in `defined`. Measured: emptying `RUNTIME_TOKENS` leaves the two-widget file
**ACCEPTed**. So S3 using `.qbar` is what makes the exemption **dead**, not what justifies it —
see S3's deletion step.

## 3. Decisions, locked

| id | decision | reasoning |
|---|---|---|
| **D1** | **Option C** seam: catalogue entries become pure data, `build:"buildQuota"` a **string** resolved through a module-level dispatch table `FN`, each widget in a `WIDGET-wN-START/END` block. **`FN` keys must equal their values' identifiers** — `buildQuota: buildQuota`, never a rename | `serve.py` serves exactly **two static documents** (`/` → `_serve_index`, `/kage/runbook`) and builds the index filename from two hardcoded literals, never from input, so separate files need a new route. Three registries converged on this shape (k8sCenter #453, WordPress, devicechain #1503). The key-equals-identifier rule exists for the coverage loss in §6 |
| **D2** | HITL **only** at go-live; go-live is one reversible catalogue line | Registration separate from loading, per WordPress |
| **D3** | Staged: S1 individual → S2 interaction → S3 cold review | |
| **D5a** | Default window **`total`** | session/week structurally zero |
| **D5b** | Show **all** providers, keys-gone ones **and** the junk row | Surfacing real ledger junk beats hiding it |
| **D5c** | Show never-used configured providers | "configured, never exercised" is the drift signal |
| **D5d** | **CUT to w4v2** — no OpenRouter percentage bar in w4v1 | *Changed after cold-review round 3.* It is the only part needing a second endpoint, the only writer of `--v`/`--c` (so the `RUNTIME_TOKENS` deletion goes with it), the only reason D5f's limitation exists, and the only part local got the denominator wrong on. w4v1 is one row per provider with its summed `total`, expandable to per-model counts — still enough to make `CAT` two-widget, which is §1's entire argument. Per-model rows stay labelled **counts** when the bar returns |
| **D5e** | **Claude IS shown**, noted as superseded when w3 ships | `cycle-81-w3v1` is PITCH, partly built, nothing committed, no registry row. Excluding Claude would put the largest non-mistral entry in no surface at all, contradicting D5b |
| **D5f** | **`reaches_network: false`**, with the limitation written into §6 | *New in draft 3.* The gate's own comment says the field means **off this machine**. The *page's* reach is same-origin; the *server* calls `https://openrouter.ai/api/v1/auth/key` (`webapi.py:427`) when w4 reads `/kage/openrouter-usage`. `false` describes the page, which is what the field is read for in a widget manifest — but this is the transport-vs-policy conflation Cycle 49 rewrote `arm_reaches_network` to remove, and **no gate check can tell the two apart**, so it is recorded rather than assumed |
| **D5g** | **Row form: round 3's L3** — Q3 state mark (filled = in use, ring = configured never used, dash = keys gone), name in a fixed 64px column, then a **10-part bar starting at one x** for every row (sub-rows included), then the count. Parts filled `round(count / busiest × 10)`, minimum 1 when count > 0, **whole parts only**, one scale for providers and models. Dropdown **only** on providers with >1 model (today claude, gemini, openrouter), collapsed by default, Enter/Space toggle, `aria-expanded` kept in sync | *Decided 2026-11-04, three rounds.* Round 1 (`docs/mockups/w4-quota-row-forms.html`, Q1–Q6): Chirag picked Q3 marks + Q5 pips. Round 2 (`w4-quota-pip-overflow.html`, P1–P5): rejected — names and marks not cleanly separated from the count, lanes started at different x. Round 3 (`w4-quota-aligned-lane.html`, L1–L5): Chirag asked for the continuous bar's comparability split into 10 equal parts so "8 parts = 80%" reads at a glance, which is L3. Whole parts keep that read honest and need **no data-driven style**, so **D5d stays closed** and the `RUNTIME_TOKENS` deletion still applies. The empty part of the track means *fewer calls than the busiest provider*, never quota left — limits exist only for OpenRouter, which is w4v2. Locked render: `docs/mockups/w4-quota-final.html`, every dropdown and state click-tested in Playwright |
| **D6a** | **w4 enters `DEFAULTS` at `x:310, y:60`** | Without a `DEFAULTS` row, every Playwright context and the gate's `--render` start with empty `localStorage`, so w4 **never mounts in either instrument** — defeating §1. `x:310` places it exactly one `GUTTER` right of w1 (w1 spans 64→298, `GUTTER=12`) so the pair is visually adjacent. **It does NOT make them a cluster** — draft 3 claimed it did and that was false, found by cold review round 3: `g` is assigned a number only at `orbit.html:867` inside `reclip()`, which is reachable only from a drag commit (`:983`) or a chip drop (`:1116`), never from boot. `DEFAULTS` rows carry `g:null`, so the default pair renders as two `solo:`-bucketed singletons with no `.clipped` rim. **S7 must form the cluster explicitly**, via the exported `window.__kage.reclip(['todo','quota'])` + `render()` (`orbit.html:1212`), or by seeding `localStorage` with `g:1` on both entries — `validEntry:609` accepts any finite number, and `g:1` avoids colliding with `nextG`, which starts at 100. `kage.orbit.layout.v3` needs **no** bump — `validEntry` gates on `hasOwnProperty.call(CAT, …)` and a stored `todo`-only array stays valid. `todo` stays **first** in `DEFAULTS` (see S4) |
| **D6b** | An existing saved layout gets w4 **in the drawer, not placed** | `load()` returns stored layout and never consults `DEFAULTS` for an unstored kind. Rearranging a laid-out board is more surprising. Recorded, not fixed |

## 4. Slices

### S1 + S2 — the gate change and the seam, **one commit**

*Draft 2 said "S1 must land before or with S2." Measured: S1 alone, with a quoted-only pattern,
rejects the shipped unquoted file —*

```
FAIL manifest[todo] complete | missing: build, count
VERDICT: REJECT
```

*— and `selfcheck()` returns 1 at its first step, so **no mutant runs at all**. They are one
commit. There is no valid intermediate state.*

**Gate side.** `widget_gate.py:173-174` reads `build:\s*(\w+)`, which cannot match a quoted
name. The naive quoted fix fails too, because `REQUIRED_FIELDS` patterns run against the
**string-blanked** copy whose string interiors are spaces:

```
blanked:  build:"         ", count:"         "
'build\s*:\s*"(\w+)"'    -> None          (real value: buildTodo)
'build\s*:\s*"([^"]*)"'  -> '         '   -> value then read from real source at those offsets
```

So: **permissive span plus a validator** (`\A\w+\Z`), the two-part shape `id` and `title` already
use (`widget_gate.py:159-166`). Verified: accepts `buildTodo`, rejects `'foo; drop'`, `''`,
`'build Quota'`, `'buildQuota()'`. Without the validator those reach
`re.search(rf"function\s+{re.escape(fn)}\s*\(")`.

Plus **one new check: `FN` keys equal their values' identifiers** (one regex), which closes §6's
coverage loss by construction. Its name is added to `STATIC_EXPECTED`, and two constraints the
spec must honour: the name must not be a **prefix** of an existing row name (`Result.missing()`
uses `startswith`), and it must emit **PASS when no `FN` table exists**, so
`--file other.html` — the documented use at `widget_gate.py:92` — does not fail with
"check did not run".

*Draft 2 also proposed a static "name exists in the dispatch table" clause. **Cut.** It would need
the gate to parse a second object literal, reintroducing exactly the `const`/`let` and
single-line-literal fragility §5 defers — and boot validation already covers the unresolvable
name with render coverage (verified below).*

**`widget_gate.py:474-477` needs no change** — it greps raw source for `function buildQuota(`,
which still exists. Verified against an Option-C file.

**INVARIANT ENUMERATION — third attempt, and the method changed.** Draft 1 hardcoded `CAT[` and
undercounted. Draft 2 hardcoded the alias spelling `c.` and happened to be right but by a method
that would undercount again the moment someone writes `var cat=CAT[kind]`. The alias-independent
instrument:

```
$ grep -nE "\bCAT\b" src/kage/static/orbit.html
441:  var CAT={
606:      typeof en.kind === 'string' && Object.prototype.hasOwnProperty.call(CAT, en.kind) &&
652:    var c=CAT[kind];
732:      if(!CAT[p.kind]) return;
746:    Object.keys(CAT).forEach(function(kind){
747:      var placed=!!entry(kind), c=CAT[kind];
1052:      var gw=CAT[kind].width, ghh=ghost.offsetHeight;
```

**7 hits, and every one is accounted for by a slice.** Two of them bind an alias (652, 747); the
fields read off those aliases are 654 (`c.width`), 657 and 662 (`c.title`), 658 (`c.count`),
660 (`c.build`), 750 (`c.title`), 751 (`c.desc`). Repo-wide, no other consumer of the shipped
catalogue exists — only `docs/mockups/*` copies and the gate's own mutant strings.

Two consequences:

- **658 is `if(c.count)`** and the string `"quotaCount"` is **truthy**, so it calls a string and
  throws. 658 and 660 change together; neither degrades gracefully.
- **`renderChips` (746–751) gives w4 a drawer chip the moment it enters `CAT`**, independently of
  `DEFAULTS`.

**Re-run on the built file, 2026-11-05** (the DoD item; same instrument, line numbers moved):

```
$ grep -nE "\bCAT\b" src/kage/static/orbit.html
454:  var CAT={
466:  for (var _k in CAT) {
467:    if (Object.prototype.hasOwnProperty.call(CAT, _k)) {
468:      var _e = CAT[_k];
890:      typeof en.kind === 'string' && Object.prototype.hasOwnProperty.call(CAT, en.kind) &&
936:    var c=CAT[kind];
1016:      if(!CAT[p.kind]) return;
1030:    Object.keys(CAT).forEach(function(kind){
1031:      var placed=!!entry(kind), c=CAT[kind];
1336:      var gw=CAT[kind].width, ghh=ghost.offsetHeight;
$ grep -nE "\bCAT\b" src/kage/static/orbit.html | wc -l
      10
```

**10 hits: the 7 above plus 3 new ones, every one owned by a slice.**

| Line | Was | Slice |
|---|---|---|
| 454 | 441 | S3 adds the `quota:{ id:"w4", v:1, … }` entry; S1+S2 made entries data (quoted `build`/`count`) |
| 466–468 | new | S1+S2's startup validation loop (throws on an unknown `build`/`count` name) |
| 890 | 606 | unchanged; `validEntry` accepts a stored `quota` entry because it is in `CAT` (S4's corrupt-layout test pins it) |
| 936 | 652 | S1+S2: `makeWidget` resolves `c.build`/`c.count` through `FN` |
| 1016 | 732 | unchanged; `render` skips kinds not in `CAT` |
| 1030–1031 | 746–747 | S3: w4's drawer chip, as predicted above |
| 1336 | 1052 | S3: the chip ghost takes w4's `width:234` |

**Startup validation.** Today a bad name is a parse-time `ReferenceError`. Under Option C it is
silent `undefined`:

```
var CAT={todo:{build:buildNope}}    -> ReferenceError, page dead
var CAT={todo:{build:"buildNope"}}  -> survived; resolves to: undefined
```

Validation **throws** at boot, which the render pass observes as `pageerror`. Verified with a
dispatch-key rename: `FAIL render: no page errors 2: pageerror: unknown build buildQuota` **and**
`FAIL render: widgets mount`. Two notes rather than left inferred: the throw kills the surface
for **both** widgets, which is equivalent to today's `ReferenceError` and therefore not a
regression; and the page never reaches `.stage.settled`, so this mutant costs a **15s**
`wait_for_function` timeout on every `--selfcheck --render`.

**Mutant corpus — work, and draft 2 overstated it.** Measured: of the five sites hardcoding the
unquoted text, **two stop applying** (`785`, `787-790`) and are reported loudly
(`FAIL mutation did not apply`), not silently. The third (`806-809`, computed-CAT key)
**keeps working unchanged and still dies via `catalogue not tampered`** — draft 2 claimed it
degrades into `manifest[evil] complete`, which cannot exist, because the injected entry sits
outside the `var CAT={…};` literal and `parse_catalogue` never sees it. Real work: **2 rewrites,
plus 2 new mutants** (the dispatch-key rename above, and S3's w4-targeted one).

**Correction made at execution: the rename is TWO mutants, not one, and the reason is
falsifiability.** Once S1's `dispatch keys match` check exists, a single rename mutant has
**two** detectors — the static check and the boot throw — and `_run_mutants` reports only
`caught[0]`, so the render claim could never be the thing that failed. Split so each has
exactly one detector, and each direction measured rather than reasoned about:

- `an FN key renamed away from its identifier` (**MUTANTS**): `buildTodo: buildTodo` →
  `buildTodoX: buildTodo`. `check_field_reads` still finds `function buildTodo(`, so its only
  detector is the new check. Measured: `rejected (via dispatch keys match)`.
- `a build name that exists but is not registered` (**RENDER_MUTANTS**): `build:"buildTodo"` →
  `build:"fillTodo"`. `fillTodo` **is** a real function, so `check_field_reads` passes and the
  key check passes; only the boot validator sees that it is absent from `FN`. Measured both
  ways — static-only on that file prints `VERDICT: ACCEPT`, and with `--render` it prints
  `rejected (via render: no page errors)`. That pair is the proof the render row is load-bearing.

This is also the honest statement of a **static limit**: the gate cannot tell *registered* from
*merely existing*, which is exactly why boot validation has to throw.

**Tests this slice breaks** — the undercount round 2 caught, enumerated here and then
**measured at execution, which moved two of the three to S3**. Only the first breaks at S1+S2;
the full suite ran 1779 passed / 5 xfailed with the seam in and `:46`/`:239` untouched:

- `tests/test_cockpit_orbit.py:33` — `assert content.count("build:build") == 1`. Under Option C
  the substring becomes `build:"buildTodo"` and the count goes **1 → 0**, so this fails on S2
  alone, with or without w4. Its stated rationale ("every other entry displayed invented
  figures") is also obsolete once w4 shows real data. It becomes a count of `CAT` entries, or of
  the quoted form, and its message is rewritten.
- `tests/test_cockpit_orbit_browser.py:239` — `assert window.__kage.layout().length == 1`, which
  reads `len(DEFAULTS)` because `load()` falls through when every stored entry fails
  `validEntry`. Becomes 2. (`:238`, scoped to `[data-kind="todo"]`, still passes.)
- `tests/test_cockpit_orbit_browser.py:46` — `assert …'.field .w').length == 1`. Becomes 2.

**Also in S1+S2:** wrap w1 in `WIDGET-w1-START/END`.

> The marker-uniqueness check reads **raw** source: `_blank_code` blanks comment bodies to
> spaces, so `WIDGET-w4-START` is in the file and **absent** from the blanked copy. Measured.
> Stated honestly: marker uniqueness over a hand-written two-widget file **cannot realistically
> fail**. It is a Cycle 88 generator precondition, not coverage this cycle exercises, and the
> DoD does not claim otherwise.
>
> **Revised at execution, because "cannot realistically fail" was the wrong conclusion to stop
> at.** A check with zero mutants is the shape this cycle keeps finding — an instrument whose own
> coverage is never verified — so it got one: `a duplicated widget delimiter comment`, measured
> `rejected (via widget markers unique)`. Separately, `check_markers` **PASSes on a file with no
> markers at all** (deliberate: `--file other.html` must not fail), so nothing in the gate can
> enforce that `orbit.html` itself still carries them. That gap is closed in pytest instead, by
> `test_orbit_widget_one_is_delimited`, which counts rather than membership-tests and is
> mutation-verified (deleting the END marker fails it).

Verified safe: nothing in `orbit.html` mutates `CAT`. `Object.freeze` would be **shallow** —
`CAT.todo.build = x` still works and `check_tamper`'s `\bCAT\.\w+\s*=(?!=)` does not match it —
so D1 says "module-level dispatch table", not "frozen".

### S3 — w4v1, the provider quota widget *(lands with S5)*

Reads `/kage/limits`. One row per provider showing its summed `total`; a provider with more than
one model expands on click to per-model counts; the row form is D5g. *(This paragraph said
OpenRouter "additionally carries a real percentage bar" until 2026-11-04 — stale since D5d
cut that bar to w4v2.)* Claude is shown per D5e. `reaches_network: false` per D5f.

**HARD CONSTRAINTS, each from a measurement:**

1. **A synchronous skeleton before the fetch resolves** (§2.2) — provider rows as placeholders.
   Without it `render: boxes sane` rejects `orbit.html` outright under `--render`.
2. **`.catch` its own rejection** (§2.2) — an uncaught `Failed to fetch` fails
   `render: no page errors`.
3. **Repaint the count badge after the fetch resolves.** w1 does this at `orbit.html:546-548`; a
   skeleton that leaves the badge reading a placeholder forever passes the gate silently.
4. **Whole-file test constraints bind w4's author**, and they are not obvious from the widget's
   own code: `test_cockpit_orbit.py` asserts over the entire file that `".innerHTML" not in
   content` (`:81`), `"new Date(s)" not in content` (`:65`) and `"new Date(t.date)" not in
   content` (`:66`). Note `:81` means the markup-sink rule is **already test-enforced**, which is
   why §2.3's 4/5 sink rate would fail CI as well as the gate.

**Delete `RUNTIME_TOKENS`** (§2.5) — after S3 writes `--v`/`--c`, the exemption is dead by
measurement, and the gate's own R5 note says to delete it when that happens. Re-run and confirm
the file still ACCEPTs, or keep it with a stated reason.

**Add a w4-targeted mutant** (round 2, finding 6): every existing manifest mutant uses
`.replace(..., 1)` and so always hits `todo`, leaving `manifest[quota] complete`,
`manifest[quota] width` and `registry agreement [w4]` with positive evidence only — this
project's "verified by an instrument whose own coverage was never verified" shape, arriving in
the slice that exists to widen the population to two. At minimum: drop `v` from the `quota`
entry, and drift `w4`'s registry version.

**How S3 gets written.** §2.3 measures local at **0/5** on this exact task. The 7-step gate says
local writes all code, so the brief must carry what the measurements show it never infers: the
`Authorization` header, the no-markup-sink rule, the correct denominator, all four hard
constraints above, and **w1 as a worked example** — the dev-workflow skill's highest-value
input for a 14B model. If it still fails, the exception is logged, not taken silently.

**Visual form is NOT decided here.** Labelled alternates on one named axis plus a
recommendation, during execution, at a machine where they can be seen.

### S4 — the browser test, and the fixture

In `tests/test_cockpit_orbit_browser.py`, following `test_orbit_w1_renders_fetched_todos`: a
known fixture routed in, rendered numbers asserted out, **plus the exact header value** —
`route.request.headers["authorization"] == "Bearer orbittoken123"` — asserted before fulfilling.
That line catches the defect local produced 0 times out of 5.

**This is a fixture-level change, not just a new test** (round 2, finding 13). Once w4 is in
`DEFAULTS`, **all 10** existing tests in that file (`:32`, `:50`, `:78`, `:114`, `:136`,
`:157`, `:178`, `:195`, `:225`, `:244` — counted with `grep -c '^def test_'`, not described;
draft 3 said seven, the third consecutive undercount of an invariant in this pitch) boot the
page and mount `DEFAULTS`.

**Measured, not assumed:** the real handler answers `/kage/limits` with **`[]`** under the test
home — `get_limits()` reads `_runtime.config.config_path` and `audit.jsonl`, both redirected by
conftest's autouse temp home — and `/kage/openrouter-usage` with `{available: false}`, since the
fixture's `cfg` has no openrouter provider. **No outbound request is made.** So routing may not
be needed at all; the empty array is a legitimate response w4 must handle regardless (hard
constraint 5).

If routing is still wanted, note that **`orbit_server` yields a URL string and never sees a
`page`** — draft 3 proposed a fixture-level `page.route`, which cannot exist there. The change
would be a module-level `def _route_limits(page)` called in each test body, which is a
10-region edit and changes this slice's size materially.

Also in S4: update `:46` and `:239` per S1+S2, and scope
`test_orbit_w1_renders_fetched_todos:132` to `[data-kind=todo] .wt .n` — `page.inner_text(".wt
.n")` is non-strict and currently reads w1's badge **only because `todo` is first in
`DEFAULTS`**.

### S5 — registry *(lands with S3, not after)*

`check_registry` looks up every `CAT` id, so a `w4` entry without a row leaves the gate red
(`FAIL registry agreement [w4]`). The row and the in-artifact version land in S3's commit.
**Pre-existing drift fixed while here:** `w3` has a doc but **no registry row**; and
`docs/widget-registry.md`'s w2 row asserts *"one widget"*, which becomes false.

### S6 — doc counts *(new in draft 3)*

`tests/test_docs_current.py:86,:97` recompute the AST `def test_*` total and assert README.md's
and CLAUDE.md's stated counts match. S4 and S1+S2 each add tests, so **both docs must be updated
in the same commit**, or CI fails. Draft 2 omitted this entirely — the identical gap round 1
caught in the Cycle 75 plan.

## 5. Deferred to Cycle 88, and why

Only bite once a *generator* writes widgets; a hand-built w4 matches the file around it:

- de-hardcoding `const CAT` / `let CAT` and the single-line-catalogue anchor;
- the `desc`-hardcoded declared-field set — safe here: `check_field_reads` uses
  `declared = set(REQUIRED_FIELDS) | {"desc"}` and only inspects direct `CAT[...]` reads;
- the no-`.stage` settle generalisation (only affects files that are not `orbit.html`);
- any HTTP render pass inside the gate — §2.4 supersedes it.

## 6. Known gaps, recorded rather than silently shipped

- **The seam buys a coverage loss, and it is the sharpest cost of this cycle.** Today
  `build:buildTodo` *is* the function reference, so a wrong mapping is structurally impossible.
  Under Option C the mapping is data. Measured with w1's and w4's `FN` entries swapped:
  **ACCEPT, 18 checks**, with `todo` rendering quota's 20 elements and `quota` rendering todo's
  33 — a widget displaying another widget's content passes everything, and `check_tamper` guards
  `CAT` but not `FN`. D1's key-equals-identifier rule plus S1's new check close it by
  construction; **boot validation alone does not**, because it only proves the name resolves to
  *a* function.
- **The gate stays blind to data-wiring correctness by design.** The gate is a cheap
  static-plus-smoke pre-filter; the browser test is the oracle. A future cycle that forgets this
  will rebuild §2.4 from scratch.
- **`reaches_network: false` describes the page, not the server** (D5f). No gate check can tell
  them apart.
- **Two widgets share one global scope.** The dispatch table prevents duplicate keys but not
  shadowed `function` declarations; the marker check is a mitigation, not a guarantee.
- **Marker uniqueness cannot fail this cycle** (S1+S2). Named so it is not mistaken for coverage.
- **`totally / unconfigured-provider-xyz` renders as a provider**, per D5b. Cleaning the ledger
  is a separate backlog item; `audit.jsonl` is append-only.
- **One mutant now costs 15s** of `wait_for_function` timeout per `--selfcheck --render`.

## 7. Definition of done

Discharging §1's argument — the three mechanics Cycle 80 could not verify at N = 1:

- [x] **Latching:** a test drags w4 out of its default cluster and asserts its group becomes
      null and `dissolveSingletons()` clears the remainder — `test_orbit_w4_latches_onto_w1_and_pulls_back_out`.
      The default pair is *not* a cluster at boot (D6a), so the test forms one with a real pointer
      drag into todo's right slot (gap measured 12), then pulls w4 out. Kills "never latch" and
      "never dissolve a singleton" (2026-11-05)
- [x] **Rigid cluster drag:** a test asserts both members move together and their separation
      stays `GUTTER` throughout — `test_orbit_cluster_drags_as_one_rigid_body`, sampled at six
      points mid-drag. Kills "the handle moves alone" (2026-11-05)
- [x] **Rigid clamp:** **Cycle 80's M12 mutation — widget kind restored to the cluster bucket
      key — now FAILS a test.** It survives today only because `CAT` ships one widget —
      `test_orbit_cluster_is_clamped_as_one_rigid_body`: a cluster saved at x 1000/1246 on a
      1600px window, reopened at 1000px, must stay one gutter apart. Mutated, it fails (2026-11-05)

Seam and gate:

- [x] S1 and S2 land in **one commit** (`582335e`); `--selfcheck --render` is green at that
      commit and never claimed for an intermediate one. **An earlier claim that S1+S2 was
      "done and green" was made when four of its items were absent** — the claim came from the
      edits issued, not from reading the files back; see the correction log for 2026-10-27
- [x] The two non-applying mutants respelled; the dispatch-key-rename mutant added — **as two
      mutants, one per detector, see §4**; plus one for the marker check. **18 static / 24 with
      render, 0 survived; 14 honest edits, 0 wrongly rejected.** Still open: **at least
      one mutant targets w4's own manifest row** (S3)
- [x] The new `FN` key-equals-identifier check (`dispatch keys match`) is in `STATIC_EXPECTED`,
      is not a prefix of an existing row name, and PASSes on a file with no `FN` table. Its
      first implementation **could not fail** — `re.match` anchored at column 0 against a line
      indented two spaces, so the shipped file reported "no dispatch table" and PASSed; caught
      in review, not by a test
- [x] Boot validation **throws**, and the unregistered-name mutant proves the gate sees it —
      measured ACCEPT static / REJECT render on the same file
- [x] The cold review's own `grep -nE "\bCAT\b" src/kage/static/orbit.html` output is pasted
      into §4 with its hit count, and **every hit is accounted for by a named slice** — 10 hits,
      re-run on the built file 2026-11-05, table in §4
- [x] w1 wrapped in `WIDGET-w1-START/END` (`orbit.html:468` and `:616`), with a
      marker-uniqueness check in the gate and a mutation-verified pytest test for their
      presence in `orbit.html` specifically, which the gate by design cannot enforce

Widget and tests:

- [x] w4 paints a synchronous skeleton, `.catch`es its rejection, and **repaints its count
      badge** after the fetch resolves — skeleton is `QSTATE='load'` → 8 `.qsk`; the 500 path is
      `test_orbit_w4_handles_an_empty_and_a_failed_fetch`; badge asserted `13 CALLS` / `0 CALLS`
- [x] Decided, with the measurement recorded: whether the 10 existing browser tests route
      `/kage/limits` or rely on the real handler's `[]` — **rely on `[]`**: all 10 pass unrouted,
      and the new empty-path test asserts that response renders "no cloud calls recorded yet"
- [x] Browser test asserts rendered numbers **and** `authorization == "Bearer orbittoken123"` —
      `test_orbit_w4_renders_fetched_quota`; six mutants (no auth, inverted fill, count-0 fill,
      no drag exemption, open state lost on rebuild, no provider-type check) each killed by its
      own assert after an unmutated baseline pass. Two survived the first draft and forced
      fixture/test changes: see the Cycle 87 S4 kage-corrections entry
- [x] `test_cockpit_orbit.py:33`, `test_cockpit_orbit_browser.py:46` and `:239` updated;
      `:132` scoped to `[data-kind=todo]` — `:33` now rejects a bare `build:`/`count:` identifier on
      **any** entry (mutation `count:quotaCount` killed; the old asserts named todo only)
- [x] `RUNTIME_TOKENS` deleted and the file still ACCEPTs, or kept with a stated reason — deleted;
      under D5g w4 writes no `--v`/`--c`, the dead `.qrow/.qbar` CSS that read them was replaced,
      and emptying the set was measured ACCEPT before the deletion. Two w4-targeted static mutants
      added; selfcheck `26 mutants, 0 survived`, each new one killed by the w4-specific check
- [x] `w4` row in the registry landing with S3; w2's "one widget" prose fixed; `w3`'s missing row
      added; version matches filename, registry and artifact — gate `registry agreement [w4]: both say v1`
- [x] README.md and CLAUDE.md test counts updated in the same commit;
      `uv run pytest tests/test_docs_current.py` green — 1760 → 1762 by AST
- [x] Visual alternates presented and a form chosen before S3 is called done — D5g, three
      rounds, 2026-11-04
- [x] **By hand, in a running cockpit:** w4 shows real `/kage/limits` data. S4 uses a fixture, so
      no automated test covers this and the DoD does not imply one.
      *Automated stand-in, 2026-11-04:* a second server on :11436 (`cockpit_layout` set in
      memory only) served the real ledger to Chromium; all 8 rows, counts, part fills and the
      28-call badge matched values computed from `/kage/limits` beforehand. It surfaced three
      defects, fixed and covered by `test_orbit_clock_is_live_and_quota_header_is_honest`
      (each fix mutation-killed): the legend said "in use" for a key that is only *set*
      (fireworks and four openrouter models are configured but return 404) — now "key set";
      the hover × overlapped the badge by 7px — `.wt .n` gains `margin-right:10px`; and the
      anchor clock was the Cycle 80 placeholder `7:55 / sun 28 sep` — now live local time.
      *By hand, 2026-11-05:* Chirag opened it at a ~541x516 window and found the anchor clock
      drawn **over** both widgets — a Cycle 80 defect, not w4's: `.anchor` and `.field` were both
      `z-index:1` and the anchor comes later in the DOM, so it painted on top, contradicting
      Cycle 80 D2 (the clock is the ground the widgets focus over). Invisible on a large window,
      where the clock never meets a widget. Now `z-index:0`, pinned by
      `test_orbit_clock_sits_behind_the_widgets` (fails with the old value).
      Ticked 2026-11-05 on Chirag's own look at his real ledger: "the widget seems fine".

## 8. Open questions

1. Should D5b also produce a backlog item to stop the `totally` test record accumulating at
   source?
2. D5e shows Claude now and reverses when w3 ships. Who owns noticing — the w3 cycle, or a
   registry check?
3. `docs/mockups/orbit-phone-place-forms.html:335` says *"`CAT` ships a single widget"*. Mockups
   are historical artifacts; is sweeping them in scope for any cycle, or explicitly never?
