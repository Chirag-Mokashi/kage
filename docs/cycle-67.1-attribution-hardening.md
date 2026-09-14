# Cycle 67.1 — attribution hardening

*Status: **PLANNED, not executed.** Fixes five real defects found by a post-execution code
review of Cycle 67, all independently re-verified against live code and runtime behavior
before being written down here. Cycle number assigned at draft time per the doc-naming rule
(dotted sub-cycle, same form as 28.1 / 30.2 / 45.1 / 51.1).*

## Why this exists

Cycle 67 shipped `get_active_model()`, `cloud_model` stamping, a backfill script, and
`get_correction_rates()` — all tested, mutation-verified, full suite green. A code review
run afterward found **six** findings; five are real defects, one is a genuine future concern.
None were caught by the cycle's own tests, and two are in code paths those tests structurally
could not reach because every test mocked the very thing that breaks.

**Nothing in Cycle 67 is committed yet**, so no broken state has been pushed anywhere.

## The five fixes

### F1 — `get_correction_rates()` crashes on any machine with no Claude Code history

`get_claude_usage()` has two early returns that omit `by_model` entirely:
`{"available": False, "reason": "claude code not installed"}` (`claude_usage.py:194`) and
`{"available": False, "reason": "no transcript files found"}` (`:209`).
`get_correction_rates()` does `usage["by_model"].items()` unconditionally → **`KeyError`**.

Verified by reading both functions directly. Every existing test mocks `get_claude_usage`
with a dict that already contains `by_model`, so the unavailable shape is never exercised.

**Fix:** check availability first. When usage is unavailable there are no denominators, but
correction counts from notes are still real — so return the note-derived models with
`requests: 0`, `family: "unknown"`, `rate: "insufficient_data"`, consistent with the union
behavior already specified for a model that has corrections but no usage history.

### F2 — the directory walk is unguarded, and so is its call site

`get_active_model()` wraps its file open, read, and decode in `try/except` — deliberately,
those were written that way in Cycle 67. But `dir_path.iterdir()` (`:319`, `:327`),
`sub_dir.glob("*.jsonl")` (`:329`) and `file.stat()` (`:330`) run bare.

Then `notes._save()`'s call site (verified) has **no guard either**:

```python
if project == "kage-corrections":
    from kage import claude_usage as _claude_usage
    active_model = _claude_usage.get_active_model()
```

So a transient `FileNotFoundError` — a transcript rotated between `glob()` returning it and
`.stat()` reading it, realistic given Claude Code actively writes these files and this machine
runs concurrent sessions — propagates uncaught and **aborts the entire correction-note write.**
That loses the exact artifact CLAUDE.md calls "the deliverable; the code is the byproduct."

**Fix, two layers, both justified:** guard the walk inside `get_active_model()` so any OSError
degrades to the existing `unknown` result; **and** wrap the `_save()` call site, because
"error handling that prevents data loss" is explicitly on ponytail's not-lazy list and a
correction note must never be lost to a telemetry lookup.

### F3 — two pre-existing tests silently read this machine's real `~/.claude/projects`

`_claude_dir()` resolves via `Path.home()`. `tests/test_cli.py`'s `_patch_home()` redirects
`KAGE_HOME`/`MEMORY_DIR`/`runtime.config`/`runtime.store` — but **never `Path.home()`**.
`test_disclosure_gate_withholds_always_local` and
`test_disclosure_gate_withholds_librarian_corrections` both call
`notes._save(..., "kage-corrections")` unmocked, so Slice B's change made them reach into real
personal transcript data.

**Verified at runtime, not inferred:** instrumented `Path.home()` and ran the test — **14 calls,
resolving to the real `/Users/mokashi`.** The test still passes; it just quietly scans hundreds
of megabytes of real transcripts every run. Same isolation-violation class Cycle 48 already
fixed once for `audit.jsonl`.

**Fix at the fixture, not the two tests.** Extend `tests/conftest.py`'s autouse
`_isolate_kage_home` to also point `claude_usage._claude_dir` at a temp path, so every current
*and future* test that saves a correction note is isolated by default. Patching only the two
known tests leaves the trap armed for the next one.

**Verify during execution:** `test_claude_usage.py`'s own `usage_env` fixture patches
`_claude_dir` too. Confirm fixture ordering means the test-local patch still wins over the
autouse one — do not assume it.

### F4 — project membership is a raw substring match

`get_correction_rates()` counts a note when its text contains `"project: kage-corrections"`
anywhere. A note in a *different* project whose prose happens to quote that string — a design
note explaining this very feature, which this project writes constantly — would be
miscounted. Same fragility class as the `"CLOUD:"` bug already caught once *inside this cycle*,
where a test fixture reading `"No CLOUD: here."` contained the marker it was asserting absent.

