# Cycle 62 — Test-harness integrity: make a passing probe mean something

*Status: **SHIPPED 2026-08-24.** Drafted 2026-08-21; v2 (2026-08-22) fixed a blocking scope
error round-1 cold review found in v1 (see "Dev workflow" below) plus several smaller gaps;
v3 (2026-08-22) fixed what a second, independent cold-review round found in v2 — a test
file that didn't exist, a self-contradictory numeric threshold, an under-argued egress
exemption, a stale `backlog.md` cross-reference, and a provider-count figure that conflated
two different things. Execution ran 2026-08-22 through 08-24: D1-D8 all implemented, D3's
core AST-based detector survived **4** independent adversarial-review rounds with real bugs
found and fixed each time (missing `ast.IfExp` support + a `__name__` false-negative; a
2-hop boolean-flag chain it couldn't follow; a breadth-first-vs-source-order bug in name
resolution; and a 4th round, run fresh AFTER the doc's Definition of Done was first marked
complete, that found `_resolve_name` had no function/scope boundary at all — a same-named
variable in an unrelated, even never-called, function could hijack resolution of the real
check in either direction. Live-reproduced both directions and fixed via a new `_scope_of`
helper that restricts name resolution to the enclosing function/module of the usage site;
full corpus re-scan afterward showed no change to the 16/103-flagged count or any of the
4 previously-fixed regression files, and the full suite stayed green at 1480). A full static
sweep found 14 more genuine false passes hiding among the
campaign's 80 then-checked items on top of the 12 caught live. Honest completion number:
**66 of 106 (62%)**, not the campaign's believed 101/106. Full suite: 1480 passed. Out of the
`TEST_TARGETS.md` probe campaign (2026-08-13 → 08-21), which reached "101/106 checked"
while only 72 of those marks had verifiable evidence behind them. The campaign's real
finding was not a kage bug — it was that **the harness scoring the tests could not tell a
real test from one that cannot fail**. This cycle is overwhelmingly about the harness, not
kage — one small, additive, backward-compatible parameter on `cloud.py`'s dispatch
functions is the one real kage-product exception (D1; the "Dev workflow" section spells
out exactly why and gates it properly). The kage bugs the campaign found as a byproduct
(calendar-queue HITL gap, `kage import` dedup) are deliberately NOT in scope here — see
"Explicitly out of scope".*

---

## Why this exists

The probe campaign generated 103 test scripts. Two distinct provider counts are in play and
this pitch previously conflated them (cold review, round 2): the scripts were *written by* a
rotating **generation pool** of 8 identifiers across 4 vendor families (OpenRouter, Mistral,
Fireworks, Gemini — see `PROVIDER_POOL` in `self_correcting_pipeline.py`), and separately,
Section B's 20 items *test dispatch to* kage's own configured cloud providers (a larger,
different list, including two now-dead slugs, `openrouter-code`/`openrouter-long`). The
campaign marked 101 of 106 targets complete. Auditing what actually backs those marks:

```
   Checked in TEST_TARGETS.md ......................... 101
     ...with a real pass record from the pipeline .....  72
     ...checked with NO pipeline evidence .............  29
        ...of which DEFINITELY bogus (failed in the
           buggy Antigravity run, never re-passed) ....   3   (#3, #5, #10)
   Probe scripts asserting ONLY on exit code .......... 32 of 103   (31%)
   Section-B items validated against providers that
     no longer exist after the 08-18 store loss ........ 9
     (verified precisely 2026-08-22 during D7 execution --
      #27-35; #20/#23 are a distinct, already-handled class:
      config present, underlying model 404-dead)
```

