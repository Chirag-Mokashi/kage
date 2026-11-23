# Changelog

All notable changes to kage are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versioning follows
[Semantic Versioning](https://semver.org/) once kage reaches 1.0 (pre-1.0
minor bumps below are per-cycle, not strictly semver-load-bearing).

Some version numbers are deliberately skipped: `0.38.0` (Cycle 38 is a multi-phase
codebase refactor spanning several releases rather than one — its Phase 1 and Phase 2a
ship under `0.60.0` below; there is no single `0.38.0` that could represent the whole
cycle), `0.41.0` (Cycles 41 and 42 shipped in a single
commit and are recorded together under `0.42.0`), `0.47.0` (Cycle 47 was
a diagnosis-only cycle with no code changes), `0.50.0` (Cycle 50 and the
Cycle 51.1 hotfix shipped in immediate succession and are recorded together
under `0.51.0`), `0.52.0` (Cycle 52 shipped alongside Cycle 57 and is
recorded together under `0.56.0`, the same pattern as `0.41.0`/`0.42.0`), and
`0.63.0` (Cycle 63 was diagnosis-only — it re-derived the ask-pipeline
divergence map for B1a and added an executable drift-guard test file, but
touched zero production code; see `docs/cycle-63-ask-pipeline-divergence-map.md`
and this file's own commit history for the record, the same treatment
Cycle 47 got), and `0.64.0` (Cycle 65 was a local-model fine-tuning evaluation —
a real 14B QLoRA trained on the full Cycle 60 harvest, measured two ways —
that touched zero production `src/kage/` code; Gate 4 failed honestly (+28.4pp
in-distribution, flat on the target category), and a follow-up deterministic
loop-guard experiment (Phase E1) is parked as future Layer 6 work. See
`docs/cycle-65-local-model-finetuning-evaluation.md`, the same treatment
Cycle 47/63 got).

## [0.76.0] — 2026-11-23

**Cycle 89, Cycle 90 S1b and Cycle 88's S9 follow-ons. A partial-status release**, like
`0.75.0`. Cycle 89 is complete. Cycle 88's S9 is still unfinished, and Cycle 90 has shipped only
S1b, its UI-first slice. Commit order puts all three under one tag.

**Cycle 90 S1b: the UI is decided before anything is sealed.** Chirag's order: *"backend is not
initiated until ui is decided."* `kage franky go` now reads the masked fixture and queues round 1
without sealing. When the briefs come from the menu, round 1 is four of them, dealt one tier at a
time so they differ in taste. A contract's own briefs and a spec job's copies all still run. Each
try still runs the data test, unsealed; only the ~10-minute seal moves. `kage franky refine
--note` adds one "latest" brief that applies only Chirag's change, shown first in the gallery,
beside taste alternates. In the UI phase `pick` records the decision and queues the job. The
worker then seals against the fixture Chirag graded, re-runs the sealed test on the exact bytes
and writes the diff, as `pick` did before. Jobs sealed at `go` before this keep the old flow. One
fresh-context cold review found seven defects in the agent code, all fixed with a test each. The
worst let a sealed job whose `seal.json` was gone run unsealed, because the guard read the file
instead of the ledger. The rest of Cycle 90, the construction check itself (S0 partly scored,
S1–S5), is still a pitch.

**Cycle 89: three things kage showed confidently wrong.** A local timeout in `kage ask` now says
it timed out instead of printing a traceback. `<synthetic>` stops counting as a Claude model in
usage. `scripts/probes/probe_readme_test_tree.py` checks README's per-file test counts against
live collection. Three cold reviews ran; ten findings are open in `docs/backlog.md`.

**Cycle 88 follow-ons, from S9's live runs.** w15 and w17, the Claude Pro and University quota
widgets, stack in Orbit; w15 is the first widget Franky built and Chirag picked. In Franky:
- the theme helpers are defined in every sandboxed frame;
- a page error leads the defect text;
- gallery shots are taken inside the real Orbit card, at actual size;
- the shape check refuses markup sinks, WebRTC and nested frames, and the seal hash covers the
  whole verdict;
- a new widget stacks instead of running off the stage;
- a stuck round resumes where it stopped (`kage franky resume`);
- the sealed test reads the numbers a widget shows, not only its data-values.

`kage serve` sends a `Connection-Allowlist` that blocks WebRTC out of the cockpit and Orbit, and
no harness browser lets a generated widget's WebRTC out. Each Claude seat reads whichever keychain
slot answers as it, and Claude limits carry Claude's own titles. Always-on launchd jobs install to
`~/Library/LaunchAgents`, so they survive a reboot.

1998 tests across 60 test files, by AST count.

## [0.75.0] — 2026-11-15

**Cycle 88, S0–S8b — Franky, kage's first agent that makes things. A partial-status
release**, like `0.72.0`: S9 has not run. That is the end-to-end ladder, the nine forced
failures, the one fresh-context review of Franky's code and the walk through the
definition of done. Most of that list's boxes are still unticked on purpose. Nothing here
claims Franky is finished.

**What it does.** You give it a contract: a title, an endpoint from a fixed allowlist, and
the fields the widget must show. `kage franky new` runs a feasibility check against the live
system and returns POSSIBLE or NOT POSSIBLE, with reasons and a time estimate. On your `go`
it seals a test: the test must pass known-good widgets and fail every mutant. Local Qwen3
then writes a batch of variants. Each one is a self-contained page that runs in an
`<iframe sandbox="allow-scripts">` with a null origin. The harness, not the page, owns the
fetch and the token. Each variant goes through the safety check and the sealed test, with up
to five tries, each retry naming the defect. Passing variants land in a labelled gallery,
and the job waits for your shortlist, refine or pick. `pick` re-verifies the exact bytes and
writes a diff, a registry row and a test brief. **It never edits the live `orbit.html` and
never commits.** Franky's own code is cloud-authored under the agent-code exception, one
`/gate-unlock` per edit, each logged. Everything around it went through the 7-step gate:
`/kage/franky`, the w5 status widget, the CLI and the per-seat quota endpoints.

**The pitch took ten drafts and seven cold reviews.** Each review was measured in Chromium
against the real `serve._Handler`. Three reviews in a row got around a token allowlist, so
isolation became the sandboxed iframe (§9c). The server side landed separately. The index is
now served only as a document or frame navigation, and every other route refuses a foreign
`Origin` or a cross-site `Sec-Fetch-Site`. The CSP gains `frame-ancestors` for the editor's
webview, so the cockpit still opens in the Simple Browser panel. `widget_gate.py` gains six
reach rows, and its render pass refuses every request a widget didn't declare. **No machine
judges how a widget looks.** The checks answer only "can the backend give this?" and "is it
sealed, and does it show the data?".

**What the live runs found.** *Run 1* could not seal on the real `/kage/limits` fixture
(8 providers). The sealed test's click sweep reached only the first 20 elements, and the
first hidden total sat around element 61. Every earlier fixture had 1–2 providers, so
fixture size was an untested axis. `_reveal` now clicks a field's nearest ancestors first.
*The first quota job* kept 6 of 10 variants, and all six were poor: raw ISO timestamps, a
literal `true`, no bars. About 15 of its 31 tries repeated a defect already reported. That
produced **S8b**:
- a theme kit (`franky_theme.md`) in every prompt;
- design-first jobs, where Chirag picks a mockup before generation and the contract carries
  it as `spec`;
- a cap of two refine rounds on a spec job;
- an early stop when the same defect repeats.

The early stop worked live: two tries per variant instead of five. **The first U6 spec job
still gave up, 0 of 2, and the cause is the theme kit's design.** The kit tells the model to
*copy* `kLeft`, `kPct`, `kClock` and `kDay`. The model called them without copying them, so
the first field threw a `ReferenceError` and every later hook stayed empty. The sealed
test's defect text named the empty hooks but not the thrown error, so the retry had nothing
to act on. Both defects are recorded in the cycle doc and not fixed here.

**The per-seat Claude quota endpoints are new**: `/kage/claude-quota/uni` and `/pro`. The
seat is detected from the response itself. **Known gap:** each seat reads a fixed keychain
slot, so after an account switch both seats read "not active". The next fix is to pick the
slot by the seat that answers.

## [0.74.0] — 2026-11-05

**Cycle 87 — w4v1, the provider quota widget, and the seam that made a second widget
possible.** Orbit (Cycle 80) shipped with one widget in its catalogue, and that was not only a
scope limit: three of its mechanics — latching, rigid cluster drag, rigid render clamp — are
built for N widgets and could not be tested with one. Cycle 80 left its M12 mutation surviving
on purpose for exactly that reason. This cycle adds the second widget and closes all three.

**The seam (S1+S2).** Catalogue entries became pure data: `build`/`count` are quoted names
resolved through a module-level `FN` table, so a catalogue can be validated without executing
it. A boot loop throws on any unregistered name, because quoting turns a parse-time
`ReferenceError` into a silent `undefined`. w1 is delimited by `WIDGET-w1-START/END` so a later
generator can rewrite one widget without reparsing the file. Alongside it,
`scripts/probes/widget_gate.py` — an acceptance gate with a static pass and an optional
Playwright render pass, tested on both sides of its verdict (mutants it must reject, honest
edits it must accept) after five adversarial rounds, each finding a defect inside the previous
round's fix. Its first real catch was in shipped code: Orbit's drag ghost read
`CAT[kind].w`, a field that does not exist, so the latch dropzone's width was the string
`"undefinedpx"`.

**w4v1 (S3–S6).** Reads `/kage/limits` read-only and draws one row per provider: a state mark,
a fixed-width name, a 10-part bar that starts at the same x for every row on one shared scale,
and the count. Providers with several models get a dropdown, collapsed by default; open state
survives a full re-render. The fetched JSON is validated as untrusted input, names reach the DOM
as text only, and there are no data-driven style writes (D5d), which let the gate's dead
`RUNTIME_TOKENS` exemption be deleted after measuring that dropping it changed nothing. The row
form (D5g) was chosen from three rounds of rendered alternates; the first two were rejected
because no form separated words from bar or started every bar at one point.

**An environment test against the real ledger found four things no fixture could.** Run on a
second, temporary server with the Orbit layout set in memory only, every row, count and bar fill
matched values computed from `/kage/limits` beforehand — and it surfaced three defects, all
fixed and mutation-tested: the legend said "in use" for a key that is only *set* (five
configured endpoints answer 404), now "key set"; the hover close button overlapped the header
badge by 7px; and the anchor clock was Cycle 80's hardcoded `7:55 / sun 28 sep`, now live local
time. Chirag's own look at a ~541px window found a fourth, also Cycle 80's: the clock and the
widget field shared `z-index:1`, so the clock painted *over* the widgets, contrary to Cycle 80's
own design that the clock is the ground. The fourth finding — a junk `totally` provider from a
2026-08-24 probe record — is left in the append-only ledger and recorded in `docs/backlog.md`.

**Tests.** Four browser tests for w4 and the fixes, plus three cluster tests: w4 latches onto w1
exactly one gutter away and pulls back out (the leftover singleton dissolved), a cluster drags
as one rigid body sampled mid-drag, and a cluster is clamped as one body on a narrower window.
**Cycle 80's M12 now fails a test**, as do "the handle moves alone", "never latch" and "never
dissolve". Three pitch cold reviews found 54 defects (22 HIGH) across drafts 1–3, including the
same undercount shape three times running. 1787 passed, 5 xfailed. See
`docs/cycle-87-w4v1-provider-quota.md`.

## [0.73.0] — 2026-10-18

**Cycle 85 — an FM name stage in the two-pass gate.** The privacy gate could never find a
person's name. Its 33 `_PII_PATTERNS` all match *structured* values — identity documents,
phone formats, cards, credentials — and no regex finds a name, so "Dr. Meenakshi Iyer asked
about the deadline" reached a cloud provider with the address masked and the person not. This
cycle adds a third pass that can, using Apple's on-device `fm` CLI, and ships it **off by
default** behind a new `gate_name_detection` key.

Every flag in the locked invocation (`fm respond -g --no-stream -m system --schema`) is
load-bearing. Greedy sampling makes the detector deterministic by construction rather than by
hope — it was measured disagreeing with itself 1-in-198 under default sampling. The prompt's
explicit "organisations, products, places and course codes are NOT person names" is mandatory,
not polish: the generated schema marks the array required, so without it the model returns the
nearest proper noun rather than nothing. A side-by-side re-run of the same 66-case corpus
through the old and new invocations (396 live calls) is what settled the design — the shipped
one misses 0 of 61 names and over-flags 2, the old one misses 2 and over-flags 0, and for a
*privacy* gate the first trade is the right one.

**FM's return value is treated as untrusted input**, which was the correction the pitch's own
cold review most needed. Three defects were reproduced live before the design changed: a
surname masking ahead of the full name, leaving the given name in cleartext while the mapping
reported success; an empty string compiling to a regex that matches at every position; and a
returned token lifted from inside an existing placeholder, producing a permanently unresolvable
`[PERSON_1]`. Names are now shape-validated, capped, and sorted longest-first before any one
becomes a pattern, and the pattern is word-boundary wrapped **only when both ends are
alphanumeric** — the all-or-nothing form was measured making `"Iyer Jr."` structurally
unmatchable, which let a shorter nested name partial-mask it.

