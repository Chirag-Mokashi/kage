---
name: test-strategy
description: How to decide what kind of test/probe/check to write for kage and how to write it so it actually proves something. Covers the white-box/gray-box/black-box/spike taxonomy, kage's own folder conventions (tests/, scripts/probes/, scripts/live_checks/, scripts/experiments/), and the recurring blind-spot pattern that has shipped real bugs. Use when planning what to test, when writing a probe or live check, or when reviewing whether a test actually proves what it claims to.
compatibility: kage-specific folder conventions below; the taxonomy itself is general.
---

# Test Strategy

kage has shipped the same class of bug three separate times: a test that proves a
*reconstructed fragment's* logic instead of the *real thing's* behavior, and passes the
entire time the real thing is broken.

- Cycle 49's delete-order fix was silently reverted and survived three "all tests pass"
  checkpoints — the one test that existed asserted something the revert didn't touch.
- Cycle 58's regression test passed against the pre-fix code, because its chosen secret
  happened to be re-maskable by an unrelated pass regardless of whether the real fix worked.
- The `agentReceiptHtml` scoping bug (2026-08-12) shipped and stayed broken through a full
  release because `test_cockpit_receipt.py` extracts the function by regex and evals it in
  an isolated Node context — proving the function's own logic, never its reachability from
  its actual call site inside the real page.

Three different bugs, one root cause: the test exercised something *adjacent* to the real
code path, not the path itself. This skill exists to make that the exception, not the norm.

## The four classes

| Class | Industry term | kage folder | Written with knowledge of... | Proves... |
|---|---|---|---|---|
| Unit / integration | White box | `tests/` | full internals, mocks freely | a specific code path does what it should, in isolation |
| Probe | Gray box | `scripts/probes/` | a specific *known or suspected* defect | that defect still reproduces (or doesn't), through the real interface |
| Live check | Black box | `scripts/live_checks/` | only the claimed behavior, not the implementation | a load-bearing assumption holds for real, no defect presumed |
| Experiment | Spike (agile term) | `scripts/experiments/` | nothing yet — that's the point | whether a new approach is worth building, before committing to it |

`tests/` is unchanged by this skill — it stays governed by CLAUDE.md's 7-step dev-workflow
gate (PLAN/WRITE/REVIEW code, PLAN/WRITE/REVIEW tests, RUN), cold-review requirements, and
`tests/test_docs_current.py`'s enforcement. This skill's `tests/`-relevant content is entirely
about *how to plan a better test* within that gate's existing "PLAN tests" step — not a
replacement for it.

The other three are diagnostic/investigative, not shipped product surface, so they're outside
that hard gate — see `scripts/probes/README.md` for the standing convention (one file per
item, zero-LLM-cost where the check is deterministic, cloud may author them directly given
local Qwen3's demonstrated unreliability at even pure-transcription tasks this same session).
`scripts/live_checks/` and `scripts/experiments/` should follow the identical shape once
those folders exist.

## Decision guide

Ask in this order:

1. **Do you already suspect a specific defect** (a line of code, a known-broken behavior)?
   → **Probe.** Grep/read to confirm the exact suspected mechanism, then exercise it through
   the real interface (CLI, HTTP call, real file), not a reconstructed excerpt.
2. **Are you trying to confirm a claim kage makes about itself still holds** (the identity
   wall isolates, the 3e gate blocks, masking round-trips) — no specific defect suspected?
   → **Live check.** Exercise the real system from the outside; don't assume the mocked
   `tests/` suite already proved this for real.
3. **Are you trying something that doesn't exist yet, to see if it's worth building?**
   → **Experiment.** Time-boxed, throwaway, allowed to be ugly. The deliverable is an
   answer, not polished code.
4. **Are you protecting a specific code path from regressing after a real fix?**
   → **Unit/integration test in `tests/`**, through the normal 7-step gate.

## The rule that would have caught all three shipped bugs

**Before trusting a test/probe/check, name the exact real thing it exercises — a file path,
an HTTP route, a CLI command, a browser page — and confirm the test actually touches *that*,
not a copy, a mock, or a regex-extracted fragment of it.** If the answer is "it evals an
extracted string" or "it patches the function under test," ask what would have to be true
for this to pass on the *broken* version — if the answer is "nothing, it would pass anyway,"
the test isn't proving what you think it's proving.

Concretely, for a live check or probe: run the real command, hit the real endpoint, read the
real file. Reconstructing a fragment via regex (like the `_run_node()`/`_extract_receipt()`
pattern in `test_cockpit_receipt.py`) is legitimate for testing a function's *own logic*
cheaply, but it is not sufficient on its own for anything claiming to prove reachability,
integration, or "this bug is fixed" — pair it with (or replace it with) something that
exercises the real call site, the way `docs/backlog.md`'s `agentReceiptHtml` entry required
a real cockpit Agent-mode call before it counted as fixed, not just the isolated eval passing.

## Conventions (apply to probes/live_checks/experiments folders)

- **One file per item**, named `probe_<item>.py` / `check_<claim>.py` / `experiment_<idea>.py`
  — not one script with a dispatch argument. Lets any one item be targeted and run alone.
- **Zero-LLM-cost by default.** grep, subprocess, node — most bugs and most claims are
  checkable deterministically. Only reach for a model call when the check genuinely needs
  judgment (e.g. "did this answer fabricate a detail").
- **Route any genuinely-needed model call to local Qwen3 or a non-Claude cloud provider**
  (`kage ask --provider <name> --limit 1`, never `--limit 0` — unhandled crash — and never
  the bare default, which pollutes context with unrelated memory notes). Never assume Claude
  is available for this class of work — that's the whole point of routing it here instead of
  through the Claude Code session.
- **Run three times for anything touching live/flaky state** (a real server, a real model
  call, network reachability) and report disagreement across runs as a finding in its own
  right, not noise to average away.
- **A README per folder**, same shape as `scripts/probes/README.md`: what the folder is,
  a table of files → what each proves, the one-line convention for pointing an external
  agent (cockpit Agent mode, a future session) at it.
- **A result of `{"error": ...}` means the check itself broke**, not that the thing it
  checks is fine — read the error before trusting a clean-looking sibling result.

## Test Strategy vs Test Plan

Borrowed from industry practice (IEEE 829's heavyweight form is not adopted — 19-section
documents are the wrong tool for a single-developer project — but the underlying split is
worth keeping): a **Test Strategy** is stable, high-level, rarely changes — CLAUDE.md's
7-step dev-workflow gate plus this skill *are* kage's Test Strategy. A **Test Plan** is
tactical and per-release — each cycle doc's own "PLAN tests" section, and any given probe
batch like the one built 2026-08-12, is a Test Plan instance. Don't re-derive the strategy
every cycle; do write a fresh, scoped plan every time.

## Ceiling

`ponytail:` this skill is advisory, not enforced — unlike `release-ritual`'s
`tests/test_docs_current.py`, nothing fails a build if a probe reconstructs a fragment
instead of exercising the real thing. Upgrade path if that keeps causing real misses: a
lightweight lint pass over `scripts/probes/`+`scripts/live_checks/` flagging any file that
imports/evals a regex-extracted string instead of invoking a real subprocess/HTTP call. Not
built; no second instance of the pattern observed yet beyond the three cited above.
