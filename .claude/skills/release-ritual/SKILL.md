---
name: release-ritual
description: Runs kage's complete end-of-cycle release ritual — version bump, CHANGELOG, README sync, CLAUDE.md header, cycle-doc status, backlog strike-through, commit and tag, and syncing the branch's open PR description if one exists. Use when a cycle has finished executing and is ready to ship, when the user says "end rituals" / "let's release" / "ship it", or when checking whether an already-shipped cycle left docs behind. Does NOT merge to main — that stays a separate, explicit decision each time (see "Deliberately not in this ritual").
compatibility: Requires git, uv (for `uv lock` and `uv run pytest`), and a repo-root pyproject.toml. kage-specific — the file list and section anchors below are this repo's, not generic.
---

# Release Ritual

Ship a finished cycle without leaving docs behind. **Eight artifacts, not four** — the
historical failure mode here is not forgetting *how*, it is doing the obvious four
(version, CHANGELOG, tag, cycle doc) and believing the ritual is complete while
`README.md`, `CLAUDE.md`, and the branch's own open PR silently rot. Cycles 56, 57, and
58 all shipped that way; the PR check was added 2026-08-31 after PR #40 went stale by
two cycles and one release — its title read `Cycles 52–62 (v0.56.0–v0.61.0)` while
Cycle 63, Cycle 64, and a tagged `v0.62.0` had all landed underneath it.

Every count in this ritual is **computed, never recalled**. A test count typed from
memory is how `1413 tests` survived 17 tests past its own truth.

---

## Preconditions — stop if any fail

```bash
uv run pytest -q 2>&1 | tail -3     # must be all-pass; note the number, you need it below
uvx ruff@0.16.2 check src/kage      # CI's exact lint command — local pytest does NOT cover this
gh run list --branch "$(git branch --show-current)" --limit 3 \
  --jq '.[] | "\(.conclusion // "running")  \(.event)  \(.headSha[0:7])"' \
  --json conclusion,event,headSha    # remote CI — and read the THREE checks below, not just
                                     # the word "success"
git status --short                  # know what is staged vs incidental
git log --oneline -3
```

**"success" from that command is not evidence until all three of these hold.** A conclusion
is about *some* commit via *some* trigger, and neither is necessarily this release:

```bash
# 1. Does the newest run actually cover the code being shipped?
NEWEST=$(gh run list --branch "$(git branch --show-current)" --limit 1 \
  --json headSha --jq '.[0].headSha')
git merge-base --is-ancestor "$NEWEST" HEAD && echo "on this history" \
  || echo "DIFFERENT history entirely"
git log --oneline "$NEWEST..HEAD" | wc -l    # <- THE number that matters. Nonzero means the
                                             # run does not cover this release, no matter how
                                             # green it is. Verified 2026-09-18: the ancestor
                                             # check printed the reassuring branch while this
                                             # line read 27.

# 2. Can this branch trigger CI at all?
sed -n '/^on:/,/^[a-z]/p' .github/workflows/ci.yml   # read the triggers, do not assume

# 3. If push is limited to main, CI needs an open PR — is there one?
gh pr list --head "$(git branch --show-current)" --json number --jq 'length'
```

If the suite is not green, the ritual does not start. If untracked files exist that
belong to *other* work, do not stage them — release commits stay scoped to the cycle.

**A green local suite is NOT a green build, and this ritual got that wrong twice.**
Added 2026-09-01, after discovering CI had been failing for **nine consecutive runs**
since 2026-08-28 — through both the `v0.61.0` and `v0.62.0` releases, the latter run by
this very skill the day before. Every precondition passed, because every precondition
was local. The failure was a single `ruff` I001 in `src/kage/cli/__init__.py` that
`pytest` cannot see and that CI gates on (`uvx ruff@0.16.2 check src/kage`, added
Cycle 56). Worse, Cycle 38 Phase 2b had *recorded* that finding as "exactly one
pre-existing, unrelated finding, unchanged at every step" — true, and it was also a hard
build failure; the docs captured the first half only. **Run CI's own command, and look at
the remote result, before believing a release is shippable.**

The same check belongs *after* step 7's push, not only before: a release commit is new
code, and CI's verdict on it arrives minutes later. A ritual that ends at `git push` has
not seen the thing it is claiming to have shipped.

