---
name: test-strategy
description: How to decide what kind of test/probe/check to write for kage, how to choose the inputs, and how to know it actually proves something. Covers the white/gray/black-box/spike taxonomy and kage's folder conventions (tests/, scripts/probes/, scripts/live_checks/, scripts/experiments/), test-design techniques for picking inputs, metamorphic relations for when the right answer is unknowable, the mutation-test question that catches fake tests, test-double vocabulary, LLM-eval practice, and risk-based ordering. Use when planning what to test, writing a probe or live check, or reviewing whether a test proves what it claims.
compatibility: Folder conventions and examples are kage-specific; the techniques are general. No new dependencies required — every technique here is applied by hand unless a tool is explicitly named as optional.
---

# Test Strategy

kage has shipped the same class of bug three separate times: a test that proves a
*reconstructed fragment's* logic instead of the *real thing's* behavior, and passes the
entire time the real thing is broken.

- **Cycle 49** — the delete-order fix was silently reverted and survived three "all tests
  pass" checkpoints; the one existing test raised earlier in the function than either
  ordering and could not distinguish them.
- **Cycle 58** — the new regression test passed against the *pre-fix* code, because its
  chosen secret happened to be re-maskable by an unrelated pass regardless of the fix.
- **`agentReceiptHtml`** (2026-08-12) — shipped broken through a full release;
  `test_cockpit_receipt.py` regex-extracts the function and evals it in isolated Node,
  proving its logic but never its reachability from the real call site.

One root cause: the test exercised something *adjacent* to the real code path. Everything
below exists to make that the exception.

---

## 1. Which class of thing am I writing?

