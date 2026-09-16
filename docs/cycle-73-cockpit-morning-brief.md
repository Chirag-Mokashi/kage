# Cycle 73 — cockpit morning brief

*Status: **EXECUTED 2026-09-15 — built and tested; no version bump.** The
feature is complete and green (16 dedicated test instances from 9 test functions across
2 files; full suite 1575 passed / 5 xfailed). It ships in the next release ritual alongside whatever else lands. This doc
was written after the code, to close a doc-naming gap — the work was built in an earlier
session and never got a cycle number, which the HARD naming rule in CLAUDE.md forbids.*

---

## Why this cycle exists

The cockpit's Today panel had a todo list that was **a lie by construction**. `get_today()`
returned `{"events": events, "todos": [], "todos_synthetic": True}` — an always-empty list
flagged as synthetic. The panel rendered placeholder rows nobody wrote and nothing tracked.

Meanwhile the actual daily plan lived in a markdown file, written by hand each morning and
read nowhere. The cockpit is supposed to be the surface that tells you what today is; it
was the one place that didn't know.

This cycle connects the two: the file becomes the panel's content, and `todos_synthetic`
becomes honest — `False` when there is a real brief, `True` only when there genuinely is
nothing.

## What it does

`~/.kage/state/morning/<identity>.md` is read on every Today fetch and split in two:

```
   ┌─ morning/<identity>.md ─────────────┐
   │ ### Morning brief                   │
   │ Ship cycle 71's widget.             │  ──► brief  (markdown, rendered)
   │ - [ ] Tap away-on from the tile     │  ──► todos  (checkbox rows)
   │ - [x] Dock the phone                │  ──►        done = true
   └─────────────────────────────────────┘
```

- Lines matching `^\s*[-*] \[( |x|X)\] (.+)$` become todo rows, each `{text, done, source}`.
  Both bullet markers, either checkbox case, and leading indentation are all accepted.
- Everything else is joined back together as `brief` and rendered through Cycle 55's
  `renderMarkdown`.
- No brief file → `{"todos": [], "todos_synthetic": True, "brief": None}`, i.e. exactly the
  pre-cycle behaviour. The feature degrades to the old world rather than to an error.

**The checkboxes are deliberately read-only.** `cb.disabled = true` with a
`From your morning brief (read-only)` tooltip. The markdown file is the source of truth;
a cockpit checkbox that silently diverged from the file would recreate the same dishonesty
this cycle exists to remove. Writing back is a separate decision, not a freebie.

## Security — this is a file-read reachable from a web surface

Four guards, each with its own test:

| Guard | Mechanism | Failure mode it closes |
|---|---|---|
| Identity allowlist | `re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", identity)` before any path is built | `../../etc/passwd` as an identity never reaches the filesystem |
| Path containment | `brief_path.resolve().parent != brief_dir.resolve()` → `None` | A **symlink** inside `state/morning/` pointing outside it |
| Read cap | `f.read(256000)` | A runaway or hostile brief file costing GBs of memory |
| Render escaping | `renderMarkdown`, escape-first (Cycle 55) | Script injection from the file's own contents |

The last one matters more than it looks: the brief file is user-authored, but it is also
the kind of file an arm, a digest, or a future agent could end up writing. The browser test
feeds it `<img src=x onerror="window.__pwned=1">` and asserts `window.__pwned` is never
set — so the escape-first invariant is proven at this surface, not merely inherited.

`OSError`, `UnicodeDecodeError` and `RuntimeError` all degrade to `None` rather than
propagating. A corrupt brief file makes the panel look like it has no brief; it never 502s
the cockpit.

## Identity-switch correctness

The brief is per-identity, so it inherits the same race Cycle 52 fixed for chat history
(B4). Three of the four browser tests exist for this one problem:

- The panel is cleared **immediately** on switch, before the new fetch resolves — so a
  previous identity's brief is never briefly visible under a new identity's header.
- Every async resolution re-checks `if (identity !== curId) return;` before touching the
  DOM, so a slow response for identity A that lands after a switch to B is dropped.
- Switching to an identity with no brief hides the panel rather than leaving the old one.

## Tests — 16 instances from 9 functions, all green

**`tests/test_cockpit_morning_brief.py`** (4, real Chromium via bare `playwright`, per the
Cycle 57 rule — never `pytest-playwright`):
- todos render read-only and the embedded `<img onerror>` payload stays inert
- panel hides when switching to an identity without a brief
- a late response for the previous identity is not rendered
- the previous brief is cleared immediately on switch

**`tests/test_webapi.py`** (5 functions, 12 instances — the identity case is parametrized
8 ways, covering `../secret`, `a/b`, an uppercase `Personal`, an empty string, a 65-char
overflow and an embedded null byte):
- reads todos and brief text from a real file
- accepts `*` bullets, uppercase `[X]`, and indented rows
- rejects unsafe identities **without reading any file** (8 parametrized cases)
- rejects a symlink escaping the morning directory
- an undecodable brief degrades without raising

**`tests/test_cockpit_render.py`** carries the escape-before-substitute structural guard the
rendering path depends on.

## Definition of done

- [x] `get_today` returns real todos and `todos_synthetic: False` when a brief exists
- [x] Absent brief reproduces the exact pre-cycle response shape
- [x] Identity validated before any path construction
- [x] Symlink escape from `state/morning/` refused
- [x] Read capped; all decode/IO errors degrade rather than raise
- [x] Brief rendered escape-first; injection payload proven inert in a real browser
- [x] Identity-switch leak and late-response race both covered
- [ ] Version bump / release ritual — deferred, ships with the next release

## Ceilings

- `ponytail:` the 256 KB read cap can truncate mid-line, so a hostile or runaway file may
  lose its last todo. Accepted: the cap protects memory and the file is normally a few KB.
  Upgrade path if it bites — stream-parse and stop at the cap on a line boundary. The
  comment naming this ceiling lives at the `f.read` call site.
- `ponytail:` checkboxes are read-only. Writing back means resolving what happens when the
  file changed under you, which is a real design decision and not part of this cycle. The
  upgrade path is a write-back through a single chokepoint that re-reads and re-matches the
  line before editing it, never an index-based rewrite.
- The brief is one flat file per identity with no date handling — yesterday's brief shows
  until you overwrite it. Whether it should roll over by date is an open question, not a
  bug; nothing in the cockpit claims the file is today's.