**And an ABSENCE of CI is worse than a failure, because it reads as success. This skill got
that wrong too — on 2026-09-18, while running itself.** Every precondition passed. The remote
check printed `success  cf8c34f  2026-09-14` and was noted as "predates the commits, expected
since they are unpushed" — which was true, and completely missed the real problem. Computed
after the fact: `.github/workflows/ci.yml` triggers on `push` for **`main` only**, plus
`pull_request`. That `cf8c34f` run was a `pull_request` event for PR #41, **merged
2026-09-14**. With no open PR after that merge, the branch had no way to trigger CI at all —
so `v0.68.0` (tagged 2026-09-16) and `v0.69.0` (tagged 2026-09-18) were both cut with **zero**
CI verification, 27 commits ahead of `main`. A failing build is loud; a build that never ran
looks identical to a passing one at a glance, and the stale `success` actively reassures.

The fix that was applied, and the general rule: **opening a PR is the cheap way to get CI to
run on a release, and it is not a merge.** Step 8 (PR SYNC) already assumes a PR may exist; if
one does not and the branch cannot trigger CI, opening one *is* part of shipping honestly.
Whether to then **merge** stays the separate, explicitly-confirmed decision it has always been
(see "Deliberately not in this ritual").

---

## The eight artifacts

Copy this checklist and tick it as you go. Do not reorder — 6 depends on 1–5 being done,
and 8 depends on 7 (the PR description should name the commit/tag that landed).

```
Release ritual — Cycle <N>, v<OLD> -> v<NEW>
- [ ] 1 VERSION    pyproject.toml + src/kage/__init__.py + uv.lock
- [ ] 2 CHANGELOG  new dated section at the top of the entry list
- [ ] 3 README     version header · cycle table · prose para · test counts · file tree
- [ ] 4 CLAUDE.md  header paragraph · "Current implemented surface" line · test count
- [ ] 5 CYCLE DOC  status line flipped to SHIPPED + DoD checkboxes ticked
- [ ] 6 BACKLOG    docs/backlog.md — strike through what this cycle actually closed
- [ ] 7 COMMIT+TAG one commit, then an annotated tag pointing at it
- [ ] 8 PR SYNC    if the branch has an open PR, refresh its title/description
- [ ] 9 SWEEP      grep the OLD version string; it must not survive anywhere
```

### 1 — VERSION

Three files, and the third is easy to miss because it is generated:

```bash
# pyproject.toml  ->  version = "<NEW>"
# src/kage/__init__.py  ->  __version__ = "<NEW>"
uv lock          # regenerates uv.lock's kage entry; confirm it prints the bump
```

### 2 — CHANGELOG.md

New `## [<NEW>] — YYYY-MM-DD` section directly above the previous top entry. Prose, not
bullets — this repo's CHANGELOG explains *why* and *what was caught*, matching the
surrounding entries' voice. Name the cold reviews and what they found; a review that
found nothing is worth one clause, a review that found a real bug is worth a sentence.

If a version number is being skipped (a diagnosis-only cycle, or two cycles shipping
together), add it to the "deliberately skipped" paragraph at the top of the file —
that list is load-bearing for anyone reading the tag history.

### 3 — README.md — the most-missed artifact

Five separate edits. Locate each by anchor, never by remembered line number:

```bash
grep -n "^## Current state" README.md          # a) version header
grep -n "^  Cycle " README.md | tail -3        # b) end of the cycle table
grep -n "tests total across" README.md         # d) the totals line
```

- **a) Version header** — `## Current state — v<NEW>`
- **b) Cycle table row** — append `Cycle <N>  <Name>  SHIPPED — <one clause>`, aligned
  with the rows above it
- **c) Prose paragraph** — the SHIPPED paragraphs run newest-first immediately after the
  table's closing fence; add this cycle's at the top of that run
- **d) Totals line** — `(<X> tests total across <Y> test files)`. **This is a static AST
  count of `def test_*`, NOT pytest's collected count**, and the two genuinely differ —
  2139 collected against 1973 AST as of 2026-11-17, because `@pytest.mark.parametrize`
  expands one `def` into many collected items. Compute it by calling the *same* function
  CI enforces, so the ritual and the gate cannot drift apart:
  ```bash
  uv run python -c "
  import sys; sys.path.insert(0, 'tests')
  from test_docs_current import _test_totals
  x, y = _test_totals(); print(f'{x} tests total across {y} test files')"
  ```
  Do **not** use `pytest --collect-only` here. It answers a different question, and
  `tests/test_docs_current.py` will fail the build on its number.
- **e) Per-file tree** — the tree is the **other** metric: each row carries pytest's
  **collected** count for that file, which is why 3d's number will not equal the tree's
  column sum. Do not "fix" one against the other. Only the files this cycle touched, plus
  any *new* test file, which must be inserted in the tree in descending-count order:
  ```bash
  uv run pytest --collect-only -q 2>/dev/null | grep "::" | sed 's/::.*//' \
    | sed 's|tests/||' | sort | uniq -c | sort -rn
  ```
  Catch files present on disk but absent from the tree:
  ```bash
  for f in $(ls tests/test_*.py | xargs -n1 basename); do
    grep -q "$f" README.md || echo "MISSING FROM README: $f"; done
  ```