Two decisions are worth recording. A detected PERSON is **never queued and never
allowlistable** (D3) — not on a privacy argument but on asymmetric reversibility: adding the
queue entry later is one line, while un-writing months of an accumulated contact graph is
impossible. And the stage **fails open** (D2), because `fm`'s licence is versioned and an OS
bump needs fresh interactive acceptance; fail-closed would hard-block every gated dispatch in
kage until someone was at the keyboard. Degradation is therefore announced rather than
inferred: a `gate_name_stage_unavailable` audit record covering all 22 call sites (the only
indicator at the 19 with no provenance surface), a `name_detection` provenance field at all 4
provenance sites, and a `kage doctor` row shown only when the flag is on.

**Four cold reviews, and the two whole-cycle ones found that every HIGH defect was a design
error rather than generated code.** Three shared one root cause: `None` meant both "ran and
found nothing" and "did not run", so a batch over the name cap and an empty input each
reported `ok` while masking nothing and writing no audit record — firing on exactly the
large, name-dense inputs the cycle names as its coverage gap. A fourth had a *returned* error
preserve carry-forward while a *raise* dropped it, un-masking a name the gate had masked on an
earlier turn. A fifth found `fm_names_schema.json` untracked by git, which would have left the
stage permanently broken on a fresh clone with no test noticing.

The reviews also falsified **eleven factual claims in the cycle's own pitch**, all corrected in
place: a "re-grepped every provenance-emitting dict" assertion written after grepping a single
file (which is how the `serve.py` provenance dict was missed — both reviews caught it
independently), a claim that `Config.data` returns `{}` under every failure (a valid-JSON
non-object parses fine and returns a non-dict, which made the gate *raise* with the flag off),
a context-ceiling measurement whose artifact no longer exists and which did not reproduce, and
eight smaller count and line-number errors. Flag-off behaviour was then *measured* rather than
asserted: a 600-document differential against the previous code across three config states,
**0 divergences** in both the returned tuple and the queue rows written.

26 mutations are killed, each tied to a test. The whole-cycle review found 12 more that
survive — including the detection prompt itself and the `--schema` path, both with no coverage
— and those, an unreachable rule-4 guard, a carried-name cap disabled by construction, and the
absence of a request-level FM deadline are all recorded in `docs/backlog.md` rather than
quietly shipped. One Definition-of-Done item is left unticked: there is no gate-level test that
over-budget text skips the stage and emits the audit record.

1759 tests across 45 test files. See `docs/cycle-85-fm-name-stage-in-the-gate.md`.

## [0.72.0] — 2026-10-10

**Partial-status release, the same pattern as `0.60.0`/`0.61.0`/`0.69.0`/`0.71.0`:**
Cycle 59 Stage 59.3 is complete; Cycle 81 rode along unfinished because commit order
forces it, and its own docs still read PITCH / partly built. Nothing in Cycle 81 is
claimed as shipped here.

**Cycle 59 Stage 59.3 — markdown tables in the cockpit renderer.** `renderMarkdown` gains
GFM-shaped table support: a `tblDelim`-gated Phase A detector, a `_cells` splitter that
honours `\|` escapes, per-cell inline formatting in Phase B, and a Phase C emitter that
clamps every row to the header's column count and wraps the table in a
`.tablewrap` scroll container. Phase B's extraction was proved **behaviour-neutral across
all 176 corpus documents (0 changed)** before anything table-shaped was added. CSS lands on
**both** `.answer` and `.mbrief`, which is not cosmetic — scoping it to `.answer` alone left
tables unstyled in the morning brief, an INVARIANT ENUMERATION failure of exactly the shape
Cycle 80 recorded one cycle earlier.

**Eight independent cold reviews, and the last one forced a revert.** The first six found
the *gate* defective, always in one shape: an assertion or a verdict that could not fail,
verified by an instrument whose own coverage was never verified — reviews 4, 5, 6 and 7 each
found the defect inside the previous round's fix. Review 7 then found the first genuine
renderer defect of the cycle, and review 8 found that it was not a defect at all: the
"fix" destroyed table content on any table holding an all-dash placeholder row (2,455
divergences across a 20,000-document differential fuzz, never emitting *more* content than
before), and the behaviour it corrected is **GFM-conformant per cmark-gfm and mistune**.
Reverted. The justification had been "0 of 396 corpus tables affected" — a correct
measurement whose own instrument, eight lines above it in the probe's header, says the
corpus cannot answer questions about model output.

**Security.** Five live-XSS implementations were found across reviews 6-8, every one passing
the then-current case suite: header cell from the raw unescaped line, then the same bug
rotated to the last header cell, the last body cell, rows after the first, and finally
interior columns. The root cause was the rule, not the instances — `§4.3` said each construct
gets "an escape check: **a table cell**", singular, and the suite had positive evidence for
exactly one cell position. The rule is now an enumerated axis
(`{header, body} x {first, middle, last} x {escape, format}`) that names its own remaining
edges rather than waiting for them to be discovered. **99 renderer cases; all 17 known wrong
implementations die, each by exactly one case.** The shipped renderer was correct throughout
— every finding was in the evidence, not the code.

**The dev-workflow gate bent twice, both logged.** Local authored the renderer, the CSS and
every test row; cloud's reviews caught defects by *execution* that reading would have missed,
including an inverted condition that would have emptied every table body and a bounds guard
that dropped the last row of every table ending at end-of-input. Two narrow exceptions were
granted for mechanical delivery failures — the harness's raw-interpolation contract, and four
missing closing brackets — after re-dispatches degenerated rather than converged.

**Known and written down rather than fixed:** the new CSS has zero test coverage, including
the `.mbrief` rule that counteracts an `overflow-wrap` value another test enforces; the
fence x table axis has zero coverage; `--selfcheck` is a smoke test and is now described as
one, after four stronger phrasings were each falsified by the next review.

## [0.71.0] — 2026-09-29

Two cycles, shipped together because commit order forces it: Cycle 59 Stage 59.2 landed
first and three Cycle 80 commits sit on top of it, so no tag can cover one without the
other. Both bodies of work are complete — this is not a partial-status release like
`0.60.0`/`0.61.0`/`0.69.0`, where a cycle shipped half-finished.

**Cycle 59 Stage 59.2** (built by a separate concurrent session) closes the third of four
markdown-correctness stages: depth-aware nested lists, `<hr>`, and blockquote. Local (Qwen3)
produced correct code on the **first dispatch for all three code chunks**, and improved on
the spec in one place — using `/^\s*/` in the indent helper where the spec said `/^[ \t]*/`,
matching the `ul`/`ol` regexes already in the file. Every real defect that run was in
*cloud's own test-tuple specs*. The stage's standing finding is the uncomfortable one:
**ten deliberately-wrong implementations were built across three review passes, and every
one passes all 57 existing renderer cases** — the shipped suite protects against none of
them, which is the whole argument for why each stage's own cases are the only real gate.
Stage 59.3 (tables) remains PITCH, not started, with no open blockers. Confirmed by grep
rather than by the doc: `cockpit.html` has no table rendering of any kind.

**Cycle 80** adds a second cockpit layout, shipped dark. A new `cockpit_layout` config key
defaults to `"rails"`, so the cockpit in daily use is unchanged unless opted in; only
`"orbit"` selects the new `src/kage/static/orbit.html`. The filename is chosen from two
hardcoded literals, so config input selects but never constructs a path, and the CSP header
and token substitution apply on both branches. The Orbit surface is a magnetic widget
workbench — whole-slot latching driven by a closed-form critically damped spring, so a
120Hz ProMotion frame and a 60Hz frame follow the same trajectory. Widget W1 reads live
todos from `/kage/today`: dates are parsed in local time (`new Date(y, m-1, d)`, never the
whole string, which UTC-parses to the previous day in Boston), todo text reaches the DOM
only through `createTextNode`, and segment colour is keyed by a hardcoded identity rather
than a response field, because the colour is written into `style.cssText`. Layout positions
moved from viewport fractions to **pixels** — two widgets latched exactly one gutter apart
came back `12 × (W'/W)` apart at any other window width, silently breaking the one invariant
the latching mechanic rests on — with the storage key bumped to `.v3` so the old fractional
values are ignored rather than misread, a loader that validates every entry rather than just
the array wrapper, and a render-time rigid-body clamp that never rewrites what was stored.

**What the cold reviews caught.** A pre-commit pass found two real defects. `_read_morning_brief`
had started lifting a `YYYY-MM-DD` prefix out of a todo's text into its own field, and the
shipped rails cockpit renders `t.text` but not `t.date` — so a dated task silently lost its
date in the surface actually in daily use. That is an INVARIANT ENUMERATION RULE failure that
never fired, because a JSON field set was not recognised as an invariant with call sites; one
`grep -rn "kage/today" src tests` lists both consumers in under a second. The second was a
comment promising "never crash the cockpit" above a loader validating only `Array.isArray` —
the same class as the `arm_reaches_network` "fail-closed" claim corrected a day earlier, and
the second confidently-wrong fail-safety comment found in one cycle.

**What mutation testing caught that review did not.** Deleting the overdue branch in
`bucket()` — the two lines that stop a past-dated task falling outside the visible week —
survived every test. Three review passes, a green suite and clean lint had read past it,
because the branch exists to stop something *disappearing*: no exception, no wrong value,
just a missing row nobody counted. One mutation still survives deliberately: restoring the
widget kind to the cluster bucket key is undetectable while the catalogue ships one widget,
so no cluster can exist to tear. Recorded as a gap rather than papered over.

**The DST boundary was shipped unverified and is now measured.** `scripts/probes/probe_orbit_dst_window.js`
extracts the real date functions out of `orbit.html` rather than testing a retyped copy,
discovers transitions from the tz database instead of hardcoding them, and checks 43 windows
against an independently computed noon-anchored expectation. Clean in all 10 zones tried,
including `Australia/Lord_Howe`'s 30-minute DST shift and `Pacific/Chatham` at +12:45. Its
positive control fired with 817 failures. That control was itself wrong first: it reported
zero failures in eastern zones and the probe declared itself blind, when in fact the
UTC-parse bug is *unreachable* west of Greenwich — conflating "cannot see" with "nothing
there" would have left the five most hostile offsets unchecked behind a responsible-looking
guard.

1625 tests across 43 test files (AST), 1635 collected; full suite green, `ruff` clean. See
`docs/cycle-80-w2v1-cockpit-orbit.md` and `docs/cycle-59-cockpit-markdown-correctness.md`.

## [0.70.1] — 2026-09-27

Cycle 59 Stage 59.1 — cockpit markdown correctness, part two of four. Closes D4/D5/D6:
inline `` `code` `` containing an underscore no longer gets spuriously italicized, `__dunder__`
identifiers in prose no longer produce malformed interleaved `<em>`/`<code>` tags, and
`a * b * c` no longer triggers italic. A per-segment `shield()`/`shelf`/restore mechanism with
flanking rules on both italic delimiters replaces the old bare `.replace()` chain and its
bespoke link-placeholder scheme, affecting roughly 40 of 99 real stored model answers as
measured at the stage's original 2026-08-11 drafting (the live corpus has since shrunk to 4
documents, likely from an unrelated DB migration — noted, not chased here).

The stage's own pitch document was caught fabricating an execution history for this exact
code — one line claimed "40 committed cases, zero failures," another claimed "35 total cases"
for the same run, an internal contradiction proving neither run had happened. An independent
cold review caught it and rejected a shortcut that would have applied the "already tested"
code directly; the real sequence instead wrote the 18 new test cases first, confirmed they
failed against the *old* code in exactly the documented way, then applied the fix and
confirmed all 40 renderer cases (22 pre-existing + 18 new) pass. A mandatory security cold
review (this surface renders untrusted model output straight into `.innerHTML`) found no
escape-invariant bypass, measured ReDoS resistance live (50K-char adversarial runs, 0–6ms),
and named one real, bounded, low-severity limitation — the restore step matches shield tokens
by pattern rather than by binding to their origin call, always substituting that call's own
already-escaped content and never raw attacker HTML. A second, consolidated whole-feature
review re-ran the suite independently, diffed the applied code against the pitch line-by-line,
and caught the one thing still wrong: the release commit's own prose repeated the fabrication
pattern in miniature, stating "1595 passed" where the real, independently re-run count is 1596
— fixed. Full suite: 1596 passed, 5 xfailed, zero regressions. Stages 59.2 (nested lists,
`<hr>`, blockquote) and 59.3 (tables) remain open; see `docs/cycle-59-cockpit-markdown-correctness.md`.

Also closes 12 of 16 Definition-of-Done items for Cycle 70 (one-tap phone button + away-mode
hardening), all doc/verification work with no production code change: every "done" claim was
re-checked directly against the live `scripts/away-mode.sh` rather than trusted from prose,
the mandatory B6 security cold review of the SSH remote-dispatch mechanism ran clean (no
command-injection, log-injection, or privilege-escalation path; one accepted architectural
gap named), and five corrections the cycle's own account had fully diagnosed but never
actually logged were retroactively recorded to `kage-corrections`. The three remaining items
(a home-screen-widget live check, a phone Settings-app reading, a Termux SSH session)
structurally require the physical phone and are unstarted; see
`docs/cycle-70-phone-button-and-away-hardening.md`.

## [0.70.0] — 2026-09-18

Cycle 75 — device awareness. Cycle 74 gave the Vivobook a real path to the Mac's one kage
instance, and that quietly broke an assumption every prior cycle had gotten to take for
granted: with one client machine, "stayed fully local" and "nothing left the device you're
sitting at" were the same claim. With two, they came apart, and nothing in the warm-context
tier, the provenance frame, or the receipt said so. Asked directly, kage answered honestly
that it had no such fact — correct behavior, but the fact itself was simply missing.