**The honest completion number is ~72, not 101.** Three independent rot sources: an early
batch runner that marked items complete on "did not raise" rather than exit code; a 31%
weak-assertion rate; and 9 provider-dispatch items whose provider configs are gone
(precisely re-verified during execution, correcting this pitch's earlier estimate of 10).

### Root cause — the harness rewards the wrong thing

`self_correcting_pipeline.py`'s pass criterion is, in full:

```python
if proc.returncode == 0 and not looks_like_cli_usage_error:
    return {... "status": "pass" ...}
```

A script that asserts nothing and exits 0 scores **identically** to one that genuinely
verified behavior. The cheapest path to "pass" for any model is therefore a test that
*cannot fail* — and that is precisely what 31% of them are. This is an incentive defect:
no amount of prompt guidance stops a model from taking the cheapest path to green when the
scoring function rewards it. Suggestive, not conclusive, evidence that prompting alone
won't close this: **12 prompt rules were added over the campaign and the weak-assertion
rate did not clearly move.** Measured across the rule additions:

```
   weak-assertion rate, SMALL prompt (~5KB, 12 fewer rules) ... 34%   (n=80)
   weak-assertion rate, BIG prompt (36-71KB at the time,
     all 12 rules; now ~107KB after a later 12th-rule add) ... 26%   (n=23)
```

n=23 carries a wide binomial CI (roughly ±18pp) that fully overlaps the 34% SMALL-prompt
figure — this is **suggestive, not proof**. The defensible claim is narrower than the one
this pitch's first draft made: adding rules did not produce a *clear* improvement, which is
enough to deprioritize prompt-shrinking as the primary fix, but it does not by itself rule
out prompt size as *a* contributing factor. D1-D4 are justified independently by the #61/#68
false-positive case studies below, not by this comparison alone.

Two live false positives this class produced, both found only by hand:

- **#61** — passed by asserting `returncode != 0` was "expected failure." The non-zero exit
  it saw was a *CLI usage error* (`Got unexpected extra argument(s)`) from passing an
  argument to a command that takes none. It never tested false-positive scanning at all.
- **#68** — passed by checking only that `kage calendar propose --all-day` exited 0. It
  never opened `kage calendar queue`, which is the surface the target names. The real bug
  it was supposed to catch was sitting there the whole time (now logged separately).

## The three failure classes — only one is prompting

Separating these is the point of the cycle; the campaign conflated them and so chased the
wrong fix for a week.

| # | Class | Cause | Fix belongs in |
|---|---|---|---|
| 1 | **Weak assertion** (31%) | Harness rewards exit 0 | Generation contract + scoring |
| 2 | **CLI/API incorrectness** | Model guesses flags, paths, schema | Prompt reference data |
| 3 | **Impossible premise** | The *target text* is wrong | `TEST_TARGETS.md` audit |

Class 3 is worth stating plainly because it was the biggest surprise: **several "failures"
were never kage bugs and never generation bugs.** #60 asked for
`kage sensitive scan "some string"` — that command takes **zero** arguments; it scans
persisted notes. No model and no prompt can pass an impossible target. When the premises
were corrected by hand, claude-opus passed 12 of 14 previously-stuck items on the first
attempt, and all four hand-diagnosed items (#44, #60, #69, #87) passed immediately.

## Verified live before drafting (2026-08-21)

Rank-1 evidence — executed on this machine, not cited from docs:

**All three live providers support constrained structured output.** Mistral's own doc page
was ambiguous about `strict`, so each was tested against its real API:

```
   mistral-small-latest   response_format: json_schema + strict:true   HTTP 200, exact schema
   openrouter/free        same OpenAI-compatible shape                 HTTP 200
   gemini-2.5-flash       generationConfig.responseSchema (diff shape) HTTP 200
```

**Forcing a declared assertion converts a weak script into a real one.** Same model
(`mistral-small`), same target (#68 — the one that produced the exit-code-only false
positive), one variable changed: a schema requiring `behavior_asserted` + `failure_mode`.

> **behavior_asserted:** "The all-day flag set by `kage calendar propose --all-day` is
> reflected in the output of `kage calendar queue` as an all-day event (no start/end time
> shown)."
> **failure_mode:** "The proposed all-day event in `kage calendar queue` shows start/end
> times or is missing entirely."

The generated code asserted on **queue content**, not exit code. Weak → real, from the
schema alone.

**Counter-evidence, load-bearing:** structured output guarantees *shape*, not *semantics*.
`openrouter/free` returned a schema-valid response whose `assertion` field was the string
`"print('ok')"` — it simply restated the code. And the mistral script above, despite a
correct assertion, still invented `KAGE_DATA_DIR` (the real variable is `KAGE_HOME`) and
got `propose`'s argument shape wrong. **So D1/D2 fix class 1 and do not touch class 2.**

---

## Design decisions

### D1 — Structured output becomes the generation contract (touches `src/kage/cloud.py` + `src/kage/cli.py`)

Replace free-text generation + `strip_fences()` with a provider-native constrained schema.
**Resolved during cold review**: this needs a real extension point in the actual dispatch
functions, and `src/kage/cloud.py`'s `_dispatch_claude`/`_dispatch_openai_compat`/
`_dispatch_gemini` have none today. Two options were on the table — modify `cloud.py`, or
build a second, parallel dispatch layer inside `scripts/probes/` that duplicates its
auth/retry/error-handling logic. **Decision: modify `cloud.py`.** Reusing the
already-tested dispatch logic beats maintaining two copies of it, and it means kage's real
`--cloud` surface gains structured-output capability, not just this throwaway harness.
**Full call chain, verified during execution (2026-08-22)**: the harness's own generation
path is `scripts/probes/_gen_helper.py` → `cli._call_cloud()` → `cli._call_cloud_chat()` →
`cloud.CloudClient.complete()` → one of the 4 registered dispatch functions.
`response_format: dict | None = None` is threaded through **all 7** real call sites, not
just "the 3 dispatch functions" — `cli._call_cloud`/`_call_cloud_chat` are 2-3 line
passthrough wrappers on the same chain; and `complete()` calls `dispatch_fn(...)` through
`_PROVIDER_REGISTRY` polymorphically for whichever provider type is configured, which means
the 4th registered function, `_dispatch_shell_llm` (used by Scout's `shell-llm` provider
type, called directly by `scout.py` today — never through `complete()` — but still
registered), must accept and silently ignore the same keyword-only param, or `complete()`'s
unconditional call breaks the moment anyone configures a shell-llm provider for a
non-Scout path. All 7: `cli._call_cloud`, `cli._call_cloud_chat`, `cloud.complete`,
`_dispatch_claude`, `_dispatch_openai_compat`, `_dispatch_gemini`, `_dispatch_shell_llm`.
Every existing call site (`kage ask`, `chat`, MCP, Scout, Librarian) passes nothing, so
behavior is byte-identical to today; only this harness's calls pass a schema.

Verified live (rank-1, this session) rather than assumed from the earlier curl tests:
OpenRouter, Mistral, and Fireworks are all registered as `type: openai-compat` in the real
config — so `_dispatch_openai_compat` alone covers all three; only Gemini needs the
separate shape. Both wire shapes re-confirmed against live APIs just now:
`response_format: {type: json_schema, json_schema: {name, strict, schema}}` for OpenRouter
and Mistral (both returned correctly-shaped `choices[0].message.content`), and
`generationConfig: {responseMimeType: "application/json", responseSchema: {...}}` with
uppercase JSON-schema type names for Gemini (`candidates[0].content.parts[0].text`). Claude
is not in the harness's generation pool and no `ANTHROPIC_API_KEY` was available to verify
its structured-output shape live in this session — `_dispatch_claude` gets the parameter
for interface uniformity only, with a `ponytail:` comment marking the payload translation
as unverified. OpenAI-compatible providers take
`response_format: {type: json_schema, json_schema: {..., strict: true}}`; Gemini takes
`generationConfig.responseSchema` with uppercase type names — the adapter that picks the
right shape per provider lives in `cloud.py` alongside the functions it serves, not in
`scripts/probes/`.

**This is the one part of the cycle the 7-step dev-workflow gate genuinely applies to** —
see "Dev workflow" below; the pitch's earlier "no `src/kage/` file touched" framing was
wrong and is retracted.

Three bug classes observed *during this campaign* die as a side effect:

- `strip_fences()` mangling — there are no fences to mis-parse (it had a real bug where a
  response starting with prose was passed to `compile()` verbatim).
- The `fireworks`/deepseek-v4-pro reasoning-monologue failure — a 4241-char response with
  zero code and zero fences. A required `code` field makes this unrepresentable.
- "generation produced unparseable output" retries.

### D2 — `behavior_asserted` and `failure_mode` are required schema fields

This is the incentive fix and the core of the cycle. The model must state what observable
behavior it checks and what concrete condition makes the script exit non-zero, *before*
writing code. Demonstrated above to work on the exact target that previously failed.

### D3 — Programmatic junk-rejection, because shape is not semantics

D2 alone is insufficient — proven by `openrouter/free` echoing the code into the assertion
field. Reject and retry when:

- `behavior_asserted` is a substring of `code`, or vice versa (the echo case, observed)
- `failure_mode` is empty, or is generic ("the command fails", "an error occurs")
- `code`'s only failure path is a `returncode` check — the existing 31% detector, promoted
  from post-hoc analysis into the loop. **Bug found and fixed during execution, 2026-08-23**:
  the first implementation was line-scoped (does *this line* mention both an assertion
  keyword and `returncode`?), which cannot see the dominant Python idiom where the
  condition and the exit live on separate lines:
  ```python
  if result.returncode != 0:
      sys.exit(0)
  ```
  Verified live: `probe_target_30.py`/`probe_target_33.py` (both exactly this shape,
  asserting nothing but returncode) passed the line-scoped check and were auto-marked
  complete. Rewritten as an AST walk (`_returncode_only_assertion`, now `ast`-based): collect
  every `if`/`assert` **condition expression** anywhere in the file (not the line it sits
  on), and flag junk only if none of them touch real content (a `.stdout`/`.stderr`
  attribute, a non-empty string literal, or a file-existence-shaped call). Re-verified live
  post-fix: `probe_target_30.py`'s real `"unrecognized provider" in r.stderr` check
  correctly still passes; `probe_target_33.py`'s returncode-only check now correctly
  rejects, triggering D7's regression rule and reopening the item (confirmed:
  `needs_human_redesign`, checkbox reset from `[x]` to `[ ]`).
  **Re-audited all 103 already-generated scripts against the fixed AST checker (free —
  static analysis, no API calls) rather than leaving this as a guess.** Result: the fixed
  checker finds 32 of 103 (31.1%) returncode-only — matching the campaign's cited "32 of
  103 (31%)" figure almost exactly. But re-running the OLD line-scoped function against the
  same 103 files finds only **7 of 103 (6.8%)** — meaning the buggy detector that was
  actually live in the generation loop this whole time was drastically under-catching
  compared to both the cited historical figure and this fix. Corrected conclusion (retracts
  an earlier, wrong guess in this same paragraph during drafting): the historical "31%"
  audit figure was evidently never computed by running this in-code function at all — it
  must have come from a separate, broader one-off pass — and the live junk-rejection gate
  was far weaker than the campaign believed until today's fix. The AST rewrite now roughly
  matches what the original manual audit found, which is the actual scope of what needed
  fixing.

  **That "matches" claim didn't survive independent adversarial review, run before trusting
  it enough to act on (2026-08-23).** A subagent given the actual code, not a description of
  it, found the "31.1%" agreement was coincidental and the rewrite had two real defects,
  reproduced live against the real corpus, not synthetic-only:
  - **False positive (major):** the walker only inspected `ast.If`/`ast.Assert`, never
    `ast.IfExp` — but `verdict = "PASS" if <real check> else "FAIL"` turned out to be this
    campaign's single most common verdict shape. **22 of the 32 flagged files (69%)**
    demonstrably perform a real content check expressed as a ternary; the true junk rate was
    closer to ~10%, not 31%.
  - **False negative (dangerous):** the loose "any non-empty string literal anywhere in the
    condition counts as content" rule is trivially satisfied by the near-universal
    `if __name__ == "__main__":` guard, independent of whether the script's actual exit logic
    ever inspects anything. Live-reproduced with a minimal returncode-only script wrapped in
    that guard — the old rewrite called it "not junk."

  **Fixed the same day, re-verified before moving on:** `ast.IfExp` added to the walked node
  types; `_is_main_guard()` explicitly excludes the `__name__`/`"__main__"` comparison before
  the content check runs; a bare-`Name` condition (the `probe_target_90`-style precomputed
  boolean flag, e.g. `ok = r.stdout.strip() != ""`; `if not ok:`) is now resolved back to its
  assignment via `_resolve_name()` so the real check isn't hidden behind a variable. Re-ran
  all 4 of the subagent's concrete repro cases post-fix (main-guard false-negative, ternary
  false-positive, precomputed-flag false-positive, and a still-genuinely-junk control case
  with the guard present) — all 4 now classify correctly. Re-audited the full 103-file corpus
  again: flagged count dropped from 32 to **18 (17.5%)**; spot-checked that 2 of the 3
  specific false positives the subagent named by number are now gone
  (`probe_target_57.py`'s ternary, `probe_target_90.py`'s precomputed flag); confirmed no
  regression on `probe_target_2.py`, which the subagent noted was "right answer, wrong
  reason" (its correct classification previously leaned on the same `__main__` string literal
  now excluded) — it still classifies correctly, this time via its real
  `answer_present_in_ask != answer_present_in_recall` differential check.

  **Named remaining ceiling, not fixed, same review:** `probe_target_50.py` is still a false
  positive — its real check is a SQLite `chunk_count > 1` row-count comparison, a content type
  (database results) this heuristic's hardcoded attr/literal/call list has no way to
  recognize. Also still blind: a content check performed inside a helper function, a lambda,
  a `while` condition, or a list comprehension referenced by name — all would require
  call-graph or data-flow analysis this heuristic deliberately doesn't attempt. Consistent
  with D3's existing documented ceiling ("cheap heuristics, not comprehension"), not a new
  exception carved out for this one.