### 4 — CLAUDE.md

The header paragraph is the first thing a fresh session reads, which makes it the most
expensive doc to leave stale — a wrong "through Cycle NN" actively misleads the next
session about what exists.

- **Header** (`*Last updated: ...*`, line ~5) — new date, and prepend this cycle to the
  running "through Cycle NN — vX.Y.Z — ..." narrative. It reads newest-first with each
  prior cycle chained behind "On top of Cycle NN". Keep that shape.
- **`Current implemented surface (through Cycle NN, vX.Y.Z)`** — bump it, and add the
  cycle's bullet to the list below it if the cycle added a real surface (a command, an
  endpoint, a config key). A pure bug-fix cycle does not always earn a bullet; a
  behavior change users can observe does.
- **Test count** — `- <X> tests across <Y> test files`, same computed numbers as 3d.

### 5 — Cycle doc

`docs/cycle-<N>-<name>.md`:
- Status line at the top → `*Status: SHIPPED YYYY-MM-DD, v<NEW>. ...*` with the real
  evidence (cold-review count, final test numbers, any live verification that was run)
- Tick the Definition-of-done checkboxes that are genuinely done. If one is *not* done,
  leave it unticked and say so in the status line — an unticked box is information, a
  falsely-ticked one is a lie the next reader inherits.

### 6 — docs/backlog.md

Strike through (`~~...~~` + `- [x]`) only what this cycle *actually* closed, with the
date, the cycle number, and a pointer to the cycle doc. Add anything the cycle found
but deliberately did not fix — that is how a "found, not fixed here" note survives
past the transcript it was discovered in.

### 7 — COMMIT + TAG

```bash
git add <the specific files>        # never `git add -A` — incidental untracked files
                                     # from other work must not ride along
git commit -m "..."                 # Conventional Commits; body explains the why
git tag -a v<NEW> -m "Cycle <N>: <summary>"
```

The tag must point at the **final** commit of the release. If a follow-up commit lands
after tagging (a cold-review fix, a CHANGELOG correction), move the tag:

```bash
git ls-remote --tags origin | grep "v<NEW>" || echo "not on remote — safe to move"
git tag -d v<NEW> && git tag -a v<NEW> -m "..."
```

Only ever move a tag that has **not** been pushed. Verify with the `ls-remote` check
above first; a pushed tag is shared history and moving it is a different, worse problem.
Note the check's real guarantee: it proves the tag is absent from `origin` *right now* —
it cannot detect a tag that was pushed and later force-deleted after something else
already fetched it. Low risk for a single-dev repo with no other clones, but that is the
actual scope of what this check proves, not "always safe."

### 8 — PR SYNC (if the branch has one)

```bash
gh pr list --head "$(git branch --show-current)" --json number,title,baseRefName
```

If that returns nothing, this step is a no-op — most cycles land on a branch with no
open PR, or the PR was already merged. If it returns a PR, its title/description are a
doc like any other in this ritual, and go stale the same way: `gh pr view <N> --json
title,body` to read the current text, then `gh pr edit <N> --title "..." --body "..."`
to fold in what this cycle shipped (the new version, the cycle name, one clause on why
it matters) — same voice as a README prose paragraph, not a changelog dump.

**Compute what the PR is missing; do not recall it.** The same rule as every other count
here, and it bites just as hard — the first draft of this very step asserted "six release
rituals" and "three releases stale" from memory, and both numbers were wrong (the truth
was four and one, caught only by reading tag dates). What the PR body claims is a *doc*,
subject to exactly the drift this ritual exists to catch:

```bash
git log --oneline "$(gh pr view <N> --json baseRefName --jq .baseRefName)..HEAD"
git tag --sort=creatordate --format='%(creatordate:short) %(refname:short)' | tail -8
gh pr view <N> --json createdAt --jq .createdAt   # tags older than this predate the PR
```

**This step only touches the PR's own text. It never merges, and never should without
being asked separately** — see "Deliberately not in this ritual" below for why that is
a hard boundary, not laziness.

### 9 — SWEEP (the step that catches what the checklist missed)

The whole ritual's integrity check. Grep for the string you are replacing — if the old
version survives anywhere outside CHANGELOG history and cycle docs, an artifact was
missed:

```bash
grep -rn "v<OLD>\|<OLD>" README.md CLAUDE.md pyproject.toml src/kage/__init__.py \
  docs/blueprint.md CHEATSHEET.md 2>/dev/null
```