`memory_projects` exists with an index on `project` (`store.py:25`, `:35`), and
`claude_usage.py` already imports `runtime`, so `runtime.store.connect()` is reachable.

**Fix:** resolve the note-id set via SQL, then open only those files to read `cloud_model` and
check for `CLOUD:`. The frontmatter fields stay markdown-only — SQLite has no column for them
— so this is a hybrid, not a pure SQL rewrite.

**Framed honestly:** this is a *correctness* fix, not a speed one. Current scale is 64 notes
total, 44 in kage-corrections — narrowing to 44 saves opening 20 files. Do not sell it as
performance.

**REAL-SCHEMA TEST RULE applies** — this makes the function execute SQL, so it needs at least
one test against a real `Store.init_schema()` database, not a monkeypatched connection.

### F5 — the 256KB tail read has no fallback

`get_active_model()` reads only the trailing 256KB. If that window contains no usable model
line — a transcript ending in one very large tool-result blob — it returns `unknown` for a
session that is demonstrably active, with no attempt to look further back.

**This was nearly deferred with a `ponytail:` comment, and that was wrong.**
`feedback_ponytail_post_kaggle` is explicit: a ponytail comment is not for punting a real
correctness gap a review just surfaced, and when unsure which it is, ask rather than default
to defer. I defaulted. Correcting that here: **fix it.**

**Fix:** when the tail window yields nothing usable, widen and retry, up to a stated cap.
A hard resource ceiling *is* a legitimate ponytail line — that's a real trade-off, not a punt —
so the cap gets a comment naming it and the upgrade path. Files on this machine reach 750MB;
unbounded backward scanning is not acceptable.

## The one deferred item

**F6 — `get_correction_rates()` re-scans every note on every call**, with no cursor, unlike
`get_claude_usage()`'s incremental mtime/size cache. Only bites if something polls it
frequently; nothing does, since Cycle 67 is explicitly backend-only with no cockpit wiring.
**Confirmed not currently in `docs/backlog.md`** (the one existing `get_correction_rates`
mention there is the `<synthetic>` entry). This cycle's DoD includes logging it.

## Sequencing — needs Chirag's call

Cycle 67 is complete and green but uncommitted, which makes commit order a real choice:

**Option A — commit 67 as-is, then 67.1 on top.** Git history tells the true story: a cycle
shipped, a review found five defects, a sub-cycle fixed them. Matches this repo's established
dotted-cycle convention and keeps `cycle-67-*.md`'s "EXECUTED" status honest. Cost: one commit
in local history contains a known crash path. Nothing is pushed, so no one else sees it.

**Option B — fold the fixes into a single 67 commit.** Cleanest end state, no commit ever
contains the defect. Cost: the review findings vanish from git history, and
`cycle-67-*.md`'s already-written "EXECUTED / DoD complete" section becomes a claim about an
execution that didn't actually go that way.

**Recommendation: A.** The correction log already records these as review findings, the
Cycle 67 doc already declares itself executed, and this project's whole culture is honest
records of what was found when. B requires rewriting a doc to describe a history that didn't
happen.

## Workflow

Standard 7-step gate per fix — cloud plans, local (Qwen3) writes, cloud reviews, local runs.
F2 and F3 touch data-loss and test-isolation boundaries respectively; F4 executes SQL. Each
gets mutation-testing before acceptance, per this cycle's own repeated finding that a passing
test proves nothing until it's been seen to fail.

No subagent cold review planned on this pitch — it is cloud-authored, and per
`feedback_cross_model_review_not_self_review` a subagent reviewing cloud's own pitch is the
self-review pattern that gets dropped. The code and tests get cloud review because *local*
authors them, which is the cross-model direction that pays.

## Definition of done

- [ ] F1: availability check, note-derived models still reported with `insufficient_data`
- [ ] F2: guarded walk **and** guarded `_save()` call site; a raised OSError never loses a note
- [ ] F3: autouse fixture isolates `_claude_dir`; `usage_env` ordering verified, not assumed
- [ ] F4: SQL membership via `memory_projects`; real-schema test; false-positive prose test
- [ ] F5: widening fallback with a capped ceiling and a `ponytail:` naming that cap
- [ ] F6 logged to `docs/backlog.md`
- [ ] Each fix mutation-tested — reverting it fails exactly its own test, no others
- [ ] Full suite green, `ruff check src/kage` clean, README/CLAUDE.md test counts updated
- [ ] Correction-log entry covering both local's and cloud's errors in this pass