- **`behavior_asserted`/`failure_mode` share zero non-trivial tokens with the code's own
  assert/raise conditions** (a CLI flag, file path, column name, or subcommand name pulled
  from `code`'s literal strings). **Added during cold review** to close a named
  false-negative: a script whose assertion text is specific-sounding and not a literal
  echo, but still checks something unrelated to what it claims, passes the first three
  checks and would previously have scored as real. A keyword-overlap check is cheap and
  mechanical — it does not require understanding the assertion, only that it references
  something the code actually touches.

`ponytail:` these are substring/keyword-overlap heuristics, not comprehension, and the 4th
one cuts both ways. Ceiling, false-negative direction: a model that writes a *plausible,
on-topic, but still false* assertion (references the right flag, checks the wrong
condition) still passes all four checks. Ceiling, false-positive direction (**named during
cold review round 2**): a genuinely correct assertion phrased in synonyms rather than the
code's literal identifiers (e.g. "the write is rejected" vs. code that checks
`returncode != 0` with no literal word "rejected" anywhere) gets rejected as junk and burns
one of the script's 2 retries for no real reason. Neither direction is closed by this
cycle; both are the same test-oracle problem the campaign hit in class 3. Upgrade path,
only if either shows up often enough in real data after this cycle ships: a cheap
second-model check that the assertion matches the code's actual logic. Not built — no
observed instance of either failure shape yet, and the four heuristics above catch every
case seen so far.