| Class | Industry term | kage folder | Written knowing… | Proves… |
|---|---|---|---|---|
| Unit / integration | White box | `tests/` | full internals; mocks freely | a code path does what it should, in isolation |
| Probe | Gray box | `scripts/probes/` (exists, 6 files) | a specific *suspected* defect | that defect still reproduces (or doesn't), through the real interface |
| Live check | Black box | `scripts/live_checks/` (**proposed, not created yet**) | only the *claimed* behavior | a load-bearing assumption holds for real; no defect presumed |
| Experiment | Spike | `scripts/experiments/` (**proposed, not created yet**) | nothing yet — that's the point | whether an unbuilt approach is worth building |

Ask in order:

1. **Suspect a specific defect?** → **Probe.** Confirm the mechanism by reading the code,
   then exercise it through the real interface — never a reconstructed excerpt.
2. **Confirming a claim kage makes about itself**, no defect suspected? → **Live check.**
   Don't assume the mocked `tests/` suite already proved it for real.
3. **Trying something that doesn't exist yet?** → **Experiment.** Time-boxed, throwaway,
   allowed to be ugly. The deliverable is an answer, not code.
4. **Protecting a fixed path from regressing?** → **`tests/`**, through CLAUDE.md's normal
   7-step gate.

`tests/` stays governed by that gate and by `tests/test_docs_current.py`. The other three
folders are diagnostic, not shipped product surface, and follow `scripts/probes/README.md`'s
conventions — `scripts/probes/` has operated this way since 2026-08-12 (cloud writing them
directly, given local Qwen3's demonstrated unreliability at even pure-transcription tasks
that same session), without objection when it happened, but that's a lower bar than an
explicit go-ahead. **Whether that same exemption extends to
`scripts/live_checks/` and `scripts/experiments/` once they exist hasn't been separately
confirmed — ask before assuming it carries over automatically**, since CLAUDE.md's gate is
described as a hard rule bent only once, narrowly and logged.

---

## 2. Choosing the inputs — don't improvise them

Most weak tests fail here, not in the assertion. Pick inputs by technique, not by whatever
came to mind first.

- **Equivalence partitioning** — split the input space into classes that *should* behave
  identically, test one member of each. `--limit`: negative / zero / one / typical / huge.
  One per class; a second member of the same class adds nothing.
- **Boundary value analysis** — bugs cluster at edges. Test the boundary and both sides of
  it. `auto_triage_max_simple` default 2 → test ratings 1, 2, 3. Cycle 48's `int(timeout)`
  truncation and the 30s-default/120s-ceiling logic are boundary bugs by definition.
- **Decision tables** — when behavior depends on a combination of guard clauses, enumerate
  every branch, not one happy path. `privacy._disclosure_gate` checks 4 distinct withhold
  reasons in sequence (identity-wall, `local_only` flag, `local_only_projects`,
  `_ALWAYS_LOCAL_PROJECTS`) plus the pass-through case — 5 cases minimum, and each guard
  clause needs its own case *and* a case proving the earlier clauses don't wrongly short-
  circuit it. (Checked while writing this: PII presence does **not** gate withholding here —
  Cycle 21 moved that to substitution-at-dispatch — and the function takes no `destination`
  parameter; that check lives one layer up, in `engine.py`'s caller. Don't assume a gate's
  shape from its name — read the function.)
- **State-transition testing** — for anything with modes: identity switch mid-stream, Monitor
  installed→paused→resumed, session created→resent→resumed. Bugs live in the *transition*,
  not the state (Cycle 52's identity-switch timer leak is one; its Enter-key double-send was
  a concurrency race, not a transition bug — don't file every mode-related bug under one
  technique just because they shipped in the same cycle).
- **Negative testing** — the error path is code too, and kage's fail-closed/fail-open
  boundaries are security-relevant. A corrupt `identities.json`, a dead Ollama, a 429 from
  every provider in the fallback chain. Cycle 49's `registry_corrupt` path and Cycle 53's
  fallback chain both exist because someone tested the unhappy path.
- **Pairwise** — when there are too many combinations to enumerate, most bugs are triggered
  by a *pair* of parameters, not a rare triple. Cover all pairs, skip the full cross-product.

---

## 3. When you can't know the right answer

Classical techniques assume a **test oracle** — a known expected output. kage often has none:
a local model's phrasing, a Scout digest's content, a browser arm's page text. The two
answers, in order of preference:

**Metamorphic relations** — instead of asserting *what* the output is, assert a *relation
between two runs* that must hold regardless of content. No oracle needed. kage has unusually
good candidates, most currently untested:

| Relation | Candidate |
|---|---|
| Round-trip | `restore(mask(x)) == x`, exactly, for any secret set |
| Symmetry | identity A writes → A recalls it AND B cannot; both halves, same run |
| Deletion | after `forget(n)`, no surface (`recall`, queue, chunks) returns `n` |
| Irrelevance | adding an unrelated note must not change an unrelated answer's routing |
| Monotonicity | a `local_only` note never appears in a cloud payload, *for any phrasing* |
| Idempotence | `reindex` twice ⇒ same recall results |

A metamorphic test is often stronger than an oracle test, because "for any phrasing" is the
actual security claim — one hardcoded question isn't.

**Verify the relation against the code before building on it.** A relation that *sounds*
necessary can be false. Worked example, found while writing this skill: "`neutralize` is
idempotent" looks obviously true and is wrong — `guard.neutralize` mints a **random**
sentinel per call (`guard.py:94`) and strips sentinel-shaped strings from its input
(`guard.py:92`), so a second pass strips the first pass's markers and wraps in a fresh random
one. `neutralize(neutralize(x)) != neutralize(x)`, by design. A test built on that assumption
would fail correctly-working code and invite someone to "fix" the guard. Read the function.

**Property-based testing** — generate many inputs, assert an invariant holds for all of them
(Python: `hypothesis`). Worth it exactly where an invariant is one line and the input space
is large — the mask/restore round-trip is the textbook case. `ponytail:` a new dependency;
only add it if hand-written cases have actually missed something first.

---

## 4. The question that catches a fake test

Before trusting any test:

> **Name the exact real thing it exercises — a file path, an HTTP route, a CLI command, a
> live page. Then ask: what would have to be true for this to pass against the *broken*
> version? If the answer is "nothing, it'd pass anyway," it isn't proving what you think.**

This is **mutation testing** done by hand, and the cheapest reliable version is to *actually
run it against the broken code* — `git worktree add` at the pre-fix commit, run the new test,
confirm it fails. That is what caught Cycle 58's fake test; reading it could not have.

Industry automates this (`mutmut`, `cosmic-ray`): mutate the source, re-run the suite, and
any mutant that survives is a hole. The published finding is exactly kage's story — suites at
100% line coverage that still fail to detect functionality-breaking changes. **Coverage
measures what was executed, never what was checked.**

`ponytail:` full mutation tooling on a 1437-test suite is minutes-to-hours per run; not
adopted. The manual "run it against the broken commit" check gets most of the value for one
command, and is mandatory for any test claiming to guard a specific fix.

---

## 5. Say what kind of double you're using

kage over-mocks, and the REAL-SCHEMA TEST RULE (CLAUDE.md, Cycle 28.1) exists because of it —
`observe.py` shipped querying a column that never existed, at two call sites, because every
test mocked the connection. Precise vocabulary makes the tradeoff visible:

- **Dummy** — filler to satisfy a signature, never used.
- **Stub** — returns canned answers. Fine for I/O you don't control.
- **Spy** — a stub that records how it was called. Use when the *call itself* is the assertion.
- **Mock** — pre-programmed with expectations, fails if they're not met. Heaviest; couples
  tests to implementation, which is what makes suites brittle and falsely green.
- **Fake** — a real working implementation, simplified (an in-memory store, a temp SQLite).
  **Usually the right choice for kage** — a real `init_schema()` DB in a tmpdir catches schema
  drift a mock cannot, and costs milliseconds.

Rule of thumb: fake the thing you own (the store, the config, the home dir), stub the thing
you don't (a cloud API, the network), and reach for a mock only when the interaction itself
is the behavior under test.

---

## 6. kage is an AI system — test it like one

Parts of kage have no deterministic output at all (triage ratings, Scout digests, agent
trajectories, chat answers). Current practice for these, in order:

1. **Deterministic checks first, model-judged checks only as a supplement.** Prefer a keyword
   or structural assertion (did it call the right arm? did the payload contain the secret?)
   over asking a model to grade quality. Cheaper, stable, and not itself a source of error.
2. **A golden set** — a small, versioned set of hand-written cases with trusted expected
   behavior, re-run when a prompt, model, or route changes. kage already has the raw material
   (`kage-corrections`, the 118-case Cycle 34 triage benchmark, the ~81 sampled real answers
   from Cycle 55) but no standing golden set. This is the single biggest missing piece of
   kage's test surface, and the obvious home for it is `scripts/live_checks/`.
3. **Judge-model hygiene, if a model grades output at all** — never let a model from the same
   family judge its own output; same-family judging measurably inflates scores. Qwen3 grading
   Qwen3 is not evidence.
4. **Trajectory, not just final answer** — for agent-mode work, *which tools it called in what
   order* is usually the real assertion; a right answer reached by a wrong path will regress.
5. **Non-determinism means run it ≥3×** and report disagreement between runs as a **finding**,
   not noise to average away. A check that passes 2 of 3 times has told you something real.

---

## 7. Ordering the work

**Risk = likelihood × impact.** Rank by impact first — kage's own hierarchy, highest to
lowest: (1) egress / privacy — a leak is unrecoverable; (2) data loss — `forget`, delete,
memory writes; (3) the identity wall — the core differentiator, and silent when broken;
(4) availability — 502s, dead arms; (5) cosmetic.

Two multipliers on likelihood, both learned here: code that has broken before breaks again
(the receipt path has now produced three separate bugs), and **silent** failures outrank loud
ones — a raw traceback is self-reporting, a wrong `masked_count` is not.

---

## 8. Conventions for probes / live_checks / experiments

- **One file per item** — `probe_<item>.py`, `check_<claim>.py`, `experiment_<idea>.py`. Not
  one script with a dispatch argument; any one item must be runnable alone.
- **Zero-LLM-cost by default.** grep, subprocess, node. Reach for a model call only when the
  check genuinely needs judgment.
- **Route needed model calls to local Qwen3 or a non-Claude provider** —
  `kage ask --provider <name> --limit 1`. Never `--limit 0` (unhandled crash) and never the
  bare default (pollutes context with unrelated memory notes). Never assume Claude is
  available; routing away from it is the point.
- **Arrange–Act–Assert**, visibly separated, even in a throwaway script. If a reader can't see
  which line is the assertion, neither can the next person deciding whether it's fake.
- **Report structured output** (JSON), not prose — these get run by agents, not just humans.
- **`{"error": ...}` means the check itself broke**, not that the subject is fine. Read the
  error before trusting a clean-looking sibling result.
- **Flaky ≠ ignorable.** A check that fails intermittently is either finding a real race or is
  itself wrong; both need resolving. Never "re-run until green" — record the flake rate.
- **A README per folder**, table of file → what it proves, plus the one-line invocation for
  pointing cockpit Agent mode at it.

---

## 9. What scripted testing structurally cannot find

**Exploratory testing** — unscripted, human-driven use of the real thing — is a first-class
technique, not a lesser one. Both of Cycle 52's real bugs and the entire `agentReceiptHtml`
outage were found by Chirag *using the cockpit*, not by any script. Every scripted check
encodes an expectation someone already had; exploratory use is the only thing that finds the
bugs nobody thought to expect. After any UI-facing change, actually click it.

The corollary: when exploratory use finds something, **write the probe immediately** — that's
the conversion step that stops the same bug recurring.

---

## 10. Strategy vs Plan

Industry splits these, and the split is worth keeping even at one-developer scale (IEEE 829's
19-section documents are not — wrong tool, wrong size). **Test Strategy** is stable and rarely
changes: CLAUDE.md's 7-step gate plus this skill. **Test Plan** is tactical and per-cycle:
each cycle doc's own test section, and any batch of probes. Don't re-derive the strategy every
cycle; do write a fresh, scoped plan each time.

## Ceiling

`ponytail:` this skill is advisory — unlike `release-ritual`'s `test_docs_current.py`, nothing
fails a build when a test reconstructs a fragment instead of exercising the real thing.
Upgrade path, in increasing cost: (a) a lint pass over `scripts/` flagging files that eval a
regex-extracted string with no subprocess/HTTP call; (b) a golden set under
`scripts/live_checks/` for the AI-output surfaces (§6.2 — the largest real gap today);
(c) `mutmut` on the handful of security-critical modules only (`gate.py`, `guard.py`,
`identity.py`), never the full suite. None built; §4's manual against-the-broken-commit check
is the current, deliberately cheap substitute.