Cold review (2026-08-11) found the docs can be stale at **more than one depth
simultaneously** — README/CLAUDE.md's header sat at `v0.54.0` while CLAUDE.md's separate
"Current implemented surface" line sat at `v0.49.0`, an older stratum a single-string
sweep would miss. Run the sweep once per distinct stale version actually found, not once
and done. Also run every grep from the **repo root** — from the wrong cwd every anchor
returns silently empty, which reads as "the anchor is gone" rather than "wrong directory."

**Read every hit before changing it — two kinds are correct and must survive:**

- **`CLAUDE.md`'s per-cycle bullets** (`- **<Feature> (Cycle N, vX.Y.Z):** ...` in the
  implemented-surface list) each carry the version *that cycle shipped at*. Cycle 55's
  bullet correctly says `v0.54.0` forever. Editing these to the new version destroys a
  true historical record.
- **`CHANGELOG.md` history and prior `docs/cycle-*.md`** — permanent records of the past.

Genuine stragglers are only: the README version header, the CLAUDE.md `*Last updated:*`
header, the `Current implemented surface (through ...)` line, and the two test-count
lines. If the old version survives in any of *those*, an artifact was missed.

Then confirm the computed numbers actually landed:

```bash
grep -n "tests total across" README.md
grep -n "tests across.*test files" CLAUDE.md
```

Both must match step 3d's **AST** count — not `pytest --collect-only`, which is the
per-file tree's metric and is a much larger number. If they disagree with each other,
one was typed from memory. The cheapest confirmation is the gate itself:

```bash
uv run pytest -q tests/test_docs_current.py
uv run python scripts/probes/probe_readme_test_tree.py   # the per-file tree, exit 0 = clean
```

---

## Deliberately not in this ritual

- **Merging the PR into `main`.** Decided explicitly 2026-08-31, when Chirag asked
  whether PR-sync-and-merge should both join this ritual. **The load-bearing reason is
  CLAUDE.md's own standing rule, not anything about this repo's branch history:**
  "Suggest, don't execute. Chirag approves and runs everything," plus "All write actions
  require explicit user confirmation." A merge to `main` is outward-facing and hard to
  reverse; that class of action gets confirmed at the moment it comes up, and must never
  become a checklist item that fires because a cycle happened to finish. Step 8 (PR SYNC)
  keeps the PR's *text* honest — a cheap, reversible edit; whether and when to **merge**
  stays a separate question, asked separately, every time.

  *Secondary observation, deliberately not load-bearing:* PR #40 did stay open across
  four consecutive release rituals (`v0.59.0`–`v0.62.0`; `v0.56.0`/`v0.57.0` were tagged
  eleven days before it was opened and `v0.58.0` about two minutes before — verified by
  tag date, after a first draft of this section asserted "six" from memory). Whether that
  batching is a *deliberate* ship-several-then-merge-once practice or simply an
  un-merged branch drifting is **not established** — no one has said which, and in the
  same session this rule was written, the recommendation on the table was to merge #40
  precisely *because* the 83-commit gap had become a cost. So the history is recorded
  here as context, not as justification. If it later turns out the batching was never
  intentional, this exclusion still stands on the CLAUDE.md rule above, unchanged.
- **`docs/blueprint.md`** — carries a version in its banner but is an explicitly
  historical/strategic doc that points at README for implementation truth. Do not
  maintain its version number; if it is misleading, delete the number rather than
  chase it every release.
- **`CHEATSHEET.md`** — pure usage reference, no version or cycle surface. Nothing to do.
- **`.github/workflows/ci.yml`** — no version references.

## The enforcement floor — `tests/test_docs_current.py`

Steps 1, 3d, 3e, and 4 are **enforced by tests**, not trust. `tests/test_docs_current.py`
reads the version from `pyproject.toml` and fails the build if `README.md` or `CLAUDE.md`
disagree with it, if either's stated test totals differ from the real AST-counted totals,
or if a `tests/test_*.py` file exists that the README's tree never names.

This means: **add a test file or a test function, and the suite goes red until the docs
catch up.** That friction is the feature — it is what makes "always up to date" a
property of the repo rather than a thing someone has to remember. When it fires, the
assertion message names the exact step above to run.

What is still trust, not enforcement: steps 2 (CHANGELOG wording), 3b/3c (cycle table row
and prose paragraph), 5 (cycle doc status), 6 (backlog), 7 (commit + tag), 8 (PR sync —
GitHub state, outside anything a local test can see). Those need judgment a test cannot
supply — which is the division of labour between this skill and that test file.

## Ceiling

`ponytail:` the enforced subset checks that the numbers *agree*, not that the prose is
*true* — a correct version header above a paragraph describing the wrong cycle passes.
Upgrade path if that ever bites: assert the newest `docs/cycle-<N>-*.md` with a SHIPPED
status also appears in README's cycle table. Not built; no observed failure of that kind
yet.