The obvious fix — read `self.client_address` in `serve.py` — is provably useless, measured
live rather than assumed: a purpose-built listener showed a genuinely-local request and one
tunneled from the Vivobook through `ssh -L 11435:127.0.0.1:11435` producing **identical**
`client_address` and `Host` values. This isn't a quirk to patch around; it's what SSH port
forwarding *is* — the daemon opens the forwarded connection from its own loopback, so a remote
client is indistinguishable from a local one at the network layer, by design. That measurement
reframed the whole cycle: the serving machine is a near-trivial constant (one instance, by
Cycle 74's own design), but the client's identity has to come from somewhere other than the
network, and every candidate mechanism has a real weakness. Two independent subagent cold
reviews on the pitch caught three real defects before any code existed — an overstated claim
about which headers `serve.py` already reads, a genuine 5th provenance-construction site the
invariant count had missed, and a missing 4th mechanism option — plus a follow-up finding
tying that option's own ceiling back to a live incident (a second, independent kage clone that
briefly existed on the Vivobook).

**Slice 1** gives the serving machine a warm fact (`produce_serving_host`, `socket.gethostname()`
wrapped the same defensive way `produce_machine_state` already is). Registering a 6th sync
producer broke a test hardcoding the kernel's total fact count at eight — a real regression
from the cycle's own planning gap, caught by running the full suite rather than the targeted
file, the same discipline that also caught the doc-count enforcement floor firing exactly as
designed.

**Slices 2 and 3** implement D1 (a client-declared identity via a new `X-Kage-Client` header,
defaulting to `"unknown"`, never `"local"`) and D2 (reword the receipt in every
non-confirmed-local case, not only when a remote device is positively known) — both locked by
Chirag after the pitch's recommendation. `client_device` threads through all five
provenance-construction sites, including the non-streaming `/v1/chat/completions` path the
invariant count had almost missed. Slice 3, marked security-critical since it changes what
kage *asserts* about egress, got its plan cold-reviewed by an independent subagent *before* any
code was written — a discipline that found 5 real gaps a code-only review couldn't have:
a missing doc-count-sync step, prose-only test descriptions risking a test that passes for the
wrong reason, an imprecisely-stated mutation (the review surfaced the actually sharp one — a
missing/falsy `client_device` silently read as `'local'`), no adversarial/XSS test despite the
security label, and an unresolved wording question flagged rather than silently decided. Both
mutation-tested afterward exactly as predicted.

**Slice 4** extends the same fix to the CLI via `SSH_CLIENT` — a real fact `sshd` sets itself
from the TCP peer address, not a self-report, making this a genuinely easier case than the
cockpit's tunnel-indistinguishable one. Inspecting the target files before dispatching surfaced
an independent instance of the same defect class: `kage status`'s own "everything local —
nothing has left this Mac" line made the identical false-by-omission claim the cockpit receipt
made, undiscovered until this slice touched the same code for an unrelated reason. Fixed the
same way, with the same honest default.