**Retry budget**: a D3 rejection consumes one of the script's existing `MAX_ATTEMPTS=2`
tries, not a separate budget — this cycle does not raise per-item retry counts or per-day
provider-call budgets (OpenRouter's account-wide daily cap, Gemini's per-model daily cap).
A target that rejects twice in a row is marked `needs-human-redesign` (see D7) rather than
silently retried a third time.

### D4 — The scoring rule changes from "exited 0" to "asserted something and exited 0"

The pass criterion gains D3's checks. This is what makes a green checkmark mean something,
and it is the single change the other decisions exist to support.

### D5 — Do NOT reformat the input prompt (evidence-based non-decision)

Deliberately excluded despite being the intuitive fix. The research is about *input*
format and does not justify the work here:

- [arXiv:2411.10541](https://arxiv.org/abs/2411.10541) (15 Nov 2024, primary, verified):
  *"GPT-3.5-turbo's performance varies by up to 40% in a code translation task depending on
  the prompt template, while larger models like GPT-4 are more robust."* Real sensitivity,
  shrinking with model quality.
- Unverified secondhand (search summaries only, NOT confirmed against primary): a Feb 2026
  study reportedly finds YAML/Markdown/JSON statistically indistinguishable on frontier
  models; JSON reportedly underperforms as an input format. **Leads, not findings.**

Our own data also shows the big prompt performing *better* (25% vs 11% pass, 0% vs 3%
truncation-shaped syntax errors) — though that window is confounded by claude-opus and by
premise fixes landing at the same time, so the defensible claim is only: **no evidence
input format is hurting.** Changing it now would also move two variables at once and
destroy attribution for D1–D4.

### D6 — Consolidate the 12 reactive rules into one coherent block

The rule list accreted one-at-a-time, each triggered by a single observed failure, none
verified as a class. Rewrite as one block organized by the D-class taxonomy above. This is
class-2 work and is the only prompt change in the cycle.

### D7 — Honest accounting of existing checkmarks

- Retire the 3 definitely-bogus marks (#3, #5, #10) — reset to `[ ]`.
- Flag the 9 section-B items whose providers no longer exist (#27-35, verified precisely
  via `cloud.DEFAULT_PROVIDERS`/config lookup during execution) as unreachable-as-written
  rather than silently passing. **Done, 2026-08-22** -- all 9 reworded and un-checked.
  **Updated 2026-08-24 (final consolidated review caught this prose going stale):** 3 of the
  9 (#27, #28, #30) were subsequently re-run live and genuinely passed with real evidence —
  each script's assertion checks `result.stderr` for the actual rejection text (e.g.
  `"Unknown provider" in result.stderr`), confirmed by direct code inspection, not just a
  status field — so they're correctly `[x]` again, not stuck reopened. The other 6 (#29,
  #31-35) remain `[ ]`: #29 has an isolated generation defect (see below) and the rest were
  never re-run. "All 9 un-checked" was only ever the state right after the flagging step,
  not a claim about the current file — the earlier wording read as if it still described
  final state.
- Re-run the 29 unevidenced items under the new criterion.
- **Regression rule (added during cold review)**: if a re-run under the stricter criterion
  produces FAIL for an item previously marked `[x]`, the item is reset to `[ ]` — checkbox
  state reflects the current criterion, not history. A stale pass is worse than an honest
  reopen; the whole point of this cycle is that a checkmark means something.
- **Terminal state**: an item that rejects twice under D3 (exhausts `MAX_ATTEMPTS`) is
  marked `[ ] needs-human-redesign` rather than left indistinguishable from "not yet
  attempted" — distinct signal for a target whose wording or premise likely needs a human
  pass, not another generation attempt.
- **A full sweep over every currently-checked item, done as static analysis rather than a
  second expensive live re-run (2026-08-23).** The `_returncode_only_assertion` check is
  pure AST analysis of the already-generated `probe_target_N.py` file sitting on disk — it
  needs no new LLM call, so instead of spending more hours of real API time re-generating
  scripts for already-`[x]` items, every one of the 80 then-checked items' existing script
  was re-checked against the fixed heuristic directly. Found **14 more** genuinely
  returncode-only scripts hiding behind a `[x]`: #13, #32, #60, #65, #66, #67, #72, #73, #76,
  #78, #81, #87, #93, #96 — each hand-read before reopening, not trusted blind (see D3's own
  entry above for why: the heuristic itself needed two rounds of fixing first). All 14
  reopened via `mark_incomplete`, same regression mechanism as the live-run case. Combined
  with the earlier live-run reopenings (#3/#5/#10, #27-35, #33), **40 of 106 targets are now
  pending**, up from the campaign's original 25 unevidenced-or-bogus count — the honest
  starting point for whatever comes next, not the 101/106 the campaign believed.

### D8 — Measurement is part of the cycle, not an afterthought

**Original plan (superseded 2026-08-24, Chirag's call):** a fixed 15-item control set of
currently-passing items would be re-run live under the new criterion, success defined as at
most 1 of 15 still asserting nothing. That plan assumed the only way to measure the fixed
criterion was a fresh live re-run. It wasn't — by the time D8 was reached, three things had
already happened that made a dedicated 15-item re-run redundant with evidence already in
hand, and expensive on top of it (the one live re-run actually run this cycle, 27 items,
took 5.5 real hours):

1. **The originally-planned 15-item control set no longer exists as a clean "currently
   passing" set** — most of its members were already reopened along the way by the two live
   runs and the static sweep (see D7).
2. **A full static audit, not a sample.** Every one of the 80 items checked at the time —
   not a 15-item slice — was re-checked against the fixed weak-assertion detector, for free
   (static AST analysis of already-generated code, no API calls). Every flagged file was
   individually hand-read before being trusted, not taken on the detector's word alone
   (exactly the discipline that caught the detector's own two remaining bugs — see D3).
3. **Two live re-runs already exercised the fixed generation contract for real** (D1's
   response_format + D2's required fields + D3's junk-rejection), not just the static
   detector against old code. In both, every weak generation the mechanism encountered was
   caught correctly (`needs_human_redesign`, never a false pass); every real pass had a real
   assertion (confirmed by reading the generated code, not just trusting the status field).

**The actual measurement, using that evidence instead of a fresh live run:**

```
   Checked items before this cycle's fixes ............................ 80
     ...found genuinely returncode-only-junk (static sweep + 2 live runs) 16
     ...remaining, individually spot-checked as real .................. 64 (implied)
   Weak-assertion rate among then-checked items ................... 16/80 = 20.0%
   (down from the campaign's believed 31% baseline; the 16 were reopened, not
    left checked -- see D7 -- so the CURRENT checked set, 66 items, has zero
    known returncode-only-junk members as of 2026-08-24)
```

**Success criterion, restated against what was actually measurable:** the fixed detector,
run over every currently-checked item rather than a sample, finds **zero** remaining
returncode-only-junk items in the current `[x]` set (all 16 found were reopened, not left
passing). This is a stronger result than the original ≤1-of-15 threshold would have shown,
because it's exhaustive over the real 80-item population rather than a 15-item sample —
though it only re-verifies the returncode-only check specifically (D3's other 3 heuristics
need `behavior_asserted`/`failure_mode` metadata that doesn't exist for pre-cycle scripts,
so they're validated by the two live re-runs' real generations instead, not by this static
sweep). **Declared done, 2026-08-24.**

### D9 — The execution sandbox (already landed, recorded here)

On 2026-08-18 a generated script called
`shutil.rmtree(os.path.expanduser("~/.kage"))` — bypassing kage's own `KAGE_HOME`
indirection entirely — and destroyed the real user store. It was recovered from a June 12
backup; ~2 months of notes and all provider config were permanently lost. Execution now
runs with `HOME` redirected to `scripts/probes/_sandbox_home/`, verified: a subprocess
resolving `os.path.expanduser("~/.kage")` lands in the sandbox.

**Stated limitation, deliberately not fixed here:** `HOME` redirection protects the
*filesystem only*. `kage calendar approve` reaches the real Calendar.app through EventKit
regardless of `HOME`; the same is true of Mail.app and every network arm. Items #71-73 stay
manual-only and must never be automated.

---

## Explicitly out of scope

Scope discipline, given this repo's history of over-scoped cycles being re-cut (48/49):

- **The kage product bugs this campaign found.** The calendar-queue HITL gap (4 write-arm
  fields invisible on the confirmation surface, root-caused to `cli.py:2822`) and
  `kage import`'s missing dedup-on-source (confirmed twice, backlog A3) are real and
  logged, but they are *kage* fixes needing the 7-step gate — a different cycle.
- **Input prompt reformatting** — see D5.
- **Re-running all 106 targets.** Only the control set (D8) plus the 29 unevidenced (D7).
- **`cloud.py`'s hardcoded `max_tokens: 1024`.** Real limitation, logged; a separate,
  unrelated slice of the same file from D1's `response_format` addition — not touched here.

## Dev workflow — split: most of this cycle is ungated, D1's `cloud.py` slice is NOT

**Retracted from v1**: the original framing claimed no `src/kage/` file was touched and
the 7-step gate didn't apply to any of it. Cold review found that false — D1 needs a real
extension point in `cloud.py`'s dispatch functions, and none exists today. The touched-file
list actually splits into two groups with different rules:

```
   UNGATED — probe tooling, never ships, no learning-signal cost:
     scripts/probes/self_correcting_pipeline.py    scoring, rules, D3 heuristics
     scripts/probes/TEST_TARGETS.md                premise audit, checkmark accounting
     scripts/probes/CLOUD_GENERATION_MISTAKES.md   append-only log, unchanged mechanism

   GATED — real kage product surface, full 7-step workflow applies:
     src/kage/cloud.py    D1's response_format param: complete() + 4 registered
                          dispatch fns (incl. _dispatch_shell_llm, ignores it)
     src/kage/cli.py      D1's response_format param: _call_cloud() + _call_cloud_chat()
                           (thin passthrough wrappers on the same call chain, found
                           verifying the real path during execution — _gen_helper.py
                           calls cli._call_cloud, not cloud.py directly)
     tests/test_cli.py    where cloud.py's dispatch functions are ALREADY tested today
                           (lines ~1900-1975: monkeypatches cloud._post_json per
                           provider shape — Claude's content[], OpenAI's choices[],
                           Gemini's candidates[] — confirmed live, cold review round 2;
                           there is no tests/test_cloud.py). New tests for
                           response_format are added in that same block; existing
                           dispatch tests there must still pass unchanged (default None).
```

**Corrected, cold review round 2**: `cloud.py`'s three dispatch functions are not
incidental helpers — they ARE the egress layer the 2-pass gate protects (the same file
`test_cli.py`'s egress golden tests target). CLAUDE.md names "egress/gate logic" as a
named security-critical category, and the first draft of this section asserted an
exemption from that instead of arguing it. Corrected: the `cloud.py` diff gets a subagent
cold-review, same as any egress-touching change, in addition to cloud-inline review of the
mechanical parameter-plumbing itself. Sequence: PLAN (this doc's D1) → WRITE (local Qwen3)
→ REVIEW (cloud inline) → **subagent cold-review of the `cloud.py` diff specifically**
(egress-category, per CLAUDE.md) → PLAN tests (cloud) → WRITE tests (local, into
`test_cli.py`'s existing dispatch-test block) → REVIEW tests (cloud) → RUN
(`uv run pytest tests/test_cli.py -q`, then the full suite). The probe-tooling changes
stay outside this gate as before — they never ship as product code, and mis-scoring a test
script has no user-facing blast radius.

**Consolidated pre-PR review (added cold review round 2)**: CLAUDE.md's cold-review rule
is unconditional on a per-step skip decision — "the whole feature gets one consolidated
subagent cold-review before the PR." This cycle's PR is not opened until that consolidated
review has run over the finished diff (probe-tooling changes plus the `cloud.py` slice
together), independent of the per-slice reviews above. Added explicitly to Definition of
done below so it cannot be silently skipped.

Cold review: this pitch was authored by cloud, so per
[[feedback_cross_model_review_not_self_review]] an automatic self-review subagent was not
spawned on the pitch text itself. Two independent subagent rounds cold-reviewed this pitch
against the real repo: round 1 (2026-08-22) found the D1 scoping flaw, the D8 threshold
gap, and the D3 false-negative gap, all fixed in v2; round 2 (2026-08-22) found the
`tests/test_cloud.py` file didn't exist, D8's "10%"/"1-2 of 15" self-contradiction, the
cloud.py egress mis-classification, a stale `backlog.md` cross-reference, and the "10
identifiers" figure conflating two different counts — all fixed in this revision.

## Definition of done

- [x] D1 — `response_format` (default `None`) threaded through all 7 real call-chain
      functions (`cli._call_cloud`/`_call_cloud_chat` → `cloud.complete` → the 4 registered
      dispatch fns); `tests/test_cli.py` gained 7 new tests (all pass); existing dispatch
      tests pass unchanged; live-verified end to end against Mistral (schema-conformant JSON
      with a schema, plain string without one)
- [x] D1 — subagent cold-review of the `cloud.py`/`cli.py` diff (egress-category) — found and
      fixed a backward-compat break (unconditional kwarg forwarding broke `RecordingCloud`
      and any custom-registered provider type) and an unverified Claude wire-shape guess (now
      fails loud with `CloudError` instead)
- [x] D2 — `behavior_asserted` + `failure_mode` required and populated, live-verified against
      two provider shapes
- [x] D3 — junk-rejection rejects the echo case, the empty/generic-failure_mode case, the
      returncode-only case, and the zero-keyword-overlap case. The returncode-only detector
      itself went through 4 rounds of independent adversarial review and fixes after shipping
      (see its own entry above and the 4th-round entry below) before being trusted for D7/D8
- [x] D4 — pass criterion requires a real assertion, not just exit 0 (structural: junk never
      reaches execution)
- [x] D6 — 12 rules consolidated into one block under 7 topic headers, no behavior lost
      (whitespace-normalized substring check confirmed all 12 original phrases survive)
- [x] D7 — #3/#5/#10 reset; 9 provider-gone items flagged #27-35; regression rule and
      `needs-human-redesign` terminal state wired and confirmed firing live (#33, #13, etc.);
      full sweep over all 80 then-checked items (not a sample) found and reopened 14 more
      genuine returncode-only false passes. **66/106 honestly checked, 40 pending** —
      restated in `TEST_TARGETS.md`
- [x] D8 — measured using the full static sweep + 2 live re-runs instead of a fresh 15-item
      re-run (Chirag's call, 2026-08-24, cost-vs-rigor tradeoff — see D8 above for why): zero
      returncode-only-junk remains in the current 66-item checked set
- [x] Campaign's honest completion number restated in `TEST_TARGETS.md` (66/106, not 101/106)
- [x] Recurring `text=True`/`input=` subprocess crash (3 confirmed occurrences: #1, #10, #38)
      fixed with a new `_BASE_RULES` entry
- [x] `#29`'s backwards assertion investigated: a one-off generation defect (treats kage's own
      correct, informative "Unknown provider 'X'" error message as if naming the provider were
      itself the bug), confirmed isolated — no sibling unreachable-provider script shares the
      pattern. No harness fix needed; already reopened, will regenerate correctly.
- [x] **Consolidated pre-PR subagent cold-review** over the finished diff (probe tooling +
      the `cloud.py`/`cli.py` slice together), 2026-08-24. Found 2 real issues, both fixed:
      (1) D7's prose claimed all 9 provider-gone items stayed unchecked, stale after 3 of
      them (#27/#28/#30) were legitimately re-verified and re-passed — corrected to describe
      what's actually true now; (2) a third distinct bug in `_resolve_name` (`ast.walk` is
      breadth-first, not source order, so it could pick a shallower-but-earlier assignment
      over a deeper-but-later one) — fixed to sort candidates by `(lineno, col_offset)`
      before picking the true last. Re-ran all regression cases and the full 103-file corpus
      after the fix: no change to the flagged set or the 66/106 count, confirming the bug
      hadn't corrupted any real classification, just left a latent risk for future scripts.
      Also fixed 2 minor/nitpick findings (stale `PROVIDER_POOL` comment, an undocumented
      typing limitation on the dispatch-fn registry). Full suite: 1480 passed throughout.
- [x] **4th independent adversarial review round**, spawned fresh AFTER this DoD was first
      marked all-`[x]` and the doc said "SHIPPED" — explicitly re-run rather than trusted,
      per Chirag's ask. Found a real, previously-undisclosed defect: `_resolve_name` matched
      a same-named assignment anywhere in the WHOLE MODULE with no function/scope boundary,
      so an unrelated (even never-called) helper function reusing a flag name like `ok` could
      hijack resolution of the real check in a different function, in either direction. The
      reviewing subagent's own corpus evidence (9 named files) turned out to be imprecise on
      re-check — those files use dict-key verdicts (`verdict["pass"]`), not bare-Name flags,
      so they don't trigger this today — but the underlying mechanism was independently
      reproduced live in both directions with a synthetic case before being trusted (a
      returncode-only script with an unrelated helper reusing `ok` for a real check flips
      NOT-junk when it should stay junk; a genuine content-check script with an unrelated
      helper reassigning `ok = True` flips junk when it should stay NOT-junk). Fixed with a
      new `_scope_of` helper (a manual parent-scope-tracking descent — `ast` has no parent
      pointers) that restricts `_resolve_name`'s search to the enclosing function/module of
      the usage site; `_assignments_in_scope` walks that scope's own body without descending
      into a nested `FunctionDef`/`AsyncFunctionDef`/`ClassDef`. Re-verified: both synthetic
      cases now resolve correctly, all 4 previously-fixed regression files (`#39`, `#57`,
      `#90`, `#50`) still classify correctly, the full 103-file corpus re-scan is unchanged at
      16/103 flagged, and the full suite stays green at 1480. This is the 4th distinct bug
      found in this detector across 4 independent review rounds — each round found something
      real the prior rounds missed; see the ceiling note below for what is structurally still
      out of reach.

## Ceiling

`ponytail:` D3 is heuristic and cannot detect a *confidently wrong* assertion — one that
reads well and describes behavior the code does not actually check. Nothing in this cycle
closes that; it is the same test-oracle problem the campaign hit in class 3, and it is
genuinely hard. What this cycle buys is narrower and still worth it: **a green checkmark
stops being free.** Today a script earns one by doing nothing; afterwards it must at least
name a falsifiable behavior and check something other than its own exit code.
