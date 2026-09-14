# Cycle 67 — cloud-model attribution for kage-corrections

*Status: SHIPPED 2026-09-11, v0.66.0 (commit `b811a6f`). All four slices built and
live-verified against real data on this machine. 1547 tests across 39 files (AST
count, matching tests/test_docs_current.py's enforcement check -- distinct from the
1548-passed/5-xfailed pytest execution count from 2026-09-09's original run); `ruff
check src/kage` clean; README/CLAUDE.md test counts current, re-verified 2026-09-11
after an earlier --collect-only-based check wrongly reported 1550. Pitch drafted after one independent subagent cold
review (6 defects found, see §Cold review); execution itself found 5 more real defects
beyond that review, all fixed and mutation- or live-tested before being trusted -- see the
per-slice notes below and the correction-log entries for 2026-09-09. A follow-on hardening
pass (Cycle 67.1, five more defects a post-execution review found) is planned, not yet
executed, and ships separately -- see `docs/cycle-67.1-attribution-hardening.md`.*

## Why

kage's `kage-corrections` log records mistakes made while writing/reviewing code, but never
records **which cloud model** made them. Six different Claude models have authored turns in
this repo's own sessions (`claude-opus-5`, `sonnet-5`, `sonnet-4-6`, `opus-4-8`, `opus-4-7`,
`fable-5`). Chirag's stated goal: measure which cloud model produces the fewest self-authored
mistakes on **coding tasks**, to eventually drive a cockpit indicator. **Local is explicitly
excluded** — it is a constant always running background tasks, not a comparable axis on this
metric. Chirag's own instruction: *"Let's bring this only from cloud models."*

Scope for this cycle is backend only. No cockpit UI work here.

## Ground truth, not self-report

A model asked "which model are you" only reads a string from its own system prompt — proven
live earlier this session (asked, answered correctly by luck of timing, then cross-checked
against the transcript's own per-turn `message.model` field, which is the actual record).
Every extraction in this cycle reads that transcript field directly. Self-report is never
trusted.

## Slice A — `get_active_model()` (EXISTS, uncommitted — needs a fix before B builds on it)

`src/kage/claude_usage.py::get_active_model()` finds the most-recently-modified `.jsonl`
transcript and reads its tail (transcripts exceed 700MB; never read the whole file). Returns
`{"model", "family", "ts": <float epoch>, "age_seconds"}`. 6 tests, `tests/test_claude_usage.py`.

**Two real defects found by cold review, neither fixed yet:**

1. **Cross-session misattribution.** The function scans every project directory on the
   machine and picks whichever transcript was modified most recently *anywhere* — not scoped
   to the current session. Demonstrated live in this conversation (a second concurrent
   session shipped Cycle 66 while this one worked on away-mode). **Fix:** read
   `CLAUDE_CODE_SESSION_ID` (confirmed set in the environment, confirmed to match
   `<project-dir>/<session-id>.jsonl` exactly) and use that file directly when present;
   fall back to "most recent across all projects" only when the env var is absent (a bare
   script invocation outside Claude Code).

2. **Unconditional first-line drop on small files.** The tail-read discards the first line
   of its chunk, presuming it's a partial line cut off by the seek. True only when the seek
   landed mid-file (`file_size > chunk_size`). On a small file — a fresh session, a short
   subagent transcript — the seek starts at true offset 0, and a genuine, complete, possibly
   *only* record gets silently discarded, returning `unknown` instead of the real model.
   **All 6 existing tests mask this**, because every fixture prepends a throwaway
   `"filler-ignored"` line before real data — the blind spot is baked into every fixture, so
   "mutation-tested" never had a chance to catch it. **Fix:** only discard the first line
   when the read actually started at a nonzero offset. Add a small-file test case that would
   have caught this.

Not fixed in this cycle, documented as a known limitation: subagent transcripts live at
`<project>/<session-id>/subagents/agent-*.jsonl`, invisible to the current non-recursive glob
and unmatched by the session-ID fix. A correction authored inside a Task subagent with a
different model than the parent's latest turn is silently attributed to the parent. Real, but
rare in practice — scoped out of v1 rather than solved here.

## Slice B — stamp `cloud_model` at write time

`src/kage/notes.py::_save()` is confirmed the single choke point for all four write paths
(`remember.py`, `mcp_server.py`, `import_.py`, `use.py`). Gate on `project == "kage-corrections"`
inside `_save()` — no caller needs touching. Stamp one new frontmatter field:

```yaml
cloud_model: claude-opus-5
```

**No `local_model` field** — explicitly excluded per Chirag's direction.

**Real defect found by cold review:** `claude_usage.py` imports `kage.privacy`, and
`privacy.py` imports `kage.notes` — a circular import already exists in the dependency
graph. `_save()` already dodges this today for `identity`/`session` via **lazy imports
inside the function body**. Slice B's `claude_usage` import must follow that exact pattern,
not a top-level import, or CLI startup breaks on day one.

## Slice C — backfill existing correction notes (SCOPE CUT, corrected at execution)

Original plan: index every transcript once, bisect each existing note to its nearest-in-time
model. Cold review flagged this as not viable as scoped, citing transcripts surviving only
back to 2026-08-06 with 16 of 40 notes predating that.

**That cold-review number was itself wrong — re-verified directly at execution time (2026-09-09)
rather than trusted.** The earliest surviving transcript record on this machine is
**2026-06-08T11:33:46** (this very session's own transcript file), not August 6. Joined
against the real `created_at` on every note on disk: **42 total kage-corrections notes
today, 34 inside the surviving window, only 8 outside it** — all 8 from 2026-06-06/06-07,
genuinely before any transcript exists. The false "2026-08-06" figure would have needlessly
excluded 26 real, attributable notes from the backfill. Re-verify counts like this directly
before building against them; a prior review's number is a claim, not a fact.

**Revised scope:** backfill the 34 notes whose `created_at` falls on or after
2026-06-08 (re-count at execution — new corrections are still being logged during this
same cycle). The 8 pre-window notes are marked permanently unattributable, not guessed at.
Even within the window, correction notes carry no session ID, so the same cross-session
ambiguity from Slice A applies retroactively with no equivalent fix — note this explicitly
in the script's own output rather than presenting the backfill as more certain than it is.

`--dry-run` first, always. Compare epoch floats, never raw timestamp strings — notes span
`+05:30` and `-04:00` offsets.

## Slice D — correction rate per cloud model

New function, denominator already exists: `get_claude_usage()`'s `by_model[model]["requests"]`
(verified by cold review — a genuine per-exact-model running total, no family-fallback
needed since real transcript model strings have no snapshot-dated variants).

Numerator: **count whole notes containing a `CLOUD:` section**, attributed to that note's
`cloud_model`. Explicitly NOT an attempt to parse/count individual enumerated `(1)(2)(3)`
items inside a note — free prose, judged too brittle to count reliably. Coarser granularity,
deliberately.

Guard: never divide by zero. A model with fewer than ~20 requests reports
`insufficient_data` rather than a wild rate from a thin sample. **Also guard the case a model
drops out of `by_model` entirely** (a model heavily used two+ months ago, now rotated off
disk) — this is indistinguishable from "genuinely low usage" under the threshold alone;
report it as `insufficient_data` too rather than omitting the model silently, since a silent
omission reads as "this model was never used" which is false.

**Scope, stated honestly wherever this surfaces:** Claude models only. OpenRouter/Mistral/
Fireworks dispatches live in `~/.kage/audit.jsonl` (Cycle 41's `_read_dispatch_turns`), not
covered by v1.

## Cold review

One independent subagent cold review (2026-09-09), against the real repo, not the pitch's
own claims. Found 6 defects, listed above where each applies; 2 required no scope change
(#4 the circular-import pattern, #5 subagent transcripts — documented limitation); 2 forced
real fixes to already-built code (#1, #2 above); 2 forced a scope cut (#3/Slice-C viability,
folded into the revised Slice C above). Verified correct and unchanged by review: `_save()`
as single choke point, `get_claude_usage()`'s `requests` denominator, model-string cleanliness.

## Definition of done

- [x] Slice A: session-ID scoping fix, small-file fix, new regression tests for both
      (4 new tests, both mutation-killed by their targeted mutant, none other)
- [x] Slice B: `cloud_model` stamped on new `kage-corrections` notes only, lazy import
      (avoids the real `notes → claude_usage → privacy → notes` circular-import chain,
      confirmed by grep, not assumed)
- [x] Slice C: backfill script, dry-run verified, exact in/out-of-window counts recorded.
      **The cold review's own scope-cut number was wrong** — re-verified at execution:
      earliest surviving transcript is 2026-06-08, not 2026-08-06; real split is 34 in-window
      / 8 out, not ~24/~16. `scripts/probes/backfill_correction_models.py --apply` run for
      real after a full `~/.kage/memory` backup; 33 notes patched (34 in-window minus 1
      already live-stamped by Slice B), verified by diff against the backup showing every
      other field byte-identical.
- [x] Slice D: `get_correction_rates()`, zero-division + insufficient-data guards, both
      mutation-tested. Two defects found only by running the function against real data,
      not from any spec: `get_claude_usage()`'s `by_model` includes `<synthetic>` as a fake
      model with a real request count (351) — filtered at this function's boundary, root
      cause logged to backlog since it also reaches the cockpit's usage endpoint; and a
      fresh-install crash (`FileNotFoundError` on a `memory_dir` that exists as a Config
      field but not yet on disk) — the existing `if memory_dir is None` guard was dead code
      for a condition that can never occur.
- [x] Full suite green (1548 passed, 5 xfailed unrelated), `ruff check src/kage` clean,
      README/CLAUDE.md test counts updated to 1547 (AST) -- corrected 2026-09-11 from an
      initially-wrong 1550, caught only by using _test_totals()'s own AST method rather
      than a plausible-looking --collect-only substitute
      **Correction 2026-09-14:** Slice B's own 3 tests (`test_save_stamps_cloud_model_for_kage_corrections_project`,
      `test_save_does_not_stamp_cloud_model_for_other_projects`, `test_save_omits_cloud_model_when_unknown`
      in `tests/test_cli.py`) were written on release day but never made it into the release
      commit -- found uncommitted during a later pre-push check, when `test_docs_current` reported
      1547 claimed vs 1550 real. Each was mutation-verified before committing (never-stamp,
      stamp-every-project, stamp-when-unknown each caught by exactly its own test). Count now
      1550 across 39 files.
- [x] `docs/backlog.md` updated: the `<synthetic>`-in-`by_model` gap (new), plus the D1
      undercount finding from the earlier review pass of this same cycle's own drift

**Not committed to git** — held for review before commit, per this session's standing
practice of confirming before any commit.