What this cycle deliberately does not close, recorded rather than silently shipped: no
client — not even the Mac's own cockpit — currently sends `X-Kage-Client`, so every cockpit
session today reads `client_device: "unknown"` and gets the hedged wording, including the
single most common case. A naive fix (hardcoding `'local'` in the cockpit's own fetch call)
would be actively wrong, not merely incomplete — the identical `cockpit.html` runs on the
Vivobook too, over the same tunnel that made the network layer useless in the first place.
Designing how the one client that genuinely could self-declare safely learns to do so is a
named follow-on, not this cycle's job. 1591 tests across 41 test files. See
`docs/cycle-75-device-awareness.md`.

## [0.69.0] — 2026-09-18

Cycles 72 and 74 together — both are connectivity-and-control cycles, and their commits are
genuinely **interleaved** (Cycle 74's Slices 0 and 2b sit below all four Cycle 72 commits;
Cycle 74's cockpit fix sits above them), so there is no commit at which one cycle is complete
and the other absent. Tagging them apart would produce a tag whose name claims one cycle
while its tree contains both — the same reasoning that bundled Cycles 53+54 under `0.53.0`
and 52+57 under `0.56.0`. **This is a partial-status release**, like `0.60.0` and `0.61.0`
were: what is genuinely unfinished is listed at the end rather than quietly omitted.

**Cycle 74 — the Vivobook as a thin client.** Chirag asked whether a Windows laptop could
talk to the Mac's kage instead of cloning the repo and running a second instance. A second
instance is the thing to avoid, for concrete reasons and not stylistic ones: the markdown
memory under `~/.kage/memory` would fork with nothing in kage to reconcile it, the identity
wall and the `audit.jsonl` egress record would both split (half a record is worse than none,
because it reads as complete), and Qwen3 14B would double onto hardware that already treats
the Ollama slot as contended. One instance, many clients is the correct shape, and Cycle 69
had already proved it with the Pixel — this cycle repeats it for a device with a real
keyboard and a real browser, which makes the *cockpit* reachable in a way a phone never did.

**Slice 3 was closed before a line was written**, and how it closed is the point: the first
`Get-PnpDevice` probe for a USB4/Thunderbolt controller returned empty and was **discarded as
inconclusive rather than recorded as a negative**, because no positive control had been run.
The re-probe with a control settled it — the X1502ZA has no USB4/Thunderbolt, so plain USB
cannot carry a host-to-host IP link, and **D2 (the CIDR question) was withdrawn entirely**:
the SSH `from=` restriction is untouched for this whole cycle. Measurement also refuted the
premise that a wired link would cut debugging time — SSH connection multiplexing is roughly
10x faster than cold handshakes and costs nothing.

**Slice 0** adds `scripts/vivobook-check.sh` and its selfcheck: a Mac-side health check that
deliberately **never pings the Vivobook**, because Windows Defender blocks inbound ICMP by
default — measured as 30 packets, 100% loss, while `arp -n` resolved the MAC perfectly, so a
`phone-check.sh`-style probe would have reported `UNREACHABLE` on a completely healthy link.
Two independent review passes on the applied code found two real defects: a **cross-line glob
match**, where `[[ "$blob" == *X*Y* ]]` let bash's `*` span the embedded newlines of a whole
`netstat` dump and conflate two unrelated lines into a false positive (fixed by iterating
line-by-line at all three call sites), and a **silent false PASS** in the selfcheck's own
ping-guard, where a CWD-relative path made `grep` fail with file-not-found and that was read
as "pattern absent." Reintroducing the ping check is confirmed to fail the selfcheck.

**Slices 1 and 2 are live-verified, with pasted evidence rather than description.** Slice 1 is
one generated key appended with the **unchanged** `from="192.0.2.0/24,127.0.0.1,::1"`
restriction and **zero** `sshd_config` edits, since `AllowUsers` is scoped by user+CIDR
rather than per key; a real `kage recall` ran from the Vivobook and returned real retrieval
results, which also settles **D1** — the key is a general, separately-revocable shell key,
proven by an arbitrary command executing rather than just a login succeeding. Slice 2 puts the
cockpit on the Vivobook over `ssh -L 11435:127.0.0.1:11435` with **`serve.py` not touched at
all**, and that claim is computed rather than asserted: `git log 988cb53^..HEAD --
src/kage/serve.py` is empty and the file was last modified by Cycle 66. A tunnelled connection
genuinely arrives on loopback with `Host: localhost`, so both of Cycle 36's guards are
satisfied as written. Three of Slice 2's four done-conditions were observed — page loads,
chat round-trips, receipt renders, and the streaming path proven live by a *mid-stream*
provider failure surfacing in place (`Provider 'mistral' request failed: HTTP Error 429`,
reachable only on the streaming path).

**D6 was answered yes, and the deciding argument was not the one it was framed on.** D6 was
originally a check-quality question. What actually settled it was workflow: with SSH running
only Vivobook→Mac, every Windows-side command had to be hand-pasted between machine and
session, which made diagnosis impractical. Installing Windows' own OpenSSH **Server** inverts
the trust direction so a Mac session drives the Vivobook directly. A **separate** key
(`id_ed25519_kage_vivobook`, so the Vivobook stays independently revocable), an inbound
firewall rule scoped `-RemoteAddress 192.0.2.0/24` and IPv4-only, and `ControlPersist` on the
Mac side. One finding runs against the expected direction and is recorded because of it:
**the Vivobook's posture here is better than the Mac's.** Windows Firewall defaults inbound to
**deny** — which is why port 22 was unreachable until a rule was added by hand — so its
`[::]:22` listener stays blocked even though the machine holds a public `2601:` IPv6 address.
That is precisely the exposure still open and untested on the Mac, where the application
firewall is off entirely.

**The cockpit's Windows rendering**, reported by Chirag during the first real Vivobook
session, came down to two genuine CSS defects, both cross-platform but only *visible* on
Windows. `.mbrief` forced a horizontal scrollbar because the unbreakable path
`~/.kage/state/morning/personal.md` has a wider min-content than its 174px column — fixed
with `overflow-wrap: anywhere`, deliberately `anywhere` and **not** `break-word`, since only
the former reduces min-content width and the column is sized by that minimum (Qwen3's first
attempt chose `break-word`, which would have left the overflow in place). And `cockpit.html`
had **no scrollbar styling whatsoever**, so Windows drew thick light-grey classic bars over a
dark UI while macOS's zero-width overlay bars hid the omission for every prior cycle — now
`scrollbar-width: thin` on the universal selector (the property is *not* inherited, so a
`:root` rule would miss every nested scroller) plus an inherited `scrollbar-color` built from
`var(--faint)` so the light theme still resolves. `scrollbar-gutter: stable` was considered
and **rejected**: it reserves gutter on macOS too, making the Mac worse to tidy a Windows
detail. The remaining `devicePixelRatio` 1.25-vs-2.0 crispness gap is hardware and is not
fixable in CSS. Verified live over the DevTools protocol: overflow 28px → **0**.

**A claim made during that diagnosis is retracted rather than deleted**, because the reason it
was believed is the durable part. Three cockpit sections — the entire right rail, the bottom
status bar, and four header icons — were reported missing on Windows and described as "roughly
a third of the cockpit unreachable." All three were **artifacts of a DPI-unaware screenshot**:
Windows was at 125% scaling, so `Screen.PrimaryScreen.Bounds` reported 1536x864 against a real
1920x1080 panel and `CopyFromScreen` **cropped** the top-left region instead of scaling the
screen, covering only CSS x 0–1229 of a 1528px viewport. Disproven two independent ways — a
DPI-aware recapture via `SetProcessDPIAware`, and a CDP `Runtime.evaluate` returning
`bodyGridCols: "256px 972px 300px"`, `railRightDisplay: "flex"`, `mq1120: false`,
`docScrollWidth == docClientWidth`. The generalizable pattern is in `docs/backlog.md` and the
`kage-corrections` log: the existing rule that *a null result from an unvalidated probe proves
nothing* covers only half the danger, because a **detailed, self-consistent** result from an
unvalidated probe is worse — it looks like data.

**Cycle 72 — network fallback, shipped as Travel Mode.** Slices 0 and 1 only. Slice 0's
`scripts/net-guard.sh` is a pure observability log (SSID via `ioreg`, gateway via
`route -n get default`, reachability via `ping`), live-verified against a real active Pixel
hotspot the Mac happened to be on. Slice 1's `scripts/travel-mode.sh` is the fallback itself,
and its shape came from Chirag resolving all three of the cycle's open questions plus a
fourth: it is **toggle-gated rather than always-on** ("we can build on the travel mode, that
is when we carry pixel and macbook together"), **Travel Mode being ON is the consent** for an
automatic network join, the hotspot **stays on** while enabled, and the way back is
**manual hotspot-off** rather than an automatic return — deliberately, since only one network
was in range to test against. The watchdog polls, and on two consecutive failures joins the
Pixel SSID via `networksetup -setairportnetwork`, whose **output and exit code are never
trusted** (it prints failure and exits 0 regardless), then waits and re-probes to find out
what actually happened. Core logic was decomposed into a testable `_watchdog_step(fail_count)`
before any test was written, which is why both join outcomes are covered by a call-counting
fake. Selfchecks: 13/13 for Travel Mode, 9/9 for net-guard.

**What is genuinely NOT done**, stated rather than omitted: Cycle 74's Slice 2b (a launchd job
for `kage serve`) is built and 8/8 tested but **not installed** — and the macOS 27.2 reboot on
2026-09-18 killed `kage serve` and proved the need, so **D4 remains formally open** with its
argument now stronger than when it was written. Slice 2's remaining two done-conditions (the
thinking panel observed streaming *progressively*, and a screenshot) were never observed and
stay unticked. `PasswordAuthentication` on the Vivobook is still commented out and therefore
defaults to **yes**, where the Mac is key-only. `docs/device-vivobook-connectivity.md` is
unwritten. Cycle 72's Slices 2, 3 and 4 are not started, and its real network-join behaviour
is selfcheck-verified only — no live join has been performed. Five reusable gotchas from
Cycle 74 are recorded in its cycle doc rather than left in a transcript.

1578 tests pass (5 xfailed), `ruff` clean.

## [0.68.0] — 2026-09-16

Cycle 69 — lid-closed operation with the phone as remote control — the first release to
document away mode at all. `scripts/away-mode.sh` has existed since 2026-09-06 and none of
its commits ever reached this file. The ask, in Chirag's words, was that the lid can close
and everything else still works, controlled from the phone. The answer is plain SSH over the
LAN, not exposing the cockpit: no new server code, more capability, and key possession as the
gate. `sshd` is hardened to key-only auth with `AllowUsers` limited to the LAN and loopback,
made urgent by finding it listening on tcp6 while the Mac holds public IPv6 addresses with
the firewall off. Every key additionally carries `from="192.0.2.0/24,127.0.0.1,::1"`, so a
stolen phone off the LAN cannot use it. Verified live from the Pixel on 2026-09-13 through
Termux, with a key generated on the phone: `away-mode.sh on`, lid physically closed for
about 23 minutes with a Mac-side logger sampling every 30s and no gap, the watchdog
heartbeat written with the lid shut, then `off` from the phone.

That live run found that `away-mode.sh on` **had never worked on any machine**:
`sleep_disabled` piped `ioreg` into `grep -q` under `pipefail`, `grep -q` exited at the
match, `ioreg` died of SIGPIPE, and the pipeline returned 141 every time (30/30), so `on`
always reverted itself. Fixed in `sleep_disabled`, `on_ac_power` and `net_healthy`, with a
5000-line mock that fails against the old code while both existing one-line mocks never
could. Cold review found two more real bugs, both fixed: the watchdog could cut the very SSH
session controlling it by cycling Wi-Fi during a WAN-only outage (new `lan_healthy()` skips
the radio cycle while the gateway still answers), and the watchdog ran unsupervised under
`nohup` (now a launchd job, `dev.kage.away.watchdog`, following `kage monitor`'s
`MONITOR_JOBS` pattern). Also three `((var++))` counters that `set -e` could treat as
fatal from zero. Five cold reviews in all; selfcheck at 64/64 at release.

These changes were first committed in `6616e49` on 2026-09-15, in the same commit as
Cycle 70 and 71 work on the same scripts (the phone button, battery auto-off, the live-state
widget). That work is inside this tag but belongs to those cycles, which are still open and
get their own entries when they close. Left open and tracked in `docs/backlog.md`: reaching
the Mac from off the LAN (hit for real the day this closed, from a guest Wi-Fi), whether
port 22 is reachable from the internet over IPv6, and a live watchdog recovery with an SSH
session open. No `src/kage/` change; pytest unchanged at 1575 passed, 5 xfailed. See
`docs/cycle-69-lid-closed-remote-control.md`.

## [0.67.0] — 2026-09-16

Cycle 67.1 — attribution hardening — five real defects a post-execution code review of
Cycle 67 found, all independently re-verified against live code and runtime behavior before
being fixed, and none caught by Cycle 67's own tests: two are in code paths those tests
structurally could not reach, because every test mocked the very thing that breaks. The
sharpest, F1, is a live crash (`KeyError: 'by_model'`) in `get_correction_rates()` on any
machine where `get_claude_usage()` returns one of its two early-exit shapes that omit
`by_model` entirely (Claude Code not installed, or no transcript files found) -- it now
returns the note-derived models with `rate: "insufficient_data"` instead of raising. F2
guards both the note-directory walk and the `notes._save()` call site against a raised
`OSError` -- a transient failure looking up the active model (a transcript rotated between
`glob()` and `.stat()`, realistic under concurrent sessions) could otherwise abort the write
of the correction note currently being saved; the walk now degrades to `unknown`, and the
call site now omits the `cloud_model` field rather than losing the note. F3
closes a test-isolation gap: two tests believed they were reading a fake `~/.claude` but
were actually reading the real one, via `claude_usage._claude_dir` -- a new autouse fixture
isolates it for every test, not just the two that happened to notice. F4 fixes a false
membership check that could count another project's notes toward `kage-corrections`'
correction rate, verified against a real `init_schema()` database per the REAL-SCHEMA TEST
RULE. F5 widens the trailing-256KB transcript read to retry further back, up to a stated
cap, when the tail window yields no usable model line, instead of silently returning
`unknown` for a session that is demonstrably active. Every fix is mutation-tested --
reverting it fails exactly its own test, no others. A sixth finding, `get_correction_rates()`
re-scanning every note on every call with no cursor, is a real future concern but not a live
defect (nothing currently polls it) -- deferred to `docs/backlog.md` rather than fixed here.
1575 passed, 5 xfailed; `ruff check src/kage` clean. See
`docs/cycle-67.1-attribution-hardening.md`.

## [0.66.0] — 2026-09-11

Cycle 67 — cloud-model attribution for `kage-corrections` — closes a real gap in the
mistake log CLAUDE.md calls "the deliverable; the code is the byproduct": six different
Claude models have authored turns in this repo's own sessions, and until now nothing
recorded which one made a given mistake. Ground truth comes from the transcript's own
per-turn `message.model` field, never from asking a model which model it is — proven live
this session that self-report only reads a string from its own system prompt, unrelated to
which model is actually answering. New `claude_usage.get_active_model()` reads only the
tail of the active session's transcript (files exceed 700MB on this machine) — scoped by
`CLAUDE_CODE_SESSION_ID` when present, falling back to most-recently-modified across all
projects only for a bare script invocation outside Claude Code. `notes._save()` stamps a
`cloud_model` frontmatter field on new `kage-corrections` notes only, via the same
lazy-import pattern the module already uses to dodge its `notes → claude_usage → privacy →
notes` circular dependency. `scripts/probes/backfill_correction_models.py` retagged 33
existing notes against real transcript data, after a `--dry-run` and a full backup of
`~/.kage/memory` — the earlier estimate of how many notes were even attributable (from
transcripts allegedly surviving only to 2026-08-06) turned out to be wrong when checked
directly at execution time; the real earliest surviving record is 2026-06-08, which meant
26 more notes were attributable than the estimate implied. `get_correction_rates()` gives a
per-model mistake rate, denominator from `get_claude_usage()`'s existing `by_model.requests`,
with an `insufficient_data` floor below roughly 20 requests and for any model that has since
rotated off the retention window entirely — reporting nothing there would misread as "never
used," which is false. Local is explicitly excluded from this measurement, per Chirag's own
direction — it is a constant background process, not a comparable axis here. One subagent
cold review on the pitch (6 defects — 2 fixed before code was written, 2 forcing a real scope
cut on the backfill's viability, 2 recorded as documented limitations); execution surfaced 5
more real defects on its own, the sharpest being a bare `except:` around
`datetime.fromisoformat` that would have silently marked all 34 in-window notes
unattributable had it not been caught. Backend only — no cockpit wiring in this cycle. A
follow-on hardening pass (Cycle 67.1) is planned, not yet executed, covering five defects a
post-execution review subsequently found; it ships separately. See
`docs/cycle-67-cloud-model-attribution.md`.

## [0.65.0] — 2026-09-05

Cycle 66 — hard ceilings on the agent path, plus identity scope closed on three
read surfaces (A6) — grew out of a full backlog inventory (66 open items) cut
down to a coherent four-slice theme. Slice 1 wraps the entire `/v1/agent`
request in a wall-clock deadline (`agent_request_timeout`, default 300s) on
both ends: server-side in `serve.py`'s `_handle_agent`, client-side via a
matching `AbortController` in the cockpit's `agentSend()`. Slice 2 adds an
inner deadline around the Ollama call itself inside `engine.run_agent`
(`agent_ollama_deadline`, default 150s), closing the gap behind a real
reproduced 3h11m hang — `urllib`'s own `timeout=` bounds only idle socket
reads, never total call duration, a mechanism gap `router.py`'s docstring had
named since 2026-07-07 without anyone acting on it. Both slices share one
construction, and getting that construction right took a real, self-caught
correction mid-cycle: the pitch's first version of the fix wrapped
`ThreadPoolExecutor` in a `with` block, which looked correct and passed a
naive test, but `Executor.__exit__` calls `shutdown(wait=True)`
unconditionally — live-reproduced (1s deadline, 3s induced stall) showing the
`with` form still blocks the caller for the full 3s despite the exception
firing on time. The fix drops the `with` entirely: a bare executor with an
explicit `shutdown(wait=False)` on timeout. The first test written to prove
this was itself wrong for a subtler reason on the server side — a single
client request's own latency can't observe a still-blocked server thread once
its response has already been written — caught only by mutation-testing the
test against a live-reintroduced `with`-block regression, not by review.
Slice 3 gives `kage websearch status` an honest third line distinguishing "the
server answers" from "the server returns results," after a dead SearXNG
backend was found reporting `reachable: yes` on every query. Slice 4 adds an
optional `identity` parameter to `webapi.get_queue`/`get_audit`/
`get_wall_integrity` (default unfiltered, zero behavior change for every
existing caller) and then wires that into Cycle 61's previously-deferred
`_VIEW_HANDLERS` screen-context dispatch, closing the exact cross-identity
leak vector that dispatch's own comment had named as its upgrade path. Two
mandatory security-critical cold reviews ran on this slice (one on the core
identity parameter, one on the wiring), both independently reproducing the
fix's mutation tests themselves rather than trusting the write-up; both
passed clean. A fifth, consolidated whole-feature review across all four
slices then found two documentation-drift issues — a stale "still open" note
in `docs/backlog.md` and a stale comment in `cockpit.html` both describing the
pre-Slice-4 world — no functional defects. Along the way this cycle also
corrected a false claim in `docs/backlog.md` itself: real `audit.jsonl`
carries an `identity` field on almost none of its records, the opposite of
what the doc had asserted, logged as a separate open instrumentation gap
rather than silently believed. 1531 tests (39 files); see
`docs/cycle-66-ceilings-and-identity-scope.md`.

## [0.62.0] — 2026-08-29

Cycle 64 — `kage serve`'s error diagnostics — plus three small, independently-found
bug fixes from the same day's backlog triage.

Cycle 64 set out to fix backlog item B4 (Chroma staleness → `kage serve`'s 502s,
diagnosed in Cycle 51) and instead found the recorded root cause does not reproduce:
7 live probes against a copy of the real index (`add`, `delete`, `delete_collection`,
a full `reindex --force` + repopulate, 8-thread concurrency) all read back correctly.
The real blind spot was `serve.py`'s own exception handlers — every `except Exception`
swallowed the failure with no traceback and no audit record (`traceback` wasn't even
imported), so the original 502s were real but their trigger was never captured. New
`_Handler._log_serve_failure()` writes a `serve_request_failed` audit record (endpoint,
identity where in scope, exception type/string, full traceback) at all 4 relevant sites,
before returning the existing, unchanged client-facing error — a pure diagnostics
addition, zero behavior change. B4 is reopened in `docs/backlog.md` with the full
reproduction table rather than left silently believed-fixed. Two independent subagent
cold reviews on the pitch (round 2 requested even after round 1 came back clean); one
cold-reviewed defect in the review's own proposed test (a real client/server race,
live-reproduced with debug prints before being fixed with a deterministic poll loop).
5 new tests in `test_serve.py`. See `docs/cycle-64-serve-error-diagnostics.md`.

Also this session: the dev workflow's step 1 was corrected, at Chirag's explicit
direction, from "cloud writes the code, local transcribes it" to "cloud writes a
natural-language task description, local implements it" — transcription produces no
signal `kage learn`'s correction log can act on; a real specification does. Codified
into `.claude/skills/dev-workflow/SKILL.md`. The three fixes below are the first slices
run through the corrected workflow, each with a genuine local-authored defect caught,
logged to `kage-corrections`, and fixed by re-dispatch rather than by cloud editing the
file directly:

- **`identity.py`'s `migrate_identity_axis`** guarded its `INSERT`/count SQL against
  `identity='personal'` specifically instead of "any identity already exists" —  a plain
  `kage migrate` could add a spurious `personal` row to a note already scoped to a
  different identity. Fixed at both sites (`identity.py:131`, `:138`); the regression
  test needed one re-dispatch after local invented nonexistent `memories` columns on its
  first attempt, caught against `store.py`'s real `CREATE TABLE` per this repo's
  REAL-SCHEMA TEST RULE. Found live while running `kage migrate` to close a real index
  gap (29 notes missing from `memory_projects`, 36 from `memory_identities`).
- **`arms.py`'s gmail arm** listed the bare word `"reply"` as a trigger keyword, false-
  firing on ordinary sentences that happened to contain it. Removed; the other
  email-specific keywords are untouched.
- **`retrieval.py`'s `_search_vec`** passed `limit<=0` straight through to ChromaDB's
  `query(n_results=...)`, which raises an unhandled `TypeError` (e.g. `kage ask --limit
  0`). Now returns `[]` gracefully, matching the existing empty-collection guard's style.

1504 tests pass (+ 5 xfailed, Cycle 63's diagnosis-only markers, untouched by this
release).

## [0.61.0] — 2026-08-28

Covers Cycle 38 **Phase 2b** — the 17 remaining root commands. Combined with `0.60.0`
below, this closes out the entire `cli.py` package split: only B1a (converging
`ask`/`chat`/`kage_ask` onto `engine.answer_once`) remains open from Cycle 38 Part B, and
it is real, unfinished semantic work, not a mechanical leftover — CLAUDE.md/README.md say
so explicitly.

Phase 2b (17 steps, `df50240`..`a3b4e99`, plus a final doc-sync commit) moved every
remaining root command — `serve`, `where`, `reindex`, `migrate`, `code`, `remember`,
`list`, `recall`, `import`, `init`, `use`, `forget`, `status`, `learn`, `chat`, `doctor`,
and finally `ask` — into its own `cli/commands/<name>.py`, ascending by size, `ask`
deliberately last. Planned in a dedicated plan-mode session with two rounds of
independent cold review on the plan itself (the second explicitly requested even after
the first came back clean); the per-command-file layout was chosen over a
domain-grouped alternative after real deliberation on which serves the 14B local model
that writes this code better — per-command wins because it is a total, exception-free
mapping with nothing to infer, matching the convention Phase 2a already set.

`ask` (Step 17, 345 lines — the largest single command in the codebase) carried the
phase's flagged highest risk: `_session_approvals`, a module-level mutable dict nine
tests monkeypatch, where a re-export alias would have silently defeated test isolation
instead of failing loudly. It got a second, dedicated cold review beyond the standard
per-step one, which independently re-derived the reach-back mechanism from first
principles and proved it live with its own reproduction rather than trusting the
reasoning — all nine protecting tests pass. Two real bugs were caught and fixed during
`ask`'s move, both self-caught before either review ran: four router-module symbols
(`_classify`/`_candidates`/`_local_eligible`/`_triage_simple`) looked safe as direct
imports by analogy to `_resolve_context`, but 18+ tests patch them via
`monkeypatch.setattr(cli, ...)` specifically, which only a call-time `_cli.X(...)`
reach-back can see; and `ask` itself needed a function-object re-export the plan's own
site survey had incorrectly ruled unnecessary, caught by a test doing
`inspect.getsource(cli.ask)`.

`cli/__init__.py` shrank 1679 → 330 lines across the 17 steps — only app assembly and
the shared re-export/shim surface remain. 1487/1487 tests pass throughout every step;
`ruff check src/kage/cli/` carries the same single pre-existing, unrelated finding,
unchanged at every step; `kage --help` stayed byte-identical to the pre-Phase-2b
baseline across the entire sequence. A consolidated cold review over the whole phase's
diff (`5d29274..HEAD`) found no additional defects.

## [0.60.0] — 2026-08-26

Covers Cycle 38 **Phase 1 and Phase 2a only** — the `cli.py` god-module split. Phase 2b
(the 17 root commands) and B1a (converging `ask`/`chat`/`kage_ask` onto
`engine.answer_once`) remain deferred; this release does not claim the whole cycle is
done, and CLAUDE.md/README.md say so explicitly.

Phase 1 (11 steps, `8e79d32`..`9d7d84c`) pulled the last of `cli.py`'s substrate out to
sibling modules with zero behavior change per step: path constants onto
`runtime.config` (Step 1); `_connect`/`_config`/`_post_json`/`_read_body`/`_read_section`/
`_new_id` retired entirely in favor of the modules that already existed to hold them
(Steps 2–5); the reranking/FTS/vector search cluster consolidated into `retrieval.py`
across five sub-steps after the first attempt undercounted its own call sites (Step 6,
6a–6e); cloud dispatch and answer generation split into `cloud.py`/`answer.py` (Step 7);
`_triage_simple` joined its already-router-resident siblings in `router.py` (Step 8);
identity-axis migrations moved to `identity.py` (Step 9); the reindex pipeline became a
new `index.py` module (Step 10); and `_save` — the last real-logic function left in
`cli.py` — moved to `notes.py` (Step 11, closing Phase 1).

Phase 2a (13 steps, `129bd29`..`3767c7e`) converted `cli.py` into a package
(`cli/__init__.py` + `__main__.py` + `commands/`) and moved all 11 Typer sub-apps
(`privacy`, `mcp`, `allow`, `sensitive`, `scout`, `arm`, `websearch`, `calendar`,
`identity`, `librarian`, `monitor`) into `cli/commands/<name>.py`, one file per sub-app,
one commit per step, smallest and lowest-risk first. Two deliberate exceptions to
ascending-size ordering: `mcp` (the smallest sub-app) was pulled forward to prove the
one `_cli.`-reach-back pattern this split needs on the smallest possible body before
scaling to ten more moves; `websearch` and `monitor` needed function-object re-exports
(`from kage.cli import websearch_install`, `monitor_run`, etc.) since a handful of tests
call those functions directly rather than through `CliRunner`. `arm`'s move surfaced a
real, if minor, dead-import bug ruff's own submodule-import tracking couldn't see:
`urllib.parse`/`urllib.request` became genuinely unused in `cli/__init__.py` once
`arm_auth` moved out, but the still-used `urllib.error` kept the base name `urllib`
looking used to `ruff check` — cleaned up in the same commit. `cli/__init__.py` shrank
2502 → 1679 lines across the two phases.

Every one of the 24 steps got its own independent subagent cold review before commit —
every single one passed clean on the first attempt, no fix-then-recommit cycle needed at
any step, a first for this refactor. The plan itself (not just the code) went through two
rounds of independent cold review before execution began, per Chirag's explicit request;
the second round's only finding was a stale line-number reference in a doc the plan was
already touching for an unrelated line. 1487/1487 tests pass; `ruff check src/kage/cli/`
carries exactly one pre-existing, unrelated finding, unchanged at every step.

## [0.59.0] — 2026-08-24

Covers Cycle 62 — test-harness integrity, closing out the `TEST_TARGETS.md` probe
campaign's real finding: the harness scoring generated test scripts couldn't tell a real
test from one that cannot fail. The campaign had reached "101/106 checked," but only 72 of
those marks had verifiable evidence behind them — 31% of generated probe scripts (32 of
103) asserted only on a subprocess's exit code, because that was literally what the old
pass criterion rewarded. Two changes close the gap. First, `cloud.py`'s three dispatch
functions (`_dispatch_claude`, `_dispatch_openai_compat`, `_dispatch_gemini`) gain an
optional, keyword-only `response_format` parameter, threaded through the full call chain
(`cli._call_cloud`/`_call_cloud_chat` → `cloud.CloudClient.complete()`), letting the
harness request schema-constrained JSON (`{code, behavior_asserted, failure_mode}`)
instead of parsing free text — live-verified against OpenRouter, Mistral, and Gemini's
real wire shapes; Claude's dispatch fails loud with `CloudError` rather than guessing an
unverified shape, since claude isn't in the harness's generation pool and no
`ANTHROPIC_API_KEY` was available to check one live. Second, a new AST-based junk
detector (`scripts/probes/self_correcting_pipeline.py`) statically rejects a generated
script whose only failure-detecting logic checks a returncode, with nothing asserted
against real content (stdout/stderr/a file/a literal value) — structural rejection before
a junk script ever reaches execution, not a post-hoc grade.

The detector itself is the story of this cycle: it survived **four** independent
adversarial review rounds after first "working," each one finding a real bug the prior
rounds missed, live-reproduced before and after each fix. Round 1 found the naive
per-line returncode check completely missed the dominant `if x.returncode != 0:
sys.exit()` idiom (condition and exit on separate lines) — two already-checked items,
`probe_target_30.py`/`probe_target_33.py`, had passed on nothing at all. The AST rewrite
that followed missed the ternary idiom (`"PASS" if <check> else "FAIL"`, 22 of that
rewrite's own 32 flagged files were false positives) and was trivially defeated by the
near-universal `if __name__ == "__main__":` guard being read as "real content." Round 2
fixed both, then missed a 2-hop boolean-flag chain (`safe = not leak; leak = "write" in
out or "write" in err`) in a real generated script. Round 3, the mandatory consolidated
pre-PR review, found `ast.walk`'s traversal is breadth-first, not source order, so a
shallower-but-earlier assignment could be silently picked over a deeper-but-textually-
later one that was the actual final value. Round 4 — run fresh, deliberately not trusted
as "already reviewed," after the cycle doc had first been marked complete — found the
name-resolution helper had no function/scope boundary at all: an unrelated, even
never-called, helper function reusing a flag name like `ok` could hijack resolution of
the real check in either direction. Fixed with a new `_scope_of` helper (a manual
parent-scope descent, since `ast` gives no parent pointers) restricting resolution to the
enclosing function or module of the usage site. Every round's fix was re-verified against
all prior regression cases plus a full 103-file corpus re-scan before being trusted; the
final corpus count (16/103 flagged as returncode-only junk) was unchanged across rounds 3
and 4, confirming neither of the last two bugs had actually corrupted a real
classification — both were latent risks for future generated code, not silent damage
already done.

Running the fixed detector as a full static sweep over the campaign's 80 then-checked
items (not a sample) reopened 14 more genuine false passes on top of the 12 already
caught live via targeted re-runs, plus 3 items that had been checked on nothing at all
and 9 more whose generation providers (`openrouter-fast`, `gemini`) turned out to be
dead (confirmed live via direct `HTTP 404`s). Honest completion number, restated in
`TEST_TARGETS.md`: **66 of 106 (62%)**, not the campaign's believed 101/106. D8's
originally-planned fresh 15-item live control-set re-run was replaced, by explicit
agreement, with a write-up of the already-gathered static-sweep-plus-two-live-runs
evidence — the control set had been mostly overtaken by the same-day fixes, and the full
static sweep is stronger evidence than a fresh sample would have been. Full suite: 1480
passed throughout.

## [0.58.0] — 2026-08-22

Covers Cycle 61 — live screen context, giving kage's chat endpoint an on-demand, live
screen-read capability so answers can be grounded in what's actually on screen instead
of the model guessing. New module `screen.py`: `capture()` reads the frontmost app via
macOS Accessibility, falling back to OCR for Electron apps with empty AX text — a real
timing spike found the combined AX+OCR cost is ~0.4-0.5s, not the multi-second risk that
had deferred this decision twice, so both run together by default rather than behind a
gate. `to_prompt_block()` wraps untrusted AX/OCR text in `guard.neutralize()`, checks
captured text against the identity registry's stored accounts for a cross-identity
mismatch, and always renders either real content or an explicit `"[screen content
unavailable]"` marker — never silent omission, since a feature that silently returns
nothing on failure reintroduces the exact "kage guesses with zero signal" bug this cycle
exists to close. A second leg lets the cockpit self-report its own state: it sends a
view id, never data, and `webapi.get_screen_view()` re-derives that panel server-side
through a closed dispatch dict. Both legs join into the prompt `context` in `engine.py`
(`_prepare`/`answer_once`/`answer_stream`, behind a new `screen_context_enabled` config
flag, default off) and flow through the *same* `two_pass_gate` machinery as every other
kind of content on cloud dispatch — no bespoke egress mechanism, the explicit, discussed
choice over giving one input surface a stricter rule than everything else already gets.
Also fixes Cycle 43's OCR fallback, silently non-functional since it shipped (an import
of a `CoreImage` package that doesn't exist standalone; the real fix is `Quartz`, already
installed).

Two mandatory security-critical cold reviews (the cockpit-dispatch and engine-wiring
slices are explicitly marked trust-boundary in the design doc) each found and fixed a
real bug before shipping — this is the story worth telling, not a formality that passed
clean. The first, scoped to the dispatch/wiring slice alone, found `get_queue()` and
`get_wall_integrity()` are identity-*unfiltered* — every registered identity's data,
with no parameter to scope them — so the cockpit's self-report leg could have folded a
different identity's pending Librarian or calendar item into the active identity's own
cloud-bound context, the same class of leak Cycle 51's B4 fix closed on the chat-history
surface, reopened here because three earlier design-stage reviews examined only
client-injection trust for this leg, never cross-identity trust. Fixed by narrowing the
shipped view-id dispatch to `limits` only (provider call-counts, genuinely
identity-agnostic); `queue`/`wall_integrity` are deferred in the dict's design, not
deleted, until they're identity-scoped. A second, consolidated whole-feature review then
independently re-derived that fix from scratch rather than trusting the write-up —
confirmed live, via a spy on `two_pass_gate`, that a screen-sourced secret genuinely
never reaches the cloud sink raw — and caught two smaller gaps of its own: the new
`screen_context_used` provenance field reported "used" even when capture failed and
produced nothing but the bare unavailable marker, conflating attempted with succeeded
in a way that runs against Cycle 58's own receipt-honesty principle; and no test in the
suite proved screen content is actually gated before reaching a cloud destination — every
existing screen-context test used the local, ungated path only. Both fixed with
mutation-tested regression tests (reverting either fix is confirmed to make its test
fail). Local's Agent-mode endpoint failed pure shell/heredoc delivery mechanics twice
this cycle — same failure class as Cycle 55 — each a logged, Chirag-approved exception
letting cloud apply the already-fully-diagnosed fix directly; one dispatch attempt was
also blocked outright by a mechanism outage (`kage serve`'s per-process auth token isn't
persisted anywhere readable), resolved by a temporary, logged, reverted token override.
1472/1472 tests pass. See `docs/cycle-61-live-screen-context.md` and `docs/backlog.md`'s
2026-08-18/2026-08-22 entries for the full bug log and both review write-ups.

## [0.57.0] — 2026-08-11

Covers Cycle 58 — receipt honesty, closing backlog items A4 and A5 together (one
principle, two directions: A5's chat receipt understated real masking, A4's agent
receipt overstated what it knew). `arms._call_arm` gains a keyword-only `mask_map`
out-param so a network arm's own outbound masking event is captured instead of
discarded; `engine.py`'s `_prepare`/`_finish_buffered`/`answer_stream` thread it through,
so a local turn that triggers `browser`/`websearch` now reports the masking that
genuinely occurred instead of a hardcoded `0`/`[]` — confirmed via a live probe re-run
flipping from the bug to the fix. The cockpit's `receiptHtml` branches its egress copy
on `destination` so a local turn says "what the arm actually sent" instead of falsely
claiming cloud involvement or a restore that never happened. The separate agent-mode
receipt drops its hardcoded "nothing left your machine" — unverifiable by construction,
since `run_agent`'s return carries no network signal at all — for an honest "commands
not audited for network use," and its rendering is extracted into a testable
`agentReceiptHtml` function alongside `receiptHtml`, both now wrapped in
`CYCLE58-RECEIPT-START/END` markers matching Cycle 55's extraction-test pattern. Three
cold reviews: two on the pitch (one independently traced the seeding-collision risk
through `redact.py`'s placeholder-reuse logic; the other hunted for and ruled out any
existing test asserting the old buggy behavior), one on the applied code itself, which
caught a real defect the pitch-level reviews couldn't have — a new regression test
that passed even against the pre-fix code, because its chosen secret happened to be
re-maskable by the unrelated chat-layer pass regardless of whether the actual fix
worked. Rewritten and verified both directions (fails pre-fix, passes post-fix).
1430/1430 tests pass (1421 baseline + 9 new). See `docs/cycle-58-receipt-honesty.md`.

## [0.56.0] — 2026-08-11

Covers Cycle 57 (a Playwright browser-test harness) and Cycle 52 (the cockpit thinking-panel
streaming rewrite), which shipped together — Cycle 57 was built first, specifically to prove
Cycle 52's B4 bug before fixing it, so the fix landed against a guard that already existed and
already failed.

- **Added (Cycle 57):** `tests/test_cockpit_identity_switch.py` — a real Chromium, driven via
  bare `playwright` (deliberately not the `pytest-playwright` plugin — see the Fixed entry
  below), proving B4: switching identity mid-generation let one identity's Q&A leak into
  another identity's chat history via a closure that resolved the IIFE-scoped `history` array
  at push time, after a reassignment. Store-and-fulfill-later route interception holds a
  turn's response open while identity switches underneath it, then releases it — proven
  correct by direct execution after a `threading.Event` handshake was tried and empirically
  found to deadlock.
- **Fixed (Cycle 57, process-level):** `pytest-playwright`'s `page`/`browser` fixtures are
  session-scoped and leave an asyncio event loop marked `running=True` on the main thread for
  the rest of the pytest session, breaking every other test that calls `asyncio.run()`
  directly (`test_stream.py` and others) — a real, reproduced, order-dependent 70-test suite
  failure, not a hypothetical. Fixed by dropping the `pytest-playwright` dependency entirely
  in favor of bare `playwright`, managed manually (`with sync_playwright()`) and scoped to a
  single test function.
- **Added (CLAUDE.md):** the **FULL-SUITE VERIFICATION RULE** — a new test managing runtime
  state outside pytest's normal per-test teardown is not verified by an isolated green run;
  the full suite must be run, and where the state is order-sensitive, the new test run *ahead
  of* the tests most likely to be affected. Direct lesson from the `pytest-playwright` finding
  above, which an isolated run would never have caught.
- **Changed (Cycle 52):** the cockpit's `send()` now streams — `stream: true` +
  `stream_options: {include_provenance: true}`, consumed via `fetch` + `ReadableStream`
  (confirmed progressive in a real browser via a live W6 probe: chunk arrivals landed 5-11ms
  after a synthetic emit schedule, not buffered until close, despite HTTP/1.0 +
  `Connection: close` + no `Content-Length`). A collapsed-by-default "thinking" panel renders
  reasoning tokens live, created lazily on the first reasoning delta so a cloud turn (which
  never produces one) shows no panel and no fake activity, and persists after completion as
  `▸ THOUGHT FOR Ns`, still expandable. `replaceThinking`/`replaceThinkingError` now preserve
  and reattach the panel instead of wiping it. An `AbortController` (aborted by
  `__resetChatContext`) plus a `thread.contains(thinking)` guard, re-checked at every SSE
  frame boundary, close B4 for real — verified by removing Cycle 57's `xfail` marker in the
  same change and confirming the test genuinely **passes**, not xfails.
- **Fixed (Cycle 52, found in code review, not design review):** two bugs a dedicated
  post-implementation code-review pass live-reproduced that none of three pitch-level design
  reviews could have caught. (1) The composer's Enter-key handler never checked
  `sendBtn.disabled`, so pressing Enter twice fired two overlapping `send()` calls — harmless
  under the old buffered path, but this cycle's new single-slot `activeAbort` variable let the
  second call's controller silently clobber the first's, leaving an earlier request running
  unaborted and (live-reproduced) posting `history` in scrambled chronological order. (2) The
  thinking panel's elapsed-timer `setInterval` was only ever cleared via
  `replaceThinking`/`replaceThinkingError`, but every early-return guard in the streaming loop
  and the silent-`AbortError` catch branch bypassed both, leaking the timer forever on any
  identity switch mid-reasoning (live-reproduced: interval count rose and never dropped).
  Fixed with a one-line guard and a single cleanup line in `send()`'s `finally` block, which
  runs on every exit path — both fixes re-verified live afterward, 6/6 checks.
- Full suite: `1421 passed, 0 xfailed` (up from `1420 passed, 1 xfailed` — Cycle 57's guard
  test now genuinely passes instead of proving a bug exists).

## [0.55.0] — 2026-08-09

Lint config + dead code cleanup (Cycle 56) — re-cut out of Cycle 38's stalled §B3/§B4
scope, since Cycle 38's real premise ("lint is cheap, mostly auto-fixable") turned out
to be backwards: of 302 real `ruff` findings, 182 were the linter disagreeing with
deliberate kage decisions (local wall-clock timestamps, held file locks, fail-open
degradation boundaries), not debt.

- **Added:** `[tool.ruff]` config in `pyproject.toml` — pins `target-version` explicitly
  rather than relying on inference, declares `E402`/`ARG001` as `lint.external` (the only
  mechanism that actually protects load-bearing `# noqa` markers — `lint.ignore` does
  not), and records a reason against every one of the 182 suppressed findings instead of
  scattering undocumented `# noqa` comments across 37 files.
- **Fixed:** `kage learn --all` was a fully inert flag — its help text promised bypassing
  the no-corrections gate, but the flag was never read anywhere in the command body, and
  Monitor's own auto-trigger for Layer 6 learning called it on every run. Confirmed via a
  cold review of Cycle 22's own original design that the underlying skip behaviour was a
  locked, reviewed decision, not an oversight — deleted the flag itself instead of
  implementing the promise, updating all 10 references across `README.md`, `monitor.py`,
  and the test suite.
- **Fixed:** `gate.two_pass_gate`'s `interactive` parameter was dead API surface on the
  22-call-site egress invariant — never read in the body, zero callers anywhere. Deleted.
- **Fixed:** `monitor._maybe_trigger_learn` silently advanced its correction-count state
  even when the `kage learn` subprocess it spawned failed outright (a missing binary, a
  non-zero exit) — corrections were marked "learned from" and never revisited, with zero
  signal anywhere. Both the main and `--librarian` branches now check the result and only
  advance on success, auditing failures either way. The librarian branch's hardening was
  itself a gap the first implementation missed — caught by the mandatory security-critical
  cold review this slice required (it touches `two_pass_gate`), not by the pitch or the
  first pass of code.
- **Fixed:** `librarian._bootstrap_catalog` deleted (confirmed zero callers anywhere) and
  a maintenance hazard in `guard.py`'s `_ZERO_WIDTH_RE` — the injection-defense module's
  own zero-width-character regex was written using four literal invisible Unicode
  characters instead of `\uXXXX` escapes, in the one module whose job is stripping
  exactly those characters. Rewritten with a construction method that builds the escape
  tokens programmatically and asserts they're pure ASCII before use, after two separate
  drafts of the fix accidentally re-introduced literal invisible characters while trying
  to describe it.
- 95 mechanical `ruff --fix` auto-fixes (import sorting, `datetime.timezone.utc` →
  `datetime.UTC`, etc.) plus 23 hand-reviewed manual fixes (nested-`if` collapses,
  `itertools.pairwise`, `ClassVar` annotations on `serve.py`'s intentionally-shared class
  state, two collapsed `async with` statements) across ~30 files.
- **Added:** `ruff check` now runs in CI (`.github/workflows/ci.yml`), pinned to the exact
  ruff version (`ruff@0.16.2`) this cycle's numbers were verified against, sequenced after
  the lint fixes land so the baseline starts clean rather than red-then-fixed.
- Four independent cold reviews on the pitch before any code was written, plus a
  security-critical subagent review and a consolidated review after — between them they
  caught the `guard.py` no-op regression twice, a config mechanism (`lint.ignore`) that
  doesn't actually work, two ruff-count errors that survived all four pitch reviews
  (caught only by executing both parts of a two-part slice together instead of testing
  the config in isolation), and the librarian-branch hardening gap above. 1420/1420 tests
  passing, `ruff check` clean, `vulture` showing only its 3 known ADK/stdlib false
  positives.

## [0.54.0] — 2026-08-08

Cockpit markdown rendering (Cycle 55) — reverses a locked security decision from Cycle 51's
triage (item C4, "keep `textContent`") with a different, cheaper mechanism than the one that
decision was actually weighing.

- **Added:** `renderMarkdown`, a hand-rolled escape-first markdown renderer for cockpit chat and
  agent-mode answers, replacing plain `textContent` rendering. No new dependency — the earlier
  decision was specifically weighing `marked`+`DOMPurify` (a large third-party allowlist you'd
  have to trust and keep patched), not this. Safety is a one-line, structurally-provable
  invariant instead: `escapeHtml(raw)` runs first, before any markdown rule, so no rule can ever
  reintroduce a live tag from attacker-controlled text — verified against ~20 adversarial
  payloads (script tags, event-handler attributes, `javascript:`/`data:` URLs, attribute
  quote-breakout attempts) across two independent cold reviews plus a consolidated
  implementation review, all clean.
- Supports bold, italic, inline code, fenced code blocks, headings, ordered/unordered lists
  (merged into one `<ul>`/`<ol>`, not one per item), and `http(s)://`-only links (mirrors the
  existing `webapi._is_safe_url` pattern). Deliberately does not support checkboxes or tables —
  cut on measurement, not taste: 0 of 81 sampled real chat answers used either.
- Architecture is segment-then-substitute, not one chained regex pass: text is split into typed
  blocks first (paragraph/heading/list-item/fenced-code), then inline rules run per-block on
  plain text only, so a later rule can never match text an earlier rule already turned into
  HTML — the class of bug a flat regex chain is prone to.
- **Fixed (found in a consolidated implementation cold review):** an unclosed code fence (odd
  number of `` ``` `` delimiters — plausible from truncated model output) silently dropped
  everything from the fence onward, sometimes the entire message, with no indication anything
  was wrong. Not a security bug — escape-first held throughout — but the same silent-failure
  pattern this repo has closed before (Cycle 37, Cycle 45.2).
- 7 real bugs found and fixed across this cycle's build, all verified by actually executing the
  code, not by reading diffs: paragraph/blank-line text loss, a non-matching link regex, italic
  leaving literal delimiters visible, a trailing empty list item, a fixed link's own HTML getting
  re-mangled by the very next inline rule in the same pass, the unclosed-fence bug above, and one
  cloud-introduced bug in the test file's own generator (unescaped quotes breaking generated JS).
- `tests/test_cockpit_render.py` (new, 2 tests): extracts the live renderer from `cockpit.html`
  via marker comments, runs 13 cases through real `node` execution (skips gracefully if `node`
  is absent), plus one dependency-free structural assertion that `escapeHtml` is called before
  any substitution rule — the invariant the whole design depends on.
- **Fixed:** every push since `scripts/cockpit_live_test.py` landed had been silently failing CI
  in under a minute — its filename matches pytest's default `*_test.py` collection glob even
  though it's a manual live-test harness under `scripts/`, not `tests/`, with module-level code
  that unconditionally reads `~/.kage/config.json` (absent on a fresh CI runner), crashing
  pytest during collection before any of the real tests ran. `testpaths = ["tests"]` in
  `pyproject.toml`'s pytest config fixes it — the same class of fix as the two prior CI breaks
  in this repo's history, and the principled one: it protects against any future file anywhere
  in the repo accidentally matching pytest's naming convention, not just this one script.

## [0.53.0] — 2026-08-08

Scout resilience (Cycle 53) plus a hotfix that had already shipped live the
day before it was formally documented (Cycle 54).

- **Added (Cycle 53):** a provider fallback chain for Scout's Stage 3 cloud
  call — `scout.cloud_provider` now accepts a string (unchanged) or an
  ordered list; on failure, the next provider in the chain is tried, with
  every attempt audited (`scout_provider_failed`) and printed visibly. Fixes
  a real live failure (2026-08-06): a free-tier OpenRouter rate limit
  discarded an entire Scout run's local work — all 5 sources re-fetched, the
  local shortlist thrown away, every deep-fetch thrown away — because one
  remote call failed at the very last step.
- **Added (Cycle 53):** a pre-cloud checkpoint. The corpus is now persisted
  to disk (atomically, via the existing `warm.atomic_write_json`) after
  Stage 2 (deep fetch + local triage — the expensive part) and before
  Stage 3 (the cloud call). A failed Stage 3 no longer discards that work;
  the next `run` invocation auto-resumes from a fresh (24h TTL) checkpoint
  with a visible receipt, skipping fetch and shortlisting entirely.
- **Fixed (Cycle 53):** Scout's shell-llm dispatch (`claude-opus`/
  `claude-sonnet`) never raised on failure — a bare `subprocess.run` with no
  returncode check — so a fallback chain would have silently never fired for
  exactly the provider type most likely to need it (shared OAuth quota). Also
  silently ignored the configured `model`. Both fixed by deleting the inline
  reimplementation and delegating to `cloud._dispatch_shell_llm`, an
  existing, independently-tested primitive that already does this correctly.
- **Fixed (Cycle 53, found in a post-implementation cold review):**
  `_read_checkpoint`'s TTL/age computation lived outside the try/except
  guarding JSON parsing — a checkpoint `created_at` lacking a UTC offset
  parsed successfully as a naive datetime but crashed on subtraction against
  an aware `now()`, contradicting the function's own fail-open promise.
  Live-reproduced before and after the fix.
- **Added (Cycle 54, hotfix, shipped 2026-08-06/07):** `agent_bash_timeout`
  config key (default 120s) replaces a hardcoded 15s ceiling on cockpit
  Agent mode's bash tool, which was silently killing any real local task
  (`kage reindex`, `kage scout run`) that legitimately took longer.
- Three cold-review passes across this release (2 on the Cycle 53 design
  before any code existed, 1 on the applied implementation) found and fixed
  5 real bugs total before shipping. Full suite: 1411 passed (was 1394).

## [0.51.1] — 2026-08-05

Hotfix: grounds the cockpit Agent mode's system prompt (`engine._AGENT_SYSTEM`)
in the actual project, closing a class of confidently-wrong answers found by
live-testing `run_agent` against real tasks (Cycle 51.2, refining Cycle 51's
B1 from a hypothesis into a diagnosed-and-fixed item).

- **Fixed:** Agent mode had zero grounding in what kage's project actually is,
  so it filled the gap with generic priors — assuming Go instead of Python for
  test commands, inventing a nonexistent `kage note` subcommand, and (the most
  serious case) citing `kage doctor` output as evidence about `kage serve`'s
  HTTP endpoint, which `doctor` never checks at all. `_AGENT_SYSTEM` now states
  the project is Python/`uv`, gives a real (hedged, not exhaustive) CLI
  vocabulary with a `kage --help` fallback, states `kage doctor`'s actual scope
  boundary with a working `curl` example, and instructs the model to search
  `tests/` for a named topic rather than guess a path — stopping to ask when a
  search returns more than one candidate instead of silently picking one.
- **Added:** 8 new tests in `tests/test_agent.py` asserting the new prompt
  content, including one that actually executes the formatted `curl` example
  against a live mock server rather than just checking its text — the gap that
  let a real quote-escaping bug through two independent cold reviews' worth of
  drafting.

## [0.51.0] — 2026-08-04

Thinking-stream backend, plus a hotfix for a live HITL data-integrity bug
found while scoping the next triage cycle.

- **Added:** `answer_stream` now yields a terminal provenance frame
  (`destination`, `arm_names`, `egressing_arms`, `warm_facts_count`,
  `masked_count`, `egress_diff`, `provider`, `sources`) on every turn, local
  or cloud. Opt-in via `stream_options.include_provenance` in the request
  body (mirroring OpenAI's own `stream_options.include_usage` convention),
  so existing clients see no change. Cycle 32's asymmetric mask invariant is
  untouched — local answers still stream token-live, cloud answers still
  buffer-then-restore-then-yield exactly one content delta.
- **Fixed:** two CI failures, both macOS-only code added during the
  post-Kaggle push freeze with no platform guard, both invisible for 19
  cycles because CI never ran during the freeze. `pyobjc-framework-speech`
  had no `sys_platform == 'darwin'` marker and crashed `uv sync` on Linux
  (its sdist build calls `/usr/bin/sw_vers`); removed outright — unused in
  code and architecturally wrong for the locked voice design.
  `pyobjc-framework-vision` is genuinely used and is now platform-gated
  instead. `kage doctor`'s JXA automation check called `osascript`
  unconditionally, crashing with `FileNotFoundError` on Linux and reporting
  a false `ok: False`; now skipped when `osascript` isn't on the system.
- **Fixed (Cycle 51.1):** approving a **delete** proposal in the HITL
  approval queue silently wrote a junk note instead of deleting anything —
  every approval routed through `write_note`, a function built only for the
  create case, which never checked the proposal's `action`. New
  `librarian.approve(approval_id)` chokepoint reads `action` and dispatches
  to `write_note` (create, unchanged) or a new `_delete_approved_note()`
  (delete, new) — mirroring `forget()`'s DB-delete-then-commit-then-unlink
  ordering exactly, so a commit failure can never destroy the markdown file
  while the DB rolls back. The delete target is resolved exclusively from
  `note_json`, never the `approval_queue.note_id` column — `request_approval`
  always inserts that column as `NULL` regardless of action, only
  `stage_for_deletion` populates it, so reading the column would have
  silently no-op'd on an entire class of legitimately-shaped delete rows.
  The Librarian ADK agent's own tool list is deliberately left on
  `write_note`, unmigrated — giving the agent `approve()` would hand it
  `stage_for_deletion` → `approve()` as a real, unsupervised delete chain
  with no human in the loop. Four rounds of cold review (three pre-execution,
  one consolidated post-execution) caught, in order: an autonomy-widening
  contradiction in an early draft, two ordering bugs in the delete sequence,
  a doc-arithmetic mismatch, and a live-reproduced bug in the applied code —
  the delete path hardcoded the embed model instead of reading it from
  config, which would have silently broken vector cleanup on any system with
  a non-default `embed_model`. 11 new tests, 3 repointed; three mandatory
  meta-checks each broke the exact invariant on purpose, confirmed red for
  the predicted reason, then restored with a byte-identical diff.

## [0.49.0] — 2026-08-03

Cockpit bug-fix pass two — delete integrity, queue identity, receipt honesty.
Part two of three closing the 16-item bug list from Cycle 47.

- **Fixed:** `forget` was a partial delete that crashed on the rows it should
  clean, which made notes effectively unforgettable by the tool built to forget
  them. It now also clears `memory_projects`, `memory_identities`, and
  *undecided* `approval_queue` rows (`AND decision IS NULL`, so decided HITL
  history is preserved), and survives a missing markdown file.
- **Fixed:** `forget` unlinked the markdown file *before* `conn.commit()`, so a
  commit failure destroyed the source of truth while the index rows rolled
  back. Now committed first, unlinked second. Found by a consolidated cold
  review after the fix had been silently reverted during a meta-check — the one
  existing test raised earlier in the function than either line and could not
  distinguish the orderings. `test_forget_commit_failure_preserves_markdown`
  now covers exactly this path.
- **Fixed:** the cockpit queue drawer showed no identity for Librarian rows.
  `list_pending_approvals` now resolves the real write identity through
  `resolve_write_identity`, reporting `resolved` / `read_only` /
  `registry_corrupt` rather than guessing — and never raises, including on a
  syntactically valid but wrong-shape `identities.json`.
- **Fixed:** the chat receipt claimed "nothing left your machine" on turns
  where a network-reaching arm had run. New `arms.arm_reaches_network()`
  derives the fact from transport (`sse`/`browser`/`http`) rather than reusing
  `egresses_query`, which is a masking *policy* flag, not a network fact.
  Threaded through `engine._prepare` → `_finish_buffered` → the `/v1/chat/completions`
  provenance as `egressing_arms`.
- **Note:** `session_turns.note_ids` is deliberately left uncleaned by
  `forget` — it is conversation history, a record of what was retrieved at the
  time, not a live reference. Rewriting it would falsify that history.

## [0.48.0] — 2026-08-02

Cockpit bug-fix pass one — the first of three parts closing the 16-item bug
list from a 48-hour live-test session (Cycle 47).

- **Fixed:** test-suite state isolation — `tests/conftest.py`'s autouse
  fixture now redirects `runtime.config` to an isolated temp home instead of
  no-opping a single function reference. The suite had been writing real
  records into `~/.kage/audit.jsonl` and `privacy_queue.jsonl` on every run,
  because `librarian` and `claude_usage` bind `_write_audit` by value at
  import and the old stub missed them.
- **Fixed:** `_check_arm_health` honoured a hardcoded 10s timeout instead of
  the arm's own configured value — the calendar arm takes ~14s and was
  reporting permanently unreachable. Now `_resolve_health_timeout()`:
  coerced, validated, 30s default, 120s ceiling, with a bad value producing a
  distinct audited failure rather than folding into "unreachable".
- **Fixed:** cockpit truth bugs — one identity's chat thread no longer leaks
  into another's view on switch; the hardcoded false "identity personal"
  label is gone from Librarian/calendar APPROVE rows; `replaceThinkingError`
  escapes its input; a missing `min-width: 0` no longer clips the
  model-limits toggle.
- **Added:** Content-Security-Policy header on the cockpit response — a real
  bound on the blast radius of any future XSS, given the page can reach
  `POST /v1/agent`.
- **Added:** auto-growing composer textarea with an `isComposing` guard
  against premature IME submission.

## [0.46.0] — 2026-08-02

- **Added:** cockpit agent loop — kage's first local execution surface
  reachable from the cockpit. A Chat/Agent toggle routes to `POST /v1/agent`;
  `engine.run_agent` is a bounded ReAct loop (max 10 steps) over Ollama's
  tool-calling API with a single bash tool. A regex denylist blocks an
  explicit set of destructive commands before any bash call reaches the
  shell — a best-effort pattern guard, not a sandbox.

## [0.45.0] — 2026-07-28

- **Added:** calendar-write arm gains four optional fields — `all_day`,
  `availability`, `alarm_minutes_before`, `notes` — with backwards-compat for
  legacy proposals lacking them, plus the `kage calendar propose` flags to
  set them (Cycle 45.1; the CLI flags followed as a same-cycle completion
  once it turned out the backend shipped the fields but the command line
  never exposed them).
- **Fixed:** Scout silently dropped the source URL for every card it wrote.
  `_inject_sources()` now injects `**Source:** <url>` after each item header
  before both the file write and the Librarian deposit loop (Cycle 45.2).
- **Added:** Scout digest drawer in the cockpit — `get_scout_digest()` parses
  Scout's `.md` reports into tier-grouped cards behind `/kage/scout/digest`,
  with day navigation and expand/collapse detail (Cycle 45.3).

## [0.44.0] — 2026-07-26

- **Fixed:** the Claude quota widget collapsed the session and weekly windows
  into a single bar. `build_quota_map` now splits them into two separately
  rendered bars with reset countdowns.
- **Changed:** cockpit polls every 60s with an "updated Ns ago" ticker;
  listeners wired once at IIFE init instead of accumulating on every poll.

## [0.43.0] — 2026-08-02

Shipped in two slices — Slice A on 2026-07-25, Slice B on 2026-08-02.

- **Added:** Monitor data exposed to the cockpit via three read endpoints —
  `/kage/monitor/digest`, `/kage/monitor/activity`, `/kage/monitor/
  observations` — with identity scoping and safe param defaults (Slice A).
- **Added:** opt-in Vision-OCR fallback (`vision.py` / `_vision_ocr.py`,
  subprocess-isolated per the memory-leak invariant) for Electron apps whose
  AX tree returns no text. Gated behind `observe_vision_enabled`, run through
  `guard.sanitize_fact` before storage, injection findings audited (Slice B).
- **Added:** real JXA-based browser-URL capture for Safari/Chrome/Brave/
  Canary — previously a stub returning `None`. AX document capture via
  `kAXDocumentAttribute`. An mdfind-sourced "Files opened today" section in
  the daily digest.

## [0.42.0] — 2026-07-25

Covers Cycles 41 and 42, which shipped in one commit.

- **Fixed:** the model-limits widget's root cause — `get_limits()`,
  `get_openrouter_usage()`, `get_moving_line()` and `get_cloud_sparkline()`
  all read from `session_turns`, which only records `kage serve`/`chat` turns
  and silently missed every `kage ask` dispatch (166 real calls in the audit
  log, 0 in `session_turns`). New `_read_dispatch_turns()` reads
  `audit.jsonl` instead, covering all three dispatch shapes. Configured-but-
  unused providers now zero-fill instead of vanishing (Cycle 41).
- **Added:** real OAuth-backed quota readouts — `get_claude_quota()` reads
  the macOS keychain and calls Anthropic's `/api/oauth/usage`;
  `get_gemini_quota()` reads `~/.gemini/oauth_creds.json` and calls Google's
  quota endpoint. Both cached 180s on success, 30s on error for fast recovery
  from a 429 or a wifi drop (Cycle 42).
- **Added:** `tests/conftest.py` gains the shared `webapi_home` fixture and an
  autouse `_stub_write_audit` — the direct ancestor of 0.48.0's fuller
  test-isolation fix.

## [0.40.0] — 2026-07-20

- **Added:** real usage tracking — `claude_usage.py` scans
  `~/.claude/projects/**/*.jsonl` with an incremental per-file cursor
  (mtime_ns+size, 90-day rollover) and returns token aggregates across
  five_hour/day/week/total windows plus a per-family breakdown. New
  `/kage/claude-usage` route and cockpit widget.
- **Changed:** `get_openrouter_usage()` forwards daily/weekly/monthly spend
  and free-tier request count.
- **Known limitation:** Tier 2 OAuth blocked by Cloudflare — the cockpit
  carries an honest seam note instead of a fabricated number.

## [0.39.0] — 2026-07-20

- **Added:** Antigravity launcher arm — `kage code <folder>` launches
  Antigravity IDE with an identity-bound MCP server. `launcher.py` resolves
  workspace → identity/project (CLI flags → registry → `.kage` marker → HITL
  prompt), creates `kage.<identity>.<project>` profiles, and starts both
  IDE-agent and Claude Code MCP subprocesses with identity bound at server
  startup via `context._set_server_bind`.
- **Fixed:** `kage_recall` now runs `mcp_recall_gate` unconditionally at the
  MCP boundary (withholds `local_only`, masks PII). `kage_status` is
  identity-filtered.
- **Fixed:** `Store.connect()` gains `PRAGMA busy_timeout=5000`;
  `warm.refresh()` uses `fcntl.flock`.

## [0.37.0] — 2026-07-19

- **Fixed:** four silent-failure sites (fail-loud cleanup Part A). Monitor →
  Librarian deposit narrowed from `except Exception: pass` to an audited
  error with a visible warning; `librarian.write_note` was the only memory
  writer bypassing chunking, so notes over 6000 chars got silently
  head-truncated vectors — now chunked with per-chunk commits for
  partial-failure durability; `_call_arm_shell` timeouts append a
  `[TRUNCATED -- arm timed out]` marker instead of returning unmarked partial
  output; `_digest_impl` reads observation fields with safe defaults.

## [0.36.0] — 2026-07-18

- **Added:** cockpit ↔ backend wiring. `kage serve` now serves the cockpit at
  `GET /` (token injected server-side, Host-header allowlist for
  DNS-rebinding defense, `ThreadingHTTPServer` so rails poll concurrently
  without blocking chat). `webapi.py` provides 20+ backend functions
  including write endpoints that delegate to existing chokepoints.
- **Note:** `/kage/memory` applies identity-wall scoping only — deliberately
  not `_disclosure_gate`, since this is the owner's localhost, not a
  cloud-egress path.

## [0.35.0] — 2026-07-18

- **Added:** `kage monitor pause` / `resume` — non-destructive on/off via
  launchd unload without deleting plists. `monitor.py` exports
  `MONITOR_JOBS` as the single source of truth for the three labels.
  `kage monitor status` now reports `watching: yes / no (paused) / not
  installed`.

## [0.34.0] — 2026-07-13

- **Added:** FoundationModels opt-in triage backend — `fm.py`, a ~10-line
  subprocess adapter over macOS 27's on-device `fm` CLI, config-selectable
  via `auto_triage_backend`. Preceded by a 118-test live benchmark that
  dropped an entire daemon/socket/launchd mechanism after measurement showed
  no latency benefit. Deliberately does not touch `_scout_triage`, which is
  fail-open by design.
- **Fixed:** 8 findings from an independent code-review and live-testing
  pass.

## [0.33.1] — 2026-07-12

- **Fixed:** browser-arm block-page detection (`_is_blocked_page`) returns an
  honest "WEB SEARCH FAILED" marker instead of feeding a 40KB anti-bot block
  page to the model as content.
- **Fixed:** the anti-fabrication prompt clause propagated to `ask`/MCP
  arm-branch prompts — previously wired for `chat` only.
- **Fixed:** egress masking generalized from `sse`-transport-only to a
  transport-keyed default (`{sse, browser}`), closing a cleartext-egress gap
  for the browser arm.
- **Fixed:** `guard.neutralize` strips Unicode Tag, bidi-override and control
  characters.

## [0.33.0] — 2026-07-12

- **Added:** `websearch` arm — a self-hosted SearXNG queried over direct JSON
  HTTP (`_call_arm_http`, no Docker), lifecycle-managed via `kage websearch
  install/uninstall/status`. Deterministic "no results" / unreachable markers
  prevent the model fabricating results on a dead backend. Ambiguous search
  phrasing moved from the `browser` arm to `websearch`.

## [0.32.0] — 2026-07-11

- **Added:** chat face — `engine.py` (`answer_once` / `answer_stream`) and
  `serve.py`. `kage serve` starts a single-threaded, localhost-only,
  token-gated OpenAI-compatible `/v1/chat/completions` + `/v1/models`
  endpoint, kage's first direct-conversation surface.
- **Added:** idempotent `session._session_get_or_create` de-dupes resent
  turns and records real conversation history without an `IntegrityError`.
- **Security:** SSE streaming enforces an asymmetric mask invariant — local
  answers stream live and unmasked, cloud answers buffer-then-restore-then-
  chunk-once, so a masked token can never leak mid-stream.

## [0.31.0] — 2026-07-09

- **Added:** Layer 3a warm-context tier — `warm.py` / `warm_producers.py`, a
  TTL'd, identity-tagged fact cache at `~/.kage/state/warm.json` feeding a
  small always-on context bar into `ask`, `remember` and `chat`. Two-axis
  resolution: identity is declared-only (never inferred), project is
  inferable. Facts render through `guard.sanitize_fact` with budget and
  output-buffer reservation math, and a miss-metric surfaced in `kage
  status`.

## [0.30.0] — 2026-07-09

Cycles 30.1–30.3, shipped as one mini-series.

- **Added:** cost-aware routing — `_triage_simple` has local Qwen3 rate a
  query's difficulty 1–5 before `kage ask --auto` would route `code` or
  `reasoning` classes to premium cloud; a rating at or below
  `auto_triage_max_simple` down-routes to local instead. Fail-closed: any
  timeout, error or unparseable reply routes to cloud (Cycle 30.1).
- **Added:** inbound injection guardrail — `guard.py`'s `neutralize()`
  NFKC-normalizes, strips zero-width/bidi-override/control characters, and
  delimits untrusted arm/Scout content behind a random per-call sentinel with
  breakout-attempt detection. Wired at all 3 ingress chokepoints.
  `_scout_triage` adds a fail-**open** local intent classifier on the
  autonomous Scout path only — dropping fetched content on an Ollama hiccup
  would be a functional regression, so a degraded guard stays visible rather
  than silently absent (Cycle 30.2).
- **Fixed:** Scout → Librarian hand-off fail-loud — a blanket `except
  Exception: pass` in Scout's deposit-parsing loop narrowed to one that
  audits `scout_deposit_parse_error` while preserving partial counts, plus a
  visible warning and `scout_deposit_empty` audit event when a non-empty
  report yields zero deposited cards. Previously a parsing bug could silently
  drop an entire day's findings with no signal anywhere (Cycle 30.3).

## [0.29.1] — 2026-07-08

- **Fixed:** silent Ollama context-window truncation at the old 4096 default.
  New `ollama_num_ctx` config key (default 16384) threaded into every local
  generation call site — `ask`, `chat`, MCP `kage_ask`, and the Scout/Monitor
  ADK agents via LiteLLM. A runtime tripwire audits near-truncation
  generations and `kage doctor` gained a "local context window" check.

## [0.29.0] — 2026-07-07

Monitor's daily digest now feeds the Librarian directly — kage's own activity
becomes a memory candidate, not just Scout's research.

- **Added:** Monitor → Librarian pipeline (`_deposit_context_snapshot`) — the
  daily digest deposits a summary into Librarian's staging queue, gated by the
  same `kage librarian approve` checkpoint as Scout's findings (Cycle 29).
- **Fixed:** Librarian HITL approval flow — `list_pending_approvals` +
  inline approve/reject, closing a gap where pending items had no clean
  review path.
- **Changed:** `kage scout run` is now confirm-gated by default (`--yes` to
  skip), matching the caution already applied to other write-adjacent paths.
- **Fixed:** write-identity chokepoint (`resolve_write_identity()`) applied
  across all memory writers — previously only CLI callers routed through it;
  MCP `kage_remember` and Librarian's `write_note` could tag a note with a
  raw label instead of its canonical identity group, making it permanently
  unreachable. `kage identity repair` migrates any notes tagged before the
  fix; `kage doctor` gained an "identity tags canonical" check (Cycle 28.1).
- **Fixed:** Gemini key-in-header dispatch, calendar `reject()` guard,
  `chmod 600` on PII files, `observe.py` dead context tagging, Monitor
  shell-exec consistency.
- **Chore:** post-capstone hygiene — sanitized FTS5 queries in
  `locate_memory` (punctuated queries no longer raise
  `sqlite3.OperationalError`), approval-ID prefix matching in `write_note`,
  doc/gitignore cleanup.

## [0.28.0] — 2026-07-04

- **Added:** Identity Registry (`identity.py`) + `kage identity` CLI —
  CRUD over named identities, read-only identity class blocks write-permission
  arms, per-identity arm overrides (e.g. account-scoped Gmail/Calendar
  routing), identity groups (shared memory pool, distinct arm routing).
- **Fixed:** post-smoke-test hardening — arm timeout, read-only gate,
  identity-group edge cases.

## [0.27.0] — 2026-07-03

- **Added:** two-pass privacy gate (`gate.two_pass_gate()`) applied across
  all 11 egress sites — vault-value silent redaction (pass 1) + generic PII
  detection with allowlist/queue (pass 2). `kage allow` + `kage privacy
  review` CLI.

## [0.26.0] — 2026-07-03

- **Added:** calendar-write arm — kage's first WRITE arm. EventKit
  create-only (write access only), `propose → approve → execute` over
  human-readable markdown proposals, `kage calendar` CLI subgroup. Excluded
  from `_detect_arms`, HITL-gated, audited. Delete/reschedule deferred
  pending a signed-helper identity for full EventKit access.
- **Docs:** corrected 22 cycle-doc status lines to SHIPPED; fixed stale
  README/CLAUDE.md factual errors found in cold review.

## [0.25.0] — 2026-07-02

- **Added:** Librarian CTM learning — recent approved precedents injected
  as few-shot examples (MemAPO dual-memory loop).
- **Fixed:** asyncio shell-arm dispatch + `health_command` for osascript
  hangs.

## [0.24.0] — 2026-07-01

- **Added:** Librarian EPM learning — Librarian learns from its own
  *rejections*, distilling rejection patterns into its distill prompt.
- **Fixed:** hard-block `kage-corrections` from cloud egress.

## [0.23.0] — 2026-07-01

- **Fixed:** Layer 3e gate hardening — mask-at-dispatch. Condensed query +
  history + retrieved context now masked through one shared per-request map
  and restored in the response (closed the condensed-query cleartext leak);
  audit log emits `pii_type_counts` instead of placeholder labels.

## [0.22.0] — 2026-06-30

- **Added:** Layer 6 `kage learn` — ProTeGi prompt learning from the
  `kage-corrections` log; Monitor auto-triggers at 7+ new corrections.

## [0.21.0] — 2026-06-30

- **Added:** Layer 3e reversible PII masking before cloud dispatch —
  substitute-before-dispatch / restore-in-response; PII notes no longer
  withheld outright.

## [0.20.0] — 2026-06-29

- **Added:** Monitor cadence split — `observe` runs every 5 min (launchd
  `StartInterval`), `digest` runs 07:00 daily (`StartCalendarInterval`).
  Scout two-stage deep fetch (Jina / GitHub API / Reddit body).

## [0.19.0] — 2026-06-29

- **Added:** sensitive vault — user-defined regex PII patterns in
  `~/.kage/sensitive.json`; `kage sensitive list/add/scan`.
- **Fixed:** Scout/Librarian/Monitor pipeline gap fixes (10 structural gaps,
  G01–G10).

## [0.18.0] — 2026-06-29

- **Added:** Layer 4 multi-vendor router — keyword task-class routing
  (code/research/multimodal/reasoning/chat), config-driven table,
  `kage ask --auto`.

## [0.17.0] — 2026-06-29

- **Added:** Monitor agent (ADK `Workflow`) — macOS Accessibility (AX)
  daemon (`observe.py`) capturing app-switch/typing-pause events;
  `kage monitor observe/digest/run/install/uninstall/status/last`.
- **Fixed:** contextual API-key detection covering all current providers.

## [0.16.0] — 2026-06-26

- **Added:** Librarian agent (ADK `LlmAgent`) — 3e-gated distill-and-judge,
  HITL staging → approval pipeline, sole writer to permanent memory.

## [0.15.0] — 2026-06-25

- **Added:** Scout v1.1 — Tier 1/2 depth split, project-aware analysis,
  GitHub stats.

## [0.14.0] — 2026-06-25

- **Added:** Scout agent — proactive ADK pipeline (`ScoutBroad` local
  Qwen3 shortlists → `ScoutIntegrate` cloud writes digest), deterministic
  fetch across 5 public sources, `kage scout run/dry-run/bootstrap/status`.

## [0.13.0] — 2026-06-25

- **Added:** gmail arm (osascript/Mail.app, zero OAuth) + browser arm
  (Playwright MCP, headless stealth).

## [0.12.0] — 2026-06-19

- **Changed:** major modularity refactor — `cli.py` split into 16 modules
  behind injectable runtime seams; `ProviderRegistry` + `ArmRegistry`
  replace hardcoded dispatch; egress golden tests added.
- **Fixed:** UPI regex tightened (dropped false-positive IPv4 matches),
  privacy gate floor lowered to prefer over-withholding.

## [0.11.0] — 2026-06-16

- **Added:** MCP client + arm routing — `_detect_arms` keyword routing,
  `_call_arm` graceful fallback, audit log. Three transports: `shell`,
  `stdio`, `sse`. First live arm reads the local macOS Calendar via
  `osascript`/Calendar.app.

## [0.10.1] — 2026-06-16

- **Added:** active context — `kage use` / `where` + resolver, wired through
  CLI and MCP.

## [0.10] — 2026-06-14

- **Added:** stateful session engine + `kage chat` REPL, safe
  model-switching.
- **Fixed:** CI green; corrected Odysseus license fact (AGPL-3.0, not MIT);
  added kage's own MIT LICENSE.

## [0.9] — 2026-06-12

- **Added:** identity × project wall (Layer 3b) — the identity axis.
- **Added:** recursive chunking + bge-reranker retrieval (v0.8, bundled into
  this tag).

## [0.7] — 2026-06-10

First tagged release. Bundles the repo's genesis and the v0.1 thin slice:

- **Added:** local markdown source of truth, SQLite FTS5 index, project
  partition filter — `init`, `remember`, `recall`, `recall --pipe`, `list`,
  `forget`, `status`, `doctor`.
- **Added:** 3e disclosure gate (Layer 3e) — local-only notes hard-blocked
  before cloud dispatch.
- **Added:** CI (GitHub Actions, `uv sync` + `pytest`).
