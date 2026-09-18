# Pre-Merge

Checks to run **before** merging a PR into `main`. Companion to `release-ritual`, which
deliberately stops at the push and excludes merging — see its "Deliberately not in this
ritual" section for why that boundary exists. This skill fills the gap without crossing it:
**it computes, it reports, it does not merge.** The merge is Chirag's call, asked separately,
every time (CLAUDE.md: "Suggest, don't execute").

Every number here is **computed, never recalled.** That is not decoration — on 2026-09-18 the
commit count on one PR went `27 → 31 → 32` inside a single session, and each stale number
looked perfectly plausible.

---

## Why this exists — two real failures, both on PR #43

**1. A conflicting PR produces NO CI run, which reads as "CI is broken."** PR #43 sat with a
merge conflict, so GitHub could not build `refs/pull/43/merge` and the `pull_request` workflow
never dispatched. Zero run objects — not a failure, an *absence*. That absence got diagnosed
as exhausted private-repo Actions minutes, a hypothesis that was never checkable without a
token-scope change and turned out to be wrong. **The tell that should have killed it early:
exhausted minutes still create a run object** (queued, or failed with a billing error). A
wholly absent run means the event never fired. Resolving the conflict made CI dispatch within
seconds.

**2. The PR title is a doc, and it lands in `main` forever.** Verified against this repo's own
history — the merge commit *body* carries the PR title (verbatim in PR #40 and #41):

```bash
for c in $(git log --merges --format=%h origin/main | head -3); do
  git log -1 --format="%h  subject: %s%n    body: %b" "$c" | head -3
done
```

PR #43's title claimed "27 commits" while the real count was 32. Merging would have written a
wrong number into permanent history.

---

## The checks — run all of them, in order

```bash
PR=<number>
git fetch origin main --quiet
```

### 1. Are you looking at what would actually merge?

```bash
git rev-parse --short HEAD
gh pr view "$PR" --json headRefOid --jq '.headRefOid[0:7]'
```

Must match. If they differ, the PR contains commits you have not reviewed, or you have local
commits that are not pushed. Stop and reconcile.

### 2. Is CI green on **that exact sha** — not merely "green recently"?

```bash
HEAD_SHA=$(git rev-parse HEAD)
gh run list --limit 10 --json status,conclusion,headSha \
  --jq ".[] | select(.headSha==\"$HEAD_SHA\") | \"\(.status)/\(.conclusion)\""
```

Empty output means **no run exists for this commit** — do not read that as success. An
`in_progress` result means wait. This is the check most likely to be skipped on a docs-only
commit, and a docs commit can still break `tests/test_docs_current.py`.

### 3. Can GitHub merge it at all? (the trap from failure #1)

```bash
gh pr view "$PR" --json mergeable,mergeStateStatus --jq '{mergeable,state:.mergeStateStatus}'
git ls-remote origin "refs/pull/$PR/*"        # a mergeable PR has BOTH head and merge
```

Three outcomes, not two. `MERGEABLE`/`CLEAN` with both refs present means proceed.
`CONFLICTING`/`DIRTY`, or a missing `refs/pull/N/merge`, means CI *cannot* run — and that is
the whole explanation for any missing run; resolve the conflict locally and push, and do not
go hunting for a billing or workflow cause first. **`UNKNOWN` is a third, transient state**
GitHub returns while it is still computing mergeability, most likely right after a push —
exactly when this skill tends to run. It is neither of the other two; re-run the check after
a few seconds rather than reading it as either safe or blocked.

Name the conflicting files before touching them:

```bash
git merge-tree --write-tree HEAD origin/main > /tmp/mt.$$ 2>&1
grep -q CONFLICT /tmp/mt.$$ && grep -A2 CONFLICT /tmp/mt.$$ || echo "clean, no conflict"
rm -f /tmp/mt.$$
```

### 4. Fast-forward, or a real merge?

```bash
git merge-base --is-ancestor origin/main HEAD && echo "fast-forward" || echo "needs merge commit"
```

Not a gate, just context: a fast-forward carries no conflict risk. "Needs merge commit" means
`main` has commits you do not have — fetch and merge them locally *first*, so you resolve
conflicts on your machine rather than in the web UI.

### 5. Which tags land — and the merge-method trap

```bash
for t in $(git tag --sort=-creatordate | head -5); do
  git merge-base --is-ancestor "$t" HEAD 2>/dev/null \
    && echo "$t  lands on main" || echo "$t  NOT on this history"
done
gh api "repos/$(gh repo view --json nameWithOwner --jq .nameWithOwner)" \
  --jq '{merge:.allow_merge_commit, squash:.allow_squash_merge, rebase:.allow_rebase_merge}'
```

**If any tag lands, the merge method is load-bearing: use "Create a merge commit."** Squash
and rebase both rewrite the branch's commits into new ones, leaving every tag pointing at a
commit that is no longer in `main`'s history. That silently breaks the tag archaeology this
project runs constantly — `release-ritual` alone does `git log --oneline "$NEWEST..HEAD"` in
its preconditions and
`git tag --sort=creatordate --format='%(creatordate:short) %(refname:short)'` plus
`gh pr view <N> --json createdAt` in its PR-sync step. The tags would still exist; they would
just no longer describe `main`.

### 6. Is there a guardrail if you pick wrong?

```bash
gh api "repos/$(gh repo view --json nameWithOwner --jq .nameWithOwner)/branches/main/protection" \
  --jq '.required_status_checks' 2>/dev/null || echo "NO branch protection"
```

A `403` mentioning Pro or public repos means branch protection is unavailable on this plan, so
**nothing blocks a wrong merge method or a red merge.** Every check above is the only
guardrail there is.

### 7. Is the PR's own text true? (artifact 8 of the ritual, re-checked at merge time)

```bash
echo "real commits: $(git log --oneline origin/main..HEAD | wc -l | tr -d ' ')"
gh pr view "$PR" --json title,body --jq '"title: \(.title)\n\nbody:\n\(.body[0:600])"'
```

Compare, do not trust. Two failure shapes, both seen for real: a **count** that drifted since
the title was written, and a **premise** that has since been resolved — PR #43's body opened
by explaining that CI could not run, which was true when written and false by merge time.
Fix with `gh pr edit "$PR" --title ... --body ...` **before** merging, because the title
becomes the merge commit body.

### 8. What actually lands — size and secrets

```bash
git diff --stat origin/main HEAD | tail -3
git diff --numstat origin/main HEAD | sort -rn -k1 | head -5
git diff origin/main HEAD | grep -aoiE "(sk-[a-z0-9]{10,}|ghp_[a-z0-9]{10,}|AIza[a-z0-9_-]{10,}|Bearer [a-z0-9._-]{15,})"
git status --short --untracked-files=all
```

Use `-o` alone, not `-c` combined with it — verified live that `-c`+`-o` together counts
*occurrences* on this machine's `grep` (actually `ugrep`) but GNU grep's own docs say `-o` is
ignored once `-c` is given, so the same command silently means something different on a
GNU-grep system (most Linux CI runners). `-o` alone prints the matched strings directly —
empty output is the all-clear, and it means the same thing everywhere.

A large diff is not itself a problem — a long-lived branch legitimately carries tens of
thousands of lines of docs and probe output. **Open the biggest added files and look**, rather
than judging by line count: the question is whether any of them contain real
`~/.kage/memory` content, transcripts, or credentials, all of which become permanent on the
default branch. Untracked files belonging to other work must not ride along.

---

## Reporting

Present the results as a short table with an explicit recommendation, then **stop and ask.**
A failing check is not automatically a blocker — a stale PR title is a two-minute fix, a red
CI run is a stop — so say which it is. Do not merge on an inferred go-ahead; "yes" to the
checks is not "yes" to the merge.

## The merge itself, once Chirag says go

```bash
gh pr merge "$PR" --merge                 # --merge, NOT --squash / --rebase, when tags land
```

Do **not** pass `--delete-branch` unless asked. A long-lived working branch usually has more
planned on it, and its name is referenced from docs and memory notes.

Afterwards, verify rather than assume:

```bash
git fetch origin main --quiet
git log --oneline -1 origin/main
for t in $(git tag --sort=-creatordate | head -3); do
  git merge-base --is-ancestor "$t" origin/main && echo "$t  reachable from main" \
    || echo "$t  ORPHANED -- wrong merge method was used"
done
gh run list --branch main --limit 1 --json status,conclusion,headSha \
  --jq '.[] | "\(.status)/\(.conclusion)  \(.headSha[0:7])"'
```

That last one matters for the same reason `release-ritual` re-checks CI after its push: the
merge commit is new code, and CI's verdict on it arrives minutes later.

## Deliberately not in this skill

- **Deciding *whether* to merge.** Scope, timing and readiness are Chirag's.
- **Anything `release-ritual` already owns** — version bumps, CHANGELOG, README/CLAUDE.md
  sync, tagging. If those are stale, the answer is to run that skill, not to patch it here.
- **Resolving conflicts by picking a side automatically.** Which version of a conflicting doc
  is correct is a judgment call; on 2026-09-18 the branch held `SHIPPED` while `main` held a
  stale `PLANNED` copy of the same file, and only reading both settled it.

## Ceiling

`ponytail:` every check is read-only and local except the `gh api` calls, so this skill can
verify *mechanics* but not *meaning* — it cannot tell whether the PR's prose describes the
right work, only whether its counts are arithmetically true. It also cannot see branch
protection on a plan that does not offer it, which is exactly when the checks matter most.
Upgrade path if that bites: a `gh pr view --json files` sweep asserting every changed
top-level directory is named somewhere in the PR body. Not built; no observed failure of that
kind yet.
